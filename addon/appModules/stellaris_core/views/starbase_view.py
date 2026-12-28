"""Virtualized NVDA-first view builder for Stellaris starbase_view.gui (Starbase & Shipyard)."""

from __future__ import annotations

import re

from ..i18n import is_english, tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .models import VirtualItem, VirtualItemKind, VirtualView

_WS_RE = re.compile(r"\s+")
_TAB_SPECS: tuple[tuple[str, tuple[str, ...], str, str], ...] = (
    ("starbase:tab:starbase", ("starbase_tab", "starbase_tab_active"), "Base Stellare", "Starbase"),
    ("starbase:tab:defenses", ("defenses_tab", "defenses_tab_active"), "Difese", "Defenses"),
    ("starbase:tab:macro_builder", ("macro_builder_tab", "macro_builder_tab_active"), "Costruttore Flotta", "Fleet Builder"),
    ("starbase:tab:shipyard", ("shipyard_tab", "shipyard_tab_active"), "Cantiere Navale", "Shipyard"),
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
_ACTION_LABELS_EN: dict[str, str] = {
    "upgrade": "Upgrade Starbase",
    "retrofit": "Retrofit Platforms and Ships",
    "open_planet": "Open Planet",
    "previous_starbase": "Previous Starbase",
    "next_starbase": "Next Starbase",
    "goto": "Focus on Starbase",
    "open_ship_designs": "Open Ship Designer",
    "open_defense_designs": "Open Defense Designer",
    "close": "Close Starbase",
}


def _get_action_label(bname: str) -> str:
    table = _ACTION_LABELS_EN if is_english() else _ACTION_LABELS_IT
    return table.get(bname, bname)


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
        return VirtualView("starbase_view", tr("Base Stellare", "Starbase"), "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    sec_side = tr("Pannello Costruzione Laterale", "Side Construction Panel")
    sec_tabs = tr("Schede Base Stellare", "Starbase Tabs")
    sec_status = tr("Stato Base Stellare", "Starbase Status")
    sec_modules = tr("Moduli ed Edifici", "Modules and Buildings")
    sec_queue = tr("Coda di Costruzione", "Build Queue")
    sec_shipyard = tr("Cantiere Navale e Navi", "Shipyard and Ships")
    sec_actions = tr("Azioni Base Stellare", "Starbase Actions")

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
            label = texts[0] if texts else (_clean(btn.text) if btn else tr(f"Opzione {idx + 1}", f"Option {idx + 1}"))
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
                    section=sec_side,
                    target_point=target,
                    raw_path=row[0].container_path,
                    announce_value=bool(val),
                    hint=tr("Invio avvia o costruisce questa opzione della base stellare.", "Enter builds or applies this starbase option.") if (target is not None and (btn.enabled and not btn.clipped if btn is not None else True)) else "",
                )
            )
        side_close = _find(side_widgets, ("close",), "starbase_side_view", WidgetKind.BUTTON)
        if side_close is not None and side_close.rect and side_close.rect.client_center:
            items.append(
                VirtualItem(
                    item_id="starbase:side:close",
                    label=tr("Chiudi pannello laterale", "Close side panel"),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(side_close.enabled),
                    checked=None,
                    focused=False,
                    section=sec_side,
                    target_point=side_close.rect.client_center,
                    raw_path=side_close.container_path,
                )
            )

    main_vis = [w for w in vis if "starbase_side_view" not in w.container_path.lower()]

    # 2. Native tabs (Z / X / C / V)
    for item_id, names, it_lbl, en_lbl in _TAB_SPECS:
        btn = _find(main_vis, names, "", WidgetKind.BUTTON)
        if btn is not None:
            is_active = btn.name.lower().endswith("_active")
            lbl = _clean(btn.text) or tr(it_lbl, en_lbl)
            items.append(
                VirtualItem(
                    item_id=item_id,
                    label=lbl,
                    value=tr("attiva", "active") if is_active else "",
                    kind=VirtualItemKind.TAB,
                    enabled=True,
                    checked=is_active,
                    focused=False,
                    section=sec_tabs,
                    target_point=btn.rect.client_center if btn.rect else None,
                    raw_path=btn.container_path,
                )
            )

    # 3. Core status
    sb_name_candidates = [
        w
        for w in main_vis
        if w.kind == WidgetKind.TEXT
        and w.name.lower() == "name"
        and "starbase_view" in w.container_path.lower()
        and not any(tok in w.container_path.lower() for tok in ("modules_grid", "buildings_grid", "entries_list", "build_queue"))
    ]
    sb_name_nd = sb_name_candidates[0] if sb_name_candidates else _find(main_vis, ("name",), "starbase_view", WidgetKind.TEXT)
    class_nd = _find(main_vis, ("current_class_name",), "", WidgetKind.TEXT)
    next_nd = _find(main_vis, ("next_class_name",), "", WidgetKind.TEXT)
    mod_cap_nd = _find(main_vis, ("module_capacity",), "", WidgetKind.TEXT)
    def_cap_nd = _find(main_vis, ("defense_platform_capacity",), "", WidgetKind.TEXT)
    sensor_nd = _find(main_vis, ("sensor_range_value",), "", WidgetKind.TEXT)
    hl_det_nd = _find(main_vis, ("hyperlane_detection_value",), "", WidgetKind.TEXT)
    cloak_nd = _find(main_vis, ("cloaking",), "", WidgetKind.TEXT)
    no_constr_nd = _find(main_vis, ("no_constructions",), "", WidgetKind.TEXT)

    sb_name = _clean(sb_name_nd.text) if sb_name_nd else ""
    sb_class = _clean(class_nd.text) if class_nd else ""
    for iid, lbl, nd in (
        ("starbase:info:name", tr("Nome", "Name"), sb_name_nd),
        ("starbase:info:class", tr("Classe", "Class"), class_nd),
        ("starbase:info:next", tr("Prossimo potenziamento", "Next upgrade"), next_nd),
        ("starbase:info:module_cap", tr("Capacità moduli", "Module capacity"), mod_cap_nd),
        ("starbase:info:def_cap", tr("Capacità piattaforme difensive", "Defense platform capacity"), def_cap_nd),
        ("starbase:info:sensors", tr("Raggio sensori", "Sensor range"), sensor_nd),
        ("starbase:info:hyperlane", tr("Rilevamento iperlinee", "Hyperlane detection"), hl_det_nd),
        ("starbase:info:cloaking", tr("Occultamento", "Cloaking"), cloak_nd),
    ):
        val = _clean(nd.text) if nd else ""
        if iid == "starbase:info:next" and val:
            if val.lower().rstrip(":") in ("livello successivo", "next tier"):
                val = ""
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
                    section=sec_status,
                    target_point=None,
                    raw_path=nd.container_path if nd else "",
                )
            )

    # 4. Modules and buildings grids
    for sec_tok, prefix, it_lbl, en_lbl in (
        ("modules_grid", "starbase:module", "Slot modulo", "Module slot"),
        ("buildings_grid", "starbase:building", "Slot edificio", "Building slot"),
    ):
        rows = _group_grid_or_list_rows(main_vis, (sec_tok,))
        for idx, row in enumerate(rows):
            texts = [_clean(w.text) for w in row if w.kind == WidgetKind.TEXT and _clean(w.text)]
            btn = _pick_row_button(row)
            label = texts[0] if texts else tr(f"{it_lbl} {idx + 1}", f"{en_lbl} {idx + 1}")
            val = ", ".join(texts[1:]) if len(texts) > 1 else (tr("occupato", "occupied") if texts else tr("vuoto", "empty"))
            items.append(
                VirtualItem(
                    item_id=f"{prefix}:{idx}",
                    label=label,
                    value=val,
                    kind=VirtualItemKind.BUTTON if (btn and btn.rect and btn.rect.client_center) else VirtualItemKind.TEXT,
                    enabled=bool(btn.enabled) if btn else True,
                    checked=None,
                    focused=False,
                    section=sec_modules,
                    target_point=btn.rect.client_center if (btn and btn.rect) else None,
                    raw_path=row[0].container_path,
                    announce_value=bool(val),
                    hint=tr("Invio apre il pannello di costruzione o sostituzione per questo slot.", "Enter opens the build or replace panel for this slot.") if (btn and btn.rect and btn.rect.client_center and btn.enabled and not btn.clipped) else "",
                )
            )

    # 5. Shipyard / build queue entries (exclude build_queue_info/no_constructions & background)
    queue_candidates = [
        w
        for w in main_vis
        if w.name.lower() not in ("no_constructions", "build_queue_background")
        and (
            "build_queue_list" in w.container_path.lower()
            or "entries_list" in w.container_path.lower()
            or re.search(r"build_queue_info/\d+/", w.container_path.lower())
        )
    ]
    queue_rows = _group_grid_or_list_rows(queue_candidates, ("build_queue_list", "entries_list", "build_queue_info"))
    if queue_rows:
        for idx, row in enumerate(queue_rows):
            texts = [_clean(w.text) for w in row if w.kind == WidgetKind.TEXT and _clean(w.text)]
            cancel_btn = _find(row, ("cancel_button",), "", WidgetKind.BUTTON)
            pick = cancel_btn if (cancel_btn and cancel_btn.rect and cancel_btn.rect.client_center) else _pick_row_button(row)
            if not texts and pick is None:
                continue
            label = texts[0] if texts else tr(f"Costruzione {idx + 1}", f"Construction {idx + 1}")
            val = ", ".join(texts[1:]) if len(texts) > 1 else ""
            if cancel_btn is not None:
                val = f"{val}, {tr('Invio annulla', 'Enter cancels')}".strip(", ")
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
                    section=sec_queue if is_queue else sec_shipyard,
                    target_point=pick.rect.client_center if (pick and pick.rect) else None,
                    raw_path=row[0].container_path,
                    announce_value=bool(val),
                    hint=(
                        tr("Invio annulla questa voce in coda.", "Enter cancels this queued item.")
                        if (is_queue and cancel_btn is not None)
                        else tr("Voce già in coda di costruzione.", "Item already in build queue.")
                        if is_queue
                        else tr("Invio avvia la costruzione di questa nave.", "Enter queues construction of this ship.")
                    ) if (pick and pick.rect and pick.rect.client_center and pick.enabled and not pick.clipped) else "",
                )
            )
    elif no_constr_nd is not None and _clean(no_constr_nd.text):
        items.append(
            VirtualItem(
                item_id="starbase:queue:empty",
                label=tr("Coda di costruzione", "Build queue"),
                value=_clean(no_constr_nd.text),
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_queue,
                target_point=None,
                raw_path=no_constr_nd.container_path,
            )
        )

    # 6. Actions (exclude side view close)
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
            btn_lbl = _clean(btn.text)
            if not btn_lbl or btn_lbl.endswith(":"):
                btn_lbl = _get_action_label(bname)
            items.append(
                VirtualItem(
                    item_id=iid,
                    label=btn_lbl,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(btn.enabled),
                    checked=None,
                    focused=bool(btn.focused),
                    section=sec_actions,
                    target_point=btn.rect.client_center,
                    raw_path=btn.container_path,
                    hint=(
                        tr("Passa alla base stellare precedente (Alt Freccia Sinistra).", "Switches to the previous starbase (Alt Left Arrow).")
                        if bname == "previous_starbase"
                        else tr("Passa alla base stellare successiva (Alt Freccia Destra).", "Switches to the next starbase (Alt Right Arrow).")
                        if bname == "next_starbase"
                        else tr("Chiude la finestra base stellare (Escape).", "Closes the starbase window (Escape).")
                        if bname == "close"
                        else tr("Invio attiva questa azione sulla base stellare.", "Enter activates this starbase action.")
                    ) if (btn.enabled and not btn.clipped) else "",
                )
            )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    sub_parts = [p for p in (sb_name, sb_class) if p]
    return VirtualView(
        view_id="starbase_view",
        title=tr("Base Stellare e Cantiere", "Starbase and Shipyard"),
        subtitle=", ".join(sub_parts),
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
        focus_key="starbase_view:side" if side_widgets else "starbase_view:main",
    )


