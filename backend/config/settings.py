import os
from pathlib import Path
from datetime import timedelta
from dotenv import load_dotenv
from core.version import APP_VERSION

BASE_DIR = Path(__file__).resolve().parent.parent
# تحميل الإعدادات المحلية إن وُجد الملف، مع إبقاء الأسرار خارج Git.
load_dotenv(BASE_DIR / ".env")
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "")
if len(SECRET_KEY) < 50:
    raise RuntimeError("DJANGO_SECRET_KEY must be set to at least 50 characters.")
DEBUG = os.getenv("DJANGO_DEBUG", "0") == "1"
ALLOWED_HOSTS = [x.strip() for x in os.getenv("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if x.strip()]
INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "corsheaders", "rest_framework", "django_filters", "drf_spectacular", "core",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware", "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware", "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware", "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware", "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [], "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request", "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# محلياً نستعمل SQLite كما هو. في الاستضافة نفعّل PostgreSQL فقط عند وجود DATABASE_URL.
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if DATABASE_URL:
    import dj_database_url
    DATABASES = {
        "default": dj_database_url.parse(
            DATABASE_URL,
            conn_max_age=600,
            ssl_require=True,
        )
    }
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": DATA_DIR / "db.sqlite3"}}

AUTH_USER_MODEL = "core.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "ar"
TIME_ZONE = "Africa/Casablanca"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# التخزين المحلي يبقى الافتراضي. عند ضبط متغيرات S3 نستخدم حاوية خاصة
# وروابط تنزيل موقعة قصيرة العمر؛ لا نضع مفاتيح التخزين في الواجهة أو التطبيق.
ITQAN_S3_ENV = {
    "endpoint": os.getenv("ITQAN_S3_ENDPOINT", "").strip(),
    "region": os.getenv("ITQAN_S3_REGION", "").strip(),
    "bucket": os.getenv("ITQAN_S3_BUCKET", "").strip(),
    "access_key": os.getenv("ITQAN_S3_ACCESS_KEY_ID", "").strip(),
    "secret_key": os.getenv("ITQAN_S3_SECRET_ACCESS_KEY", "").strip(),
}
ITQAN_S3_CONFIGURED = any(ITQAN_S3_ENV.values())
if ITQAN_S3_CONFIGURED and not all(ITQAN_S3_ENV.values()):
    raise RuntimeError("Supabase S3 storage requires endpoint, region, bucket, access key and secret key.")

if ITQAN_S3_CONFIGURED:
    # Supabase S3 يحتاج Path-style وAWS Signature V4 حسب وثائقه الرسمية.
    AWS_S3_ENDPOINT_URL = ITQAN_S3_ENV["endpoint"]
    AWS_S3_REGION_NAME = ITQAN_S3_ENV["region"]
    AWS_STORAGE_BUCKET_NAME = ITQAN_S3_ENV["bucket"]
    AWS_ACCESS_KEY_ID = ITQAN_S3_ENV["access_key"]
    AWS_SECRET_ACCESS_KEY = ITQAN_S3_ENV["secret_key"]
    AWS_S3_ADDRESSING_STYLE = "path"
    AWS_S3_SIGNATURE_VERSION = "s3v4"
    AWS_S3_FILE_OVERWRITE = False
    AWS_DEFAULT_ACL = None
    AWS_QUERYSTRING_AUTH = True
    AWS_QUERYSTRING_EXPIRE = 900
    AWS_S3_OBJECT_PARAMETERS = {"CacheControl": "private, max-age=0, no-store"}
    STORAGES = {
        "default": {"BACKEND": "storages.backends.s3.S3Storage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
else:
    # التطوير المحلي يعمل دون أي حساب سحابي أو مفاتيح.
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
CORS_ALLOWED_ORIGINS = [x.strip() for x in os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:5173").split(",") if x.strip()]
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_FILTER_BACKENDS": ["django_filters.rest_framework.DjangoFilterBackend", "rest_framework.filters.SearchFilter", "rest_framework.filters.OrderingFilter"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
}
SIMPLE_JWT = {"ACCESS_TOKEN_LIFETIME": timedelta(minutes=30), "REFRESH_TOKEN_LIFETIME": timedelta(days=7), "AUTH_HEADER_TYPES": ("Bearer",)}
SPECTACULAR_SETTINGS = {"TITLE": "ALIOUA BTP API", "DESCRIPTION": "واجهة متابعة وتنسيق أعمال البناء", "VERSION": APP_VERSION, "SERVE_INCLUDE_SCHEMA": False}
if not DEBUG:
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    X_FRAME_OPTIONS = "DENY"

# Render ينهي TLS أمام التطبيق؛ نثق فقط في ترويسة البروكسي المعروفة.
# لا نفرض HTTPS على تشغيل LAN المحلي الذي لا يملك شهادة TLS.
if DATABASE_URL:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = os.getenv("DJANGO_SECURE_SSL_REDIRECT", "1") == "1"
else:
    SECURE_SSL_REDIRECT = os.getenv("DJANGO_SECURE_SSL_REDIRECT", "0") == "1"

# فعّل HSTS بعد التأكد من أن النطاق يعمل دائماً عبر HTTPS.
SECURE_HSTS_SECONDS = int(os.getenv("DJANGO_SECURE_HSTS_SECONDS", "0"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = os.getenv("DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS", "0") == "1"
SECURE_HSTS_PRELOAD = os.getenv("DJANGO_SECURE_HSTS_PRELOAD", "0") == "1"
