"""AST-pure dedicated NVDA views for ship/creature designers, ships, armies, and fleet sub-views."""

from __future__ import annotations

from dataclasses import replace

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
            ("fm:tab:fleet_manager", ("fleet_manager_tab_active", "fleet_manager_tab", "fleet_manager_tab_inactive"), tr("Gestore Flotte", "Fleet Manager")),
            ("fm:tab:ship_designer", ("ship_designer_tab_active", "ship_designer_tab", "ship_designer_tab_inactive"), tr("Progettista Navi", "Ship Designer")),
            ("fm:tab:creature_designer", ("creature_designer_tab_active", "creature_designer_tab", "creature_designer_tab_inactive"), tr("Progettista Creature", "Creature Designer")),
        ):
            tb = None
            for cand in names:
                cl = cand.lower()
                hit = next((w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() == cl), None)
                if hit is not None:
                    if cl.endswith("_inactive") or cl.endswith("_active") or hit.enabled:
                        tb = hit
                        break
                    if tb is None:
                        tb = hit
            if tb is not None:
                is_act = tb.name.lower().endswith("_active")
                items.append(
                    VirtualItem(
                        item_id=tid,
                        label=clean_inline(tb.text) or fb,
                        value=tr("attiva", "active") if is_act else "",
                        kind=VirtualItemKind.TAB,
                        enabled=bool(tb.enabled),
                        checked=is_act,
                        focused=bool(tb.focused),
                        section=tr("Schede", "Tabs"),
                        target_point=tb.rect.client_center if tb.rect else None,
                        raw_path=tb.container_path,
                    )
                )

        auto_chk = next((w for w in vis if w.kind == WidgetKind.CHECKBOX and w.name.lower() == "auto_design"), None)
        has_sections = any("/sections/" in w.container_path.lower() for w in vis)
        sec_notices = tr("Avvisi Progetto", "Design Notices")
        if auto_chk is not None and auto_chk.checked is True:
            items.append(
                VirtualItem(
                    item_id=f"{vid}:info:auto_design_warning",
                    label=tr("Avviso progettazione automatica", "Auto design notice"),
                    value=tr(
                        "Progettazione automatica attiva: modifica manuale ed eliminazione dei progetti automatici bloccate.",
                        "Auto design is active: manual editing and deleting auto-generated designs are locked.",
                    ),
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec_notices,
                    target_point=None,
                )
            )
        elif not has_sections:
            items.append(
                VirtualItem(
                    item_id=f"{vid}:info:no_section_selected",
                    label=tr("Nessuno slot visualizzato", "No slots shown"),
                    value=tr("Seleziona un progetto nave dall'elenco per visualizzare sezioni e componenti.", "Select a ship design from the list to inspect sections and components."),
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec_notices,
                    target_point=None,
                )
            )

    exclude = {
        "close", "close_button", "cancel", "cancel_button",
        "fleet_manager_tab", "fleet_manager_tab_active", "fleet_manager_tab_inactive",
        "ship_designer_tab", "ship_designer_tab_active", "ship_designer_tab_inactive",
        "creature_designer_tab", "creature_designer_tab_active", "creature_designer_tab_inactive",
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
                hint=tr(f"Chiude {title} (Escape).", f"Closes {title} (Escape).") if (close_btn.enabled and not close_btn.clipped) else "",
            )
        )

    _destr_tokens = ("elimina", "delete", "distruggi", "destroy", "sciogli", "disband", "cancella", "demolisci", "demolish")
    enriched: list[VirtualItem] = []
    for it in items:
        upd: dict[str, object] = {}
        is_dd_hint = it.kind == VirtualItemKind.BUTTON and (
            ":dd:" in it.item_id or (":row:" in it.item_id and "dropdown" in (it.raw_path or "").lower())
        )
        if it.kind == VirtualItemKind.BUTTON and it.value and not it.announce_value:
            upd["announce_value"] = True
        low_l = it.label.lower()
        is_destr = any(k in low_l for k in _destr_tokens)
        if not it.hint and it.enabled and not it.clipped and not is_destr:
            if it.kind == VirtualItemKind.TAB:
                upd["hint"] = tr("Invio apre questa scheda navale.", "Enter opens this naval tab.")
            elif is_dd_hint:
                upd["hint"] = tr("Invio apre o seleziona un valore dall'elenco.", "Enter opens or selects a value from this list.")
            elif it.kind == VirtualItemKind.CHECKBOX:
                upd["hint"] = tr("Invio o Spazio attiva o disattiva questa opzione.", "Enter or Space toggles this option.")
            elif it.kind == VirtualItemKind.EDITBOX:
                upd["hint"] = tr("Campo modificabile: Invio entra in modifica testo.", "Editable field: Enter starts text editing.")
            elif it.kind == VirtualItemKind.BUTTON and not it.item_id.endswith(":action:close"):
                upd["hint"] = tr("Invio attiva questo controllo.", "Enter activates this control.")
        enriched.append(replace(it, **upd) if upd else it)

    sections: list[str] = []
    for it in enriched:
        if it.section not in sections:
            sections.append(it.section)
    design_name_nd = next(
        (w for w in vis if w.kind == WidgetKind.EDITBOX and w.name.lower() == "design_name" and clean_inline(w.text)),
        None,
    ) or next(
        (w for w in vis if w.kind == WidgetKind.TEXT and w.name.lower() == "design_name" and clean_inline(w.text)),
        None,
    )
    sub = (
        clean_inline(design_name_nd.text)
        if design_name_nd is not None
        else next((it.label for it in enriched if it.kind == VirtualItemKind.TEXT and it.label and ":info:" not in it.item_id), "")
    )[:80]
    return VirtualView(
        view_id=vid,
        title=title,
        subtitle=sub,
        sections=tuple(sections),
        items=tuple(enriched),
        escape_closes=True,
    )


def format_ship_designer_summary(view: VirtualView) -> str:
    """Return concise linear bilingual summary for Ship/Creature Designer."""
    parts = [f"{view.title}."]
    if view.subtitle:
        parts.append(f"{view.subtitle}.")
    auto_warn = next((i for i in view.items if i.item_id.endswith(":info:auto_design_warning")), None)
    if auto_warn is not None:
        parts.append(tr("Progettazione automatica attiva.", "Auto design active."))
    designs = sum(1 for i in view.items if "designs_list/" in i.raw_path.lower() and i.kind == VirtualItemKind.BUTTON)
    if designs:
        parts.append(tr(f"{designs} progetti in elenco.", f"{designs} designs listed."))
    return " ".join(parts)
