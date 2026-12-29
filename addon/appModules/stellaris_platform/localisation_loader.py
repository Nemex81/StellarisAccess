"""Read-only lazy localization resolver for Stellaris names, classes, and HUD alerts."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
from typing import Callable, Iterable

try:
    from ..stellaris_core import i18n as _i18n
    from ..stellaris_core.text_cleaner import clean_stellaris_text
except ImportError:
    from stellaris_core import i18n as _i18n
    from stellaris_core.text_cleaner import clean_stellaris_text

STELLARIS_APP_ID = "281990"
DEFAULT_VANILLA_EN_DIR = Path(
    r"C:\Program Files (x86)\Steam\steamapps\common\Stellaris\localisation\english"
)
_SETTINGS_LANG_RE = re.compile(r'(?m)^\s*language\s*=\s*"([^"]+)"')

_RELEVANT_PREFIXES = (
    "NAME_", "pc_", "sc_", "SPEC_", "MACHINE", "PRESCRIPTED_",
    "PLANET_NAME_", "SUBPLANET_NAME_", "STAR_NAME_",
    "HUMAN", "PREFIX_NAME_", "shipclass_",
    "alert_", "ALERT_", "MESSAGE_", "message_",
    "r_", "relic_", "astral_action_", "specimen_",
    "FLEET_NAME_", "SHIP_NAME_", "EMPIRE_NAME_", "ORDINAL_",
    "NOTIFICATION_", "SHIP_", "CONSTRUCTION_", "ACTION_", "DIPLO_",
    "building_", "district_", "tech_", "edicts_", "policy_",
    "tradition_", "tr_", "ap_", "decision_", "ethic_", "civic_", "leader_trait_", "trait_",
)
_RELEVANT_SUFFIXES = (".title", "_title", "_instant", "_TITLE", "_MESSAGE", "_desc", "_DESC")
_WS_RE = re.compile(r"\s+")
_VAR_PATTERN = re.compile(r"\$([A-Za-z0-9_.\-]+)(?:\|[^$]*)?\$")
_VDF_PATH_RE = re.compile(r'"path"\s+"([^"]+)"')
_KNOWN_KEY_PREFIXES = ("NAME_", "pc_", "sc_", "r_", "relic_", "astral_action_", "specimen_", "tr_", "ethic_", "civic_", "leader_trait_", "trait_", "building_")
_FLEET_FALLBACK_RE = re.compile(r"^[A-Z0-9]+_(?:SHIP|FLEET)_")
_TEMPLATE_DEFAULTS = {
    "PLANET_NAME_FORMAT": "<PARENT> <NUMERAL>",
    "SUBPLANET_NAME_FORMAT": "<PARENT><NUMERAL>",
    "STAR_NAME_1_OF_1": "<NAME>",
    "PREFIX_NAME_FORMAT": "<PREFIX> <NAME>",
}

_STAR_CLASS_FALLBACK_IT: dict[str, str] = {
    "sc_b": "Stella di classe B",
    "sc_a": "Stella di classe A",
    "sc_f": "Stella di classe F",
    "sc_g": "Stella di classe G",
    "sc_k": "Stella di classe K",
    "sc_m": "Stella di classe M",
    "sc_m_giant": "Gigante rossa di classe M",
    "sc_t": "Nana bruna",
    "sc_black_hole": "Buco nero",
    "sc_neutron_star": "Stella di neutroni",
    "sc_pulsar": "Pulsar",
    "sc_binary_1": "Sistema binario",
    "sc_binary_2": "Sistema binario",
    "sc_binary_3": "Sistema binario",
    "sc_binary_4": "Sistema binario",
    "sc_binary_5": "Sistema binario",
    "sc_binary_6": "Sistema binario",
    "sc_binary_7": "Sistema binario",
    "sc_binary_8": "Sistema binario",
    "sc_binary_9": "Sistema binario",
    "sc_binary_10": "Sistema binario",
    "sc_trinary_1": "Sistema trinario",
    "sc_trinary_2": "Sistema trinario",
    "sc_trinary_3": "Sistema trinario",
    "sc_trinary_4": "Sistema trinario",
}

_PLANET_CLASS_FALLBACK_IT: dict[str, str] = {
    "pc_desert": "Pianeta desertico",
    "pc_arid": "Pianeta arido",
    "pc_savannah": "Pianeta savana",
    "pc_ocean": "Pianeta oceanico",
    "pc_continental": "Pianeta continentale",
    "pc_tropical": "Pianeta tropicale",
    "pc_tundra": "Pianeta tundra",
    "pc_arctic": "Pianeta artico",
    "pc_alpine": "Pianeta alpino",
    "pc_gaia": "Mondo Gaia",
    "pc_nuked": "Mondo tomba",
    "pc_relic": "Mondo reliquia",
    "pc_relic_world": "Mondo reliquia",
    "pc_city": "Ecumenopoli",
    "pc_hive": "Mondo alveare",
    "pc_machine": "Mondo macchina",
    "pc_ringworld_habitable": "Mondo ad anello",
    "pc_habitat": "Habitat",
    "pc_gas_giant": "Gigante gassoso",
    "pc_asteroid": "Asteroide",
    "pc_ice_asteroid": "Asteroide di ghiaccio",
    "pc_rare_crystal_asteroid": "Asteroide cristallino",
    "pc_molten": "Pianeta fuso",
    "pc_barren": "Pianeta sterile",
    "pc_barren_cold": "Pianeta sterile freddo",
    "pc_toxic": "Pianeta tossico",
    "pc_frozen": "Pianeta ghiacciato",
    "pc_shrouded": "Pianeta avvolto nel Sudario",
    "pc_broken": "Pianeta distrutto",
    "pc_shattered": "Pianeta frantumato",
    "pc_b_star": "Stella di classe B",
    "pc_a_star": "Stella di classe A",
    "pc_f_star": "Stella di classe F",
    "pc_g_star": "Stella di classe G",
    "pc_k_star": "Stella di classe K",
    "pc_m_star": "Stella di classe M",
    "pc_m_giant_star": "Gigante rossa",
    "pc_t_star": "Nana bruna",
    "pc_black_hole": "Buco nero",
    "pc_neutron_star": "Stella di neutroni",
    "pc_pulsar": "Pulsar",
}

_ALERT_FALLBACK_IT: dict[str, str] = {
    "no_research": "Nessuna ricerca attiva",
    "building_upgrade": "Edifici potenziabili",
    "unemployed_pops": "Popolazione disoccupata",
    "low_housing": "Alloggi insufficienti",
    "low_amenities": "Servizi insufficienti",
    "low_stability": "Stabilità bassa",
    "high_crime": "Criminalità elevata",
    "resource_shortage": "Carenza di risorse",
    "resource_deficit": "Deficit di risorse",
    "idle_scientist": "Scienziato inattivo",
    "idle_ship": "Nave inattiva",
    "new_tradition": "Nuova tradizione disponibile",
    "new_ascension_perk": "Nuovo beneficio di ascensione disponibile",
    "new_agenda": "Agenda del Consiglio pronta",
    "council_agenda_ready": "Agenda del Consiglio pronta",
    "election": "Elezione in corso",
    "war": "Guerra attiva",
    "incoming_diplomacy": "Proposta diplomatica in arrivo",
    "colony_ship_ready": "Nave coloniale pronta",
    "starbase_capacity": "Capacità basi stellari superata",
    "naval_capacity": "Capacità navale superata",
    "leader_available": "Leader disponibile",
    "unassigned_leader": "Leader non assegnato",
    "edict_available": "Editto disponibile",
    "situation_log": "Nuova voce nel Rapporto Situazioni",
    "anomaly": "Anomalia scoperta",
    "archaeology": "Sito archeologico disponibile",
    "astral_rift": "Fenditura astrale disponibile",
}

_MESSAGE_FALLBACK_IT: dict[str, str] = {
    "MESSAGE_SURVEY_COMPLETE": "Rilevamento completato",
    "MESSAGE_ANOMALY_FOUND": "Anomalia scoperta",
    "MESSAGE_CONSTRUCTION_COMPLETE": "Costruzione completata",
    "MESSAGE_TECH_RESEARCHED": "Tecnologia ricercata",
    "MESSAGE_FLEET_ARRIVED": "Flotta arrivata a destinazione",
    "MESSAGE_COLONY_FOUNDED": "Nuova colonia fondata",
    "MESSAGE_LEADER_LEVEL_UP": "Leader salito di livello",
    "MESSAGE_LEADER_DIED": "Un leader è scomparso",
    "MESSAGE_WAR_DECLARED": "Guerra dichiarata",
    "MESSAGE_PEACE_OFFERED": "Offerta di pace ricevuta",
    "MESSAGE_FIRST_CONTACT": "Primo contatto avviato",
    "MESSAGE_NEW_TRADITION": "Tradizione disponibile",
}


_STAR_CLASS_FALLBACK_EN: dict[str, str] = {
    "sc_b": "Class B star", "sc_a": "Class A star", "sc_f": "Class F star",
    "sc_g": "Class G star", "sc_k": "Class K star", "sc_m": "Class M star",
    "sc_m_giant": "Class M red giant", "sc_t": "Brown dwarf",
    "sc_black_hole": "Black hole", "sc_neutron_star": "Neutron star", "sc_pulsar": "Pulsar",
    **{f"sc_binary_{i}": "Binary system" for i in range(1, 11)},
    **{f"sc_trinary_{i}": "Trinary system" for i in range(1, 5)},
}
_PLANET_CLASS_FALLBACK_EN: dict[str, str] = {
    "pc_desert": "Desert world", "pc_arid": "Arid world", "pc_savannah": "Savannah world",
    "pc_ocean": "Ocean world", "pc_continental": "Continental world", "pc_tropical": "Tropical world",
    "pc_tundra": "Tundra world", "pc_arctic": "Arctic world", "pc_alpine": "Alpine world",
    "pc_gaia": "Gaia world", "pc_nuked": "Tomb world", "pc_relic": "Relic world", "pc_relic_world": "Relic world",
    "pc_city": "Ecumenopolis", "pc_hive": "Hive world", "pc_machine": "Machine world",
    "pc_ringworld_habitable": "Ring world", "pc_habitat": "Habitat", "pc_gas_giant": "Gas giant",
    "pc_asteroid": "Asteroid", "pc_ice_asteroid": "Ice asteroid", "pc_rare_crystal_asteroid": "Crystal asteroid",
    "pc_molten": "Molten world", "pc_barren": "Barren world", "pc_barren_cold": "Cold barren world",
    "pc_toxic": "Toxic world", "pc_frozen": "Frozen world", "pc_shrouded": "Shrouded world",
    "pc_broken": "Broken world", "pc_shattered": "Shattered world",
    "pc_b_star": "Class B star", "pc_a_star": "Class A star", "pc_f_star": "Class F star",
    "pc_g_star": "Class G star", "pc_k_star": "Class K star", "pc_m_star": "Class M star",
    "pc_m_giant_star": "Red giant", "pc_t_star": "Brown dwarf",
    "pc_black_hole": "Black hole", "pc_neutron_star": "Neutron star", "pc_pulsar": "Pulsar",
}
_ALERT_FALLBACK_EN: dict[str, str] = {
    "no_research": "No active research", "building_upgrade": "Upgradable buildings",
    "unemployed_pops": "Unemployed pops", "low_housing": "Low housing",
    "low_amenities": "Low amenities", "low_stability": "Low stability",
    "high_crime": "High crime", "resource_shortage": "Resource shortage",
    "resource_deficit": "Resource deficit", "idle_scientist": "Idle scientist",
    "idle_ship": "Idle ship", "new_tradition": "New tradition available",
    "new_ascension_perk": "New ascension perk available",
    "new_agenda": "Council agenda ready", "council_agenda_ready": "Council agenda ready",
    "election": "Election in progress", "war": "Active war",
    "incoming_diplomacy": "Incoming diplomatic offer", "colony_ship_ready": "Colony ship ready",
    "starbase_capacity": "Starbase capacity exceeded", "naval_capacity": "Naval capacity exceeded",
    "leader_available": "Leader available", "unassigned_leader": "Unassigned leader",
    "edict_available": "Edict available", "situation_log": "New Situation Log entry",
    "anomaly": "Anomaly discovered", "archaeology": "Archaeological site available",
    "astral_rift": "Astral rift available",
}
_MESSAGE_FALLBACK_EN: dict[str, str] = {
    "MESSAGE_SURVEY_COMPLETE": "Survey complete", "MESSAGE_ANOMALY_FOUND": "Anomaly discovered",
    "MESSAGE_CONSTRUCTION_COMPLETE": "Construction complete", "MESSAGE_TECH_RESEARCHED": "Technology researched",
    "MESSAGE_FLEET_ARRIVED": "Fleet arrived", "MESSAGE_COLONY_FOUNDED": "New colony founded",
    "MESSAGE_LEADER_LEVEL_UP": "Leader leveled up", "MESSAGE_LEADER_DIED": "A leader has died",
    "MESSAGE_WAR_DECLARED": "War declared", "MESSAGE_PEACE_OFFERED": "Peace offer received",
    "MESSAGE_FIRST_CONTACT": "First contact initiated", "MESSAGE_NEW_TRADITION": "Tradition available",
}


def _iter_stellaris_user_dirs() -> list[Path]:
    """Return candidate Paradox user data directories (Documents/Documenti under USERPROFILE/OneDrive)."""
    user_dirs: list[Path] = []
    seen: set[str] = set()
    for env_name in ("USERPROFILE", "OneDrive"):
        base = os.environ.get(env_name, "")
        if not base:
            continue
        for rel in (
            r"Documents\Paradox Interactive\Stellaris",
            r"Documenti\Paradox Interactive\Stellaris",
        ):
            cand = Path(base) / rel
            key = str(cand).lower().rstrip("\\/")
            if key not in seen and cand.is_dir():
                seen.add(key)
                user_dirs.append(cand)
    return user_dirs


def _read_game_language_from_settings(user_dirs: list[Path] | None = None) -> str:
    """Read Stellaris language folder name from settings.txt (e.g. 'l_english' -> 'english')."""
    dirs = user_dirs if user_dirs is not None else _iter_stellaris_user_dirs()
    for udir in dirs:
        settings_file = udir / "settings.txt"
        if not settings_file.is_file():
            continue
        try:
            text = settings_file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        m = _SETTINGS_LANG_RE.search(text)
        if m:
            raw_lang = m.group(1).strip().lower()
            if raw_lang.startswith("l_") and len(raw_lang) > 2:
                return raw_lang[2:]
            if raw_lang:
                return raw_lang
    return "english"


def _read_steam_library_roots() -> list[Path]:
    """Discover Steam library roots from registry, libraryfolders.vdf, and drive letters."""
    roots: list[Path] = []
    seen: set[str] = set()

    def _add(path: Path) -> None:
        try:
            key = str(path).lower().rstrip("\\/")
        except Exception:
            return
        if key not in seen and path.is_dir():
            seen.add(key)
            roots.append(path)

    candidates: list[Path] = [Path(r"C:\Program Files (x86)\Steam")]
    try:
        import winreg

        for subkey, valname in (
            (r"Software\Valve\Steam", "SteamPath"),
            (r"Software\Valve\Steam", "InstallPath"),
        ):
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey) as k:
                    val, _ = winreg.QueryValueEx(k, valname)
                    if val:
                        candidates.insert(0, Path(str(val)))
            except OSError:
                continue
    except Exception:
        pass

    vdf_checked: set[str] = set()
    for base in candidates:
        _add(base)
        vdf = base / "steamapps" / "libraryfolders.vdf"
        vdf_key = str(vdf).lower()
        if vdf_key in vdf_checked or not vdf.is_file():
            continue
        vdf_checked.add(vdf_key)
        try:
            text = vdf.read_text(encoding="utf-8", errors="replace")
            for m in _VDF_PATH_RE.finditer(text):
                raw_path = m.group(1).replace("\\\\", "\\")
                _add(Path(raw_path))
        except OSError:
            pass

    for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        for rel in ("SteamLibrary", r"Program Files (x86)\Steam", "Steam"):
            _add(Path(f"{letter}:\\{rel}"))

    return roots


def _read_enabled_mod_dirs(steam_roots: list[Path], user_dirs: list[Path] | None = None) -> list[Path]:
    """Discover enabled localization mod directories strictly from dlc_load.json."""
    dirs = user_dirs if user_dirs is not None else _iter_stellaris_user_dirs()
    mod_dirs: list[Path] = []
    seen: set[str] = set()

    def _add(p: Path) -> None:
        key = str(p).lower().rstrip("\\/")
        if key not in seen and p.is_dir():
            seen.add(key)
            mod_dirs.append(p)

    for udir in dirs:
        dlc_load = udir / "dlc_load.json"
        if not dlc_load.is_file():
            continue
        try:
            data = json.loads(dlc_load.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            continue
        enabled = data.get("enabled_mods") or []
        if not isinstance(enabled, list):
            continue
        for mod_rel in enabled:
            if not isinstance(mod_rel, str):
                continue
            mod_file = udir / mod_rel
            if mod_file.is_file():
                try:
                    content = mod_file.read_text(encoding="utf-8", errors="replace")
                    m = re.search(r'(?m)^\s*path\s*=\s*"([^"]+)"', content)
                    if m:
                        _add(Path(m.group(1)))
                except OSError:
                    pass
            m_id = re.search(r"ugc_(\d+)\.mod", mod_rel, re.IGNORECASE)
            if m_id:
                wid = m_id.group(1)
                for sr in steam_roots:
                    _add(sr / "steamapps" / "workshop" / "content" / STELLARIS_APP_ID / wid)
    return mod_dirs


def discover_stellaris_localisation_dirs(
    exe_path: str | None = None,
    *,
    user_dirs: list[Path] | None = None,
    steam_roots: list[Path] | None = None,
) -> tuple[Path, ...]:
    """Build ordered localisation dirs strictly from enabled dlc_load.json mods and settings.txt."""
    result: list[Path] = []
    seen: set[str] = set()

    def _add(p: Path) -> None:
        key = str(p).lower().rstrip("\\/")
        if key not in seen and p.is_dir():
            seen.add(key)
            result.append(p)

    roots = list(steam_roots) if steam_roots is not None else _read_steam_library_roots()
    if exe_path:
        try:
            exe_p = Path(exe_path)
            steamapps = exe_p.parent.parent.parent
            if steamapps.name.lower() == "steamapps":
                roots.insert(0, steamapps.parent)
        except Exception:
            pass

    udirs = user_dirs if user_dirs is not None else _iter_stellaris_user_dirs()
    game_lang = _read_game_language_from_settings(udirs)
    lang_order = [game_lang] if game_lang == "english" else [game_lang, "english"]

    # 1. Mods explicitly enabled by the player in dlc_load.json (never hardcoded mod IDs).
    for mdir in _read_enabled_mod_dirs(roots, udirs):
        _add(mdir)

    # 2. Vanilla localisation matching settings.txt language, then english fallback.
    if exe_path:
        try:
            for lname in lang_order:
                _add(Path(exe_path).parent / "localisation" / lname)
        except Exception:
            pass

    for sr in roots:
        for lname in lang_order:
            _add(sr / "steamapps" / "common" / "Stellaris" / "localisation" / lname)

    if not result:
        return (DEFAULT_VANILLA_EN_DIR,)
    return tuple(result)


def _parse_yml_file(path: Path, target: dict[str, str], *, overwrite: bool) -> None:
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        colon = stripped.find(":")
        if colon <= 0:
            continue
        key = stripped[:colon].strip()
        if not key.startswith(_RELEVANT_PREFIXES) and not key.endswith(_RELEVANT_SUFFIXES):
            continue
        if not overwrite and key in target:
            continue
        q1 = stripped.find('"', colon)
        if q1 < 0:
            continue
        q2 = stripped.rfind('"')
        if q2 <= q1:
            continue
        val = stripped[q1 + 1 : q2]
        if val:
            target[key] = val


def _humanize_fallback(key: str) -> str:
    cleaned = clean_stellaris_text(key)
    low = cleaned.lower()
    en = _i18n.is_english()
    star_map = _STAR_CLASS_FALLBACK_EN if en else _STAR_CLASS_FALLBACK_IT
    planet_map = _PLANET_CLASS_FALLBACK_EN if en else _PLANET_CLASS_FALLBACK_IT
    if low in star_map:
        return star_map[low]
    if low in planet_map:
        return planet_map[low]
    if cleaned.startswith("pc_"):
        return "Planet" if en else "Pianeta"
    if cleaned.startswith("sc_"):
        return "Star system" if en else "Sistema stellare"
    for prefix in _KNOWN_KEY_PREFIXES:
        if cleaned.startswith(prefix):
            return cleaned[len(prefix) :].replace("_", " ").strip()
    if _FLEET_FALLBACK_RE.match(cleaned):
        return _FLEET_FALLBACK_RE.sub("", cleaned).replace("_", " ").strip()
    return cleaned.strip()


class StellarisLocalisationResolver:
    """Lazy, read-only resolver honoring enabled dlc_load.json mods and settings.txt language."""

    def __init__(
        self,
        *,
        search_dirs: Iterable[Path] | None = None,
        entries: dict[str, str] | None = None,
        exe_path_getter: Callable[[], str] | None = None,
        user_dirs: Iterable[Path] | None = None,
    ) -> None:
        self._explicit_dirs = tuple(Path(p) for p in search_dirs) if search_dirs is not None else None
        self._search_dirs: tuple[Path, ...] = self._explicit_dirs or ()
        self._exe_path_getter = exe_path_getter
        self._user_dirs = [Path(p) for p in user_dirs] if user_dirs is not None else None
        self._entries: dict[str, str] = dict(entries) if entries is not None else {}
        self._loaded = entries is not None
        self._last_exe_path = ""
        self._message_type_titles: dict[str, str] = {}
        self._message_icon_titles: dict[str, str] = {}
        self._message_types_loaded = False

    @property
    def entry_count(self) -> int:
        self._ensure_loaded()
        return len(self._entries)

    @property
    def search_dirs(self) -> tuple[Path, ...]:
        self._ensure_loaded()
        return self._search_dirs

    def _ensure_loaded(self) -> None:
        cur_exe = ""
        if self._explicit_dirs is None and self._exe_path_getter is not None:
            try:
                cur_exe = str(self._exe_path_getter() or "").strip()
            except Exception:
                cur_exe = ""
        need_reload = (
            not self._loaded
            or (
                self._explicit_dirs is None
                and not self._entries
                and bool(cur_exe)
                and cur_exe != self._last_exe_path
            )
        )
        if not need_reload:
            return
        self._loaded = True
        self._last_exe_path = cur_exe
        if self._explicit_dirs is not None:
            self._search_dirs = self._explicit_dirs
        else:
            self._search_dirs = discover_stellaris_localisation_dirs(
                cur_exe or None,
                user_dirs=self._user_dirs,
            )
        # Iterate in priority order; inside each folder load active language before english fallback.
        game_lang = _read_game_language_from_settings(self._user_dirs)
        if game_lang == "english":
            priority_suffixes: tuple[str, ...] = ("_l_english.yml", "l_english.yml")
            allowed_suffixes = priority_suffixes
        else:
            priority_suffixes = (f"_l_{game_lang}.yml", f"l_{game_lang}.yml")
            allowed_suffixes = tuple(dict.fromkeys((*priority_suffixes, "_l_english.yml", "l_english.yml")))

        def _yml_priority(path: Path) -> tuple[int, str]:
            name_low = path.name.lower()
            if any(name_low.endswith(s) for s in priority_suffixes):
                return (0, name_low)
            return (1, name_low)

        for root in self._search_dirs:
            if not root.is_dir():
                continue
            try:
                yml_files = sorted(
                    (
                        p
                        for p in root.rglob("*.yml")
                        if p.name.lower().endswith(allowed_suffixes)
                    ),
                    key=_yml_priority,
                )
            except OSError:
                continue
            for yml_path in yml_files:
                _parse_yml_file(yml_path, self._entries, overwrite=False)

    def _expand(self, value: str, depth: int = 0) -> str:
        if depth >= 4 or "$" not in value:
            return value

        def _repl(match: re.Match[str]) -> str:
            ref_key = match.group(1)
            resolved = self._entries.get(ref_key)
            if resolved is None:
                return _humanize_fallback(ref_key)
            return self._expand(resolved, depth + 1)

        return _VAR_PATTERN.sub(_repl, value)

    def _normalize_text(self, value: str) -> str:
        expanded = self._expand(value, 0).replace("\\n", " ").replace("\n", " ").replace("\r", " ")
        return _WS_RE.sub(" ", clean_stellaris_text(expanded)).strip()

    def resolve(self, key: str) -> str:
        """Resolve a Paradox localization key into clean localized text with safe fallback."""
        raw = str(key or "").strip()
        if not raw:
            return ""
        self._ensure_loaded()
        found = self._entries.get(raw)
        if found is None:
            return _humanize_fallback(raw)
        return self._normalize_text(found) or _humanize_fallback(raw)

    def resolve_alert(self, sprite_name: str) -> str:
        """Resolve an alerticon GFX_alert_* sprite name into a clean localized label."""
        raw = str(sprite_name or "").strip()
        if not raw:
            return ""
        self._ensure_loaded()
        base = raw[4:] if raw.upper().startswith("GFX_") else raw
        title_raw = self._entries.get(f"{base}_title") or ""
        instant_raw = self._entries.get(f"{base}_instant") or ""
        title = self._normalize_text(title_raw) if title_raw else ""
        instant = self._normalize_text(instant_raw) if instant_raw else ""
        if title and instant and instant.lower() != title.lower():
            return f"{title}: {instant}"
        if title:
            return title
        if instant:
            return instant
        exact = self._entries.get(base)
        if exact:
            return self._normalize_text(exact)
        stem = (base[6:] if base.lower().startswith("alert_") else base).lower().strip()
        en = _i18n.is_english()
        alert_map = _ALERT_FALLBACK_EN if en else _ALERT_FALLBACK_IT
        if stem in alert_map:
            return alert_map[stem]
        for key, label in alert_map.items():
            if key in stem:
                return label
        return "Active alert" if en else "Avviso attivo"

    def _ensure_message_types_loaded(self) -> None:
        if self._message_types_loaded:
            return
        self._message_types_loaded = True
        try:
            from .message_reader import load_message_types_index
            self._message_type_titles, self._message_icon_titles = load_message_types_index(
                self._search_dirs,
                self._last_exe_path,
            )
        except Exception:
            self._message_type_titles = {}
            self._message_icon_titles = {}

    def _lookup_message_title_key(self, raw_key: str) -> str:
        """Resolve a title key candidate from localisation entries, returning '' if absent."""
        key = str(raw_key or "").strip()
        if not key:
            return ""
        self._ensure_message_types_loaded()
        candidates: list[str] = [key]
        mapped = self._message_type_titles.get(key)
        if mapped and mapped not in candidates:
            candidates.append(mapped)
        for suffix_key in (f"MESSAGE_{key}_TITLE", f"{key}_TITLE"):
            if suffix_key not in candidates:
                candidates.append(suffix_key)
        for cand in candidates:
            found = self._entries.get(cand)
            if found is not None:
                norm = self._normalize_text(found)
                if norm:
                    return norm
        return ""

    def resolve_message_key(self, raw_key: str) -> str:
        """Resolve a notification message_icon_button key into clean single-line text."""
        raw = str(raw_key or "").strip()
        if not raw:
            return ""
        self._ensure_loaded()
        direct = self._entries.get(raw)
        if direct is not None:
            norm = self._normalize_text(direct)
            if norm:
                return norm
        mapped = self._lookup_message_title_key(raw)
        if mapped:
            return mapped
        upper = raw.upper()
        en = _i18n.is_english()
        msg_map = _MESSAGE_FALLBACK_EN if en else _MESSAGE_FALLBACK_IT
        if upper in msg_map:
            return msg_map[upper]
        if "_" in raw and raw.upper() == raw:
            return "Game notification" if en else "Notifica di gioco"
        return clean_stellaris_text(raw)

    def resolve_message_sprite(self, sprite_name: str) -> str:
        """Resolve a message_icon GFX_message_* sprite name using common/message_types/*.txt."""
        raw = str(sprite_name or "").strip()
        if not raw:
            return ""
        self._ensure_loaded()
        self._ensure_message_types_loaded()
        tkey = self._message_icon_titles.get(raw)
        if tkey:
            found = self._lookup_message_title_key(tkey)
            if found:
                return found
        # Try direct GFX/stripped lookup as safe secondary check
        base = raw[4:] if raw.upper().startswith("GFX_") else raw
        for cand in (base, base.upper(), f"{base.upper()}_TITLE"):
            found = self._entries.get(cand)
            if found is not None:
                norm = self._normalize_text(found)
                if norm:
                    return norm
        return ""

    def _substitute_msg_vars(self, template: str, var_pairs: Iterable[tuple[str, str]]) -> str:
        if ("$" not in template and "[" not in template) or not var_pairs:
            return template
        var_map: dict[str, str] = {}
        for sa, sb in var_pairs:
            a, b = str(sa or "").strip(), str(sb or "").strip()
            if not (a and b):
                continue
            if a.startswith("[") and a in template:
                template = template.replace(a, b)
            elif b.startswith("[") and b in template:
                template = template.replace(b, a)
            elif f"${a}$" in template or f"${a}|" in template:
                var_map[a] = b
            elif f"${b}$" in template or f"${b}|" in template:
                var_map[b] = a
            else:
                var_map.setdefault(a, b)
        if not var_map or "$" not in template:
            return template

        def _repl(match: re.Match[str]) -> str:
            tok = match.group(1)
            val = var_map.get(tok)
            if val is None:
                return match.group(0)
            resolved = self._entries.get(val)
            return self._normalize_text(resolved) if resolved else val

        return _VAR_PATTERN.sub(_repl, template)

    def format_hud_message(
        self,
        title_keys: Iterable[str] = (),
        desc_key: str = "",
        var_pairs: Iterable[tuple[str, str]] = (),
        extra_text: str = "",
        icon_sprite: str = "",
    ) -> str:
        """Format a live CMessage notification into concise single-line NVDA speech text."""
        self._ensure_loaded()
        pairs = tuple(var_pairs)
        title = ""
        for tk in title_keys:
            cand = self._lookup_message_title_key(tk)
            if cand:
                title = cand
                break
        if not title and icon_sprite:
            title = self.resolve_message_sprite(icon_sprite)
        if not title:
            for tk in title_keys:
                upper = str(tk or "").strip().upper()
                msg_map = _MESSAGE_FALLBACK_EN if _i18n.is_english() else _MESSAGE_FALLBACK_IT
                if upper in msg_map:
                    title = msg_map[upper]
                    break
        if title:
            title = self._normalize_text(self._substitute_msg_vars(title, pairs))

        desc = ""
        dk = str(desc_key or "").strip()
        if dk:
            raw_desc = self._entries.get(dk)
            if raw_desc is not None:
                desc = self._normalize_text(self._substitute_msg_vars(raw_desc, pairs))
            elif not (dk.upper() == dk and "_" in dk):
                desc = self._normalize_text(self._substitute_msg_vars(dk, pairs))

        extra = self._normalize_text(extra_text) if extra_text else ""
        if extra and extra.lower() not in (title.lower(), desc.lower()):
            desc = f"{desc} {extra}".strip() if desc else extra
        if desc and title and desc.lower() == title.lower():
            desc = ""
        if len(desc) > 180:
            cut = desc[:177].rsplit(" ", 1)[0].rstrip(",;:")
            desc = (cut or desc[:177]) + "..."
        out = f"{title}: {desc}" if (title and desc) else (title or desc)
        return out[:-1] if (out.endswith(".") and not out.endswith("...")) else out

    def resolve_template(self, key: str, variables: dict[str, str] | None = None) -> str:
        """Resolve a parameterized CLocalisationString template (e.g. PLANET_NAME_FORMAT)."""
        raw = str(key or "").strip()
        if not variables:
            return self.resolve(raw)
        if raw == "%SEQ%" and "fmt" in variables and "num" in variables:
            fmt = str(variables.get("fmt") or "").strip()
            num = str(variables.get("num") or "").strip()
            if fmt and num:
                import re as _re
                replaced = _re.sub(r"(?<!\w)C(?=[ª°])", num, fmt)
                if replaced != fmt:
                    return self._normalize_text(replaced)
                for ph in ("$C$", "<C>", "%NUM%", "<NUM>"):
                    if ph in fmt:
                        return self._normalize_text(fmt.replace(ph, num))
                return self._normalize_text(f"{fmt} {num}")
        self._ensure_loaded()
        template = self._entries.get(raw) or _TEMPLATE_DEFAULTS.get(raw)
        if template is None:
            joined = " ".join(v.strip() for v in variables.values() if v and v.strip())
            return self._normalize_text(joined) if joined else _humanize_fallback(raw)
        out = template
        for var_name, var_val in variables.items():
            out = out.replace(f"<{var_name}>", var_val).replace(f"${var_name}$", var_val)
        return self._normalize_text(out)
