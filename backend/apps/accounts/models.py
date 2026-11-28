from django.conf import settings
from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.db.models import F, Q


class PortalRole(models.TextChoices):
    ADMIN = "admin", "Administrator"
    REGISTRAR = "registrar", "Registrar"
    TEACHER = "teacher", "Teacher"
    GUARDIAN = "guardian", "Parent"
    STUDENT = "student", "Student"
    ACCOUNTANT = "accountant", "Accountant"


class SchoolUserManager(UserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields["role"] = "superadmin"
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        SUPERADMIN = "superadmin", "SuperAdmin"
        PRINCIPAL = "principal", "Principal"
        REGISTRAR = "registrar", "Registrar"
        TEACHER = "teacher", "Teacher"
        STUDENT = "student", "Student"
        PARENT = "parent", "Parent"
        ACCOUNTANT = "accountant", "Accountant"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STUDENT)
    objects = SchoolUserManager()

    @property
    def school_role(self):
        if self.is_superuser or self.role == self.Role.PRINCIPAL:
            return PortalRole.ADMIN
        if self.role == self.Role.PARENT:
            return PortalRole.GUARDIAN
        return self.role

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(role="superadmin", is_superuser=True, is_staff=True)
                    | (~Q(role="superadmin") & Q(is_superuser=False))
                ),
                name="user_superadmin_matches_flags",
            ),
        ]


class ParentProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="parent_profile"
    )
    phone = models.CharField(max_length=24, blank=True)

    def __str__(self):
        return self.user.get_full_name() or self.user.username


class StaffProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="staff_profile"
    )
    employee_no = models.CharField(max_length=30, unique=True, null=True, blank=True)
    designation = models.CharField(max_length=80, blank=True)
    joined_on = models.DateField(null=True, blank=True)
    ended_on = models.DateField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(ended_on__isnull=True) | Q(ended_on__gte=F("joined_on")),
                name="staff_employment_dates_valid",
            ),
        ]

    def __str__(self):
        return self.user.get_full_name() or self.user.username


class TeacherProfile(models.Model):
    staff = models.OneToOneField(
        StaffProfile, on_delete=models.PROTECT, related_name="teacher_profile"
    )
    specialization = models.CharField(max_length=120, blank=True)

    def __str__(self):
        return str(self.staff)


class LeaveRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"

    staff = models.ForeignKey(StaffProfile, on_delete=models.PROTECT, related_name="leave_requests")
    leave_type = models.CharField(max_length=30)
    starts_on = models.DateField()
    ends_on = models.DateField()
    reason = models.TextField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    requested_at = models.DateTimeField(auto_now_add=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        null=True, blank=True, related_name="decided_leave_requests",
    )
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(ends_on__gte=F("starts_on")), name="leave_dates_valid"
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(status__in=("approved", "rejected"))
                    | Q(decided_by__isnull=False, decided_at__isnull=False)
                ),
                name="leave_decision_requires_reviewer",
            ),
        ]
