from django.db.models import Exists, OuterRef, Q, Subquery
from django.db.models.functions import JSONObject
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.academic.models import ClassLevel, SchoolYear, Section
from common.permissions import SCHOOL_OFFICE, Role
from common.query import SearchQuery, list_filters
from common.viewsets import SchoolCrudViewSet, SchoolRecordsViewSet

from ..access import scope_enrollments, scope_students
from ..models import Enrollment, Student
from ..services import bulk_promote_students, promote_student, save_enrollment
from .serializers import (
    BulkPromotionRequestSerializer,
    EnrollmentSerializer,
    PromotionRequestSerializer,
    StudentListQuery,
    StudentSerializer,
)


class StudentViewSet(SchoolCrudViewSet):
    read_roles = (*SCHOOL_OFFICE, Role.TEACHER, Role.GUARDIAN, Role.STUDENT)
    write_roles = SCHOOL_OFFICE
    serializer_class = StudentSerializer

    def get_queryset(self):
        user = self.request.user
        query = list_filters(self, StudentListQuery)
        records = scope_students(Student.objects.prefetch_related("guardians"), user)
        if query.get("search"):
            term = query["search"]
            records = records.filter(Q(full_name__icontains=term) | Q(student_number__icontains=term))
        if "active" in query:
            records = records.filter(is_active=query["active"])

        placements = scope_enrollments(
            Enrollment.objects.filter(student_id=OuterRef("pk"), is_active=True), user
        )
        placement_filters = {
            field: query[key] for key, field in (
                ("class_id", "section__grade_id"), ("section_id", "section_id"), ("year_id", "section__year_id")
            ) if key in query
        }
        if placement_filters:
            placements = placements.filter(**placement_filters)
            records = records.filter(Exists(placements))
        placement = placements.order_by("-section__year__starts_on", "-joined_on", "-pk").values(
            summary=JSONObject(
                class_id="section__grade_id", class_name="section__grade__name",
                section_id="section_id", section_name="section__name",
                year_id="section__year_id", year_name="section__year__name", roll_no="roll_no",
            )
        )[:1]
        return records.annotate(placement=Subquery(placement))

    @action(detail=False, methods=["get"], url_path="filter-options")
    def filter_options(self, request):
        sections = Section.objects.all()
        classes = ClassLevel.objects.all()
        years = SchoolYear.objects.all()
        if request.user.school_role not in SCHOOL_OFFICE:
            enrollments = scope_enrollments(Enrollment.objects.filter(is_active=True), request.user)
            sections = sections.filter(pk__in=enrollments.values("section_id"))
            classes = classes.filter(pk__in=sections.values("grade_id"))
            years = years.filter(pk__in=sections.values("year_id"))
        return Response({
            "classes": list(classes.values("id", "name")),
            "years": list(years.values("id", "name")),
            "sections": [
                {"id": section.pk, "class_id": section.grade_id, "year_id": section.year_id, "label": str(section)}
                for section in sections.select_related("grade", "year")
            ],
        })


class EnrollmentViewSet(SchoolRecordsViewSet):
    read_roles = (*StudentViewSet.read_roles, Role.ACCOUNTANT)
    write_roles = SCHOOL_OFFICE
    serializer_class = EnrollmentSerializer

    def get_queryset(self):
        queryset = Enrollment.objects.select_related("student", "section__grade", "section__year")
        term = list_filters(self, SearchQuery).get("search")
        if term:
            queryset = queryset.filter(Q(student__full_name__icontains=term) | Q(student__student_number__icontains=term))
        section = self.request.query_params.get("section", "")
        student = self.request.query_params.get("student", "")
        if section.isdecimal():
            queryset = queryset.filter(section_id=section)
        if student.isdecimal():
            queryset = queryset.filter(student_id=student)
        if self.request.query_params.get("active") == "true":
            queryset = queryset.filter(is_active=True, student__is_active=True)
        return scope_enrollments(queryset, self.request.user)

    def persist(self, serializer):
        save_enrollment(serializer)

    def promotion_payload(self, promotion):
        target = self.get_serializer(promotion.to_enrollment)
        return {"id": promotion.pk, "decision": promotion.decision, "enrollment": target.data}

    @action(detail=True, methods=["post"])
    def promote(self, request, pk=None):
        source = self.get_object()
        serializer = PromotionRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        promotion = promote_student(source=source, decided_by=request.user, **serializer.validated_data)
        return Response(self.promotion_payload(promotion))

    @action(detail=False, methods=["post"], url_path="bulk-promote")
    def bulk_promote(self, request):
        serializer = BulkPromotionRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        promotions = bulk_promote_students(decided_by=request.user, **serializer.validated_data)
        return Response({"count": len(promotions), "results": [
            self.promotion_payload(promotion) for promotion in promotions
        ]})
