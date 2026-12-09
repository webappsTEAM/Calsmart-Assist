import os
from pathlib import Path
from urllib.parse import urlparse
from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables
load_dotenv(BASE_DIR / '.env')
load_dotenv(BASE_DIR.parent / '.env')

# Environment & Security (G01 / G03)
DJANGO_ENV = os.getenv('DJANGO_ENV', 'development').strip().lower()
IS_PRODUCTION = DJANGO_ENV == 'production'
DEBUG = os.getenv('DEBUG', 'False' if IS_PRODUCTION else 'True').lower() in ('true', '1')

if IS_PRODUCTION and DEBUG:
    raise ImproperlyConfigured("DEBUG must be False when DJANGO_ENV=production.")

SECRET_KEY = os.getenv('SECRET_KEY', '').strip()
if not SECRET_KEY:
    if IS_PRODUCTION or not DEBUG:
        raise ImproperlyConfigured("SECRET_KEY environment variable is mandatory in non-debug/production mode.")
    SECRET_KEY = 'django-insecure-dev-key-caldim-psg-expo-local-only-testing-2026'
elif IS_PRODUCTION and SECRET_KEY.startswith('django-insecure-'):
    raise ImproperlyConfigured("Insecure default SECRET_KEY is not allowed in production.")

raw_hosts = os.getenv(
    'ALLOWED_HOSTS',
    'localhost,127.0.0.1,testserver,*' if DEBUG else 'localhost,127.0.0.1'
)
ALLOWED_HOSTS = [h.strip() for h in raw_hosts.split(',') if h.strip()]
if IS_PRODUCTION and ('*' in ALLOWED_HOSTS or not ALLOWED_HOSTS):
    raise ImproperlyConfigured("Wildcard or empty ALLOWED_HOSTS is prohibited in production.")

# No hardcoded fallback staff API key in code (G01)
STAFF_API_KEY = os.getenv('STAFF_API_KEY', '').strip()

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third-party
    'corsheaders',
    'rest_framework',

    # Domain Apps
    'apps.core',
    'apps.expo',
    'apps.visitors',
    'apps.sessions_app',
    'apps.conversations',
    'apps.consultations',
    'apps.products',
    'apps.recommendations',
    'apps.diagrams',
    'apps.proposals',
    'apps.notifications',
    'apps.demos',
    'apps.staff',
    'apps.knowledge',
    'apps.ai',
    'apps.uploads',
    'apps.voice',
]

# Voice is opt-in. Credentials remain exclusively on the server.
VOICE_ENABLED = os.getenv('VOICE_ENABLED', 'false').lower() == 'true'
VOICE_BROWSER_FALLBACK_ENABLED = os.getenv('VOICE_BROWSER_FALLBACK_ENABLED', 'false').lower() == 'true'
_raw_groq_keys = [k.strip() for k in os.getenv('GROQ_API_KEYS', '').split(',') if k.strip()]
GROQ_API_KEY = os.getenv('GROQ_API_KEY', '').strip()
if GROQ_API_KEY and GROQ_API_KEY not in _raw_groq_keys:
    _raw_groq_keys.append(GROQ_API_KEY)
if not GROQ_API_KEY and _raw_groq_keys:
    GROQ_API_KEY = _raw_groq_keys[0]
