from django.db.models import Q
from rest_framework.decorators import action
from rest_framework.response import Response

from common.permissions import SCHOOL_OFFICE, Role
from common.viewsets import SchoolRecordsViewSet

from ..access import scope_enrollments, scope_students
from ..models import Enrollment, Student
from ..services import promote_student, save_enrollment
from .serializers import EnrollmentSerializer, PromotionRequestSerializer, StudentSerializer


class StudentViewSet(SchoolRecordsViewSet):
    read_roles = (*SCHOOL_OFFICE, Role.TEACHER, Role.GUARDIAN, Role.STUDENT)
    write_roles = SCHOOL_OFFICE
    serializer_class = StudentSerializer

    def get_queryset(self):
        search = self.request.query_params.get("search", "").strip()
        records = scope_students(Student.objects.prefetch_related("guardians"), self.request.user)
        if search:
            records = records.filter(Q(full_name__icontains=search) | Q(student_number__icontains=search))
        return records


class EnrollmentViewSet(SchoolRecordsViewSet):
    read_roles = (*StudentViewSet.read_roles, Role.ACCOUNTANT)
    write_roles = SCHOOL_OFFICE
    serializer_class = EnrollmentSerializer

    def get_queryset(self):
        queryset = Enrollment.objects.select_related("student", "section__grade", "section__year")
        section = self.request.query_params.get("section", "")
        student = self.request.query_params.get("student", "")
        if section.isdecimal():
            queryset = queryset.filter(section_id=section)
        if student.isdecimal():
            queryset = queryset.filter(student_id=student)
        if self.request.query_params.get("active") == "true":
            queryset = queryset.filter(is_active=True, student__is_active=True)
        return scope_enrollments(queryset, self.request.user)

    def persist(self, serializer):
        save_enrollment(serializer)

    @action(detail=True, methods=["post"])
    def promote(self, request, pk=None):
        source = self.get_object()
        serializer = PromotionRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        promotion = promote_student(source=source, decided_by=request.user, **serializer.validated_data)
        target = EnrollmentSerializer(promotion.to_enrollment, context=self.get_serializer_context())
        return Response({"id": promotion.pk, "decision": promotion.decision, "enrollment": target.data})
