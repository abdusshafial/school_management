from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.academic.models import ClassLevel, ClassRoutine, ClassSubject
from apps.accounts.models import LeaveRequest, StaffProfile, TeacherProfile, User
from apps.accounts.services import decide_leave
from apps.attendance.models import StaffAttendance
from apps.exams.models import GradeBand, GradingScheme
from apps.students.models import Enrollment, StudentGuardian


class SchoolWorkflowTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.today = timezone.localdate()
        self.admin = User.objects.create_user("school-admin", role=User.Role.PRINCIPAL)
        self.teacher = User.objects.create_user("teacher", role=User.Role.TEACHER)
        self.guardian = User.objects.create_user("guardian", role=User.Role.PARENT)
        self.other_guardian = User.objects.create_user("other-guardian", role=User.Role.PARENT)
        self.accountant = User.objects.create_user("accountant", role=User.Role.ACCOUNTANT)
        self.client.force_authenticate(self.admin)
        self.year = self.create("academic/years", {
            "name": "Current year",
            "starts_on": self.today - timedelta(days=30),
            "ends_on": self.today + timedelta(days=180),
        })
        self.grade = self.create("academic/classes", {"name": "Grade 7"})
        self.section = self.create("academic/sections", {
            "name": "A", "year": self.year, "grade": self.grade, "teachers": [self.teacher.pk],
        })
        self.other_section = self.create("academic/sections", {
            "name": "B", "year": self.year, "grade": self.grade,
        })
        self.subject = self.create("academic/subjects", {"name": "Mathematics", "grade": self.grade})
        self.student = self.create("students", {
            "student_number": "S001", "full_name": "Test Student", "guardians": [self.guardian.pk]
        })
        self.enrollment = self.create("enrollments", {
            "student": self.student, "section": self.section, "joined_on": self.today,
        })

    def create(self, endpoint, data):
        response = self.client.post(f"/api/v1/{endpoint}/", data, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()["id"]

    def test_school_office_and_scope_for_attendance(self):
        self.client.force_authenticate(self.teacher)
        roster = self.client.get(f"/api/v1/enrollments/?section={self.section}&active=true")
        self.assertEqual(roster.json()["count"], 1)
        self.assertEqual(roster.json()["results"][0]["student_number"], "S001")
        self.assertEqual(self.client.get("/api/v1/enrollments/?search=s001").json()["count"], 1)
        self.assertEqual(self.client.get("/api/v1/enrollments/?search=unknown").json()["count"], 0)
        body = {"section": self.other_section, "date": self.today, "entries": [
            {"enrollment": self.enrollment, "status": "absent"}
        ]}
        save = "/api/v1/attendance/records/bulk/"
        self.assertEqual(self.client.post(save, body, format="json").status_code, 404)
        body["section"] = self.section
        self.assertEqual(self.client.post(save, body, format="json").json(), {"saved": 1})
        body["entries"][0]["status"] = "late"
        self.assertEqual(self.client.post(save, body, format="json").json(), {"saved": 1})

        self.client.force_authenticate(self.guardian)
        records = self.client.get("/api/v1/attendance/records/").json()
        self.assertEqual(records["count"], 1)
        self.assertEqual(records["results"][0]["status"], "late")
        self.assertEqual(self.client.post(save, body, format="json").status_code, 403)
        self.client.force_authenticate(self.other_guardian)
        self.assertEqual(self.client.get(f"/api/v1/students/{self.student}/").status_code, 404)
        self.assertEqual(self.client.get("/api/v1/attendance/records/").json()["count"], 0)

    def test_marks_are_visible_only_after_publication(self):
        exam = self.create("exams/schedule", {
            "title": "Midterm", "section": self.section, "subject": self.subject,
            "scheduled_at": timezone.now(), "max_marks": "100.00",
        })
        self.client.force_authenticate(self.teacher)
        self.create("exams/results", {"exam": exam, "enrollment": self.enrollment, "marks": "78.50"})

        self.client.force_authenticate(self.guardian)
        results = "/api/v1/exams/results/"
        self.assertEqual(self.client.get(results).json()["count"], 0)
        self.client.force_authenticate(self.admin)
        publish = self.client.patch(f"/api/v1/exams/schedule/{exam}/", {"results_published": True}, format="json")
        self.assertEqual(publish.status_code, 200, publish.content)
        self.client.force_authenticate(self.guardian)
        self.assertEqual(self.client.get(results).json()["results"][0]["marks"], "78.50")

    def test_fees_record_balance_and_reject_overpayment(self):
        self.client.force_authenticate(self.accountant)
        invoice = self.create("fees/invoices", {
            "reference": "INV-01", "enrollment": self.enrollment, "description": "Tuition",
            "total": "100.00", "due_on": self.today,
        })
        payment = {
            "invoice": invoice, "reference": "PAY-01", "amount": "60.00",
            "received_on": self.today, "method": "cash",
        }
        self.create("fees/payments", payment)
        payment["reference"] = "PAY-02"
        self.assertEqual(self.client.post("/api/v1/fees/payments/", payment, format="json").status_code, 400)
        self.client.force_authenticate(self.guardian)
        record = self.client.get(f"/api/v1/fees/invoices/{invoice}/").json()
        self.assertEqual((record["paid"], record["balance"]), ("60.00", "40.00"))
        self.assertEqual(self.client.get("/api/v1/fees/invoices/?search=inv-01").json()["count"], 1)
        self.assertEqual(self.client.get("/api/v1/fees/invoices/?search=s001").json()["count"], 1)
        self.assertEqual(self.client.get("/api/v1/fees/invoices/?search=unknown").json()["count"], 0)
        self.assertEqual(self.client.get("/api/v1/fees/invoices/?balance_status=outstanding").json()["count"], 1)
        self.assertEqual(self.client.get("/api/v1/fees/invoices/?balance_status=settled").json()["count"], 0)
        self.assertEqual(self.client.get("/api/v1/fees/invoices/?balance_status=unknown").status_code, 400)
        self.assertEqual(self.client.get("/api/v1/fees/payments/?search=pay-01").json()["count"], 1)
        self.assertEqual(self.client.get("/api/v1/fees/payments/?search=inv-01").json()["count"], 1)
        self.assertEqual(self.client.get("/api/v1/fees/payments/?search=unknown").json()["count"], 0)
        self.assertEqual(self.client.get("/api/v1/fees/payments/?method=cash").json()["count"], 1)
        self.assertEqual(self.client.get("/api/v1/fees/payments/?method=bank").json()["count"], 0)
        self.assertEqual(self.client.get("/api/v1/fees/payments/?method=unknown").status_code, 400)
        self.client.force_authenticate(self.accountant)
        payment["amount"] = "40.00"
        self.create("fees/payments", payment)
        self.client.force_authenticate(self.guardian)
        self.assertEqual(self.client.get("/api/v1/fees/invoices/?balance_status=outstanding").json()["count"], 0)
        self.assertEqual(self.client.get("/api/v1/fees/invoices/?balance_status=settled").json()["count"], 1)
        self.client.force_authenticate(self.other_guardian)
        self.assertEqual(self.client.get("/api/v1/fees/invoices/").json()["count"], 0)
        self.assertEqual(self.client.get("/api/v1/fees/invoices/?balance_status=settled").json()["count"], 0)

    def test_overdue_invoice_filter_excludes_paid_voided_and_current_invoices(self):
        from apps.fees.models import Invoice

        self.client.force_authenticate(self.accountant)
        invoices = {}
        for reference, days in (("LATE", -1), ("PAID", -1), ("VOID", -1), ("TODAY", 0), ("FUTURE", 1)):
            invoices[reference] = self.create("fees/invoices", {
                "reference": reference, "enrollment": self.enrollment, "description": "Tuition",
                "total": "100.00", "due_on": self.today + timedelta(days=days),
            })
        self.create("fees/payments", {
            "invoice": invoices["PAID"], "reference": "PAID-RECEIPT", "amount": "100.00",
            "received_on": self.today, "method": "cash",
        })
        Invoice.objects.filter(pk=invoices["VOID"]).update(voided_at=timezone.now())

        url = "/api/v1/fees/invoices/?balance_status=overdue"
        for user in (self.accountant, self.guardian):
            self.client.force_authenticate(user)
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual([invoice["reference"] for invoice in response.json()["results"]], ["LATE"])
            self.assertEqual(self.client.get(url + "&search=unknown").json()["count"], 0)
        self.client.force_authenticate(self.other_guardian)
        self.assertEqual(self.client.get(url).json()["count"], 0)

    def test_notices_respect_audience_and_publication(self):
        self.create("communication/notices", {"title": "Draft", "body": "Internal", "audience": "all"})
        self.create("communication/notices", {
            "title": "Teacher meeting", "body": "This week", "audience": "teacher", "published": True,
        })
        self.create("communication/notices", {
            "title": "School calendar", "body": "Updated", "audience": "all", "published": True,
        })
        drafts = self.client.get("/api/v1/communication/notices/?published=false").json()["results"]
        self.assertEqual([notice["title"] for notice in drafts], ["Draft"])
        self.client.force_authenticate(self.guardian)
        notices = self.client.get("/api/v1/communication/notices/").json()["results"]
        self.assertEqual([notice["title"] for notice in notices], ["School calendar"])
        self.assertEqual(self.client.get("/api/v1/communication/notices/?published=false&search=draft").json()["count"], 0)
        self.assertEqual(self.client.get("/api/v1/communication/notices/?search=updated").json()["count"], 1)
        self.assertEqual(self.client.get("/api/v1/communication/notices/?search=meeting").json()["count"], 0)
        self.assertEqual(self.client.get("/api/v1/communication/notices/?search=draft").json()["count"], 0)


    def test_expired_notice_filter_respects_publication_and_role(self):
        from apps.communication.models import Notice

        now = timezone.now()
        Notice.objects.create(
            title="Expired announcement", body="Old news", published=True,
            published_at=now - timedelta(days=2), expires_at=now - timedelta(days=1),
        )
        Notice.objects.create(title="Expired draft", body="Draft", expires_at=now - timedelta(days=1))
        self.create("communication/notices", {
            "title": "Active announcement", "body": "Current news", "published": True,
        })

        url = "/api/v1/communication/notices/?published=expired"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([notice["title"] for notice in response.json()["results"]], ["Expired announcement"])
        self.assertEqual(self.client.get(url + "&search=unknown").json()["count"], 0)

        self.client.force_authenticate(self.guardian)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([notice["title"] for notice in response.json()["results"]], ["Active announcement"])


    def test_guardian_metadata_and_targeted_notice(self):
        link = StudentGuardian.objects.get(student_id=self.student, parent=self.guardian)
        link.relationship = "mother"
        link.is_primary_contact = True
        link.save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            StudentGuardian.objects.create(
                student_id=self.student, parent=self.other_guardian, is_primary_contact=True
            )
        self.create("communication/notices", {
            "title": "Class A parents", "body": "Parent meeting", "published": True,
            "audience_roles": ["parent"], "sections": [self.section],
        })
        self.client.force_authenticate(self.guardian)
        notices = self.client.get("/api/v1/communication/notices/").json()["results"]
        self.assertEqual([notice["title"] for notice in notices], ["Class A parents"])
        self.client.force_authenticate(self.other_guardian)
        self.assertEqual(self.client.get("/api/v1/communication/notices/").json()["count"], 0)

    def test_routine_conflicts_and_staff_records(self):
        staff = StaffProfile.objects.create(user=self.teacher, joined_on=self.today)
        teacher = TeacherProfile.objects.create(staff=staff)
        subject = ClassSubject.objects.get(class_level_id=self.grade, subject_id=self.subject)
        fields = {"year_id": self.year, "class_subject": subject, "teacher": teacher, "weekday": 0}
        ClassRoutine.objects.create(section_id=self.section, minutes=(540, 585), **fields)
        ClassRoutine.objects.create(section_id=self.section, minutes=(585, 630), **fields)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ClassRoutine.objects.create(section_id=self.other_section, minutes=(550, 580), **fields)
        leave = LeaveRequest.objects.create(
            staff=staff, leave_type="medical", starts_on=self.today, ends_on=self.today, reason="Emergency"
        )
        decision = decide_leave(leave=leave, reviewer=self.admin, approve=True)
        self.assertEqual(decision.status, LeaveRequest.Status.APPROVED)
        StaffAttendance.objects.create(staff=staff, date=self.today, status="excused", recorded_by=self.admin)
        with self.assertRaises(IntegrityError), transaction.atomic():
            StaffAttendance.objects.create(staff=staff, date=self.today, status="present", recorded_by=self.admin)

    def test_promoting_preserves_previous_enrollment_and_is_idempotent(self):
        ClassLevel.objects.filter(pk=self.grade).update(rank=7)
        next_grade = self.create("academic/classes", {"name": "Grade 8", "rank": 8})
        start = self.today + timedelta(days=181)
        next_year = self.create("academic/years", {
            "name": "Next year", "starts_on": start, "ends_on": start + timedelta(days=160),
        })
        next_section = self.create("academic/sections", {"name": "A", "year": next_year, "grade": next_grade})
        path = f"/api/v1/enrollments/{self.enrollment}/promote/"
        payload = {"section": next_section, "joined_on": start, "decision": "promoted"}
        response = self.client.post(path, payload, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.client.post(path, payload, format="json").json()["id"], response.json()["id"])
        source = Enrollment.objects.get(pk=self.enrollment)
        self.assertFalse(source.is_active)
        self.assertEqual(source.section_id, self.section)
        self.assertEqual(source.outgoing_promotion.to_enrollment.year_id, next_year)

    def test_weighted_gpa_publication_and_locked_marks(self):
        scheme = GradingScheme.objects.create(name="Standard", version=1)
        GradeBand.objects.create(scheme=scheme, min_percent=80, letter="A", point=5)
        GradeBand.objects.create(scheme=scheme, min_percent=0, letter="F", point=0)
        session = self.create("exams/sessions", {
            "year": self.year, "class_level": self.grade, "title": "Term 1", "grading_scheme": scheme.pk,
        })
        second = self.create("academic/subjects", {"name": "English", "grade": self.grade})
        papers = []
        for subject, weight in ((self.subject, "2"), (second, "1")):
            papers.append(self.create("exams/schedule", {
                "title": "Term paper", "section": self.section, "subject": subject, "session": session,
                "scheduled_at": timezone.now(), "max_marks": "100", "pass_marks": "40", "weight": weight,
            }))
        calculate = f"/api/v1/exams/sessions/{session}/result/"
        payload = {"enrollment": self.enrollment, "publish": True}
        self.assertEqual(self.client.post(calculate, payload, format="json").status_code, 400)
        self.client.force_authenticate(self.teacher)
        marks = self.create("exams/results", {"exam": papers[0], "enrollment": self.enrollment, "marks": "90"})
        self.create("exams/results", {"exam": papers[1], "enrollment": self.enrollment, "status": "absent"})
        self.client.force_authenticate(self.admin)
        result = self.client.post(calculate, payload, format="json")
        self.assertEqual(result.status_code, 200, result.content)
        self.assertEqual(result.json()["gpa"], "3.33")
        self.assertFalse(result.json()["passed"])
        self.client.force_authenticate(self.teacher)
        change = self.client.patch(f"/api/v1/exams/results/{marks}/", {"marks": "88"}, format="json")
        self.assertEqual(change.status_code, 400, change.content)
        self.client.force_authenticate(self.guardian)
        self.assertEqual(self.client.get("/api/v1/exams/report-cards/").json()["count"], 1)
        self.assertEqual(self.client.get("/api/v1/exams/results/").json()["count"], 2)

    def test_fee_structure_refunds_and_identical_retry(self):
        self.client.force_authenticate(self.accountant)
        fee = self.create("fees/structures", {
            "year": self.year, "class_level": self.grade, "code": "TUITION-01",
            "description": "Tuition", "amount": "100", "default_due_on": self.today,
        })
        response = self.client.post("/api/v1/fees/invoices/issue/", {
            "fee": fee, "enrollment": self.enrollment, "reference": "ISSUED-01",
        }, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        invoice = response.json()["id"]
        payment = {"invoice": invoice, "reference": "SETTLED-01", "amount": Decimal("60"),
                   "received_on": self.today, "method": "cash", "idempotency_key": str(uuid4())}
        payment_id = self.create("fees/payments", payment)
        self.assertEqual(self.create("fees/payments", payment), payment_id)
        refund_url = f"/api/v1/fees/payments/{payment_id}/refund/"
        refund_data = {"reference": "REFUND-01", "amount": "20", "received_on": self.today}
        refund = self.client.post(refund_url, refund_data, format="json")
        self.assertEqual(refund.status_code, 200, refund.content)
        retry = self.client.post(refund_url, refund_data, format="json")
        self.assertEqual(retry.status_code, 200, retry.content)
        self.assertEqual(retry.json()["id"], refund.json()["id"])

        for url, data in (("/api/v1/fees/payments/", payment), (refund_url, refund_data)):
            with self.subTest(url=url):
                changed_date = {**data, "received_on": self.today - timedelta(days=1)}
                conflict = self.client.post(url, changed_date, format="json")
                self.assertEqual(conflict.status_code, 400, conflict.content)
                self.assertIn("reference", conflict.json())

        invoice_data = self.client.get(f"/api/v1/fees/invoices/{invoice}/").json()
        self.assertEqual((invoice_data["paid"], invoice_data["balance"]), ("40.00", "60.00"))
