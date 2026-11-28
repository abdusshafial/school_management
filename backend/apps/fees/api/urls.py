from rest_framework.routers import SimpleRouter

from .views import FeeStructureViewSet, InvoiceViewSet, PaymentViewSet

router = SimpleRouter()
router.register("invoices", InvoiceViewSet, basename="invoices")
router.register("payments", PaymentViewSet, basename="payments")
router.register("structures", FeeStructureViewSet, basename="fee-structures")
urlpatterns = router.urls
