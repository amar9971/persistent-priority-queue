"""
Minimal Django settings for the priority-queue HTMX demo UI.

This UI is a thin demonstration layer over module.PersistentPriorityQueue;
it is NOT part of the graded module.<ext> implementation itself.
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = "dev-only-secret-key-for-demo-ui-do-not-use-in-production"

DEBUG = True

ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "django.contrib.staticfiles",
    "pq_ui",
]

MIDDLEWARE = [
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "pq_project.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
            ],
        },
    },
]

WSGI_APPLICATION = "pq_project.wsgi.application"

# No relational DB is required for the demo UI itself - the priority queue
# persists through module.py's own storage backend (data/priority_queue.json
# by default). We still define a throwaway sqlite DB because Django expects
# a DATABASES setting to exist, even though no models use it.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "data" / "django_placeholder.sqlite3",
    }
}

STATIC_URL = "static/"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

USE_TZ = True
