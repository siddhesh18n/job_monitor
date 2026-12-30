import csv
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from .models import Company, normalize_domain

def import_csv(path):
    added, skipped = 0, []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for line, row in enumerate(csv.DictReader(f), 2):
            row = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
            try:
                name, hint = row.get("name", ""), row.get("careers_url", "")
                if not name:
                    raise ValidationError("name is missing")
                if hint:
                    URLValidator(schemes=["http", "https"])(hint)
                domain = normalize_domain(row.get("website", ""))
            except (ValidationError, ValueError) as e:
                skipped.append(f"line {line}: {e}")
                continue
            _, created = Company.objects.get_or_create(domain=domain, defaults=dict(
                name=name, country=row.get("country", ""), industry=row.get("industry", ""),
                careers_hint=hint, discovered_from=f"CSV: {path}"[:500]))
            added += created
            if not created:
                skipped.append(f"line {line}: duplicate {domain}")
    return added, skipped
