from decimal import Decimal

from django.db.models import Max

from .grade_metrics import round_grade
from .models import ExamResult, GradingScheme


def breakdown_grade_totals(breakdown):
    points = weight = Decimal(0)
    for subject in breakdown:
        subject_weight = Decimal(subject["weight"])
        weight += subject_weight
        points += Decimal(subject["point"]) * subject_weight
    return points, weight


def cumulative_grade(result):
    if not result.published_at:
        return None

    history = list(ExamResult.objects.filter(
        enrollment__student_id=result.enrollment.student_id,
        published_at__lte=result.published_at,
    ).values_list("session__grading_scheme_id", "breakdown"))
    schemes = GradingScheme.objects.annotate(max_point=Max("bands__point")).in_bulk({
        result.session.grading_scheme_id, *(scheme_id for scheme_id, _ in history)
    })
    scale = schemes[result.session.grading_scheme_id].max_point
    if not scale:
        return None

    points = weight = Decimal(0)
    count = 0
    for scheme_id, breakdown in history:
        if schemes[scheme_id].max_point != scale or not breakdown:
            continue
        count += 1
        prior_points, prior_weight = breakdown_grade_totals(breakdown)
        points += prior_points
        weight += prior_weight
    if not weight:
        return None

    value = round_grade(points / weight)
    return {"value": str(value), "scale": str(scale.quantize(Decimal("0.01"))), "sessions": count}
