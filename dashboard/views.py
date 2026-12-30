import csv, tempfile
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from companies.models import Company, CareerSource
from companies.services import import_csv
from companies.tasks import discover_company
from jobs.models import JobChangeEvent
from monitoring.models import SourceMonitoringRun
from monitoring.tasks import monitor_source
from .search import JobFilter, search, visible_jobs

def page_of(request, rows):
    return Paginator(rows, 25).get_page(request.GET.get("page"))

@login_required
def home(request):
    today = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    runs, jobs = SourceMonitoringRun.objects, visible_jobs()
    stats = [
        ("Companies registered", Company.objects.count()),
        ("Active career sources", CareerSource.objects.filter(is_active=True).count()),
        ("Sources on verified companies", CareerSource.objects.filter(company__is_verified=True).count()),
        ("Companies monitored today", runs.filter(started_at__gte=today).values("source__company").distinct().count()),
        ("Jobs discovered", jobs.count()),
        ("New today", jobs.filter(first_seen_at__gte=today).count()),
        ("Updated today", JobChangeEvent.objects.filter(kind="updated", created_at__gte=today).values("job").distinct().count()),
        ("Verified open", jobs.filter(status="verified_open").count()),
        ("Possibly closed", jobs.filter(status="possibly_closed").count()),
        ("Failed runs today", runs.filter(succeeded=False, started_at__gte=today).count()),
    ]
    latest = jobs.select_related("company").order_by("-first_seen_at")[:10]
    return render(request, "dashboard/home.html", {"stats": stats, "jobs": latest})

def safe_cell(value):
    value = str(value)
    return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value

@login_required
def jobs(request):
    form = JobFilter(request.GET)
    rows = search(form, request.user)
    if request.GET.get("export"):
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="jobs.csv"'
        out = csv.writer(response)
        out.writerow(["title", "company", "location", "status", "last_verified", "match", "url"])
        for j in rows.iterator(chunk_size=500):
            out.writerow(map(safe_cell, [j.title, j.company.name, j.location, j.get_status_display(),
                                         j.last_verified_at or "", "" if j.score is None else j.score, j.application_url]))
        return response
    return render(request, "dashboard/jobs.html", {"form": form, "page": page_of(request, rows)})

@login_required
def companies(request):
    if request.method == "POST":
        if not request.user.is_staff:
            raise PermissionDenied
        upload = request.FILES.get("csv")
        if not upload or upload.size > 1_000_000:
            messages.error(request, "Choose a CSV file under 1 MB.")
        else:
            with tempfile.NamedTemporaryFile(suffix=".csv") as f:
                f.write(upload.read())
                f.flush()
                try:
                    added, skipped = import_csv(f.name)
                    messages.success(request, f"Added {added}. " + "; ".join(skipped[:10]))
                except (UnicodeDecodeError, csv.Error):
                    messages.error(request, "Save the file as UTF-8 CSV and try again.")
        return redirect("companies")
    rows = Company.objects.annotate(job_count=Count("jobs", filter=Q(jobs__duplicate_of=None))) \
        .prefetch_related("sources").order_by("name")
    if request.GET.get("q"):
        rows = rows.filter(name__icontains=request.GET["q"])
    return render(request, "dashboard/companies.html", {"page": page_of(request, rows)})

@login_required
def company(request, pk):
    item = get_object_or_404(Company, pk=pk)
    return render(request, "dashboard/company.html", {
        "company": item, "sources": item.sources.all(), "logs": item.discovery_logs.order_by("-created_at")[:5],
        "runs": SourceMonitoringRun.objects.filter(source__company=item).order_by("-started_at")[:20]})

@login_required
@require_POST
def company_action(request, pk):
    if not request.user.is_staff:
        raise PermissionDenied
    item = get_object_or_404(Company, pk=pk)
    action = request.POST.get("action")
    try:
        if action == "discover":
            discover_company.delay(item.pk)
        elif action == "verify":
            Company.objects.filter(pk=pk).update(is_verified=True)
        elif action in ("start", "pause"):
            item.sources.update(is_active=action == "start", consecutive_failures=0, next_check_at=None)
        elif action == "run":
            for source_id in item.sources.filter(is_active=True).values_list("pk", flat=True):
                monitor_source.delay(source_id, force=True)
        messages.success(request, "Done." if action in ("verify", "start", "pause") else "Queued.")
    except Exception:  # broker unavailable
        messages.error(request, "Could not queue the task. Check that Redis is running.")
    return redirect("company", pk=pk)

@login_required
def activity(request):
    return render(request, "dashboard/activity.html", {
        "events": JobChangeEvent.objects.select_related("job__company").order_by("-created_at")[:50],
        "page": page_of(request, SourceMonitoringRun.objects.select_related("source__company").order_by("-started_at"))})
