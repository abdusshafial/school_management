from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace

from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.academic.models import ClassLevel, SchoolYear, Section, Subject
from apps.accounts.models import User
from apps.attendance.models import Attendance
from apps.exams.api.serializers import ResultSerializer
from apps.exams.services import save_subject_marks
from apps.exams.models import Exam, ExamResult, ExamSession, GradeBand, GradingScheme, Result
from apps.students.models import Enrollment, Promotion, Student


class RegisterAndReportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.office = User.objects.create_user("reports-office", role=User.Role.PRINCIPAL)
        cls.teacher = User.objects.create_user("reports-teacher", role=User.Role.TEACHER)
        cls.parent = User.objects.create_user("reports-parent", role=User.Role.PARENT)
        cls.today = timezone.localdate()
        cls.year = SchoolYear.objects.create(
            name="Test year", starts_on=cls.today - timedelta(days=7), ends_on=cls.today + timedelta(days=100)
        )
        cls.grade = ClassLevel.objects.create(name="Grade 7")
        cls.section = Section.objects.create(name="A", year=cls.year, grade=cls.grade)
        cls.other_section = Section.objects.create(name="B", year=cls.year, grade=cls.grade)
        cls.section.teachers.add(cls.teacher)
        cls.subject = Subject.objects.create(name="Mathematics", grade=cls.grade)
        cls.student = Student.objects.create(student_number="REPORT-01", full_name="Student One")
        cls.student.guardians.add(cls.parent)
        cls.enrollment = Enrollment.objects.create(
            student=cls.student, section=cls.section, year=cls.year, joined_on=cls.today - timedelta(days=2)
        )
        cls.peer = Enrollment.objects.create(
            student=Student.objects.create(student_number="REPORT-02", full_name="Student Two"),
            section=cls.section, year=cls.year, joined_on=cls.today - timedelta(days=2),
        )
        cls.scheme = GradingScheme.objects.create(name="Five point", version=1)
        cls.f_band = GradeBand.objects.create(scheme=cls.scheme, min_percent=0, letter="F", point=0)
        GradeBand.objects.create(scheme=cls.scheme, min_percent=80, letter="A", point=5)
        cls.session = ExamSession.objects.create(
            title="Term final", year=cls.year, class_level=cls.grade, grading_scheme=cls.scheme,
        )
        cls.paper = Exam.objects.create(
            title="Mathematics paper", section=cls.section, subject=cls.subject, session=cls.session,
            scheduled_at=timezone.now(), max_marks=100, pass_marks=40, weight=2,
        )

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.teacher)

    def test_attendance_register_summary_and_scope(self):
        register = "/api/v1/attendance/records/register/"
        query = {"section": self.section.pk, "date": self.today.isoformat()}
        response = self.client.get(register, query)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["summary"]["unmarked"], 2)
        self.assertEqual(self.client.get(register, {**query, "section": self.other_section.pk}).status_code, 404)
        self.assertEqual(self.client.get(register, {
            **query, "date": (self.today + timedelta(days=1)).isoformat()
        }).status_code, 400)

        payload = {**query, "entries": [
            {"enrollment": self.enrollment.pk, "status": "present"},
            {"enrollment": self.peer.pk, "status": "late"},
        ]}
        save = "/api/v1/attendance/records/bulk/"
        self.assertEqual(self.client.post(save, payload, format="json").json()["saved"], 2)
        self.assertEqual(self.client.post(save, payload, format="json").json()["saved"], 2)
        self.assertEqual(Attendance.objects.count(), 2)
        summary = self.client.get(register, query).json()["summary"]
        self.assertEqual((summary["total"], summary["present"], summary["late"], summary["unmarked"]), (2, 1, 1, 0))
        self.client.force_authenticate(self.parent)
        self.assertEqual(self.client.get(register, query).status_code, 403)
        self.assertEqual(self.client.get("/api/v1/attendance/records/").json()["count"], 1)

    def test_history_filters_and_preserves_detail_access(self):
        record = Attendance.objects.create(
            enrollment=self.enrollment, date=self.today, status=Attendance.Status.PRESENT,
        )
        history = "/api/v1/attendance/records/"
        for query in ({"section": "bad"}, {"section": 2 ** 63}, {"date": "bad"}):
            with self.subTest(query=query):
                self.assertEqual(self.client.get(history, query).status_code, 400)
        self.assertEqual(self.client.get(history, {"section": self.other_section.pk}).json()["count"], 0)
        matching = self.client.get(history, {"date": self.today}).json()
        self.assertEqual(matching["count"], 1)
        self.assertEqual(matching["results"][0]["student_number"], self.enrollment.student.student_number)
        self.assertEqual(matching["results"][0]["section_label"], str(self.section))
        self.assertEqual(self.client.get(history, {"status": "present"}).json()["count"], 1)
        self.assertEqual(self.client.get(history, {"status": "absent"}).json()["count"], 0)
        self.assertEqual(self.client.get(history, {"status": "unmarked"}).status_code, 400)
        self.assertEqual(self.client.get(f"{history}{record.pk}/", {"date": "bad"}).status_code, 200)

    def test_roll_order_places_assigned_rolls_first(self):
        self.peer.roll_no = 2
        self.peer.save(update_fields=("roll_no",))
        response = self.client.get("/api/v1/attendance/records/register/", {
            "section": self.section.pk, "date": self.today,
        })
        self.assertEqual(
            [row["enrollment"] for row in response.json()["rows"]],
            [self.peer.pk, self.enrollment.pk],
        )

    def test_direct_marks_reject_enrollment_after_exam(self):
        self.peer.joined_on = self.today + timedelta(days=1)
        self.peer.save(update_fields=("joined_on",))
        response = self.client.post("/api/v1/exams/results/", {
            "exam": self.paper.pk, "enrollment": self.peer.pk, "marks": "60.00",
        }, format="json")
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn("enrollment", response.json())

    def test_standalone_publication_locks_both_write_paths(self):
        self.paper.session = None
        self.paper.save(update_fields=("session",))
        records = "/api/v1/exams/results/"
        entry = {"enrollment": self.enrollment.pk, "marks": "70.00", "status": "scored"}
        initial = self.client.post(records, {"exam": self.paper.pk, **entry}, format="json")
        self.assertEqual(initial.status_code, 201, initial.content)
        self.paper.results_published = True
        self.paper.save(update_fields=("results_published",))
        sheet = records + "sheet/"
        self.assertTrue(self.client.get(sheet, {"paper": self.paper.pk}).json()["rows"][0]["locked"])
        self.assertEqual(self.client.patch(
            f"{records}{initial.json()['id']}/", {"marks": "75.00"}, format="json",
        ).status_code, 400)
        self.assertEqual(self.client.post(
            sheet, {"paper": self.paper.pk, "entries": [entry]}, format="json",
        ).status_code, 400)

    def test_stale_partial_score_cannot_overwrite_an_absence(self):
        recorded = Result.objects.create(exam=self.paper, enrollment=self.enrollment, marks=70)
        editing = ResultSerializer(
            instance=recorded, data={"marks": "81.00"}, partial=True,
            context={"request": SimpleNamespace(user=self.teacher)},
        )
        self.assertTrue(editing.is_valid(), editing.errors)
        Result.objects.filter(pk=recorded.pk).update(status=Result.Status.ABSENT, marks=None)

        with self.assertRaises(ValidationError):
            save_subject_marks(editing)

        recorded.refresh_from_db()
        self.assertEqual(recorded.status, Result.Status.ABSENT)
        self.assertIsNone(recorded.marks)

    def test_paper_date_cannot_change_after_legacy_marks(self):
        Result.objects.create(exam=self.paper, enrollment=self.enrollment, marks=75)
        self.client.force_authenticate(self.office)
        response = self.client.patch(f"/api/v1/exams/schedule/{self.paper.pk}/", {
            "scheduled_at": (self.paper.scheduled_at + timedelta(days=1)).isoformat(),
        }, format="json")
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn("scheduled_at", response.json())

    def test_marks_sheet_validates_atomically_and_locks_published_marks(self):
        sheet = "/api/v1/exams/results/sheet/"
        self.assertEqual(self.client.get(sheet, {"paper": self.paper.pk}).json()["max_marks"], "100.00")
        payload = {"paper": self.paper.pk, "entries": [
            {"enrollment": self.enrollment.pk, "status": "scored", "marks": "86.50"},
            {"enrollment": self.peer.pk, "status": "scored", "marks": "101"},
        ]}
        response = self.client.post(sheet, payload, format="json")
        self.assertEqual(response.status_code, 400, response.content)
        self.assertFalse(Result.objects.exists())
        payload["entries"][1].update(status="absent", marks=None)
        self.assertEqual(self.client.post(sheet, payload, format="json").json()["saved"], 2)

        self.client.force_authenticate(self.office)
        response = self.client.post(f"/api/v1/exams/sessions/{self.session.pk}/result/", {
            "enrollment": self.enrollment.pk, "publish": True,
        }, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["breakdown"][0]["subject_name"], "Mathematics")
        self.assertEqual(self.client.patch(f"/api/v1/exams/grade-bands/{self.f_band.pk}/", {
            "point": "0.10",
        }, format="json").status_code, 400)

        self.client.force_authenticate(self.teacher)
        locked_sheet = self.client.get(sheet, {"paper": self.paper.pk}).json()
        self.assertTrue(locked_sheet["rows"][0]["locked"])
        self.assertFalse(locked_sheet["rows"][1]["locked"])
        self.assertEqual(self.client.post(sheet, payload, format="json").status_code, 400)
        self.client.force_authenticate(self.parent)
        self.assertEqual(self.client.get(sheet, {"paper": self.paper.pk}).status_code, 403)
        detail = self.client.get(f"/api/v1/exams/report-cards/{response.json()['id']}/")
        self.assertEqual(detail.json()["cgpa"], {"value": "5.00", "scale": "5.00", "sessions": 1})

    def test_history_date_ranges_include_their_boundaries(self):
        yesterday = self.today - timedelta(days=1)
        Attendance.objects.bulk_create([
            Attendance(enrollment=self.enrollment, date=date, status=Attendance.Status.PRESENT)
            for date in (yesterday, self.today)
        ])
        history = "/api/v1/attendance/records/"
        self.assertEqual(self.client.get(history, {"date_from": yesterday, "date_to": self.today}).json()["count"], 2)
        self.assertEqual(self.client.get(history, {"date_from": self.today}).json()["count"], 1)
        self.assertEqual(self.client.get(history, {"date_to": yesterday}).json()["count"], 1)
        self.assertEqual(self.client.get(history, {"date_from": self.today, "date_to": yesterday}).status_code, 400)

    def test_guardian_searches_only_linked_attendance(self):
        Attendance.objects.bulk_create([
            Attendance(enrollment=row, date=self.today, status=Attendance.Status.PRESENT)
            for row in (self.enrollment, self.peer)
        ])
        self.client.force_authenticate(self.parent)
        history = "/api/v1/attendance/records/"
        self.assertEqual(self.client.get(history, {"search": "student"}).json()["count"], 1)
        self.assertEqual(self.client.get(history, {"search": "REPORT-01"}).json()["count"], 1)
        self.assertEqual(self.client.get(history, {"search": "REPORT-02"}).json()["count"], 0)

    def test_report_card_search_checks_labels_and_student_scope(self):
        ExamResult.objects.bulk_create([
            ExamResult(
                session=self.session, enrollment=row, total_marks=80, gpa=5, passed=True, published_at=timezone.now(),
            )
            for row in (self.enrollment, self.peer)
        ])
        self.client.force_authenticate(self.parent)
        cards = "/api/v1/exams/report-cards/"
        for term in ("term FINAL", "Student One", "report-01"):
            with self.subTest(term=term):
                page = self.client.get(cards, {"search": term}).json()
                self.assertEqual(page["count"], 1)
                self.assertEqual(page["results"][0]["student_number"], "REPORT-01")
        self.assertEqual(self.client.get(cards, {"search": "report-02"}).json()["count"], 0)

    def test_publication_filters_respect_guardian_visibility(self):
        ExamResult.objects.create(
            session=self.session, enrollment=self.enrollment, total_marks=80, gpa=5, passed=True,
        )
        ExamResult.objects.create(
            session=self.session, enrollment=self.peer, total_marks=0, gpa=0, passed=False, published_at=timezone.now(),
        )
        cards = "/api/v1/exams/report-cards/"
        self.client.force_authenticate(self.office)
        self.assertEqual(self.client.get(cards, {"status": "draft"}).json()["count"], 1)
        self.assertEqual(self.client.get(cards, {"status": "published"}).json()["count"], 1)
        self.assertEqual(self.client.get(cards, {"session": self.session.pk}).json()["count"], 2)
        self.assertEqual(self.client.get(cards, {"session": "bad"}).status_code, 400)
        self.client.force_authenticate(self.parent)
        self.assertEqual(self.client.get(cards, {"status": "draft"}).json()["count"], 0)

    def test_report_calculation_requires_positive_scale(self):
        self.scheme.bands.update(point=0)
        Result.objects.create(exam=self.paper, enrollment=self.enrollment, marks=75)
        self.client.force_authenticate(self.office)
        response = self.client.post(f"/api/v1/exams/sessions/{self.session.pk}/result/", {
            "enrollment": self.enrollment.pk, "publish": True,
        }, format="json")
        self.assertEqual(response.status_code, 400, response.content)
        self.assertFalse(ExamResult.objects.exists())

    def test_promoted_student_remains_eligible_for_historical_attendance(self):
        starts_on = self.year.ends_on + timedelta(days=1)
        next_year = SchoolYear.objects.create(
            name="Following year", starts_on=starts_on, ends_on=starts_on + timedelta(days=100),
        )
        next_section = Section.objects.create(name="A", year=next_year, grade=self.grade)
        replacement = Enrollment.objects.create(
            student=self.enrollment.student, section=next_section, year=next_year, joined_on=starts_on,
        )
        self.enrollment.is_active = False
        self.enrollment.save(update_fields=("is_active",))
        Promotion.objects.create(
            from_enrollment=self.enrollment, to_enrollment=replacement,
            decision=Promotion.Decision.REPEATED, decided_by=self.office,
        )
        query = {"section": self.section.pk, "date": self.today}
        response = self.client.get("/api/v1/attendance/records/register/", query)
        self.assertEqual(response.status_code, 200, response.content)
        enrolled = {row["enrollment"] for row in response.json()["rows"]}
        self.assertIn(self.enrollment.pk, enrolled)
        self.assertNotIn(replacement.pk, enrolled)

    def test_cgpa_uses_published_weighted_history_on_comparable_scales(self):
        max_four = GradingScheme.objects.create(name="Four point", version=1)
        GradeBand.objects.create(scheme=max_four, min_percent=80, letter="A", point=4)
        first = ExamSession.objects.create(
            title="First term", year=self.year, class_level=self.grade, grading_scheme=self.scheme
        )
        different = ExamSession.objects.create(
            title="Other scale", year=self.year, class_level=self.grade, grading_scheme=max_four
        )
        future = ExamSession.objects.create(
            title="Later publication", year=self.year, class_level=self.grade, grading_scheme=self.scheme
        )
        now = timezone.now()

        def card(session, point, weight, when):
            return ExamResult.objects.create(
                session=session, enrollment=self.enrollment, total_marks=80, gpa=Decimal(point),
                passed=True, published_at=when, published_by=self.office,
                breakdown=[{"paper_id": self.paper.pk, "subject": self.subject.pk,
                            "point": point, "weight": weight}],
            )

        card(first, "3.00", "1.00", now - timedelta(days=1))
        card(different, "4.00", "4.00", now - timedelta(hours=1))
        selected = card(self.session, "5.00", "2.00", now)
        card(future, "1.00", "9.00", now + timedelta(hours=1))

        self.client.force_authenticate(self.parent)
        detail = self.client.get(f"/api/v1/exams/report-cards/{selected.pk}/").json()
        self.assertEqual(detail["breakdown"][0]["subject_name"], "Mathematics")
        self.assertEqual(detail["cgpa"], {"value": "4.33", "scale": "5.00", "sessions": 2})
