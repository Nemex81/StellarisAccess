"""Read-only lazy localization resolver for Stellaris names and classes."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Iterable

try:
    from ..stellaris_core.text_cleaner import clean_stellaris_text
except ImportError:
    from stellaris_core.text_cleaner import clean_stellaris_text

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
)
_RELEVANT_SUFFIXES = (".title", "_title", "_instant", "_TITLE", "_MESSAGE")
_WS_RE = re.compile(r"\s+")
_VAR_PATTERN = re.compile(r"\$([A-Za-z0-9_.\-]+)\$")
_KNOWN_KEY_PREFIXES = ("NAME_", "pc_", "sc_")
_FLEET_FALLBACK_RE = re.compile(r"^[A-Z0-9]+_(?:SHIP|FLEET)_")
_TEMPLATE_DEFAULTS = {
    "PLANET_NAME_FORMAT": "<PARENT> <NUMERAL>",
    "SUBPLANET_NAME_FORMAT": "<PARENT><NUMERAL>",
    "STAR_NAME_1_OF_1": "<NAME>",
    "PREFIX_NAME_FORMAT": "<PREFIX> <NAME>",
}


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
    ) -> None:
        if search_dirs is not None:
            self._search_dirs = tuple(Path(p) for p in search_dirs)
        else:
            self._search_dirs = (DEFAULT_ITALIAN_MOD_DIR, DEFAULT_VANILLA_EN_DIR)
        self._entries: dict[str, str] = dict(entries) if entries is not None else {}
        self._loaded = entries is not None

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        # Load fallback dirs first, highest-priority dir last? No: iterate priority order with overwrite=False
        # so the first dir (Italian mod) always wins over later dirs (vanilla English).
        for root in self._search_dirs:
            if not root.is_dir():
                continue
            try:
                yml_files = sorted(root.rglob("*.yml"))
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
        human = base[6:] if base.lower().startswith("alert_") else base
        return human.replace("_", " ").strip().capitalize()

    def resolve_message_key(self, raw_key: str) -> str:
        """Resolve a notification message_icon_button key into clean single-line Italian text."""
        raw = str(raw_key or "").strip()
        if not raw:
            return ""
        self._ensure_loaded()
        found = self._entries.get(raw)
        if found is None:
            return clean_stellaris_text(raw)
        return self._normalize_text(found) or clean_stellaris_text(raw)

    def resolve_template(self, key: str, variables: dict[str, str] | None = None) -> str:
        """Resolve a parameterized CLocalisationString template (e.g. PLANET_NAME_FORMAT)."""
        raw = str(key or "").strip()
        if not variables:
            return self.resolve(raw)
        self._ensure_loaded()
        template = self._entries.get(raw) or _TEMPLATE_DEFAULTS.get(raw)
        if template is None:
            joined = " ".join(v.strip() for v in variables.values() if v and v.strip())
            return clean_stellaris_text(joined).strip() or self.resolve(raw)
        out = template
        for var_name, var_val in variables.items():
            clean_val = clean_stellaris_text(var_val).strip()
            out = out.replace(f"<{var_name}>", clean_val)
            out = out.replace(f"${var_name}$", clean_val)
        expanded = self._expand(out, 0)
        cleaned = clean_stellaris_text(expanded).strip()
        if cleaned:
            return cleaned
        joined = " ".join(v.strip() for v in variables.values() if v and v.strip())
        return clean_stellaris_text(joined).strip() or self.resolve(raw)

    @property
    def entry_count(self) -> int:
        self._ensure_loaded()
        return len(self._entries)
