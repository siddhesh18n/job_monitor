from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from matching.models import CandidateProfile, Skill
from matching.resume import extract_text
from matching.scoring import score

class Phase6Tests(TestCase):
    def make(self, **kw):
        from jobs.models import JobOpening
        from companies.models import Company
        c = Company.objects.create(name="Fixture", domain="example.com")
        data = dict(company=c, title="Junior DevOps Engineer", location="Pune", description="AWS and k8s",
                    application_url="https://example.com/1", canonical_url="https://example.com/1")
        return JobOpening.objects.create(**{**data, **kw})

    def test_score_explains_and_does_not_invent_skills(self):
        p = CandidateProfile.objects.create(user=User.objects.create_user("u"))
        m = score(p, self.make(), Skill.objects.all(), {"AWS": "hands_on"})
        self.assertEqual((m.matched, m.missing), (["AWS (hands on)"], ["Kubernetes"]))
        self.assertGreater(m.score, 60)

    def test_senior_is_capped(self):
        p = CandidateProfile.objects.create(user=User.objects.create_user("u"))
        self.assertLessEqual(score(p, self.make(title="Senior DevOps Engineer"), [], {}).score, 30)

    def test_pages_and_profile_save(self):
        self.make()
        self.client.force_login(User.objects.create_user("u"))
        aws = Skill.objects.get(name="AWS")
        self.assertEqual(self.client.get("/profile/").status_code, 200)
        self.client.post("/profile/", {"action": "save", "titles": "DevOps Engineer", "locations": "Pune",
                                       "max_experience": 2, f"skill_{aws.pk}": "basic"})
        self.assertContains(self.client.get("/matches/"), "AWS (basic)")

    def test_bad_uploads_rejected(self):
        for name, body in (("x.exe", b"x"), ("x.pdf", b"not a pdf"), ("x.pdf", b"0" * 2_000_001)):
            with self.assertRaises(ValueError):
                extract_text(SimpleUploadedFile(name, body))

    def test_docx_text(self):
        import io
        from docx import Document
        doc, buf = Document(), io.BytesIO()
        doc.add_paragraph("Linux and Docker")
        doc.save(buf)
        self.assertIn("Docker", extract_text(SimpleUploadedFile("r.docx", buf.getvalue())))
