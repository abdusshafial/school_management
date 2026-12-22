from collections import defaultdict
from decimal import Decimal

from django.db.models import OuterRef, Subquery

from common.permissions import Role, SCHOOL_OFFICE

from .grade_metrics import ZERO, entry_result, missing_criteria, result_grade
from .grade_sheets import has_published_results, sheet_roster
from .models import Exam, ExamResult, GradeBand, GradeChangeRequest, GradeEntry, GradeSheet, Result
from .report_cards import breakdown_grade_totals


def other_paper_grades(sheet, enrollment_ids, bands):
    others = list(Exam.objects.filter(
        session_id=sheet.paper.session_id, section_id=sheet.paper.section_id,
    ).exclude(pk=sheet.paper_id).select_related("grade_sheet"))
    managed = {paper.grade_sheet.pk: paper.grade_sheet for paper in others if hasattr(paper, "grade_sheet")}
    legacy = {paper.pk: paper for paper in others if not hasattr(paper, "grade_sheet")}
    totals = defaultdict(lambda: (ZERO, ZERO, 0))

    def add(enrollment, paper, status, marks, observation):
        points, weight, count = totals[enrollment]
        _, point, _ = result_grade(paper, status, marks, observation, bands)
        totals[enrollment] = (points + point * paper.weight, weight + paper.weight, count + 1)

    for result in Result.objects.filter(exam_id__in=legacy, enrollment_id__in=enrollment_ids):
        add(result.enrollment_id, legacy[result.exam_id], result.status, result.marks, result.observation)
    for entry in GradeEntry.objects.filter(sheet_id__in=managed, enrollment_id__in=enrollment_ids):
        other = managed[entry.sheet_id]
        if not missing_criteria(other, entry):
            add(entry.enrollment_id, other.paper, *entry_result(other, entry))
    return totals, len(others)


def history_grade_totals(sheet, student_ids, scale):
    maxima = GradeBand.objects.filter(
        scheme_id=OuterRef("session__grading_scheme_id")
    ).order_by("-point").values("point")[:1]
    history = ExamResult.objects.filter(
        enrollment__student_id__in=student_ids, published_at__isnull=False,
    ).exclude(session_id=sheet.paper.session_id).annotate(
        scale=Subquery(maxima)
    ).filter(scale=scale).values_list("enrollment__student_id", "breakdown")
    totals = defaultdict(lambda: (ZERO, ZERO))
    for student_id, breakdown in history:
        points, weight = totals[student_id]
        prior_points, prior_weight = breakdown_grade_totals(breakdown)
        totals[student_id] = (points + prior_points, weight + prior_weight)
    return totals


def sheet_payload(paper, user, sheet=None):
    base = {
        "paper": paper.pk, "max_marks": str(paper.max_marks), "pass_marks": str(paper.pass_marks),
        "weight": str(paper.weight), "section_label": str(paper.section), "subject_name": paper.subject.name,
    }
    if sheet is None:
        sheet = GradeSheet.objects.select_related("submitted_by", "approved_by").filter(paper=paper).first()
    if sheet is None:
        return {
            **base, "configured": False, "revision": 0,
            "can_configure": user.school_role in SCHOOL_OFFICE and bool(paper.session_id) and not paper.results.exists(),
        }
    roster = list(sheet_roster(sheet).order_by("roll_no", "student__full_name", "pk").values_list(
        "pk", "student__full_name", "roll_no", "student_id", "student__student_number",
    ))
    entries = {entry.enrollment_id: entry for entry in sheet.entries.all()}
    bands = list(paper.session.grading_scheme.bands.all())
    if not bands or bands[-1].min_percent != 0:
        bands = []
    scale = max((band.point for band in bands), default=ZERO)
    other, other_count = other_paper_grades(sheet, [row[0] for row in roster], bands) if bands else ({}, 0)
    history = history_grade_totals(sheet, [row[3] for row in roster], scale) if scale else {}
    requests = list(sheet.change_requests.select_related("requested_by", "reviewed_by"))
    draft = sheet.status == GradeSheet.Status.DRAFT
    return {
        **base, "configured": True, "mode": sheet.mode, "criteria": sheet.criteria,
        "status": sheet.status, "revision": sheet.revision,
        "submitted_at": sheet.submitted_at, "approved_at": sheet.approved_at,
        "submitted_by": sheet.submitted_by.get_username() if sheet.submitted_by_id else None,
        "approved_by": sheet.approved_by.get_username() if sheet.approved_by_id else None,
        "scale": str(scale),
        "bands": [{"minimum": str(band.min_percent), "letter": band.letter, "point": str(band.point)} for band in bands],
        "can_configure": user.school_role in SCHOOL_OFFICE and draft and not entries,
        "can_approve": user.school_role == Role.ADMIN,
        "can_request_unlock": not draft and not has_published_results(sheet)
        and not any(request.status == GradeChangeRequest.Status.PENDING for request in requests),
        "paper_count": other_count + 1,
        "change_requests": [
            {"id": request.pk, "reason": request.reason, "status": request.status,
             "requested_by": request.requested_by.get_username(), "requested_at": request.requested_at,
             "reviewed_by": request.reviewed_by.get_username() if request.reviewed_by_id else None,
             "reviewed_at": request.reviewed_at}
            for request in requests
        ],
        "rows": [
            {
                "enrollment": pk, "student_name": name, "roll_no": roll, "student_number": student_number,
                "marks": entries[pk].marks if pk in entries else [],
                "rating": entries[pk].rating if pk in entries else "",
                "absent": pk in entries and entries[pk].absent,
                "missing": missing_criteria(sheet, entries.get(pk)),
                "other_points": str(other.get(pk, (ZERO, ZERO, 0))[0]),
                "other_weight": str(other.get(pk, (ZERO, ZERO, 0))[1]),
                "other_count": other.get(pk, (ZERO, ZERO, 0))[2],
                "history_points": str(history.get(student_id, (ZERO, ZERO))[0]),
                "history_weight": str(history.get(student_id, (ZERO, ZERO))[1]),
            }
            for pk, name, roll, student_id, student_number in roster
        ],
    }
