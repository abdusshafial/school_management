from django.conf import settings
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.csrf import csrf_failure as default_csrf_failure
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .serializers import CurrentUserSerializer


@never_cache
@require_GET
def csrf_cookie(request):
    return JsonResponse({"csrfToken": get_token(request)})


def csrf_failure(request, reason=""):
    if not request.path.startswith("/api/"):
        return default_csrf_failure(request, reason=reason)
    return JsonResponse({"detail": "CSRF validation failed.", "code": "csrf_failed"}, status=403)


def set_refresh_cookie(response, token):
    response.set_cookie(
        settings.REFRESH_COOKIE_NAME,
        token,
        max_age=int(api_settings.REFRESH_TOKEN_LIFETIME.total_seconds()),
        path=settings.REFRESH_COOKIE_PATH,
        httponly=True,
        secure=settings.REFRESH_COOKIE_SECURE,
        samesite="Lax",
    )


def clear_refresh_cookie(response):
    response.delete_cookie(
        settings.REFRESH_COOKIE_NAME, path=settings.REFRESH_COOKIE_PATH, samesite="Lax"
    )


@method_decorator([never_cache, csrf_protect], name="dispatch")
class LoginView(TokenObtainPairView):
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "login"

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        set_refresh_cookie(response, response.data.pop("refresh"))
        return response


@method_decorator([never_cache, csrf_protect], name="dispatch")
class RefreshView(TokenRefreshView):
    def post(self, request, *args, **kwargs):
        cookie = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if not cookie:
            raise InvalidToken("Refresh session is missing.")
        serializer = self.get_serializer(data={"refresh": cookie})
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as exc:
            raise InvalidToken(str(exc)) from exc

        data = dict(serializer.validated_data)
        refresh = data.pop("refresh", None)
        response = Response(data)
        if refresh:
            set_refresh_cookie(response, refresh)
        return response


@method_decorator([never_cache, csrf_protect], name="dispatch")
class LogoutView(APIView):
    authentication_classes = ()
    permission_classes = ()

    def post(self, request):
        cookie = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if cookie:
            try:
                RefreshToken(cookie).blacklist()
            except TokenError:
                pass  # An expired or already revoked session can still be cleared.
        response = Response(status=status.HTTP_204_NO_CONTENT)
        clear_refresh_cookie(response)
        return response


@method_decorator(never_cache, name="dispatch")
class CurrentUserView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        return Response(CurrentUserSerializer(request.user).data)
