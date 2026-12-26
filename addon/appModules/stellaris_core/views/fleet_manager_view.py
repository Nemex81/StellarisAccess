"""Virtualized NVDA-first view builder for Stellaris fleet_manager_view.gui."""

from __future__ import annotations

import re

from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .models import VirtualItem, VirtualItemKind, VirtualView

_WS_RE = re.compile(r"\s+")
_ICON_PREFIX_RE = re.compile(
    r"\b(?:fleet_template_size|military_power|ship_stats_hitpoints|ship_stats_armor|ship_stats_shield)\s*",
    re.IGNORECASE,
)
_TAB_SPECS: tuple[tuple[str, str, str], ...] = (
    ("fm:tab:fleet_manager", "fleet_manager_tab", "Gestore Flotte"),
    ("fm:tab:ship_designer", "ship_designer_tab", "Progettista Navi"),
    ("fm:tab:creature_designer", "creature_designer_tab", "Progettista Creature"),
)
_ACTION_LABELS_IT: dict[str, str] = {
    "reinforce": "Rinforza Flotta",
    "add_ship_design": "Aggiungi Modello Nave",
    "upgrade": "Potenzia Flotta",
    "repair": "Ripara Flotta",
    "return": "Rientra alla Base Madre",
    "home_base_button": "Cambia Base Madre",
    "change_stance": "Cambia Assetto Flotta",
    "stop": "Ferma Flotta",
    "disband": "Sciogli Flotta",
    "rename_button": "Rinomina Flotta",
    "close": "Chiudi Gestore Flotte",
}


def _clean(value: str) -> str:
    txt = _WS_RE.sub(" ", (value or "").replace("\xa0", " ")).strip()
    return _ICON_PREFIX_RE.sub("", txt).strip()


def _find(
    widgets: list[RawWidgetNode],
    name_low: str,
    path_tok: str = "",
    kind: WidgetKind | None = None,
) -> RawWidgetNode | None:
    tok = path_tok.lower()
    for w in widgets:
        if w.name.lower() != name_low:
            continue
        if kind is not None and w.kind != kind:
            continue
        if tok and tok not in w.container_path.lower():
            continue
        return w
    return None


def _group_rows(widgets: list[RawWidgetNode], path_tok: str) -> list[list[RawWidgetNode]]:
    tok = path_tok.lower()
    groups: dict[str, list[RawWidgetNode]] = {}
    order: list[str] = []
    for w in widgets:
        if tok not in w.container_path.lower():
            continue
        parent = w.container_path.rsplit("/", 1)[0] if "/" in w.container_path else w.container_path
        if parent not in groups:
            groups[parent] = []
            order.append(parent)
        groups[parent].append(w)
    return [groups[k] for k in order]


