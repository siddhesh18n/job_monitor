from django.core.management.base import BaseCommand
from companies.services import import_csv

class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("path")

    def handle(self, *args, path, **options):
        added, skipped = import_csv(path)
        self.stdout.write("\n".join(skipped + [f"Added {added} companies."]))
