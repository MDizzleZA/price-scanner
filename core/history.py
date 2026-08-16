"""Auto-append every search to history/searches.csv beside the exe."""
from __future__ import annotations

import csv
from datetime import datetime

from core.models import ProductResult
from core.paths import app_dir

HEADER = ['Timestamp', 'Query', 'Store', 'Product', 'Price (R)', 'Availability',
          'Details', 'Status', 'URL']


def log_search(query: str, results: list[ProductResult]) -> None:
    folder = app_dir() / 'history'
    folder.mkdir(exist_ok=True)
    path = folder / 'searches.csv'
    is_new = not path.exists()
    stamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with open(path, 'a', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        if is_new:
            writer.writerow(HEADER)
        for r in results:
            writer.writerow([
                stamp, query, r.store, r.title,
                r.price if r.price is not None else r.price_text,
                r.availability, r.details or r.note, r.status, r.url,
            ])
