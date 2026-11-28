from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from rest_framework.exceptions import APIException

from .models import LeaveRequest, ParentProfile, StaffProfile, TeacherProfile, User
from .services import decide_leave, ensure_role_profile


@admin.register(User)
class SchoolUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("School access", {"fields": ("role",)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("School access", {"fields": ("role",)}),)
    list_filter = UserAdmin.list_filter + ("role",)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        ensure_role_profile(obj)


admin.site.register((ParentProfile, StaffProfile, TeacherProfile))


@admin.register(LeaveRequest)
class LeaveRequestAdmin(admin.ModelAdmin):
    list_display = ("staff", "leave_type", "starts_on", "ends_on", "status")
    readonly_fields = ("status", "requested_at", "decided_by", "decided_at")
    actions = ("approve_requests", "reject_requests")

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.status != LeaveRequest.Status.PENDING:
            return tuple(field.name for field in self.model._meta.fields)
        return self.readonly_fields

    @admin.action(description="Approve selected leave requests")
    def approve_requests(self, request, queryset):
        self.decide(request, queryset, approve=True)

    @admin.action(description="Reject selected leave requests")
    def reject_requests(self, request, queryset):
        self.decide(request, queryset, approve=False)

    def decide(self, request, queryset, *, approve):
        for leave in queryset:
            try:
                decide_leave(leave=leave, reviewer=request.user, approve=approve)
            except APIException as exc:
                self.message_user(request, f"Leave {leave.pk}: {exc.detail}", level="error")

    def has_delete_permission(self, request, obj=None):
        return False
