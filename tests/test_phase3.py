import json
from unittest.mock import patch
from django.test import TestCase
from companies.fetcher import Page
from companies.models import Company, CareerSource
from jobs.models import JobOpening
from monitoring.services import collect

def serve(body, status=200):
    return patch("companies.fetcher.fetch", lambda u: Page(u, status, body if isinstance(body, str) else json.dumps(body)))

class ConnectorTests(TestCase):
    def source(self, ats):
        c = Company.objects.create(name="Fixture", domain="example.com")
        return CareerSource.objects.create(company=c, url="https://example.com/careers", ats_type=ats, ats_identifier="x")

    def test_greenhouse_new_unchanged_changed_and_failure(self):
        s = self.source("greenhouse")
        job = {"id": 1, "title": "Demo", "content": "&lt;p&gt;Linux&lt;/p&gt;", "absolute_url": "https://example.com/j/1"}
        for expected in ((1, 0), (0, 0)):
            with serve({"jobs": [job]}):
                r = collect(s)
            self.assertEqual((r.jobs_new, r.jobs_changed), expected)
        with serve({"jobs": [{**job, "title": "Demo 2"}]}):
            self.assertEqual(collect(s).jobs_changed, 1)
        with serve("", 503):
            self.assertFalse(collect(s).succeeded)
        saved = JobOpening.objects.get()
        self.assertEqual((saved.title, saved.description, saved.status), ("Demo 2", "Linux", "needs_recheck"))

    def check(self, ats, body):
        with serve(body):
            r = collect(self.source(ats))
        self.assertEqual((r.succeeded, r.jobs_new), (True, 1), r.error)

    def test_lever(self):
        self.check("lever", [{"id": "a", "text": "Demo", "hostedUrl": "https://example.com/a"}])

    def test_ashby(self):
        self.check("ashby", {"jobs": [{"title": "Demo", "jobUrl": "https://example.com/a", "isListed": True}]})

    def test_custom(self):
        self.check("custom", '<script type="application/ld+json">{"@type":"JobPosting","title":"Demo"}</script>')

    def test_workday_reports_unsupported(self):
        r = collect(self.source("workday"))
        self.assertIn("not supported", r.error)

    def test_bad_json_is_recorded(self):
        with serve("<html>"):
            self.assertFalse(collect(self.source("ashby")).succeeded)
