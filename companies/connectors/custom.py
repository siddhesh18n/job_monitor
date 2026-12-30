"""Reads schema.org JobPosting data from a careers page and its job links."""
import json, re
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from django.utils import timezone
from django.utils.dateparse import parse_date
from companies.discovery import on_domain
from .base import BaseCareerConnector, ConnectorError, text

def postings(node):
    if isinstance(node, list):
        for item in node:
            yield from postings(item)
    elif isinstance(node, dict):
        if node.get("@type") == "JobPosting":
            yield node
        yield from postings(node.get("@graph", []))

def extract(page):
    for tag in BeautifulSoup(page.text, "lxml").find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.get_text())
        except ValueError:
            continue
        for job in postings(data):
            expires = str(job.get("validThrough") or "")[:10]
            try:
                expired = bool(expires) and parse_date(expires) is not None and parse_date(expires) < timezone.localdate()
            except ValueError:
                expired = False
            if not expired:
                yield {**job, "_url": page.url}

class Custom(BaseCareerConnector):
    complete = False

    def fetch_jobs(self, source):
        first = self.get(source.url)
        jobs = list(extract(first))
        links = []
        for a in BeautifulSoup(first.text, "lxml").find_all("a", href=True):
            url = urljoin(first.url, a["href"]).split("#")[0]
            if url != first.url and on_domain(url, source.company.domain) and re.search(r"/(jobs?|careers?|openings?|positions?)/.+", url):
                links.append(url)
        for url in list(dict.fromkeys(links))[:50]:
            jobs += extract(self.get(url))
        if not jobs:
            raise ConnectorError("No current JobPosting data found; this page is not supported yet", 200)
        return jobs

    def parse_job(self, raw):
        places = raw.get("jobLocation") or []
        places = places if isinstance(places, list) else [places]
        addresses = [p.get("address") or {} for p in places if isinstance(p, dict)]
        location = "; ".join(filter(None, (
            ", ".join(str(a[k]) for k in ("addressLocality", "addressRegion") if a.get(k))
            for a in addresses if isinstance(a, dict))))
        url = urljoin(raw["_url"], raw.get("url") or raw["_url"])
        ident = raw.get("identifier")
        ident = ident.get("value") if isinstance(ident, dict) else ident
        kind = raw.get("employmentType") or ""
        return dict(external_job_id=str(ident or url)[:255], title=text(raw["title"]), location=location,
                    employment_type=", ".join(kind) if isinstance(kind, list) else kind,
                    description=text(raw.get("description")), application_url=url)