GROQ_API_KEYS = _raw_groq_keys
# Company name added to the speech vocabulary (product names come from the catalog).
VOICE_COMPANY_NAME = os.getenv('VOICE_COMPANY_NAME', 'CALDIM')
GROQ_STT_MODEL = os.getenv('GROQ_STT_MODEL', 'whisper-large-v3-turbo')
VOICE_MAX_RECORD_SECONDS = int(os.getenv('VOICE_MAX_RECORD_SECONDS', '30'))
VOICE_MAX_UPLOAD_BYTES = int(os.getenv('VOICE_MAX_UPLOAD_BYTES', '5242880'))
VOICE_PROVIDER_TIMEOUT_SECONDS = int(os.getenv('VOICE_PROVIDER_TIMEOUT_SECONDS', '20'))
VOICE_STT_DAILY_REQUESTS = int(os.getenv('VOICE_STT_DAILY_REQUESTS', '1800'))
VOICE_STT_MINUTE_REQUESTS = int(os.getenv('VOICE_STT_MINUTE_REQUESTS', '18'))
VOICE_DECODE_PER_SESSION_MINUTE = int(os.getenv('VOICE_DECODE_PER_SESSION_MINUTE', '6'))
VOICE_STT_HOURLY_SECONDS = int(os.getenv('VOICE_STT_HOURLY_SECONDS', '6480'))
VOICE_STT_DAILY_SECONDS = int(os.getenv('VOICE_STT_DAILY_SECONDS', '25920'))
VOICE_TTS_MONTHLY_CHARS = int(os.getenv('VOICE_TTS_MONTHLY_CHARS', '3600000'))
VOICE_SESSION_STT_SECONDS = int(os.getenv('VOICE_SESSION_STT_SECONDS', '300'))
VOICE_SESSION_TTS_CHARS = int(os.getenv('VOICE_SESSION_TTS_CHARS', '10000'))
VOICE_RESERVATION_RETENTION_DAYS = max(62, int(os.getenv('VOICE_RESERVATION_RETENTION_DAYS', '90')))
VOICE_QUOTA_ALERT_PERCENT = int(os.getenv('VOICE_QUOTA_ALERT_PERCENT', '80'))
VOICE_TTS_VOICE_MAP = os.getenv('VOICE_TTS_VOICE_MAP', '{}')
VOICE_TTS_MAX_CHUNKS = int(os.getenv('VOICE_TTS_MAX_CHUNKS', '8'))
VOICE_TTS_MAX_BYTES = int(os.getenv('VOICE_TTS_MAX_BYTES', '5000'))
# Live dictation (segmented Groq transcription) and voice activity detection.
# Initial defaults, not business rules: tune per site after measured live UAT.
VOICE_LIVE_TRANSCRIPTION = os.getenv('VOICE_LIVE_TRANSCRIPTION', 'true').lower() == 'true'
VOICE_SEGMENT_MIN_SECONDS = float(os.getenv('VOICE_SEGMENT_MIN_SECONDS', '8'))
VOICE_SEGMENT_MAX_SECONDS = float(os.getenv('VOICE_SEGMENT_MAX_SECONDS', '20'))
VOICE_SEGMENT_OVERLAP_MS = int(os.getenv('VOICE_SEGMENT_OVERLAP_MS', '500'))
VOICE_VAD_INITIAL_SILENCE_MS = int(os.getenv('VOICE_VAD_INITIAL_SILENCE_MS', '8000'))
VOICE_VAD_END_SILENCE_MS = int(os.getenv('VOICE_VAD_END_SILENCE_MS', '2500'))
VOICE_VAD_PAUSE_MS = int(os.getenv('VOICE_VAD_PAUSE_MS', '700'))
VOICE_VAD_MIN_RMS = float(os.getenv('VOICE_VAD_MIN_RMS', '0.012'))
VOICE_VAD_ONSET_MS = int(os.getenv('VOICE_VAD_ONSET_MS', '150'))
# Server-side guard: decoded audio without this much signal is never sent to the provider.
VOICE_SERVER_SPEECH_RMS = int(os.getenv('VOICE_SERVER_SPEECH_RMS', '300'))
QUEUE_DB_IDLE_TIMEOUT_SECONDS = int(os.getenv('QUEUE_DB_IDLE_TIMEOUT_SECONDS', '180'))
# STG-11/12 queue execution: 'leased' (provider runs outside any DB transaction;
# renewable database-time leases and fenced commits) or 'locked' (legacy rollback
# mode: whole turn inside one PostgreSQL transaction holding the conversation row).
QUEUE_EXECUTION_MODE = os.getenv('QUEUE_EXECUTION_MODE', 'leased').strip().lower()
if QUEUE_EXECUTION_MODE not in ('leased', 'locked'):
    raise ImproperlyConfigured("QUEUE_EXECUTION_MODE must be 'leased' or 'locked'.")
QUEUE_LEASE_SECONDS = int(os.getenv('QUEUE_LEASE_SECONDS', '120'))
QUEUE_HEARTBEAT_SECONDS = float(os.getenv('QUEUE_HEARTBEAT_SECONDS', str(max(1, QUEUE_LEASE_SECONDS // 3))))

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'apps.core.middleware.JsonExceptionMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'apps.core.middleware.CorrelationIdMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

# Database (supports SQLite in local dev or DATABASE_URL PostgreSQL in Docker/prod)
DATABASE_URL = os.getenv('DATABASE_URL', '').strip()
if DATABASE_URL.startswith(('postgres://', 'postgresql://')):
    _db_parsed = urlparse(DATABASE_URL)
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': _db_parsed.path.lstrip('/') or 'caldim_db',
            'USER': _db_parsed.username or '',
            'PASSWORD': _db_parsed.password or '',
            'HOST': _db_parsed.hostname or 'localhost',
            'PORT': str(_db_parsed.port or 5432),
        }
    }
else:
    if IS_PRODUCTION:
        raise ImproperlyConfigured("PostgreSQL DATABASE_URL is required in production.")
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
            'OPTIONS': {
                'timeout': 60,
            }
        }
    }

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# CORS
from corsheaders.defaults import default_headers

