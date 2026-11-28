from rest_framework.routers import SimpleRouter

from .views import StudentViewSet, EnrollmentViewSet

router = SimpleRouter()
router.register("students", StudentViewSet, basename="students")
router.register("enrollments", EnrollmentViewSet, basename="enrollments")
urlpatterns = router.urls
