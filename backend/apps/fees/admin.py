from django.contrib import admin

from .models import FeeStructure


@admin.register(FeeStructure)
class FeeStructureAdmin(admin.ModelAdmin):
    list_display = ("code", "class_level", "year", "amount", "default_due_on")
    list_filter = ("year", "class_level")
