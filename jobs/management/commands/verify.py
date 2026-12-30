from django.core.management.base import BaseCommand
from jobs.models import JobOpening
from jobs.verification import verify

class Command(BaseCommand):
    def handle(self, *args, **options):
        for job in JobOpening.objects.filter(manual_override=False).exclude(status="closed"):
            self.stdout.write(f"{job}: {verify(job.pk)}")
