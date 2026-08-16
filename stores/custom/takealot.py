"""Takealot - public product-search JSON API used by the website itself."""
from __future__ import annotations

from urllib.parse import quote_plus

from core import http
from core.models import ProductResult, NO_MATCH
from engines.base import MAX_RESULTS

API = 'https://api.takealot.com/rest/v-1-13-0/searches/products?qsearch={q}&rows={rows}'


def search(session, query: str, store: dict) -> list[ProductResult]:
    name = store['name']
    url = API.format(q=quote_plus(query), rows=MAX_RESULTS)
    resp = http.get(session, url)
    resp.raise_for_status()
    data = resp.json()
    products = data.get('sections', {}).get('products', {}).get('results', [])
    if not products:
        return [ProductResult(store=name, status=NO_MATCH)]

    results = []
    for p in products[:MAX_RESULTS]:
        views = p.get('product_views', {})
        core_data = views.get('core', {})
        buybox = views.get('buybox_summary', {})
        prices = buybox.get('prices') or []
        price = float(prices[0]) if prices else None
        pretty = buybox.get('pretty_price') or ''
        slug = core_data.get('slug', '')
        plid = core_data.get('id')
        stock = views.get('stock_availability_summary', {}).get('status', '')
        promos = views.get('promotions_summary') or {}
        promo_text = ''
        if isinstance(promos, dict):
            names = [pr.get('display_name', '') for pr in promos.get('promotions', [])
                     if isinstance(pr, dict)]
            promo_text = ', '.join(n for n in names if n)
        details = promo_text
        if len(prices) > 1:
            details = (details + '; ' if details else '') + \
                f'variants from R{prices[0]:,.0f} to R{prices[-1]:,.0f}'
        results.append(ProductResult(
            store=name,
            title=core_data.get('title', ''),
            price=price,
            price_text=pretty,
            url=f'https://www.takealot.com/{slug}/PLID{plid}' if plid else '',
            availability=stock,
            details=details,
        ))
    return results
