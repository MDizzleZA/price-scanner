"""Remembers the user's store selection between runs (settings.json beside exe)."""
from __future__ import annotations

import json

from core.paths import app_dir

_PATH = app_dir() / 'settings.json'


def load() -> dict:
    try:
        with open(_PATH, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save(data: dict) -> None:
    try:
        with open(_PATH, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
    except OSError:
        pass
