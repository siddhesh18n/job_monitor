from django.core.management.base import BaseCommand
from companies.discovery import discover
from companies.models import Company

class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("--domain")

    def handle(self, *args, domain=None, **options):
        companies = Company.objects.filter(domain=domain) if domain else Company.objects.filter(sources=None)
        for c in companies:
            s = discover(c)
            self.stdout.write(f"{c.name}: " + (f"{s.url} [{s.ats_type}] score {s.confidence}, active={s.is_active}" if s else "nothing found"))
