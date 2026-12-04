from decimal import Decimal

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.students.models import Enrollment
from common.permissions import Role, SCHOOL_OFFICE
from common.viewsets import RecordConflict

from .grade_metrics import ZERO, entry_result, missing_criteria
from .models import ExamResult, GradeChangeRequest, GradeEntry, GradeSheet, GradingScheme, Result
from .services import lock_paper, marks_paper, marks_roster


def sheet_roster(sheet):
    entered = sheet.entries.values("enrollment_id")
    if sheet.status != GradeSheet.Status.DRAFT:
        return Enrollment.objects.filter(pk__in=entered)
    eligible = marks_roster(sheet.paper).values("pk")
    return Enrollment.objects.filter(Q(pk__in=eligible) | Q(pk__in=entered))


def check_revision(sheet, revision):
    if revision != (sheet.revision if sheet else 0):
        raise RecordConflict("This sheet changed. Reload it before continuing.")


def validate_scale(paper, mode, criteria, *, lock=False):
    schemes = GradingScheme.objects.select_for_update() if lock else GradingScheme.objects
    scheme = schemes.get(pk=paper.session.grading_scheme_id)
    bands = list(scheme.bands.all())
    if not bands or bands[-1].min_percent != 0 or max(band.point for band in bands) <= 0:
        raise ValidationError("Set a grading scale with a 0% band and a positive maximum point first.")
    maximum = max(band.point for band in bands)
    if mode == GradeSheet.Mode.RATING and any(Decimal(item["point"]) > maximum for item in criteria):
        raise ValidationError({"criteria": f"Rating points cannot exceed the scale maximum of {maximum}."})
    return scheme


@transaction.atomic
def configure_sheet(*, user, paper_id, revision, mode, criteria):
    if user.school_role not in SCHOOL_OFFICE:
        raise PermissionDenied()
    paper = lock_paper(marks_paper(user, paper_id))
    if not paper.session_id:
        raise ValidationError("Schedule the paper in an exam session with a grading scale first.")
    sheet = GradeSheet.objects.filter(paper=paper).first()
    check_revision(sheet, revision)
    if sheet and (sheet.status != GradeSheet.Status.DRAFT or sheet.entries.exists()):
        raise RecordConflict("The grading setup is fixed after grades have been entered.")
    if not sheet and paper.results.exists():
        raise RecordConflict("This paper already uses the existing marks register.")
    if mode == GradeSheet.Mode.MARKS and sum((Decimal(item["maximum"]) for item in criteria), ZERO) != paper.max_marks:
        raise ValidationError({"criteria": f"The breakdown must total {paper.max_marks}."})
    validate_scale(paper, mode, criteria, lock=True)
    if sheet is None:
        sheet = GradeSheet(paper=paper)
    sheet.mode = mode
    sheet.criteria = criteria
    sheet.revision += 1
    sheet.save()
    return sheet


def locked_sheet(user, paper_id, revision):
    paper = lock_paper(marks_paper(user, paper_id))
    if user.school_role == Role.TEACHER and not paper.section.teachers.filter(pk=user.pk).exists():
        raise PermissionDenied()
    sheet = GradeSheet.objects.select_related("paper__session").filter(paper=paper).first()
    if sheet is None:
        raise ValidationError("Configure a grading breakdown for this paper first.")
    check_revision(sheet, revision)
    return sheet


@transaction.atomic
def save_draft(*, user, paper_id, revision, entries):
    sheet = locked_sheet(user, paper_id, revision)
    if sheet.status != GradeSheet.Status.DRAFT:
        raise RecordConflict("Submitted grades are locked.")
    ids = {entry["enrollment"] for entry in entries}
    if sheet_roster(sheet).filter(pk__in=ids).count() != len(ids):
        raise ValidationError({"entries": "Choose eligible students in this paper's section."})
    labels = {item["label"] for item in sheet.criteria}
    work = []
    for entry in entries:
        marks, rating, absent = entry["marks"], entry["rating"], entry["absent"]
        if absent:
            marks, rating = [], ""
        elif sheet.mode == GradeSheet.Mode.MARKS:
            if rating or len(marks) != len(sheet.criteria):
                raise ValidationError({"entries": "Enter one mark or a blank per component."})
            for mark, item in zip(marks, sheet.criteria):
                if mark is not None and mark > Decimal(item["maximum"]):
                    raise ValidationError({"entries": f"{item['label']} cannot exceed {item['maximum']}."})
        elif marks or (rating and rating not in labels):
            raise ValidationError({"entries": "Choose an observation rating from the configured scale."})
        work.append(GradeEntry(
            sheet=sheet, enrollment_id=entry["enrollment"], absent=absent, rating=rating,
            marks=[str(mark) if mark is not None else None for mark in marks],
        ))
    GradeEntry.objects.bulk_create(
        work, update_conflicts=True, update_fields=("marks", "rating", "absent"),
        unique_fields=("sheet", "enrollment"),
    )
    sheet.revision += 1
    sheet.save(update_fields=("revision",))
    return sheet


