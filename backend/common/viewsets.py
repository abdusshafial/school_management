from django.db import IntegrityError, transaction
from rest_framework import mixins, status, viewsets
from rest_framework.exceptions import APIException

from .permissions import SchoolRolePermission


class RecordConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This record conflicts with existing school data."


class WriteConflictMixin:
    def perform_create(self, serializer):
        self.save_record(serializer)

    def perform_update(self, serializer):
        self.save_record(serializer)

    def save_record(self, serializer):
        try:
            with transaction.atomic():
                self.persist(serializer)
        except IntegrityError as exc:
            if getattr(exc.__cause__, "sqlstate", None) == "23505":
                raise RecordConflict() from exc
            raise

    def persist(self, serializer):
        serializer.save()


class SchoolRecordsViewSet(
    WriteConflictMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = (SchoolRolePermission,)
