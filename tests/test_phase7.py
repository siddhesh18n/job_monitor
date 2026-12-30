from django.contrib.auth.models import User
from django.test import TestCase
from companies.models import Company
from jobs.models import JobOpening

class Phase7Tests(TestCase):
    def setUp(self):
        self.c = Company.objects.create(name="Fixture", domain="example.com")
        for i, (title, place, desc, years) in enumerate([("=Cloud Engineer", "Pune", "IAM and AWS", 1),
                                                         ("Developer", "Delhi, Remote", "William", 5)]):
            JobOpening.objects.create(company=self.c, title=title, location=place, description=desc, experience_min=years,
                                      application_url=f"https://example.com/{i}", canonical_url=f"https://example.com/{i}")
        self.user = User.objects.create_user("u")
        self.client.force_login(self.user)

    def titles(self, query):
        return [j.title for j in self.client.get("/jobs/", query).context["page"]]

    def test_filters(self):
        from matching.models import Skill
        for query in ({"location": "pune"}, {"experience": 2}, {"skill": Skill.objects.get(name="IAM").pk}):
            self.assertEqual(self.titles(query), ["=Cloud Engineer"], query)
        self.assertEqual(self.titles({"mode": "remote"}), ["Developer"])
        self.assertEqual(len(self.titles({"days": "abc", "sort": "match"})), 2)

    def test_pages_render(self):
        for url in ("/", "/jobs/", "/companies/", f"/companies/{self.c.pk}/", "/activity/", "/profile/", "/matches/"):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_export_neutralises_formulas(self):
        self.assertContains(self.client.get("/jobs/?export=1"), "'=Cloud Engineer")

    def test_actions_need_staff(self):
        url = f"/companies/{self.c.pk}/action/"
        self.assertEqual(self.client.post(url, {"action": "verify"}).status_code, 403)
        User.objects.filter(pk=self.user.pk).update(is_staff=True)
        self.client.post(url, {"action": "verify"})
        self.c.refresh_from_db()
        self.assertTrue(self.c.is_verified)
