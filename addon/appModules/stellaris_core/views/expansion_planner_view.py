"""Virtualized NVDA-first views for expansion_planner_view.gui and colonize_planet_view.gui."""

from __future__ import annotations

import re

from ..i18n import tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .generic_view_builder import clip_kwargs
from .models import VirtualItem, VirtualItemKind, VirtualView

_WS_RE = re.compile(r"\s+")
_FILTER_SPECS: tuple[tuple[str, str, str], ...] = (
    ("filter_is_surveyed", "Solo sistemi ispezionati", "Surveyed systems only"),
    ("filter_is_colonizable", "Solo pianeti colonizzabili", "Colonizable planets only"),
    ("filter_is_terraforming_candidate", "Solo candidati terraformazione", "Terraforming candidates only"),
)


def _clean(value: str) -> str:
    return _WS_RE.sub(" ", (value or "").replace("\xa0", " ")).strip()


def _find(
    widgets: list[RawWidgetNode],
    name_low: str,
    path_tok: str = "",
    kind: WidgetKind | None = None,
) -> RawWidgetNode | None:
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


def _group_rows(widgets: list[RawWidgetNode], path_tok: str) -> list[list[RawWidgetNode]]:
    tok = path_tok.lower()
    groups: dict[str, list[RawWidgetNode]] = {}
    order: list[str] = []
    for w in widgets:
        if tok not in w.container_path.lower():
            continue
        parent = w.container_path.rsplit("/", 1)[0] if "/" in w.container_path else w.container_path
        if parent not in groups:
            groups[parent] = []
            order.append(parent)
        groups[parent].append(w)
    return [groups[k] for k in order]


