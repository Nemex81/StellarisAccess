"""Read-only lazy localization resolver for Stellaris names, classes, and HUD alerts."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
from typing import Callable, Iterable

try:
    from ..stellaris_core.text_cleaner import clean_stellaris_text
except ImportError:
    from stellaris_core.text_cleaner import clean_stellaris_text

ITALIAN_MOD_WORKSHOP_ID = "2611194666"
STELLARIS_APP_ID = "281990"

DEFAULT_ITALIAN_MOD_DIR = Path(
    r"C:\Program Files (x86)\Steam\steamapps\workshop\content\281990\2611194666"
)
DEFAULT_VANILLA_EN_DIR = Path(
    r"C:\Program Files (x86)\Steam\steamapps\common\Stellaris\localisation\english"
)

_RELEVANT_PREFIXES = (
    "NAME_", "pc_", "sc_", "SPEC_", "MACHINE", "PRESCRIPTED_",
    "PLANET_NAME_", "SUBPLANET_NAME_", "STAR_NAME_",
    "HUMAN", "PREFIX_NAME_", "shipclass_",
    "alert_", "ALERT_", "MESSAGE_", "message_",
    "r_", "relic_", "astral_action_", "specimen_",
    "FLEET_NAME_", "SHIP_NAME_", "EMPIRE_NAME_", "ORDINAL_",
    "NOTIFICATION_", "SHIP_", "CONSTRUCTION_",
    "building_", "district_", "tech_", "edicts_", "policy_",
    "tradition_", "ap_", "decision_",
)
_RELEVANT_SUFFIXES = (".title", "_title", "_instant", "_TITLE", "_MESSAGE", "_desc")
_WS_RE = re.compile(r"\s+")
_VAR_PATTERN = re.compile(r"\$([A-Za-z0-9_.\-]+)\$")
_VDF_PATH_RE = re.compile(r'"path"\s+"([^"]+)"')
_KNOWN_KEY_PREFIXES = ("NAME_", "pc_", "sc_", "r_", "relic_", "astral_action_", "specimen_")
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


def _read_enabled_mod_dirs(steam_roots: list[Path]) -> list[Path]:
    """Discover enabled Italian/custom localization mod directories from dlc_load.json."""
    user_dirs: list[Path] = []
    for env_name in ("USERPROFILE", "OneDrive"):
        base = os.environ.get(env_name, "")
        if not base:
            continue
        for rel in (
            r"Documents\Paradox Interactive\Stellaris",
            r"Documenti\Paradox Interactive\Stellaris",
        ):
            cand = Path(base) / rel
            if cand.is_dir():
                user_dirs.append(cand)
    mod_dirs: list[Path] = []
    seen: set[str] = set()

    def _add(p: Path) -> None:
        key = str(p).lower().rstrip("\\/")
        if key not in seen and p.is_dir():
            seen.add(key)
            mod_dirs.append(p)

    for udir in user_dirs:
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


def discover_stellaris_localisation_dirs(exe_path: str | None = None) -> tuple[Path, ...]:
    """Build ordered localization search dirs (active Italian mod first, vanilla EN last)."""
    result: list[Path] = []
    seen: set[str] = set()

    def _add(p: Path) -> None:
        key = str(p).lower().rstrip("\\/")
        if key not in seen and p.is_dir():
            seen.add(key)
            result.append(p)

    steam_roots = _read_steam_library_roots()
    if exe_path:
        try:
            exe_p = Path(exe_path)
            game_dir = exe_p.parent
            steamapps = game_dir.parent.parent
            if steamapps.name.lower() == "steamapps":
                steam_roots.insert(0, steamapps.parent)
                _add(steamapps / "workshop" / "content" / STELLARIS_APP_ID / ITALIAN_MOD_WORKSHOP_ID)
        except Exception:
            pass

    for sr in steam_roots:
        _add(sr / "steamapps" / "workshop" / "content" / STELLARIS_APP_ID / ITALIAN_MOD_WORKSHOP_ID)

    for mdir in _read_enabled_mod_dirs(steam_roots):
        _add(mdir)

    if exe_path:
        try:
            _add(Path(exe_path).parent / "localisation" / "italian")
            _add(Path(exe_path).parent / "localisation" / "english")
        except Exception:
            pass

    for sr in steam_roots:
        _add(sr / "steamapps" / "common" / "Stellaris" / "localisation" / "italian")
        _add(sr / "steamapps" / "common" / "Stellaris" / "localisation" / "english")

    if not result:
        return (DEFAULT_ITALIAN_MOD_DIR, DEFAULT_VANILLA_EN_DIR)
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
    if low in _STAR_CLASS_FALLBACK_IT:
        return _STAR_CLASS_FALLBACK_IT[low]
    if low in _PLANET_CLASS_FALLBACK_IT:
        return _PLANET_CLASS_FALLBACK_IT[low]
    if cleaned.startswith("pc_"):
        return "Pianeta"
    if cleaned.startswith("sc_"):
        return "Sistema stellare"
    for prefix in _KNOWN_KEY_PREFIXES:
        if cleaned.startswith(prefix):
            return cleaned[len(prefix) :].replace("_", " ").strip()
    if _FLEET_FALLBACK_RE.match(cleaned):
        return _FLEET_FALLBACK_RE.sub("", cleaned).replace("_", " ").strip()
    return cleaned.strip()


class StellarisLocalisationResolver:
    """Lazy, read-only resolver preferring active Italian mod over vanilla English."""

    def __init__(
        self,
        *,
        search_dirs: Iterable[Path] | None = None,
        entries: dict[str, str] | None = None,
        exe_path_getter: Callable[[], str] | None = None,
    ) -> None:
        self._explicit_dirs = tuple(Path(p) for p in search_dirs) if search_dirs is not None else None
        self._search_dirs: tuple[Path, ...] = self._explicit_dirs or ()
        self._exe_path_getter = exe_path_getter
        self._entries: dict[str, str] = dict(entries) if entries is not None else {}
        self._loaded = entries is not None
        self._last_exe_path = ""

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
            self._search_dirs = discover_stellaris_localisation_dirs(cur_exe or None)
        # Iterate in priority order with overwrite=False so the Italian mod always wins.
        for root in self._search_dirs:
            if not root.is_dir():
                continue
            try:
                yml_files = sorted(
                    p
                    for p in root.rglob("*.yml")
                    if p.name.lower().endswith(("_l_english.yml", "_l_italian.yml", "l_english.yml", "l_italian.yml"))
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
        """Resolve a Paradox localization key into clean Italian text with safe fallback."""
        raw = str(key or "").strip()
        if not raw:
            return ""
        self._ensure_loaded()
        found = self._entries.get(raw)
        if found is None:
            return _humanize_fallback(raw)
        return self._normalize_text(found) or _humanize_fallback(raw)

    def resolve_alert(self, sprite_name: str) -> str:
        """Resolve an alerticon GFX_alert_* sprite name into a localized Italian label."""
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
        if stem in _ALERT_FALLBACK_IT:
            return _ALERT_FALLBACK_IT[stem]
        for key, label in _ALERT_FALLBACK_IT.items():
            if key in stem:
                return label
        return "Avviso attivo"

    def resolve_message_key(self, raw_key: str) -> str:
        """Resolve a notification message_icon_button key into clean single-line Italian text."""
        raw = str(raw_key or "").strip()
        if not raw:
            return ""
        self._ensure_loaded()
        found = self._entries.get(raw)
        if found is not None:
            norm = self._normalize_text(found)
            if norm:
                return norm
        upper = raw.upper()
        if upper in _MESSAGE_FALLBACK_IT:
            return _MESSAGE_FALLBACK_IT[upper]
        if "_" in raw and raw.upper() == raw:
            return "Notifica di gioco"
        return clean_stellaris_text(raw)

    def resolve_template(self, key: str, variables: dict[str, str] | None = None) -> str:
        """Resolve a parameterized CLocalisationString template (e.g. PLANET_NAME_FORMAT)."""
        raw = str(key or "").strip()
        if not variables:
            return self.resolve(raw)
        self._ensure_loaded()
        template = self._entries.get(raw) or _TEMPLATE_DEFAULTS.get(raw)
        if template is None:
            joined = " ".join(v.strip() for v in variables.values() if v and v.strip())
            return self._normalize_text(joined) if joined else _humanize_fallback(raw)
        out = template
        for var_name, var_val in variables.items():
            out = out.replace(f"<{var_name}>", var_val).replace(f"${var_name}$", var_val)
        return self._normalize_text(out)
