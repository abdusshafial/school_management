from django.contrib import admin
from django.utils import timezone

from .models import Notice, NoticeAudience


class AudienceInline(admin.TabularInline):
    model = NoticeAudience
    extra = 0


@admin.register(Notice)
class NoticeAdmin(admin.ModelAdmin):
    inlines = (AudienceInline,)
    readonly_fields = ("author", "published_at")
    list_display = ("title", "published", "published_at", "expires_at")
    filter_horizontal = ("sections",)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.author = request.user
        obj.published_at = (obj.published_at or timezone.now()) if obj.published else None
        super().save_model(request, obj, form, change)
