from decimal import Decimal, ROUND_HALF_UP

from rest_framework import serializers

from django.utils import timezone

from common.permissions import Role
from common.query import RecordIdField, SearchQuery

from apps.academic.models import Subject

from apps.students.models import Enrollment

from ..models import Exam, ExamResult, ExamSession, GradeBand, GradingScheme, Result
from ..report_cards import cumulative_grade


class ExamSerializer(serializers.ModelSerializer):
    section_label = serializers.StringRelatedField(source="section", read_only=True)
    subject_name = serializers.StringRelatedField(source="subject", read_only=True)
    label = serializers.StringRelatedField(source="*", read_only=True)
    session_title = serializers.CharField(source="session.title", read_only=True, default=None)

    class Meta:
        model = Exam
        fields = (
            "id", "label", "title", "section", "subject", "scheduled_at", "max_marks",
            "results_published", "section_label", "subject_name", "session", "session_title", "pass_marks", "weight",
        )

    def validate(self, attrs):
        exam = self.instance
        section = attrs.get("section", getattr(exam, "section", None))
        subject = attrs.get("subject", getattr(exam, "subject", None))
        maximum = attrs.get("max_marks", getattr(exam, "max_marks", None))
        if section.grade_id != subject.grade_id and not section.grade.curriculum.filter(pk=subject.pk).exists():
            raise serializers.ValidationError({"subject": "Choose a subject for this section's class."})
        session = attrs.get("session", getattr(exam, "session", None))
        pass_marks = attrs.get("pass_marks", getattr(exam, "pass_marks", 0))
        weight = attrs.get("weight", getattr(exam, "weight", 1))
        if session and (session.year_id, session.class_level_id) != (section.year_id, section.grade_id):
            raise serializers.ValidationError({"session": "Use an exam session for the section’s class and year."})
        if session and "scheduled_at" in attrs and not (
            section.year.starts_on <= timezone.localdate(attrs["scheduled_at"]) <= section.year.ends_on
        ):
            raise serializers.ValidationError({"scheduled_at": "Use a date inside the exam's school year."})
        if session and attrs.get("results_published", False):
            raise serializers.ValidationError({"results_published": "Publish an exam session's aggregate result instead."})
        if not 0 <= pass_marks <= maximum or weight <= 0:
            raise serializers.ValidationError("Check the pass marks and weight.")
        if maximum <= 0:
            raise serializers.ValidationError({"max_marks": "Set a positive maximum."})
        if exam:
            for key, value in (("section", section), ("subject", subject), ("max_marks", maximum), ("session", session), ("pass_marks", pass_marks), ("weight", weight)):
                if value != getattr(exam, key):
                    raise serializers.ValidationError({key: "This field is fixed after the exam is created."})
        return attrs


class ResultSerializer(serializers.ModelSerializer):
    status = serializers.ChoiceField(choices=(Result.Status.SCORED, Result.Status.ABSENT), required=False)
    exam_title = serializers.CharField(source="exam.title", read_only=True)
    student_name = serializers.StringRelatedField(source="enrollment.student", read_only=True)
    max_marks = serializers.DecimalField(source="exam.max_marks", max_digits=7, decimal_places=2, read_only=True)

    class Meta:
        model = Result
        fields = ("id", "exam", "enrollment", "marks", "status", "max_marks", "exam_title", "student_name", "observation")

    def save(self, **kwargs):
        return super().save(entered_by=self.context["request"].user, updated_at=timezone.now(), **kwargs)

    def validate(self, attrs):
        result = self.instance
        exam = attrs.get("exam", getattr(result, "exam", None))
        enrollment = attrs.get("enrollment", getattr(result, "enrollment", None))
        marks = attrs.get("marks", getattr(result, "marks", None))
        user = self.context["request"].user
        if user.school_role == Role.TEACHER and not exam.section.teachers.filter(pk=user.pk).exists():
            raise serializers.ValidationError({"exam": "Choose an exam for your assigned section."})
        if exam.section_id != enrollment.section_id:
            raise serializers.ValidationError({"enrollment": "Choose a student enrolled in the exam section."})
        status = attrs.get("status", getattr(result, "status", Result.Status.SCORED))
        if status == Result.Status.ABSENT and marks is not None:
            raise serializers.ValidationError({"marks": "Clear the mark when recording an absence."})
        if status == Result.Status.SCORED and (marks is None or not 0 <= marks <= exam.max_marks):
            raise serializers.ValidationError({"marks": f"Enter a mark between 0 and {exam.max_marks}."})
        if result and (exam.pk != result.exam_id or enrollment.pk != result.enrollment_id):
            raise serializers.ValidationError("The exam and enrollment are fixed after a result is entered.")
        return attrs


