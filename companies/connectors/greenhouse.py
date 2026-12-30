import html
from .base import BaseCareerConnector, ConnectorError, text

class Greenhouse(BaseCareerConnector):
    def fetch_jobs(self, source):
        data = self.get_json(f"https://boards-api.greenhouse.io/v1/boards/{self.token(source)}/jobs?content=true")
        jobs = data.get("jobs") if isinstance(data, dict) else None
        if not isinstance(jobs, list) or data.get("meta", {}).get("total", len(jobs)) != len(jobs):
            raise ConnectorError("Unexpected or incomplete Greenhouse response", 200)
        return jobs

    def parse_job(self, raw):
        return dict(external_job_id=str(raw["id"]), title=raw["title"],
                    location=(raw.get("location") or {}).get("name") or "",
                    description=text(html.unescape(raw.get("content") or "")),
                    application_url=raw["absolute_url"])
