from django.db.models import Q
from django.utils import timezone

from common.permissions import SCHOOL_OFFICE, Role
from common.query import SearchQuery, list_filters
from common.viewsets import SchoolRecordsViewSet

from ..models import Notice
from .serializers import NoticeSerializer


class NoticeViewSet(SchoolRecordsViewSet):
    read_roles = Role.values
    write_roles = SCHOOL_OFFICE
    serializer_class = NoticeSerializer

    def get_queryset(self):
        user = self.request.user
        role = user.school_role
        queryset = Notice.objects.prefetch_related("audiences", "sections")
        term = list_filters(self, SearchQuery).get("search")
        if term:
            queryset = queryset.filter(Q(title__icontains=term) | Q(body__icontains=term))
        publication = self.request.query_params.get("published") if self.action == "list" else None
        now = timezone.now()
        if role in self.write_roles:
            if publication == "false":
                return queryset.filter(published=False)
            if publication == "expired":
                return queryset.filter(published=True, published_at__lte=now, expires_at__lte=now)
            if publication != "true":
                return queryset
        queryset = queryset.filter(published=True, published_at__lte=now).filter(
            Q(expires_at__isnull=True) | Q(expires_at__gt=now)
        )
        if role in self.write_roles:
            return queryset

        roles = Q(audiences__role=user.role) | Q(audiences__isnull=True, audience__in=("all", role))
        sections = Q(sections__isnull=True)
        if role == Role.TEACHER:
            sections |= Q(sections__teachers=user)
        if role == Role.GUARDIAN:
            sections |= Q(sections__enrollments__student__guardians=user, sections__enrollments__is_active=True)
        if role == Role.STUDENT:
            sections |= Q(sections__enrollments__student__user=user, sections__enrollments__is_active=True)
        return queryset.filter(roles).filter(sections).distinct()