def format_starbase_summary(view: VirtualView) -> str:
    """Return concise linear bilingual readout for Numpad Divide on starbase_view."""
    vals = {i.item_id: i.value for i in view.items if i.value}
    parts: list[str] = []
    if vals.get("starbase:info:name"):
        head = tr(f"Base stellare: {vals['starbase:info:name']}", f"Starbase: {vals['starbase:info:name']}")
        if vals.get("starbase:info:class"):
            head += f", {vals['starbase:info:class']}"
        parts.append(head + ".")
    if vals.get("starbase:info:module_cap"):
        parts.append(tr(f"Capacità moduli: {vals['starbase:info:module_cap']}.", f"Module capacity: {vals['starbase:info:module_cap']}."))
    if vals.get("starbase:info:def_cap"):
        parts.append(tr(f"Difese: {vals['starbase:info:def_cap']}.", f"Defenses: {vals['starbase:info:def_cap']}."))
    q_count = sum(1 for i in view.items if i.item_id.startswith("starbase:queue:") and i.item_id != "starbase:queue:empty")
    if q_count:
        if q_count == 1:
            parts.append(tr("1 costruzione in coda.", "1 item in queue."))
        else:
            parts.append(tr(f"{q_count} costruzioni in coda.", f"{q_count} items in queue."))
    elif vals.get("starbase:queue:empty"):
        parts.append(vals["starbase:queue:empty"] + ".")
    return " ".join(parts) if parts else f"{view.title}. {view.subtitle}."
