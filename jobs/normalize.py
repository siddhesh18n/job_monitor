import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING = re.compile(r"^(utm_.*|gh_src|lever-source.*|lever-origin|source|src|ref|fbclid|gclid)$", re.I)

def canonical_url(url):
    p = urlsplit(url)
    query = urlencode(sorted((k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if not TRACKING.match(k)))
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/"), query, ""))

def words(value):
    return " ".join(re.findall(r"[a-z0-9+#]+", (value or "").lower()))

def experience(text):
    """Only an explicit 'N-M years ... experience' range; otherwise unknown."""
    m = re.search(r"\b(\d{1,2})\s*(?:-|–|to)\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)\b[^.\n]{0,40}?experience", text or "", re.I)
    if m and int(m[1]) <= int(m[2]):
        return float(m[1]), float(m[2])
    return None, None
