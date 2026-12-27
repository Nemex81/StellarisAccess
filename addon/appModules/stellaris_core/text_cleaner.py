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
    "resource_time": "Tempo",
    "trade_value": "Valore commerciale",
    "trade": "Commercio",
    "amenities": "Servizi",
    "housing": "Alloggi",
    "crime": "Criminalità",
    "stability": "Stabilità",
    "habitability": "Abitabilità",
    "devastation": "Devastazione",
    "volatile_motes": "Particelle volatili",
    "exotic_gases": "Gas esotici",
    "rare_crystals": "Cristalli rari",
    "sr_zro": "Zro",
    "sr_dark_matter": "Materia oscura",
    "sr_living_metal": "Metallo vivente",
    "nanites": "Naniti",
    "minor_artifacts": "Manufatti minori",
    "astral_threads": "Fili astrali",
    "biomass": "Biomassa",
    "fleet_size": "Dimensione flotta",
    "fleet_template_size": "Dimensione flotta",
    "navy_size": "Capacità navale",
    "naval_capacity": "Capacità navale",
    "military_power": "Potenza militare",
    "ship_stats_hitpoints": "Scafo",
    "ship_stats_armor": "Corazza",
    "ship_stats_shield": "Scudi",
    "ship_stats_evasion": "Evasione",
    "ship_stats_speed": "Velocità",
    "ship_stats_damage": "Danno",
    "starbase": "Base stellare",
    "starbase_capacity": "Capacità basi stellari",
    "empire_sprawl": "Estensione impero",
    "empire_size": "Dimensione impero",
    "diplomacy": "Diplomazia",
    "diplo_weight": "Peso diplomatico",
    "diplomacy_weight": "Peso diplomatico",
    "war_exhaustion": "Logoramento bellico",
    "edict_fund": "Fondo editti",
    "army": "Esercito",
    "garrison": "Guarnigione",
    "envoy": "Inviato",
    "envoys": "Inviati",
    "leader": "Leader",
    "leader_skill": "Livello leader",
    "trait_points": "Punti tratto",
    "intel": "Informazioni",
    "blocker": "Ostacolo",
    "building": "Edificio",
    "district": "Distretto",
    "colony": "Colonia",
    "zone": "Zona",
    "job": "Lavoro",
    "planet_size": "Dimensione pianeta",
    "planetsize": "Dimensione pianeta",
    "sector_capital": "Capitale di settore",
    "empire_capital": "Capitale imperiale",
    "capital": "Capitale",
    "trigger_yes": "Sì",
    "trigger_no": "No",
    "yes": "Sì",
    "no": "No",
    "cost": "Costo",
    "upkeep": "Mantenimento",
    "produces": "Produzione",
    "mod_planet_stability_add": "Stabilità",
    "mod_planet_amenities_add": "Servizi",
    "mod_planet_housing_add": "Alloggi",
    "mod_planet_crime_add": "Criminalità",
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
    # Drop pure service prefixes so NVDA does not read raw technical English markers.
    for prefix in ("trigger_", "ship_stats_", "job_", "mod_", "building_", "district_", "gfx_"):
        if key.startswith(prefix):
            rest = key[len(prefix) :]
            if rest in _INLINE_ICON_MAP:
                return f" {_INLINE_ICON_MAP[rest]} "
            return " "
    return " "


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
