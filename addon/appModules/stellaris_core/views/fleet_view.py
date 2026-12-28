"""Virtualized NVDA-first view builder for Stellaris fleet_view (fleet_view.gui)."""

from __future__ import annotations

import re

from ..i18n import is_english, tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from ..widget_labels import is_decorative_widget, resolve_widget_label
from .generic_view_builder import clip_kwargs
from .models import VirtualItem, VirtualItemKind, VirtualView

_STAT_PREFIX_RE = re.compile(
    r"^(?:(?:ship_stats_hitpoints|ship_stats_armor|ship_stats_shield|military_power|fleet_size|fleet_template_size|potenza\s+militare|military\s+power|dimensione\s+flotta|fleet\s+size|scafo|hull|corazza|armor|scudi|shields?)(?::\s*|\s+))+",
    re.IGNORECASE,
)
_BTN_LABELS_IT: dict[str, str] = {
    "focus_on": "Centra sulla nave",
    "disband": "Sciogli flotta",
    "deselect": "Deseleziona",
    "close": "Chiudi scheda flotta",
    "inspect": "Ispeziona nave",
    "rename_button": "Rinomina",
    "assign_character_button": "Assegna comandante",
    "open_fleet_manager": "Apri Gestore Flotte",
    "go_to_planet_view": "Apri Pianeta",
    "investigate": "Indaga",
    "cancel_fleet_automation": "Annulla automazione",
}
_BTN_LABELS_EN: dict[str, str] = {
    "focus_on": "Focus on ship",
    "disband": "Disband fleet",
    "deselect": "Deselect",
    "close": "Close fleet view",
    "inspect": "Inspect ship",
    "rename_button": "Rename",
    "assign_character_button": "Assign commander",
    "open_fleet_manager": "Open Fleet Manager",
    "go_to_planet_view": "Open Planet",
    "investigate": "Investigate",
    "cancel_fleet_automation": "Cancel automation",
}


def _get_btn_label(btn_name: str, fallback: str) -> str:
    table = _BTN_LABELS_EN if is_english() else _BTN_LABELS_IT
    return table.get(btn_name, fallback)


def _clean(value: str) -> str:
    txt = (value or "").replace("\xa0", " ").strip()
    return re.sub(r"\s+", " ", txt)


def _clean_stat(value: str) -> str:
    return _STAT_PREFIX_RE.sub("", _clean(value)).strip()


def _find(widgets: list[RawWidgetNode], name_low: str, path_tok: str = "", kind: WidgetKind | None = None) -> RawWidgetNode | None:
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


