import os
from datetime import timedelta
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent


def env_bool(name, default=False):
    """Parse an explicit boolean environment setting."""
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_int(name, default, *, minimum=None):
    try:
        value = int(os.environ.get(name, str(default)))
    except (TypeError, ValueError) as exc:
        raise RuntimeError(f"{name} must be an integer") from exc
    if minimum is not None and value < minimum:
        raise RuntimeError(f"{name} must be at least {minimum}")
    return value


def env_float(name, default, *, minimum=None):
    try:
        value = float(os.environ.get(name, str(default)))
    except (TypeError, ValueError) as exc:
        raise RuntimeError(f"{name} must be a number") from exc
    if minimum is not None and value < minimum:
        raise RuntimeError(f"{name} must be at least {minimum}")
    return value


DEPLOYMENT_ENV = os.environ.get("TEAMFLOW_ENV", "development").strip().lower()
IS_PRODUCTION = DEPLOYMENT_ENV in {"production", "prod"}
DEBUG = env_bool("DJANGO_DEBUG", default=not IS_PRODUCTION)
if IS_PRODUCTION and DEBUG:
    raise RuntimeError("DJANGO_DEBUG must be False when TEAMFLOW_ENV=production")

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if not DEBUG or IS_PRODUCTION:
        raise RuntimeError("DJANGO_SECRET_KEY must be configured outside local debug mode")
    SECRET_KEY = "teamflow-development-key-not-for-production-2026"
if IS_PRODUCTION and (
    len(SECRET_KEY) < 50
    or SECRET_KEY.startswith("django-insecure-")
    or SECRET_KEY in {"change-this-before-internet-deployment", "replace-with-a-long-random-secret"}
):
    raise RuntimeError("DJANGO_SECRET_KEY must be a strong, non-placeholder value in production")

default_hosts = "" if IS_PRODUCTION else "127.0.0.1,localhost,testserver"
ALLOWED_HOSTS = [
    item.strip()
    for item in os.environ.get("DJANGO_ALLOWED_HOSTS", default_hosts).split(",")
    if item.strip()
]
if IS_PRODUCTION and not ALLOWED_HOSTS:
    raise RuntimeError("DJANGO_ALLOWED_HOSTS must be configured in production")

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "core",
    "administration_panel",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.middleware.SecurityHeadersMiddleware",
]

ROOT_URLCONF = "backend.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]
WSGI_APPLICATION = "backend.wsgi.application"
ASGI_APPLICATION = "backend.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": Path(os.environ.get("TEAMFLOW_DB_PATH", BASE_DIR / "db.sqlite3")),
        # SQLite ignores SELECT FOR UPDATE. Acquiring its write reservation at
        # atomic-transaction entry serializes competing roster/session changes
        # before they read state, rather than failing on a deferred lock upgrade.
        "OPTIONS": {"timeout": 20, "transaction_mode": "IMMEDIATE"},
    }
}

# DRF throttles must be shared by all application workers. A filesystem cache is
# dependency-free, works with SQLite, and is persisted in Docker's data volume.
CACHE_DIR = Path(os.environ.get("TEAMFLOW_CACHE_DIR", BASE_DIR / "cache"))
CACHE_DIR.mkdir(parents=True, exist_ok=True)
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
        "LOCATION": str(CACHE_DIR),
        "TIMEOUT": 300,
        "OPTIONS": {"MAX_ENTRIES": 10000},
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = os.environ.get("TEAMFLOW_TIME_ZONE", "Australia/Sydney")
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = Path(os.environ.get("TEAMFLOW_STATIC_ROOT", BASE_DIR / "staticfiles"))
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.environ.get("TEAMFLOW_MEDIA_ROOT", BASE_DIR / "media"))
if IS_PRODUCTION:
    FILE_UPLOAD_PERMISSIONS = 0o640
    FILE_UPLOAD_DIRECTORY_PERMISSIONS = 0o750
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "core.CustomUser"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "core.authentication.JWTCookieAuthentication",
        "core.authentication.SessionJWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_THROTTLE_RATES": {
        "login": "10/minute",
        "register": "5/hour",
        "anon": "120/hour",
        "user": "1200/hour",
    },
    "DEFAULT_RENDERER_CLASSES": ("rest_framework.renderers.JSONRenderer",),
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "CHECK_REVOKE_TOKEN": True,
}

default_frontend_origins = "" if IS_PRODUCTION else "http://127.0.0.1:5173,http://localhost:5173"
FRONTEND_ORIGINS = [
    item.strip()
    for item in os.environ.get("FRONTEND_ORIGINS", default_frontend_origins).split(",")
    if item.strip()
]
if IS_PRODUCTION and (not FRONTEND_ORIGINS or any(not origin.startswith("https://") for origin in FRONTEND_ORIGINS)):
    raise RuntimeError("FRONTEND_ORIGINS must contain explicit HTTPS origins in production")
CORS_ALLOWED_ORIGINS = FRONTEND_ORIGINS
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = FRONTEND_ORIGINS

COOKIE_SECURE = env_bool("TEAMFLOW_SECURE_COOKIES", default=IS_PRODUCTION)
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = COOKIE_SECURE
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = COOKIE_SECURE
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env_bool("TEAMFLOW_SSL_REDIRECT", default=IS_PRODUCTION)
SECURE_HSTS_SECONDS = int(os.environ.get("TEAMFLOW_HSTS_SECONDS", "31536000" if IS_PRODUCTION else "0"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("TEAMFLOW_HSTS_INCLUDE_SUBDOMAINS", default=IS_PRODUCTION)
SECURE_HSTS_PRELOAD = env_bool("TEAMFLOW_HSTS_PRELOAD", default=IS_PRODUCTION)
# Container health probes remain HTTP-only inside the private Docker network.
SECURE_REDIRECT_EXEMPT = [r"^api/health/$"]

if IS_PRODUCTION:
    unsafe_settings = []
    if not COOKIE_SECURE:
        unsafe_settings.append("TEAMFLOW_SECURE_COOKIES")
    if not SECURE_SSL_REDIRECT:
        unsafe_settings.append("TEAMFLOW_SSL_REDIRECT")
    if SECURE_HSTS_SECONDS <= 0:
        unsafe_settings.append("TEAMFLOW_HSTS_SECONDS")
    if unsafe_settings:
        names = ", ".join(unsafe_settings)
        raise RuntimeError(f"Unsafe production security settings: {names}")

PASSWORD_RESET_TIMEOUT = 3600
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
EXTERNAL_API_TIMEOUT_SECONDS = env_float("EXTERNAL_API_TIMEOUT_SECONDS", 3.0, minimum=0.1)
EXTERNAL_WEATHER_CACHE_SECONDS = env_int("EXTERNAL_WEATHER_CACHE_SECONDS", 1800, minimum=60)
