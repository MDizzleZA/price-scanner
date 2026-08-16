"""Generic Shopify engine.

Uses the public predictive-search endpoint to find products, then the
per-product /products/<handle>.js endpoint for the real price - some stores
(e.g. credit retailers) put a monthly-installment figure in the suggest
payload, so the suggest price alone cannot be trusted.
"""
from __future__ import annotations

from urllib.parse import quote_plus, urlsplit

from core import http
from core.models import ProductResult, NO_MATCH
from engines.base import MAX_RESULTS, absolutize, parse_price


def _product_js(session, base: str, product_url: str) -> dict | None:
    handle = urlsplit(product_url).path.rstrip('/').rsplit('/', 1)[-1]
    if not handle:
        return None
    try:
        resp = http.get(session, f'{base}/products/{handle}.js', timeout=10)
        if resp.status_code == 200:
            return resp.json()
    except Exception:  # noqa: BLE001 - enrichment is best-effort
        pass
    return None


def search(session, query: str, store: dict) -> list[ProductResult]:
    base = store['config']['base_url']
    name = store['name']
    url = (
        f'{base}/search/suggest.json?q={quote_plus(query)}'
        f'&resources[type]=product&resources[limit]={MAX_RESULTS}'
    )
    resp = http.get(session, url)
    resp.raise_for_status()
    products = resp.json().get('resources', {}).get('results', {}).get('products', [])
    if not products:
        return [ProductResult(store=name, status=NO_MATCH)]

    results = []
    for p in products[:MAX_RESULTS]:
        product_url = absolutize(base, p.get('url', ''))
        price = parse_price(str(p.get('price') or ''))
        available = p.get('available')
        details = p.get('vendor') or ''
        detail = _product_js(session, base, product_url)
        if detail:
            variants = detail.get('variants') or []
            if variants:
                price = variants[0].get('price', 0) / 100 or price
                available = variants[0].get('available', available)
                if len(variants) > 1:
                    prices = sorted(v.get('price', 0) / 100 for v in variants)
                    details = (details + '; ' if details else '') + \
                        f'{len(variants)} variants R{prices[0]:,.0f}-R{prices[-1]:,.0f}'
        results.append(ProductResult(
            store=name,
            title=p.get('title', ''),
            price=price,
            url=product_url,
            availability='In stock' if available else (
                'Out of stock' if available is False else ''),
            details=details,
        ))
    return results