def has_published_results(sheet):
    return ExamResult.objects.filter(
        session_id=sheet.paper.session_id, enrollment__section_id=sheet.paper.section_id,
        published_at__isnull=False,
    ).exists()


def submit_sheet(sheet, user, now):
    if sheet.status != GradeSheet.Status.DRAFT:
        raise RecordConflict("Only a draft sheet can be submitted.")
    entries = {entry.enrollment_id: entry for entry in sheet.entries.all()}
    roster = list(sheet_roster(sheet).values_list("pk", "student__full_name"))
    if not roster:
        raise ValidationError("There are no eligible enrollments for this paper.")
    incomplete = [name for pk, name in roster if missing_criteria(sheet, entries.get(pk))]
    if incomplete:
        names = ", ".join(incomplete[:5])
        suffix = f" and {len(incomplete) - 5} more" if len(incomplete) > 5 else ""
        raise ValidationError({"entries": f"Complete the grades or record an absence for {names}{suffix}."})
    scheme = validate_scale(sheet.paper, sheet.mode, sheet.criteria, lock=True)
    if scheme.locked_at is None:
        scheme.locked_at = now
        scheme.save(update_fields=("locked_at",))
    sheet.status = GradeSheet.Status.SUBMITTED
    sheet.submitted_by, sheet.submitted_at = user, now
    sheet.approved_by = sheet.approved_at = None


def approve_sheet(sheet, user, now):
    results = []
    for entry in sheet.entries.all():
        status, marks, observation = entry_result(sheet, entry)
        results.append(Result(
            exam_id=sheet.paper_id, enrollment_id=entry.enrollment_id, status=status, marks=marks,
            observation=observation, entered_by=sheet.submitted_by, updated_at=now,
        ))
    Result.objects.bulk_create(
        results, update_conflicts=True, unique_fields=("exam", "enrollment"),
        update_fields=("status", "marks", "observation", "entered_by", "updated_at"),
    )
    sheet.status = GradeSheet.Status.APPROVED
    sheet.approved_by, sheet.approved_at = user, now


@transaction.atomic
def transition_sheet(*, user, paper_id, revision, action, reason):
    if action in ("approve", "approve_unlock", "reject_unlock") and user.school_role != Role.ADMIN:
        raise PermissionDenied("Only a principal or administrator can approve grade changes.")
    sheet = locked_sheet(user, paper_id, revision)
    pending = sheet.change_requests.filter(status=GradeChangeRequest.Status.PENDING).first()
    now = timezone.now()
    if action == "submit":
        submit_sheet(sheet, user, now)
    elif action == "approve":
        if sheet.status != GradeSheet.Status.SUBMITTED or pending:
            raise RecordConflict("Approve a submitted sheet after resolving any open change request.")
        approve_sheet(sheet, user, now)
    elif action == "request_unlock":
        if sheet.status == GradeSheet.Status.DRAFT or pending:
            raise RecordConflict("Only one change request is allowed for a locked sheet.")
        if has_published_results(sheet):
            raise RecordConflict("This sheet is part of published report cards.")
        GradeChangeRequest.objects.create(sheet=sheet, reason=reason, requested_by=user)
    else:
        if not pending:
            raise RecordConflict("There is no pending grade change request.")
        if action == "approve_unlock":
            if has_published_results(sheet):
                raise RecordConflict("This sheet is part of published report cards.")
            pending.status = GradeChangeRequest.Status.APPROVED
            sheet.status = GradeSheet.Status.DRAFT
            sheet.submitted_by = sheet.submitted_at = None
            sheet.approved_by = sheet.approved_at = None
        else:
            pending.status = GradeChangeRequest.Status.REJECTED
        pending.reviewed_by, pending.reviewed_at = user, now
        pending.save(update_fields=("status", "reviewed_by", "reviewed_at"))
    sheet.revision += 1
    sheet.save(update_fields=("status", "revision", "submitted_by", "submitted_at", "approved_by", "approved_at"))
    return sheet