def build_fleet_manager_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a linear NVDA view for Fleet Manager, ship composition, and reinforcements."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("fleet_manager_view", "Gestore Flotte", "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    # 1. Side view (Add Ship Design) prioritized when open
    side_vis = [w for w in vis if "fleet_manager_side_view" in w.container_path.lower() or "available_window" in w.container_path.lower()]
    if side_vis:
        for idx, row in enumerate(_group_rows(side_vis, "available_designs_grid")):
            texts = [_clean(w.text) for w in row if w.kind == WidgetKind.TEXT and _clean(w.text)]
            btn = next((w for w in row if w.kind == WidgetKind.BUTTON and w.rect and w.rect.client_center), None)
            if not texts and btn is None:
                continue
            target = btn.rect.client_center if (btn and btn.rect) else None
            items.append(
                VirtualItem(
                    item_id=f"fm:side:design:{idx}",
                    label=texts[0] if texts else f"Modello nave {idx + 1}",
                    value=", ".join(texts[1:]),
                    kind=VirtualItemKind.BUTTON if target is not None else VirtualItemKind.TEXT,
                    enabled=bool(btn.enabled) if btn else True,
                    checked=None,
                    focused=False,
                    section="Aggiungi Modello Nave",
                    target_point=target,
                    raw_path=row[0].container_path,
                )
            )
        side_close = _find(side_vis, "close", "", WidgetKind.BUTTON)
        if side_close is not None and side_close.rect and side_close.rect.client_center:
            items.append(
                VirtualItem(
                    item_id="fm:side:close",
                    label="Chiudi aggiunta modelli",
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(side_close.enabled),
                    checked=None,
                    focused=False,
                    section="Aggiungi Modello Nave",
                    target_point=side_close.rect.client_center,
                    raw_path=side_close.container_path,
                )
            )

    main_vis = [w for w in vis if "fleet_manager_side_view" not in w.container_path.lower()]

    # 2. Tabs (Z / X / C)
    for iid, bname, fallback_lbl in _TAB_SPECS:
        btn = _find(main_vis, bname, "", WidgetKind.BUTTON)
        if btn is not None:
            items.append(
                VirtualItem(
                    item_id=iid,
                    label=_clean(btn.text) or fallback_lbl,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section="Schede Gestione Navale",
                    target_point=btn.rect.client_center if btn.rect else None,
                    raw_path=btn.container_path,
                )
            )

    # 3. Capacity and global reinforcement
    nav_cap_nd = _find(main_vis, "naval_capacity_text", "", WidgetKind.TEXT)
    reinf_txt_nd = _find(main_vis, "reinforce_fleet_text", "", WidgetKind.TEXT)
    for iid, lbl, nd in (
        ("fm:info:naval_cap", "Capacità navale", nav_cap_nd),
        ("fm:info:reinforce_cost", "Rinforzi", reinf_txt_nd),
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
                    section="Capacità e Rinforzi",
                    target_point=None,
                    raw_path=nd.container_path if nd else "",
                )
            )
    for bname, lbl_fb in (
        ("reinforce_all", "Rinforza Tutte le Flotte"),
        ("create_new_fleet", "Crea Nuova Flotta"),
    ):
        btn = _find(main_vis, bname, "", WidgetKind.BUTTON)
        if btn is not None and btn.rect and btn.rect.client_center:
            items.append(
                VirtualItem(
                    item_id=f"fm:global:{bname}",
                    label=_clean(btn.text) or lbl_fb,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(btn.enabled),
                    checked=None,
                    focused=False,
                    section="Capacità e Rinforzi",
                    target_point=btn.rect.client_center,
                    raw_path=btn.container_path,
                )
            )

    # 4. Managed fleet templates
    for idx, row in enumerate(_group_rows(main_vis, "templates_grid")):
        texts = [_clean(w.text) for w in row if w.kind == WidgetKind.TEXT and _clean(w.text)]
        btn = next((w for w in row if w.kind == WidgetKind.BUTTON and w.rect and w.rect.client_center), None)
        if not texts and btn is None:
            continue
        target = btn.rect.client_center if (btn and btn.rect) else None
        if target is None:
            txt_hit = next((w for w in row if w.kind == WidgetKind.TEXT and w.rect and w.rect.client_center), None)
            target = txt_hit.rect.client_center if (txt_hit and txt_hit.rect) else None
        items.append(
            VirtualItem(
                item_id=f"fm:template:{idx}",
                label=texts[0] if texts else f"Flotta {idx + 1}",
                value=", ".join(texts[1:]),
                kind=VirtualItemKind.BUTTON if target is not None else VirtualItemKind.TEXT,
                enabled=bool(btn.enabled) if btn else True,
                checked=None,
                focused=False,
                section="Flotte Gestite",
                target_point=target,
                raw_path=row[0].container_path,
            )
        )

    # 5. Selected fleet summary & adjustable composition
    fname_nd = _find(main_vis, "fleet_name", "fleet_orders", WidgetKind.TEXT) or _find(main_vis, "fleet_name", "", WidgetKind.TEXT)
    fleet_name = _clean(fname_nd.text) if fname_nd else ""
    for iid, lbl, bname in (
        ("fm:sel:name", "Flotta selezionata", "fleet_name"),
        ("fm:sel:size", "Dimensione modello", "template_size"),
        ("fm:sel:power", "Potenza offensiva", "offensive_power"),
        ("fm:sel:health", "Scafo", "health"),
        ("fm:sel:armor", "Corazza", "armor"),
        ("fm:sel:shields", "Scudi", "shields"),
        ("fm:sel:order", "Ordine corrente", "current_order"),
        ("fm:sel:activity", "Attività", "current_activity"),
    ):
        nd = _find(main_vis, bname, "", WidgetKind.TEXT)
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
                    section="Flotta Selezionata",
                    target_point=None,
                    raw_path=nd.container_path if nd else "",
                )
            )

    for idx, row in enumerate(_group_rows(main_vis, "fleet_composition_grid")):
        name_nd = _find(row, "name", "", WidgetKind.TEXT)
        cnt_nd = _find(row, "ship_count", "", WidgetKind.TEXT)
        dec_btn = _find(row, "decrease_button", "", WidgetKind.BUTTON)
        inc_btn = _find(row, "increase_button", "", WidgetKind.BUTTON)
        texts = [_clean(w.text) for w in row if w.kind == WidgetKind.TEXT and _clean(w.text)]
        lbl = _clean(name_nd.text) if name_nd else (texts[0] if texts else f"Modello {idx + 1}")
        val = _clean(cnt_nd.text) if cnt_nd else (", ".join(texts[1:]) if len(texts) > 1 else "")
        has_spin = (
            (dec_btn is not None and dec_btn.rect and dec_btn.rect.client_center)
            or (inc_btn is not None and inc_btn.rect and inc_btn.rect.client_center)
        )
        items.append(
            VirtualItem(
                item_id=f"fm:comp:{idx}",
                label=lbl,
                value=val,
                kind=VirtualItemKind.SPIN_OPTION if has_spin else VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Flotta Selezionata",
                target_point=None,
                prev_point=dec_btn.rect.client_center if (dec_btn and dec_btn.rect) else None,
                next_point=inc_btn.rect.client_center if (inc_btn and inc_btn.rect) else None,
                prev_enabled=bool(dec_btn.enabled) if dec_btn is not None else False,
                next_enabled=bool(inc_btn.enabled) if inc_btn is not None else False,
                raw_path=row[0].container_path,
            )
        )

    # 6. Selected fleet actions
    for bname in (
        "reinforce",
        "add_ship_design",
        "upgrade",
        "repair",
        "return",
        "home_base_button",
        "change_stance",
        "stop",
        "rename_button",
        "disband",
        "close",
    ):
        btn = _find(main_vis, bname, "", WidgetKind.BUTTON)
        if btn is not None and btn.rect and btn.rect.client_center:
            iid = "fm:action:close" if bname == "close" else f"fm:action:{bname}"
            items.append(
                VirtualItem(
                    item_id=iid,
                    label=_clean(btn.text) or _ACTION_LABELS_IT.get(bname, bname),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(btn.enabled),
                    checked=None,
                    focused=bool(btn.focused),
                    section="Azioni Flotta",
                    target_point=btn.rect.client_center,
                    raw_path=btn.container_path,
                )
            )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    return VirtualView(
        view_id="fleet_manager_view",
        title="Gestore Flotte",
        subtitle=fleet_name or "Seleziona una flotta",
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def format_fleet_manager_summary(view: VirtualView) -> str:
    """Return concise linear Italian readout for Numpad Divide on fleet_manager_view."""
    vals = {i.item_id: i.value for i in view.items if i.value}
    parts: list[str] = []
    if vals.get("fm:info:naval_cap"):
        nc = vals["fm:info:naval_cap"]
        parts.append(nc + "." if nc.lower().startswith("capacit") else f"Capacità navale: {nc}.")
    if vals.get("fm:sel:name"):
        head = f"Flotta selezionata: {vals['fm:sel:name']}"
        if vals.get("fm:sel:size"):
            head += f", dimensione {vals['fm:sel:size']}"
        if vals.get("fm:sel:power"):
            head += f", potenza {vals['fm:sel:power']}"
        parts.append(head + ".")
    n_templates = sum(1 for i in view.items if i.item_id.startswith("fm:template:"))
    if n_templates == 1:
        parts.append("1 flotta gestita.")
    elif n_templates > 1:
        parts.append(f"{n_templates} flotte gestite.")
    return " ".join(parts) if parts else f"{view.title}. {view.subtitle}."
