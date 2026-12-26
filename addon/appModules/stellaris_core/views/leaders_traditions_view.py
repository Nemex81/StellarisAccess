"""Virtualized NVDA-first views for Leaders, Traits, Traditions, Ascension Perks, and Species."""

from __future__ import annotations

import re

from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .models import VirtualItem, VirtualItemKind, VirtualView

_WS_RE = re.compile(r"\s+")
_ICON_RE = re.compile(r"(?:\|\d+\s+|\b(?:unity|leader_skill|trait_points)\s*)", re.IGNORECASE)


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


def _build_generic_lt_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None,
    *,
    view_id: str,
    title: str,
    tab_specs: tuple[tuple[str, tuple[str, ...], str], ...] = (),
    main_section: str = "Elenco",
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
            is_act = btn.name.lower().endswith("_active") or btn.name.lower().endswith("_selected")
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
                    item_id=f"lt:txt:{idx}",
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
                    item_id=f"lt:btn:{idx}",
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
                item_id="lt:action:close",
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


def build_leaders_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    win = window if window is not None else snapshot.active_window()
    vid = win.name if win is not None else "leaders_view"
    titles = {
        "leaders_view": "Leader dell'Impero",
        "leader_pool_view": "Reclutamento Leader",
        "assign_trait_view": "Scelta Tratto Leader",
        "select_leader_view": "Selezione Leader",
        "assign_leader_view": "Assegnazione Leader",
    }
    return _build_generic_lt_view(
        snapshot,
        win,
        view_id=vid,
        title=titles.get(vid, "Leader"),
        main_section="Leader e Dettagli",
    )


_TRAD_TABS = (
    ("trad:tab:traditions", ("tab_traditions", "tab_traditions_active"), "Tradizioni"),
    ("trad:tab:crisis", ("tab_crisis", "tab_crisis_active"), "Crisi"),
)
_SPECIES_TABS = (
    ("lt:tab:empire_species", ("show_empire_species_tab_button", "show_empire_species_tab_button_selected"), "Specie dell'Impero"),
    ("lt:tab:galaxy_species", ("show_galaxy_species_tab_button", "show_galaxy_species_tab_button_selected"), "Specie della Galassia"),
)


def build_traditions_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_generic_lt_view(
        snapshot,
        window,
        view_id="traditions_view",
        title="Tradizioni e Ascensione",
        tab_specs=_TRAD_TABS,
        main_section="Tradizioni e Costi",
    )


def build_ascension_perks_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_generic_lt_view(
        snapshot,
        window,
        view_id="ascension_perks_view",
        title="Benefici di Ascensione",
        main_section="Benefici Disponibili",
    )


def build_species_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_generic_lt_view(
        snapshot,
        window,
        view_id="species_view",
        title="Specie",
        tab_specs=_SPECIES_TABS,
        main_section="Specie e Diritti",
    )


def format_leaders_traditions_summary(view: VirtualView) -> str:
    """Return concise linear Italian readout for Numpad Divide on leader/tradition/species views."""
    texts = [i.label for i in view.items if i.kind == VirtualItemKind.TEXT and i.label][:4]
    btns = sum(1 for i in view.items if i.kind == VirtualItemKind.BUTTON and i.item_id.startswith("lt:btn:"))
    head = f"{view.title}."
    if texts:
        head += " " + ", ".join(texts) + "."
    if btns:
        lbl = "1 comando disponibile" if btns == 1 else f"{btns} comandi disponibili"
        head += f" {lbl}."
    return head
