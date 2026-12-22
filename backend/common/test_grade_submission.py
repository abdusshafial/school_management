from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.academic.models import ClassLevel, SchoolYear, Section, Subject
from apps.accounts.models import User
from apps.exams.models import Exam, ExamSession, GradeBand, GradeChangeRequest, GradingScheme, Result
from apps.students.models import Enrollment, Student


class GradeSubmissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.principal = User.objects.create_user("grade-principal", role=User.Role.PRINCIPAL)
        cls.teacher = User.objects.create_user("grade-teacher", role=User.Role.TEACHER)
        cls.other = User.objects.create_user("grade-other", role=User.Role.TEACHER)
        cls.registrar = User.objects.create_user("grade-registrar", role=User.Role.REGISTRAR)
        today = timezone.localdate()
        year = SchoolYear.objects.create(name="Grade year", starts_on=today - timedelta(days=4), ends_on=today + timedelta(days=30))
        grade = ClassLevel.objects.create(name="Class 5")
        section = Section.objects.create(name="A", grade=grade, year=year)
        section.teachers.add(cls.teacher)
        cls.roster = [
            Enrollment.objects.create(
                student=Student.objects.create(student_number=f"G-{number}", full_name=f"Student {number}"),
                section=section, year=year, joined_on=today - timedelta(days=1),
            )
            for number in (1, 2)
        ]
        scheme = GradingScheme.objects.create(name="Grade points", version=1)
        GradeBand.objects.create(scheme=scheme, min_percent=0, letter="F", point=0)
        GradeBand.objects.create(scheme=scheme, min_percent=60, letter="B", point=3)
        GradeBand.objects.create(scheme=scheme, min_percent=80, letter="A", point=5)
        cls.session = ExamSession.objects.create(title="Term 1", year=year, class_level=grade, grading_scheme=scheme)
        cls.paper = Exam.objects.create(
            title="Mathematics", subject=Subject.objects.create(name="Mathematics", grade=grade),
            section=section, session=cls.session, scheduled_at=timezone.now(), max_marks=100, pass_marks=40, weight=2,
        )

    def setUp(self):
        self.client = APIClient()
        self.url = f"/api/v1/exams/grade-sheets/{self.paper.pk}/"

    def setup_sheet(self, mode, criteria):
        self.client.force_authenticate(self.registrar)
        response = self.client.put(self.url, {"revision": 0, "mode": mode, "criteria": criteria}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()["revision"]

    def draft(self, revision, entries):
        return self.client.put(self.url + "draft/", {"revision": revision, "entries": entries}, format="json")

    def transition(self, revision, action, **data):
        return self.client.post(self.url + "transition/", {"revision": revision, "action": action, **data}, format="json")

    def report(self, publish):
        return self.client.post(f"/api/v1/exams/sessions/{self.session.pk}/result/", {
            "enrollment": self.roster[0].pk, "publish": publish,
        }, format="json")

    def test_grade_sheet_revision_is_bounded(self):
        self.client.force_authenticate(self.registrar)
        response = self.client.put(self.url, {
            "revision": 2 ** 31,
            "mode": "marks",
            "criteria": [{"label": "Total", "maximum": "100.00"}],
        }, format="json")
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn("revision", response.json())

    def test_numeric_drafts_lock_all_write_paths_and_require_approval(self):
        criteria = [{"label": "Quiz", "maximum": "20"}, {"label": "Term exam", "maximum": "80"}]
        revision = self.setup_sheet("marks", criteria)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.client.force_authenticate(self.teacher)
        first, second = (row.pk for row in self.roster)

        wrong = self.draft(revision, [{"enrollment": first, "marks": [25, 60]}])
        self.assertEqual(wrong.status_code, 400, wrong.content)
        incomplete = self.draft(revision, [{"enrollment": first, "marks": [18, None]}]).json()
        self.assertEqual(incomplete["rows"][0]["missing"], ["Term exam"])
        self.assertEqual(incomplete["rows"][0]["student_number"], "G-1")
        self.assertEqual(self.transition(incomplete["revision"], "submit").status_code, 400)
        self.assertEqual(self.draft(revision, [{"enrollment": first, "marks": [18, 62]}]).status_code, 409)
        saved = self.draft(incomplete["revision"], [
            {"enrollment": first, "marks": [18, 62]}, {"enrollment": second, "absent": True},
        ])
        self.assertEqual(saved.status_code, 200, saved.content)
        self.assertFalse(Result.objects.exists())

        legacy = self.client.post("/api/v1/exams/results/sheet/", {
            "paper": self.paper.pk, "entries": [{"enrollment": first, "status": "scored", "marks": 99}],
        }, format="json")
        self.assertEqual(legacy.status_code, 400)
        direct = self.client.post("/api/v1/exams/results/", {
            "exam": self.paper.pk, "enrollment": first, "status": "scored", "marks": 99,
        }, format="json")
        self.assertEqual(direct.status_code, 400)
        submitted = self.transition(saved.json()["revision"], "submit").json()
        self.assertEqual(submitted["status"], "submitted")
        self.assertEqual(self.draft(submitted["revision"], [{"enrollment": first, "marks": [20, 80]}]).status_code, 409)
        self.assertEqual(self.transition(submitted["revision"], "approve").status_code, 403)

        self.client.force_authenticate(self.registrar)
        self.assertEqual(self.transition(submitted["revision"], "approve").status_code, 403)
        self.assertEqual(self.report(True).status_code, 400)
        self.client.force_authenticate(self.principal)
        approved = self.transition(submitted["revision"], "approve").json()
        self.assertEqual(approved["status"], "approved")
        self.assertEqual(approved["submitted_by"], self.teacher.username)
        self.assertEqual(approved["approved_by"], self.principal.username)
        self.assertEqual(Result.objects.get(enrollment_id=first).marks, 80)

        self.client.force_authenticate(self.teacher)
        request = self.transition(approved["revision"], "request_unlock", reason="Quiz total needs review").json()
        self.assertEqual(request["change_requests"][0]["status"], "pending")
        self.client.force_authenticate(self.principal)
        self.assertEqual(self.report(True).status_code, 400)
        unlocked = self.transition(request["revision"], "approve_unlock").json()
        self.assertEqual(unlocked["status"], "draft")
        self.assertIsNone(unlocked["submitted_at"])
        self.assertIsNone(unlocked["approved_at"])
        self.assertEqual(self.client.get("/api/v1/exams/results/").json()["count"], 0)
        self.assertEqual(GradeChangeRequest.objects.get().reviewed_by, self.principal)

        self.client.force_authenticate(self.teacher)
        corrected = self.draft(unlocked["revision"], [{"enrollment": first, "marks": [20, 65]}]).json()
        resubmitted = self.transition(corrected["revision"], "submit").json()
        self.client.force_authenticate(self.principal)
        approved = self.transition(resubmitted["revision"], "approve").json()
        published = self.report(True)
        self.assertEqual(published.status_code, 200, published.content)
        self.assertEqual(published.json()["breakdown"][0]["marks"], "85.00")
        self.assertEqual(self.transition(approved["revision"], "request_unlock", reason="Check again").status_code, 409)

    def test_declining_unlock_keeps_submission_ready_for_approval(self):
        revision = self.setup_sheet("marks", [{"label": "Total", "maximum": "100.00"}])
        self.client.force_authenticate(self.teacher)
        saved = self.draft(revision, [
            {"enrollment": row.pk, "marks": [80]} for row in self.roster
        ]).json()
        submitted = self.transition(saved["revision"], "submit").json()
        pending = self.transition(submitted["revision"], "request_unlock", reason="Review total").json()
        self.client.force_authenticate(self.principal)
        declined = self.transition(pending["revision"], "reject_unlock").json()
        self.assertEqual(declined["status"], "submitted")
        self.assertEqual(declined["change_requests"][0]["status"], "rejected")
        self.assertEqual(declined["change_requests"][0]["reviewed_by"], self.principal.username)
        self.assertEqual(self.transition(declined["revision"], "approve").status_code, 200)

    def test_observation_rating_publishes_points_without_numeric_marks(self):
        revision = self.setup_sheet("rating", [
            {"label": "Outstanding", "point": "5.00", "passed": True},
            {"label": "Needs Improvement", "point": "0.00", "passed": False},
        ])
        self.client.force_authenticate(self.teacher)
        first, second = (row.pk for row in self.roster)
        saved = self.draft(revision, [
            {"enrollment": first, "rating": "Outstanding"},
            {"enrollment": second, "rating": "Needs Improvement"},
        ])
        self.assertEqual(saved.status_code, 200, saved.content)
        submitted = self.transition(saved.json()["revision"], "submit").json()
        self.client.force_authenticate(self.principal)
        self.assertEqual(self.transition(submitted["revision"], "approve").status_code, 200)
        result = Result.objects.get(enrollment_id=first)
        self.assertEqual(result.status, Result.Status.RATED)
        self.assertIsNone(result.marks)
        report = self.report(True).json()
        self.assertEqual(report["gpa"], "5.00")
        self.assertEqual(report["total_marks"], "0.00")
        self.assertEqual(report["breakdown"][0]["letter"], "Outstanding")
        self.assertEqual(report["breakdown"][0]["mode"], "rating")
