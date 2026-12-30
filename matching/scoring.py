import re
from datetime import timedelta
from django.db.models import Q
from django.utils import timezone
from jobs.models import JobOpening, JobChangeEvent
from jobs.normalize import words
from .models import CandidateProfile, JobMatch, Skill

SENIOR = re.compile(r"\b(senior|sr|lead|principal|staff|manager|architect|head|director)\b", re.I)
WEIGHT = {"hands_on": 1.0, "basic": 0.6, "exposure": 0.3}

def find_skills(text, skills):
    found = []
    for skill in skills:
        names = [n.strip() for n in [skill.name, *skill.aliases.split(",")] if n.strip()]
        if any(re.search(rf"(?<!\w){re.escape(n)}(?!\w)", text, re.I) for n in names):
            found.append(skill.name)
    return found

def score(profile, job, skills, held):
    why = []
    title = set(words(job.title).split())
    wanted = [set(words(t).split()) for t in profile.titles.splitlines() if t.strip()]
    similar = max((len(title & w) / len(w) for w in wanted), default=0)
    total = 30 * similar
    why.append(f"Title similarity: {similar:.0%}")

    mentioned = find_skills(f"{job.title}\n{job.description}", skills)
    matched = [f"{s} ({held[s].replace('_', ' ')})" for s in mentioned if s in held]
    missing = [s for s in mentioned if s not in held]
    if mentioned:
        total += 35 * sum(WEIGHT.get(held.get(s), 0) for s in mentioned) / len(mentioned)
    why.append(f"Skills: {len(matched)} of {len(mentioned)} mentioned are in your profile")

    if job.experience_min is None:
        total, note = total + 7, "Experience requirement unknown, check the listing"
    elif job.experience_min <= profile.max_experience:
        total, note = total + 15, f"Experience fits (asks {job.experience_min:g}+ years)"
    else:
        note = f"Asks for {job.experience_min:g}+ years"
    why.append(note)

    place = job.location.lower()
    if any(x.strip().lower() in place for x in profile.locations.splitlines() if x.strip()):
        total, note = total + 15, "Preferred location"
    elif "remote" in place:
        total, note = total + 10, "Remote, check that India is eligible"
    elif profile.other_india and "india" in place:
        total, note = total + 10, "Elsewhere in India"
    else:
        note = "Location unknown" if not place else "Outside your locations"
    why.append(note)

    if re.search(r"full|intern|permanent", job.employment_type, re.I):
        total += 5
        why.append(f"Employment type: {job.employment_type}")
    if SENIOR.search(job.title):
        total = min(total, 30)
        why.append("Senior-level title, score capped at 30")
    return JobMatch(profile=profile, job=job, score=round(total), matched=matched, missing=missing, explanation=why)

def refresh(profile, since=None):
    skills = list(Skill.objects.all())
    held = {s.skill.name: s.level for s in profile.skills.select_related("skill") if s.level in WEIGHT}
    batch = []
    jobs = JobOpening.objects.all()
    if since:  # periodic run: only new or changed jobs
        changed = JobChangeEvent.objects.filter(created_at__gte=since).values("job_id")
        jobs = jobs.filter(Q(pk__in=changed) | ~Q(pk__in=profile.matches.values("job_id")))
    for job in jobs.iterator(chunk_size=500):
        batch.append(score(profile, job, skills, held))
        if len(batch) == 500:
            save(batch)
            batch = []
    save(batch)

def save(batch):
    JobMatch.objects.bulk_create(batch, update_conflicts=True, unique_fields=["profile", "job"],
                                 update_fields=["score", "matched", "missing", "explanation"])

def refresh_all():
    for profile in CandidateProfile.objects.all():
        refresh(profile, timezone.now() - timedelta(hours=24))
