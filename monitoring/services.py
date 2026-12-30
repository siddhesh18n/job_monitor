import hashlib, json, logging, random
from datetime import timedelta
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from companies.connectors import get_connector, ConnectorError
from companies.models import CareerSource
from jobs.dedup import mark_duplicates
from jobs.normalize import canonical_url, experience
from jobs.models import JobOpening, JobChangeEvent
from .models import SourceMonitoringRun

FIELDS = ("title", "location", "employment_type", "description", "application_url", "posted_at")

def collect(source):
    """Fetch one source and upsert its jobs. Never deletes or closes anything."""
    run = SourceMonitoringRun.objects.create(source=source)
    try:
        connector = get_connector(source.ats_type)
        parsed = [connector.parse_job(raw) for raw in connector.fetch_jobs(source)]
        with transaction.atomic():
            for data in parsed:
                if not data["application_url"].startswith(("https://", "http://")):
                    raise ConnectorError("Unsafe application URL")
                data["title"], data["location"] = data["title"][:500], data["location"][:500]
                data["employment_type"] = data.get("employment_type", "")[:100]
                data["experience_min"], data["experience_max"] = experience(data.get("description"))
                digest = hashlib.sha256(json.dumps([str(data.get(f)) for f in FIELDS]).encode()).hexdigest()
                job, new = JobOpening.objects.get_or_create(
                    source=source, external_job_id=data["external_job_id"],
                    defaults={**data, "company": source.company, "content_hash": digest,
                              "canonical_url": canonical_url(data["application_url"])})
                if new:
                    JobChangeEvent.objects.create(job=job, kind="new")
                elif job.missed_checks:
                    if job.status == "possibly_closed" and not job.manual_override:
                        job.status = "needs_recheck"
                        JobChangeEvent.objects.create(job=job, kind="reappeared")
                    job.missed_checks = 0
                if not new and job.content_hash != digest:
                    changes = {f: [str(getattr(job, f))[:2000], str(data.get(f))[:2000]]
                               for f in FIELDS if f in data and getattr(job, f) != data[f]}
                    JobChangeEvent.objects.create(job=job, kind="updated", changes=changes)
                    for key, value in data.items():
                        setattr(job, key, value)
                    job.canonical_url, job.content_hash = canonical_url(data["application_url"]), digest
                    if not job.manual_override:  # changed content must be verified again
                        job.status, job.last_verified_at = "needs_recheck", None
                    run.jobs_changed += 1
                run.jobs_new += new
                job.last_seen_at = timezone.now()
                job.save()
            if connector.complete:
                mark_missing(source, {d["external_job_id"] for d in parsed})
            mark_duplicates(source.company)
        run.jobs_found, run.succeeded, run.http_status = len(parsed), True, 200
        source.last_success_at = timezone.now()
        source.save(update_fields=["last_success_at"])
    except Exception as e:  # any failure is recorded; nothing is closed
        logging.getLogger(__name__).warning("Source %s failed", source.pk, exc_info=True)
        run.succeeded, run.error = False, f"{type(e).__name__}: {e}"
        run.http_status, run.jobs_new, run.jobs_changed = getattr(e, "status", None), 0, 0
    run.finished_at = timezone.now()
    run.save()
    return run

def mark_missing(source, seen):
    """Flag, never close: needs repeated successful misses AND 6 hours unseen."""
    needed = 3 if seen else 6  # an empty board is more suspicious
    cutoff = timezone.now() - timedelta(hours=6)
    for job in JobOpening.objects.filter(source=source).exclude(status__in=["closed", "possibly_closed"]).exclude(manual_override=True):
        if job.external_job_id in seen:
            continue
        job.missed_checks += 1
        if job.status == "verified_open":
            job.status = "needs_recheck"
        if job.missed_checks >= needed and job.last_seen_at and job.last_seen_at < cutoff:
            job.status = "possibly_closed"
            JobChangeEvent.objects.create(job=job, kind="missing")
        job.save(update_fields=["missed_checks", "status", "updated_at"])

def due():
    return Q(next_check_at__isnull=True) | Q(next_check_at__lte=timezone.now())

def monitor(pk, force=False):
    """Claim the source atomically, collect, then schedule the next check."""
    now = timezone.now()
    query = CareerSource.objects.filter(Q(locked_until__isnull=True) | Q(locked_until__lt=now), pk=pk, is_active=True)
    if not force:
        query = query.filter(due())
    if not query.update(locked_until=now + timedelta(minutes=15)):
        return None
    try:
        source = CareerSource.objects.select_related("company").get(pk=pk)
        run = collect(source)
        failures = 0 if run.succeeded else source.consecutive_failures + 1
        minutes = source.interval_minutes
        if failures:
            minutes = 1440 if failures >= 5 else min(minutes * 2 ** (failures - 1), 1440)
        CareerSource.objects.filter(pk=pk).update(
            consecutive_failures=failures,
            next_check_at=timezone.now() + timedelta(minutes=minutes * random.uniform(1, 1.1)))
        return run
    finally:
        CareerSource.objects.filter(pk=pk).update(locked_until=None)
