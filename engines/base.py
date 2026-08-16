"""Helpers shared by all engines."""
from __future__ import annotations

import re
from urllib.parse import quote_plus, urljoin

# Thousands may be comma- or space-separated; cents may ride in a separate
# element ("R 39,999" + "00"), so the number pattern must not swallow spaces.
PRICE_RE = re.compile(r'(?:R|ZAR)?\s*(\d{1,3}(?:[,\s]\d{3})*(?:\.\d{1,2})?)')

MAX_RESULTS = 8  # cap per store so the table stays readable


def parse_price(text: str) -> float | None:
    """Extract a numeric rand value from strings like 'R 12,345.00'."""
    if not text:
        return None
    match = PRICE_RE.search(text.replace('\xa0', ' '))
    if not match:
        return None
    cleaned = re.sub(r'[,\s]', '', match.group(1))
    try:
        value = float(cleaned)
    except ValueError:
        return None
    return value if value > 0 else None


def build_url(template: str, base_url: str, query: str) -> str:
    return urljoin(base_url, template.format(q=quote_plus(query)))


def absolutize(base_url: str, href: str) -> str:
    return urljoin(base_url, href or '')


def clean(text: str | None) -> str:
    return re.sub(r'\s+', ' ', text or '').strip()
