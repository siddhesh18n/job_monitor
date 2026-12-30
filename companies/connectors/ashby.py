from django.utils.dateparse import parse_datetime
from .base import BaseCareerConnector, ConnectorError

class Ashby(BaseCareerConnector):
    def fetch_jobs(self, source):
        data = self.get_json(f"https://api.ashbyhq.com/posting-api/job-board/{self.token(source)}")
        if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
            raise ConnectorError("Unexpected Ashby response", 200)
        return [j for j in data["jobs"] if j.get("isListed", True)]

    def parse_job(self, raw):
        url = raw["jobUrl"]
        return dict(external_job_id=str(raw.get("id") or url.rstrip("/").split("/")[-1]), title=raw["title"],
                    location=raw.get("location") or "", employment_type=raw.get("employmentType") or "",
                    description=raw.get("descriptionPlain") or "", application_url=url,
                    posted_at=parse_datetime(raw.get("publishedAt") or ""))
