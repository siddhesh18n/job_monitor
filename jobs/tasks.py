from datetime import timedelta
from celery import shared_task
from django.db.models import F, Q
from django.utils import timezone
from .models import JobOpening
from .verification import verify

@shared_task
def verify_job(pk):
    verify(pk)

@shared_task
def verify_due():
    old = timezone.now() - timedelta(hours=24)
    ids = JobOpening.objects.filter(Q(last_verified_at=None) | Q(last_verified_at__lt=old), manual_override=False) \
        .exclude(status="closed").order_by(F("last_verified_at").asc(nulls_first=True)).values_list("pk", flat=True)[:100]
    for pk in ids:
        verify_job.delay(pk)
    return len(ids)
