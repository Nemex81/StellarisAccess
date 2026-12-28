"""Virtualized NVDA-first view builder for Stellaris fleet_manager_view.gui."""

from __future__ import annotations

import re

from ..i18n import is_english, tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .models import VirtualItem, VirtualItemKind, VirtualView

_WS_RE = re.compile(r"\s+")
_ICON_PREFIX_RE = re.compile(
    r"\b(?:fleet_template_size|military_power|ship_stats_hitpoints|ship_stats_armor|ship_stats_shield)\s*",
    re.IGNORECASE,
)
_TAB_SPECS: tuple[tuple[str, tuple[str, ...], str, str], ...] = (
    ("fm:tab:fleet_manager", ("fleet_manager_tab_active", "fleet_manager_tab", "fleet_manager_tab_inactive"), "Gestore Flotte", "Fleet Manager"),
    ("fm:tab:ship_designer", ("ship_designer_tab_active", "ship_designer_tab", "ship_designer_tab_inactive"), "Progettista Navi", "Ship Designer"),
    ("fm:tab:creature_designer", ("creature_designer_tab_active", "creature_designer_tab", "creature_designer_tab_inactive"), "Progettista Creature", "Creature Designer"),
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
_ACTION_LABELS_EN: dict[str, str] = {
    "reinforce": "Reinforce Fleet",
    "add_ship_design": "Add Ship Design",
    "upgrade": "Upgrade Fleet",
    "repair": "Repair Fleet",
    "return": "Return to Home Base",
    "home_base_button": "Change Home Base",
    "change_stance": "Change Fleet Stance",
    "stop": "Stop Fleet",
    "disband": "Disband Fleet",
    "rename_button": "Rename Fleet",
    "close": "Close Fleet Manager",
}


def _get_action_label(bname: str) -> str:
    table = _ACTION_LABELS_EN if is_english() else _ACTION_LABELS_IT
    return table.get(bname, bname)


_STAT_VALUE_PREFIX_RE = re.compile(
    r"^(?:(?:fleet_template_size|fleet_size|navy_size|naval_capacity|military_power|ship_stats_hitpoints|ship_stats_armor|ship_stats_shield|capacit[àa]\s+navale|naval\s+capacity|dimensione\s+flotta|fleet\s+size|potenza\s+militare|military\s+power|scafo|hull|corazza|armor|scudi|shields?)(?::\s*|\s+))+",
    re.IGNORECASE,
)


def _clean(value: str) -> str:
    txt = _WS_RE.sub(" ", (value or "").replace("\xa0", " ")).strip()
    return _ICON_PREFIX_RE.sub("", txt).strip()


def _clean_stat_value(value: str) -> str:
    return _STAT_VALUE_PREFIX_RE.sub("", _clean(value)).strip()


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
        return VirtualView("fleet_manager_view", tr("Gestore Flotte", "Fleet Manager"), "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    sec_add = tr("Aggiungi Modello Nave", "Add Ship Design")
    sec_tabs = tr("Schede Gestione Navale", "Naval Management Tabs")
    sec_cap = tr("Capacità e Rinforzi", "Capacity and Reinforcements")
    sec_templates = tr("Flotte Gestite", "Managed Fleets")
    sec_selected = tr("Flotta Selezionata", "Selected Fleet")
    sec_actions = tr("Azioni Flotta", "Fleet Actions")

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
                    label=texts[0] if texts else tr(f"Modello nave {idx + 1}", f"Ship design {idx + 1}"),
                    value=", ".join(texts[1:]),
                    kind=VirtualItemKind.BUTTON if target is not None else VirtualItemKind.TEXT,
                    enabled=bool(btn.enabled) if btn else True,
                    checked=None,
                    focused=False,
                    section=sec_add,
                    target_point=target,
                    raw_path=row[0].container_path,
                    announce_value=bool(texts[1:]),
                    hint=tr("Invio aggiunge questo modello alla flotta selezionata.", "Enter adds this design to the selected fleet.") if (target is not None and (btn.enabled if btn else True)) else "",
                )
            )
        side_close = _find(side_vis, "close", "", WidgetKind.BUTTON)
        if side_close is not None and side_close.rect and side_close.rect.client_center:
            items.append(
                VirtualItem(
                    item_id="fm:side:close",
                    label=tr("Chiudi aggiunta modelli", "Close add designs"),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(side_close.enabled),
                    checked=None,
                    focused=False,
                    section=sec_add,
                    target_point=side_close.rect.client_center,
                    raw_path=side_close.container_path,
                    hint=tr("Chiude il pannello aggiunta modelli (Escape).", "Closes the add designs panel (Escape).") if (side_close.enabled and not side_close.clipped) else "",
                )
            )

    main_vis = [w for w in vis if "fleet_manager_side_view" not in w.container_path.lower()]

    # 2. Tabs (Z / X / C)
    tab_cands: list[tuple[str, RawWidgetNode, str, str]] = []
    for iid, names, it_lbl, en_lbl in _TAB_SPECS:
        btn = None
        for cand_name in names:
            btn = _find(main_vis, cand_name, "", WidgetKind.BUTTON)
            if btn is not None:
                break
        if btn is not None:
            tab_cands.append((iid, btn, it_lbl, en_lbl))
    any_explicit_active = any(
        b.name.lower().endswith("_active")
        or ("_active" in (b.sprite_name or "").lower() and "inactive" not in (b.sprite_name or "").lower())
        for _iid, b, _it, _en in tab_cands
    )
    for iid, btn, it_lbl, en_lbl in tab_cands:
        nl = btn.name.lower()
        sp = (btn.sprite_name or "").lower()
        if nl.endswith("_active") or ("_active" in sp and "inactive" not in sp):
            is_act = True
        elif nl.endswith("_inactive") or "inactive" in sp:
            is_act = False
        elif not any_explicit_active and iid == "fm:tab:fleet_manager":
            is_act = True
        else:
            is_act = False
        items.append(
            VirtualItem(
                item_id=iid,
                label=_clean(btn.text) or tr(it_lbl, en_lbl),
                value=tr("attiva", "active") if is_act else "",
                kind=VirtualItemKind.TAB,
                enabled=bool(btn.enabled),
                checked=is_act,
                focused=bool(btn.focused),
                section=sec_tabs,
                target_point=btn.rect.client_center if btn.rect else None,
                raw_path=btn.container_path,
            )
        )

    # 3. Capacity and global reinforcement
    nav_cap_nd = _find(main_vis, "naval_capacity_text", "", WidgetKind.TEXT)
    reinf_txt_nd = _find(main_vis, "reinforce_fleet_text", "", WidgetKind.TEXT)
    for iid, lbl, nd in (
        ("fm:info:naval_cap", tr("Capacità navale", "Naval capacity"), nav_cap_nd),
        ("fm:info:reinforce_cost", tr("Rinforzi", "Reinforcements"), reinf_txt_nd),
    ):
        val = _clean_stat_value(nd.text) if (nd and iid == "fm:info:naval_cap") else (_clean(nd.text) if nd else "")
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
                    section=sec_cap,
                    target_point=None,
                    raw_path=nd.container_path if nd else "",
                )
            )
    for bname, lbl_fb, hint_txt in (
        (
            "reinforce_all",
            tr("Rinforza Tutte le Flotte", "Reinforce All Fleets"),
            tr("Invio avvia il rinforzo automatico di tutte le flotte.", "Enter reinforces all fleets automatically."),
        ),
        (
            "create_new_fleet",
            tr("Crea Nuova Flotta", "Create New Fleet"),
            tr("Invio crea un nuovo modello di flotta vuoto.", "Enter creates a new empty fleet template."),
        ),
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
                    section=sec_cap,
                    target_point=btn.rect.client_center,
                    raw_path=btn.container_path,
                    clipped=bool(btn.clipped),
                    hint=hint_txt if (btn.enabled and not btn.clipped) else "",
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
                label=texts[0] if texts else tr(f"Flotta {idx + 1}", f"Fleet {idx + 1}"),
                value=", ".join(texts[1:]),
                kind=VirtualItemKind.BUTTON if target is not None else VirtualItemKind.TEXT,
                enabled=bool(btn.enabled) if btn else True,
                checked=None,
                focused=False,
                section=sec_templates,
                target_point=target,
                raw_path=row[0].container_path,
                announce_value=bool(texts[1:]),
                hint=tr("Invio seleziona questa flotta per gestirne modelli e rinforzi.", "Enter selects this fleet to manage designs and reinforcements.") if (target is not None and (btn.enabled if btn else True)) else "",
            )
        )

    # 5. Selected fleet summary & adjustable composition
    fname_nd = _find(main_vis, "fleet_name", "fleet_orders", WidgetKind.TEXT) or _find(main_vis, "fleet_name", "", WidgetKind.TEXT)
    fleet_name = _clean(fname_nd.text) if fname_nd else ""
    for iid, lbl, bname in (
        ("fm:sel:name", tr("Flotta selezionata", "Selected fleet"), "fleet_name"),
        ("fm:sel:size", tr("Dimensione modello", "Template size"), "template_size"),
        ("fm:sel:power", tr("Potenza offensiva", "Offensive power"), "offensive_power"),
        ("fm:sel:health", tr("Scafo", "Hull"), "health"),
        ("fm:sel:armor", tr("Corazza", "Armor"), "armor"),
        ("fm:sel:shields", tr("Scudi", "Shields"), "shields"),
        ("fm:sel:order", tr("Ordine corrente", "Current order"), "current_order"),
        ("fm:sel:activity", tr("Attività", "Activity"), "current_activity"),
    ):
        nd = _find(main_vis, bname, "", WidgetKind.TEXT)
        val = _clean_stat_value(nd.text) if (nd and iid in ("fm:sel:size", "fm:sel:power", "fm:sel:health", "fm:sel:armor", "fm:sel:shields")) else (_clean(nd.text) if nd else "")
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
                    section=sec_selected,
                    target_point=None,
                    raw_path=nd.container_path if nd else "",
                )
            )

    comp_row_re = re.compile(r"^(.*?fleet_composition_grid/(?:[^/]+/)*row_\d+)/", re.IGNORECASE)
    comp_groups: dict[str, list[RawWidgetNode]] = {}
    comp_order: list[str] = []
    for w in main_vis:
        pl = w.container_path.lower()
        if "fleet_composition_grid/" not in pl:
            continue
        m_cg = comp_row_re.search(w.container_path)
        if m_cg:
            key = m_cg.group(1)
        else:
            tail = pl.split("fleet_composition_grid/", 1)[1]
            if "/" not in tail:
                continue
            key = w.container_path.rsplit("/", 1)[0]
        if key not in comp_groups:
            comp_groups[key] = []
            comp_order.append(key)
        comp_groups[key].append(w)

    for idx, rkey in enumerate(comp_order):
        row = comp_groups[rkey]
        size_nd = _find(row, "size", "", WidgetKind.TEXT)
        name_nd = _find(row, "name", "", WidgetKind.TEXT)
        autogen_nd = _find(row, "auto_gen", "", WidgetKind.TEXT)
        cnt_nd = _find(row, "ship_count", "", WidgetKind.TEXT)
        tpl_cnt_nd = _find(row, "template_count", "", WidgetKind.TEXT)
        pwr_nd = _find(row, "offensive_power", "", WidgetKind.TEXT)
        dec_btn = _find(row, "decrease_button", "", WidgetKind.BUTTON)
        inc_btn = _find(row, "increase_button", "", WidgetKind.BUTTON)
        texts = [_clean(w.text) for w in row if w.kind == WidgetKind.TEXT and _clean(w.text)]
        size_txt = _clean(size_nd.text) if size_nd else ""
        name_txt = _clean(name_nd.text) if name_nd else ""
        if size_txt and name_txt and size_txt.lower() not in name_txt.lower():
            lbl = f"{size_txt} - {name_txt}"
        elif name_txt:
            lbl = name_txt
        elif size_txt:
            lbl = size_txt
        elif tpl_cnt_nd is not None and _clean(tpl_cnt_nd.text):
            lbl = tr("Modelli in flotta", "Templates in fleet")
        else:
            non_num = next((t for t in texts if not re.match(r"^\d+(?:/\d+)?$", t)), "")
            lbl = non_num or (texts[0] if texts else tr(f"Modello {idx + 1}", f"Design {idx + 1}"))
        val_parts: list[str] = []
        cnt_txt = _clean(cnt_nd.text) if cnt_nd else (_clean(tpl_cnt_nd.text) if tpl_cnt_nd else "")
        if cnt_txt:
            val_parts.append(cnt_txt)
        elif not name_nd and not size_nd and len(texts) > 1:
            val_parts.extend(texts[1:])
        ag_txt = _clean(autogen_nd.text) if autogen_nd else ""
        if ag_txt:
            val_parts.append(ag_txt)
        pwr_txt = _clean_stat_value(pwr_nd.text) if pwr_nd else ""
        if pwr_txt:
            val_parts.append(tr(f"potenza {pwr_txt}", f"power {pwr_txt}"))
        val = ", ".join(val_parts)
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
                section=sec_selected,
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
                    label=_clean(btn.text) or _get_action_label(bname),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(btn.enabled),
                    checked=None,
                    focused=bool(btn.focused),
                    section=sec_actions,
                    target_point=btn.rect.client_center,
                    raw_path=btn.container_path,
                    hint=(
                        tr("Chiude il Gestore Flotte (Escape).", "Closes Fleet Manager (Escape).")
                        if bname == "close"
                        else tr("Apre il pannello per aggiungere modelli nave alla flotta.", "Opens the panel to add ship designs to this fleet.")
                        if bname == "add_ship_design"
                        else tr("Ordina la costruzione dei rinforzi mancanti per questa flotta.", "Orders missing reinforcements for this fleet.")
                        if bname == "reinforce"
                        else tr("Invio attiva questa azione sulla flotta selezionata.", "Enter activates this action on the selected fleet.")
                        if bname != "disband"
                        else ""
                    ) if (btn.enabled and not btn.clipped) else "",
                )
            )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    return VirtualView(
        view_id="fleet_manager_view",
        title=tr("Gestore Flotte", "Fleet Manager"),
        subtitle=fleet_name or tr("Seleziona una flotta", "Select a fleet"),
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
        focus_key="fleet_manager_view:side" if side_vis else "fleet_manager_view:main",
    )


