from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from apps.academic.models import Section


class Student(models.Model):
    student_number = models.CharField(max_length=30, unique=True)
    full_name = models.CharField(max_length=150)
    date_of_birth = models.DateField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, blank=True, null=True, on_delete=models.SET_NULL, related_name="student_profile"
    )
    guardians = models.ManyToManyField(
        settings.AUTH_USER_MODEL, through="StudentGuardian", blank=True, related_name="wards"
    )

    class Meta:
        ordering = ("full_name", "id")

    def __str__(self):
        return self.full_name


class Enrollment(models.Model):
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name="enrollments")
    section = models.ForeignKey(Section, on_delete=models.PROTECT, related_name="enrollments")
    year = models.ForeignKey("academic.SchoolYear", on_delete=models.PROTECT, null=True, blank=True)
    admission = models.ForeignKey("Admission", on_delete=models.PROTECT, null=True, blank=True)
    roll_no = models.PositiveIntegerField(null=True, blank=True)
    joined_on = models.DateField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("student__full_name", "id")
        constraints = [
            models.UniqueConstraint(fields=("student", "section"), name="unique_student_section"),
            models.UniqueConstraint(fields=("section", "roll_no"), name="unique_roll_in_section"),
            models.UniqueConstraint(
                fields=("student", "year"),
                condition=Q(is_active=True, admission__isnull=False),
                name="one_active_admitted_enrollment_per_year",
            ),
            models.CheckConstraint(
                condition=Q(admission__isnull=True) | Q(year__isnull=False),
                name="admitted_enrollment_requires_year",
            ),
        ]

    def clean(self):
        super().clean()
        if self.section_id:
            if self.year_id and self.year_id != self.section.year_id:
                raise ValidationError({"year": "Use the section’s school year."})
            if self.joined_on and not self.section.year.starts_on <= self.joined_on <= self.section.year.ends_on:
                raise ValidationError({"joined_on": "Use a date in the section’s school year."})
        if self.admission_id and self.admission.student_id != self.student_id:
            raise ValidationError({"admission": "Choose an admission for this student."})
        if self.admission_id and self.joined_on and self.joined_on < self.admission.admitted_on:
            raise ValidationError({"joined_on": "The enrollment cannot predate the admission."})

    def __str__(self):
        return f"{self.student} · {self.section}"


class StudentGuardian(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    parent = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, db_column="user_id"
    )
    relationship = models.CharField(max_length=30, blank=True)
    is_primary_contact = models.BooleanField(default=False)

    class Meta:
        db_table = "students_student_guardians"
        unique_together = (("student", "parent"),)
        constraints = [
            models.UniqueConstraint(
                fields=("student",), condition=Q(is_primary_contact=True),
                name="one_primary_guardian_per_student",
            ),
        ]

    def clean(self):
        super().clean()
        if self.parent_id and self.parent.role != self.parent.Role.PARENT:
            raise ValidationError({"parent": "Choose a parent account."})


class Admission(models.Model):
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name="admissions")
    admission_no = models.CharField(max_length=40, unique=True)
    admitted_on = models.DateField()
    entry_year = models.ForeignKey("academic.SchoolYear", on_delete=models.PROTECT)
    entry_class = models.ForeignKey("academic.ClassLevel", on_delete=models.PROTECT)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    def __str__(self):
        return f"{self.admission_no} · {self.student}"


class AdmissionIntake(models.Model):
    year = models.ForeignKey("academic.SchoolYear", on_delete=models.PROTECT)
    class_level = models.ForeignKey("academic.ClassLevel", on_delete=models.PROTECT)
    is_open = models.BooleanField(default=False)

    class Meta:
        ordering = ("-year__starts_on", "class_level__name", "id")
        constraints = [
            models.UniqueConstraint(fields=("year", "class_level"), name="unique_admission_intake"),
        ]

    def __str__(self):
        return f"{self.year} / {self.class_level}"


class AdmissionApplication(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        VERIFIED = "verified", "Verified"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    TRANSITIONS = {
        Status.PENDING: (Status.VERIFIED, Status.REJECTED),
        Status.VERIFIED: (Status.APPROVED, Status.REJECTED),
    }

    intake = models.ForeignKey(AdmissionIntake, on_delete=models.PROTECT)
    full_name = models.CharField(max_length=150)
    date_of_birth = models.DateField()
    photo = models.BinaryField()
    photo_content_type = models.CharField(max_length=10)
    identity_number = models.CharField(max_length=40)
    guardian_name = models.CharField(max_length=150)
    guardian_phone = models.CharField(max_length=30)
    address = models.TextField(max_length=500)
    previous_school = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.PENDING)
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-submitted_at", "-id")

    @property
    def next_statuses(self):
        return self.TRANSITIONS.get(self.status, ())


class Promotion(models.Model):
    class Decision(models.TextChoices):
        PROMOTED = "promoted", "Promoted"
        REPEATED = "repeated", "Repeated"

    from_enrollment = models.OneToOneField(
        Enrollment, on_delete=models.PROTECT, related_name="outgoing_promotion"
    )
    to_enrollment = models.OneToOneField(
        Enrollment, on_delete=models.PROTECT, related_name="incoming_promotion"
    )
    decision = models.CharField(max_length=10, choices=Decision.choices)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    decided_at = models.DateTimeField(auto_now_add=True)
    remarks = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~Q(from_enrollment=F("to_enrollment")),
                name="promotion_links_distinct_enrollments",
            ),
        ]


StudentProfile = Student
