from rest_framework.routers import SimpleRouter

from .views import AttendanceViewSet

router = SimpleRouter()
router.register("records", AttendanceViewSet, basename="records")
urlpatterns = router.urls
