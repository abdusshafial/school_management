from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import LeaveRequest, ParentProfile, PortalRole, StaffProfile, TeacherProfile, User


def ensure_role_profile(user):
    if user.role == User.Role.PARENT:
        ParentProfile.objects.get_or_create(user=user)
    if user.role in (User.Role.PRINCIPAL, User.Role.REGISTRAR, User.Role.TEACHER, User.Role.ACCOUNTANT):
        staff, _ = StaffProfile.objects.get_or_create(user=user)
        if user.role == User.Role.TEACHER:
            TeacherProfile.objects.get_or_create(staff=staff)


@transaction.atomic
def decide_leave(*, leave, reviewer, approve):
    if reviewer.school_role != PortalRole.ADMIN:
        raise PermissionDenied("Only the principal or a superadmin can decide leave.")
    staff = StaffProfile.objects.select_for_update().get(pk=leave.staff_id)
    request = LeaveRequest.objects.select_for_update().get(pk=leave.pk, staff=staff)
    if request.status != LeaveRequest.Status.PENDING:
        raise ValidationError("Only pending requests can be decided.")
    if approve:
        if (staff.joined_on and request.starts_on < staff.joined_on) or (
            staff.ended_on and request.ends_on > staff.ended_on
        ):
            raise ValidationError("Leave must fall within the employment dates.")
        if LeaveRequest.objects.filter(
            staff=staff, status=LeaveRequest.Status.APPROVED,
            starts_on__lte=request.ends_on, ends_on__gte=request.starts_on,
        ).exists():
            raise ValidationError("An approved leave overlaps those dates.")
    request.status = LeaveRequest.Status.APPROVED if approve else LeaveRequest.Status.REJECTED
    request.decided_by = reviewer
    request.decided_at = timezone.now()
    request.save(update_fields=("status", "decided_by", "decided_at"))
    return request
