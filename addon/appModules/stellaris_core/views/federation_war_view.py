"""Virtualized NVDA-first views for Federation, Galactic Community, War, War Goals, and Claims."""

from __future__ import annotations

import re

from ..i18n import tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .generic_view_builder import build_structured_items, enrich_generic_items_hints
from .models import VirtualItem, VirtualItemKind, VirtualView

_WS_RE = re.compile(r"\s+")
_ICON_RE = re.compile(r"(?:\|\d+\s+|\b(?:diplomacy_weight|influence|war_exhaustion)\s*)", re.IGNORECASE)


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


def _build_fw_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None,
    *,
    view_id: str,
    title: str,
    tab_specs: tuple[tuple[str, tuple[str, ...], str], ...] = (),
    main_section: str = "",
    action_section: str = "",
) -> VirtualView:
    sec_main = main_section or tr("Informazioni", "Information")
    sec_act = action_section or tr("Azioni", "Actions")
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView(view_id, title, "", (), (), escape_closes=True)
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    exclude = {"close", "close_button"}
    for iid, names, fb_lbl in tab_specs:
        exclude.update(n.lower() for n in names)
        btn = _find_btn(vis, names)
        if btn is not None:
            is_act = btn.name.lower().endswith("_active")
            items.append(VirtualItem(item_id=iid, label=_clean(btn.text) or fb_lbl, value=tr("attiva", "active") if is_act else "", kind=VirtualItemKind.TAB, enabled=True, checked=is_act, focused=False, section=tr("Schede", "Tabs"), target_point=btn.rect.client_center if btn.rect else None, raw_path=btn.container_path, clipped=bool(btn.clipped)))

    items.extend(build_structured_items(vis, prefix="fw", exclude_names=exclude, section_edit=tr("Campi di Testo", "Text Fields"), section_ctrl=sec_act, section_rows=sec_act, section_text=sec_main, assign_generic_close=False, max_items=240))

    close_btn = _find_btn(vis, ("close", "close_button"))
    if close_btn is not None and close_btn.rect and close_btn.rect.client_center:
        items.append(VirtualItem(item_id="fw:action:close", label=tr(f"Chiudi {title}", f"Close {title}"), value="", kind=VirtualItemKind.BUTTON, enabled=bool(close_btn.enabled), checked=None, focused=False, section=tr("Azioni", "Actions"), target_point=close_btn.rect.client_center, raw_path=close_btn.container_path, clipped=bool(close_btn.clipped)))

    items = enrich_generic_items_hints(items)
    dd_sec_lbl = tr("Opzioni Menu a Tendina", "Dropdown Options")
    fk = f"{view_id}:dropdown" if any(i.section == dd_sec_lbl for i in items) else ""
    sub = next((i.label for i in items if i.kind == VirtualItemKind.TEXT and i.label), "")
    return VirtualView(view_id=view_id, title=title, subtitle=sub[:80], sections=_dedup_sections(items), items=tuple(items), escape_closes=True, focus_key=fk)


def build_federation_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    tabs = (
        ("fed:tab:levels", ("tab_levels", "tab_levels_active"), tr("Livelli", "Levels")),
        ("fed:tab:members", ("tab_members", "tab_members_active"), tr("Membri", "Members")),
        ("fed:tab:fleets", ("tab_fleets", "tab_fleets_active"), tr("Flotte", "Fleets")),
        ("fed:tab:laws", ("tab_laws", "tab_laws_active"), tr("Leggi", "Laws")),
    )
    return _build_fw_view(snapshot, window, view_id="federation_view", title=tr("Federazione", "Federation"), tab_specs=tabs, main_section=tr("Federazione e Leggi", "Federation and Laws"))


def build_galactic_community_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    tabs = (
        ("gc:tab:community", ("tab_community", "tab_community_active"), tr("Comunità", "Community")),
        ("gc:tab:senate", ("tab_senate", "tab_senate_active"), tr("Senato", "Senate")),
        ("gc:tab:resolutions", ("tab_resolutions", "tab_resolutions_active"), tr("Risoluzioni", "Resolutions")),
    )
    return _build_fw_view(snapshot, window, view_id="galactic_community_view", title=tr("Comunità Galattica", "Galactic Community"), tab_specs=tabs, main_section=tr("Senato e Risoluzioni", "Senate and Resolutions"))


def build_waroverview_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_fw_view(snapshot, window, view_id="waroverview", title=tr("Panoramica Guerra", "War Overview"), main_section=tr("Esaurimento Bellico e Scontri", "War Exhaustion and Battles"), action_section=tr("Trattati e Pace", "Treaties and Peace"))


def build_war_goals_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_fw_view(snapshot, window, view_id="war_goals_view", title=tr("Obiettivi di Guerra", "War Goals"), main_section=tr("Obiettivi e Alleati", "Goals and Allies"))


def build_claims_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_fw_view(snapshot, window, view_id="claims_view", title=tr("Rivendicazioni", "Claims"), main_section=tr("Sistemi e Costi", "Systems and Costs"))


def format_federation_war_summary(view: VirtualView) -> str:
    """Return concise linear bilingual (IT/EN) readout for Numpad Divide or Alt+W on federation/war views."""
    texts = [i.label for i in view.items if i.kind == VirtualItemKind.TEXT and i.label][:4]
    btns = sum(1 for i in view.items if i.kind == VirtualItemKind.BUTTON and i.item_id.startswith("fw:btn:"))
    head = f"{view.title}."
    if texts:
        head += " " + ", ".join(texts) + "."
    if btns:
        lbl = tr("1 comando disponibile", "1 command available") if btns == 1 else tr(f"{btns} comandi disponibili", f"{btns} commands available")
        head += f" {lbl}."
    return head
