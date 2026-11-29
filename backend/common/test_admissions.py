from datetime import date
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from PIL import Image
from rest_framework.test import APIClient

from apps.academic.models import ClassLevel, SchoolYear
from apps.accounts.models import User
from apps.students.models import AdmissionApplication, AdmissionIntake, Student


class AdmissionSetupTests(TestCase):
    intakes = "/api/v1/admissions/intakes/"
    applications = "/api/v1/admissions/applications/"

    @classmethod
    def setUpTestData(cls):
        cls.registrar = User.objects.create_user("registrar", role=User.Role.REGISTRAR)
        cls.teacher = User.objects.create_user("teacher", role=User.Role.TEACHER)
        cls.year = SchoolYear.objects.create(name="2030", starts_on=date(2030, 1, 1), ends_on=date(2030, 12, 31))
        cls.grade = ClassLevel.objects.create(name="Grade 1")
        cls.intake = AdmissionIntake.objects.create(year=cls.year, class_level=cls.grade, is_open=True)

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.registrar)

    def application_data(self):
        photo = BytesIO()
        Image.new("RGB", (8, 8)).save(photo, format="PNG")
        return {
            "intake": self.intake.pk,
            "full_name": "New Applicant",
            "date_of_birth": "2020-01-02",
            "photo": SimpleUploadedFile("photo.png", photo.getvalue(), content_type="image/png"),
            "identity_number": "01234567890123456",
            "guardian_name": "Guardian",
            "guardian_phone": "+880 1712 345678",
            "address": "Dhaka",
        }

    def test_intake_setup_filters_open_classes_and_preserves_history(self):
        another_grade = ClassLevel.objects.create(name="Grade 2")
        response = self.client.post(self.intakes, {"year": self.year.pk, "class_level": another_grade.pk}, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertFalse(response.json()["is_open"])
        url = f"{self.intakes}{response.json()['id']}/"
        duplicates = self.client.post(self.intakes, {"year": self.year.pk, "class_level": self.grade.pk}, format="json")
        self.assertEqual(duplicates.status_code, 400)
        self.assertEqual(self.client.get(self.intakes, {"accepting": "true"}).json()["count"], 1)

        closed = self.application_data()
        closed["intake"] = response.json()["id"]
        response = self.client.post(self.applications, closed, format="multipart")
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn("intake", response.json())
        self.assertEqual(self.client.patch(url, {"is_open": True}, format="json").status_code, 200)
        self.assertEqual(self.client.get(self.intakes, {"accepting": "true"}).json()["count"], 2)

    def test_required_fields_and_file_contents_are_validated(self):
        data = self.application_data()
        del data["identity_number"]
        data["photo"] = SimpleUploadedFile("photo.png", b"invalid photo data", content_type="image/png")
        response = self.client.post(self.applications, data, format="multipart")
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn("photo", response.json())
        self.assertIn("identity_number", response.json())
        self.assertFalse(AdmissionApplication.objects.exists())

    def test_workflow_and_photo_access(self):
        data = self.application_data()
        photo = data["photo"].file.getvalue()
        response = self.client.post(self.applications, {**data, "status": "approved"}, format="multipart")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["status"], "pending")
        app_url = f"{self.applications}{response.json()['id']}/"
        self.assertEqual(self.client.get(app_url).json()["identity_number"], data["identity_number"])
        rows = self.client.get(self.applications, {"status": "pending", "search": "applicant"}).json()["results"]
        self.assertEqual(len(rows), 1)
        self.assertNotIn("identity_number", rows[0])
        self.assertEqual(self.client.get(app_url + "photo/").content, photo)

        decision_url = app_url + "decision/"
        self.assertEqual(self.client.patch(decision_url, {"status": "approved"}, format="json").status_code, 409)
        verified = self.client.patch(decision_url, {"status": "verified"}, format="json")
        self.assertEqual(verified.json(), {"status": "verified", "next_statuses": ["approved", "rejected"]})
        approved = self.client.patch(decision_url, {"status": "approved"}, format="json")
        self.assertEqual(approved.json(), {"status": "approved", "next_statuses": []})
        self.assertEqual(self.client.patch(decision_url, {"status": "rejected"}, format="json").status_code, 409)
        self.assertFalse(Student.objects.exists())

        another = self.client.post(self.applications, self.application_data(), format="multipart")
        self.assertEqual(another.status_code, 201, another.content)
        rejected_url = f"{self.applications}{another.json()['id']}/decision/"
        rejected = self.client.patch(rejected_url, {"status": "rejected"}, format="json")
        self.assertEqual(rejected.json(), {"status": "rejected", "next_statuses": []})

        self.client.force_authenticate(self.teacher)
        for url in (self.intakes, self.applications, app_url, app_url + "photo/"):
            self.assertEqual(self.client.get(url).status_code, 403)
