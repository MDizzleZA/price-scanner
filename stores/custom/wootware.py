"""Wootware - queries their public Algolia search index directly.

The app id / search-only key are the ones embedded in wootware.co.za's own
frontend bundle; they are public search credentials by design.
"""
from __future__ import annotations

from core.models import ProductResult, NO_MATCH
from engines.base import MAX_RESULTS

ALGOLIA_URL = 'https://ZWADJY9VJG-dsn.algolia.net/1/indexes/production_products_index/query'
ALGOLIA_HEADERS = {
    'X-Algolia-Application-Id': 'ZWADJY9VJG',
    'X-Algolia-API-Key': '5336148ad5ab645a9a76da689315dabd',
}


def search(session, query: str, store: dict) -> list[ProductResult]:
    name = store['name']
    resp = session.post(ALGOLIA_URL, headers=ALGOLIA_HEADERS,
                        json={'query': query, 'hitsPerPage': MAX_RESULTS},
                        timeout=15)
    resp.raise_for_status()
    hits = resp.json().get('hits', [])
    if not hits:
        return [ProductResult(store=name, status=NO_MATCH)]

    results = []
    for h in hits[:MAX_RESULTS]:
        details = []
        if h.get('IsOnPromotion'):
            details.append('On promotion')
        specs = (h.get('ShortDescription') or '').split(',')
        if specs:
            details.append(specs[0].strip()[:60])
        results.append(ProductResult(
            store=name,
            title=h.get('Name', ''),
            price=h.get('CurrentPrice'),
            url=h.get('Url', ''),
            availability=h.get('Availability', ''),
            details='; '.join(d for d in details if d),
        ))
    return results
