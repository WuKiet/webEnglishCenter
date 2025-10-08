import time

from celery import shared_task


@shared_task
def add(x, y):
    time.sleep(2)
    return x + y


@shared_task(bind=True)
def debug_task(self):
    return f"Request: {self.request!r}"
