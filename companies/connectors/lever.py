from .base import BaseCareerConnector, ConnectorError

class Lever(BaseCareerConnector):
    def fetch_jobs(self, source):
        hosts = ["api.eu.lever.co"] if ".eu.lever.co" in source.url else ["api.lever.co", "api.eu.lever.co"]
        for host in hosts:
            try:
                return self.pages(f"https://{host}/v0/postings/{self.token(source)}?mode=json")
            except ConnectorError as e:
                if e.status != 404 or host == hosts[-1]:
                    raise

    def pages(self, url):
        jobs = []
        for page in range(50):
            batch = self.get_json(f"{url}&skip={page * 100}&limit=100")
            if not isinstance(batch, list):
                raise ConnectorError("Unexpected Lever response", 200)
            jobs += batch
            if len(batch) < 100:
                return jobs
        raise ConnectorError("Lever pagination limit reached", 200)

    def parse_job(self, raw):
        cats = raw.get("categories") or {}
        return dict(external_job_id=raw["id"], title=raw["text"], location=cats.get("location") or "",
                    employment_type=cats.get("commitment") or "",
                    description=raw.get("descriptionPlain") or "", application_url=raw["hostedUrl"])