def format_fleet_manager_summary(view: VirtualView) -> str:
    """Return concise linear bilingual readout for Numpad Divide on fleet_manager_view."""
    vals = {i.item_id: i.value for i in view.items if i.value}
    parts: list[str] = []
    if vals.get("fm:info:naval_cap"):
        nc = vals["fm:info:naval_cap"]
        low = nc.lower()
        parts.append(nc + "." if (low.startswith("capacit") or low.startswith("naval capacity")) else tr(f"Capacità navale: {nc}.", f"Naval capacity: {nc}."))
    if vals.get("fm:sel:name"):
        head = tr(f"Flotta selezionata: {vals['fm:sel:name']}", f"Selected fleet: {vals['fm:sel:name']}")
        if vals.get("fm:sel:size"):
            head += tr(f", dimensione {vals['fm:sel:size']}", f", size {vals['fm:sel:size']}")
        if vals.get("fm:sel:power"):
            head += tr(f", potenza {vals['fm:sel:power']}", f", power {vals['fm:sel:power']}")
        parts.append(head + ".")
    n_templates = sum(1 for i in view.items if i.item_id.startswith("fm:template:"))
    if n_templates == 1:
        parts.append(tr("1 flotta gestita.", "1 managed fleet."))
    elif n_templates > 1:
        parts.append(tr(f"{n_templates} flotte gestite.", f"{n_templates} managed fleets."))
    return " ".join(parts) if parts else f"{view.title}. {view.subtitle}."
