"""AST-pure dedicated NVDA views for ship/creature designers, ships, armies, and fleet sub-views."""

from __future__ import annotations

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


def build_ship_subview(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a structured Italian view for ship designer, ship, army, and fleet action sub-windows."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("ship_designer_view", "Progettista Navi", "", (), (), escape_closes=True)
    vid = win.name or win.source or "ship_designer_view"
    title, sec_info, sec_ctrl = _SHIP_META.get(
        vid, _SHIP_META.get(win.source, ("Progettazione", "Statistiche", "Controlli"))
    )
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    if vid in ("ship_designer_view", "ship_designer_creatures"):
        for tid, names, fb in (
            ("fm:tab:fleet_manager", ("fleet_manager_tab", "fleet_manager_tab_active"), "Gestore Flotte"),
            ("fm:tab:ship_designer", ("ship_designer_tab", "ship_designer_tab_active"), "Progettista Navi"),
            ("fm:tab:creature_designer", ("creature_designer_tab", "creature_designer_tab_active"), "Progettista Creature"),
        ):
            nset = {n.lower() for n in names}
            tb = next((w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() in nset), None)
            if tb is not None:
                is_act = tb.name.lower().endswith("_active")
                items.append(
                    VirtualItem(
                        item_id=tid,
                        label=clean_inline(tb.text) or fb,
                        value="attiva" if is_act else "",
                        kind=VirtualItemKind.TAB,
                        enabled=True,
                        checked=is_act,
                        focused=False,
                        section="Schede",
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
            section_edit="Nome e Ricerca",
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
                label=clean_inline(close_btn.text) or f"Chiudi {title}",
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=bool(close_btn.focused),
                section="Azioni",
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
