"""Virtualized NVDA-first views for Contacts, Diplomacy, Espionage, First Contact, and Agreements."""

from __future__ import annotations

import re

from ..i18n import tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .generic_view_builder import build_structured_items, enrich_generic_items_hints
from .models import VirtualItem, VirtualItemKind, VirtualView

_WS_RE = re.compile(r"\s+")
_ICON_RE = re.compile(r"(?:\|\d+\s+|\b(?:diplomacy_weight|intel|influence|unity)\s*)", re.IGNORECASE)


def _clean(value: str) -> str:
    txt = _WS_RE.sub(" ", (value or "").replace("\xa0", " ")).strip()
    return _ICON_RE.sub("", txt).strip()


def _dedup_sections(items: list[VirtualItem]) -> tuple[str, ...]:
    out: list[str] = []
    for item in items:
        if item.section not in out:
            out.append(item.section)
    return tuple(out)


def _find_btn(vis: list[RawWidgetNode], names: tuple[str, ...]) -> RawWidgetNode | None:
    nset = {n.lower() for n in names}
    for w in vis:
        if w.kind == WidgetKind.BUTTON and w.name.lower() in nset:
            return w
    return None


def _build_dip_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None,
    *,
    view_id: str,
    title: str,
    tab_specs: tuple[tuple[str, tuple[str, ...], str], ...] = (),
    main_section: str = "",
    action_section: str = "",
) -> VirtualView:
    sec_main = main_section or tr("Stato e Dettagli", "Status and Details")
    sec_act = action_section or tr("Azioni Diplomatiche", "Diplomatic Actions")
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView(view_id, title, "", (), (), escape_closes=True)
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    exclude = {"close", "close_button", "cancel_button", "filters"}
    for iid, names, fb_lbl in tab_specs:
        exclude.update(n.lower() for n in names)
        btn = _find_btn(vis, names)
        if btn is not None:
            is_act = btn.name.lower().endswith("_active")
            items.append(
                VirtualItem(
                    item_id=iid,
                    label=_clean(btn.text) or fb_lbl,
                    value=tr("attiva", "active") if is_act else "",
                    kind=VirtualItemKind.TAB,
                    enabled=True,
                    checked=is_act,
                    focused=False,
                    section=tr("Schede", "Tabs"),
                    target_point=btn.rect.client_center if btn.rect else None,
                    raw_path=btn.container_path,
                    clipped=bool(btn.clipped),
                )
            )

    filtered_vis = [
        w
        for w in vis
        if not (
            w.kind == WidgetKind.DROPDOWN
            and not w.enabled
            and not _clean(w.text)
            and not any(
                c.container_path.lower().startswith(w.container_path.lower() + "/")
                and c.kind == WidgetKind.BUTTON
                and c.enabled
                for c in vis
            )
        )
        and not (
            w.kind == WidgetKind.BUTTON
            and (w.rect is None or w.rect.client_center is None)
            and "flag" in (w.name or "").lower()
        )
    ]

    items.extend(
        build_structured_items(
            filtered_vis,
            prefix="dip",
            exclude_names=exclude,
            section_edit=tr("Campi di Testo", "Text Fields"),
            section_ctrl=sec_act,
            section_rows=sec_act,
            section_text=sec_main,
            assign_generic_close=False,
            max_items=240,
            info_first=(view_id == "first_contact_view"),
        )
    )

    close_btn = _find_btn(vis, ("close", "close_button", "cancel_button"))
    if close_btn is not None and close_btn.rect and close_btn.rect.client_center:
        items.append(
            VirtualItem(
                item_id="dip:action:close",
                label=tr(f"Chiudi {title}", f"Close {title}"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=False,
                section=tr("Azioni Diplomatiche", "Diplomatic Actions"),
                target_point=close_btn.rect.client_center,
                raw_path=close_btn.container_path,
                clipped=bool(close_btn.clipped),
            )
        )

    items = enrich_generic_items_hints(items)
    dd_sec_lbl = tr("Opzioni Menu a Tendina", "Dropdown Options")
    fk = f"{view_id}:dropdown" if any(i.section == dd_sec_lbl for i in items) else ""
    sub = next((i.label for i in items if i.kind == VirtualItemKind.TEXT and i.label), "")
    return VirtualView(
        view_id=view_id,
        title=title,
        subtitle=sub[:80],
        sections=_dedup_sections(items),
        items=tuple(items),
        escape_closes=True,
        focus_key=fk,
    )


def build_contacts_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    tabs = (
        ("dip:tab:galaxy", ("tab_galaxy", "tab_galaxy_active"), tr("Contatti", "Contacts")),
        ("dip:tab:agreements", ("tab_agreements", "tab_agreements_active"), tr("Accordi", "Agreements")),
        ("dip:tab:shroud", ("tab_shroud", "tab_shroud_active"), tr("Sudario", "Shroud")),
    )
    return _build_dip_view(snapshot, window, view_id="galaxy_view", title=tr("Contatti e Imperi", "Contacts and Empires"), tab_specs=tabs, main_section=tr("Imperi Conosciuti", "Known Empires"))


def build_diplomacy_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    tabs = (
        ("dip:tab:diplomacy", ("diplomacy_tab_button", "diplomacy_tab_button_active"), tr("Diplomazia", "Diplomacy")),
        ("dip:tab:espionage", ("espionage_tab_button", "espionage_tab_button_active"), tr("Spionaggio", "Espionage")),
    )
    return _build_dip_view(snapshot, window, view_id="diplomacy_view", title=tr("Diplomazia e Spionaggio", "Diplomacy and Espionage"), tab_specs=tabs, main_section=tr("Relazioni e Spionaggio", "Relations and Espionage"))


def build_first_contact_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_dip_view(snapshot, window, view_id="first_contact_view", title=tr("Primo Contatto", "First Contact"), main_section=tr("Indagine Primo Contatto", "First Contact Investigation"))


def build_espionage_operation_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_dip_view(snapshot, window, view_id="espionage_operation_view", title=tr("Operazione di Spionaggio", "Espionage Operation"), main_section=tr("Stato Operazione", "Operation Status"))


def build_agreement_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_dip_view(snapshot, window, view_id="agreement_negotiation_view", title=tr("Negoziazione Accordo", "Agreement Negotiation"), main_section=tr("Termini Accordo", "Agreement Terms"))


def format_diplomacy_summary(view: VirtualView) -> str:
    """Return concise linear bilingual (IT/EN) readout for Numpad Divide or Alt+W on diplomacy views."""
    texts = [i.label for i in view.items if i.kind == VirtualItemKind.TEXT and i.label][:4]
    btns = sum(1 for i in view.items if i.kind == VirtualItemKind.BUTTON and i.item_id.startswith("dip:btn:"))
    head = f"{view.title}."
    if texts:
        head += " " + ", ".join(texts) + "."
    if btns:
        lbl = tr("1 azione disponibile", "1 action available") if btns == 1 else tr(f"{btns} azioni disponibili", f"{btns} actions available")
        head += f" {lbl}."
    return head
