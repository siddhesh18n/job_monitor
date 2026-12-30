import json
from urllib.parse import quote
from bs4 import BeautifulSoup
from companies import fetcher

class ConnectorError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status

def text(html):
    return BeautifulSoup(html or "", "lxml").get_text("\n", strip=True)

class BaseCareerConnector:
    complete = True  # fetch_jobs returns the whole listing, so absence means something

    def get(self, url):
        page = fetcher.fetch(url)
        if page.status != 200:
            raise ConnectorError(f"HTTP {page.status}: {url}", page.status)
        return page

    def get_json(self, url):
        try:
            return json.loads(self.get(url).text)
        except ValueError:
            raise ConnectorError(f"Invalid JSON: {url}", 200)

    def token(self, source):
        if not source.ats_identifier:
            raise ConnectorError("No ATS identifier on this source")
        return quote(source.ats_identifier, safe="%")

    def fetch_jobs(self, source):
        """Return every raw job, or raise. Never return a partial list silently."""
        raise NotImplementedError

    def parse_job(self, raw):
        raise NotImplementedError
