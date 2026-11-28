from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.students.access import scope_enrollments
from common.permissions import SCHOOL_OFFICE, Role, SchoolRolePermission

from ..models import Attendance
from ..services import save_attendance
from .serializers import AttendanceSerializer, BulkAttendanceSerializer


class AttendanceViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = (SchoolRolePermission,)
    write_roles = (*SCHOOL_OFFICE, Role.TEACHER)
    read_roles = (*write_roles, Role.GUARDIAN, Role.STUDENT)
    serializer_class = AttendanceSerializer

    def get_queryset(self):
        records = Attendance.objects.select_related("enrollment__student")
        section = self.request.query_params.get("section", "")
        date = self.request.query_params.get("date")
        if section.isdecimal():
            records = records.filter(enrollment__section_id=section)
        if date:
            date = BulkAttendanceSerializer().fields["date"].run_validation(date)
            records = records.filter(date=date)
        return scope_enrollments(records, self.request.user, prefix="enrollment__")

    @action(detail=False, methods=["post"])
    def bulk(self, request):
        serializer = BulkAttendanceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response({"saved": save_attendance(user=request.user, **serializer.validated_data)})
