import os

from celery import Celery

# Trỏ tới settings đang dùng
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "webEnglishCenter.settings.dev")

app = Celery("webEnglishCenter")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()  # tự động load tasks.py trong các app
