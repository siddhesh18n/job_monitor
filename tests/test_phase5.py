from unittest.mock import patch
from django.test import TestCase
from django.utils import timezone
from companies.fetcher import Page
from companies.models import Company, CareerSource
from jobs.dedup import mark_duplicates
from jobs.models import JobOpening
from jobs.normalize import canonical_url, experience
from jobs.verification import verify

class Phase5Tests(TestCase):
    def setUp(self):
        self.c = Company.objects.create(name="Fixture", domain="example.com", is_verified=True)

    def job(self, path="a", url="https://example.com/j/1", external="1", **extra):
        s, _ = CareerSource.objects.get_or_create(company=self.c, url=f"https://example.com/{path}")
        return JobOpening.objects.create(company=self.c, source=s, external_job_id=external, title="Demo Engineer",
            application_url=url, canonical_url=url, last_seen_at=timezone.now(), **extra)

    def check(self, job, body, status=200):
        with patch("companies.fetcher.fetch", lambda u: Page(u, status, body)):
            return verify(job.pk)

    def test_verification_outcomes(self):
        job = self.job()
        self.assertEqual(self.check(job, "<h1>Demo Engineer</h1>"), "verified_open")
        self.assertEqual(self.check(job, "<h1>Demo Engineer</h1><p>This position has been filled</p>"), "possibly_closed")
        self.assertEqual(self.check(job, "<p>Loading</p>"), "needs_recheck")
        self.assertEqual(self.check(job, "", 404), "possibly_closed")
        self.assertEqual(self.check(job, "", 503), "inaccessible")

    def test_suspicious_domain_and_manual_lock(self):
        self.assertEqual(self.check(self.job(url="https://evil.test/1"), "Demo Engineer"), "manual_review")
        job = self.job(external="2", manual_override=True, status="closed")
        self.assertEqual(self.check(job, "Demo Engineer"), "closed")

    def test_duplicates_only_across_sources(self):
        first = self.job()
        same_source = self.job(external="2")
        other = self.job(path="b", url="https://example.com/j/1?utm_source=x")
        mark_duplicates(self.c)
        same_source.refresh_from_db(), other.refresh_from_db()
        self.assertEqual((same_source.duplicate_of, other.duplicate_of), (None, first))

    def test_normalization(self):
        self.assertEqual(canonical_url("HTTPS://Example.com/j/?gh_jid=5&utm_source=x#top"), "https://example.com/j?gh_jid=5")
        self.assertEqual(experience("0-2 years of experience"), (0.0, 2.0))
        self.assertEqual(experience("Founded 10 years ago"), (None, None))
