from django.db import transaction
from rest_framework.exceptions import ValidationError

from apps.academic.models import ClassLevel, SchoolYear

from .models import Enrollment, Promotion, Student


@transaction.atomic
def save_enrollment(serializer):
    previous = serializer.instance
    data = serializer.validated_data
    student = data.get("student", getattr(previous, "student", None))
    section = data.get("section", getattr(previous, "section", None))
    active = data.get("is_active", getattr(previous, "is_active", True))
    Student.objects.select_for_update().get(pk=student.pk)
    if active and (previous is None or not previous.is_active):
        current = Enrollment.objects.filter(student=student, section__year=section.year, is_active=True)
        if current.exists():
            raise ValidationError({"section": "The student already has an active enrollment for this year."})
    return serializer.save(year=section.year)


@transaction.atomic
def promote_student(*, source, section, joined_on, decision, decided_by, remarks=""):
    student = Student.objects.select_for_update().get(pk=source.student_id)
    source = Enrollment.objects.select_for_update().get(pk=source.pk)
    existing = Promotion.objects.filter(from_enrollment=source).select_related("to_enrollment").first()
    if existing:
        if (existing.to_enrollment.section_id, existing.to_enrollment.joined_on, existing.decision) == (
            section.pk, joined_on, decision
        ):
            return existing
        raise ValidationError("This enrollment already has a promotion decision.")

    next_year = SchoolYear.objects.filter(starts_on__gt=source.section.year.ends_on).order_by("starts_on", "pk").first()
    if next_year is None or section.year_id != next_year.pk:
        raise ValidationError({"section": "Choose a section in the next academic year."})
    if not section.year.starts_on <= joined_on <= section.year.ends_on:
        raise ValidationError({"joined_on": "Use a date in the target school year."})
    if Enrollment.objects.filter(student=student, section__year=section.year).exists():
        raise ValidationError({"section": "The student already has an enrollment for the target year."})

    if decision == Promotion.Decision.REPEATED:
        valid_class = section.grade_id == source.section.grade_id
    elif decision == Promotion.Decision.PROMOTED:
        current_rank = source.section.grade.rank
        next_class = None if current_rank is None else ClassLevel.objects.filter(
            rank__gt=current_rank
        ).order_by("rank").first()
        valid_class = next_class is not None and section.grade_id == next_class.pk
    else:
        raise ValidationError({"decision": "Choose promoted or repeated."})
    if not valid_class:
        raise ValidationError({"section": "Choose the class that follows the promotion decision and configured ranks."})

    target = Enrollment.objects.create(
        student=student, admission=source.admission, section=section, year=section.year, joined_on=joined_on
    )
    if source.is_active:
        source.is_active = False
        source.save(update_fields=("is_active",))
    return Promotion.objects.create(
        from_enrollment=source, to_enrollment=target, decision=decision, decided_by=decided_by, remarks=remarks
    )


@transaction.atomic
def bulk_promote_students(*, enrollment_ids, **promotion_fields):
    sources = Enrollment.objects.in_bulk(enrollment_ids)
    missing = sorted(set(enrollment_ids) - sources.keys())
    if missing:
        raise ValidationError({"enrollment_ids": f"Unknown enrollments: {', '.join(map(str, missing))}."})
    student_ids = {source.student_id for source in sources.values()}
    if len(student_ids) != len(sources):
        raise ValidationError({"enrollment_ids": "Choose one source enrollment per student."})

    # Use the same student-first lock order as single promotion and enrollment writes.
    list(Student.objects.filter(pk__in=student_ids).order_by("pk").select_for_update().values_list("pk", flat=True))
    promotions = []
    for enrollment_id in enrollment_ids:
        try:
            promotions.append(promote_student(source=sources[enrollment_id], **promotion_fields))
        except ValidationError as exc:
            raise ValidationError({"enrollments": {str(enrollment_id): exc.detail}}) from exc
    return promotions
