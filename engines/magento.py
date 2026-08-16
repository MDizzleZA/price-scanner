"""Generic Magento 2 engine - parses /catalogsearch/result/?q= listing pages."""
from __future__ import annotations

from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from core import http
from core.models import ProductResult, NO_MATCH
from engines.base import MAX_RESULTS, absolutize, clean, parse_price


def search(session, query: str, store: dict) -> list[ProductResult]:
    base = store['config']['base_url']
    name = store['name']
    url = f'{base}/catalogsearch/result/?q={quote_plus(query)}'
    resp = http.get(session, url)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, 'lxml')
    items = soup.select('li.item.product.product-item, div.product-item-info')
    seen: set[str] = set()
    results = []
    for item in items:
        link = item.select_one('a.product-item-link')
        # scope to the price box so "SAVE R6000" badges aren't picked up
        price_el = (item.select_one('[data-price-type="finalPrice"] .price')
                    or item.select_one('.special-price .price')
                    or item.select_one('.price-box .price')
                    or item.select_one('.product-item-final-price')
                    or item.select_one('span.price'))
        if not link or not clean(link.get_text()) or not link.get('href'):
            continue
        href = absolutize(base, link.get('href'))
        if href in seen:
            continue
        seen.add(href)
        price = parse_price(price_el.get_text(' ') if price_el else '')
        results.append(ProductResult(
            store=name,
            title=clean(link.get_text()),
            price=price,
            price_text=clean(price_el.get_text(' '))
            if price_el and price is None else '',
            url=href,
        ))
        if len(results) >= MAX_RESULTS:
            break
    if not results:
        return [ProductResult(store=name, status=NO_MATCH)]
    return results
