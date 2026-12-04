from django.db.models import Q
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.students.access import scope_enrollments
from common.permissions import SCHOOL_OFFICE, Role, SchoolRolePermission
from common.query import list_filters

from ..models import Attendance
from ..services import attendance_register, save_attendance
from .serializers import (
    AttendanceHistoryQuery, AttendanceRegisterSerializer, AttendanceSerializer, BulkAttendanceSerializer,
)


REGISTER_ROLES = (*SCHOOL_OFFICE, Role.TEACHER)


class AttendanceViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = (SchoolRolePermission,)
    write_roles = REGISTER_ROLES
    read_roles = (*REGISTER_ROLES, Role.GUARDIAN, Role.STUDENT)
    serializer_class = AttendanceSerializer

    def get_queryset(self):
        records = Attendance.objects.select_related(
            "enrollment__student", "enrollment__section__grade", "enrollment__section__year",
        )
        filters = list_filters(self, AttendanceHistoryQuery)
        if term := filters.get("search"):
            records = records.filter(
                Q(enrollment__student__full_name__icontains=term)
                | Q(enrollment__student__student_number__icontains=term)
            )
        if "section" in filters:
            records = records.filter(enrollment__section_id=filters["section"])
        if "status" in filters:
            records = records.filter(status=filters["status"])
        if "date" in filters:
            records = records.filter(date=filters["date"])
        if "date_from" in filters:
            records = records.filter(date__gte=filters["date_from"])
        if "date_to" in filters:
            records = records.filter(date__lte=filters["date_to"])
        return scope_enrollments(records, self.request.user, prefix="enrollment__")

    @action(detail=False, methods=["get"], read_roles=REGISTER_ROLES)
    def register(self, request):
        serializer = AttendanceRegisterSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        return Response(attendance_register(user=request.user, **serializer.validated_data))

    @action(detail=False, methods=["post"])
    def bulk(self, request):
        serializer = BulkAttendanceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response({"saved": save_attendance(user=request.user, **serializer.validated_data)})
