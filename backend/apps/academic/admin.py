from django.contrib import admin

from .models import ClassLevel, ClassRoutine, ClassSubject, SchoolYear, Section, Subject

admin.site.register((SchoolYear, ClassLevel, Section, ClassSubject))


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "grade")

    def get_readonly_fields(self, request, obj=None):
        return ("grade",) if obj else ()

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        ClassSubject.objects.get_or_create(class_level=obj.grade, subject=obj)


@admin.register(ClassRoutine)
class RoutineAdmin(admin.ModelAdmin):
    list_display = ("year", "section", "weekday", "minutes", "teacher")
    list_filter = ("year", "weekday")
