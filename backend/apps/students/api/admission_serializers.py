from django.db import transaction
from django.utils import timezone
from PIL import Image
from rest_framework import serializers

from common.query import SearchQuery

from ..models import AdmissionApplication, AdmissionIntake

PHOTO_TYPES = {"JPEG": "image/jpeg", "PNG": "image/png"}
MAX_PHOTO_SIZE = 2 * 1024 * 1024


class IntakeQuery(serializers.Serializer):
    accepting = serializers.BooleanField(required=False)


class IntakeSerializer(serializers.ModelSerializer):
    year_name = serializers.CharField(source="year.name", read_only=True)
    class_name = serializers.CharField(source="class_level.name", read_only=True)
    label = serializers.StringRelatedField(source="*", read_only=True)

    class Meta:
        model = AdmissionIntake
        fields = ("id", "year", "class_level", "is_open", "year_name", "class_name", "label")

    def validate(self, attrs):
        if self.instance:
            for field in ("year", "class_level"):
                if field in attrs and attrs[field].pk != getattr(self.instance, f"{field}_id"):
                    raise serializers.ValidationError({field: "Create a new intake for another year or class."})
        return attrs


class ApplicationQuery(SearchQuery):
    status = serializers.ChoiceField(choices=AdmissionApplication.Status.choices, required=False)


class ApplicationSummarySerializer(serializers.ModelSerializer):
    intake_label = serializers.StringRelatedField(source="intake", read_only=True)

    class Meta:
        model = AdmissionApplication
        fields = ("id", "intake", "intake_label", "full_name", "status", "submitted_at")
        read_only_fields = ("status", "submitted_at")


class ApplicationSerializer(ApplicationSummarySerializer):
    photo = serializers.FileField(write_only=True)
    next_statuses = serializers.ListField(child=serializers.CharField(), read_only=True)

    class Meta(ApplicationSummarySerializer.Meta):
        fields = ApplicationSummarySerializer.Meta.fields + (
            "date_of_birth", "photo", "identity_number", "guardian_name", "guardian_phone",
            "address", "previous_school", "next_statuses",
        )

    def validate_date_of_birth(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("Use today or an earlier date.")
        return value

    def validate_guardian_phone(self, value):
        if any(not (character.isdecimal() or character in "+-() ") for character in value):
            raise serializers.ValidationError("Enter a phone number with digits, spaces, or + - ( ).")
        if not 7 <= sum(character.isdecimal() for character in value) <= 15:
            raise serializers.ValidationError("Enter a phone number with 7 to 15 digits.")
        return value

    def validate_photo(self, photo):
        if photo.size > MAX_PHOTO_SIZE:
            raise serializers.ValidationError("Use a photo up to 2 MB.")
        try:
            with Image.open(photo, formats=tuple(PHOTO_TYPES)) as image:
                if max(image.size) > 4096:
                    raise serializers.ValidationError("Use a photo up to 4096 pixels on each side.")
                image.load()
                content_type = PHOTO_TYPES[image.format]
        except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
            raise serializers.ValidationError("Upload a valid JPEG or PNG photo.") from error
        photo.seek(0)
        return photo.read(), content_type

    @transaction.atomic
    def create(self, validated_data):
        intake = AdmissionIntake.objects.select_for_update().get(pk=validated_data["intake"].pk)
        if not intake.is_open:
            raise serializers.ValidationError({"intake": "This intake is closed for new applications."})
        photo, content_type = validated_data.pop("photo")
        return super().create({**validated_data, "photo": photo, "photo_content_type": content_type})


class ApplicationDecisionSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=AdmissionApplication.Status.choices)
