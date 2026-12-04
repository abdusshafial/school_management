from django.db import transaction
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from common.permissions import Role, SCHOOL_OFFICE, SchoolRolePermission

from ..grade_sheet_payload import sheet_payload
from ..grade_sheets import configure_sheet, save_draft, transition_sheet
from ..services import marks_paper
from .grade_sheet_serializers import GradeDraftSerializer, GradeSheetSetupSerializer, GradeTransitionSerializer


class GradeSheetViewSet(viewsets.ViewSet):
    permission_classes = (SchoolRolePermission,)
    read_roles = write_roles = (*SCHOOL_OFFICE, Role.TEACHER)
    lookup_value_regex = r"[1-9][0-9]{0,18}"

    def retrieve(self, request, pk=None):
        return Response(sheet_payload(marks_paper(request.user, pk), request.user))

    def update(self, request, pk=None):
        return self.mutate(request, pk, GradeSheetSetupSerializer, configure_sheet)

    @action(detail=True, methods=["put"])
    def draft(self, request, pk=None):
        return self.mutate(request, pk, GradeDraftSerializer, save_draft)

    @action(detail=True, methods=["post"])
    def transition(self, request, pk=None):
        return self.mutate(request, pk, GradeTransitionSerializer, transition_sheet)

    @transaction.atomic
    def mutate(self, request, pk, serializer_class, operation):
        serializer = serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        sheet = operation(user=request.user, paper_id=pk, **serializer.validated_data)
        return Response(sheet_payload(sheet.paper, request.user, sheet))
