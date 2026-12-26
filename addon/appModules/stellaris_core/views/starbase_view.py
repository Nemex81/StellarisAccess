"""Virtualized NVDA-first view builder for Stellaris starbase_view.gui (Starbase & Shipyard)."""

from __future__ import annotations

import re

from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .models import VirtualItem, VirtualItemKind, VirtualView

_WS_RE = re.compile(r"\s+")
_TAB_SPECS: tuple[tuple[str, tuple[str, ...], str], ...] = (
    ("starbase:tab:starbase", ("starbase_tab", "starbase_tab_active"), "Base Stellare"),
    ("starbase:tab:defenses", ("defenses_tab", "defenses_tab_active"), "Difese"),
    ("starbase:tab:macro_builder", ("macro_builder_tab", "macro_builder_tab_active"), "Costruttore Flotta"),
    ("starbase:tab:shipyard", ("shipyard_tab", "shipyard_tab_active"), "Cantiere Navale"),
)
_ACTION_LABELS_IT: dict[str, str] = {
    "upgrade": "Potenzia Base Stellare",
    "retrofit": "Aggiorna Piattaforme e Navi",
    "open_planet": "Apri Pianeta",
    "previous_starbase": "Base Stellare precedente",
    "next_starbase": "Base Stellare successiva",
    "goto": "Centra sulla Base Stellare",
    "open_ship_designs": "Apri Progettista Navi",
    "open_defense_designs": "Apri Progettista Difese",
    "close": "Chiudi Base Stellare",
}


def _clean(value: str) -> str:
    return _WS_RE.sub(" ", (value or "").replace("\xa0", " ")).strip()


def _find(
    widgets: list[RawWidgetNode],
    names: tuple[str, ...],
    path_tok: str = "",
    kind: WidgetKind | None = None,
) -> RawWidgetNode | None:
    nset = {n.lower() for n in names}
    tok = path_tok.lower()
    for w in widgets:
        if w.name.lower() not in nset:
            continue
        if kind is not None and w.kind != kind:
            continue
        if tok and tok not in w.container_path.lower():
            continue
        return w
    return None


def _group_grid_or_list_rows(
    widgets: list[RawWidgetNode],
    path_tokens: tuple[str, ...],
) -> list[list[RawWidgetNode]]:
    groups: dict[str, list[RawWidgetNode]] = {}
    order: list[str] = []
    for w in widgets:
        pl = w.container_path.lower()
        if not any(tok in pl for tok in path_tokens):
            continue
        # Group by immediate parent container path
        parent = w.container_path.rsplit("/", 1)[0] if "/" in w.container_path else w.container_path
        if parent not in groups:
            groups[parent] = []
            order.append(parent)
        groups[parent].append(w)
    return [groups[k] for k in order]


def _pick_row_button(row: list[RawWidgetNode]) -> RawWidgetNode | None:
    btns = [w for w in row if w.kind == WidgetKind.BUTTON and w.enabled and w.rect and w.rect.client_center]
    if btns:
        return btns[0]
    for w in row:
        if w.kind == WidgetKind.TEXT and w.rect and w.rect.client_center and _clean(w.text):
            return w
    return None


