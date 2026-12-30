from urllib.parse import urlsplit
from django.core.exceptions import ValidationError
from django.db import models

def normalize_domain(value):
    value = value.strip()
    host = urlsplit(value if "://" in value else f"https://{value}").hostname or ""
    host = host.rstrip(".").removeprefix("www.")
    if "." not in host or " " in host:
        raise ValidationError("Enter a valid public domain.")
    return host

class Company(models.Model):
    name = models.CharField(max_length=255, db_index=True)
    domain = models.CharField(max_length=253, unique=True)
    country = models.CharField(max_length=100, blank=True)
    industry = models.CharField(max_length=100, blank=True)
    discovered_from = models.CharField(max_length=500, blank=True)
    is_verified = models.BooleanField(default=False)
    careers_hint = models.URLField(max_length=2000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        self.domain = normalize_domain(self.domain)

    def save(self, *args, **kwargs):
        self.domain = normalize_domain(self.domain)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

class CareerSource(models.Model):
    ATS = [(v, v.title()) for v in ("greenhouse", "lever", "ashby", "workday", "custom")]
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="sources")
    url = models.URLField(max_length=2000)
    ats_type = models.CharField(max_length=30, choices=ATS, default="custom")
    ats_identifier = models.CharField(max_length=255, blank=True)
    confidence = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=False)
    interval_minutes = models.PositiveIntegerField(default=180)
    next_check_at = models.DateTimeField(null=True, blank=True, db_index=True)
    last_success_at = models.DateTimeField(null=True, blank=True)

    consecutive_failures = models.PositiveIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["company", "url"], name="unique_company_source")]

    def __str__(self):
        return f"{self.company} ({self.ats_type})"

class SourceDiscoveryLog(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="discovery_logs")
    source = models.ForeignKey(CareerSource, null=True, blank=True, on_delete=models.SET_NULL)
    details = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
