from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.accounts.models import PortalRole

Role = PortalRole
SCHOOL_OFFICE = (Role.ADMIN, Role.REGISTRAR)


class SchoolRolePermission(BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        roles = view.read_roles if request.method in SAFE_METHODS else view.write_roles
        return request.user.school_role in roles
