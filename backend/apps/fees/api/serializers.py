from django.utils import timezone
from rest_framework import serializers

from apps.students.models import Enrollment

from ..models import FeeStructure, Invoice, Payment
from ..services import record_payment


class InvoiceSerializer(serializers.ModelSerializer):
    student_name = serializers.StringRelatedField(source="enrollment.student", read_only=True)
    label = serializers.StringRelatedField(source="*", read_only=True)
    paid = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    balance = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = Invoice
        fields = (
            "id", "reference", "label", "enrollment", "description", "total",
            "due_on", "student_name", "paid", "balance", "fee", "voided_at",
        )

        read_only_fields = ("fee", "voided_at")

    def validate(self, attrs):
        if "total" in attrs and attrs["total"] <= 0:
            raise serializers.ValidationError({"total": "Enter a positive amount."})
        if self.instance:
            for key in ("reference", "enrollment", "total"):
                if key in attrs and attrs[key] != getattr(self.instance, key):
                    raise serializers.ValidationError({key: "This field is fixed after the invoice is issued."})
        return attrs

    def create(self, validated_data):
        return super().create({**validated_data, "issued_at": timezone.now()})


class PaymentSerializer(serializers.ModelSerializer):
    idempotency_key = serializers.UUIDField(required=False, write_only=True)
    reference = serializers.CharField(max_length=50)
    invoice_reference = serializers.CharField(source="invoice.reference", read_only=True)
    student_name = serializers.StringRelatedField(source="invoice.enrollment.student", read_only=True)

    class Meta:
        model = Payment
        fields = ("id", "invoice", "invoice_reference", "reference", "amount", "received_on", "method", "student_name", "idempotency_key")

    def validate_amount(self, amount):
        if amount <= 0:
            raise serializers.ValidationError("Enter a positive amount.")
        return amount

    def validate_received_on(self, date):
        if date > timezone.localdate():
            raise serializers.ValidationError("Use today or an earlier date.")
        return date

    def create(self, validated_data):
        return record_payment(**validated_data)


class FeeStructureSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeeStructure
        fields = ("id", "year", "class_level", "code", "description", "amount", "default_due_on")

    def validate_amount(self, amount):
        if amount <= 0:
            raise serializers.ValidationError("Use a positive amount.")
        return amount


class IssueInvoiceSerializer(serializers.Serializer):
    fee = serializers.PrimaryKeyRelatedField(queryset=FeeStructure.objects.all())
    enrollment = serializers.PrimaryKeyRelatedField(queryset=Enrollment.objects.select_related("section"))
    reference = serializers.CharField(max_length=40)


class RefundSerializer(serializers.Serializer):
    reference = serializers.CharField(max_length=50)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    received_on = serializers.DateField()
    idempotency_key = serializers.UUIDField(required=False)

    def validate_received_on(self, date):
        if date > timezone.localdate():
            raise serializers.ValidationError("Use today or an earlier date.")
        return date
