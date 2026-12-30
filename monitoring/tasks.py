from datetime import timedelta
from celery import shared_task
from django.utils import timezone
from .models import SourceMonitoringRun
from companies.models import CareerSource
from .services import monitor, due

@shared_task
def monitor_source(pk, force=False):
    monitor(pk, force)

@shared_task
def dispatch_due():
    ids = CareerSource.objects.filter(due(), is_active=True).order_by("next_check_at").values_list("pk", flat=True)[:200]
    for pk in ids:
        monitor_source.delay(pk)
    return len(ids)

@shared_task
def prune_runs():
    cutoff = timezone.now() - timedelta(days=30)
    return SourceMonitoringRun.objects.filter(started_at__lt=cutoff).delete()[0]
