from django.db.models import Exists, OuterRef, Q
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.students.access import scope_enrollments
from common.permissions import SCHOOL_OFFICE, Role, SchoolRolePermission
from common.viewsets import SchoolRecordsViewSet

from ..models import Exam, ExamResult, ExamSession, Result
from ..services import calculate_exam_result, save_subject_marks
from .serializers import CalculateResultSerializer, ExamResultSerializer, ExamSerializer, ExamSessionSerializer, ResultSerializer

ACADEMIC_ROLES = (*SCHOOL_OFFICE, Role.TEACHER, Role.GUARDIAN, Role.STUDENT)


class ExamViewSet(SchoolRecordsViewSet):
    read_roles = ACADEMIC_ROLES
    write_roles = SCHOOL_OFFICE
    serializer_class = ExamSerializer

    def get_queryset(self):
        user = self.request.user
        exams = Exam.objects.select_related("section__grade", "section__year", "subject")
        if user.school_role == Role.TEACHER:
            return exams.filter(section__teachers=user)
        if user.school_role in (Role.GUARDIAN, Role.STUDENT):
            return scope_enrollments(exams, user, prefix="section__enrollments__").distinct()
        return exams


class ResultViewSet(SchoolRecordsViewSet):
    read_roles = ACADEMIC_ROLES
    write_roles = (*SCHOOL_OFFICE, Role.TEACHER)
    serializer_class = ResultSerializer

    def get_queryset(self):
        user = self.request.user
        results = Result.objects.select_related("exam", "enrollment__student")
        if user.school_role in (Role.GUARDIAN, Role.STUDENT):
            published = ExamResult.objects.filter(
                session_id=OuterRef("exam__session_id"), enrollment_id=OuterRef("enrollment_id"),
                published_at__isnull=False,
            )
            results = results.filter(Q(exam__session__isnull=True, exam__results_published=True) | Exists(published))
        return scope_enrollments(results, user, prefix="enrollment__")


    def persist(self, serializer):
        save_subject_marks(serializer)


class ExamSessionViewSet(SchoolRecordsViewSet):
    read_roles = write_roles = SCHOOL_OFFICE
    queryset = ExamSession.objects.order_by("-year__starts_on", "title", "pk")
    serializer_class = ExamSessionSerializer

    @action(detail=True, methods=["post"])
    def result(self, request, pk=None):
        serializer = CalculateResultSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = calculate_exam_result(
            session=self.get_object(), enrollment=serializer.validated_data["enrollment"],
            publisher=request.user if serializer.validated_data["publish"] else None,
        )
        return Response(ExamResultSerializer(result).data)


class ExamResultViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = (SchoolRolePermission,)
    read_roles = ACADEMIC_ROLES
    serializer_class = ExamResultSerializer

    def get_queryset(self):
        user = self.request.user
        results = ExamResult.objects.select_related("enrollment__student", "session").order_by("-calculated_at", "pk")
        if user.school_role in (Role.GUARDIAN, Role.STUDENT):
            results = results.filter(published_at__isnull=False)
        return scope_enrollments(results, user, prefix="enrollment__")
