from celery import shared_task
from .scoring import refresh_all

@shared_task
def refresh_matches():
    refresh_all()
