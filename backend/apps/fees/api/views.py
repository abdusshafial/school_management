from decimal import Decimal

from django.db.models import F, Q, Sum
from django.utils import timezone
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.students.access import scope_enrollments
from common.permissions import Role, SchoolRolePermission
from common.query import SearchQuery, list_filters
from common.viewsets import SchoolRecordsViewSet, WriteConflictMixin

from ..models import FeeStructure, Invoice, Payment
from ..services import issue_invoice, record_refund
from .serializers import FeeStructureSerializer, InvoiceSerializer, IssueInvoiceSerializer, PaymentSerializer, RefundSerializer

FINANCE_WRITE = (Role.ADMIN, Role.ACCOUNTANT)
FINANCE_READ = (*FINANCE_WRITE, Role.GUARDIAN, Role.STUDENT)


class InvoiceQuery(SearchQuery):
    balance_status = serializers.ChoiceField(choices=("outstanding", "settled", "overdue"), required=False)


class InvoiceViewSet(SchoolRecordsViewSet):
    read_roles = FINANCE_READ
    write_roles = FINANCE_WRITE
    serializer_class = InvoiceSerializer

    def get_queryset(self):
        invoices = (
            Invoice.objects.select_related("enrollment__student")
            .annotate(
                gross_paid=Sum("payments__amount", filter=Q(payments__kind=Payment.Kind.PAYMENT,
                               payments__status=Payment.Status.SUCCEEDED), default=Decimal("0")),
                refunded=Sum("payments__amount", filter=Q(payments__kind=Payment.Kind.REFUND,
                             payments__status=Payment.Status.SUCCEEDED), default=Decimal("0")),
            )
            .annotate(paid=F("gross_paid") - F("refunded"), balance=F("total") - F("gross_paid") + F("refunded"))
            .order_by("-due_on", "id")
        )
        filters = list_filters(self, InvoiceQuery)
        term = filters.get("search")
        if term:
            invoices = invoices.filter(
                Q(reference__icontains=term) | Q(enrollment__student__full_name__icontains=term)
                | Q(enrollment__student__student_number__icontains=term)
            )
        if filters.get("balance_status") == "outstanding":
            invoices = invoices.filter(balance__gt=0)
        elif filters.get("balance_status") == "settled":
            invoices = invoices.filter(balance__lte=0)
        elif filters.get("balance_status") == "overdue":
            invoices = invoices.filter(balance__gt=0, due_on__lt=timezone.localdate(), voided_at__isnull=True)
        return scope_enrollments(invoices, self.request.user, prefix="enrollment__")

    def perform_create(self, serializer):
        super().perform_create(serializer)
        instance = serializer.instance
        instance.paid = Decimal("0")
        instance.balance = instance.total

    @action(detail=False, methods=["post"])
    def issue(self, request):
        serializer = IssueInvoiceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invoice = issue_invoice(**serializer.validated_data)
        return Response(self.get_serializer(self.get_queryset().get(pk=invoice.pk)).data)


class PaymentQuery(SearchQuery):
    method = serializers.ChoiceField(choices=Payment.Method.choices, required=False)


class PaymentViewSet(WriteConflictMixin, mixins.CreateModelMixin, viewsets.ReadOnlyModelViewSet):
    permission_classes = (SchoolRolePermission,)
    read_roles = FINANCE_READ
    write_roles = FINANCE_WRITE
    serializer_class = PaymentSerializer

    def get_queryset(self):
        records = Payment.objects.select_related("invoice__enrollment__student").filter(
            status=Payment.Status.SUCCEEDED, kind=Payment.Kind.PAYMENT
        )
        filters = list_filters(self, PaymentQuery)
        term = filters.get("search")
        if term:
            records = records.filter(
                Q(reference__icontains=term) | Q(invoice__reference__icontains=term)
                | Q(invoice__enrollment__student__full_name__icontains=term)
                | Q(invoice__enrollment__student__student_number__icontains=term)
            )
        if filters.get("method"):
            records = records.filter(method=filters["method"])
        return scope_enrollments(records, self.request.user, prefix="invoice__enrollment__")


    @action(detail=True, methods=["post"])
    def refund(self, request, pk=None):
        serializer = RefundSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        refund = record_refund(payment=self.get_object(), **serializer.validated_data)
        return Response(self.get_serializer(refund).data)


class FeeStructureViewSet(SchoolRecordsViewSet):
    read_roles = write_roles = FINANCE_WRITE
    queryset = FeeStructure.objects.order_by("-year__starts_on", "class_level", "code")
    serializer_class = FeeStructureSerializer
