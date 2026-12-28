"""Immutable models for virtualized NVDA-first views."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import re

from ..i18n import is_english
from ..models import ScreenPoint

_TAB_ACTIVE_SUFFIX_RE = re.compile(r"(?:,\s*(?:attiva|active)|\((?:attiva|active)\))$")


class VirtualItemKind(str, Enum):
    """Semantic control roles presented to a blind player."""

    BUTTON = "button"
    TAB = "tab"
    SPIN_OPTION = "spin_option"
    CHECKBOX = "checkbox"
    EDITBOX = "editbox"
    SLIDER = "slider"
    TEXT = "text"


@dataclass(frozen=True)
class VirtualItem:
    """Single navigable item inside a virtualized screen view."""

    item_id: str
    label: str
    value: str
    kind: VirtualItemKind
    enabled: bool
    checked: bool | None
    focused: bool
    section: str
    target_point: ScreenPoint | None
    prev_point: ScreenPoint | None = None
    next_point: ScreenPoint | None = None
    prev_enabled: bool = False
    next_enabled: bool = False
    raw_path: str = ""
    clipped: bool = False
    scroll_container_point: ScreenPoint | None = None
    scroll_direction: int = 0
    announce_value: bool = False
    shortcut: str = ""
    hint: str = ""

    def describe(self, index: int, total: int, *, include_position: bool = True) -> str:
        """Format a concise, linear bilingual (IT/EN) NVDA announcement."""
        en = is_english()
        if include_position:
            pos = f", {index} of {total}" if (en and total > 0) else (
                ", 0 of 0" if en else (f", {index} di {total}" if total > 0 else ", 0 di 0")
            )
        else:
            pos = ""
        label = (self.label or "").strip() or ("Item" if en else "Elemento")
        disabled_note = (", disabled" if en else ", disabilitato") if not self.enabled else ""
        if self.clipped:
            disabled_note += ", off screen" if en else ", fuori vista"

        if self.kind == VirtualItemKind.BUTTON:
            role = "button" if en else "pulsante"
            val = (self.value or "").strip() if self.announce_value else ""
            if val:
                return f"{label}, {val}, {role}{disabled_note}{pos}"
            return f"{label}, {role}{disabled_note}{pos}"
        if self.kind == VirtualItemKind.TAB:
            role = "tab" if en else "scheda"
            is_active = self.checked is True or (self.value or "").strip().lower() in ("attiva", "active")
            active_note = ""
            if is_active and not _TAB_ACTIVE_SUFFIX_RE.search(label.lower()):
                active_note = ", active" if en else ", attiva"
            return f"{label}, {role}{active_note}{disabled_note}{pos}"
        if self.kind == VirtualItemKind.SPIN_OPTION:
            val = (self.value or "").strip() or ("unavailable" if en else "non disponibile")
            spin_disabled = not (self.prev_enabled or self.next_enabled)
            note = (", disabled" if en else ", disabilitato") if (not self.enabled or spin_disabled) else ""
            if self.clipped:
                note += ", off screen" if en else ", fuori vista"
            role = "selector" if en else "selettore"
            return f"{label}: {val}, {role}{note}{pos}"
        if self.kind == VirtualItemKind.CHECKBOX:
            if self.checked is None:
                state = "state unavailable" if en else "stato non disponibile"
            else:
                state = ("checked" if self.checked else "unchecked") if en else ("selezionata" if self.checked else "non selezionata")
            role = f"checkbox {state}" if en else f"casella {state}"
            return f"{label}, {role}{disabled_note}{pos}"
        if self.kind == VirtualItemKind.EDITBOX:
            val = (self.value or "").strip() or ("empty" if en else "vuoto")
            edit_note = (", editing" if en else ", in modifica") if self.focused else ""
            role = "text field" if en else "campo di testo"
            return f"{label}: {val}, {role}{edit_note}{disabled_note}{pos}"
        if self.kind == VirtualItemKind.SLIDER:
            val = (self.value or "").strip() or ("unavailable" if en else "non disponibile")
            role = "slider" if en else "cursore"
            return f"{label}: {val}, {role}{disabled_note}{pos}"
        val = (self.value or "").strip()
        if val:
            return f"{label}: {val}{pos}"
        return f"{label}{pos}"


@dataclass(frozen=True)
class VirtualView:
    """Complete ordered virtual view for the active game window."""

    view_id: str
    title: str
    subtitle: str
    sections: tuple[str, ...]
    items: tuple[VirtualItem, ...]
    escape_closes: bool = False
    focus_key: str = ""

    @property
    def memory_key(self) -> str:
        """Stable key used by NavigationState to remember cursor position per sub-window."""
        return self.focus_key or self.view_id

    def section_start_indices(self) -> list[tuple[str, int]]:
        seen: list[tuple[str, int]] = []
        used: set[str] = set()
        for idx, item in enumerate(self.items):
            if item.section not in used:
                used.add(item.section)
                seen.append((item.section, idx))
        return seen
