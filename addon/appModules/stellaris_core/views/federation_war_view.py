"""Virtualized NVDA-first views for Federation, Galactic Community, War, War Goals, and Claims."""

from __future__ import annotations

import re

from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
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
    main_section: str = "Informazioni",
    action_section: str = "Azioni",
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
                    item_id=f"fw:txt:{idx}",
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
                    item_id=f"fw:btn:{idx}",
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

    close_btn = _find_btn(vis, ("close", "close_button"))
    if close_btn is not None and close_btn.rect and close_btn.rect.client_center:
        items.append(
            VirtualItem(
                item_id="fw:action:close",
                label=f"Chiudi {title}",
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=False,
                section="Azioni",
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


_FED_TABS = (
    ("fed:tab:levels", ("tab_levels", "tab_levels_active"), "Livelli"),
    ("fed:tab:members", ("tab_members", "tab_members_active"), "Membri"),
    ("fed:tab:fleets", ("tab_fleets", "tab_fleets_active"), "Flotte"),
    ("fed:tab:laws", ("tab_laws", "tab_laws_active"), "Leggi"),
)
_GC_TABS = (
    ("gc:tab:community", ("tab_community", "tab_community_active"), "Comunità"),
    ("gc:tab:senate", ("tab_senate", "tab_senate_active"), "Senato"),
    ("gc:tab:resolutions", ("tab_resolutions", "tab_resolutions_active"), "Risoluzioni"),
)


def build_federation_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_fw_view(
        snapshot,
        window,
        view_id="federation_view",
        title="Federazione",
        tab_specs=_FED_TABS,
        main_section="Federazione e Leggi",
    )


def build_galactic_community_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_fw_view(
        snapshot,
        window,
        view_id="galactic_community_view",
        title="Comunità Galattica",
        tab_specs=_GC_TABS,
        main_section="Senato e Risoluzioni",
    )


def build_waroverview_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_fw_view(
        snapshot,
        window,
        view_id="waroverview",
        title="Panoramica Guerra",
        main_section="Esaurimento Bellico e Scontri",
        action_section="Trattati e Pace",
    )


def build_war_goals_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_fw_view(
        snapshot,
        window,
        view_id="war_goals_view",
        title="Obiettivi di Guerra",
        main_section="Obiettivi e Alleati",
    )


def build_claims_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_fw_view(
        snapshot,
        window,
        view_id="claims_view",
        title="Rivendicazioni",
        main_section="Sistemi e Costi",
    )


def format_federation_war_summary(view: VirtualView) -> str:
    """Return concise linear Italian readout for Numpad Divide or Alt+W on federation/war views."""
    texts = [i.label for i in view.items if i.kind == VirtualItemKind.TEXT and i.label][:4]
    btns = sum(1 for i in view.items if i.kind == VirtualItemKind.BUTTON and i.item_id.startswith("fw:btn:"))
    head = f"{view.title}."
    if texts:
        head += " " + ", ".join(texts) + "."
    if btns:
        lbl = "1 comando disponibile" if btns == 1 else f"{btns} comandi disponibili"
        head += f" {lbl}."
    return head
