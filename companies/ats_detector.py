import re

PATTERNS = {
    "greenhouse": r"(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/(?:embed/job_board(?:/js)?\?for=)?(?!embed)([\w-]+)",
    "lever": r"jobs(?:\.eu)?\.lever\.co/([\w.-]+)",
    "ashby": r"jobs\.ashbyhq\.com/([\w.%-]+)",
    "workday": r"([\w-]+\.wd\d+\.myworkdayjobs\.com/(?:[a-z]{2}-[A-Z]{2}/)?[\w-]+)",
}

def detect(url, html=""):
    """Return (ats_type, identifier). The URL wins over page contents."""
    for text in (url, html):
        for ats, pattern in PATTERNS.items():
            match = re.search(r"(?://|^)" + pattern, text)
            if match:
                return ats, match.group(1)
    return "custom", ""
