"""Virtualized NVDA-first views for Leaders, Traits, Traditions, Ascension Perks, and Species."""

from __future__ import annotations

import re

from ..i18n import tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .generic_view_builder import build_structured_items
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
    main_section: str = "",
    action_section: str = "",
) -> VirtualView:
    sec_main = main_section or tr("Elenco", "List")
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
            is_act = btn.name.lower().endswith("_active") or btn.name.lower().endswith("_selected")
            items.append(VirtualItem(item_id=iid, label=_clean(btn.text) or fb_lbl, value=tr("attiva", "active") if is_act else "", kind=VirtualItemKind.BUTTON, enabled=True, checked=is_act, focused=False, section=tr("Schede", "Tabs"), target_point=btn.rect.client_center if btn.rect else None, raw_path=btn.container_path))

    items.extend(build_structured_items(vis, prefix="lt", exclude_names=exclude | {"leader_pool_close"}, section_edit=tr("Campi di Testo", "Text Fields"), section_ctrl=sec_act, section_rows=sec_act, section_text=sec_main, assign_generic_close=False, max_items=240))

    close_btn = _find_btn(vis, ("close", "close_button", "leader_pool_close"))
    if close_btn is not None and close_btn.rect and close_btn.rect.client_center:
        items.append(VirtualItem(item_id="lt:action:close", label=tr(f"Chiudi {title}", f"Close {title}"), value="", kind=VirtualItemKind.BUTTON, enabled=bool(close_btn.enabled), checked=None, focused=False, section=tr("Azioni", "Actions"), target_point=close_btn.rect.client_center, raw_path=close_btn.container_path))

    sub = next((i.label for i in items if i.kind == VirtualItemKind.TEXT and i.label), "")
    return VirtualView(view_id=view_id, title=title, subtitle=sub[:80], sections=_dedup_sections(items), items=tuple(items), escape_closes=True)


def build_leaders_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    win = window if window is not None else snapshot.active_window()
    vid = win.name if win is not None else "leaders_view"
    titles = {
        "leaders_view": tr("Leader dell'Impero", "Empire Leaders"),
        "leader_pool_view": tr("Reclutamento Leader", "Leader Recruitment"),
        "assign_trait_view": tr("Scelta Tratto Leader", "Choose Leader Trait"),
        "select_leader_view": tr("Selezione Leader", "Select Leader"),
        "assign_leader_view": tr("Assegnazione Leader", "Assign Leader"),
    }
    return _build_generic_lt_view(snapshot, win, view_id=vid, title=titles.get(vid, tr("Leader", "Leaders")), main_section=tr("Leader e Dettagli", "Leaders and Details"))


def build_traditions_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    tabs = (
        ("trad:tab:traditions", ("tab_traditions", "tab_traditions_active"), tr("Tradizioni", "Traditions")),
        ("trad:tab:crisis", ("tab_crisis", "tab_crisis_active"), tr("Crisi", "Crisis")),
    )
    return _build_generic_lt_view(snapshot, window, view_id="traditions_view", title=tr("Tradizioni e Ascensione", "Traditions and Ascension"), tab_specs=tabs, main_section=tr("Tradizioni e Costi", "Traditions and Costs"))


def build_ascension_perks_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_generic_lt_view(snapshot, window, view_id="ascension_perks_view", title=tr("Benefici di Ascensione", "Ascension Perks"), main_section=tr("Benefici Disponibili", "Available Perks"))


def build_species_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    tabs = (
        ("lt:tab:empire_species", ("show_empire_species_tab_button", "show_empire_species_tab_button_selected"), tr("Specie dell'Impero", "Empire Species")),
        ("lt:tab:galaxy_species", ("show_galaxy_species_tab_button", "show_galaxy_species_tab_button_selected"), tr("Specie della Galassia", "Galactic Species")),
    )
    return _build_generic_lt_view(snapshot, window, view_id="species_view", title=tr("Specie", "Species"), tab_specs=tabs, main_section=tr("Specie e Diritti", "Species and Rights"))


def format_leaders_traditions_summary(view: VirtualView) -> str:
    """Return concise linear bilingual (IT/EN) readout for Numpad Divide on leader/tradition/species views."""
    texts = [i.label for i in view.items if i.kind == VirtualItemKind.TEXT and i.label][:4]
    btns = sum(1 for i in view.items if i.kind == VirtualItemKind.BUTTON and i.item_id.startswith("lt:btn:"))
    head = f"{view.title}."
    if texts:
        head += " " + ", ".join(texts) + "."
    if btns:
        lbl = tr("1 comando disponibile", "1 command available") if btns == 1 else tr(f"{btns} comandi disponibili", f"{btns} commands available")
        head += f" {lbl}."
    return head
