from decimal import Decimal

from rest_framework import serializers

from common.query import RecordIdField

from ..models import GradeSheet


class RevisionSerializer(serializers.Serializer):
    revision = serializers.IntegerField(min_value=0, max_value=2147483647)


class MarksCriterion(serializers.Serializer):
    label = serializers.CharField(max_length=80)
    maximum = serializers.DecimalField(max_digits=7, decimal_places=2, min_value=Decimal("0.01"))


class RatingCriterion(serializers.Serializer):
    label = serializers.CharField(max_length=80)
    point = serializers.DecimalField(max_digits=4, decimal_places=2, min_value=0)
    passed = serializers.BooleanField()


class GradeSheetSetupSerializer(RevisionSerializer):
    mode = serializers.ChoiceField(choices=GradeSheet.Mode.choices)
    criteria = serializers.ListField(child=serializers.DictField(), allow_empty=False, max_length=20)

    def validate(self, attrs):
        criterion = MarksCriterion if attrs["mode"] == GradeSheet.Mode.MARKS else RatingCriterion
        values = criterion(data=attrs["criteria"], many=True)
        values.is_valid(raise_exception=True)
        labels = {item["label"].casefold() for item in values.validated_data}
        if len(labels) != len(values.validated_data):
            raise serializers.ValidationError({"criteria": "Use a different name for each item."})
        attrs["criteria"] = values.data
        return attrs


class GradeEntrySerializer(serializers.Serializer):
    enrollment = RecordIdField()
    marks = serializers.ListField(
        child=serializers.DecimalField(max_digits=7, decimal_places=2, min_value=0, allow_null=True),
        max_length=20, required=False, default=list,
    )
    rating = serializers.CharField(max_length=80, allow_blank=True, required=False, default="")
    absent = serializers.BooleanField(default=False)


class GradeDraftSerializer(RevisionSerializer):
    entries = GradeEntrySerializer(many=True, allow_empty=False, max_length=1000)

    def validate_entries(self, entries):
        if len({entry["enrollment"] for entry in entries}) != len(entries):
            raise serializers.ValidationError("Enter each student once.")
        return entries


class GradeTransitionSerializer(RevisionSerializer):
    action = serializers.ChoiceField(choices=("submit", "approve", "request_unlock", "approve_unlock", "reject_unlock"))
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")

    def validate(self, attrs):
        if attrs["action"] == "request_unlock" and not attrs["reason"]:
            raise serializers.ValidationError({"reason": "Explain why the grades need to change."})
        return attrs
