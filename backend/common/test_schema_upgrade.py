from datetime import date

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from django.utils import timezone


class ExistingDataUpgradeTests(TransactionTestCase):
    legacy = (
        ("accounts", "0001_initial"),
        ("academic", "0002_initial"),
        ("students", "0001_initial"),
        ("attendance", "0001_initial"),
        ("exams", "0001_initial"),
        ("fees", "0001_initial"),
        ("communication", "0001_initial"),
    )

    def test_upgrading_live_tables_preserves_rows_and_links(self):
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        try:
            executor.migrate(self.legacy)
            old = executor.loader.project_state(self.legacy).apps
            User = old.get_model("accounts", "User")
            parent = User.objects.create(username="old-parent", role="guardian")
            manager = User.objects.create(username="old-admin", role="admin")
            root = User.objects.create(username="old-root", role="student", is_staff=True, is_superuser=True)
            student = old.get_model("students", "Student").objects.create(student_number="201",
                                                                         full_name="Existing student")
            student.guardians.add(parent)
            today = date(2025, 6, 1)
            year = old.get_model("academic", "SchoolYear").objects.create(
                name="2025", starts_on=date(2025, 1, 1), ends_on=date(2025, 12, 31)
            )
            grade = old.get_model("academic", "ClassLevel").objects.create(name="7")
            section = old.get_model("academic", "Section").objects.create(name="A", year=year, grade=grade)
            subject = old.get_model("academic", "Subject").objects.create(name="English", grade=grade)
            enrollment = old.get_model("students", "Enrollment").objects.create(
                student=student, joined_on=today, section=section
            )
            attendance = old.get_model("attendance", "Attendance").objects.create(
                enrollment=enrollment, date=today, status="present"
            )
            exam = old.get_model("exams", "Exam").objects.create(
                title="Prior exam", section=section, subject=subject, scheduled_at=timezone.now(), max_marks=100
            )
            marks = old.get_model("exams", "Result").objects.create(exam=exam, enrollment=enrollment, marks=71)
            invoice = old.get_model("fees", "Invoice").objects.create(
                reference="I-1", enrollment=enrollment, description="Tuition", total=100, due_on=today
            )
            Payment = old.get_model("fees", "Payment")
            payments = [Payment.objects.create(
                invoice=invoice, reference=f"P-{number}", amount=10, received_on=today, method="cash"
            ).pk for number in range(2)]
            notice = old.get_model("communication", "Notice").objects.create(
                title="Existing notice", body="Terms", audience="guardian", published=True
            )

            executor = MigrationExecutor(connection)
            executor.migrate(latest)
            new = executor.loader.project_state(latest).apps
            users = new.get_model("accounts", "User").objects
            self.assertEqual(users.get(pk=parent.pk).role, "parent")
            self.assertEqual(users.get(pk=manager.pk).role, "principal")
            self.assertEqual(users.get(pk=root.pk).role, "superadmin")
            self.assertTrue(new.get_model("accounts", "ParentProfile").objects.filter(user_id=parent.pk).exists())
            self.assertTrue(new.get_model("students", "StudentGuardian").objects.filter(
                student_id=student.pk, parent_id=parent.pk
            ).exists())
            self.assertEqual(new.get_model("students", "Enrollment").objects.get(pk=enrollment.pk).year_id, year.pk)
            self.assertTrue(new.get_model("academic", "ClassSubject").objects.filter(
                subject_id=subject.pk, class_level_id=grade.pk
            ).exists())
            self.assertEqual(new.get_model("attendance", "Attendance").objects.get(pk=attendance.pk).date, today)
            self.assertEqual(new.get_model("exams", "Result").objects.get(pk=marks.pk).marks, 71)
            keys = list(new.get_model("fees", "Payment").objects.filter(pk__in=payments).values_list(
                "idempotency_key", flat=True
            ))
            self.assertEqual(len(set(keys)), 2)
            self.assertNotIn(None, keys)
            self.assertEqual(new.get_model("communication", "Notice").objects.get(pk=notice.pk).published_at,
                             notice.created_at)
        finally:
            MigrationExecutor(connection).migrate(latest)
