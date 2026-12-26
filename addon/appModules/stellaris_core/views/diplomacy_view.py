"""Virtualized NVDA-first views for Contacts, Diplomacy, Espionage, First Contact, and Agreements."""

from __future__ import annotations

import re

from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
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
    main_section: str = "Stato e Dettagli",
    action_section: str = "Azioni Diplomatiche",
) -> VirtualView:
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
            items.append(
                VirtualItem(
                    item_id=iid,
                    label=_clean(btn.text) or fb_lbl,
                    value="attiva" if is_act else "",
                    kind=VirtualItemKind.BUTTON,
                    enabled=True,
                    checked=is_act,
                    focused=False,
                    section="Schede",
                    target_point=btn.rect.client_center if btn.rect else None,
                    raw_path=btn.container_path,
                )
            )

    seen_txt: set[str] = set()
    added = 0
    for idx, w in enumerate(vis):
        if added >= 85:
            break
        if w.name.lower() in exclude:
            continue
        if w.kind == WidgetKind.TEXT:
            txt = _clean(w.text)
            if not txt or txt in seen_txt:
                continue
            seen_txt.add(txt)
            items.append(
                VirtualItem(
                    item_id=f"dip:txt:{idx}",
                    label=txt,
                    value="",
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=main_section,
                    target_point=None,
                    raw_path=w.container_path,
                )
            )
            added += 1
        elif w.kind == WidgetKind.BUTTON and w.rect and w.rect.client_center:
            lbl = _clean(w.text)
            if not lbl:
                continue
            items.append(
                VirtualItem(
                    item_id=f"dip:btn:{idx}",
                    label=lbl,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(w.enabled),
                    checked=None,
                    focused=bool(w.focused),
                    section=action_section,
                    target_point=w.rect.client_center,
                    raw_path=w.container_path,
                )
            )
            added += 1

    close_btn = _find_btn(vis, ("close", "close_button", "cancel_button"))
    if close_btn is not None and close_btn.rect and close_btn.rect.client_center:
        items.append(
            VirtualItem(
                item_id="dip:action:close",
                label=f"Chiudi {title}",
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=False,
                section="Azioni Diplomatiche",
                target_point=close_btn.rect.client_center,
                raw_path=close_btn.container_path,
            )
        )

    sub = next((i.label for i in items if i.kind == VirtualItemKind.TEXT and i.label), "")
    return VirtualView(
        view_id=view_id,
        title=title,
        subtitle=sub[:80],
        sections=_dedup_sections(items),
        items=tuple(items),
        escape_closes=True,
    )


_GALAXY_TABS = (
    ("dip:tab:galaxy", ("tab_galaxy", "tab_galaxy_active"), "Contatti"),
    ("dip:tab:agreements", ("tab_agreements", "tab_agreements_active"), "Accordi"),
    ("dip:tab:shroud", ("tab_shroud", "tab_shroud_active"), "Sudario"),
)
_DIPLO_TABS = (
    ("dip:tab:diplomacy", ("diplomacy_tab_button", "diplomacy_tab_button_active"), "Diplomazia"),
    ("dip:tab:espionage", ("espionage_tab_button", "espionage_tab_button_active"), "Spionaggio"),
)


def build_contacts_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_dip_view(
        snapshot,
        window,
        view_id="galaxy_view",
        title="Contatti e Imperi",
        tab_specs=_GALAXY_TABS,
        main_section="Imperi Conosciuti",
    )


def build_diplomacy_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_dip_view(
        snapshot,
        window,
        view_id="diplomacy_view",
        title="Diplomazia e Spionaggio",
        tab_specs=_DIPLO_TABS,
        main_section="Relazioni e Intelligence",
    )


def build_first_contact_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_dip_view(
        snapshot,
        window,
        view_id="first_contact_view",
        title="Primo Contatto",
        main_section="Indagine Primo Contatto",
    )


def build_espionage_operation_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_dip_view(
        snapshot,
        window,
        view_id="espionage_operation_view",
        title="Operazione di Spionaggio",
        main_section="Stato Operazione",
    )


def build_agreement_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_dip_view(
        snapshot,
        window,
        view_id="agreement_negotiation_view",
        title="Negoziazione Accordo",
        main_section="Termini Accordo",
    )


def format_diplomacy_summary(view: VirtualView) -> str:
    """Return concise linear Italian readout for Numpad Divide or Alt+W on diplomacy views."""
    texts = [i.label for i in view.items if i.kind == VirtualItemKind.TEXT and i.label][:4]
    btns = sum(1 for i in view.items if i.kind == VirtualItemKind.BUTTON and i.item_id.startswith("dip:btn:"))
    head = f"{view.title}."
    if texts:
        head += " " + ", ".join(texts) + "."
    if btns:
        lbl = "1 azione disponibile" if btns == 1 else f"{btns} azioni disponibili"
        head += f" {lbl}."
    return head
