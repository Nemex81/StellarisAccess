"""Text normalization and inline icon translation for Stellaris UI strings."""

from __future__ import annotations

import re

from .i18n import is_english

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
_COMPILED_ICON_RE = re.compile(r"\x13([A-Za-z0-9_.\-]+)(?:\|\d+)?\x13?")
_ICON_TOKEN_RE = re.compile(r"£([A-Za-z0-9_.\-]+)(?:\|\d+)?£")
_WHITESPACE_RE = re.compile(r"[ \t\r\n]+")
_SPACE_BEFORE_PUNCT_RE = re.compile(r"\s+([,.;:!?\)\]])")
_SPACE_AFTER_OPEN_RE = re.compile(r"([\(\[])\s+")


_INLINE_ICON_MAP_EN: dict[str, str] = {
    "energy": "Energy credits", "minerals": "Minerals", "food": "Food",
    "consumer_goods": "Consumer goods", "alloys": "Alloys", "influence": "Influence",
    "unity": "Unity", "physics": "Physics research", "physics_research": "Physics research",
    "society": "Society research", "society_research": "Society research",
    "engineering": "Engineering research", "engineering_research": "Engineering research",
    "pops": "Pops", "pop": "Pop", "time": "Time", "resource_time": "Time",
    "trade_value": "Trade value", "trade": "Trade", "amenities": "Amenities",
    "housing": "Housing", "crime": "Crime", "stability": "Stability",
    "habitability": "Habitability", "devastation": "Devastation",
    "volatile_motes": "Volatile motes", "exotic_gases": "Exotic gases",
    "rare_crystals": "Rare crystals", "sr_zro": "Zro", "sr_dark_matter": "Dark matter",
    "sr_living_metal": "Living metal", "nanites": "Nanites",
    "minor_artifacts": "Minor artifacts", "astral_threads": "Astral threads",
    "biomass": "Biomass", "fleet_size": "Fleet size", "fleet_template_size": "Fleet size",
    "navy_size": "Naval capacity", "naval_capacity": "Naval capacity",
    "military_power": "Military power", "ship_stats_hitpoints": "Hull",
    "ship_stats_armor": "Armor", "ship_stats_shield": "Shields",
    "ship_stats_evasion": "Evasion", "ship_stats_speed": "Speed", "ship_stats_damage": "Damage",
    "starbase": "Starbase", "starbase_capacity": "Starbase capacity",
    "empire_sprawl": "Empire sprawl", "empire_size": "Empire size",
    "diplomacy": "Diplomacy", "diplo_weight": "Diplomatic weight",
    "diplomacy_weight": "Diplomatic weight", "war_exhaustion": "War exhaustion",
    "edict_fund": "Edict fund", "army": "Army", "garrison": "Garrison",
    "envoy": "Envoy", "envoys": "Envoys", "leader": "Leader",
    "leader_skill": "Leader level", "trait_points": "Trait points", "intel": "Intel",
    "blocker": "Blocker", "building": "Building", "district": "District",
    "colony": "Colony", "zone": "Zone", "job": "Job",
    "planet_size": "Planet size", "planetsize": "Planet size",
    "sector_capital": "Sector capital", "empire_capital": "Empire capital",
    "capital": "Capital", "trigger_yes": "Yes", "trigger_no": "No",
    "yes": "Yes", "no": "No", "cost": "Cost", "upkeep": "Upkeep", "produces": "Produces",
    "mod_planet_stability_add": "Stability", "mod_planet_amenities_add": "Amenities",
    "mod_planet_housing_add": "Housing", "mod_planet_crime_add": "Crime",
}


def _translate_icon(match: re.Match[str]) -> str:
    token = match.group(1).strip()
    key = token.lower()
    icon_map = _INLINE_ICON_MAP_EN if is_english() else _INLINE_ICON_MAP
    if key in icon_map:
        return f" {icon_map[key]} "
    # Drop pure service prefixes so NVDA does not read raw technical markers.
    for prefix in ("trigger_", "ship_stats_", "job_", "mod_", "building_", "district_", "gfx_"):
        if key.startswith(prefix):
            rest = key[len(prefix) :]
            if rest in icon_map:
                return f" {icon_map[rest]} "
            return " "
    return " "


_DEDUP_EXCLUDED_LOW: frozenset[str] = frozenset({"sì", "no", "yes"})
_DEDUP_ICON_ALTS = "|".join(
    re.escape(v)
    for v in sorted(
        {
            v
            for v in (*_INLINE_ICON_MAP.values(), *_INLINE_ICON_MAP_EN.values())
            if len(v) >= 3 and v.lower() not in _DEDUP_EXCLUDED_LOW
        },
        key=len,
        reverse=True,
    )
)
_DUP_ICON_RE = re.compile(rf"(?<!\w)({_DEDUP_ICON_ALTS})(?:\s+\1)+(?!\w)", re.IGNORECASE)
_DUP_STAT_COLON_RE = re.compile(
    r"(?<!\w)(Scafo|Hull|Corazza|Armor|Scudi|Shields?):\s+\1:?(?!\w)",
    re.IGNORECASE,
)


def clean_stellaris_text(raw: str) -> str:
    """Strip Stellaris color tags and translate inline resource icons for NVDA."""
    if not raw:
        return ""
    cleaned = raw.replace("\x00", "")
    cleaned = _COLOR_HEX_RE.sub("", cleaned)
    cleaned = _COLOR_CODE_RE.sub("", cleaned)
    cleaned = _COMPILED_ICON_RE.sub(_translate_icon, cleaned)
    cleaned = _CTRL_BYTE_RE.sub("", cleaned)
    cleaned = _ICON_TOKEN_RE.sub(_translate_icon, cleaned)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned)
    cleaned = _SPACE_BEFORE_PUNCT_RE.sub(r"\1", cleaned)
    cleaned = _SPACE_AFTER_OPEN_RE.sub(r"\1", cleaned)
    cleaned = _DUP_ICON_RE.sub(r"\1", cleaned)
    cleaned = _DUP_STAT_COLON_RE.sub(r"\1:", cleaned)
    return cleaned.strip()
