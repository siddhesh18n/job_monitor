from django.db import models

class SourceMonitoringRun(models.Model):
    source = models.ForeignKey("companies.CareerSource", on_delete=models.CASCADE, related_name="runs")
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    succeeded = models.BooleanField(null=True)
    http_status = models.PositiveSmallIntegerField(null=True, blank=True)
    jobs_found = models.PositiveIntegerField(default=0)
    jobs_new = models.PositiveIntegerField(default=0)
    jobs_changed = models.PositiveIntegerField(default=0)
    error = models.TextField(blank=True)
