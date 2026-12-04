from django.utils import timezone
from rest_framework import serializers

from common.query import RecordIdField, SearchQuery

from ..models import Attendance


class AttendanceSerializer(serializers.ModelSerializer):
    student_name = serializers.StringRelatedField(source="enrollment.student", read_only=True)
    student_number = serializers.CharField(source="enrollment.student.student_number", read_only=True)
    section_label = serializers.StringRelatedField(source="enrollment.section", read_only=True)

    class Meta:
        model = Attendance
        fields = ("id", "enrollment", "date", "status", "student_name", "student_number", "section_label")
        read_only_fields = fields


class AttendanceRegisterSerializer(serializers.Serializer):
    section = RecordIdField()
    date = serializers.DateField()

    def validate_date(self, date):
        if date > timezone.localdate():
            raise serializers.ValidationError("Use today or an earlier date.")
        return date


class AttendanceHistoryQuery(SearchQuery):
    section = RecordIdField(required=False)
    status = serializers.ChoiceField(choices=Attendance.Status.choices, required=False)
    date = serializers.DateField(required=False)
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)

    def validate(self, attrs):
        if "date_from" in attrs and "date_to" in attrs and attrs["date_from"] > attrs["date_to"]:
            raise serializers.ValidationError({"date_to": "Choose the start date or a later date."})
        return attrs


class AttendanceEntrySerializer(serializers.Serializer):
    enrollment = RecordIdField()
    status = serializers.ChoiceField(choices=Attendance.Status.choices)


class BulkAttendanceSerializer(AttendanceRegisterSerializer):
    entries = AttendanceEntrySerializer(many=True, allow_empty=False, max_length=1000)

    def validate_entries(self, entries):
        if len({entry["enrollment"] for entry in entries}) != len(entries):
            raise serializers.ValidationError("Enter each enrollment once.")
        return entries
