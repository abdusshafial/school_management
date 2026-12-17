from decimal import Decimal
from uuid import uuid4

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Invoice, Payment


@transaction.atomic
def issue_invoice(*, enrollment, fee, reference):
    if (enrollment.section.year_id, enrollment.section.grade_id) != (fee.year_id, fee.class_level_id):
        raise ValidationError({"fee": "Use a fee for the enrolled class and school year."})
    invoice, _ = Invoice.objects.get_or_create(
        enrollment=enrollment, fee=fee, defaults={
            "reference": reference, "description": fee.description, "total": fee.amount,
            "due_on": fee.default_due_on, "issued_at": timezone.now(),
        },
    )
    return invoice


def _record_settled_transaction(
    *, invoice, kind, reference, amount, received_on, method,
    reverses=None, provider="", external_ref="", idempotency_key=None,
):
    invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
    identity = Q(reference=reference)
    if idempotency_key:
        identity |= Q(idempotency_key=idempotency_key)
    if external_ref:
        identity |= Q(provider=provider, external_ref=external_ref)
    matches = list(Payment.objects.filter(identity)[:2])
    if matches:
        existing = matches[0]
        if len(matches) != 1 or (
            existing.invoice_id, existing.kind, existing.amount, existing.received_on,
            existing.method, existing.reverses_id,
        ) != (invoice.pk, kind, amount, received_on, method, getattr(reverses, "pk", None)):
            raise ValidationError({"reference": "A different transaction already uses this identifier."})
        return existing
    if invoice.voided_at or amount <= 0:
        raise ValidationError({"amount": "Use an open invoice and a positive amount."})

    settled = invoice.payments.filter(status=Payment.Status.SUCCEEDED)
    if kind == Payment.Kind.REFUND:
        if reverses is None or not settled.filter(pk=reverses.pk, kind=Payment.Kind.PAYMENT).exists():
            raise ValidationError({"reverses": "Choose a settled payment on this invoice."})
        refunded = settled.filter(reverses=reverses).aggregate(total=Sum("amount", default=Decimal("0")))["total"]
        if amount > reverses.amount - refunded:
            raise ValidationError({"amount": "Refund exceeds the remaining refundable amount."})
    else:
        amounts = settled.aggregate(
            paid=Sum("amount", filter=Q(kind=Payment.Kind.PAYMENT), default=Decimal("0")),
            refunded=Sum("amount", filter=Q(kind=Payment.Kind.REFUND), default=Decimal("0")),
        )
        if amount > invoice.total - amounts["paid"] + amounts["refunded"]:
            raise ValidationError({"amount": "Payment exceeds the invoice balance."})

    return Payment.objects.create(
        invoice=invoice, kind=kind, reference=reference, amount=amount, received_on=received_on,
        method=method, reverses=reverses, provider=provider, external_ref=external_ref,
        idempotency_key=idempotency_key or uuid4(), settled_at=timezone.now(),
    )


@transaction.atomic
def record_payment(*, invoice, **fields):
    return _record_settled_transaction(invoice=invoice, kind=Payment.Kind.PAYMENT, **fields)


@transaction.atomic
def record_refund(*, payment, **fields):
    return _record_settled_transaction(
        invoice=payment.invoice, kind=Payment.Kind.REFUND, reverses=payment, method=payment.method, **fields
    )
