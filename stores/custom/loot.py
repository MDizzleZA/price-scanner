"""Loot.co.za - parses the __NEXT_DATA__ JSON embedded in the search page."""
from __future__ import annotations

import json
import re
from urllib.parse import quote_plus

from core import http
from core.models import ProductResult, NO_MATCH
from engines.base import MAX_RESULTS

NEXT_DATA_RE = re.compile(r'__NEXT_DATA__" type="application/json">(.*?)</script>',
                          re.S)


def _find_products(obj, depth: int = 0):
    if depth > 8 or not isinstance(obj, dict):
        return None
    for key, value in obj.items():
        if key == 'products' and isinstance(value, list) and value:
            return value
        found = _find_products(value, depth + 1)
        if found is not None:
            return found
    return None


def search(session, query: str, store: dict) -> list[ProductResult]:
    name = store['name']
    url = f'https://www.loot.co.za/search?cat=b&terms={quote_plus(query)}'
    resp = http.get(session, url, timeout=40)  # loot is slow
    resp.raise_for_status()
    match = NEXT_DATA_RE.search(resp.text)
    if not match:
        return [ProductResult(store=name, status=NO_MATCH,
                              note='Search data not found on page')]
    data = json.loads(match.group(1))
    products = _find_products(data.get('props', {}).get('pageProps', {})) or []
    if not products:
        return [ProductResult(store=name, status=NO_MATCH)]

    results = []
    for p in products[:MAX_RESULTS]:
        info = p.get('productInfo', p)
        code = info.get('code', '')
        slug = info.get('slug', '')
        results.append(ProductResult(
            store=name,
            title=info.get('fullTitle') or info.get('name', ''),
            price=info.get('price'),
            url=f'https://www.loot.co.za/product/{slug}/{code}' if code else '',
            availability=info.get('availabilityMessage')
            or info.get('availability', ''),
            details=info.get('subtitle', ''),
        ))
    return results
