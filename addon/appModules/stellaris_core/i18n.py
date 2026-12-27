"""AST-pure bilingual localization engine (Italian / English) for StellarisAccess."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from .locales import CATALOG_EN, CATALOG_IT

_SUPPORTED_ACTIVE_LANGS = ("it", "en")
# Default to Italian outside NVDA so all historical tests stay deterministic and green.
_current_lang: str = "it"


def _normalize_active(lang: str | None) -> str:
    raw = str(lang or "").strip().lower().replace("-", "_")
    if raw == "it" or raw.startswith("it_"):
        return "it"
    if raw == "en" or raw.startswith("en_"):
        return "en"
    return "en"


def get_language() -> str:
    """Return the active add-on output language ('it' or 'en')."""
    return _current_lang


def set_language(lang: str | None) -> str:
    """Set the active add-on output language ('it' or 'en', fallback 'en')."""
    global _current_lang
    resolved = _normalize_active(lang)
    _current_lang = resolved
    return resolved


@contextmanager
def use_language(lang: str) -> Iterator[str]:
    """Temporarily switch active language and always restore the previous value."""
    prev = _current_lang
    try:
        yield set_language(lang)
    finally:
        set_language(prev)


def _safe_format(template: str, kwargs: dict[str, object]) -> str:
    if not kwargs:
        return template
    try:
        return template.format(**kwargs)
    except (KeyError, IndexError, ValueError):
        return template


def t(key: str, *, lang: str | None = None, **kwargs: object) -> str:
    """Translate a catalog key with fail-operational fallback (active -> en -> it -> key)."""
    active = _normalize_active(lang) if lang is not None else _current_lang
    primary = CATALOG_IT if active == "it" else CATALOG_EN
    secondary = CATALOG_EN if active == "it" else CATALOG_IT
    template = primary.get(key)
    if template is None:
        template = secondary.get(key)
    if template is None:
        template = key
    return _safe_format(template, kwargs)


def tr(it_text: str, en_text: str, *, lang: str | None = None, **kwargs: object) -> str:
    """Select an inline Italian or English string according to active add-on language."""
    active = _normalize_active(lang) if lang is not None else _current_lang
    template = it_text if active == "it" else en_text
    if not template:
        template = en_text or it_text
    return _safe_format(template, kwargs)


def is_english(lang: str | None = None) -> bool:
    """Return True when the effective add-on language is English."""
    active = _normalize_active(lang) if lang is not None else _current_lang
    return active == "en"


__all__ = [
    "CATALOG_EN",
    "CATALOG_IT",
    "get_language",
    "is_english",
    "set_language",
    "t",
    "tr",
    "use_language",
]
