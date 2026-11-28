from common.permissions import Role


def scope_students(queryset, user):
    if user.school_role == Role.GUARDIAN:
        return queryset.filter(guardians=user)
    if user.school_role == Role.STUDENT:
        return queryset.filter(user=user)
    if user.school_role == Role.TEACHER:
        return queryset.filter(enrollments__section__teachers=user).distinct()
    return queryset


def scope_enrollments(queryset, user, prefix=""):
    filters = {
        Role.GUARDIAN: "student__guardians",
        Role.STUDENT: "student__user",
        Role.TEACHER: "section__teachers",
    }
    field = filters.get(user.school_role)
    return queryset.filter(**{prefix + field: user}) if field else queryset
