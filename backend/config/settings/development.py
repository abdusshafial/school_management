from .base import *

DEBUG = True
SECRET_KEY = SECRET_KEY or "development-only-key-not-for-production"
ALLOWED_HOSTS = ALLOWED_HOSTS or ["localhost", "127.0.0.1"]
REFRESH_COOKIE_SECURE = False
DATABASES["default"]["PASSWORD"] = os.getenv("POSTGRES_PASSWORD", "school_dev")
