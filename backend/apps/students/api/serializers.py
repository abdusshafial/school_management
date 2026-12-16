from django.utils import timezone
from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from apps.accounts.models import PortalRole, User

from apps.academic.models import Section
from common.query import RecordIdField, SearchQuery

from ..models import Enrollment, Promotion, Student


class StudentListQuery(SearchQuery):
    class_id = RecordIdField(required=False)
    section_id = RecordIdField(required=False)
    year_id = RecordIdField(required=False)
    active = serializers.BooleanField(required=False)


class StudentSerializer(serializers.ModelSerializer):
    placement = serializers.JSONField(read_only=True, allow_null=True)
    user = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role=User.Role.STUDENT, is_active=True, is_superuser=False),
        allow_null=True,
        required=False,
        validators=[UniqueValidator(queryset=Student.objects.all())],
    )
    guardians = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role=User.Role.PARENT, is_active=True, is_superuser=False),
        many=True,
        required=False,
    )

    class Meta:
        model = Student
        fields = ("id", "student_number", "full_name", "date_of_birth", "is_active", "user", "guardians", "placement")

    def validate_date_of_birth(self, date):
        if date and date > timezone.localdate():
            raise serializers.ValidationError("Use a date in the past.")
        return date

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if self.context["request"].user.school_role not in (PortalRole.ADMIN, PortalRole.REGISTRAR):
            for key in ("date_of_birth", "user", "guardians"):
                data.pop(key)
        return data


class EnrollmentSerializer(serializers.ModelSerializer):
    student_name = serializers.StringRelatedField(source="student", read_only=True)
    student_number = serializers.CharField(source="student.student_number", read_only=True)
    section_label = serializers.StringRelatedField(source="section", read_only=True)

    class Meta:
        model = Enrollment
        fields = (
            "id", "student", "section", "joined_on", "is_active", "student_name", "section_label",
            "year", "admission", "roll_no", "student_number",
        )
        read_only_fields = ("year",)

    def validate(self, attrs):
        section = attrs.get("section", getattr(self.instance, "section", None))
        joined = attrs.get("joined_on", getattr(self.instance, "joined_on", None))
        if not section.year.starts_on <= joined <= section.year.ends_on:
            raise serializers.ValidationError({"joined_on": "The join date must fall within the school year."})
        student = attrs.get("student", getattr(self.instance, "student", None))
        admission = attrs.get("admission", getattr(self.instance, "admission", None))
        if admission and (admission.student_id != student.pk or admission.admitted_on > joined):
            raise serializers.ValidationError({"admission": "Choose this student's admission dated on or before enrollment."})
        if self.instance:
            if "joined_on" in attrs and joined != self.instance.joined_on:
                raise serializers.ValidationError({"joined_on": "The join date is fixed after enrollment."})
            for field in ("student", "section"):
                if field in attrs and attrs[field].pk != getattr(self.instance, f"{field}_id"):
                    raise serializers.ValidationError({field: "Create a new enrollment to change this field."})
        return attrs


class PromotionRequestSerializer(serializers.Serializer):
    section = serializers.PrimaryKeyRelatedField(queryset=Section.objects.select_related("year", "grade"))
    joined_on = serializers.DateField()
    decision = serializers.ChoiceField(choices=Promotion.Decision.choices)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=1000)


class BulkPromotionRequestSerializer(PromotionRequestSerializer):
    enrollment_ids = serializers.ListField(
        child=RecordIdField(), allow_empty=False, max_length=100
    )

    def validate_enrollment_ids(self, ids):
        if len(set(ids)) != len(ids):
            raise serializers.ValidationError("Include each enrollment only once.")
        return ids
