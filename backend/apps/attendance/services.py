from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from apps.academic.models import Section
from apps.students.models import Enrollment
from common.permissions import Role

from .models import Attendance


@transaction.atomic
def save_attendance(*, user, section, date, entries):
    sections = Section.objects.select_related("year").select_for_update(of=("self",))
    if user.school_role == Role.TEACHER:
        sections = sections.filter(teachers=user)
    selected = sections.filter(pk=section).first()
    if selected is None:
        raise NotFound("Section is unavailable.")
    if not selected.year.starts_on <= date <= selected.year.ends_on:
        raise ValidationError({"date": "The date must fall within the section's school year."})

    ids = {entry["enrollment"] for entry in entries}
    eligible = Enrollment.objects.filter(
        id__in=ids, section=selected, is_active=True, student__is_active=True, joined_on__lte=date
    )
    if eligible.count() != len(ids):
        raise ValidationError({"entries": "Choose active enrollments in this section on the selected date."})

    recorded_at = timezone.now()
    Attendance.objects.bulk_create(
        [
            Attendance(enrollment_id=entry["enrollment"], date=date, status=entry["status"],
                       recorded_by=user, updated_at=recorded_at)
            for entry in entries
        ],
        update_conflicts=True,
        update_fields=["status", "recorded_by", "updated_at"],
        unique_fields=["enrollment", "date"],
    )
    return len(entries)
