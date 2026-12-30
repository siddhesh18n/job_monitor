"""Marks cross-source duplicates. Nothing is deleted; each copy keeps its source and history."""
from .models import JobOpening
from .normalize import canonical_url, words

def mark_duplicates(company):
    seen = {}
    for job in JobOpening.objects.filter(company=company).order_by("first_seen_at", "pk").iterator():
        keys = [("url", canonical_url(job.application_url), words(job.title))]
        if len(job.description) >= 200:
            keys.append(("text", words(job.title), words(job.location), words(job.description)))
        primary = next((seen[k][0] for k in keys if k in seen and seen[k][1] != job.source_id), None)
        if job.duplicate_of_id != primary:
            JobOpening.objects.filter(pk=job.pk).update(duplicate_of=primary)
        if not primary:
            for k in keys:
                seen.setdefault(k, (job.pk, job.source_id))
