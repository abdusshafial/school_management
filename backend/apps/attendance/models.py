from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.db.models import F, Q

from apps.students.models import Enrollment


class Attendance(models.Model):
    class Status(models.TextChoices):
        PRESENT = "present", "Present"
        ABSENT = "absent", "Absent"
        LATE = "late", "Late"
        EXCUSED = "excused", "Excused"

    enrollment = models.ForeignKey(Enrollment, on_delete=models.PROTECT, related_name="attendance")
    date = models.DateField(db_index=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True
    )
    updated_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status)

    class Meta:
        ordering = ("-date", "enrollment__student__full_name", "id")
        constraints = [
            models.UniqueConstraint(fields=("enrollment", "date"), name="unique_daily_attendance")
        ]


class StaffAttendance(models.Model):
    staff = models.ForeignKey("accounts.StaffProfile", on_delete=models.PROTECT, related_name="attendance")
    date = models.DateField(db_index=True)
    status = models.CharField(max_length=12, choices=Attendance.Status.choices)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    checked_out_at = models.DateTimeField(null=True, blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("staff", "date"), name="unique_daily_staff_attendance"),
            models.CheckConstraint(
                condition=(
                    Q(checked_out_at__isnull=True)
                    | Q(checked_in_at__isnull=False, checked_out_at__gte=F("checked_in_at"))
                ),
                name="staff_attendance_times_valid",
            ),
        ]

    def clean(self):
        super().clean()
        if not self.staff_id or not self.date:
            return
        if self.date > timezone.localdate() or (
            self.staff.joined_on and self.date < self.staff.joined_on
        ) or (self.staff.ended_on and self.date > self.staff.ended_on):
            raise ValidationError({"date": "Use an employment date on or before today."})
        if self.checked_in_at and timezone.localdate(self.checked_in_at) != self.date:
            raise ValidationError({"checked_in_at": "Check-in must be on the attendance date."})


StudentAttendance = Attendance
