"""Thiết lập chung cho dự án webEnglishCenter."""

from datetime import timedelta
from pathlib import Path

import environ

# ============================================================================
# 1) ĐƯỜNG DẪN CƠ BẢN & ENV
# ============================================================================
BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(
    DEBUG=(bool, False),
)
env_file = BASE_DIR / ".env"
if env_file.exists():
    environ.Env.read_env(env_file)

# ============================================================================
# 2) CÁC BIẾN NỀN TẢNG CƠ BẢN
# ============================================================================
SECRET_KEY = env("SECRET_KEY", default="django-insecure-change-me")
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])
SITE_ID = env.int("SITE_ID", default=1)

# Ngôn ngữ & múi giờ
LANGUAGE_CODE = "vi"
TIME_ZONE = "Asia/Ho_Chi_Minh"
USE_I18N = True
USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ============================================================================
# 3) ỨNG DỤNG (APPS)
#    - Chia nhóm: Django core / Bên thứ ba / Ứng dụng nội bộ
# ============================================================================
INSTALLED_APPS = [
    # --- Django core ---
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sites",
    "django.contrib.postgres",
    # --- Third-party ---
    "rest_framework",
    "django_filters",
    "import_export",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "axes",
    "constance",
    "constance.backends.database",
    "simple_history",
    "auditlog",
    "django_celery_beat",
    "django_celery_results",
    # --- Local apps ---
    "main",
]

# ============================================================================
# 4) MIDDLEWARE
# ============================================================================
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "axes.middleware.AxesMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "simple_history.middleware.HistoryRequestMiddleware",
]

# ============================================================================
# 5) URL / WSGI / ASGI / TEMPLATES
# ============================================================================
ROOT_URLCONF = "webEnglishCenter.urls"
WSGI_APPLICATION = "webEnglishCenter.wsgi.application"
ASGI_APPLICATION = "webEnglishCenter.asgi.application"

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
            ],
        },
    },
]

# ============================================================================
# 6) DATABASE (PostgreSQL)
#     - Ưu tiên DATABASE_URL nếu có; nếu không build từ biến lẻ.
# ============================================================================
POSTGRES_USER = env("POSTGRES_USER", default="webenglishcenter")
POSTGRES_PASSWORD = env("POSTGRES_PASSWORD", default="webenglishcenter")
POSTGRES_DB = env("POSTGRES_DB", default="webenglishcenter")
POSTGRES_HOST = env("POSTGRES_HOST", default="postgres")
POSTGRES_PORT = env("POSTGRES_PORT", default="5432")
POSTGRES_CONN_MAX_AGE = env.int("POSTGRES_CONN_MAX_AGE", default=60)
POSTGRES_CONN_TIMEOUT = env.int("POSTGRES_CONN_TIMEOUT", default=5)

DATABASES = {
    "default": env.db(
        "DATABASE_URL",
        default=(
            f"postgres://{POSTGRES_USER}:{POSTGRES_PASSWORD}"
            f"@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
        ),
    )
}
DATABASES["default"]["CONN_MAX_AGE"] = POSTGRES_CONN_MAX_AGE
DATABASES["default"]["OPTIONS"] = {
    **DATABASES["default"].get("OPTIONS", {}),
    "connect_timeout": POSTGRES_CONN_TIMEOUT,
}

# ============================================================================
# 7) XÁC THỰC & BẢO MẬT (PASSWORD, BACKENDS, ALLAUTH, AXES)
# ============================================================================
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesBackend",  # chặn brute-force
    "django.contrib.auth.backends.ModelBackend",  # Django mặc định
    "allauth.account.auth_backends.AuthenticationBackend",  # allauth
]

# Đường chuyển hướng sau đăng nhập/đăng xuất
LOGIN_REDIRECT_URL = env("LOGIN_REDIRECT_URL", default="/post-login/")
ACCOUNT_LOGOUT_REDIRECT_URL = env(
    "ACCOUNT_LOGOUT_REDIRECT_URL", default="/accounts/login/"
)

# allauth — chặn đăng ký: dùng Adapter tùy biến của bạn
ACCOUNT_ADAPTER = "main.adapters.NoSignupAdapter"
# Chỉ cho phép đăng nhập bằng username (tùy cấu hình của bạn)
ACCOUNT_LOGIN_METHODS = {"username"}
# Không có đăng ký => không cần trường signup
ACCOUNT_SIGNUP_FIELDS: list[str] = ["email"]
# Xác minh email (bạn đang để optional; giữ nguyên)
ACCOUNT_EMAIL_VERIFICATION = env("ACCOUNT_EMAIL_VERIFICATION", default="optional")
# Giới hạn tốc độ đăng nhập thất bại
ACCOUNT_RATE_LIMITS = {
    "login_failed": env("ACCOUNT_RATE_LIMIT_LOGIN_FAILED", default="5/10m"),
}

# django-axes
AXES_FAILURE_LIMIT = env.int("AXES_FAILURE_LIMIT", default=5)
AXES_COOLOFF_TIME = timedelta(minutes=env.int("AXES_COOLOFF_MINUTES", default=15))
AXES_RESET_ON_SUCCESS = True
AXES_LOCKOUT_TEMPLATE = "public/lockout.html"

# ============================================================================
# 8) REST FRAMEWORK
# ============================================================================
REST_FRAMEWORK = {
    "DEFAULT_FILTER_BACKENDS": ["django_filters.rest_framework.DjangoFilterBackend"],
}

# ============================================================================
# 9) CONSTANCE (Cấu hình động)
# ============================================================================
CONSTANCE_BACKEND = "constance.backends.database.DatabaseBackend"
CONSTANCE_CONFIG = {
    "DEFAULT_TUITION": (1500000, "Học phí mặc định (VND)", int),
    "VAT_PERCENT": (8.0, "Thuế VAT (%)", float),
    "DISCOUNT_PERCENT": (5.0, "Mức giảm học phí mặc định (%)", float),
}
CONSTANCE_CONFIG_FIELDSETS = {
    "Tài chính": ("DEFAULT_TUITION", "VAT_PERCENT", "DISCOUNT_PERCENT"),
}

# simple-history / auditlog
SIMPLE_HISTORY_HISTORY_CHANGE_REASON_USE_TEXT_FIELD = True

# ============================================================================
# 10) EMAIL
# ============================================================================
EMAIL_BACKEND = env(
    "EMAIL_BACKEND",
    default="django.core.mail.backends.console.EmailBackend",
)

# ============================================================================
# 11) STATIC & BẢO MẬT BỔ SUNG
# ============================================================================
STATIC_URL = "/static/"
STATIC_ROOT = env("STATIC_ROOT", default=str(BASE_DIR / "staticfiles"))

CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])

# ============================================================================
# 12) CELERY
# ============================================================================
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://127.0.0.1:6379/0")
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", default="redis://127.0.0.1:6379/1")
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 30 * 60  # 30 phút
