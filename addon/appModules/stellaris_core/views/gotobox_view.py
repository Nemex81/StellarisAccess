"""Virtualized NVDA-first view builder for Stellaris gotobox quick search (gotobox.gui)."""

from __future__ import annotations

import re

from ..i18n import tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .models import VirtualItem, VirtualItemKind, VirtualView

_ROW_RE = re.compile(r"/list/row_(\d+)/([^/]+)$", re.IGNORECASE)


def _slug(value: str) -> str:
    txt = re.sub(r"[^a-z0-9àèéìòù]+", "_", (value or "").lower()).strip("_")
    return txt or "item"


def build_gotobox_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a linear view for quick solar system search (F)."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("gotobox", tr("Ricerca Rapida Sistemi", "Quick System Search"), "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    edit = next((w for w in vis if w.kind == WidgetKind.EDITBOX and w.name.lower() == "edit"), None)
    if edit is not None:
        items.append(
            VirtualItem(
                item_id="gotobox:edit",
                label=tr("Cerca sistema, pianeta o flotta", "Search system, planet, or fleet"),
                value=(edit.text or "").strip(),
                kind=VirtualItemKind.EDITBOX,
                enabled=bool(edit.enabled),
                checked=None,
                focused=bool(edit.focused),
                section=tr("Ricerca", "Search"),
                target_point=edit.rect.client_center if edit.rect is not None else None,
                raw_path=edit.container_path,
                hint=tr("Digita il nome del sistema; Su e Giù scorrono i risultati; Ctrl Invio centra il primo risultato.", "Type a system name; Up and Down browse results; Ctrl Enter centers the first result."),
            )
        )

    rows: dict[int, dict[str, RawWidgetNode]] = {}
    for w in vis:
        m = _ROW_RE.search(w.container_path)
        if not m:
            continue
        ridx = int(m.group(1))
        leaf = m.group(2).lower()
        rows.setdefault(ridx, {})[leaf] = w

    vp_h = int(snapshot.viewport.viewport_height) if snapshot.viewport is not None else 0
    list_node = next((w for w in vis if w.kind == WidgetKind.LIST and w.name.lower() == "list"), None)
    scroll_pt = list_node.rect.client_center if (list_node is not None and list_node.rect is not None and list_node.rect.client_center is not None) else None
    list_top = list_node.rect.y if (list_node is not None and list_node.rect is not None) else 0
    list_bottom = (list_node.rect.y + list_node.rect.height) if (list_node is not None and list_node.rect is not None and list_node.rect.height > 0) else vp_h

    sec_results = tr("Risultati", "Results")
    seen_ids: dict[str, int] = {}
    for ridx in sorted(rows):
        rmap = rows[ridx]
        name_node = rmap.get("name")
        btn_node = rmap.get("button")
        label = (
            (name_node.text if name_node is not None else "")
            or (btn_node.text if btn_node is not None else "")
        ).strip()
        if not label:
            continue
        base_id = f"gotobox:row:{_slug(label)}"
        cnt = seen_ids.get(base_id, 0) + 1
        seen_ids[base_id] = cnt
        item_id = base_id if cnt == 1 else f"{base_id}#{cnt}"
        pt = None
        if btn_node is not None and btn_node.rect is not None and btn_node.rect.client_center is not None:
            pt = btn_node.rect.client_center
        elif name_node is not None and name_node.rect is not None and name_node.rect.client_center is not None:
            pt = name_node.rect.client_center
        clipped = False
        scroll_dir = 0
        if pt is not None and list_bottom > 0:
            if pt.y > list_bottom:
                clipped = True
                scroll_dir = 1
            elif list_top > 0 and pt.y < list_top:
                clipped = True
                scroll_dir = -1
        items.append(
            VirtualItem(
                item_id=item_id,
                label=label,
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(pt is not None),
                checked=None,
                focused=False,
                section=sec_results,
                target_point=pt,
                raw_path=(btn_node or name_node).container_path if (btn_node or name_node) else "",
                clipped=clipped,
                scroll_container_point=scroll_pt if clipped else None,
                scroll_direction=scroll_dir,
                hint=tr("Invio centra la mappa sul sistema e chiude la ricerca.", "Enter centers map on system and closes search."),
            )
        )

    close_btn = next((w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() == "close"), None)
    if close_btn is not None:
        items.append(
            VirtualItem(
                item_id="gotobox:close",
                label=tr("Chiudi", "Close"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=bool(close_btn.focused),
                section=tr("Azioni", "Actions"),
                target_point=close_btn.rect.client_center if close_btn.rect is not None else None,
                raw_path=close_btn.container_path,
            )
        )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    results_count = sum(1 for i in items if i.section == sec_results)
    query_txt = (edit.text or "").strip() if edit is not None else ""
    if results_count > 0:
        subtitle = tr(f"{results_count} risultati", f"{results_count} results")
    elif query_txt:
        subtitle = tr(f"Nessun risultato per {query_txt}", f"No results for {query_txt}")
    else:
        subtitle = tr("Digita un nome nel campo di ricerca", "Type a name in the search field")
    return VirtualView(
        view_id="gotobox",
        title=tr("Ricerca Rapida Sistemi", "Quick System Search"),
        subtitle=subtitle,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )
