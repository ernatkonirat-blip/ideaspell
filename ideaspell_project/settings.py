"""IdeaSpell баптаулары. Құпия мәндер кодта емес, орта айнымалыларында."""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = os.environ.get('IDEASPELL_DEBUG', '1') == '1'


def _secret_key():
    key = os.environ.get('IDEASPELL_SECRET_KEY')
    if key:
        return key
    if not DEBUG:
        raise ImproperlyConfigured('IDEASPELL_SECRET_KEY орнатылмаған')
    # Жергілікті іске қосу: кілт бір рет жасалып, git-ке түспейтін файлда сақталады
    path = BASE_DIR / '.secret_key'
    if not path.exists():
        path.write_text(get_random_secret_key(), encoding='utf-8')
    return path.read_text(encoding='utf-8').strip()


SECRET_KEY = _secret_key()
_hosts = [h.strip() for h in os.environ.get('IDEASPELL_HOSTS', '').split(',') if h.strip()]
ALLOWED_HOSTS = _hosts or (['*'] if DEBUG else [])
CSRF_TRUSTED_ORIGINS = [f'https://{h}' for h in _hosts]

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
WSGI_APPLICATION = 'ideaspell_project.wsgi.application'

TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [BASE_DIR / 'templates'],
    'APP_DIRS': True,
    'OPTIONS': {'context_processors': [
        'django.template.context_processors.request',
        'django.contrib.auth.context_processors.auth',
        'django.contrib.messages.context_processors.messages',
        'django.template.context_processors.i18n',
        'spells.context.counters',
    ]},
}]

DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'db.sqlite3'}}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 6}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
]

LANGUAGE_CODE = 'kk'
LANGUAGES = [('kk', 'Қазақша'), ('ru', 'Русский'), ('en', 'English')]
LOCALE_PATHS = [BASE_DIR / 'locale']
TIME_ZONE = 'Asia/Almaty'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

LOGIN_URL = 'home'
LOGIN_REDIRECT_URL = 'main'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
