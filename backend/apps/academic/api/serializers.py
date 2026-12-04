from django.db import transaction
from rest_framework import serializers

from apps.accounts.models import PortalRole, User

from ..models import ClassLevel, ClassSubject, SchoolYear, Section, Subject


class SchoolYearSerializer(serializers.ModelSerializer):
    class Meta:
        model = SchoolYear
        fields = ("id", "name", "starts_on", "ends_on")

    def validate(self, attrs):
        starts = attrs.get("starts_on", getattr(self.instance, "starts_on", None))
        ends = attrs.get("ends_on", getattr(self.instance, "ends_on", None))
        if ends < starts:
            raise serializers.ValidationError({"ends_on": "Use a date on or after the start date."})
        if self.instance and (starts, ends) != (self.instance.starts_on, self.instance.ends_on):
            if self.instance.sections.filter(enrollments__isnull=False).exists():
                raise serializers.ValidationError("School year dates are fixed once students enroll.")
        return attrs


class ClassLevelSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClassLevel
        fields = ("id", "name", "rank")


class SectionSerializer(serializers.ModelSerializer):
    label = serializers.StringRelatedField(source="*", read_only=True)
    year_starts_on = serializers.DateField(source="year.starts_on", read_only=True)
    year_ends_on = serializers.DateField(source="year.ends_on", read_only=True)
    teachers = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role=User.Role.TEACHER, is_active=True, is_superuser=False),
        many=True,
        required=False,
    )

    class Meta:
        model = Section
        fields = ("id", "label", "year", "grade", "name", "teachers", "year_starts_on", "year_ends_on")

    def validate(self, attrs):
        if self.instance:
            for field in ("year", "grade"):
                if field in attrs and attrs[field].pk != getattr(self.instance, f"{field}_id"):
                    raise serializers.ValidationError({field: "Create a new section to change this field."})
        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if self.context["request"].user.school_role not in (PortalRole.ADMIN, PortalRole.REGISTRAR):
            data.pop("teachers")
        return data


class SubjectSerializer(serializers.ModelSerializer):
    class_label = serializers.StringRelatedField(source="grade", read_only=True)

    class Meta:
        model = Subject
        fields = ("id", "name", "grade", "class_label", "code")

    def validate_grade(self, grade):
        if self.instance and self.instance.grade_id != grade.pk:
            raise serializers.ValidationError("Create a new subject to change its class.")
        return grade

    @transaction.atomic
    def create(self, validated_data):
        subject = super().create(validated_data)
        ClassSubject.objects.get_or_create(class_level=subject.grade, subject=subject)
        return subject
