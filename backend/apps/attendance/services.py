from django.db import transaction
from django.db.models import Exists, OuterRef, Q, Subquery
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from apps.academic.models import Section
from apps.students.models import Enrollment
from common.permissions import Role

from .models import Attendance


def attendance_section(user, section, date, *, lock=False):
    sections = Section.objects.select_related("year")
    if lock:
        sections = sections.select_for_update(of=("self",))
    if user.school_role == Role.TEACHER:
        sections = sections.filter(teachers=user)
    selected = sections.filter(pk=section).first()
    if selected is None:
        raise NotFound("Section is unavailable.")
    if not selected.year.starts_on <= date <= selected.year.ends_on:
        raise ValidationError({"date": "The date must fall within the section's school year."})
    return selected


def eligible_enrollments(section, date):
    prior_record = Attendance.objects.filter(enrollment_id=OuterRef("pk"), date=date)
    return Enrollment.objects.filter(section=section, joined_on__lte=date).filter(
        Q(is_active=True, student__is_active=True)
        | Q(outgoing_promotion__to_enrollment__joined_on__gt=date)
        | Exists(prior_record)
    )


def attendance_register(*, user, section, date):
    selected = attendance_section(user, section, date)
    statuses = Attendance.objects.filter(enrollment_id=OuterRef("pk"), date=date).values("status")
    enrollments = eligible_enrollments(selected, date).annotate(
        register_status=Subquery(statuses[:1])
    ).order_by("roll_no", "student__full_name", "pk").values_list(
        "pk", "student__full_name", "student__student_number", "roll_no", "register_status",
    )
    summary = dict.fromkeys((*Attendance.Status.values, "unmarked"), 0)
    rows = []
    for enrollment, name, number, roll_no, status in enrollments:
        summary[status or "unmarked"] += 1
        rows.append({
            "enrollment": enrollment, "student_name": name, "student_number": number,
            "roll_no": roll_no, "status": status,
        })
    return {"section": section, "date": date, "rows": rows, "summary": {**summary, "total": len(rows)}}


@transaction.atomic
def save_attendance(*, user, section, date, entries):
    selected = attendance_section(user, section, date, lock=True)
    ids = {entry["enrollment"] for entry in entries}
    if eligible_enrollments(selected, date).filter(pk__in=ids).count() != len(ids):
        raise ValidationError({"entries": "Choose eligible enrollments for this section and date."})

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
