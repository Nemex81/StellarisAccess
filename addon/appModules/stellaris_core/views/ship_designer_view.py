"""AST-pure dedicated NVDA views for ship/creature designers, ships, armies, and fleet sub-views."""

from __future__ import annotations

from ..i18n import is_english, tr
from ..models import ProbeSnapshot, WidgetKind, WindowSnapshot
from .generic_view_builder import build_structured_items, clean_inline
from .models import VirtualItem, VirtualItemKind, VirtualView

_SHIP_META: dict[str, tuple[str, str, str]] = {
    "ship_designer_view": ("Progettista Navi", "Specifiche e Statistiche", "Componenti e Slot"),
    "ship_designer_creatures": ("Progettista Creature", "Specifiche e Fasi", "Mutazioni e Slot"),
    "ship_designer_role_selection": ("Selezione Ruolo Nave", "Dettagli Ruolo", "Ruoli Disponibili"),
    "ship_view": ("Scheda Nave", "Statistiche Nave", "Armamenti e Azioni"),
    "ship_design_view": ("Progetto Nave", "Statistiche Progetto", "Componenti"),
    "army_view": ("Scheda Armata", "Statistiche Armata", "Azioni Armata"),
    "home_base_view": ("Base Natale", "Informazioni", "Basi Stellari Disponibili"),
    "fleet_action_view": ("Azioni Flotta", "Informazioni", "Ordini Disponibili"),
}


_SHIP_META_EN: dict[str, tuple[str, str, str]] = {
    "ship_designer_view": ("Ship Designer", "Specs and Stats", "Components and Slots"),
    "ship_designer_creatures": ("Creature Designer", "Specs and Stages", "Mutations and Slots"),
    "ship_designer_role_selection": ("Ship Role Selection", "Role Details", "Available Roles"),
    "ship_view": ("Ship View", "Ship Stats", "Weapons and Actions"),
    "ship_design_view": ("Ship Design", "Design Stats", "Components"),
    "army_view": ("Army View", "Army Stats", "Army Actions"),
    "home_base_view": ("Home Base", "Information", "Available Starbases"),
    "fleet_action_view": ("Fleet Actions", "Information", "Available Orders"),
}


def build_ship_subview(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a structured bilingual (IT/EN) view for ship designer, ship, army, and fleet action sub-windows."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("ship_designer_view", tr("Progettista Navi", "Ship Designer"), "", (), (), escape_closes=True)
    vid = win.name or win.source or "ship_designer_view"
    meta = _SHIP_META_EN if is_english() else _SHIP_META
    default_meta = ("Design", "Stats", "Controls") if is_english() else ("Progettazione", "Statistiche", "Controlli")
    title, sec_info, sec_ctrl = meta.get(vid, meta.get(win.source, default_meta))
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    if vid in ("ship_designer_view", "ship_designer_creatures"):
        for tid, names, fb in (
            ("fm:tab:fleet_manager", ("fleet_manager_tab", "fleet_manager_tab_active"), tr("Gestore Flotte", "Fleet Manager")),
            ("fm:tab:ship_designer", ("ship_designer_tab", "ship_designer_tab_active"), tr("Progettista Navi", "Ship Designer")),
            ("fm:tab:creature_designer", ("creature_designer_tab", "creature_designer_tab_active"), tr("Progettista Creature", "Creature Designer")),
        ):
            nset = {n.lower() for n in names}
            tb = next((w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() in nset), None)
            if tb is not None:
                is_act = tb.name.lower().endswith("_active")
                items.append(
                    VirtualItem(
                        item_id=tid,
                        label=clean_inline(tb.text) or fb,
                        value=tr("attiva", "active") if is_act else "",
                        kind=VirtualItemKind.TAB,
                        enabled=True,
                        checked=is_act,
                        focused=False,
                        section=tr("Schede", "Tabs"),
                        target_point=tb.rect.client_center if tb.rect else None,
                        raw_path=tb.container_path,
                    )
                )

    exclude = {
        "close", "close_button", "cancel", "cancel_button",
        "fleet_manager_tab", "fleet_manager_tab_active",
        "ship_designer_tab", "ship_designer_tab_active",
        "creature_designer_tab", "creature_designer_tab_active",
    }
    items.extend(
        build_structured_items(
            vis,
            prefix=vid,
            exclude_names=exclude,
            section_edit=tr("Nome e Ricerca", "Name and Search"),
            section_ctrl=sec_ctrl,
            section_rows=sec_ctrl,
            section_text=sec_info,
            assign_generic_close=False,
            max_items=240,
        )
    )

    close_btn = next(
        (w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() in ("close", "close_button", "cancel", "cancel_button") and w.rect and w.rect.client_center),
        None,
    )
    if close_btn is not None:
        items.append(
            VirtualItem(
                item_id=f"{vid}:action:close",
                label=clean_inline(close_btn.text) or tr(f"Chiudi {title}", f"Close {title}"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=bool(close_btn.focused),
                section=tr("Azioni", "Actions"),
                target_point=close_btn.rect.client_center,
                raw_path=close_btn.container_path,
            )
        )

    sections: list[str] = []
    for it in items:
        if it.section not in sections:
            sections.append(it.section)
    sub = next((it.label for it in items if it.kind == VirtualItemKind.TEXT and it.label), "")[:80]
    return VirtualView(
        view_id=vid,
        title=title,
        subtitle=sub,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )
