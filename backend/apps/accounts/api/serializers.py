from rest_framework import serializers

from ..models import User


class CurrentUserSerializer(serializers.ModelSerializer):
    role = serializers.CharField(source="school_role", read_only=True)
    full_name = serializers.SerializerMethodField()
    account_role = serializers.CharField(source="role", read_only=True)

    class Meta:
        model = User
        fields = ("id", "username", "full_name", "role", "account_role")

    def get_full_name(self, user):
        return user.get_full_name() or user.username
