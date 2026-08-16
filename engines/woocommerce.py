"""Generic WooCommerce engine.

Tries the WooCommerce Store API (public JSON) first, then falls back to
parsing the ?s= search page with standard Woo markup.
"""
from __future__ import annotations

import html as html_lib
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from core import http
from core.models import ProductResult, NO_MATCH
from engines.base import MAX_RESULTS, absolutize, clean, parse_price


def _store_api(session, query: str, base: str, name: str) -> list[ProductResult] | None:
    url = f'{base}/wp-json/wc/store/v1/products?search={quote_plus(query)}&per_page={MAX_RESULTS}'
    resp = http.get(session, url)
    if resp.status_code != 200:
        return None
    try:
        items = resp.json()
    except ValueError:
        return None
    if not isinstance(items, list):
        return None
    results = []
    for p in items[:MAX_RESULTS]:
        prices = p.get('prices') or {}
        minor_unit = int(prices.get('currency_minor_unit', 2))
        raw = prices.get('price')
        price = float(raw) / (10 ** minor_unit) if raw not in (None, '') else None
        on_sale = p.get('on_sale')
        results.append(ProductResult(
            store=name,
            title=html_lib.unescape(clean(p.get('name', ''))),
            price=price,
            url=p.get('permalink', ''),
            availability='In stock' if p.get('is_in_stock') else 'Out of stock',
            details='On sale' if on_sale else '',
        ))
    return results


def _html_fallback(session, query: str, base: str, name: str) -> list[ProductResult]:
    url = f'{base}/?s={quote_plus(query)}&post_type=product'
    resp = http.get(session, url)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, 'lxml')
    items = soup.select('li.product')
    results = []
    for item in items[:MAX_RESULTS]:
        link = item.select_one('a.woocommerce-LoopProduct-link, a[href]')
        title_el = item.select_one('.woocommerce-loop-product__title, h2, h3')
        price_el = item.select_one('.price')
        if not link or not title_el:
            continue
        results.append(ProductResult(
            store=name,
            title=clean(title_el.get_text()),
            price=parse_price(price_el.get_text() if price_el else ''),
            price_text=clean(price_el.get_text()) if price_el else '',
            url=absolutize(base, link.get('href')),
        ))
    return results


def search(session, query: str, store: dict) -> list[ProductResult]:
    base = store['config']['base_url']
    name = store['name']
    results = _store_api(session, query, base, name)
    if results is None:
        results = _html_fallback(session, query, base, name)
    if not results:
        return [ProductResult(store=name, status=NO_MATCH)]
    return results
