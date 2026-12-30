from django.core.management.base import BaseCommand
from companies.models import CareerSource
from monitoring.services import monitor

class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("--domain")

    def handle(self, *args, domain=None, **options):
        sources = CareerSource.objects.filter(is_active=True).select_related("company")
        if domain:
            sources = sources.filter(company__domain=domain)
        for source in sources:
            r = monitor(source.pk, force=True)
            if not r:
                self.stdout.write(f"{source}: already running")
                continue
            self.stdout.write(f"{source}: " + (f"found {r.jobs_found}, new {r.jobs_new}, changed {r.jobs_changed}" if r.succeeded else r.error))