def build_expansion_planner_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a linear NVDA view for the Expansion Planner (filters and habitable planets)."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("expansion_planner_view", tr("Pianificatore Espansione", "Expansion Planner"), "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    sec_filters = tr("Filtri Espansione", "Expansion Filters")
    sec_planets = tr("Pianeti Abitabili", "Habitable Planets")
    sec_sort = tr("Ordinamento e Azioni", "Sorting and Actions")

    # 1. Filters (checkboxes)
    for tok, it_label, en_label in _FILTER_SPECS:
        chk = _find(vis, "checked", tok, WidgetKind.CHECKBOX)
        if chk is not None:
            items.append(
                VirtualItem(
                    item_id=f"exp:filter:{tok}",
                    label=tr(it_label, en_label),
                    value="",
                    kind=VirtualItemKind.CHECKBOX,
                    enabled=bool(chk.enabled),
                    checked=chk.checked,
                    focused=bool(chk.focused),
                    section=sec_filters,
                    target_point=chk.rect.client_center if chk.rect else None,
                    raw_path=chk.container_path,
                    hint=tr("Invio o Spazio attiva o disattiva questo filtro pianeti.", "Enter or Space toggles this planet filter."),
                )
            )

    # 2. Habitable planet rows
    planet_vis = [w for w in vis if w.name.lower() != "list_bg"]
    planet_rows = _group_rows(planet_vis, "expansion_target_entry")
    if not planet_rows:
        planet_rows = _group_rows(planet_vis, "/list/")
    for idx, row in enumerate(planet_rows):
        name_nd = _find(row, "planet_name", "", WidgetKind.TEXT)
        cls_nd = _find(row, "planet_class", "", WidgetKind.TEXT)
        hab_nd = _find(row, "habitability_amount", "", WidgetKind.TEXT)
        size_nd = _find(row, "planet_size_amount", "", WidgetKind.TEXT)
        dist_nd = _find(row, "expansion_distance", "", WidgetKind.TEXT)
        rare_nd = _find(row, "rare_deposit_num", "", WidgetKind.TEXT)
        if name_nd is None and hab_nd is None and cls_nd is None:
            continue
        pname = _clean(name_nd.text) if name_nd else tr(f"Pianeta {idx + 1}", f"Planet {idx + 1}")
        details: list[str] = []
        if cls_nd and _clean(cls_nd.text):
            details.append(_clean(cls_nd.text))
        if hab_nd and _clean(hab_nd.text):
            details.append(tr(f"abitabilità {_clean(hab_nd.text)}", f"habitability {_clean(hab_nd.text)}"))
        if size_nd and _clean(size_nd.text):
            details.append(tr(f"taglia {_clean(size_nd.text)}", f"size {_clean(size_nd.text)}"))
        if dist_nd and _clean(dist_nd.text):
            details.append(tr(f"distanza {_clean(dist_nd.text)}", f"distance {_clean(dist_nd.text)}"))
        if rare_nd and _clean(rare_nd.text) and _clean(rare_nd.text) != "0":
            details.append(tr(f"{_clean(rare_nd.text)} depositi rari", f"{_clean(rare_nd.text)} rare deposits"))
        cand_btns = [
            _find(row, "zoom_to_planet", "", WidgetKind.BUTTON),
            _find(row, "bg", "", WidgetKind.BUTTON),
            _find(row, "background", "", WidgetKind.BUTTON),
        ]
        btn = next((b for b in cand_btns if b is not None and b.enabled), None) or next((b for b in cand_btns if b is not None), None)
        target = btn.rect.client_center if (btn and btn.rect and btn.rect.client_center) else None
        if target is None and name_nd and name_nd.rect and name_nd.rect.client_center:
            target = name_nd.rect.client_center
        items.append(
            VirtualItem(
                item_id=f"exp:planet:{idx}",
                label=pname,
                value=", ".join(details),
                kind=VirtualItemKind.BUTTON if target is not None else VirtualItemKind.TEXT,
                enabled=bool(btn.enabled) if btn is not None else True,
                checked=None,
                focused=False,
                section=sec_planets,
                target_point=target,
                raw_path=row[0].container_path,
                announce_value=bool(details),
                hint=tr("Invio centra questo pianeta o apre le opzioni di colonizzazione.", "Enter centers this planet or opens colonization options.") if target is not None else "",
                **clip_kwargs(btn or name_nd or row[0]),
            )
        )

    # 3. Sort and close actions
    for bname, lbl_fb in (
        ("habitability", tr("Ordina per Abitabilità", "Sort by Habitability")),
        ("distance", tr("Ordina per Distanza", "Sort by Distance")),
        ("size", tr("Ordina per Taglia", "Sort by Size")),
        ("class", tr("Ordina per Classe", "Sort by Class")),
        ("name", tr("Ordina per Nome", "Sort by Name")),
        ("close", tr("Chiudi Pianificatore Espansione", "Close Expansion Planner")),
    ):
        btn = _find(vis, bname, "", WidgetKind.BUTTON)
        if btn is not None and btn.rect and btn.rect.client_center:
            iid = "exp:action:close" if bname == "close" else f"exp:sort:{bname}"
            if bname == "close":
                lbl = tr("Chiudi Pianificatore Espansione", "Close Expansion Planner")
            else:
                raw_lbl = _clean(btn.text)
                if raw_lbl and not raw_lbl.lower().startswith(("ordina", "sort")):
                    lbl = tr(f"Ordina per {raw_lbl}", f"Sort by {raw_lbl}")
                else:
                    lbl = raw_lbl or lbl_fb
            items.append(
                VirtualItem(
                    item_id=iid,
                    label=lbl,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(btn.enabled),
                    checked=None,
                    focused=bool(btn.focused),
                    section=sec_sort,
                    target_point=btn.rect.client_center,
                    raw_path=btn.container_path,
                    hint=tr("Chiude il pianificatore espansione (Escape).", "Closes the expansion planner (Escape).") if bname == "close" else tr("Invio riordina l'elenco pianeti secondo questo criterio.", "Enter sorts the planet list by this criterion."),
                )
            )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    n_planets = sum(1 for i in items if i.item_id.startswith("exp:planet:"))
    sub_lbl = (
        tr("1 pianeta trovato", "1 planet found")
        if n_planets == 1
        else tr(f"{n_planets} pianeti trovati", f"{n_planets} planets found")
    )
    return VirtualView(
        view_id="expansion_planner_view",
        title=tr("Pianificatore Espansione", "Expansion Planner"),
        subtitle=sub_lbl,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def format_expansion_planner_summary(view: VirtualView) -> str:
    """Return concise linear bilingual readout for Numpad Divide on expansion_planner_view."""
    planets = [i for i in view.items if i.item_id.startswith("exp:planet:")]
    if not planets:
        return tr(
            "Pianificatore Espansione. Nessun pianeta trovato con i filtri attuali.",
            "Expansion Planner. No planets found with current filters.",
        )
    first = planets[0]
    cnt_lbl = (
        tr("1 pianeta trovato", "1 planet found")
        if len(planets) == 1
        else tr(f"{len(planets)} pianeti trovati", f"{len(planets)} planets found")
    )
    return tr(
        f"Pianificatore Espansione. {cnt_lbl}. Primo pianeta: {first.label}, {first.value}.",
        f"Expansion Planner. {cnt_lbl}. First planet: {first.label}, {first.value}.",
    )


def build_colonize_planet_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a linear NVDA view for the Colonize Planet dialog (species/colony ships and confirm)."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("colonize_planet_view", tr("Colonizzazione Pianeta", "Colonize Planet"), "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    sec_target = tr("Pianeta da Colonizzare", "Target Planet")
    sec_sources = tr("Specie e Navi Colonia Disponibili", "Available Species and Colony Ships")
    sec_confirm = tr("Conferma Colonizzazione", "Confirm Colonization")

    # 1. Target planet info
    title_nd = _find(vis, "title", "", WidgetKind.TEXT)
    pcls_nd = _find(vis, "planet_class_name", "", WidgetKind.TEXT)
    psize_nd = _find(vis, "planet_size_amount", "", WidgetKind.TEXT)
    pdist_nd = _find(vis, "planet_districts_amount", "", WidgetKind.TEXT)
    for iid, lbl, nd in (
        ("col:info:title", tr("Pianeta", "Planet"), title_nd),
        ("col:info:class", tr("Classe", "Class"), pcls_nd),
        ("col:info:size", tr("Taglia", "Size"), psize_nd),
        ("col:info:districts", tr("Distretti", "Districts"), pdist_nd),
    ):
        val = _clean(nd.text) if nd else ""
        if val:
            items.append(
                VirtualItem(
                    item_id=iid,
                    label=lbl,
                    value=val,
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec_target,
                    target_point=None,
                    raw_path=nd.container_path if nd else "",
                )
            )

    # 2. Available species or colony ships
    src_rows = _group_rows(vis, "expansion_source_list")
    for idx, row in enumerate(src_rows):
        sp_nd = _find(row, "species_name_text", "", WidgetKind.TEXT) or _find(row, "ship_name", "", WidgetKind.TEXT)
        hab_nd = _find(row, "habitability_percentage", "", WidgetKind.TEXT)
        cost_nd = _find(row, "colony_ship_cost", "", WidgetKind.TEXT) or _find(row, "cost_text", "", WidgetKind.TEXT)
        loc_nd = _find(row, "ship_location", "", WidgetKind.TEXT)
        texts = [_clean(w.text) for w in row if w.kind == WidgetKind.TEXT and _clean(w.text)]
        if sp_nd is None and not texts:
            continue
        label = _clean(sp_nd.text) if sp_nd else texts[0]
        parts: list[str] = []
        if hab_nd and _clean(hab_nd.text):
            parts.append(tr(f"abitabilità {_clean(hab_nd.text)}", f"habitability {_clean(hab_nd.text)}"))
        if cost_nd and _clean(cost_nd.text):
            parts.append(tr(f"costo {_clean(cost_nd.text)}", f"cost {_clean(cost_nd.text)}"))
        if loc_nd and _clean(loc_nd.text):
            parts.append(tr(f"in {_clean(loc_nd.text)}", f"at {_clean(loc_nd.text)}"))
        btn = _find(row, "background", "", WidgetKind.BUTTON) or next(
            (w for w in row if w.kind == WidgetKind.BUTTON and w.rect and w.rect.client_center), None
        )
        target = btn.rect.client_center if (btn and btn.rect and btn.rect.client_center) else None
        items.append(
            VirtualItem(
                item_id=f"col:source:{idx}",
                label=label,
                value=", ".join(parts),
                kind=VirtualItemKind.BUTTON if target is not None else VirtualItemKind.TEXT,
                enabled=bool(btn.enabled) if btn else True,
                checked=None,
                focused=False,
                section=sec_sources,
                target_point=target,
                raw_path=row[0].container_path,
                announce_value=bool(parts),
                hint=tr("Invio seleziona questa specie o nave colonia per la colonizzazione.", "Enter selects this species or colony ship for colonization.") if target is not None else "",
                **clip_kwargs(btn or row[0]),
            )
        )

    # 3. Automation checkbox, confirm Colonize, close
    auto_chk = _find(vis, "automation_checkbox", "", WidgetKind.CHECKBOX)
    if auto_chk is not None:
        items.append(
            VirtualItem(
                item_id="col:opt:automation",
                label=tr("Automazione colonia", "Colony automation"),
                value="",
                kind=VirtualItemKind.CHECKBOX,
                enabled=bool(auto_chk.enabled),
                checked=auto_chk.checked,
                focused=False,
                section=sec_confirm,
                target_point=auto_chk.rect.client_center if auto_chk.rect else None,
                raw_path=auto_chk.container_path,
                hint=tr("Invio o Spazio attiva l'automazione sulla nuova colonia.", "Enter or Space enables automation on the new colony."),
            )
        )
    col_btn = _find(vis, "colonize_button", "", WidgetKind.BUTTON)
    if col_btn is not None and col_btn.rect and col_btn.rect.client_center:
        items.append(
            VirtualItem(
                item_id="col:action:confirm",
                label=_clean(col_btn.text) or tr("Colonizza", "Colonize"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(col_btn.enabled),
                checked=None,
                focused=bool(col_btn.focused),
                section=sec_confirm,
                target_point=col_btn.rect.client_center,
                raw_path=col_btn.container_path,
                hint=tr("Avvia la colonizzazione del pianeta (Ctrl Invio).", "Starts colonizing the planet (Ctrl Enter).") if col_btn.enabled else "",
            )
        )
    close_btn = _find(vis, "close", "", WidgetKind.BUTTON)
    if close_btn is not None and close_btn.rect and close_btn.rect.client_center:
        items.append(
            VirtualItem(
                item_id="col:action:close",
                label=_clean(close_btn.text) or tr("Annulla colonizzazione", "Cancel colonization"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=False,
                section=sec_confirm,
                target_point=close_btn.rect.client_center,
                raw_path=close_btn.container_path,
                hint=tr("Annulla e chiude la finestra colonizzazione (Escape).", "Cancels and closes the colonization window (Escape)."),
            )
        )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    pname = _clean(title_nd.text) if title_nd else tr("Pianeta", "Planet")
    return VirtualView(
        view_id="colonize_planet_view",
        title=tr("Colonizzazione Pianeta", "Colonize Planet"),
        subtitle=pname,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def format_colonize_summary(view: VirtualView) -> str:
    """Return concise linear bilingual readout for Numpad Divide on colonize_planet_view."""
    vals = {i.item_id: i.value for i in view.items if i.value}
    sources = sum(1 for i in view.items if i.item_id.startswith("col:source:"))
    parts = [tr(f"Colonizzazione di {vals.get('col:info:title', view.subtitle)}.", f"Colonizing {vals.get('col:info:title', view.subtitle)}.")]
    if vals.get("col:info:class"):
        parts.append(tr(f"Classe {vals['col:info:class']}.", f"Class {vals['col:info:class']}."))
    if vals.get("col:info:size"):
        parts.append(tr(f"Taglia {vals['col:info:size']}.", f"Size {vals['col:info:size']}."))
    parts.append(tr(f"{sources} opzioni di colonizzazione disponibili.", f"{sources} colonization options available."))
    return " ".join(parts)
