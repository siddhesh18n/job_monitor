import uuid
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import redirect, render
from .models import CandidateProfile, CandidateSkill, ResumeDocument, Skill, LEVELS
from .resume import extract_text
from .scoring import find_skills, refresh

class ProfileForm(forms.ModelForm):
    class Meta:
        model = CandidateProfile
        fields = ["titles", "locations", "other_india", "max_experience"]

@login_required
def profile(request):
    me, _ = CandidateProfile.objects.get_or_create(user=request.user)
    skills = list(Skill.objects.order_by("name"))
    form = ProfileForm(instance=me)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "delete":
            for resume in me.resumes.all():
                resume.file.delete(save=False)
                resume.delete()
        elif action == "upload" and request.FILES.get("resume"):
            upload = request.FILES["resume"]
            try:
                found = find_skills(extract_text(upload), skills)
            except ValueError as e:
                messages.error(request, str(e))
            else:
                upload.name = f"{uuid.uuid4().hex}.{upload.name.rsplit('.', 1)[-1].lower()}"
                ResumeDocument.objects.create(profile=me, file=upload)
                for skill in skills:
                    if skill.name in found:
                        CandidateSkill.objects.get_or_create(profile=me, skill=skill, defaults={"level": "unconfirmed"})
                messages.success(request, f"Resume saved. Confirm the level of each skill found: {', '.join(found) or 'none'}.")
        elif action == "save":
            form = ProfileForm(request.POST, instance=me)
            if not form.is_valid():
                return render(request, "matching/profile.html", {"form": form})
            form.save()
            valid = dict(LEVELS)
            for skill in skills:
                level = request.POST.get(f"skill_{skill.pk}", "")
                if level in valid:
                    CandidateSkill.objects.update_or_create(profile=me, skill=skill, defaults={"level": level})
                else:
                    me.skills.filter(skill=skill).delete()
            refresh(me)
            messages.success(request, "Profile saved and matches updated.")
        return redirect("profile")
    held = {s.skill_id: s.level for s in me.skills.all()}
    return render(request, "matching/profile.html", {
        "form": form, "levels": LEVELS, "resumes": me.resumes.count(),
        "skills": [(s, held.get(s.pk)) for s in skills]})

@login_required
def matches(request):
    me, created = CandidateProfile.objects.get_or_create(user=request.user)
    if created:
        refresh(me)
    rows = me.matches.select_related("job__company").exclude(job__status__in=["closed", "possibly_closed"]) \
        .filter(Q(job__duplicate_of=None) | Q(job__duplicate_of__status__in=["closed", "possibly_closed"])) \
        .order_by("-score", "-job__first_seen_at")
    return render(request, "matching/matches.html", {"page": Paginator(rows, 25).get_page(request.GET.get("page"))})
