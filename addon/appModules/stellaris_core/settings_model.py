"""AST-pure immutable settings model and fail-closed coercion for StellarisAccess."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Mapping

SUPPORTED_LANGUAGES: tuple[str, ...] = ("auto", "it", "en")
SUPPORTED_VERBOSITIES: tuple[str, ...] = ("standard", "essential", "silent")
SUPPORTED_LOG_LEVELS: tuple[str, ...] = ("light", "debug")
POLL_INTERVAL_CHOICES: tuple[int, ...] = (150, 200, 300)

EARCON_VOLUME_MIN = 5
EARCON_VOLUME_MAX = 40
EARCON_VOLUME_STEP = 5

TOOLTIP_WAIT_MIN_MS = 350
TOOLTIP_WAIT_MAX_MS = 1000
TOOLTIP_WAIT_STEP_MS = 50


def normalize_language_code(nvda_lang: str | None) -> str:
    """Map an NVDA locale code to 'it' (Italian) or 'en' (international fallback)."""
    raw = str(nvda_lang or "").strip().lower().replace("-", "_")
    if raw == "it" or raw.startswith("it_"):
        return "it"
    return "en"


def _coerce_bool(value: object, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        low = value.strip().lower()
        if low in ("1", "true", "yes", "on", "si", "sì"):
            return True
        if low in ("0", "false", "no", "off"):
            return False
    return default


def _coerce_int(value: object, default: int) -> int:
    if isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        try:
            return int(round(value))
        except (ValueError, OverflowError):
            return default
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return default
        try:
            return int(raw)
        except ValueError:
            try:
                return int(round(float(raw)))
            except (ValueError, OverflowError):
                return default
    return default


def _coerce_choice(value: object, choices: tuple[str, ...], default: str) -> str:
    raw = str(value or "").strip().lower()
    return raw if raw in choices else default


def _coerce_stepped_int(
    value: object,
    minimum: int,
    maximum: int,
    step: int,
    default: int,
) -> int:
    raw = _coerce_int(value, default)
    clamped = max(minimum, min(maximum, raw))
    if step > 1:
        offset = clamped - minimum
        snapped = minimum + int(round(offset / float(step))) * step
        clamped = max(minimum, min(maximum, snapped))
    return clamped


def _coerce_poll_interval(value: object, default: int) -> int:
    raw = _coerce_int(value, default)
    if raw in POLL_INTERVAL_CHOICES:
        return raw
    clamped = max(min(POLL_INTERVAL_CHOICES), min(max(POLL_INTERVAL_CHOICES), raw))
    return min(POLL_INTERVAL_CHOICES, key=lambda c: abs(c - clamped))


@dataclass(frozen=True)
class AddonSettings:
    """Immutable user preferences persisted via NVDA config.conf['stellarisAccess']."""

    language: str = "auto"
    feed_verbosity: str = "standard"
    announce_position: bool = True
    braille_enabled: bool = True
    earcons_enabled: bool = True
    earcon_volume: int = 25
    auto_park_enabled: bool = True
    auto_read_window_content: bool = True
    announce_control_hints: bool = True
    check_updates_on_startup: bool = True
    ignored_update_version: str = ""
    tooltip_wait_ms: int = 550
    poll_interval_ms: int = 200
    log_level: str = "light"

    def with_field(self, key: str, value: object) -> "AddonSettings":
        """Return a validated copy with one field updated (or unchanged if unknown key)."""
        if key not in self.__dataclass_fields__:
            return self
        data = self.to_dict()
        data[key] = value
        return coerce_settings(data)

    def to_dict(self) -> dict[str, object]:
        """Serialize settings into a plain dict compatible with config.conf."""
        return {
            "language": self.language,
            "feed_verbosity": self.feed_verbosity,
            "announce_position": self.announce_position,
            "braille_enabled": self.braille_enabled,
            "earcons_enabled": self.earcons_enabled,
            "earcon_volume": self.earcon_volume,
            "auto_park_enabled": self.auto_park_enabled,
            "auto_read_window_content": self.auto_read_window_content,
            "announce_control_hints": self.announce_control_hints,
            "check_updates_on_startup": self.check_updates_on_startup,
            "ignored_update_version": self.ignored_update_version,
            "tooltip_wait_ms": self.tooltip_wait_ms,
            "poll_interval_ms": self.poll_interval_ms,
            "log_level": self.log_level,
        }


DEFAULT_SETTINGS = AddonSettings()


def coerce_settings(mapping: Mapping[str, object] | None) -> AddonSettings:
    """Build a strictly validated AddonSettings from arbitrary input without raising."""
    if not mapping or not isinstance(mapping, Mapping):
        return DEFAULT_SETTINGS
    try:
        return AddonSettings(
            language=_coerce_choice(
                mapping.get("language"), SUPPORTED_LANGUAGES, DEFAULT_SETTINGS.language
            ),
            feed_verbosity=_coerce_choice(
                mapping.get("feed_verbosity"),
                SUPPORTED_VERBOSITIES,
                DEFAULT_SETTINGS.feed_verbosity,
            ),
            announce_position=_coerce_bool(
                mapping.get("announce_position"), DEFAULT_SETTINGS.announce_position
            ),
            braille_enabled=_coerce_bool(
                mapping.get("braille_enabled"), DEFAULT_SETTINGS.braille_enabled
            ),
            earcons_enabled=_coerce_bool(
                mapping.get("earcons_enabled"), DEFAULT_SETTINGS.earcons_enabled
            ),
            earcon_volume=_coerce_stepped_int(
                mapping.get("earcon_volume"),
                EARCON_VOLUME_MIN,
                EARCON_VOLUME_MAX,
                EARCON_VOLUME_STEP,
                DEFAULT_SETTINGS.earcon_volume,
            ),
            auto_park_enabled=_coerce_bool(
                mapping.get("auto_park_enabled"), DEFAULT_SETTINGS.auto_park_enabled
            ),
            auto_read_window_content=_coerce_bool(
                mapping.get("auto_read_window_content"), DEFAULT_SETTINGS.auto_read_window_content
            ),
            announce_control_hints=_coerce_bool(
                mapping.get("announce_control_hints"), DEFAULT_SETTINGS.announce_control_hints
            ),
            check_updates_on_startup=_coerce_bool(
                mapping.get("check_updates_on_startup"), DEFAULT_SETTINGS.check_updates_on_startup
            ),
            ignored_update_version=str(mapping.get("ignored_update_version") or "").strip()[:32],
            tooltip_wait_ms=_coerce_stepped_int(
                mapping.get("tooltip_wait_ms"),
                TOOLTIP_WAIT_MIN_MS,
                TOOLTIP_WAIT_MAX_MS,
                TOOLTIP_WAIT_STEP_MS,
                DEFAULT_SETTINGS.tooltip_wait_ms,
            ),
            poll_interval_ms=_coerce_poll_interval(
                mapping.get("poll_interval_ms"), DEFAULT_SETTINGS.poll_interval_ms
            ),
            log_level=_coerce_choice(
                mapping.get("log_level"), SUPPORTED_LOG_LEVELS, DEFAULT_SETTINGS.log_level
            ),
        )
    except Exception:
        return DEFAULT_SETTINGS


def reset_settings() -> AddonSettings:
    """Return a clean default AddonSettings instance."""
    return replace(DEFAULT_SETTINGS)


__all__ = [
    "AddonSettings",
    "DEFAULT_SETTINGS",
    "EARCON_VOLUME_MAX",
    "EARCON_VOLUME_MIN",
    "EARCON_VOLUME_STEP",
    "POLL_INTERVAL_CHOICES",
    "SUPPORTED_LANGUAGES",
    "SUPPORTED_LOG_LEVELS",
    "SUPPORTED_VERBOSITIES",
    "TOOLTIP_WAIT_MAX_MS",
    "TOOLTIP_WAIT_MIN_MS",
    "TOOLTIP_WAIT_STEP_MS",
    "coerce_settings",
    "normalize_language_code",
    "reset_settings",
]
