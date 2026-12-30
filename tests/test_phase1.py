from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase
from companies.models import Company, CareerSource, normalize_domain
from jobs.models import JobOpening

class Phase1Tests(TestCase):
    def test_domain_normalization(self):
        self.assertEqual(normalize_domain("HTTPS://www.Example.com/careers"), "example.com")
        with self.assertRaises(ValidationError):
            normalize_domain("localhost")

    def test_dashboard_requires_login_and_renders(self):
        self.assertEqual(self.client.get("/").status_code, 302)
        self.client.force_login(User.objects.create_user("u"))
        self.assertContains(self.client.get("/"), "No jobs yet")

    def test_same_source_job_cannot_be_duplicated(self):
        c = Company.objects.create(name="Demo (fixture)", domain="example.com")
        s = CareerSource.objects.create(company=c, url="https://example.com/careers")
        data = dict(company=c, source=s, external_job_id="1", title="Demo",
                    application_url=s.url, canonical_url=s.url)
        JobOpening.objects.create(**data)
        with self.assertRaises(IntegrityError):
            JobOpening.objects.create(**data)
