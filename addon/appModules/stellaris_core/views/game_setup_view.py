"""Virtualized view builder for Stellaris game_setup (Empire Select & Galaxy Details)."""

from __future__ import annotations

from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .models import VirtualItem, VirtualItemKind, VirtualView

_IGNORED_TEXTS = {"posseduto", "non posseduto", "owned", "unowned", "dlc consigliato", "recommended dlc"}


def _sort_pos(w: RawWidgetNode) -> tuple[int, int]:
    if w.rect is not None and w.rect.client_center is not None:
        return (w.rect.client_center.y, w.rect.client_center.x)
    return (9999, 9999)


def build_game_setup_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a linear NVDA view for both Empire Selection and Galaxy Setup pages."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView(
            view_id="game_setup",
            title="Nuova Partita",
            subtitle="",
            sections=(),
            items=(),
            escape_closes=True,
        )

    vis = [w for w in win.widgets if w.visible and not w.covered]
    texts = [w for w in vis if w.kind == WidgetKind.TEXT and w.text.strip()]
    buttons = [w for w in vis if w.kind == WidgetKind.BUTTON and w.text.strip()]
    checkboxes = [w for w in vis if w.kind == WidgetKind.CHECKBOX]
    editboxes = [w for w in vis if w.kind == WidgetKind.EDITBOX]

    low_texts = {t.text.strip().lower() for t in texts}
    low_btns = {b.text.strip().lower() for b in buttons}
    is_galaxy_page = (
        any("dettagli partita" in t or "game details" in t for t in low_texts)
        or any(k in b for b in low_btns for k in ("gioca", "play", "impostazioni generali", "general settings"))
    )

    items: list[VirtualItem] = []

    # 1. Action buttons (always reachable quickly)
    for idx, btn in enumerate(sorted(buttons, key=_sort_pos)):
        label = btn.text.strip()
        is_tab = any(k in label.lower() for k in ("impostazioni generali", "impostazioni avanzate", "general", "advanced"))
        items.append(
            VirtualItem(
                item_id=f"btn:{label.lower()}:{idx}",
                label=label,
                value="",
                kind=VirtualItemKind.TAB if is_tab else VirtualItemKind.BUTTON,
                enabled=btn.enabled,
                checked=None,
                focused=btn.focused,
                section="Schede" if is_tab else "Azioni",
                target_point=btn.rect.client_center if btn.rect is not None else None,
                raw_path=btn.container_path,
            )
        )

    # 2. Checkboxes and Editboxes when present
    for idx, chk in enumerate(sorted(checkboxes, key=_sort_pos)):
        items.append(
            VirtualItem(
                item_id=f"chk:{chk.name}:{idx}",
                label=chk.text or chk.name,
                value="",
                kind=VirtualItemKind.CHECKBOX,
                enabled=chk.enabled,
                checked=chk.checked,
                focused=chk.focused,
                section="Galassia" if is_galaxy_page else "Opzioni",
                target_point=chk.rect.client_center if chk.rect is not None else None,
                raw_path=chk.container_path,
            )
        )

    for idx, edit in enumerate(sorted(editboxes, key=_sort_pos)):
        items.append(
            VirtualItem(
                item_id=f"edit:{edit.name}:{idx}",
                label=edit.name,
                value=edit.text,
                kind=VirtualItemKind.EDITBOX,
                enabled=edit.enabled,
                checked=None,
                focused=edit.focused,
                section="Galassia" if is_galaxy_page else "Opzioni",
                target_point=edit.rect.client_center if edit.rect is not None else None,
                raw_path=edit.container_path,
            )
        )

    # 3. Clean unique informative texts (empire details or galaxy parameters)
    seen_txt: set[str] = set()
    sec_name = "Galassia" if is_galaxy_page else "Dettagli e Imperi"
    for idx, txt in enumerate(sorted(texts, key=_sort_pos)):
        cleaned = txt.text.strip()
        low = cleaned.lower()
        if not cleaned or low in _IGNORED_TEXTS or low == "unknown" or cleaned in seen_txt:
            continue
        seen_txt.add(cleaned)
        items.append(
            VirtualItem(
                item_id=f"txt:{idx}:{low[:24]}",
                label=cleaned,
                value="",
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_name,
                target_point=txt.rect.client_center if txt.rect is not None else None,
                raw_path=txt.container_path,
            )
        )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)

    subtitle = "Dettagli Partita e Galassia" if is_galaxy_page else "Selezione Impero"
    return VirtualView(
        view_id="game_setup",
        title="Nuova Partita",
        subtitle=subtitle,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )
