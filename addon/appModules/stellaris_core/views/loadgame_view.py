"""Virtualized view builder for Stellaris loadgame_view."""

from __future__ import annotations

import re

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
    _row_re = re.compile(r"(.*/row_\d+)(?:/|$)", re.IGNORECASE)

    # Pre-index per-row context (campaign name, date, filename) so row buttons like load_latest are unique.
    row_meta: dict[str, dict[str, str]] = {}
    for txt in texts:
        m_row = _row_re.search(txt.container_path or "")
        if m_row is None:
            continue
        rkey = m_row.group(1)
        wname = (txt.name or "").strip().lower()
        tval = txt.text.strip()
        if wname in ("name", "date", "save_name", "filename") and tval:
            row_meta.setdefault(rkey, {}).setdefault(wname, tval)

    # 1. Action buttons (e.g. Carica Ultimo Salvataggio, Carica Selezionato, Annulla)
    for idx, btn in enumerate(sorted(buttons, key=_sort_pos)):
        base_label = btn.text.strip()
        label = base_label
        m_btn_row = _row_re.search(btn.container_path or "")
        if m_btn_row is not None:
            meta = row_meta.get(m_btn_row.group(1), {})
            ctx_name = meta.get("name", "")
            ctx_date = meta.get("date", "")
            if ctx_name and ctx_date and ctx_name.lower() not in label.lower():
                label = f"{base_label}: {ctx_name} ({ctx_date})"
            elif ctx_name and ctx_name.lower() not in label.lower():
                label = f"{base_label}: {ctx_name}"
        low_l = base_label.lower()
        hint = ""
        if ("carica" in low_l or "load" in low_l) and "elimina" not in low_l and "delete" not in low_l:
            hint = tr("Avvia la partita dal salvataggio selezionato (Ctrl Invio).", "Loads the selected save game (Ctrl Enter).")
        items.append(
            VirtualItem(
                item_id=f"load_btn:{base_label.lower()}:{idx}",
                label=label,
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=btn.enabled,
                checked=None,
                focused=btn.focused,
                section=tr("Azioni", "Actions"),
                target_point=btn.rect.client_center if btn.rect is not None else None,
                raw_path=btn.container_path,
                hint=hint,
            )
        )

    # 2. Savegame entries grouped by Y-bucket into clickable BUTTON rows
    stale_labels = {
        "carica partita", "load game", "salvataggi:", "saves:",
        "nuova partita", "new game", "multiplayer", "cooperativa", "cooperative",
        "dlc aggiuntivi", "additional content", "impostazioni", "settings",
        "crediti", "credits", "esci", "exit", "scenari", "scenarios",
    }
    row_groups: dict[str, list[tuple[int, int, RawWidgetNode, str]]] = {}
    loose_with_rect: list[tuple[int, int, RawWidgetNode, str]] = []
    unmerged_no_rect: list[tuple[RawWidgetNode, str]] = []

    for txt in sorted(texts, key=_sort_pos):
        val = txt.text.strip()
        low = val.lower()
        if not val or low in stale_labels or low.startswith(("versione:", "version:")):
            continue
        m_row = _row_re.search(txt.container_path or "")
        py, px = _sort_pos(txt)
        if m_row is not None:
            row_groups.setdefault(m_row.group(1), []).append((py, px, txt, val))
        elif txt.rect is not None and txt.rect.client_center is not None:
            loose_with_rect.append((py, px, txt, val))
        else:
            unmerged_no_rect.append((txt, val))

    buckets: list[list[tuple[int, int, RawWidgetNode, str]]] = list(row_groups.values())
    loose_buckets: list[list[tuple[int, int, RawWidgetNode, str]]] = []
    for entry in loose_with_rect:
        py, px = entry[0], entry[1]
        placed = False
        for lb in loose_buckets:
            if abs(py - lb[0][0]) <= 16 and any(abs(px - existing[1]) <= 280 for existing in lb):
                lb.append(entry)
                placed = True
                break
        if not placed:
            loose_buckets.append([entry])
    buckets.extend(loose_buckets)
    buckets.sort(key=lambda g: min((e[0], e[1]) for e in g))

    seen_rows: set[str] = set()
    for ridx, group in enumerate(buckets):
        ordered = sorted(group, key=lambda e: (e[1], e[0]))
        parts: list[str] = []
        for _py, _px, _nd, val in ordered:
            if val not in parts:
                parts.append(val)
        if not parts:
            continue
        row_key = " | ".join(parts)
        if row_key in seen_rows:
            continue
        seen_rows.add(row_key)
        anchor = next(
            (e[2] for e in ordered if e[2].rect is not None and e[2].rect.client_center is not None),
            ordered[0][2],
        )
        pt = anchor.rect.client_center if anchor.rect is not None else None
        has_pt = pt is not None
        items.append(
            VirtualItem(
                item_id=f"load_row:{ridx}:{parts[0].lower()[:24]}",
                label=parts[0],
                value=", ".join(parts[1:]),
                kind=VirtualItemKind.BUTTON if has_pt else VirtualItemKind.TEXT,
                enabled=bool(has_pt),
                checked=None,
                focused=False,
                section=tr("Salvataggi", "Saves"),
                target_point=pt,
                raw_path=anchor.container_path,
                announce_value=bool(parts[1:]),
                hint=tr(
                    "Invio seleziona questo salvataggio; Ctrl Invio lo carica.",
                    "Enter selects this save; Ctrl Enter loads it.",
                ) if has_pt else "",
            )
        )

    for uidx, (txt, val) in enumerate(unmerged_no_rect):
        if val in seen_rows:
            continue
        seen_rows.add(val)
        items.append(
            VirtualItem(
                item_id=f"load_txt:{uidx}:{val.lower()[:24]}",
                label=val,
                value="",
                kind=VirtualItemKind.TEXT,
                enabled=False,
                checked=None,
                focused=False,
                section=tr("Salvataggi", "Saves"),
                target_point=None,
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
