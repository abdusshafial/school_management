from django.urls import path

from .directory import DirectoryView
from .views import CurrentUserView, LoginView, LogoutView, RefreshView, csrf_cookie

urlpatterns = [
    path("csrf/", csrf_cookie, name="auth-csrf"),
    path("login/", LoginView.as_view(), name="auth-login"),
    path("refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("directory/", DirectoryView.as_view(), name="auth-directory"),
    path("me/", CurrentUserView.as_view(), name="auth-me"),
]
