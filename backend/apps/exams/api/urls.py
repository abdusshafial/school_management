from rest_framework.routers import SimpleRouter

from .views import ExamResultViewSet, ExamSessionViewSet, ExamViewSet, ResultViewSet

router = SimpleRouter()
router.register("schedule", ExamViewSet, basename="schedule")
router.register("results", ResultViewSet, basename="results")
router.register("sessions", ExamSessionViewSet, basename="exam-sessions")
router.register("report-cards", ExamResultViewSet, basename="exam-report-cards")
urlpatterns = router.urls
