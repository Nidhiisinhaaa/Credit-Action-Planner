import os

from django.core.wsgi import get_wsgi_application

from config.env import load_env

load_env()  # backend/.env, if present (shell variables win)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
application = get_wsgi_application()
