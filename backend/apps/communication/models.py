from django.conf import settings
from django.db import models
from django.db.models import F, Q

from apps.accounts.models import PortalRole, User


class Notice(models.Model):
    AUDIENCES = [("all", "Everyone"), *PortalRole.choices]

    title = models.CharField(max_length=150)
    body = models.TextField(max_length=10000)
    audience = models.CharField(max_length=20, choices=AUDIENCES, default="all")
    published = models.BooleanField(default=False)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True)
    sections = models.ManyToManyField("academic.Section", blank=True, related_name="notices")
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True, db_index=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at", "id")
        constraints = [
            models.CheckConstraint(
                condition=Q(expires_at__isnull=True) | Q(published_at__isnull=True) | Q(expires_at__gt=F("published_at")),
                name="notice_expires_after_publication",
            ),
        ]


class NoticeAudience(models.Model):
    notice = models.ForeignKey(Notice, on_delete=models.CASCADE, related_name="audiences")
    role = models.CharField(max_length=20, choices=User.Role.choices)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("notice", "role"), name="unique_notice_role")]


Announcement = Notice
