from django.conf import settings
from django.db import models

LEVELS = [("hands_on", "Hands-on"), ("basic", "Basic knowledge"), ("exposure", "Exposure"),
          ("unconfirmed", "Found in resume, please confirm")]
TITLES = """DevOps Engineer
Junior DevOps Engineer
Cloud Engineer
AWS Cloud Engineer
Azure Cloud Engineer
L1 Cloud Support Engineer
Linux Support Engineer"""

class Skill(models.Model):
    name = models.CharField(max_length=80, unique=True)
    aliases = models.CharField(max_length=300, blank=True, help_text="Comma separated")

    def __str__(self):
        return self.name

class CandidateProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    titles = models.TextField(default=TITLES)
    locations = models.TextField(default="Kolhapur\nPune\nMaharashtra")
    other_india = models.BooleanField("Include other Indian locations", default=False)
    max_experience = models.FloatField("Accept jobs asking for at most (years)", default=2)

class CandidateSkill(models.Model):
    profile = models.ForeignKey(CandidateProfile, on_delete=models.CASCADE, related_name="skills")
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE)
    level = models.CharField(max_length=20, choices=LEVELS)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["profile", "skill"], name="unique_profile_skill")]

class ResumeDocument(models.Model):
    profile = models.ForeignKey(CandidateProfile, on_delete=models.CASCADE, related_name="resumes")
    file = models.FileField(upload_to="resumes/")
    uploaded_at = models.DateTimeField(auto_now_add=True)

class JobMatch(models.Model):
    profile = models.ForeignKey(CandidateProfile, on_delete=models.CASCADE, related_name="matches")
    job = models.ForeignKey("jobs.JobOpening", on_delete=models.CASCADE, related_name="matches")
    score = models.PositiveSmallIntegerField(db_index=True)
    matched = models.JSONField(default=list)
    missing = models.JSONField(default=list)
    explanation = models.JSONField(default=list)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["profile", "job"], name="unique_match")]
