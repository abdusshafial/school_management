from django.contrib import admin

from .models import ExamResult, ExamSession, GradeBand, GradingScheme


class GradeBandInline(admin.TabularInline):
    model = GradeBand
    extra = 0

    def has_add_permission(self, request, obj=None):
        return (not obj or not obj.locked_at) and super().has_add_permission(request, obj)

    def has_change_permission(self, request, obj=None):
        return (not obj or not obj.locked_at) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return (not obj or not obj.locked_at) and super().has_delete_permission(request, obj)


@admin.register(GradingScheme)
class GradingSchemeAdmin(admin.ModelAdmin):
    inlines = (GradeBandInline,)
    readonly_fields = ("locked_at",)

    def has_change_permission(self, request, obj=None):
        return (not obj or not obj.locked_at) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return (not obj or not obj.locked_at) and super().has_delete_permission(request, obj)


@admin.register(ExamSession)
class ExamSessionAdmin(admin.ModelAdmin):
    list_display = ("title", "class_level", "year", "grading_scheme")

    def get_readonly_fields(self, request, obj=None):
        return ("year", "class_level", "grading_scheme") if obj and obj.papers.exists() else ()


@admin.register(ExamResult)
class ExamResultAdmin(admin.ModelAdmin):
    list_display = ("session", "enrollment", "gpa", "passed", "published_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
