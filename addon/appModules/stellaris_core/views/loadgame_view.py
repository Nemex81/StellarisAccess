"""Virtualized view builder for Stellaris loadgame_view."""

from __future__ import annotations

from ..i18n import tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .models import VirtualItem, VirtualItemKind, VirtualView


def _sort_pos(w: RawWidgetNode) -> tuple[int, int]:
    if w.rect is not None and w.rect.client_center is not None:
        return (w.rect.client_center.y, w.rect.client_center.x)
    return (9999, 9999)


def build_loadgame_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a clean NVDA view over loadgame_view with actions and save entries."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView(
            view_id="loadgame_view",
            title=tr("Carica Partita", "Load Game"),
            subtitle="",
            sections=(),
            items=(),
            escape_closes=True,
        )

    vis = [w for w in win.widgets if w.visible and not w.covered]
    buttons = [w for w in vis if w.kind == WidgetKind.BUTTON and w.text.strip()]
    texts = [w for w in vis if w.kind == WidgetKind.TEXT and w.text.strip()]

    items: list[VirtualItem] = []

    # 1. Action buttons (e.g. Carica Ultimo Salvataggio, Carica Selezionato, Annulla)
    for idx, btn in enumerate(sorted(buttons, key=_sort_pos)):
        label = btn.text.strip()
        items.append(
            VirtualItem(
                item_id=f"load_btn:{label.lower()}:{idx}",
                label=label,
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=btn.enabled,
                checked=None,
                focused=btn.focused,
                section=tr("Azioni", "Actions"),
                target_point=btn.rect.client_center if btn.rect is not None else None,
                raw_path=btn.container_path,
            )
        )

    # 2. Savegame entries / details grouped neatly without duplicates or stale frontend labels
    stale_labels = {
        "carica partita", "load game", "salvataggi:", "saves:",
        "nuova partita", "new game", "multiplayer", "cooperativa", "cooperative",
        "dlc aggiuntivi", "additional content", "impostazioni", "settings",
        "crediti", "credits", "esci", "exit", "scenari", "scenarios",
    }
    seen: set[str] = set()
    for idx, txt in enumerate(sorted(texts, key=_sort_pos)):
        val = txt.text.strip()
        low = val.lower()
        if not val or low in stale_labels or low.startswith(("versione:", "version:")) or val in seen:
            continue
        seen.add(val)
        items.append(
            VirtualItem(
                item_id=f"save_txt:{idx}:{val.lower()[:24]}",
                label=val,
                value="",
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=tr("Salvataggi", "Saves"),
                target_point=txt.rect.client_center if txt.rect is not None else None,
                raw_path=txt.container_path,
            )
        )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)

    return VirtualView(
        view_id="loadgame_view",
        title=tr("Carica Partita", "Load Game"),
        subtitle="",
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )
