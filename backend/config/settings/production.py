import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from .base import *


def env_list(name):
    return [value.strip() for value in os.environ.get(name, "").split(",") if value.strip()]


if not SECRET_KEY or not ALLOWED_HOSTS or not DATABASES["default"]["PASSWORD"]:
    raise ImproperlyConfigured(
        "Set DJANGO_SECRET_KEY, DJANGO_ALLOWED_HOSTS and POSTGRES_PASSWORD."
    )

DEBUG = False
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = True
REFRESH_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
try:
    SECURE_HSTS_SECONDS = int(os.getenv("DJANGO_HSTS_SECONDS", "300"))
except ValueError as error:
    raise ImproperlyConfigured("DJANGO_HSTS_SECONDS must be a nonnegative integer.") from error
if SECURE_HSTS_SECONDS < 0:
    raise ImproperlyConfigured("DJANGO_HSTS_SECONDS must be a nonnegative integer.")

if os.getenv("DJANGO_TRUST_HTTPS_PROXY") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

STATIC_ROOT = Path(os.getenv("DJANGO_STATIC_ROOT") or STATIC_ROOT)
MEDIA_ROOT = Path(os.getenv("DJANGO_MEDIA_ROOT") or BASE_DIR / "private-media")
MEDIA_URL = "/media/"

postgres_options = {
    key: value
    for key, variable in (("sslmode", "POSTGRES_SSLMODE"), ("sslrootcert", "POSTGRES_SSLROOTCERT"))
    if (value := os.getenv(variable))
}
if postgres_options:
    DATABASES["default"] = {**DATABASES["default"], "OPTIONS": postgres_options}

jwt_signing_key = os.getenv("DJANGO_JWT_SIGNING_KEY")
if jwt_signing_key:
    SIMPLE_JWT = {**SIMPLE_JWT, "SIGNING_KEY": jwt_signing_key}

CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")
CORS_ALLOWED_ORIGINS = env_list("DJANGO_CORS_ALLOWED_ORIGINS")

if CORS_ALLOWED_ORIGINS:
    INSTALLED_APPS = [*INSTALLED_APPS, "corsheaders"]
    MIDDLEWARE = ["corsheaders.middleware.CorsMiddleware", *MIDDLEWARE]
    CORS_ALLOW_CREDENTIALS = True
    CORS_URLS_REGEX = r"^/api/"
