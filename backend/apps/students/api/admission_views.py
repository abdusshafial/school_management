from django.db import transaction
from django.http import HttpResponse
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.response import Response

from common.permissions import SCHOOL_OFFICE, SchoolRolePermission
from common.query import list_filters
from common.viewsets import RecordConflict, SchoolRecordsViewSet

from ..models import AdmissionApplication, AdmissionIntake
from .admission_serializers import (
    ApplicationDecisionSerializer,
    ApplicationQuery,
    ApplicationSerializer,
    ApplicationSummarySerializer,
    IntakeQuery,
    IntakeSerializer,
)


class AdmissionsPermissions:
    permission_classes = (SchoolRolePermission,)
    read_roles = write_roles = SCHOOL_OFFICE


class IntakeViewSet(AdmissionsPermissions, SchoolRecordsViewSet):
    serializer_class = IntakeSerializer

    def get_queryset(self):
        query = list_filters(self, IntakeQuery)
        records = AdmissionIntake.objects.select_related("year", "class_level")
        if "accepting" in query:
            records = records.filter(is_open=query["accepting"])
        return records


class ApplicationViewSet(
    AdmissionsPermissions,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    parser_classes = (JSONParser, MultiPartParser)

    def get_queryset(self):
        if self.action == "decision":
            return AdmissionApplication.objects.select_for_update().only("status")
        query = list_filters(self, ApplicationQuery)
        records = AdmissionApplication.objects.select_related("intake__year", "intake__class_level")
        if self.action == "list":
            records = records.only(
                "intake__year__name", "intake__class_level__name", "full_name", "status", "submitted_at",
            )
        elif self.action != "photo":
            records = records.defer("photo")
        if query.get("search"):
            records = records.filter(full_name__icontains=query["search"])
        if "status" in query:
            records = records.filter(status=query["status"])
        return records

    def get_serializer_class(self):
        return {
            "list": ApplicationSummarySerializer,
            "decision": ApplicationDecisionSerializer,
        }.get(self.action, ApplicationSerializer)

    @action(detail=True, methods=["patch"])
    def decision(self, request, pk=None):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        status = serializer.validated_data["status"]
        with transaction.atomic():
            application = self.get_object()
            if status != application.status:
                if status not in application.next_statuses:
                    raise RecordConflict("This status change is unavailable. Reopen the application to see its current status.")
                application.status = status
                application.save(update_fields=("status",))
        return Response({"status": application.status, "next_statuses": application.next_statuses})

    @action(detail=True, methods=["get"])
    def photo(self, request, pk=None):
        application = self.get_object()
        return HttpResponse(bytes(application.photo), content_type=application.photo_content_type, headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        })
