import os
from pathlib import Path

from dotenv import load_dotenv

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.getenv("SECRET_KEY", "")
DEBUG = os.getenv("DEBUG", "False") == "True"
ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")

# ---- Kontwòl sekirite pou pwodiksyon ----
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "dev-insecure-key-change-me"
    else:
        raise ImproperlyConfigured(
            "SECRET_KEY pa defini. Kreye yon kle sekirè nan .env: "
            'python -c "import secrets; print(secrets.token_urlsafe(50))"'
        )
if not DEBUG and (SECRET_KEY.startswith("dev-insecure") or "chanje-sekre" in SECRET_KEY):
    raise ImproperlyConfigured(
        "Ou ap kouri an pwodiksyon (DEBUG=False) ak yon SECRET_KEY dev. "
        "Chanje l nan .env kounye a.")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "school",
    "gaybai",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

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

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

AUTH_USER_MODEL = "school.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "fr"
TIME_ZONE = "America/Port-au-Prince"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"

# ---- Konfigirasyon GAYB AI ----
AI_PROVIDER = os.getenv("AI_PROVIDER", "ollama")
MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY", "")
MISTRAL_MODEL = os.getenv("MISTRAL_MODEL", "mistral-large-latest")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral")
GAYB_LANG = os.getenv("GAYB_LANG", "ht")
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Tout wòl (secretaire, directeur, professeur, parent...) konekte sou pòtay la,
# pa sou login admin an. LOGIN_URL poin sou paj login pwòp nou an.
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "index"
LOGOUT_REDIRECT_URL = "login"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
}

# ---- Vwa ElevenLabs (GAYB Voice) ----
# Si ELEVENLABS_API_KEY oswa ELEVENLABS_VOICE_ID vid, front a retounen
# otomatikman sou Web Speech API navigatè a.
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
# Chwazi yon vwa nan bibliyotèk ou: https://elevenlabs.io/app/voices
# eleven_multilingual_v2 pale franse byen; pou yon aksan kreyòl vrè,
# kreye oswa kloane yon vwa ak aksan ayisyen (Voice Design) epi mete ID li la.
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "")
ELEVENLABS_MODEL = os.getenv("ELEVENLABS_MODEL", "eleven_multilingual_v2")

# ---- Bazdone (opsyonèl) ----
# Defo a rete SQLite. DB_ENGINE=django.db.backends.postgresql ap aktive
# PostgreSQL (DB_NAME, DB_USER, DB_PASSWORD, DB_HOST, DB_PORT nan .env).
if os.getenv("DB_ENGINE") == "django.db.backends.postgresql":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.getenv("DB_NAME", "gaybai"),
            "USER": os.getenv("DB_USER", "gaybai"),
            "PASSWORD": os.getenv("DB_PASSWORD", ""),
            "HOST": os.getenv("DB_HOST", "127.0.0.1"),
            "PORT": os.getenv("DB_PORT", "5432"),
        }
    }
