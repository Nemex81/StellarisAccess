"""Text normalization and inline icon translation for Stellaris UI strings."""

from __future__ import annotations

import re

# Inline resource and icon tokens (£token£) translated into readable Italian.
_INLINE_ICON_MAP: dict[str, str] = {
    "energy": "Crediti energetici",
    "minerals": "Minerali",
    "food": "Cibo",
    "consumer_goods": "Beni di consumo",
    "alloys": "Leghe",
    "influence": "Influenza",
    "unity": "Unità",
    "physics": "Ricerca fisica",
    "physics_research": "Ricerca fisica",
    "society": "Ricerca sociologica",
    "society_research": "Ricerca sociologica",
    "engineering": "Ricerca ingegneristica",
    "engineering_research": "Ricerca ingegneristica",
    "pops": "Popolazione",
    "pop": "Popolazione",
    "time": "Tempo",
    "trade_value": "Valore commerciale",
    "trade": "Commercio",
    "amenities": "Servizi",
    "housing": "Alloggi",
    "crime": "Criminalità",
    "stability": "Stabilità",
    "volatile_motes": "Particelle volatili",
    "exotic_gases": "Gas esotici",
    "rare_crystals": "Cristalli rari",
    "sr_zro": "Zro",
    "sr_dark_matter": "Materia oscura",
    "sr_living_metal": "Metallo vivente",
    "nanites": "Naniti",
    "minor_artifacts": "Manufatti minori",
    "astral_threads": "Fili astrali",
    "fleet_size": "Dimensione flotta",
    "navy_size": "Capacità navale",
    "starbase": "Base stellare",
    "empire_sprawl": "Estensione impero",
    "empire_size": "Dimensione impero",
    "diplomacy": "Diplomazia",
    "diplo_weight": "Peso diplomatico",
    "cost": "Costo",
    "upkeep": "Mantenimento",
    "produces": "Produzione",
}

_COLOR_HEX_RE = re.compile(r"(?:§|\x11)#[0-9A-Fa-f]{6}")
_COLOR_CODE_RE = re.compile(r"(?:§|\x11)[A-Za-z!]")
_CTRL_BYTE_RE = re.compile(r"[\x01-\x08\x0b\x0c\x0e-\x1f]")
_ICON_TOKEN_RE = re.compile(r"£([A-Za-z0-9_.\-]+)£")
_WHITESPACE_RE = re.compile(r"[ \t\r\n]+")
_SPACE_BEFORE_PUNCT_RE = re.compile(r"\s+([,.;:!?\)\]])")
_SPACE_AFTER_OPEN_RE = re.compile(r"([\(\[])\s+")


def _translate_icon(match: re.Match[str]) -> str:
    token = match.group(1).strip()
    key = token.lower()
    if key in _INLINE_ICON_MAP:
        return f" {_INLINE_ICON_MAP[key]} "
    # Readable fallback for unknown inline sprite tokens.
    return f" {token.replace('_', ' ')} "


def clean_stellaris_text(raw: str) -> str:
    """Strip Stellaris color tags and translate inline resource icons for NVDA."""
    if not raw:
        return ""
    cleaned = raw.replace("\x00", "")
    cleaned = _COLOR_HEX_RE.sub("", cleaned)
    cleaned = _COLOR_CODE_RE.sub("", cleaned)
    cleaned = _CTRL_BYTE_RE.sub("", cleaned)
    cleaned = _ICON_TOKEN_RE.sub(_translate_icon, cleaned)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned)
    cleaned = _SPACE_BEFORE_PUNCT_RE.sub(r"\1", cleaned)
    cleaned = _SPACE_AFTER_OPEN_RE.sub(r"\1", cleaned)
    return cleaned.strip()
