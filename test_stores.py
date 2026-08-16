"""Maintenance CLI: test every enabled store adapter from the command line.

Usage: python test_stores.py "rtx 4060" [store_id ...]
"""
from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor

from app import run_store_search
from core.query import sanitize
from core.registry import load_stores


def main() -> None:
    query = sanitize(sys.argv[1] if len(sys.argv) > 1 else 'rtx 4060')
    only = set(sys.argv[2:])
    stores = [s for s in load_stores() if not only or s['id'] in only]
    print(f'Searching {len(stores)} stores for "{query}"...\n')

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(run_store_search, s, query): s for s in stores}
        for future, store in futures.items():
            results = future.result()
            first = results[0]
            print(f'== {store["name"]} ({store["id"]}): {len(results)} rows, '
                  f'status={first.status}')
            for r in results[:3]:
                note = f'  [{r.note}]' if r.note else ''
                print(f'   {r.display_price():>12}  {r.availability[:18]:<18} '
                      f'{r.title[:70]}{note}')
                if r.url:
                    print(f'                {r.url[:100]}')


if __name__ == '__main__':
    main()
