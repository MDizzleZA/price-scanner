"""Portable path handling for both `python app.py` and the frozen exe.

Rules:
- app_dir(): folder the exe (or app.py) lives in - writable files (history,
  settings, an override stores.json) go here so the folder stays portable.
- resource_path(): read-only bundled files. In a PyInstaller onedir build
  these sit in the _internal dir (sys._MEIPASS).
"""
from __future__ import annotations

import sys
from pathlib import Path


def app_dir() -> Path:
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def resource_path(relative: str) -> Path:
    if getattr(sys, 'frozen', False):
        base = Path(getattr(sys, '_MEIPASS', app_dir()))
    else:
        base = app_dir()
    return base / relative


def stores_config_path() -> Path:
    """stores.json next to the exe wins (editable without rebuild),
    else the bundled copy."""
    override = app_dir() / 'stores.json'
    if override.exists():
        return override
    return resource_path('stores/stores.json')
