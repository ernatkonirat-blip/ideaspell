from pathlib import Path
import os
import secrets

BASE_DIR = Path(__file__).resolve().parent.parent
# Дерекқор, файлдар және құпия кілт: серверде кодтан бөлек папкада тұрады
DATA_DIR = Path(os.environ.get('IDEASPELL_DATA', BASE_DIR))


def _secret_key():
    key = os.environ.get('IDEASPELL_SECRET_KEY')
    if key:
        return key
    path = DATA_DIR / '.secret_key'
    if not path.exists():
        path.write_text(secrets.token_urlsafe(50))
    return path.read_text().strip()


SECRET_KEY = _secret_key()
DEBUG = os.environ.get('IDEASPELL_DEBUG', '1') == '1'
ALLOWED_HOSTS = os.environ.get('IDEASPELL_HOSTS', '127.0.0.1,localhost').split(',')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'spells',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.locale.LocaleMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'ideaspell_project.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.template.context_processors.i18n',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'spells.views.nav_context',
            ],
        },
    },
]

WSGI_APPLICATION = 'ideaspell_project.wsgi.application'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': DATA_DIR / 'db.sqlite3',
        'OPTIONS': {'timeout': 20},
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
]

LANGUAGE_CODE = 'kk'

from django.utils.translation import gettext_lazy as _
LANGUAGES = [
    ('kk', _('Қазақша')),
    ('ru', _('Русский')),
    ('en', _('English')),
]
LOCALE_PATHS = [BASE_DIR / 'locale']
TIME_ZONE = 'Asia/Almaty'
USE_I18N = True
USE_L10N = True
USE_TZ = True

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = '/media/'
MEDIA_ROOT = DATA_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'home'
LOGOUT_REDIRECT_URL = 'home'
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
# ── Language settings ─────────────────────────────────────────────────────────
LANGUAGE_COOKIE_NAME = 'django_language'
LANGUAGE_COOKIE_AGE  = 365 * 24 * 60 * 60  # 1 year

if not DEBUG:
    # Файл атына хэш қосылады: сайт жаңарғанда браузер ескі CSS/JS-ті көрсетпейді
    STORAGES = {'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
                'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.ManifestStaticFilesStorage'}}
    CSRF_TRUSTED_ORIGINS = ['https://' + h for h in ALLOWED_HOSTS]
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
