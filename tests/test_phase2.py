from unittest.mock import patch
from django.test import TestCase
from companies.ats_detector import detect
from companies.discovery import discover, sitemap_links
from companies.fetcher import Page, FetchError, public_ip
from companies.models import Company
from companies.services import import_csv

def fake(pages):
    return patch("companies.discovery.fetch", lambda u: Page(u, 200 if u in pages else 404, pages.get(u, "")))

class Phase2Tests(TestCase):
    def test_private_addresses_blocked(self):
        for ip in ("127.0.0.1", "10.0.0.5", "169.254.169.254"):
            with patch("socket.getaddrinfo", return_value=[(0, 0, 0, "", (ip, 443))]):
                with self.assertRaises(FetchError):
                    public_ip("https://evil.example")
        with self.assertRaises(FetchError):
            public_ip("file:///etc/passwd")

    def test_ats_detection(self):
        self.assertEqual(detect("https://boards.greenhouse.io/embed/job_board?for=acme"), ("greenhouse", "acme"))
        self.assertEqual(detect("https://jobs.lever.co/acme/123"), ("lever", "acme"))
        self.assertEqual(detect("https://jobs.ashbyhq.com/acme"), ("ashby", "acme"))
        self.assertEqual(detect("https://a.wd5.myworkdayjobs.com/en-US/Ext")[0], "workday")
        self.assertEqual(detect("https://example.com/careers"), ("custom", ""))

    def test_discovery_activates_confident_source(self):
        c = Company.objects.create(name="Acme Pvt Ltd", domain="example.com")
        with fake({"https://example.com/": '<title>Acme</title><footer><a href="/careers">Careers</a></footer>',
                   "https://example.com/careers": '<h1>Careers</h1><a href="https://jobs.lever.co/acme">Roles</a>'}):
            s = discover(c)
        self.assertEqual((s.ats_type, s.is_active), ("lever", True))
        self.assertTrue(c.discovery_logs.exists())

    def test_unverified_company_is_not_activated(self):
        c = Company.objects.create(name="Acme", domain="example.com", careers_hint="https://example.com/jobs")
        with fake({"https://example.com/jobs": "<h1>Jobs</h1>"}):
            self.assertFalse(discover(c).is_active)

    def test_sitemap_index(self):
        with fake({"https://example.com/sitemap.xml": "<sitemapindex><sitemap><loc>https://example.com/s2.xml</loc></sitemap></sitemapindex>",
                   "https://example.com/s2.xml": "<urlset><url><loc>https://example.com/careers</loc></url></urlset>"}):
            self.assertEqual(list(sitemap_links("example.com", [])), [("https://example.com/careers", "sitemap")])

    def test_csv_duplicates_and_bad_rows(self):
        with open("/tmp/c.csv", "w") as f:
            f.write("name,website\nA,https://www.example.com\nB,example.com\nC,\n")
        added, skipped = import_csv("/tmp/c.csv")
        self.assertEqual((added, len(skipped)), (1, 2))
