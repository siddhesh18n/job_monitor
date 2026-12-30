import re
from urllib.parse import urljoin, urlsplit
from bs4 import BeautifulSoup
from .ats_detector import detect
from .fetcher import fetch, FetchError
from .models import CareerSource, SourceDiscoveryLog

WORDS = re.compile(r"career|\bjobs?\b|join[- ]?(us|our)|work[- ]with[- ]us|open[- ](positions|roles)|opportunit|recruit|hiring", re.I)
PATHS = ("/careers", "/career", "/jobs", "/join-us", "/work-with-us", "/company/careers")
THRESHOLD = 70

def on_domain(url, domain):
    host = urlsplit(url).hostname or ""
    return host == domain or host.endswith("." + domain)

def try_fetch(url, notes):
    try:
        page = fetch(url)
    except FetchError as e:
        notes.append(str(e))
        return None
    if page.status != 200:
        notes.append(f"HTTP {page.status}: {url}")
        return None
    return page

def homepage_links(page):
    soup = BeautifulSoup(page.text, "lxml")
    for a in soup.find_all("a", href=True):
        url = urljoin(page.url, a["href"]).split("#")[0]
        if WORDS.search(f"{a.get_text(' ')} {a['href']}"):
            yield url, "footer" if a.find_parent("footer") else "homepage"

def sitemap_links(domain, notes):
    queue, seen = [f"https://{domain}/sitemap.xml", f"https://{domain}/sitemap_index.xml"], set()
    while queue and len(seen) < 5:
        url = queue.pop(0)
        seen.add(url)
        page = try_fetch(url, notes)
        if not page:
            continue
        soup = BeautifulSoup(page.text, "xml")
        for loc in soup.find_all("loc"):
            link = loc.get_text(strip=True)
            if loc.parent.name == "sitemap" and on_domain(link, domain):
                queue.append(link)
            elif WORDS.search(urlsplit(link).path):
                yield link, "sitemap"

def score(page, origin, domain):
    soup = BeautifulSoup(page.text, "lxml")
    heading = " ".join(t.get_text(" ") for t in soup.find_all(["title", "h1"]))
    links = " ".join(t.get("href") or t.get("src") or "" for t in soup.find_all(["a", "iframe", "script"]))
    ats, ident = detect(page.url, links)
    checks = [
        (origin in ("homepage", "footer"), 40, "linked from official homepage"),
        (origin == "footer", 10, "in footer"),
        (origin == "csv", 30, "supplied in CSV"),
        (bool(WORDS.search(heading)), 20, "careers title or heading"),
        (ats != "custom", 20, f"{ats} evidence"),
        (page.url.startswith("https://") and (on_domain(page.url, domain) or detect(page.url)[0] != "custom"), 10, "HTTPS, trusted host"),
        (bool(re.search(r'"@type"\s*:\s*"JobPosting"', page.text)), 20, "JobPosting data"),
    ]
    hits = [(points, why) for ok, points, why in checks if ok]
    relevant = bool(WORDS.search(heading)) or ats != "custom"
    return (min(sum(p for p, _ in hits), 100) if relevant else 0), [w for _, w in hits], ats, ident

def verify_company(company, page):
    soup = BeautifulSoup(page.text, "lxml")
    meta = soup.find("meta", property="og:site_name")
    identity = f"{soup.title.get_text() if soup.title else ''} {meta.get('content', '') if meta else ''}"
    squash = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
    name = re.sub(r"\b(pvt|private|ltd|limited|inc|llp|llc)\b\.?", "", company.name, flags=re.I)
    return page.url.startswith("https://") and on_domain(page.url, company.domain) \
        and bool(squash(name)) and squash(name) in squash(identity)

def discover(company):
    notes, candidates = [], {}
    home = try_fetch(f"https://{company.domain}/", notes)
    if home and not company.is_verified and verify_company(company, home):
        company.is_verified = True
        company.save(update_fields=["is_verified"])
    if company.careers_hint:
        candidates[company.careers_hint] = "csv"
    if home and on_domain(home.url, company.domain):
        for url, origin in homepage_links(home):
            if on_domain(url, company.domain) or detect(url)[0] != "custom":
                candidates[url] = origin
    if not candidates:
        for url, origin in sitemap_links(company.domain, notes):
            if on_domain(url, company.domain):
                candidates.setdefault(url, origin)
    if not candidates:
        candidates = {f"https://{company.domain}{p}": "common path" for p in PATHS}

    best = None
    for url, origin in list(candidates.items())[:10]:
        page = try_fetch(url, notes)
        if not page or not (on_domain(page.url, company.domain) or detect(page.url)[0] != "custom"):
            continue
        result = score(page, origin, company.domain)
        notes.append(f"{page.url} [{origin}] score {result[0]}: {', '.join(result[1])}")
        if result[0] and (not best or result[0] > best[1][0]):
            best = (page.url, result)

    source = None
    if best:
        url, (points, _, ats, ident) = best
        source, created = CareerSource.objects.get_or_create(company=company, url=url)
        source.ats_type, source.ats_identifier, source.confidence = ats, ident, points
        if created:  # never re-enable a source an admin has paused
            source.is_active = company.is_verified and points >= THRESHOLD
            source.interval_minutes = 180 if ats == "custom" else 60
        source.save()
    SourceDiscoveryLog.objects.create(company=company, source=source, details="\n".join(notes))
    return source
