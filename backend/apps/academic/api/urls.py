from rest_framework.routers import SimpleRouter

from .views import SchoolYearViewSet, ClassLevelViewSet, SectionViewSet, SubjectViewSet

router = SimpleRouter()
router.register("years", SchoolYearViewSet, basename="years")
router.register("classes", ClassLevelViewSet, basename="classes")
router.register("sections", SectionViewSet, basename="sections")
router.register("subjects", SubjectViewSet, basename="subjects")
urlpatterns = router.urls
