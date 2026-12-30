from celery import shared_task
from .discovery import discover
from .models import Company

@shared_task
def discover_company(pk):
    source = discover(Company.objects.get(pk=pk))
    return source.pk if source else None
