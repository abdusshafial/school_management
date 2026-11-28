from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/auth/", include("apps.accounts.api.urls")),
    path("api/v1/academic/", include("apps.academic.api.urls")),
    path("api/v1/", include("apps.students.api.urls")),
    path("api/v1/attendance/", include("apps.attendance.api.urls")),
    path("api/v1/exams/", include("apps.exams.api.urls")),
    path("api/v1/fees/", include("apps.fees.api.urls")),
    path("api/v1/communication/", include("apps.communication.api.urls")),
]
