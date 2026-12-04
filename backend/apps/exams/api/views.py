from django.db.models import Exists, OuterRef, Q
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.students.access import scope_enrollments
from common.permissions import SCHOOL_OFFICE, Role, SchoolRolePermission
from common.query import list_filters
from common.viewsets import SchoolRecordsViewSet

from ..models import Exam, ExamResult, ExamSession, GradeBand, GradeSheet, GradingScheme, Result
from ..services import (
    calculate_exam_result, marks_paper, save_exam_paper, save_exam_session, save_grade_band, save_grading_scheme,
    save_marks_sheet, save_subject_marks, student_marks_sheet,
)
from .serializers import (
    CalculateResultSerializer, ExamResultSerializer, ExamSerializer, ExamSessionSerializer,
    GradeBandSerializer, GradingSchemeSerializer, MarksSheetQuery, MarksSheetSubmitSerializer,
    ReportCardDetailSerializer, ReportCardQuery, ResultSerializer,
)

MARKS_ROLES = (*SCHOOL_OFFICE, Role.TEACHER)
ACADEMIC_ROLES = (*MARKS_ROLES, Role.GUARDIAN, Role.STUDENT)


class ExamViewSet(SchoolRecordsViewSet):
    read_roles = ACADEMIC_ROLES
    write_roles = SCHOOL_OFFICE
    serializer_class = ExamSerializer

    def get_queryset(self):
        user = self.request.user
        exams = Exam.objects.select_related("section__grade", "section__year", "subject", "session")
        if user.school_role == Role.TEACHER:
            return exams.filter(section__teachers=user)
        if user.school_role in (Role.GUARDIAN, Role.STUDENT):
            return scope_enrollments(exams, user, prefix="section__enrollments__").distinct()
        return exams

    def persist(self, serializer):
        save_exam_paper(serializer)


class ResultViewSet(SchoolRecordsViewSet):
    read_roles = ACADEMIC_ROLES
    write_roles = MARKS_ROLES
    serializer_class = ResultSerializer

    def get_queryset(self):
        user = self.request.user
        results = Result.objects.select_related("exam", "enrollment__student").filter(
            Q(exam__grade_sheet__isnull=True) | Q(exam__grade_sheet__status=GradeSheet.Status.APPROVED)
        )
        if user.school_role in (Role.GUARDIAN, Role.STUDENT):
            published = ExamResult.objects.filter(
                session_id=OuterRef("exam__session_id"), enrollment_id=OuterRef("enrollment_id"),
                published_at__isnull=False,
            )
            results = results.filter(Q(exam__session__isnull=True, exam__results_published=True) | Exists(published))
        return scope_enrollments(results, user, prefix="enrollment__")


    def persist(self, serializer):
        save_subject_marks(serializer)

    @action(detail=False, methods=["get", "post"], read_roles=MARKS_ROLES)
    def sheet(self, request):
        if request.method == "GET":
            serializer = MarksSheetQuery(data=request.query_params)
            serializer.is_valid(raise_exception=True)
            return Response(student_marks_sheet(marks_paper(request.user, serializer.validated_data["paper"])))
        serializer = MarksSheetSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response({"saved": save_marks_sheet(user=request.user, **serializer.validated_data)})


class ExamSessionViewSet(SchoolRecordsViewSet):
    read_roles = write_roles = SCHOOL_OFFICE
    queryset = ExamSession.objects.select_related("class_level", "year", "grading_scheme").order_by("-year__starts_on", "title", "pk")
    serializer_class = ExamSessionSerializer

    def persist(self, serializer):
        save_exam_session(serializer)

    @action(detail=True, methods=["post"])
    def result(self, request, pk=None):
        serializer = CalculateResultSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = calculate_exam_result(
            session=self.get_object(), enrollment=serializer.validated_data["enrollment"],
            publisher=request.user if serializer.validated_data["publish"] else None,
        )
        return Response(ReportCardDetailSerializer(result).data)


class ExamResultViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = (SchoolRolePermission,)
    read_roles = ACADEMIC_ROLES
    serializer_class = ExamResultSerializer

    def get_serializer_class(self):
        return ReportCardDetailSerializer if self.action == "retrieve" else ExamResultSerializer

    def get_queryset(self):
        user = self.request.user
        results = ExamResult.objects.select_related(
            "enrollment__student", "enrollment__section__grade", "enrollment__section__year",
            "session__year", "session__grading_scheme",
        ).order_by("-calculated_at", "pk")
        filters = list_filters(self, ReportCardQuery)
        if term := filters.get("search"):
            results = results.filter(
                Q(session__title__icontains=term)
                | Q(enrollment__student__full_name__icontains=term)
                | Q(enrollment__student__student_number__icontains=term)
            )
        if "session" in filters:
            results = results.filter(session_id=filters["session"])
        if "status" in filters:
            results = results.filter(published_at__isnull=filters["status"] == "draft")
        if user.school_role in (Role.GUARDIAN, Role.STUDENT):
            results = results.filter(published_at__isnull=False)
        return scope_enrollments(results, user, prefix="enrollment__")


class GradingSchemeViewSet(SchoolRecordsViewSet):
    read_roles = write_roles = SCHOOL_OFFICE
    serializer_class = GradingSchemeSerializer
    queryset = GradingScheme.objects.order_by("name", "-version", "pk")

    def persist(self, serializer):
        save_grading_scheme(serializer)


class GradeBandViewSet(SchoolRecordsViewSet):
    read_roles = write_roles = SCHOOL_OFFICE
    serializer_class = GradeBandSerializer
    queryset = GradeBand.objects.select_related("scheme").order_by("scheme__name", "-min_percent", "pk")

    def persist(self, serializer):
        save_grade_band(serializer)
