from django.contrib import admin
from .models import JobOpening, JobChangeEvent
from .tasks import verify_job

class CopyInline(admin.TabularInline):
    model = JobOpening
    fk_name = "duplicate_of"
    fields = readonly_fields = ("title", "source", "application_url")
    extra, can_delete = 0, False
    verbose_name_plural = "Other source references"

    def has_add_permission(self, request, obj=None):
        return False

@admin.register(JobOpening)
class JobAdmin(admin.ModelAdmin):
    list_display = ("title", "company", "location", "status", "manual_override", "last_verified_at")
    list_filter = ("status", "manual_override")
    search_fields = ("title", "company__name", "location")
    readonly_fields = ("manual_override", "status_reason", "duplicate_of")
    inlines = [CopyInline]
    actions = ["reverify", "release"]

    def save_model(self, request, obj, form, change):
        if change and "status" in form.changed_data:
            obj.manual_override = True
            obj.status_reason = f"Set by {request.user}"
            JobChangeEvent.objects.create(job=obj, kind="manual", changes={
                "status": [form.initial["status"], obj.status], "user": str(request.user)})
        super().save_model(request, obj, form, change)

    @admin.action(description="Reverify (needs Celery worker)")
    def reverify(self, request, queryset):
        for pk in queryset.values_list("pk", flat=True):
            verify_job.delay(pk)

    @admin.action(description="Release manual correction")
    def release(self, request, queryset):
        for job in queryset.filter(manual_override=True):
            job.manual_override, job.status, job.last_verified_at = False, "needs_recheck", None
            job.save()
            JobChangeEvent.objects.create(job=job, kind="released", changes={"user": str(request.user)})

@admin.register(JobChangeEvent)
class EventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "kind", "job")
    list_filter = ("kind",)
    readonly_fields = ("job", "kind", "changes")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
