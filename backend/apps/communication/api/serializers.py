from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from apps.accounts.models import User

from ..models import Notice, NoticeAudience


class NoticeSerializer(serializers.ModelSerializer):
    audience_roles = serializers.ListField(
        child=serializers.ChoiceField(choices=User.Role.choices), write_only=True, required=False
    )

    class Meta:
        model = Notice
        fields = (
            "id", "title", "body", "audience", "audience_roles", "sections", "author",
            "published", "published_at", "expires_at", "created_at",
        )
        read_only_fields = ("author", "published_at")

    def validate(self, attrs):
        published = attrs.get("published", getattr(self.instance, "published", False))
        expires = attrs.get("expires_at", getattr(self.instance, "expires_at", None))
        if published and expires:
            prior = getattr(self.instance, "published_at", None)
            if expires <= (prior or timezone.now()):
                raise serializers.ValidationError({"expires_at": "Use a time after publication."})
        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["audience_roles"] = [audience.role for audience in instance.audiences.all()]
        return data

    @transaction.atomic
    def save(self, **kwargs):
        roles = self.validated_data.pop("audience_roles", None)
        if self.instance is None:
            kwargs["author"] = self.context["request"].user
        published = self.validated_data.get("published")
        if published is not None:
            previous = getattr(self.instance, "published_at", None)
            kwargs["published_at"] = (previous or timezone.now()) if published else None
        notice = super().save(**kwargs)
        if roles is not None:
            notice.audiences.exclude(role__in=roles).delete()
            NoticeAudience.objects.bulk_create(
                [NoticeAudience(notice=notice, role=role) for role in set(roles)],
                ignore_conflicts=True,
            )
        return notice
