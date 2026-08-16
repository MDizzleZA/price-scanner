"""Loads stores.json and maps each store to its engine's search function."""
from __future__ import annotations

import importlib
import json

from core.paths import stores_config_path

ENGINES = {
    'shopify': 'engines.shopify',
    'woocommerce': 'engines.woocommerce',
    'magento': 'engines.magento',
    'html': 'engines.html_search',
    'link_only': 'engines.link_only',
}


def load_stores() -> list[dict]:
    """Returns enabled store dicts, each with a callable under 'search_fn'."""
    with open(stores_config_path(), encoding='utf-8') as f:
        data = json.load(f)
    stores = []
    for store in data['stores']:
        if not store.get('enabled', True):
            continue
        engine = store['engine']
        if engine == 'custom':
            module = importlib.import_module(f"stores.custom.{store['id']}")
        else:
            module = importlib.import_module(ENGINES[engine])
        store['search_fn'] = module.search
        stores.append(store)
    return stores