CORS_ALLOW_ALL_ORIGINS = os.getenv('CORS_ALLOW_ALL_ORIGINS', 'True' if DEBUG else 'False').lower() in ('true', '1')
if IS_PRODUCTION and CORS_ALLOW_ALL_ORIGINS:
    raise ImproperlyConfigured("CORS_ALLOW_ALL_ORIGINS cannot be True in production.")
CORS_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        'CORS_ALLOWED_ORIGINS',
        'http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000'
    ).split(',')
    if origin.strip()
]
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        'CSRF_TRUSTED_ORIGINS',
        'http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000'
    ).split(',')
    if origin.strip()
]
CORS_ALLOW_HEADERS = list(default_headers) + [
    'x-session-token',
    'x-staff-token',
    'x-upload-token',
    'x-correlation-id',
]

# Cookie & Session Security Settings
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'
X_FRAME_OPTIONS = 'DENY'
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_BROWSER_XSS_FILTER = True

if not DEBUG:
    SESSION_COOKIE_SECURE = os.getenv('SESSION_COOKIE_SECURE', 'True').lower() in ('true', '1')
    CSRF_COOKIE_SECURE = os.getenv('CSRF_COOKIE_SECURE', 'True').lower() in ('true', '1')
    SECURE_SSL_REDIRECT = os.getenv('SECURE_SSL_REDIRECT', 'False').lower() in ('true', '1')
    # HSTS is opt-in: enable only once HTTPS is verified end to end on the real domain.
    SECURE_HSTS_SECONDS = int(os.getenv('SECURE_HSTS_SECONDS', '0'))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = os.getenv('SECURE_HSTS_INCLUDE_SUBDOMAINS', 'False').lower() in ('true', '1')
    SECURE_HSTS_PRELOAD = os.getenv('SECURE_HSTS_PRELOAD', 'False').lower() in ('true', '1')

# Reverse proxy trust. Only enable when every request reaches Django through
# proxies that overwrite these headers (never when Django is directly exposed).
# TRUSTED_PROXY_COUNT: number of our proxies that append to X-Forwarded-For.
TRUSTED_PROXY_COUNT = int(os.getenv('TRUSTED_PROXY_COUNT', '0'))
if os.getenv('SECURE_PROXY_SSL_HEADER_ENABLED', 'False').lower() in ('true', '1'):
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# REST Framework
REST_FRAMEWORK = {
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.AllowAny',
    ],
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'apps.core.permissions.StaffTokenAuthentication',
        'apps.core.permissions.VisitorSessionAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
        'rest_framework.renderers.BrowsableAPIRenderer',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 50,
}

# Email / Zoho SMTP Settings
EMAIL_HOST = os.getenv('EMAIL_HOST', 'smtp.zoho.com')
EMAIL_PORT = int(os.getenv('EMAIL_PORT', 587))
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', 'support@caldimengg.in')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '')
EMAIL_USE_TLS = os.getenv('EMAIL_USE_TLS', 'True') == 'True'
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', 'CAL SmartAssist <support@caldimengg.in>')

# Smart EmailBackend fallback in development if no SMTP password is configured
if os.getenv('EMAIL_BACKEND'):
    EMAIL_BACKEND = os.getenv('EMAIL_BACKEND')
elif not EMAIL_HOST_PASSWORD and DEBUG:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
else:
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'

# AI Settings
_raw_gemini_keys = [k.strip() for k in os.getenv('GEMINI_API_KEYS', '').split(',') if k.strip()]
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY', '').strip()
if GEMINI_API_KEY and GEMINI_API_KEY not in _raw_gemini_keys:
    _raw_gemini_keys.append(GEMINI_API_KEY)
if not GEMINI_API_KEY and _raw_gemini_keys:
    GEMINI_API_KEY = _raw_gemini_keys[0]
GEMINI_API_KEYS = _raw_gemini_keys
# Test runs must never consume live provider quota: the .env key is ignored
# under `manage.py test`; tests patch the client/provider boundary explicitly.
import sys as _sys
RUNNING_TESTS = len(_sys.argv) > 1 and _sys.argv[1] == 'test'
if RUNNING_TESTS:
    GEMINI_API_KEY = ''
    GEMINI_API_KEYS = []
    GROQ_API_KEY = ''
    GROQ_API_KEYS = []
