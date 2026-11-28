from django.utils import timezone
from rest_framework import serializers

from ..models import Attendance


class AttendanceSerializer(serializers.ModelSerializer):
    student_name = serializers.StringRelatedField(source="enrollment.student", read_only=True)

    class Meta:
        model = Attendance
        fields = ("id", "enrollment", "date", "status", "student_name")
        read_only_fields = fields


class AttendanceEntrySerializer(serializers.Serializer):
    enrollment = serializers.IntegerField(min_value=1)
    status = serializers.ChoiceField(choices=Attendance.Status.choices)


class BulkAttendanceSerializer(serializers.Serializer):
    section = serializers.IntegerField(min_value=1)
    date = serializers.DateField()
    entries = AttendanceEntrySerializer(many=True, allow_empty=False, max_length=1000)

    def validate_date(self, date):
        if date > timezone.localdate():
            raise serializers.ValidationError("Use today or an earlier date.")
        return date

    def validate_entries(self, entries):
        if len({entry["enrollment"] for entry in entries}) != len(entries):
            raise serializers.ValidationError("Enter each enrollment once.")
        return entries
