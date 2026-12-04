from decimal import Decimal

from django.db import transaction
from django.db.models import Exists, OuterRef, Q, Subquery
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.students.models import Enrollment
from common.permissions import Role

from .grade_metrics import result_grade, round_grade
from .models import Exam, ExamResult, ExamSession, GradeChangeRequest, GradeSheet, GradingScheme, Result


@transaction.atomic
def save_subject_marks(serializer):
    previous = serializer.instance
    data = serializer.validated_data
    paper = data.get("exam", getattr(previous, "exam", None))
    enrollment = data.get("enrollment", getattr(previous, "enrollment", None))
    paper = lock_paper(paper)
    require_legacy_marks(paper)
    if paper.results_published:
        raise ValidationError("Unpublish this standalone paper before editing its marks.")
    if not marks_roster(paper).filter(pk=enrollment.pk).exists():
        raise ValidationError({"enrollment": "Choose a student on the paper's dated roster."})
    if paper.session_id:
        if ExamResult.objects.filter(
            session_id=paper.session_id, enrollment=enrollment, published_at__isnull=False
        ).exists():
            raise ValidationError("Marks for a published result are locked.")
    if previous is not None:
        serializer.instance = Result.objects.select_related("enrollment").get(pk=previous.pk)
        serializer.instance.exam = paper
        serializer.validate(serializer.validated_data)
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
    if not bands or bands[-1].min_percent != 0 or not any(band.point > 0 for band in bands):
        raise ValidationError("The grading scale needs a 0% band and at least one positive grade point.")
    papers = list(Exam.objects.filter(session=session, section=enrollment.section).select_related("subject", "grade_sheet").order_by("pk"))
    if not papers:
        raise ValidationError("No papers are scheduled for this section.")
    managed = {paper.grade_sheet.pk: paper.grade_sheet for paper in papers if hasattr(paper, "grade_sheet")}
    if any(sheet.status != GradeSheet.Status.APPROVED for sheet in managed.values()):
        raise ValidationError("Approve all managed grade sheets for this section first.")
    if publisher and GradeChangeRequest.objects.filter(sheet_id__in=managed, status=GradeChangeRequest.Status.PENDING).exists():
        raise ValidationError("Resolve pending grade change requests before publishing.")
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
        letter, point, paper_passed = result_grade(paper, entry.status, entry.marks, entry.observation, bands)
        mode = paper.grade_sheet.mode if hasattr(paper, "grade_sheet") else GradeSheet.Mode.MARKS
        total_marks += score
        weighted_points += point * paper.weight
        total_weight += paper.weight
        passed = passed and paper_passed
        breakdown.append({
            "paper_id": paper.pk, "subject": paper.subject_id, "subject_name": paper.subject.name,
            "status": entry.status,
            "marks": str(entry.marks) if entry.marks is not None else None,
            "max_marks": str(paper.max_marks), "pass_marks": str(paper.pass_marks),
            "weight": str(paper.weight), "letter": letter, "point": str(point), "mode": mode,
        })

    result, _ = ExamResult.objects.update_or_create(
        session=session, enrollment=enrollment, defaults={
            "total_marks": total_marks,
            "gpa": round_grade(weighted_points / total_weight),
            "passed": passed, "breakdown": breakdown,
            "published_at": timezone.now() if publisher else None,
            "published_by": publisher,
        },
    )
    if publisher and scheme.locked_at is None:
        scheme.locked_at = result.published_at
        scheme.save(update_fields=("locked_at",))
    return result


def marks_paper(user, paper_id):
    papers = Exam.objects.select_related("section", "subject")
    if user.school_role == Role.TEACHER:
        papers = papers.filter(section__teachers=user)
    return get_object_or_404(papers, pk=paper_id)


def lock_paper(paper):
    if paper.session_id:
        ExamSession.objects.select_for_update().get(pk=paper.session_id)
    return Exam.objects.select_for_update().get(pk=paper.pk)


def require_legacy_marks(paper):
    if GradeSheet.objects.filter(paper=paper).exists():
        raise ValidationError("Use the grade submission sheet to change marks for this paper.")


def marks_roster(paper):
    prior = Result.objects.filter(exam=paper, enrollment_id=OuterRef("pk"))
    scheduled_on = timezone.localdate(paper.scheduled_at)
    return Enrollment.objects.filter(section_id=paper.section_id).filter(
        Q(joined_on__lte=scheduled_on) & (
            Q(is_active=True, student__is_active=True)
            | Q(outgoing_promotion__to_enrollment__joined_on__gt=scheduled_on)
        ) | Exists(prior)
    )