# Fail-closed runner: blocks all non-loopback network access during tests.
TEST_RUNNER = 'config.test_runner.FailClosedTestRunner'

# Shared cache and security rate limits (apps/core/rate_limit.py).
# Production must use Redis so every gunicorn worker and container shares the
# same counters; a missing or unreachable Redis makes protected endpoints
# answer 503 instead of silently becoming unlimited.
REDIS_URL = os.getenv('REDIS_URL', '').strip()
RATE_LIMIT_REDIS_URL = os.getenv('RATE_LIMIT_REDIS_URL', '').strip() or REDIS_URL
RATE_LIMIT_BACKEND = (os.getenv('RATE_LIMIT_BACKEND', '').strip().lower()
                      or ('redis' if RATE_LIMIT_REDIS_URL else 'local'))
RATE_LIMIT_KEY_PREFIX = os.getenv('RATE_LIMIT_KEY_PREFIX', 'calsmart:rl')
RATE_LIMIT_REDIS_TIMEOUT = float(os.getenv('RATE_LIMIT_REDIS_TIMEOUT', '0.5'))
if RUNNING_TESTS:
    # Tests are isolated per process; Redis integration tests opt in explicitly.
    RATE_LIMIT_BACKEND = 'local'
if RATE_LIMIT_BACKEND not in ('redis', 'local'):
    raise ImproperlyConfigured("RATE_LIMIT_BACKEND must be 'redis' or 'local'.")
if RATE_LIMIT_BACKEND == 'redis' and not RATE_LIMIT_REDIS_URL:
    raise ImproperlyConfigured('RATE_LIMIT_BACKEND=redis requires REDIS_URL or RATE_LIMIT_REDIS_URL.')
if IS_PRODUCTION and RATE_LIMIT_BACKEND != 'redis':
    raise ImproperlyConfigured('Production requires the shared Redis rate-limit backend (set REDIS_URL).')
if REDIS_URL and not RUNNING_TESTS:
    CACHES = {'default': {'BACKEND': 'django.core.cache.backends.redis.RedisCache', 'LOCATION': REDIS_URL,
                          'KEY_PREFIX': 'calsmart', 'TIMEOUT': 300}}
else:
    CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}
STAFF_LOGIN_MAX_FAILURES = int(os.getenv('STAFF_LOGIN_MAX_FAILURES', 10))
STAFF_LOGIN_WINDOW_SECONDS = int(os.getenv('STAFF_LOGIN_WINDOW_SECONDS', 900))
GEMINI_MODEL = os.getenv('GEMINI_MODEL', 'gemini-3.5-flash-lite')

# OTP Settings
OTP_PROVIDER = os.getenv('OTP_PROVIDER', 'smtp')
OTP_SMS_PROVIDER = os.getenv('OTP_SMS_PROVIDER', 'console' if DEBUG else 'disabled').strip().lower()
OTP_SMS_WEBHOOK_URL = os.getenv('OTP_SMS_WEBHOOK_URL', '').strip()
OTP_EXPIRY_SECONDS = int(os.getenv('OTP_EXPIRY_SECONDS', 300))
OTP_MAX_ATTEMPTS = int(os.getenv('OTP_MAX_ATTEMPTS', 3))
OTP_RESEND_COOLDOWN_SECONDS = int(os.getenv('OTP_RESEND_COOLDOWN_SECONDS', 60))

# Worker & External Research Settings
BACKGROUND_WORKER_MODE = os.getenv('BACKGROUND_WORKER_MODE', 'inline' if DEBUG else 'external').strip().lower()
EXTERNAL_RESEARCH_PROVIDER = os.getenv('EXTERNAL_RESEARCH_PROVIDER', 'disabled').strip().lower()

# Showcase Settings
SHOWCASE_INACTIVITY_PROMPT_SECONDS = int(os.getenv('SHOWCASE_INACTIVITY_PROMPT_SECONDS', 60))
SHOWCASE_INACTIVITY_COUNTDOWN_SECONDS = int(os.getenv('SHOWCASE_INACTIVITY_COUNTDOWN_SECONDS', 15))
SHOWCASE_INACTIVITY_RESET_SECONDS = int(os.getenv('SHOWCASE_INACTIVITY_RESET_SECONDS', 120))

# Secure Document Storage
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'private_media'
MAX_UPLOAD_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB
MAX_FILES_PER_SESSION = 10
MOBILE_UPLOAD_TOKEN_EXPIRY_MINUTES = 10

