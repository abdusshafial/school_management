from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import IntegerRangeField, RangeOperators
from django.core.exceptions import ValidationError
from django.db import models


class SchoolYear(models.Model):
    name = models.CharField(max_length=30, unique=True)
    starts_on = models.DateField()
    ends_on = models.DateField()

    class Meta:
        ordering = ("-starts_on", "id")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_on__gte=models.F("starts_on")), name="school_year_valid_dates"
            )
        ]

    def __str__(self):
        return self.name


class ClassLevel(models.Model):
    name = models.CharField(max_length=60, unique=True)
    rank = models.PositiveSmallIntegerField(unique=True, null=True, blank=True)
    curriculum = models.ManyToManyField("Subject", through="ClassSubject", blank=True)

    class Meta:
        ordering = ("name", "id")

    def __str__(self):
        return self.name


class Section(models.Model):
    year = models.ForeignKey(SchoolYear, on_delete=models.PROTECT, related_name="sections")
    grade = models.ForeignKey(ClassLevel, on_delete=models.PROTECT, related_name="sections")
    name = models.CharField(max_length=40)
    teachers = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="teaching_sections", blank=True)

    class Meta:
        ordering = ("-year__starts_on", "grade__name", "name", "id")
        constraints = [
            models.UniqueConstraint(fields=("year", "grade", "name"), name="unique_year_class_section")
        ]

    def __str__(self):
        return f"{self.grade} {self.name} · {self.year}"


class Subject(models.Model):
    grade = models.ForeignKey(ClassLevel, on_delete=models.PROTECT, related_name="subjects")
    name = models.CharField(max_length=80)
    code = models.CharField(max_length=20, unique=True, null=True, blank=True)

    class Meta:
        ordering = ("name", "id")
        constraints = [models.UniqueConstraint(fields=("grade", "name"), name="unique_class_subject")]

    def __str__(self):
        return self.name


class ClassSubject(models.Model):
    class_level = models.ForeignKey(ClassLevel, on_delete=models.PROTECT)
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("class_level", "subject"), name="unique_curriculum_subject"
            ),
        ]

    def __str__(self):
        return f"{self.class_level} · {self.subject}"


class ClassRoutine(models.Model):
    year = models.ForeignKey(SchoolYear, on_delete=models.PROTECT)
    section = models.ForeignKey(Section, on_delete=models.PROTECT, related_name="routine")
    class_subject = models.ForeignKey(ClassSubject, on_delete=models.PROTECT)
    teacher = models.ForeignKey("accounts.TeacherProfile", on_delete=models.PROTECT)
    weekday = models.PositiveSmallIntegerField()  # Monday=0, Sunday=6
    minutes = IntegerRangeField()  # Half-open interval of local minutes since midnight.

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(weekday__lte=6), name="routine_weekday_valid"),
            models.CheckConstraint(
                condition=models.Q(minutes__isempty=False, minutes__contained_by=(0, 1440)),
                name="routine_minutes_valid",
            ),
            ExclusionConstraint(
                name="routine_section_no_overlap",
                expressions=[
                    ("section", RangeOperators.EQUAL),
                    ("weekday", RangeOperators.EQUAL),
                    ("minutes", RangeOperators.OVERLAPS),
                ],
            ),
            ExclusionConstraint(
                name="routine_teacher_no_overlap",
                expressions=[
                    ("year", RangeOperators.EQUAL),
                    ("teacher", RangeOperators.EQUAL),
                    ("weekday", RangeOperators.EQUAL),
                    ("minutes", RangeOperators.OVERLAPS),
                ],
            ),
        ]

    def clean(self):
        super().clean()
        if self.section_id and self.year_id and self.section.year_id != self.year_id:
            raise ValidationError({"year": "Use the section’s school year."})
        if self.section_id and self.class_subject_id and self.section.grade_id != self.class_subject.class_level_id:
            raise ValidationError({"class_subject": "Choose a subject in the section’s curriculum."})


AcademicYear = SchoolYear
