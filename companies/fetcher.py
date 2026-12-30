"""SSRF-safe, robots-aware HTTP fetching."""
import ipaddress, os, socket, time
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser
import httpx
from django.core.cache import cache

AGENT = os.getenv("USER_AGENT", "JobMonitor/0.2")
MAX_BYTES = 20_000_000  # large job boards are several MB

class FetchError(Exception):
    pass

@dataclass
class Page:
    url: str
    status: int
    text: str

def public_ip(url):
    try:
        p = urlsplit(url)
        if p.scheme not in ("http", "https") or p.username or p.port not in (None, 80, 443):
            raise FetchError(f"URL not allowed: {url}")
        ips = [i[4][0] for i in socket.getaddrinfo(p.hostname, 443, type=socket.SOCK_STREAM)]
    except (OSError, ValueError, TypeError) as e:
        raise FetchError(f"Cannot resolve {url}: {e}")
    if not ips or not all(ipaddress.ip_address(ip).is_global for ip in ips):
        raise FetchError(f"Non-public address: {url}")
    return ips[0]

def _get(url):
    """One request, pinned to the checked IP so DNS cannot change underneath us."""
    ip, original = public_ip(url), httpx.URL(url)
    try:
        with httpx.Client(timeout=10, trust_env=False) as client:
            with client.stream(
                    "GET", original.copy_with(host=ip),
                    headers={"Host": original.netloc.decode(), "User-Agent": AGENT},
                    extensions={"sni_hostname": original.host}) as r:
                body = b""
                for chunk in r.iter_bytes():
                    body += chunk
                    if len(body) > MAX_BYTES:
                        raise FetchError(f"Response too large: {url}")
                return r.status_code, r.headers.get("location"), body.decode(r.encoding or "utf-8", "replace")
    except (httpx.HTTPError, LookupError) as e:
        raise FetchError(f"{url}: {e}")

def _follow(url, check_robots):
    for _ in range(6):
        if check_robots:
            p = urlsplit(url)
            if not robots(f"{p.scheme}://{p.netloc}").can_fetch(AGENT, url):
                raise FetchError(f"Blocked by robots.txt: {url}")
            while not cache.add(f"host:{p.hostname}", 1, timeout=1):
                time.sleep(0.2)
        status, location, text = _get(url)
        if status in (301, 302, 303, 307, 308) and location:
            url = urljoin(url, location)
            continue
        return Page(url, status, text)
    raise FetchError(f"Too many redirects: {url}")

@lru_cache(maxsize=256)
def robots(origin):
    page = _follow(origin + "/robots.txt", False)
    if page.status == 429 or page.status >= 500:
        raise FetchError(f"robots.txt unavailable: {origin}")
    parser = RobotFileParser()
    parser.parse(page.text.splitlines() if page.status == 200 else [])
    return parser

def fetch(url):
    return _follow(url, True)
