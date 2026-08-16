"""Esquire Technologies - public product-search API used by their storefront."""
from __future__ import annotations

import re
from urllib.parse import quote_plus

from core import http
from core.models import ProductResult, NO_MATCH
from engines.base import MAX_RESULTS

API = 'https://api.esquire.co.za/api/v2/product/search?search={q}'


def _slugify(text: str) -> str:
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')


def search(session, query: str, store: dict) -> list[ProductResult]:
    name = store['name']
    resp = http.get(session, API.format(q=quote_plus(query)))
    resp.raise_for_status()
    products = resp.json().get('products', [])
    if not products:
        return [ProductResult(store=name, status=NO_MATCH)]

    results = []
    for p in products[:MAX_RESULTS]:
        price = p.get('special_Price') or p.get('discountPrice') or p.get('price')
        stock = p.get('stockQty')
        details = ' | '.join(filter(None, [p.get('productCode', ''),
                                           p.get('groupName', '')]))
        prod_id = p.get('prodID')
        title = p.get('productName', '')
        results.append(ProductResult(
            store=name,
            title=title,
            price=round(price, 2) if isinstance(price, float) else price,
            url=f'https://www.esquire.co.za/{_slugify(title)}/{prod_id}'
            if prod_id else '',
            availability=f'{stock} in stock' if stock else 'Out of stock',
            details=details,
        ))
    return results
