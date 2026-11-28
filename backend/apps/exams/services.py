from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Exam, ExamResult, ExamSession, GradingScheme, Result


@transaction.atomic
def save_subject_marks(serializer):
    previous = serializer.instance
    data = serializer.validated_data
    paper = data.get("exam", getattr(previous, "exam", None))
    enrollment = data.get("enrollment", getattr(previous, "enrollment", None))
    if paper.session_id:
        ExamSession.objects.select_for_update().get(pk=paper.session_id)
        if ExamResult.objects.filter(
            session_id=paper.session_id, enrollment=enrollment, published_at__isnull=False
        ).exists():
            raise ValidationError("Marks for a published result are locked.")
    return serializer.save()


@transaction.atomic
def calculate_exam_result(*, session, enrollment, publisher=None):
    session = ExamSession.objects.select_for_update().get(pk=session.pk)
    if (enrollment.section.year_id, enrollment.section.grade_id) != (session.year_id, session.class_level_id):
        raise ValidationError("Use an enrollment for this exam's class and year.")
    existing = ExamResult.objects.filter(session=session, enrollment=enrollment).first()
    if existing and existing.published_at:
        return existing

    scheme = GradingScheme.objects.select_for_update().get(pk=session.grading_scheme_id)
    bands = list(scheme.bands.all())
    if not bands or bands[-1].min_percent != 0:
        raise ValidationError("The grading scheme must include a 0% band.")
    papers = list(Exam.objects.filter(session=session, section=enrollment.section).order_by("pk"))
    if not papers:
        raise ValidationError("No papers are scheduled for this section.")
    marks_by_paper = {
        row.exam_id: row for row in Result.objects.filter(exam__in=papers, enrollment=enrollment)
    }
    if len(marks_by_paper) != len(papers):
        raise ValidationError("Record a mark or an absence for every paper first.")

    total_marks = Decimal(0)
    weighted_points = Decimal(0)
    total_weight = Decimal(0)
    passed = True
    breakdown = []
    for paper in papers:
        entry = marks_by_paper[paper.pk]
        score = entry.marks or Decimal(0)
        if not 0 <= score <= paper.max_marks:
            raise ValidationError("A recorded mark is outside the paper's range.")
        paper_passed = entry.status == Result.Status.SCORED and score >= paper.pass_marks
        band = next(band for band in bands if score * 100 >= band.min_percent * paper.max_marks)
        point = band.point if paper_passed else Decimal(0)
        total_marks += score
        weighted_points += point * paper.weight
        total_weight += paper.weight
        passed = passed and paper_passed
        breakdown.append({
            "paper_id": paper.pk, "subject": paper.subject_id, "status": entry.status,
            "marks": str(entry.marks) if entry.marks is not None else None,
            "max_marks": str(paper.max_marks), "pass_marks": str(paper.pass_marks),
            "weight": str(paper.weight), "letter": band.letter if paper_passed else "F",
            "point": str(point),
        })

    result, _ = ExamResult.objects.update_or_create(
        session=session, enrollment=enrollment, defaults={
            "total_marks": total_marks,
            "gpa": (weighted_points / total_weight).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            "passed": passed, "breakdown": breakdown,
            "published_at": timezone.now() if publisher else None,
            "published_by": publisher,
        },
    )
    if publisher and scheme.locked_at is None:
        scheme.locked_at = result.published_at
        scheme.save(update_fields=("locked_at",))
    return result
