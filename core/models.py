"""Data model shared by every store adapter."""
from __future__ import annotations

from dataclasses import dataclass

# Result status values
OK = 'ok'                  # normal hit with a price
NO_MATCH = 'no_match'      # store searched, nothing found
ERROR = 'error'            # request/parse failed
LINK_ONLY = 'link_only'    # store blocks scraping - row carries a search URL
LOGIN_REQUIRED = 'login_required'  # reseller pricing behind a login


@dataclass
class ProductResult:
    store: str
    title: str = ''
    price: float | None = None
    price_text: str = ''
    url: str = ''
    availability: str = ''
    details: str = ''
    status: str = OK
    note: str = ''

    def display_price(self) -> str:
        if self.price_text:
            return self.price_text
        if self.price is not None:
            return f'R{self.price:,.2f}'
        return ''
