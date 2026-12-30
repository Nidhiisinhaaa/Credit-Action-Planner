"""Settings: no login, no models, dummy data only.

Everything that differs between a laptop and Render comes from environment variables:
DJANGO_SECRET_KEY, DJANGO_DEBUG (default off), DJANGO_ALLOWED_HOSTS, DJANGO_CSRF_TRUSTED_ORIGINS,
DJANGO_NUM_PROXIES, CAP_EXPLAIN_PER_MINUTE, CAP_EXPLAIN_PER_DAY.
On Render, RENDER and RENDER_EXTERNAL_HOSTNAME (the onrender.com name) are set automatically.
"""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"  # built by `npm run build`


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


ON_RENDER = bool(os.environ.get("RENDER"))
DEBUG = os.environ.get("DJANGO_DEBUG", "0").strip().lower() in ("1", "true", "yes")

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "").strip()
if not SECRET_KEY:
    if ON_RENDER:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set on Render.")
    SECRET_KEY = "dev-only-insecure-key"  # laptops and tests only

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")
RENDER_HOST = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip()  # e.g. myapp.onrender.com
if RENDER_HOST:
    ALLOWED_HOSTS.append(RENDER_HOST)
    CSRF_TRUSTED_ORIGINS.append(f"https://{RENDER_HOST}")

INSTALLED_APPS = [
    "rest_framework",
    "planner",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # serves the React build (right after Security)
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

# No database: the app has no models and keeps nothing between requests. Render's free disk is
# wiped on every restart, so nothing may depend on SQLite. Saved plans live in the browser.
DATABASES = {}

# Single process on Render (see render.yaml), so an in-memory cache is enough for rate limits
# and cached AI replies. It is emptied on restart, which is fine for both.
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

LANGUAGE_CODE = "en-in"
TIME_ZONE = "Asia/Kolkata"  # "today" for the planner is the Indian calendar date
USE_TZ = True

# ------------------------------------------------------------------ React build via WhiteNoise
# `/` serves frontend/dist/index.html; `/assets/*` are Vite's hashed files, cached for a year.
STATIC_URL = "/static/"
if FRONTEND_DIST.is_dir():
    WHITENOISE_ROOT = FRONTEND_DIST
WHITENOISE_INDEX_FILE = True
WHITENOISE_USE_FINDERS = False
WHITENOISE_IMMUTABLE_FILE_TEST = r"^/assets/"

# ------------------------------------------------------------------ HTTPS (Render terminates TLS)
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = ON_RENDER
    SECURE_REDIRECT_EXEMPT = [r"^healthz$"]  # Render's health checker may use plain HTTP
    SECURE_HSTS_SECONDS = 86400 if ON_RENDER else 0  # one day; onrender.com is HTTPS-only anyway
    CSRF_COOKIE_SECURE = True
    SESSION_COOKIE_SECURE = True
    # HSTS includeSubDomains/preload are for domains you own; *.onrender.com is Render's.
    SILENCED_SYSTEM_CHECKS = ["security.W005", "security.W021"]

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "UNAUTHENTICATED_USER": None,
    # 0 = use the direct client address (laptop). Behind Render's proxy set 1: the client IP is
    # the last X-Forwarded-For entry, so a header sent by the client can't pick another IP.
    "NUM_PROXIES": int(os.environ.get("DJANGO_NUM_PROXIES", "0")),
    "DEFAULT_THROTTLE_RATES": {
        # "Explain simply" calls a paid/limited LLM. Over either limit -> template text.
        "explain_ip": f"{int(os.environ.get('CAP_EXPLAIN_PER_MINUTE', '5'))}/min",
        "explain_day": f"{int(os.environ.get('CAP_EXPLAIN_PER_DAY', '80'))}/day",  # Groq free: ~100/day
    },
}
