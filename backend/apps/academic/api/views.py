from django.db.models import Exists, OuterRef, Q

from common.permissions import SCHOOL_OFFICE, Role
from common.query import RecordIdField, SearchQuery, list_filters
from common.viewsets import SchoolCrudViewSet, SchoolRecordsViewSet

from ..models import ClassLevel, ClassSubject, SchoolYear, Section, Subject
from .serializers import ClassLevelSerializer, SchoolYearSerializer, SectionSerializer, SubjectSerializer


class SectionQuery(SearchQuery):
    class_id = RecordIdField(required=False)
    year_id = RecordIdField(required=False)


class SubjectQuery(SearchQuery):
    class_id = RecordIdField(required=False)


class AcademicPermissions:
    read_roles = (*SCHOOL_OFFICE, Role.TEACHER)
    write_roles = SCHOOL_OFFICE


class SchoolYearViewSet(AcademicPermissions, SchoolRecordsViewSet):
    queryset = SchoolYear.objects.all()
    serializer_class = SchoolYearSerializer


class ClassLevelViewSet(AcademicPermissions, SchoolCrudViewSet):
    serializer_class = ClassLevelSerializer

    def get_queryset(self):
        query = list_filters(self, SearchQuery)
        classes = ClassLevel.objects.all()
        if query.get("search"):
            classes = classes.filter(name__icontains=query["search"])
        return classes


class SectionViewSet(AcademicPermissions, SchoolCrudViewSet):
    serializer_class = SectionSerializer

    def get_queryset(self):
        query = list_filters(self, SectionQuery)
        sections = Section.objects.select_related("grade", "year").prefetch_related("teachers")
        if self.request.user.school_role == Role.TEACHER:
            sections = sections.filter(teachers=self.request.user)
        if "class_id" in query:
            sections = sections.filter(grade_id=query["class_id"])
        if "year_id" in query:
            sections = sections.filter(year_id=query["year_id"])
        if query.get("search"):
            term = query["search"]
            sections = sections.filter(Q(name__icontains=term) | Q(grade__name__icontains=term) |
                                       Q(year__name__icontains=term))
        return sections


class SubjectViewSet(AcademicPermissions, SchoolCrudViewSet):
    serializer_class = SubjectSerializer

    def get_queryset(self):
        query = list_filters(self, SubjectQuery)
        subjects = Subject.objects.select_related("grade")
        if "class_id" in query:
            curriculum = ClassSubject.objects.filter(
                subject_id=OuterRef("pk"), class_level_id=query["class_id"]
            )
            subjects = subjects.filter(Q(grade_id=query["class_id"]) | Exists(curriculum))
        if query.get("search"):
            term = query["search"]
            subjects = subjects.filter(Q(name__icontains=term) | Q(code__icontains=term))
        return subjects

    def delete_record(self, instance):
        ClassSubject.objects.filter(subject=instance).delete()
        super().delete_record(instance)
