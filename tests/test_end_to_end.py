import json
from unittest.mock import patch
from django.contrib.auth.models import User
from django.test import TestCase
from companies.discovery import discover
from companies.fetcher import Page
from companies.models import Company
from companies.services import import_csv
from jobs.models import JobOpening
from jobs.verification import verify
from monitoring.services import monitor

PAGES = {
    "https://example.com/": '<title>Fixture</title><a href="/careers">Careers</a>',
    "https://example.com/careers": '<h1>Careers</h1><a href="https://boards.greenhouse.io/fixture">Jobs</a>',
    "https://boards-api.greenhouse.io/v1/boards/fixture/jobs?content=true": json.dumps({"jobs": [
        {"id": 1, "title": "DevOps Engineer", "absolute_url": "https://boards.greenhouse.io/fixture/jobs/1"}]}),
    "https://boards.greenhouse.io/fixture/jobs/1": "<h1>DevOps Engineer</h1>",
}

class EndToEndTest(TestCase):
    def test_import_to_search(self):
        with open("/tmp/e2e.csv" if __import__("os").name != "nt" else "e2e.csv", "w") as f:
            f.write("name,website\nFixture,example.com\n")
        import_csv(f.name)
        with patch("companies.fetcher.fetch", lambda u: Page(u, 200 if u in PAGES else 404, PAGES.get(u, ""))), \
             patch("companies.discovery.fetch", lambda u: Page(u, 200 if u in PAGES else 404, PAGES.get(u, ""))):
            source = discover(Company.objects.get())
            monitor(source.pk, force=True)
            monitor(source.pk, force=True)
            job = JobOpening.objects.get()
            self.assertEqual(verify(job.pk), "verified_open")
        self.client.force_login(User.objects.create_user("u"))
        self.assertContains(self.client.get("/jobs/?title=devops"), "DevOps Engineer")
        self.assertEqual(self.client.get("/healthz").content, b"ok")
