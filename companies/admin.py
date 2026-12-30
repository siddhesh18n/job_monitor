from django.contrib import admin
from .models import Company, CareerSource, SourceDiscoveryLog
from monitoring.tasks import monitor_source
from .tasks import discover_company

@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "domain", "country", "is_verified")
    search_fields = ("name", "domain")
    actions = ["discover_careers"]

    @admin.action(description="Discover careers page (needs Celery worker)")
    def discover_careers(self, request, queryset):
        for pk in queryset.values_list("pk", flat=True):
            discover_company.delay(pk)
        self.message_user(request, "Discovery queued.")

@admin.register(CareerSource)
class SourceAdmin(admin.ModelAdmin):
    list_display = ("company", "ats_type", "confidence", "is_active", "interval_minutes", "last_success_at")
    list_filter = ("ats_type", "is_active")
    actions = ["run_now"]

    @admin.action(description="Run monitoring now (needs Celery worker)")
    def run_now(self, request, queryset):
        for pk in queryset.values_list("pk", flat=True):
            monitor_source.delay(pk, force=True)
        self.message_user(request, "Monitoring queued for active sources.")

admin.site.register(SourceDiscoveryLog)
