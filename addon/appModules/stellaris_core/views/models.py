"""Immutable models for virtualized NVDA-first views."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from ..models import ScreenPoint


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

    def describe(self, index: int, total: int, *, include_position: bool = True) -> str:
        """Format a concise, linear NVDA announcement."""
        pos = f", {index} di {total}" if (include_position and total > 0) else (", 0 di 0" if include_position else "")
        label = (self.label or "").strip() or "Elemento"
        disabled_note = ", disabilitato" if not self.enabled else ""
        if self.clipped:
            disabled_note += ", fuori vista"

        if self.kind == VirtualItemKind.BUTTON:
            return f"{label}, pulsante{disabled_note}{pos}"
        if self.kind == VirtualItemKind.TAB:
            return f"{label}, scheda{disabled_note}{pos}"
        if self.kind == VirtualItemKind.SPIN_OPTION:
            val = (self.value or "").strip() or "non disponibile"
            spin_disabled = not (self.prev_enabled or self.next_enabled)
            note = ", disabilitato" if (not self.enabled or spin_disabled) else ""
            return f"{label}: {val}, selettore{note}{pos}"
        if self.kind == VirtualItemKind.CHECKBOX:
            state = "selezionata" if self.checked else "non selezionata"
            return f"{label}, casella {state}{disabled_note}{pos}"
        if self.kind == VirtualItemKind.EDITBOX:
            val = (self.value or "").strip() or "vuoto"
            edit_note = ", in modifica" if self.focused else ""
            return f"{label}: {val}, campo di testo{edit_note}{disabled_note}{pos}"
        if self.kind == VirtualItemKind.SLIDER:
            val = (self.value or "").strip() or "non disponibile"
            return f"{label}: {val}, cursore{disabled_note}{pos}"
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

    def section_start_indices(self) -> list[tuple[str, int]]:
        seen: list[tuple[str, int]] = []
        used: set[str] = set()
        for idx, item in enumerate(self.items):
            if item.section not in used:
                used.add(item.section)
                seen.append((item.section, idx))
        return seen
