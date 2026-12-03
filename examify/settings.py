"""
Examify - Django Settings
"""
from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent


def _parse_bool(value, default=True):
    """Safely parse boolean env vars without crashing on non-boolean host vars like DEBUG=release."""
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    val = str(value).strip().lower()
    if val in ('1', 'true', 'yes', 'on'):
        return True
    if val in ('0', 'false', 'no', 'off'):
        return False
    return default


# ── Read .env file if it exists ────────────────────────────────────────────────
try:
    from decouple import Config, RepositoryEnv
    env_path = BASE_DIR / '.env'
    _env_config = Config(RepositoryEnv(str(env_path))) if env_path.exists() else None
    from decouple import config as _decouple_config

    def _get_env(key, default=''):
        if key == 'DEBUG' and _env_config is not None:
            try:
                return _env_config(key, default=default)
            except Exception:
                pass
        return _decouple_config(key, default=default)

    SECRET_KEY     = _get_env('DJANGO_SECRET_KEY', default='django-insecure-change-me-in-production')
    DEBUG          = _parse_bool(_get_env('DEBUG', default='True'), default=True)
    ALLOWED_HOSTS  = [h.strip() for h in _get_env('ALLOWED_HOSTS', default='localhost,127.0.0.1').split(',') if h.strip()]
    DB_NAME        = _get_env('DB_NAME',     default='examify_db')
    DB_USER        = _get_env('DB_USER',     default='examify_user')
    DB_PASSWORD    = _get_env('DB_PASSWORD', default='')
    DB_HOST        = _get_env('DB_HOST',     default='localhost')
    DB_PORT        = _get_env('DB_PORT',     default='3306')
    GEMINI_API_KEY = _get_env('GEMINI_API_KEY', default='')
    GEMINI_MODEL   = _get_env('GEMINI_MODEL',   default='gemini-2.5-flash')
except ImportError:
    SECRET_KEY     = os.environ.get('DJANGO_SECRET_KEY', 'django-insecure-change-me-in-production')
    DEBUG          = _parse_bool(os.environ.get('DEBUG', 'True'), default=True)
    ALLOWED_HOSTS  = [h.strip() for h in os.environ.get('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',') if h.strip()]
    DB_NAME        = os.environ.get('DB_NAME', 'examify_db')
    DB_USER        = os.environ.get('DB_USER', 'examify_user')
    DB_PASSWORD    = os.environ.get('DB_PASSWORD', '')
    DB_HOST        = os.environ.get('DB_HOST', 'localhost')
    DB_PORT        = os.environ.get('DB_PORT', '3306')
    GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '')
    GEMINI_MODEL   = os.environ.get('GEMINI_MODEL', 'gemini-2.5-flash')

# ── Apps ───────────────────────────────────────────────────────────────────────
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'apps.accounts',
    'apps.courses',
    'apps.exams',
    'apps.results',
    'apps.proctoring',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'examify.urls'

TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [BASE_DIR / 'templates'],
    'APP_DIRS': True,
    'OPTIONS': {
        'context_processors': [
            'django.template.context_processors.debug',
            'django.template.context_processors.request',
            'django.contrib.auth.context_processors.auth',
            'django.contrib.messages.context_processors.messages',
        ],
    },
}]

WSGI_APPLICATION = 'examify.wsgi.application'

# ── Database ───────────────────────────────────────────────────────────────────
if os.environ.get('USE_SQLITE_FOR_TESTS') == '1':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'test_db.sqlite3',
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE':   'django.db.backends.mysql',
            'NAME':     DB_NAME,
            'USER':     DB_USER,
            'PASSWORD': DB_PASSWORD,
            'HOST':     DB_HOST,
            'PORT':     DB_PORT,
            'OPTIONS': {
                'charset':      'utf8mb4',
                'init_command': "SET sql_mode='STRICT_TRANS_TABLES'",
            },
        }
    }

# ── Auth ───────────────────────────────────────────────────────────────────────
AUTH_USER_MODEL      = 'accounts.UserProfile'
LOGIN_URL            = '/accounts/login/'
LOGIN_REDIRECT_URL   = '/dashboard/'
LOGOUT_REDIRECT_URL  = '/accounts/login/'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 6}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# ── Static & Media ─────────────────────────────────────────────────────────────
STATIC_URL       = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT      = BASE_DIR / 'staticfiles'
MEDIA_URL        = '/media/'
MEDIA_ROOT       = BASE_DIR / 'media'

# ── Sessions ───────────────────────────────────────────────────────────────────
SESSION_ENGINE                  = 'django.contrib.sessions.backends.db'
SESSION_COOKIE_AGE              = 3600
SESSION_EXPIRE_AT_BROWSER_CLOSE = True

# ── Messages ───────────────────────────────────────────────────────────────────
from django.contrib.messages import constants as messages_constants
MESSAGE_TAGS = {
    messages_constants.DEBUG:   'secondary',
    messages_constants.INFO:    'info',
    messages_constants.SUCCESS: 'success',
    messages_constants.WARNING: 'warning',
    messages_constants.ERROR:   'danger',
}

# ── Misc ───────────────────────────────────────────────────────────────────────
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
LANGUAGE_CODE      = 'en-us'
TIME_ZONE          = 'Asia/Kolkata'
USE_I18N           = True
USE_TZ             = True
