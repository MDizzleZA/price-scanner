"""Fallback engine for stores that block automated access or hide pricing.

Returns a single row with a clickable search URL so the staff member can
open the store's own search in a browser.
"""
from __future__ import annotations

from core.models import ProductResult, LINK_ONLY, LOGIN_REQUIRED
from core.query import simplify
from engines.base import build_url


def search(session, query: str, store: dict) -> list[ProductResult]:
    cfg = store['config']
    status = LOGIN_REQUIRED if cfg.get('login_required') else LINK_ONLY
    note = cfg.get('note') or (
        'Reseller login required for pricing' if status == LOGIN_REQUIRED
        else 'Site blocks automated access'
    )
    simple = simplify(query)  # long spec strings kill store search boxes
    return [ProductResult(
        store=store['name'],
        title=f'Open search for "{simple}" on site',
        url=build_url(cfg['search_url'], cfg['base_url'], simple),
        status=status,
        note=note,
        details=note,
    )]
