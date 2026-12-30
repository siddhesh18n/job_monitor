from django.db import models
from django.db.models import Q

class JobOpening(models.Model):
    STATUS = [(v, v.replace("_", " ").capitalize()) for v in (
        "verified_open", "needs_recheck", "unverified_source", "possibly_closed",
        "closed", "inaccessible", "manual_review")]
    company = models.ForeignKey("companies.Company", on_delete=models.CASCADE, related_name="jobs")
    source = models.ForeignKey("companies.CareerSource", null=True, blank=True, on_delete=models.SET_NULL)
    external_job_id = models.CharField(max_length=255, blank=True)
    title = models.CharField(max_length=500, db_index=True)
    location = models.CharField(max_length=500, blank=True, db_index=True)
    employment_type = models.CharField(max_length=100, blank=True)
    experience_min = models.FloatField(null=True, blank=True)
    experience_max = models.FloatField(null=True, blank=True)
    description = models.TextField(blank=True)
    application_url = models.URLField(max_length=2000)
    canonical_url = models.URLField(max_length=2000)
    posted_at = models.DateTimeField(null=True, blank=True, db_index=True)
    first_seen_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    last_verified_at = models.DateTimeField(null=True, blank=True)
    content_hash = models.CharField(max_length=64, blank=True)
    status = models.CharField(max_length=30, choices=STATUS, default="needs_recheck", db_index=True)
    duplicate_of = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="copies")
    status_reason = models.CharField(max_length=300, blank=True)
    manual_override = models.BooleanField(default=False)
    missed_checks = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=["source", "external_job_id"], condition=~Q(external_job_id=""), name="unique_source_job")]

    def __str__(self):
        return self.title

class JobChangeEvent(models.Model):
    job = models.ForeignKey(JobOpening, on_delete=models.CASCADE, related_name="events")
    kind = models.CharField(max_length=20)  # new, updated, missing, reappeared
    changes = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
