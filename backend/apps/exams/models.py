from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from apps.academic.models import Section, Subject
from apps.students.models import Enrollment


class Exam(models.Model):
    title = models.CharField(max_length=120)
    section = models.ForeignKey(Section, on_delete=models.PROTECT, related_name="exams")
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="exams")
    scheduled_at = models.DateTimeField()
    max_marks = models.DecimalField(max_digits=7, decimal_places=2)
    results_published = models.BooleanField(default=False)
    session = models.ForeignKey(
        "ExamSession", on_delete=models.PROTECT, null=True, blank=True, related_name="papers"
    )
    pass_marks = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    weight = models.DecimalField(max_digits=5, decimal_places=2, default=1)

    class Meta:
        ordering = ("-scheduled_at", "id")
        constraints = [
            models.CheckConstraint(condition=models.Q(max_marks__gt=0), name="positive_exam_max_marks"),
            models.CheckConstraint(
                condition=Q(pass_marks__gte=0, pass_marks__lte=F("max_marks"), weight__gt=0),
                name="paper_pass_marks_and_weight_valid",
            ),
            models.UniqueConstraint(
                fields=("session", "section", "subject"), name="unique_session_section_subject_paper"
            ),
        ]

    def clean(self):
        super().clean()
        if self.session_id and self.section_id:
            if (self.session.year_id, self.session.class_level_id) != (self.section.year_id, self.section.grade_id):
                raise ValidationError({"session": "Use a session for the section’s class and year."})
        if self.section_id and self.subject_id and self.subject.grade_id != self.section.grade_id:
            if not self.section.grade.curriculum.filter(pk=self.subject_id).exists():
                raise ValidationError({"subject": "Choose a subject in the section’s curriculum."})

    def __str__(self):
        return f"{self.title} � {self.section}"


class Result(models.Model):
    class Status(models.TextChoices):
        SCORED = "scored", "Scored"
        ABSENT = "absent", "Absent"

    exam = models.ForeignKey(Exam, on_delete=models.PROTECT, related_name="results")
    enrollment = models.ForeignKey(Enrollment, on_delete=models.PROTECT, related_name="results")
    marks = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.SCORED)
    entered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-exam__scheduled_at", "enrollment__student__full_name", "id")
        constraints = [
            models.UniqueConstraint(fields=("exam", "enrollment"), name="unique_exam_result"),
            models.CheckConstraint(
                condition=(
                    Q(status="absent", marks__isnull=True)
                    | Q(status="scored", marks__isnull=False, marks__gte=0)
                ),
                name="subject_marks_match_status",
            ),
        ]


class GradingScheme(models.Model):
    name = models.CharField(max_length=80)
    version = models.PositiveSmallIntegerField()
    locked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("name", "version"), name="unique_grading_scheme_version"),
        ]

    def __str__(self):
        return f"{self.name} v{self.version}"


class GradeBand(models.Model):
    scheme = models.ForeignKey(GradingScheme, on_delete=models.PROTECT, related_name="bands")
    min_percent = models.DecimalField(max_digits=5, decimal_places=2)
    letter = models.CharField(max_length=4)
    point = models.DecimalField(max_digits=4, decimal_places=2)

    class Meta:
        ordering = ("-min_percent",)
        constraints = [
            models.UniqueConstraint(fields=("scheme", "min_percent"), name="unique_grade_band_threshold"),
            models.CheckConstraint(
                condition=Q(min_percent__gte=0, min_percent__lte=100, point__gte=0),
                name="grade_band_values_valid",
            ),
        ]


class ExamSession(models.Model):
    year = models.ForeignKey("academic.SchoolYear", on_delete=models.PROTECT)
    class_level = models.ForeignKey("academic.ClassLevel", on_delete=models.PROTECT)
    title = models.CharField(max_length=120)
    grading_scheme = models.ForeignKey(GradingScheme, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("year", "class_level", "title"), name="unique_exam_session_per_year_class"),
        ]

    def __str__(self):
        return f"{self.title} · {self.class_level} · {self.year}"


class ExamResult(models.Model):
    session = models.ForeignKey(ExamSession, on_delete=models.PROTECT, related_name="results")
    enrollment = models.ForeignKey(Enrollment, on_delete=models.PROTECT, related_name="exam_results")
    total_marks = models.DecimalField(max_digits=10, decimal_places=2)
    gpa = models.DecimalField(max_digits=5, decimal_places=2)
    passed = models.BooleanField()
    breakdown = models.JSONField(default=list)
    calculated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("session", "enrollment"), name="unique_exam_session_result"),
            models.CheckConstraint(condition=Q(gpa__gte=0, total_marks__gte=0), name="exam_result_values_valid"),
        ]


ExamPaper = Exam
SubjectMarks = Result
