from common.permissions import SCHOOL_OFFICE, Role
from common.viewsets import SchoolRecordsViewSet

from ..models import ClassLevel, SchoolYear, Section, Subject
from .serializers import ClassLevelSerializer, SchoolYearSerializer, SectionSerializer, SubjectSerializer


class AcademicViewSet(SchoolRecordsViewSet):
    read_roles = (*SCHOOL_OFFICE, Role.TEACHER)
    write_roles = SCHOOL_OFFICE


class SchoolYearViewSet(AcademicViewSet):
    queryset = SchoolYear.objects.all()
    serializer_class = SchoolYearSerializer


class ClassLevelViewSet(AcademicViewSet):
    queryset = ClassLevel.objects.all()
    serializer_class = ClassLevelSerializer


class SectionViewSet(AcademicViewSet):
    serializer_class = SectionSerializer

    def get_queryset(self):
        queryset = Section.objects.select_related("grade", "year").prefetch_related("teachers")
        if self.request.user.school_role == Role.TEACHER:
            queryset = queryset.filter(teachers=self.request.user)
        return queryset


class SubjectViewSet(AcademicViewSet):
    queryset = Subject.objects.select_related("grade")
    serializer_class = SubjectSerializer
