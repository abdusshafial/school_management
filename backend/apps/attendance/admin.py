from django.contrib import admin

from .models import StaffAttendance


@admin.register(StaffAttendance)
class StaffAttendanceAdmin(admin.ModelAdmin):
    list_display = ("staff", "date", "status", "recorded_by")
    list_filter = ("date", "status")
    readonly_fields = ("recorded_by", "updated_at")

    def save_model(self, request, obj, form, change):
        obj.recorded_by = request.user
        super().save_model(request, obj, form, change)