def build_starbase_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a linear NVDA view for Starbase overview, modules, defenses, shipyard, and build queue."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("starbase_view", "Base Stellare", "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    # 1. Side construction panel first when open so Escape and keyboard access are immediate.
    side_widgets = [w for w in vis if "starbase_side_view" in w.container_path.lower()]
    if side_widgets:
        side_rows = _group_grid_or_list_rows(side_widgets, ("starbase_side_view/",))
        for idx, row in enumerate(side_rows):
            texts = [_clean(w.text) for w in row if w.kind == WidgetKind.TEXT and _clean(w.text)]
            btn = next(
                (w for w in row if w.kind == WidgetKind.BUTTON and w.name.lower() != "close"),
                None,
            )
            if not texts and btn is None:
                continue
            label = texts[0] if texts else (_clean(btn.text) if btn else f"Opzione {idx + 1}")
            val = ", ".join(texts[1:]) if len(texts) > 1 else ""
            target = btn.rect.client_center if (btn and btn.rect and btn.rect.client_center) else None
            if target is None:
                alt = _pick_row_button(row)
                target = alt.rect.client_center if (alt and alt.rect) else None
            items.append(
                VirtualItem(
                    item_id=f"starbase:side:item:{idx}",
                    label=label,
                    value=val,
                    kind=VirtualItemKind.BUTTON if target is not None else VirtualItemKind.TEXT,
                    enabled=bool(btn.enabled) if btn is not None else True,
                    checked=None,
                    focused=False,
                    section="Pannello Costruzione Laterale",
                    target_point=target,
                    raw_path=row[0].container_path,
                )
            )
        side_close = _find(side_widgets, ("close",), "starbase_side_view", WidgetKind.BUTTON)
        if side_close is not None and side_close.rect and side_close.rect.client_center:
            items.append(
                VirtualItem(
                    item_id="starbase:side:close",
                    label="Chiudi pannello laterale",
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(side_close.enabled),
                    checked=None,
                    focused=False,
                    section="Pannello Costruzione Laterale",
                    target_point=side_close.rect.client_center,
                    raw_path=side_close.container_path,
                )
            )

    # 2. Native tabs (Z / X / C / V)
    for item_id, names, fallback_lbl in _TAB_SPECS:
        btn = _find(vis, names, "", WidgetKind.BUTTON)
        if btn is not None:
            is_active = btn.name.lower().endswith("_active")
            lbl = _clean(btn.text) or fallback_lbl
            items.append(
                VirtualItem(
                    item_id=item_id,
                    label=lbl,
                    value="attiva" if is_active else "",
                    kind=VirtualItemKind.BUTTON,
                    enabled=True,
                    checked=is_active,
                    focused=False,
                    section="Schede Base Stellare",
                    target_point=btn.rect.client_center if btn.rect else None,
                    raw_path=btn.container_path,
                )
            )

    # 3. Core status
    sb_name_nd = _find(vis, ("name",), "starbase_view", WidgetKind.TEXT)
    class_nd = _find(vis, ("current_class_name",), "", WidgetKind.TEXT)
    next_nd = _find(vis, ("next_class_name",), "", WidgetKind.TEXT)
    mod_cap_nd = _find(vis, ("module_capacity",), "", WidgetKind.TEXT)
    def_cap_nd = _find(vis, ("defense_platform_capacity",), "", WidgetKind.TEXT)
    sensor_nd = _find(vis, ("sensor_range_value",), "", WidgetKind.TEXT)
    hl_det_nd = _find(vis, ("hyperlane_detection_value",), "", WidgetKind.TEXT)
    cloak_nd = _find(vis, ("cloaking",), "", WidgetKind.TEXT)
    no_constr_nd = _find(vis, ("no_constructions",), "", WidgetKind.TEXT)

    sb_name = _clean(sb_name_nd.text) if sb_name_nd else ""
    sb_class = _clean(class_nd.text) if class_nd else ""
    for iid, lbl, nd in (
        ("starbase:info:name", "Nome", sb_name_nd),
        ("starbase:info:class", "Classe", class_nd),
        ("starbase:info:next", "Prossimo potenziamento", next_nd),
        ("starbase:info:module_cap", "Capacità moduli", mod_cap_nd),
        ("starbase:info:def_cap", "Capacità piattaforme difensive", def_cap_nd),
        ("starbase:info:sensors", "Raggio sensori", sensor_nd),
        ("starbase:info:hyperlane", "Rilevamento iperlinee", hl_det_nd),
        ("starbase:info:cloaking", "Occultamento", cloak_nd),
    ):
        val = _clean(nd.text) if nd else ""
        if val:
            items.append(
                VirtualItem(
                    item_id=iid,
                    label=lbl,
                    value=val,
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section="Stato Base Stellare",
                    target_point=None,
                    raw_path=nd.container_path if nd else "",
                )
            )

    # 4. Modules and buildings grids
    for sec_tok, prefix, default_lbl in (
        ("modules_grid", "starbase:module", "Slot modulo"),
        ("buildings_grid", "starbase:building", "Slot edificio"),
    ):
        rows = _group_grid_or_list_rows(vis, (sec_tok,))
        for idx, row in enumerate(rows):
            texts = [_clean(w.text) for w in row if w.kind == WidgetKind.TEXT and _clean(w.text)]
            btn = _pick_row_button(row)
            label = texts[0] if texts else f"{default_lbl} {idx + 1}"
            val = ", ".join(texts[1:]) if len(texts) > 1 else ("occupato" if texts else "vuoto")
            items.append(
                VirtualItem(
                    item_id=f"{prefix}:{idx}",
                    label=label,
                    value=val,
                    kind=VirtualItemKind.BUTTON if (btn and btn.rect and btn.rect.client_center) else VirtualItemKind.TEXT,
                    enabled=bool(btn.enabled) if btn else True,
                    checked=None,
                    focused=False,
                    section="Moduli ed Edifici",
                    target_point=btn.rect.client_center if (btn and btn.rect) else None,
                    raw_path=row[0].container_path,
                )
            )

    # 5. Shipyard / build queue entries
    queue_rows = _group_grid_or_list_rows(vis, ("build_queue", "entries_list"))
    if queue_rows:
        for idx, row in enumerate(queue_rows):
            texts = [_clean(w.text) for w in row if w.kind == WidgetKind.TEXT and _clean(w.text)]
            cancel_btn = _find(row, ("cancel_button",), "", WidgetKind.BUTTON)
            pick = cancel_btn if (cancel_btn and cancel_btn.rect and cancel_btn.rect.client_center) else _pick_row_button(row)
            if not texts and pick is None:
                continue
            label = texts[0] if texts else f"Costruzione {idx + 1}"
            val = ", ".join(texts[1:]) if len(texts) > 1 else ""
            if cancel_btn is not None:
                val = f"{val}, Invio annulla".strip(", ")
            is_queue = "build_queue" in row[0].container_path.lower()
            items.append(
                VirtualItem(
                    item_id=f"starbase:{'queue' if is_queue else 'ship'}:{idx}",
                    label=label,
                    value=val,
                    kind=VirtualItemKind.BUTTON if (pick and pick.rect and pick.rect.client_center) else VirtualItemKind.TEXT,
                    enabled=bool(pick.enabled) if pick else True,
                    checked=None,
                    focused=False,
                    section="Coda di Costruzione" if is_queue else "Cantiere Navale e Navi",
                    target_point=pick.rect.client_center if (pick and pick.rect) else None,
                    raw_path=row[0].container_path,
                )
            )
    elif no_constr_nd is not None and _clean(no_constr_nd.text):
        items.append(
            VirtualItem(
                item_id="starbase:queue:empty",
                label="Coda di costruzione",
                value=_clean(no_constr_nd.text),
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Coda di Costruzione",
                target_point=None,
                raw_path=no_constr_nd.container_path,
            )
        )

    # 6. Actions (exclude side view close)
    main_vis = [w for w in vis if "starbase_side_view" not in w.container_path.lower()]
    for bname in (
        "upgrade",
        "retrofit",
        "open_planet",
        "open_ship_designs",
        "open_defense_designs",
        "previous_starbase",
        "next_starbase",
        "goto",
        "close",
    ):
        btn = _find(main_vis, (bname,), "", WidgetKind.BUTTON)
        if btn is not None and btn.rect and btn.rect.client_center:
            iid = "starbase:action:close" if bname == "close" else f"starbase:action:{bname}"
            items.append(
                VirtualItem(
                    item_id=iid,
                    label=_clean(btn.text) or _ACTION_LABELS_IT.get(bname, bname),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(btn.enabled),
                    checked=None,
                    focused=bool(btn.focused),
                    section="Azioni Base Stellare",
                    target_point=btn.rect.client_center,
                    raw_path=btn.container_path,
                )
            )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    sub_parts = [p for p in (sb_name, sb_class) if p]
    return VirtualView(
        view_id="starbase_view",
        title="Base Stellare e Cantiere",
        subtitle=", ".join(sub_parts),
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def format_starbase_summary(view: VirtualView) -> str:
    """Return concise linear Italian readout for Numpad Divide on starbase_view."""
    vals = {i.item_id: i.value for i in view.items if i.value}
    parts: list[str] = []
    if vals.get("starbase:info:name"):
        head = f"Base stellare: {vals['starbase:info:name']}"
        if vals.get("starbase:info:class"):
            head += f", {vals['starbase:info:class']}"
        parts.append(head + ".")
    if vals.get("starbase:info:module_cap"):
        parts.append(f"Capacità moduli: {vals['starbase:info:module_cap']}.")
    if vals.get("starbase:info:def_cap"):
        parts.append(f"Difese: {vals['starbase:info:def_cap']}.")
    q_count = sum(1 for i in view.items if i.item_id.startswith("starbase:queue:") and i.item_id != "starbase:queue:empty")
    if q_count:
        parts.append(f"{q_count} costruzioni in coda.")
    elif vals.get("starbase:queue:empty"):
        parts.append(vals["starbase:queue:empty"] + ".")
    return " ".join(parts) if parts else f"{view.title}. {view.subtitle}."
