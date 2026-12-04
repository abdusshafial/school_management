from rest_framework.routers import SimpleRouter

from .grade_sheet_views import GradeSheetViewSet
from .views import (
    ExamResultViewSet, ExamSessionViewSet, ExamViewSet, GradeBandViewSet, GradingSchemeViewSet, ResultViewSet,
)

router = SimpleRouter()
router.register("schedule", ExamViewSet, basename="schedule")
router.register("results", ResultViewSet, basename="results")
router.register("sessions", ExamSessionViewSet, basename="exam-sessions")
router.register("report-cards", ExamResultViewSet, basename="exam-report-cards")
router.register("grading-scales", GradingSchemeViewSet, basename="exam-grading-scales")
router.register("grade-bands", GradeBandViewSet, basename="exam-grade-bands")
router.register("grade-sheets", GradeSheetViewSet, basename="grade-sheets")
urlpatterns = router.urls
