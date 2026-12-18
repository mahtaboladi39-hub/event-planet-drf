import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured


BASE_DIR = Path(__file__).resolve().parent.parent
APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
if APP_ENV not in {"development", "production"}:
    raise ImproperlyConfigured("APP_ENV must be either development or production.")

debug_value = os.getenv("DEBUG", "").strip().lower()
if debug_value and debug_value not in {"1", "true", "yes", "0", "false", "no"}:
    raise ImproperlyConfigured("DEBUG must be True or False.")
DEBUG = debug_value in {"1", "true", "yes"} if debug_value else APP_ENV == "development"
if APP_ENV == "production" and DEBUG:
    raise ImproperlyConfigured("DEBUG must be False in production.")

SECRET_KEY = os.getenv("SECRET_KEY", "").strip()
if not SECRET_KEY:
    if APP_ENV == "production":
        raise ImproperlyConfigured("SECRET_KEY is required in production.")
    SECRET_KEY = "unsafe-development-key-change-me"
if APP_ENV == "production" and (
    len(SECRET_KEY) < 50
    or len(set(SECRET_KEY)) < 20
    or any(marker in SECRET_KEY.lower() for marker in ("change-me", "replace", "development", "example"))
):
    raise ImproperlyConfigured("Production SECRET_KEY must be a strong, non-placeholder value.")

allowed_hosts_value = os.getenv("ALLOWED_HOSTS", "").strip()
if APP_ENV == "production" and not allowed_hosts_value:
    raise ImproperlyConfigured("ALLOWED_HOSTS must be set in production.")
ALLOWED_HOSTS = [host.strip() for host in (allowed_hosts_value or "localhost,127.0.0.1").split(",") if host.strip()]
if APP_ENV == "production":
    if not ALLOWED_HOSTS or "*" in ALLOWED_HOSTS or ALLOWED_HOSTS == ["localhost", "127.0.0.1"]:
        raise ImproperlyConfigured("Production ALLOWED_HOSTS must list explicit host names.")
    database_defaults = {"DB_NAME": "eventplanet", "DB_USER": "eventplanet", "DB_PASSWORD": "eventplanet", "DB_HOST": "localhost"}
    for variable, unsafe_default in database_defaults.items():
        value = os.getenv(variable, "").strip()
        if not value or value == unsafe_default or any(marker in value.lower() for marker in ("change-me", "replace", "example", "local-only", "change-before")):
            raise ImproperlyConfigured(f"{variable} must be set to a production value.")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework.authtoken",
    "core",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": os.getenv("DB_NAME", "eventplanet"),
    "USER": os.getenv("DB_USER", "eventplanet"),
    "PASSWORD": os.getenv("DB_PASSWORD", "eventplanet"),
    "HOST": os.getenv("DB_HOST", "localhost"),
    "PORT": os.getenv("DB_PORT", "5432"),
}}

AUTH_USER_MODEL = "core.User"
AUTHENTICATION_BACKENDS = ["core.auth_backends.EmailRoleBackend"]
# Duplicate role-scoped accounts intentionally share email; login selects an account by role.
SILENCED_SYSTEM_CHECKS = ["auth.W004"]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Tehran"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.TokenAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
}
