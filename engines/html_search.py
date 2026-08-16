"""Config-driven HTML engine for stores on custom platforms.

stores.json config keys:
  base_url        e.g. "https://www.example.co.za"
  search_url      template with {q}, e.g. "/search?query={q}"
  sel_item        CSS selector for one result card
  sel_title       selector inside the card for the product name
  sel_price       selector inside the card for the price
  sel_url         selector for the product link (defaults to first <a>)
  sel_availability optional stock indicator
  sel_details     optional promo/spec snippet
"""
from __future__ import annotations

from bs4 import BeautifulSoup

from core import http
from core.models import ProductResult, NO_MATCH
from engines.base import MAX_RESULTS, absolutize, build_url, clean, parse_price


def _text(card, selector: str | None) -> str:
    if not selector:
        return ''
    el = card.select_one(selector)
    return clean(el.get_text(' ')) if el else ''


def search(session, query: str, store: dict) -> list[ProductResult]:
    cfg = store['config']
    base = cfg['base_url']
    name = store['name']
    url = build_url(cfg['search_url'], base, query)
    resp = http.get(session, url)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, 'lxml')
    cards = soup.select(cfg['sel_item'])
    results = []
    for card in cards[:MAX_RESULTS * 2]:
        title = _text(card, cfg.get('sel_title'))
        price_text = _text(card, cfg.get('sel_price'))
        link_el = card.select_one(cfg['sel_url']) if cfg.get('sel_url') else card.find('a')
        if not title or not link_el:
            continue
        price = parse_price(price_text)
        results.append(ProductResult(
            store=name,
            title=title,
            price=price,
            price_text='' if price is not None else price_text,
            url=absolutize(base, link_el.get('href')),
            availability=_text(card, cfg.get('sel_availability')),
            details=_text(card, cfg.get('sel_details')),
        ))
        if len(results) >= MAX_RESULTS:
            break
    if not results:
        return [ProductResult(store=name, status=NO_MATCH)]
    return results