def build_fleet_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a linear NVDA view exposing fleet status, order queue, and actions."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("fleet_view", tr("Scheda Flotta", "Fleet View"), "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    name_node = _find(vis, "fleet_name", "/top/", WidgetKind.TEXT)
    type_node = _find(vis, "fleet_type", "/top/", WidgetKind.TEXT)
    orders_node = _find(vis, "orders", "/bottom/", WidgetKind.TEXT)
    act_node = _find(vis, "activity", "/bottom/", WidgetKind.TEXT)
    power_node = _find(vis, "fleet_power", "", WidgetKind.TEXT)
    size_limit_node = _find(vis, "size_limit", "", WidgetKind.TEXT)
    hull_node = _find(vis, "hull_points", "/bottom/", WidgetKind.TEXT)
    armor_node = _find(vis, "armor_points", "/bottom/", WidgetKind.TEXT)
    shield_node = _find(vis, "shield_points", "/bottom/", WidgetKind.TEXT)
    leader_node = _find(vis, "name_without_title_text", "", WidgetKind.TEXT)

    fleet_name = _clean(name_node.text) if name_node else ""
    fleet_type = _clean(type_node.text) if type_node else ""
    orders_txt = _clean(orders_node.text) if orders_node else ""
    act_txt = _clean(act_node.text) if act_node else ""

    sec_status = tr("Stato e Ordini", "Status and Orders")
    sec_actions = tr("Azioni Flotta", "Fleet Actions")
    sec_auto = tr("Automazione Flotta", "Fleet Automation")
    sec_ships = tr("Navi della Flotta", "Fleet Ships")
    sec_quick = tr("Ordini Rapidi", "Quick Orders")

    for item_id, label, val, node in (
        ("fleet:name", tr("Flotta", "Fleet"), fleet_name, name_node),
        ("fleet:type", tr("Tipo", "Type"), fleet_type, type_node),
        ("fleet:leader", tr("Comandante", "Commander"), _clean(leader_node.text) if leader_node else "", leader_node),
        ("fleet:orders", tr("Ordini", "Orders"), orders_txt, orders_node),
        ("fleet:activity", tr("Attività", "Activity"), act_txt, act_node),
        ("fleet:power", tr("Potenza", "Power"), _clean_stat(power_node.text) if power_node else "", power_node),
        ("fleet:size_limit", tr("Limite comando", "Command limit"), _clean_stat(size_limit_node.text) if size_limit_node else "", size_limit_node),
        ("fleet:hull", tr("Scafo", "Hull"), _clean_stat(hull_node.text) if hull_node else "", hull_node),
        ("fleet:armor", tr("Corazza", "Armor"), _clean_stat(armor_node.text) if armor_node else "", armor_node),
        ("fleet:shield", tr("Scudi", "Shields"), _clean_stat(shield_node.text) if shield_node else "", shield_node),
    ):
        if val:
            items.append(
                VirtualItem(
                    item_id=item_id,
                    label=label,
                    value=val,
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec_status,
                    target_point=None,
                    raw_path=node.container_path if node is not None else "",
                )
            )

    for btn_name, path_tok in (
        ("open_fleet_manager", ""),
        ("go_to_planet_view", ""),
        ("investigate", ""),
        ("cancel_fleet_automation", ""),
        ("assign_character_button", ""),
        ("rename_button", ""),
        ("inspect", "/top/"),
        ("open_diplomacy", ""),
        ("open_espionage", ""),
        ("focus_on", "/top/"),
        ("deselect", "/top/"),
        ("disband", "/top/"),
        ("close", "/header/"),
    ):
        btn = _find(vis, btn_name, path_tok, WidgetKind.BUTTON)
        if btn is not None and btn.rect is not None and btn.rect.client_center is not None:
            items.append(
                VirtualItem(
                    item_id=f"fleet:btn:{btn_name}",
                    label=_clean(btn.text) or _get_btn_label(btn_name, resolve_widget_label(btn)),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(btn.enabled),
                    checked=None,
                    focused=bool(btn.focused),
                    section=sec_actions,
                    target_point=btn.rect.client_center,
                    raw_path=btn.container_path,
                    hint=(
                        tr("Chiude la scheda flotta (Escape).", "Closes fleet view (Escape).")
                        if btn_name == "close"
                        else tr("Centra la visuale su questa flotta.", "Centers the camera on this fleet.")
                        if btn_name == "focus_on"
                        else tr("Apre il Gestore Flotte per rinforzare o modificare i modelli.", "Opens Fleet Manager to reinforce or edit designs.")
                        if btn_name == "open_fleet_manager"
                        else ""
                    ) if (btn.enabled and not btn.clipped) else "",
                    **clip_kwargs(btn),
                )
            )

    # Fleet orders/actions bar, automation checkboxes, and ship rows.
    seen_paths = {i.raw_path for i in items if i.raw_path}
    seen_orders: set[tuple[str, bool]] = set()
    _non_order_names = {"header_button", "flag", "rename_leader", "rename_button", "focus_on", "deselect", "close"}
    _ship_row_re = re.compile(r"/ships/row_(\d+)/", re.IGNORECASE)
    ship_names: dict[int, str] = {}
    for w in vis:
        if w.kind == WidgetKind.TEXT and w.text.strip():
            sm = _ship_row_re.search(w.container_path)
            if sm and w.name.lower() in ("ship_name", "name"):
                ship_names.setdefault(int(sm.group(1)), _clean(w.text))

    # Process non-header order rows before header duplicates
    ordered_vis = sorted(vis, key=lambda w: (1 if "/header/orders/" in w.container_path.lower() else 0))
    id_counts: dict[str, int] = {}
    items_auto: list[VirtualItem] = []
    items_quick: list[VirtualItem] = []
    items_ships: list[VirtualItem] = []

    def _stable_id(base: str) -> str:
        c = id_counts.get(base, 0) + 1
        id_counts[base] = c
        return base if c == 1 else f"{base}#{c}"

    for idx, w in enumerate(ordered_vis):
        if w.container_path in seen_paths or is_decorative_widget(w):
            continue
        pl = w.container_path.lower()
        nl = w.name.strip().lower()
        if w.kind == WidgetKind.CHECKBOX and w.rect and w.rect.client_center:
            items_auto.append(
                VirtualItem(
                    item_id=_stable_id(f"fleet:chk:{nl}"),
                    label=resolve_widget_label(w, fallback_index=idx + 1),
                    value="",
                    kind=VirtualItemKind.CHECKBOX,
                    enabled=bool(w.enabled),
                    checked=w.checked,
                    focused=bool(w.focused),
                    section=sec_auto,
                    target_point=w.rect.client_center,
                    raw_path=w.container_path,
                    hint=tr("Invio o Spazio attiva o disattiva questa automazione flotta.", "Enter or Space toggles this fleet automation option.") if (w.enabled and not w.clipped) else "",
                    **clip_kwargs(w),
                )
            )
            seen_paths.add(w.container_path)
        elif w.kind == WidgetKind.BUTTON and w.rect and w.rect.client_center:
            if nl in _non_order_names:
                continue
            if any(tok in pl for tok in ("/orders/", "/actions/", "/bottom/", "/ships/", "/fleets/")):
                sm = _ship_row_re.search(pl)
                if sm is not None:
                    sidx = int(sm.group(1))
                    sname = ship_names.get(sidx, "")
                    if nl == "disband":
                        lbl = (
                            tr(f"Sciogli nave {sname}", f"Disband ship {sname}")
                            if sname
                            else tr(f"Sciogli nave {sidx + 1}", f"Disband ship {sidx + 1}")
                        )
                    elif nl == "inspect":
                        lbl = (
                            tr(f"Ispeziona nave {sname}", f"Inspect ship {sname}")
                            if sname
                            else tr(f"Ispeziona nave {sidx + 1}", f"Inspect ship {sidx + 1}")
                        )
                    else:
                        lbl = resolve_widget_label(w, fallback_index=idx + 1)
                    items_ships.append(
                        VirtualItem(
                            item_id=f"fleet:ship:{sidx}:{nl}",
                            label=lbl,
                            value="",
                            kind=VirtualItemKind.BUTTON,
                            enabled=bool(w.enabled),
                            checked=None,
                            focused=bool(w.focused),
                            section=sec_ships,
                            target_point=w.rect.client_center,
                            raw_path=w.container_path,
                            hint=tr("Apre i dettagli di questa nave.", "Opens details for this ship.") if (nl == "inspect" and w.enabled and not w.clipped) else "",
                            **clip_kwargs(w),
                        )
                    )
                    seen_paths.add(w.container_path)
                    continue
                if "/top/" in pl and nl in ("disband", "inspect"):
                    continue
                lbl = resolve_widget_label(w, fallback_index=idx + 1)
                okey = (lbl.lower(), bool(w.enabled))
                if "/header/orders/" in pl and okey in seen_orders:
                    continue
                seen_orders.add(okey)
                is_destr = nl == "disband" or any(k in lbl.lower() for k in ("sciogli", "disband", "elimina", "delete"))
                items_quick.append(
                    VirtualItem(
                        item_id=_stable_id(f"fleet:order:{nl}"),
                        label=lbl,
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=bool(w.enabled),
                        checked=None,
                        focused=bool(w.focused),
                        section=sec_quick,
                        target_point=w.rect.client_center,
                        raw_path=w.container_path,
                        hint=tr("Esegue questo ordine rapido; per altri ordini usa Alt Shift Invio sul sistema.", "Issues this quick order; use Alt Shift Enter on targets for context orders.") if (w.enabled and not w.clipped and not is_destr) else "",
                        **clip_kwargs(w),
                    )
                )
                seen_paths.add(w.container_path)

    items.extend(items_auto)
    items.extend(items_quick)
    items.extend(items_ships)

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    sub_parts = [p for p in (fleet_name, orders_txt or act_txt) if p]
    return VirtualView(
        view_id="fleet_view",
        title=tr("Scheda Flotta", "Fleet View"),
        subtitle=", ".join(sub_parts),
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def format_fleet_orders_summary(view: VirtualView) -> str:
    """Format concise bilingual readout of fleet identity, order queue, and activity."""
    vals = {i.item_id: i.value for i in view.items if i.value}
    parts: list[str] = []
    if vals.get("fleet:name"):
        head = tr(f"Flotta: {vals['fleet:name']}", f"Fleet: {vals['fleet:name']}")
        if vals.get("fleet:type"):
            head += f", {vals['fleet:type']}"
        parts.append(head + ".")
    if vals.get("fleet:orders"):
        parts.append(tr(f"Ordini: {vals['fleet:orders']}.", f"Orders: {vals['fleet:orders']}."))
    if vals.get("fleet:activity"):
        parts.append(tr(f"Attività: {vals['fleet:activity']}.", f"Activity: {vals['fleet:activity']}."))
    if not parts:
        return tr("Stato ordini flotta non disponibile.", "Fleet order status unavailable.")
    return " ".join(parts)
