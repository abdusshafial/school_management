from rest_framework.generics import ListAPIView

from apps.accounts.models import PortalRole, User
from common.permissions import SCHOOL_OFFICE, SchoolRolePermission

from .serializers import CurrentUserSerializer


class DirectoryView(ListAPIView):
    permission_classes = (SchoolRolePermission,)
    read_roles = SCHOOL_OFFICE
    serializer_class = CurrentUserSerializer

    def get_queryset(self):
        allowed = (User.Role.TEACHER, User.Role.PARENT, User.Role.STUDENT)
        role = self.request.query_params.get("role")
        if role == PortalRole.GUARDIAN:
            role = User.Role.PARENT
        return User.objects.filter(
            is_active=True, is_superuser=False, role__in=(role,) if role in allowed else allowed
        ).order_by("username")
