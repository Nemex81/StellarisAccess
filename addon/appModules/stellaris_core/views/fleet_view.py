"""Virtualized NVDA-first view builder for Stellaris fleet_view (fleet_view.gui)."""

from __future__ import annotations

import re

from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from ..widget_labels import is_decorative_widget, resolve_widget_label
from .generic_view_builder import clip_kwargs
from .models import VirtualItem, VirtualItemKind, VirtualView

_STAT_PREFIX_RE = re.compile(
    r"^(?:ship_stats_hitpoints|ship_stats_armor|ship_stats_shield|military_power)\s*",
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
        return VirtualView("fleet_view", "Scheda Flotta", "", (), (), escape_closes=True)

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

    for item_id, label, val, node in (
        ("fleet:name", "Flotta", fleet_name, name_node),
        ("fleet:type", "Tipo", fleet_type, type_node),
        ("fleet:leader", "Comandante", _clean(leader_node.text) if leader_node else "", leader_node),
        ("fleet:orders", "Ordini", orders_txt, orders_node),
        ("fleet:activity", "Attività", act_txt, act_node),
        ("fleet:power", "Potenza", _clean_stat(power_node.text) if power_node else "", power_node),
        ("fleet:size_limit", "Limite comando", _clean(size_limit_node.text) if size_limit_node else "", size_limit_node),
        ("fleet:hull", "Scafo", _clean_stat(hull_node.text) if hull_node else "", hull_node),
        ("fleet:armor", "Corazza", _clean_stat(armor_node.text) if armor_node else "", armor_node),
        ("fleet:shield", "Scudi", _clean_stat(shield_node.text) if shield_node else "", shield_node),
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
                    section="Stato e Ordini",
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
        ("inspect", ""),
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
                    label=_clean(btn.text) or _BTN_LABELS_IT.get(btn_name, resolve_widget_label(btn)),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(btn.enabled),
                    checked=None,
                    focused=bool(btn.focused),
                    section="Azioni Flotta",
                    target_point=btn.rect.client_center,
                    raw_path=btn.container_path,
                    **clip_kwargs(btn),
                )
            )

    # Fleet orders/actions bar, automation checkboxes, and ship rows.
    seen_paths = {i.raw_path for i in items if i.raw_path}
    for idx, w in enumerate(vis):
        if w.container_path in seen_paths or is_decorative_widget(w):
            continue
        pl = w.container_path.lower()
        if w.kind == WidgetKind.CHECKBOX and w.rect and w.rect.client_center:
            items.append(
                VirtualItem(
                    item_id=f"fleet:chk:{idx}:{w.name.lower()}",
                    label=resolve_widget_label(w, fallback_index=idx + 1),
                    value="",
                    kind=VirtualItemKind.CHECKBOX,
                    enabled=bool(w.enabled),
                    checked=w.checked,
                    focused=bool(w.focused),
                    section="Automazione Flotta",
                    target_point=w.rect.client_center,
                    raw_path=w.container_path,
                    **clip_kwargs(w),
                )
            )
            seen_paths.add(w.container_path)
        elif w.kind == WidgetKind.BUTTON and w.rect and w.rect.client_center:
            if any(tok in pl for tok in ("/orders/", "/actions/", "/bottom/", "/ships/", "/fleets/")):
                sec = "Navi della Flotta" if "/ships/" in pl else "Ordini Rapidi"
                items.append(
                    VirtualItem(
                        item_id=f"fleet:order:{idx}:{w.name.lower()}",
                        label=resolve_widget_label(w, fallback_index=idx + 1),
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=bool(w.enabled),
                        checked=None,
                        focused=bool(w.focused),
                        section=sec,
                        target_point=w.rect.client_center,
                        raw_path=w.container_path,
                        **clip_kwargs(w),
                    )
                )
                seen_paths.add(w.container_path)

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    sub_parts = [p for p in (fleet_name, orders_txt or act_txt) if p]
    return VirtualView(
        view_id="fleet_view",
        title="Scheda Flotta",
        subtitle=", ".join(sub_parts),
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def format_fleet_orders_summary(view: VirtualView) -> str:
    """Format concise Italian readout of fleet identity, order queue, and activity."""
    vals = {i.item_id: i.value for i in view.items if i.value}
    parts: list[str] = []
    if vals.get("fleet:name"):
        head = f"Flotta: {vals['fleet:name']}"
        if vals.get("fleet:type"):
            head += f", {vals['fleet:type']}"
        parts.append(head + ".")
    if vals.get("fleet:orders"):
        parts.append(f"Ordini: {vals['fleet:orders']}.")
    if vals.get("fleet:activity"):
        parts.append(f"Attività: {vals['fleet:activity']}.")
    if not parts:
        return "Stato ordini flotta non disponibile."
    return " ".join(parts)
