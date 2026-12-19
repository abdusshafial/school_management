from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from apps.academic.models import ClassLevel, ClassSubject, SchoolYear, Section, Subject
from apps.accounts.models import User
from apps.students.models import Enrollment, Promotion, Student


class SISWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.office = User.objects.create_user("sis-office", role=User.Role.PRINCIPAL)
        cls.teacher = User.objects.create_user("sis-teacher", role=User.Role.TEACHER)
        cls.parent = User.objects.create_user("sis-parent", role=User.Role.PARENT)
        cls.year = SchoolYear.objects.create(name="2030", starts_on=date(2030, 1, 1), ends_on=date(2030, 12, 31))
        cls.next_year = SchoolYear.objects.create(name="2031", starts_on=date(2031, 1, 1), ends_on=date(2031, 12, 31))
        cls.grade = ClassLevel.objects.create(name="Grade 7", rank=7)
        cls.next_grade = ClassLevel.objects.create(name="Grade 8", rank=8)
        cls.section = Section.objects.create(name="A", year=cls.year, grade=cls.grade)
        cls.other_section = Section.objects.create(name="B", year=cls.year, grade=cls.grade)
        cls.target = Section.objects.create(name="A", year=cls.next_year, grade=cls.next_grade)
        cls.ineligible = Section.objects.create(name="C", year=cls.year, grade=cls.next_grade)
        cls.section.teachers.add(cls.teacher)
        cls.ana, cls.ben, cls.cara = [
            Student.objects.create(student_number=number, full_name=name)
            for number, name in (("S-001", "Ana Rahman"), ("S-002", "Ben Rahman"), ("S-003", "Cara Khan"))
        ]
        cls.ana.guardians.add(cls.parent)
        cls.ana_enrollment, cls.ben_enrollment, cls.cara_enrollment = [
            Enrollment.objects.create(student=student, section=section, year=cls.year, joined_on=cls.year.starts_on)
            for student, section in ((cls.ana, cls.section), (cls.ben, cls.other_section), (cls.cara, cls.ineligible))
        ]

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.office)

    def test_filters_search_and_pagination_use_the_same_visible_enrollment(self):
        url = "/api/v1/students/"
        response = self.client.get(url, {
            "search": "rahman", "class_id": self.grade.pk, "year_id": self.year.pk, "page_size": 1,
        })
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["count"], 2)
        self.assertEqual(response.json()["results"][0]["placement"]["section_id"], self.section.pk)
        self.assertIsNotNone(response.json()["next"])
        self.assertEqual(self.client.get(url, {"class_id": self.next_grade.pk, "section_id": self.section.pk}).json()["count"], 0)
        self.assertEqual(self.client.get(url, {"section_id": "wrong"}).status_code, 400)
        options = self.client.get(url + "filter-options/").json()
        self.assertEqual({row["id"] for row in options["years"]}, {self.year.pk, self.next_year.pk})
        self.assertEqual({row["year_id"] for row in options["sections"]}, {self.year.pk, self.next_year.pk})
        self.assertEqual(self.client.get(url, {"year_id": self.next_year.pk}).json()["count"], 0)

        self.client.force_authenticate(self.teacher)
        self.assertEqual(self.client.get(url, {"section_id": self.other_section.pk}).json()["count"], 0)
        options = self.client.get(url + "filter-options/").json()
        self.assertEqual([row["id"] for row in options["sections"]], [self.section.pk])
        self.assertEqual([row["id"] for row in options["years"]], [self.year.pk])
        self.client.force_authenticate(self.parent)
        self.assertEqual([row["id"] for row in self.client.get(url + "filter-options/").json()["years"]], [self.year.pk])
        self.assertEqual(self.client.get(url + str(self.ben.pk) + "/").status_code, 404)
        profile = self.client.get(url + str(self.ana.pk) + "/").json()
        self.assertEqual(profile["placement"]["class_name"], self.grade.name)
        self.assertNotIn("guardians", profile)

    def test_create_update_delete_and_protect_linked_records(self):
        student = self.client.post("/api/v1/students/", {
            "student_number": "NEW", "full_name": "New Student",
        }, format="json")
        self.assertEqual(student.status_code, 201, student.content)
        student_url = f"/api/v1/students/{student.json()['id']}/"
        update = self.client.patch(student_url, {"full_name": "Updated Student"}, format="json")
        self.assertEqual(update.json()["full_name"], "Updated Student")
        self.assertEqual(self.client.delete(student_url).status_code, 204)
        self.assertEqual(self.client.delete(f"/api/v1/students/{self.ana.pk}/").status_code, 409)
        self.assertEqual(self.client.delete(f"/api/v1/academic/sections/{self.section.pk}/").status_code, 409)

        grade = ClassLevel.objects.create(name="Electives")
        subject = self.client.post("/api/v1/academic/subjects/", {
            "name": "Robotics", "code": "ROB-01", "grade": grade.pk,
        }, format="json")
        self.assertEqual(subject.status_code, 201, subject.content)
        subject_id = subject.json()["id"]
        ClassSubject.objects.create(class_level=self.grade, subject_id=subject_id)
        filtered = self.client.get("/api/v1/academic/subjects/", {"class_id": self.grade.pk, "search": "ROB-01"})
        self.assertEqual([row["id"] for row in filtered.json()["results"]], [subject_id])
        self.assertEqual(self.client.delete(f"/api/v1/academic/subjects/{subject_id}/").status_code, 204)
        self.assertFalse(Subject.objects.filter(pk=subject_id).exists())
        self.assertEqual(self.client.delete(f"/api/v1/academic/classes/{grade.pk}/").status_code, 204)

    def test_bulk_promotion_rolls_back_then_supports_repeat_requests(self):
        url = "/api/v1/enrollments/bulk-promote/"
        payload = {"enrollment_ids": [self.ana_enrollment.pk, self.cara_enrollment.pk],
                   "section": self.target.pk, "joined_on": "2031-01-01", "decision": "promoted"}
        invalid = self.client.post(url, payload, format="json")
        self.assertEqual(invalid.status_code, 400, invalid.content)
        self.assertIn(str(self.cara_enrollment.pk), invalid.json()["enrollments"])
        self.assertFalse(Promotion.objects.exists())
        self.ana_enrollment.refresh_from_db()
        self.assertTrue(self.ana_enrollment.is_active)
        payload["enrollment_ids"] = [self.ana_enrollment.pk, self.ben_enrollment.pk]
        success = self.client.post(url, payload, format="json")
        self.assertEqual(success.status_code, 200, success.content)
        self.assertEqual(success.json()["count"], 2)
        self.assertEqual(self.client.post(url, payload, format="json").json(), success.json())
        self.assertEqual(Promotion.objects.count(), 2)
        self.client.force_authenticate(self.teacher)
        self.assertEqual(self.client.post(url, payload, format="json").status_code, 403)
