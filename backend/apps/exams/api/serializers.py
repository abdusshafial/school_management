from rest_framework import serializers

from django.utils import timezone

from common.permissions import Role

from apps.students.models import Enrollment

from ..models import Exam, ExamResult, ExamSession, Result


class ExamSerializer(serializers.ModelSerializer):
    section_label = serializers.StringRelatedField(source="section", read_only=True)
    subject_name = serializers.StringRelatedField(source="subject", read_only=True)
    label = serializers.StringRelatedField(source="*", read_only=True)

    class Meta:
        model = Exam
        fields = (
            "id", "label", "title", "section", "subject", "scheduled_at", "max_marks",
            "results_published", "section_label", "subject_name", "session", "pass_marks", "weight",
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
    exam_title = serializers.CharField(source="exam.title", read_only=True)
    student_name = serializers.StringRelatedField(source="enrollment.student", read_only=True)
    max_marks = serializers.DecimalField(source="exam.max_marks", max_digits=7, decimal_places=2, read_only=True)

    class Meta:
        model = Result
        fields = ("id", "exam", "enrollment", "marks", "status", "max_marks", "exam_title", "student_name")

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
    class Meta:
        model = ExamSession
        fields = ("id", "year", "class_level", "title", "grading_scheme")

    def validate(self, attrs):
        if self.instance and self.instance.papers.exists():
            for field in ("year", "class_level", "grading_scheme"):
                if field in attrs and attrs[field].pk != getattr(self.instance, field + "_id"):
                    raise serializers.ValidationError({field: "This field is fixed once a paper is scheduled."})
        return attrs


class ExamResultSerializer(serializers.ModelSerializer):
    student_name = serializers.StringRelatedField(source="enrollment.student", read_only=True)
    exam_title = serializers.CharField(source="session.title", read_only=True)

    class Meta:
        model = ExamResult
        fields = (
            "id", "session", "enrollment", "student_name", "exam_title", "total_marks", "gpa",
            "passed", "breakdown", "calculated_at", "published_at", "published_by",
        )
        read_only_fields = fields


class CalculateResultSerializer(serializers.Serializer):
    enrollment = serializers.PrimaryKeyRelatedField(queryset=Enrollment.objects.select_related("section"))
    publish = serializers.BooleanField(default=False)
