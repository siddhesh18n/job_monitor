import re
from datetime import timedelta
from django import forms
from django.db.models import OuterRef, Q, Subquery
from django.db.models.functions import Coalesce
from django.utils import timezone
from companies.models import CareerSource
from jobs.models import JobOpening
from matching.models import JobMatch, Skill

def visible_jobs():
    return JobOpening.objects.filter(Q(duplicate_of=None) | Q(duplicate_of__status__in=["closed", "possibly_closed"]))

def choice(label, options):
    return forms.ChoiceField(label=label, required=False, choices=[("", "Any"), *options])

class JobFilter(forms.Form):
    title = forms.CharField(required=False)
    company = forms.CharField(required=False)
    location = forms.CharField(required=False)
    country = forms.CharField(required=False, label="Company country")
    mode = choice("Work mode stated", [("remote", "Remote"), ("hybrid", "Hybrid"), ("onsite", "On-site")])
    employment = forms.CharField(required=False, label="Employment type")
    experience = forms.FloatField(required=False, min_value=0, label="My years of experience")
    days = forms.IntegerField(required=False, min_value=1, max_value=3650, label="Posted or first seen (days)")
    status = choice("Status", JobOpening.STATUS)
    skill = forms.ModelChoiceField(Skill.objects.order_by("name"), required=False)
    ats = choice("ATS", CareerSource.ATS)
    sort = choice("Sort", [("new", "Newest"), ("match", "Best match"), ("company", "Company"), ("location", "Location")])

def search(form, user):
    form.is_valid()  # invalid fields are dropped from cleaned_data and shown as errors
    d = form.cleaned_data
    qs = visible_jobs().select_related("company", "source").annotate(
        date=Coalesce("posted_at", "first_seen_at"),
        score=Subquery(JobMatch.objects.filter(job=OuterRef("pk"), profile__user=user).values("score")[:1]))
    for field, lookup in [("title", "title__icontains"), ("company", "company__name__icontains"),
                          ("location", "location__icontains"), ("country", "company__country__iexact"),
                          ("employment", "employment_type__icontains"), ("status", "status"), ("ats", "source__ats_type")]:
        if d.get(field):
            qs = qs.filter(**{lookup: d[field]})
    if d.get("mode"):
        word = r"on.?site" if d["mode"] == "onsite" else d["mode"]
        qs = qs.filter(Q(location__iregex=word) | Q(title__iregex=word))
    if d.get("experience") is not None:  # unknown requirements stay visible
        qs = qs.filter(Q(experience_min=None) | Q(experience_min__lte=d["experience"]))
    if d.get("days"):
        qs = qs.filter(date__gte=timezone.now() - timedelta(days=d["days"]))
    if d.get("skill"):
        names = [n.strip() for n in [d["skill"].name, *d["skill"].aliases.split(",")] if n.strip()]
        pattern = r"(^|[^A-Za-z0-9_])(" + "|".join(map(re.escape, names)) + r")([^A-Za-z0-9_]|$)"
        qs = qs.filter(Q(title__iregex=pattern) | Q(description__iregex=pattern))
    order = {"match": [Coalesce("score", -1).desc()], "company": ["company__name"], "location": ["location"]}
    return qs.order_by(*order.get(d.get("sort"), []), "-date", "-pk")
