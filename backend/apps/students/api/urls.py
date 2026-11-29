from rest_framework.routers import SimpleRouter

from .admission_views import ApplicationViewSet, IntakeViewSet
from .views import StudentViewSet, EnrollmentViewSet

router = SimpleRouter()
router.register("students", StudentViewSet, basename="students")
router.register("enrollments", EnrollmentViewSet, basename="enrollments")
router.register("admissions/intakes", IntakeViewSet, basename="admission-intakes")
router.register("admissions/applications", ApplicationViewSet, basename="admission-applications")
urlpatterns = router.urls
