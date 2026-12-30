import re
from datetime import timedelta
from urllib.parse import urlsplit
from bs4 import BeautifulSoup
from django.utils import timezone
from companies import fetcher
from companies.discovery import on_domain
from .models import JobOpening
from .normalize import words

ATS_DOMAINS = {"greenhouse": "greenhouse.io", "lever": "lever.co", "ashby": "ashbyhq.com"}
CLOSED = re.compile(r"no longer accepting applications|(position|job|role|vacancy) (has been|is) (filled|closed)|"
                    r"(job|posting|position) (is )?no longer (available|open)|applications (are|have) (now )?closed", re.I)

def decide(job):
    """Return (status, reason). Checks run from the cheapest to the page fetch."""
    source = job.source
    if not source or not job.company.is_verified:
        return "unverified_source", "Company website or source is not verified"
    domains = [job.company.domain, ATS_DOMAINS.get(source.ats_type)]
    if not any(d and on_domain(job.application_url, d) for d in domains):
        return "manual_review", f"Application link is on {urlsplit(job.application_url).hostname}"
    if job.status == "possibly_closed" and job.missed_checks:
        return "possibly_closed", "Missing from the employer's listing"
    if job.missed_checks or not job.last_seen_at or job.last_seen_at < timezone.now() - timedelta(hours=24):
        return "needs_recheck", "Not confirmed in a listing in the last 24 hours"
    try:
        page = fetcher.fetch(job.application_url)
    except fetcher.FetchError as e:
        return "inaccessible", str(e)[:300]
    if page.status in (404, 410):
        return "possibly_closed", f"Job page returned HTTP {page.status}"
    if page.status != 200:
        return "inaccessible", f"Job page returned HTTP {page.status}"
    if not (on_domain(page.url, job.company.domain) or any(d and on_domain(page.url, d) for d in domains)):
        return "manual_review", "Job page redirects to an unexpected site"
    soup = BeautifulSoup(page.text, "lxml")
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()
    visible = soup.get_text(" ", strip=True)
    if CLOSED.search(visible):
        return "possibly_closed", "Job page says applications are closed"
    if words(job.title) not in words(visible):
        return "needs_recheck", "Job page does not show the title (it may need JavaScript)"
    return "verified_open", "Listed by the employer and the job page shows it"

def verify(pk):
    job = JobOpening.objects.select_related("company", "source").get(pk=pk)
    if job.manual_override:
        return job.status
    status, reason = decide(job)
    # Do not overwrite a manual correction made while the page was loading.
    JobOpening.objects.filter(pk=pk, manual_override=False).update(
        status=status, status_reason=reason, last_verified_at=timezone.now())
    return status