def student_marks_sheet(paper):
    marks = Result.objects.filter(exam=paper, enrollment_id=OuterRef("pk"))
    published = ExamResult.objects.filter(
        session_id=paper.session_id, enrollment_id=OuterRef("pk"), published_at__isnull=False
    )
    roster = marks_roster(paper).annotate(
        mark_status=Subquery(marks.values("status")[:1]),
        mark_value=Subquery(marks.values("marks")[:1]),
        locked=Exists(published),
    ).order_by("roll_no", "student__full_name", "pk").values_list(
        "pk", "student__full_name", "roll_no", "mark_status", "mark_value", "locked",
    )
    return {
        "paper": paper.pk, "title": paper.title, "subject_name": paper.subject.name,
        "section_label": str(paper.section), "max_marks": str(paper.max_marks),
        "rows": [
            {"enrollment": pk, "student_name": name, "roll_no": roll,
             "status": status, "marks": str(marks) if marks is not None else None,
             "locked": paper.results_published or locked}
            for pk, name, roll, status, marks, locked in roster
        ],
    }


@transaction.atomic
def save_marks_sheet(*, user, paper, entries):
    paper = lock_paper(marks_paper(user, paper))
    require_legacy_marks(paper)
    if paper.results_published:
        raise ValidationError("Unpublish this standalone paper before editing its marks.")
    if user.school_role == Role.TEACHER and not paper.section.teachers.filter(pk=user.pk).exists():
        raise ValidationError("You can enter marks for your assigned sections.")
    ids = {entry["enrollment"] for entry in entries}
    if marks_roster(paper).filter(pk__in=ids).count() != len(ids):
        raise ValidationError({"entries": "Choose eligible students in this exam paper's section."})
    if any(entry["marks"] is not None and entry["marks"] > paper.max_marks for entry in entries):
        raise ValidationError({"entries": f"Marks cannot exceed {paper.max_marks}."})
    if paper.session_id and ExamResult.objects.filter(
        session_id=paper.session_id, enrollment_id__in=ids, published_at__isnull=False
    ).exists():
        raise ValidationError({"entries": "One or more selected results are published and locked."})
    recorded_at = timezone.now()
    Result.objects.bulk_create(
        [
            Result(exam=paper, enrollment_id=entry["enrollment"], status=entry["status"],
                   marks=entry["marks"], entered_by=user, updated_at=recorded_at)
            for entry in entries
        ],
        update_conflicts=True,
        update_fields=["status", "marks", "entered_by", "updated_at"],
        unique_fields=["exam", "enrollment"],
    )
    return len(entries)


@transaction.atomic
def save_exam_paper(serializer):
    if serializer.instance:
        paper = lock_paper(serializer.instance)
        scheduled_at = serializer.validated_data.get("scheduled_at", paper.scheduled_at)
        if scheduled_at != paper.scheduled_at and (
            paper.results_published
            or paper.results.exists()
            or GradeSheet.objects.filter(paper=paper, entries__isnull=False).exists()
        ):
            raise ValidationError({"scheduled_at": "The schedule is fixed after grades have been entered or published."})
        serializer.instance = paper
    session = serializer.validated_data.get("session")
    if serializer.instance is None and session:
        session = ExamSession.objects.select_for_update().get(pk=session.pk)
        section = serializer.validated_data["section"]
        if (session.year_id, session.class_level_id) != (section.year_id, section.grade_id):
            raise ValidationError({"session": "Use an exam session for this section's class and year."})
        if ExamResult.objects.filter(
            session=session, enrollment__section=section, published_at__isnull=False
        ).exists():
            raise ValidationError({"session": "This section's published report cards lock the paper list."})
    return serializer.save()


@transaction.atomic
def save_exam_session(serializer):
    if serializer.instance:
        session = ExamSession.objects.select_for_update().get(pk=serializer.instance.pk)
        serializer.instance = session
        if session.papers.exists():
            for field in ("year", "class_level", "grading_scheme"):
                value = serializer.validated_data.get(field)
                if value is not None and value.pk != getattr(session, field + "_id"):
                    raise ValidationError({field: "This field is fixed once a paper is scheduled."})
    return serializer.save()


@transaction.atomic
def save_grade_band(serializer):
    scheme = serializer.validated_data.get("scheme", getattr(serializer.instance, "scheme", None))
    scheme = GradingScheme.objects.select_for_update().get(pk=scheme.pk)
    if scheme.locked_at:
        raise ValidationError({"scheme": "Published results lock this grading scale."})
    return serializer.save()


@transaction.atomic
def save_grading_scheme(serializer):
    if serializer.instance:
        scheme = GradingScheme.objects.select_for_update().get(pk=serializer.instance.pk)
        if scheme.locked_at:
            raise ValidationError("Published results lock this grading scale.")
        serializer.instance = scheme
    return serializer.save()
