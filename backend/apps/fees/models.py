import uuid

from django.db import models
from django.db.models import Q

from apps.students.models import Enrollment


class Invoice(models.Model):
    reference = models.CharField(max_length=40, unique=True)
    enrollment = models.ForeignKey(Enrollment, on_delete=models.PROTECT, related_name="invoices")
    description = models.CharField(max_length=160)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    due_on = models.DateField()
    fee = models.ForeignKey("FeeStructure", on_delete=models.PROTECT, null=True, blank=True)
    issued_at = models.DateTimeField(null=True, blank=True)
    voided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-due_on", "id")
        constraints = [
            models.CheckConstraint(condition=models.Q(total__gt=0), name="positive_invoice_total"),
            models.UniqueConstraint(fields=("enrollment", "fee"), name="one_invoice_per_enrollment_fee"),
        ]

    def __str__(self):
        return f"{self.reference} � {self.enrollment.student}"


class Payment(models.Model):
    class Kind(models.TextChoices):
        PAYMENT = "payment", "Payment"
        REFUND = "refund", "Refund"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    class Method(models.TextChoices):
        CASH = "cash", "Cash"
        BANK = "bank", "Bank transfer"
        MOBILE = "mobile", "Mobile banking"

    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="payments")
    reference = models.CharField(max_length=50, unique=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    received_on = models.DateField()
    method = models.CharField(max_length=12, choices=Method)
    kind = models.CharField(max_length=8, choices=Kind.choices, default=Kind.PAYMENT)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SUCCEEDED)
    provider = models.CharField(max_length=30, blank=True)
    external_ref = models.CharField(max_length=100, blank=True)
    idempotency_key = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    reverses = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="refunds"
    )
    settled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-received_on", "id")
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="positive_payment_amount"),
            models.UniqueConstraint(
                fields=("provider", "external_ref"), condition=~Q(external_ref=""),
                name="unique_provider_payment_ref",
            ),
            models.CheckConstraint(
                condition=(
                    Q(kind="payment", reverses__isnull=True)
                    | Q(kind="refund", reverses__isnull=False)
                ),
                name="refund_requires_original_payment",
            ),
        ]


class FeeStructure(models.Model):
    year = models.ForeignKey("academic.SchoolYear", on_delete=models.PROTECT)
    class_level = models.ForeignKey("academic.ClassLevel", on_delete=models.PROTECT)
    code = models.CharField(max_length=40)
    description = models.CharField(max_length=160)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    default_due_on = models.DateField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("year", "class_level", "code"), name="unique_fee_code_per_year_class"),
            models.CheckConstraint(condition=Q(amount__gt=0), name="fee_amount_positive"),
        ]

    def __str__(self):
        return f"{self.code} · {self.class_level} · {self.year}"


StudentInvoice = Invoice
PaymentTransaction = Payment
