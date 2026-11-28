from django.core.exceptions import ImproperlyConfigured

from .base import *

if not SECRET_KEY or not ALLOWED_HOSTS or not DATABASES["default"]["PASSWORD"]:
    raise ImproperlyConfigured(
        "Set DJANGO_SECRET_KEY, DJANGO_ALLOWED_HOSTS and POSTGRES_PASSWORD."
    )

CSRF_COOKIE_SECURE = True
SESSION_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
if os.getenv("DJANGO_TRUST_HTTPS_PROXY") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