class ExamSessionSerializer(serializers.ModelSerializer):
    label = serializers.StringRelatedField(source="*", read_only=True)
    year_name = serializers.CharField(source="year.name", read_only=True)
    class_name = serializers.CharField(source="class_level.name", read_only=True)
    scheme_name = serializers.StringRelatedField(source="grading_scheme", read_only=True)
    class Meta:
        model = ExamSession
        fields = ("id", "year", "class_level", "title", "grading_scheme", "label", "year_name", "class_name", "scheme_name")

    def validate(self, attrs):
        scheme = attrs.get("grading_scheme")
        if scheme and (
            not scheme.bands.filter(min_percent=0).exists() or not scheme.bands.filter(point__gt=0).exists()
        ):
            raise serializers.ValidationError({"grading_scheme": "Add a 0% band and at least one positive grade point."})
        if self.instance and self.instance.papers.exists():
            for field in ("year", "class_level", "grading_scheme"):
                if field in attrs and attrs[field].pk != getattr(self.instance, field + "_id"):
                    raise serializers.ValidationError({field: "This field is fixed once a paper is scheduled."})
        return attrs


class ReportCardQuery(SearchQuery):
    status = serializers.ChoiceField(choices=("draft", "published"), required=False)
    session = RecordIdField(required=False)


class ExamResultSerializer(serializers.ModelSerializer):
    student_name = serializers.StringRelatedField(source="enrollment.student", read_only=True)
    student_number = serializers.CharField(source="enrollment.student.student_number", read_only=True)
    roll_no = serializers.IntegerField(source="enrollment.roll_no", read_only=True)
    exam_title = serializers.CharField(source="session.title", read_only=True)
    year_name = serializers.CharField(source="session.year.name", read_only=True)
    section_label = serializers.StringRelatedField(source="enrollment.section", read_only=True)
    percentage = serializers.SerializerMethodField()

    class Meta:
        model = ExamResult
        fields = (
            "id", "session", "enrollment", "student_name", "student_number", "roll_no", "exam_title", "total_marks", "gpa",
            "passed", "breakdown", "percentage", "calculated_at", "published_at", "published_by", "year_name", "section_label",
        )
        read_only_fields = fields

    def get_percentage(self, result):
        numeric_rows = [row for row in result.breakdown if row.get("mode") != "rating"]
        maximum = sum((Decimal(row["max_marks"]) for row in numeric_rows), Decimal(0))
        if not maximum:
            return None
        marks = sum((Decimal(row["marks"] or "0") for row in numeric_rows), Decimal(0))
        value = (marks * 100 / maximum).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return str(value)


class CalculateResultSerializer(serializers.Serializer):
    enrollment = serializers.PrimaryKeyRelatedField(queryset=Enrollment.objects.select_related("section"))
    publish = serializers.BooleanField(default=False)


class ReportCardDetailSerializer(ExamResultSerializer):
    breakdown = serializers.SerializerMethodField()
    cgpa = serializers.SerializerMethodField()
    roll_no = serializers.IntegerField(source="enrollment.roll_no", read_only=True)
    grading_scale = serializers.StringRelatedField(source="session.grading_scheme", read_only=True)

    class Meta(ExamResultSerializer.Meta):
        fields = (*ExamResultSerializer.Meta.fields, "roll_no", "grading_scale", "cgpa")

    def get_cgpa(self, result):
        return cumulative_grade(result)

    def get_breakdown(self, result):
        legacy_ids = {item["subject"] for item in result.breakdown if not item.get("subject_name")}
        subjects = Subject.objects.in_bulk(legacy_ids)
        return [
            {**item, "subject_name": (
                item.get("subject_name") or getattr(subjects.get(item["subject"]), "name", "Subject")
            )}
            for item in result.breakdown
        ]


class MarksSheetQuery(serializers.Serializer):
    paper = RecordIdField()


class MarksEntrySerializer(serializers.Serializer):
    enrollment = RecordIdField()
    status = serializers.ChoiceField(choices=(Result.Status.SCORED, Result.Status.ABSENT))
    marks = serializers.DecimalField(
        max_digits=7, decimal_places=2, min_value=0, allow_null=True, default=None
    )

    def validate(self, attrs):
        if (attrs["status"] == Result.Status.SCORED) != (attrs["marks"] is not None):
            raise serializers.ValidationError({"marks": "Enter marks for a score and leave absent marks blank."})
        return attrs


class MarksSheetSubmitSerializer(MarksSheetQuery):
    entries = MarksEntrySerializer(many=True, allow_empty=False, max_length=1000)

    def validate_entries(self, entries):
        if len({entry["enrollment"] for entry in entries}) != len(entries):
            raise serializers.ValidationError("Enter each student once.")
        return entries


class GradingSchemeSerializer(serializers.ModelSerializer):
    label = serializers.StringRelatedField(source="*", read_only=True)

    class Meta:
        model = GradingScheme
        fields = ("id", "name", "version", "label", "locked_at")
        read_only_fields = ("locked_at",)


class GradeBandSerializer(serializers.ModelSerializer):
    min_percent = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100)
    point = serializers.DecimalField(max_digits=4, decimal_places=2, min_value=0)
    scheme_name = serializers.StringRelatedField(source="scheme", read_only=True)

    class Meta:
        model = GradeBand
        fields = ("id", "scheme", "scheme_name", "min_percent", "letter", "point")

    def validate(self, attrs):
        if self.instance and "scheme" in attrs and self.instance.scheme_id != attrs["scheme"].pk:
            raise serializers.ValidationError({"scheme": "Choose a new band to change its grading scale."})
        return attrs
