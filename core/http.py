"""Shared HTTP session with realistic browser headers."""
from __future__ import annotations

import requests

DEFAULT_TIMEOUT = 15

HEADERS = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
        '(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36'
    ),
    'Accept': (
        'text/html,application/xhtml+xml,application/xml;q=0.9,'
        'image/avif,image/webp,*/*;q=0.8'
    ),
    'Accept-Language': 'en-ZA,en;q=0.9',
    'Cache-Control': 'no-cache',
}


def make_session(impersonate: bool = False):
    """A requests-compatible session. impersonate=True uses curl_cffi with
    Chrome TLS fingerprinting for Cloudflare-protected stores."""
    if impersonate:
        from curl_cffi import requests as curl_requests
        return curl_requests.Session(impersonate='chrome')
    session = requests.Session()
    session.headers.update(HEADERS)
    return session


def get(session: requests.Session, url: str, **kwargs) -> requests.Response:
    kwargs.setdefault('timeout', DEFAULT_TIMEOUT)
    return session.get(url, **kwargs)
