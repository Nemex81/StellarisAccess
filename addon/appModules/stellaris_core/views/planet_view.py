"""Virtualized NVDA-first view builder for Stellaris planet_view (planet_view.gui)."""

from __future__ import annotations

import re

from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from ..widget_labels import resolve_widget_label
from .generic_view_builder import clip_kwargs
from .models import VirtualItem, VirtualItemKind, VirtualView

_WS_RE = re.compile(r"\s+")
_GRID_ROW_RE = re.compile(r"/(main_districts_grid_box|districts_grid_box)/row_(\d+)/", re.IGNORECASE)
_BLDG_ROW_RE = re.compile(r"/(buildings_grid_box|zone_buildings_grid_box|buildings_grid|blockers_grid)/row_(\d+)/", re.IGNORECASE)
_SLB_ROW_RE = re.compile(r"/row_(\d+)/", re.IGNORECASE)

_RESOURCE_NAMES_IT: dict[str, str] = {
    "energy": "Crediti Energetici",
    "minerals": "Minerali",
    "food": "Cibo",
    "consumer_goods": "Beni di Consumo",
    "alloys": "Leghe",
    "trade": "Commercio",
    "influence": "Influenza",
    "unity": "Unità",
    "physics_research": "Fisica",
    "society_research": "Sociologia",
    "engineering_research": "Ingegneria",
    "minor_artifacts": "Manufatti Minori",
    "volatile_motes": "Particelle volatili",
    "exotic_gases": "Gas Esotici",
    "rare_crystals": "Cristalli Rari",
    "sr_living_metal": "Metallo Vivente",
    "sr_zro": "Zro",
    "sr_dark_matter": "Materia Oscura",
    "nanites": "Naniti",
}

_SIDEBAR_TITLES_IT: tuple[tuple[str, str], ...] = (
    ("decisions_window", "Decisioni Pianeta"),
    ("district_details_window", "Dettagli Distretto"),
    ("construction_window", "Costruisci Edificio"),
    ("district_construction_window", "Costruisci Distretto"),
    ("zone_construction_window", "Costruisci Distretto Specializzato"),
    ("designation_selection_window", "Designazione Colonia"),
    ("terraform_window", "Terraformazione"),
    ("automation_settings_window", "Automazione Colonia"),
    ("job_summary_window", "Riepilogo Lavori"),
)


def _clean(value: str) -> str:
    txt = (value or "").replace("\xa0", " ").strip()
    txt = re.sub(r"\bjob_[a-z_]+(?:\|\d+)?\b\s*", "", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\bmod_planet_max_districts_add\|\d+\s*", "Distretti massimi ", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\bresource_time\s*", "Tempo: ", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\bblocker\s+(?=[A-ZÀ-ÖØ-Ý])", "Ostacolo: ", txt)
    txt = re.sub(r"\b(?:planetsize|districtadd)\b\s*", "", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\bpop\s+(?=[A-ZÀ-ÖØ-Ý])", "", txt)
    for key, label in _RESOURCE_NAMES_IT.items():
        txt = re.sub(rf"\b{re.escape(key)}\|\d+\s*", f"{label}: ", txt, flags=re.IGNORECASE)
    return _WS_RE.sub(" ", txt).strip()


def _slug(value: str) -> str:
    txt = re.sub(r"[^a-z0-9àèéìòù]+", "_", _clean(value).lower()).strip("_")
    return txt or "item"


def _find_text(vis: list[RawWidgetNode], name_low: str, token: str = "") -> str:
    tok = token.lower()
    for w in vis:
        if w.kind == WidgetKind.TEXT and w.name.lower() == name_low:
            if tok and tok not in w.container_path.lower():
                continue
            txt = _clean(w.text)
            if txt:
                return txt
    return ""


def _find_btn(vis: list[RawWidgetNode], name_low: str, token: str = "") -> RawWidgetNode | None:
    tok = token.lower()
    for w in vis:
        if w.kind == WidgetKind.BUTTON and w.name.lower() == name_low:
            if tok and tok not in w.container_path.lower():
                continue
            return w
    return None


def _build_sidebar_subview(vis: list[RawWidgetNode], planet_name: str) -> VirtualView:
    sb_nodes = [w for w in vis if "/side_bar_window/" in w.container_path.lower()]
    panel_key = ""
    panel_title = "Pannello Laterale Pianeta"
    for key, title in _SIDEBAR_TITLES_IT:
        if any(f"/side_bar_window/{key}/" in w.container_path.lower() for w in sb_nodes):
            panel_key = key
            panel_title = title
            break
    header = _find_text(sb_nodes, "header") or panel_title
    items: list[VirtualItem] = []

    if panel_key == "decisions_window":
        rows: dict[int, list[RawWidgetNode]] = {}
        for w in sb_nodes:
            if "/decisions_list/" not in w.container_path.lower():
                continue
            m = _SLB_ROW_RE.search(w.container_path)
            if m:
                rows.setdefault(int(m.group(1)), []).append(w)
        for ridx in sorted(rows):
            rnodes = rows[ridx]
            name_node = next((w for w in rnodes if w.kind == WidgetKind.TEXT and w.name.lower() == "decision_name" and _clean(w.text)), None)
            cost_txt = _find_text(rnodes, "decision_cost")
            eff_txt = _find_text(rnodes, "decision_effects")
            btn = next((w for w in rnodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "button_decision"), None)
            dname = _clean(name_node.text) if name_node else f"Decisione {ridx + 1}"
            parts = [dname]
            if cost_txt:
                parts.append(f"costo {cost_txt}")
            if eff_txt:
                parts.append(eff_txt)
            pt = (
                btn.rect.client_center
                if (btn is not None and btn.rect is not None and btn.rect.client_center is not None)
                else (name_node.rect.client_center if (name_node is not None and name_node.rect is not None) else None)
            )
            items.append(
                VirtualItem(
                    item_id=f"planet:decision:{_slug(dname)}",
                    label=", ".join(parts),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(pt is not None and (btn.enabled if btn is not None else True)),
                    checked=None,
                    focused=bool(btn.focused if btn is not None else False),
                    section="Decisioni",
                    target_point=pt,
                    raw_path=(btn or name_node).container_path if (btn or name_node) else "",
                )
            )
    else:
        for idx, w in enumerate(sb_nodes):
            if w.name.lower() == "close" and w.container_path.lower() == "planet_view/side_bar_window/close":
                continue
            if w.kind == WidgetKind.BUTTON:
                lbl = _clean(w.text) or resolve_widget_label(w, fallback_index=idx + 1)
                items.append(
                    VirtualItem(
                        item_id=f"planet:sb:{idx}:{w.name.lower()}",
                        label=lbl,
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=bool(w.enabled and w.rect and w.rect.client_center),
                        checked=None,
                        focused=bool(w.focused),
                        section=header,
                        target_point=w.rect.client_center if w.rect is not None else None,
                        raw_path=w.container_path,
                        **clip_kwargs(w),
                    )
                )
            elif w.kind == WidgetKind.CHECKBOX:
                lbl = _clean(w.text) or resolve_widget_label(w, fallback_index=idx + 1)
                items.append(
                    VirtualItem(
                        item_id=f"planet:sb_chk:{idx}:{w.name.lower()}",
                        label=lbl,
                        value="",
                        kind=VirtualItemKind.CHECKBOX,
                        enabled=bool(w.enabled and w.rect and w.rect.client_center),
                        checked=w.checked,
                        focused=bool(w.focused),
                        section=header,
                        target_point=w.rect.client_center if w.rect is not None else None,
                        raw_path=w.container_path,
                        **clip_kwargs(w),
                    )
                )
            elif w.kind == WidgetKind.EDITBOX:
                lbl = resolve_widget_label(w, fallback_index=idx + 1)
                items.append(
                    VirtualItem(
                        item_id=f"planet:sb_edit:{idx}:{w.name.lower()}",
                        label=lbl,
                        value=_clean(w.text),
                        kind=VirtualItemKind.EDITBOX,
                        enabled=bool(w.enabled),
                        checked=None,
                        focused=bool(w.focused),
                        section=header,
                        target_point=w.rect.client_center if w.rect is not None else None,
                        raw_path=w.container_path,
                        **clip_kwargs(w),
                    )
                )
            elif w.kind == WidgetKind.TEXT and _clean(w.text) and w.name.lower() != "header":
                items.append(
                    VirtualItem(
                        item_id=f"planet:sb_txt:{idx}:{w.name.lower()}",
                        label=_clean(w.text),
                        value="",
                        kind=VirtualItemKind.TEXT,
                        enabled=True,
                        checked=None,
                        focused=False,
                        section=header,
                        target_point=None,
                        raw_path=w.container_path,
                    )
                )

    close_btn = _find_btn(sb_nodes, "close", "/side_bar_window/")
    if close_btn is not None:
        items.append(
            VirtualItem(
                item_id="planet:sidebar:close",
                label="Chiudi pannello laterale",
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=bool(close_btn.focused),
                section="Azioni",
                target_point=close_btn.rect.client_center if close_btn.rect is not None else None,
                raw_path=close_btn.container_path,
            )
        )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    sub = f"{planet_name}, {len(items)} voci" if planet_name else f"{len(items)} voci"
    return VirtualView(
        view_id="planet_view",
        title=header,
        subtitle=sub,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def _build_district_items(vis: list[RawWidgetNode]) -> list[VirtualItem]:
    groups: dict[tuple[str, int], list[RawWidgetNode]] = {}
    for w in vis:
        m = _GRID_ROW_RE.search(w.container_path)
        if m:
            groups.setdefault((m.group(1).lower(), int(m.group(2))), []).append(w)
    items: list[VirtualItem] = []
    for key in sorted(groups, key=lambda t: (0 if t[0] == "main_districts_grid_box" else 1, t[1])):
        nodes = groups[key]
        dname = _find_text(nodes, "name")
        trig = _find_text(nodes, "triggered_name")
        count = _find_text(nodes, "num_districts_text")
        build_btn = next((w for w in nodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "build_district"), None)
        if not dname and not trig:
            continue
        label = dname or trig
        val_parts = [p for p in (trig if (trig and trig != label) else "", count) if p]
        slug = _slug(label)
        items.append(
            VirtualItem(
                item_id=f"planet:district:{slug}",
                label=label,
                value=", ".join(val_parts),
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Distretti ed Edifici",
                target_point=None,
            )
        )
        if build_btn is not None:
            items.append(
                VirtualItem(
                    item_id=f"planet:build_district:{slug}",
                    label=f"Costruisci {label}",
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(build_btn.enabled and build_btn.rect and build_btn.rect.client_center),
                    checked=None,
                    focused=bool(build_btn.focused),
                    section="Distretti ed Edifici",
                    target_point=build_btn.rect.client_center if build_btn.rect is not None else None,
                    raw_path=build_btn.container_path,
                )
            )
    return items


def build_planet_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a linear NVDA view for Stellaris planet_view and its sidebar subpanels."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("planet_view", "Scheda Pianeta", "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    planet_name = _find_text(vis, "planet_name")
    display_name = planet_name or "Pianeta"

    if any("/side_bar_window/" in w.container_path.lower() for w in vis):
        return _build_sidebar_subview(vis, planet_name)

    items: list[VirtualItem] = []

    # 1. Schede Pianeta (activated via native Z/X/C/V/B shortcuts in controller)
    for tab_key, names, fallback in (
        ("summary", ("summary_tab", "summary_tab_active"), "Infrastrutture"),
        ("management", ("management_tab", "management_tab_active"), "Gestione"),
        ("population", ("population_tab", "population_tab_active"), "Economia"),
        ("armies", ("armies_tab", "armies_tab_active"), "Armate"),
        ("corporate", ("corporate_tab", "corporate_tab_active"), "Filiali"),
    ):
        btn = next((w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() in names), None)
        if btn is not None:
            is_active = btn.name.lower().endswith("_active")
            lbl = _clean(btn.text) or fallback
            items.append(
                VirtualItem(
                    item_id=f"planet:tab:{tab_key}",
                    label=f"{lbl}, attiva" if is_active else lbl,
                    value="",
                    kind=VirtualItemKind.TAB,
                    enabled=bool(btn.enabled),
                    checked=is_active,
                    focused=bool(btn.focused or is_active),
                    section="Schede Pianeta",
                    target_point=btn.rect.client_center if btn.rect is not None else None,
                    raw_path=btn.container_path,
                )
            )

    # 2. Stato Pianeta
    colony_type = _find_text(vis, "colony_type_text")
    gov_name = _find_text(vis, "name_without_title_text", "/governor_window/")
    planet_class = _find_text(vis, "management_planet_class_text")
    hab = _find_text(vis, "management_habitability")
    size = _find_text(vis, "planet_size")
    col_date = _find_text(vis, "colonization_date")
    desig = _find_text(vis, "designation_name")
    id_parts = [p for p in (colony_type, planet_class, hab, f"Dimensioni {size.replace('Dimensioni:', '').strip()}" if size else "", col_date) if p]
    if id_parts:
        items.append(
            VirtualItem(
                item_id="planet:stat:identity",
                label=display_name,
                value=", ".join(id_parts),
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Stato Pianeta",
                target_point=None,
            )
        )
    if gov_name:
        items.append(
            VirtualItem(
                item_id="planet:stat:governor",
                label="Governatore",
                value=gov_name,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Stato Pianeta",
                target_point=None,
            )
        )
    for item_id, label, widget_name in (
        ("planet:stat:stability", "Stabilità", "planet_stability_amount"),
        ("planet:stat:pops", "Popolazione", "planet_pops_amount"),
        ("planet:stat:crime", "Criminalità", "planet_crime_amount"),
        ("planet:stat:housing", "Abitazioni", "planet_housing_amount"),
        ("planet:stat:amenities", "Servizi", "planet_amenities_amount"),
        ("planet:stat:jobs", "Lavori disponibili", "planet_jobs_amount"),
        ("planet:stat:unemployed", "Disoccupati", "planet_unemployed_amount"),
    ):
        val = _find_text(vis, widget_name)
        if val:
            items.append(
                VirtualItem(
                    item_id=item_id,
                    label=label,
                    value=val,
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section="Stato Pianeta",
                    target_point=None,
                )
            )
    if desig:
        items.append(
            VirtualItem(
                item_id="planet:stat:designation",
                label="Designazione",
                value=desig,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Stato Pianeta",
                target_point=None,
            )
        )
    prod = _find_text(vis, "planetary_production_output_amount")
    if prod:
        items.append(
            VirtualItem(
                item_id="planet:stat:production",
                label="Produzione coloniale",
                value=prod,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Stato Pianeta",
                target_point=None,
            )
        )
    deficit = _find_text(vis, "planetary_consumption_output_amount")
    if deficit:
        items.append(
            VirtualItem(
                item_id="planet:stat:deficit",
                label="Deficit coloniale",
                value=deficit,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Stato Pianeta",
                target_point=None,
            )
        )

    # 3. Distretti ed Edifici (summary tab)
    items.extend(_build_district_items(vis))
    bldg_groups: dict[tuple[str, int], list[RawWidgetNode]] = {}
    for w in vis:
        bm = _BLDG_ROW_RE.search(w.container_path)
        if bm:
            bldg_groups.setdefault((bm.group(1).lower(), int(bm.group(2))), []).append(w)
    for bkey in sorted(bldg_groups):
        bnodes = bldg_groups[bkey]
        bname = _find_text(bnodes, "name") or _find_text(bnodes, "triggered_name")
        b_btn = next((w for w in bnodes if w.kind == WidgetKind.BUTTON and w.rect and w.rect.client_center), None)
        is_blocker = "blocker" in bkey[0]
        if bname:
            b_lbl = f"Ostacolo: {bname}" if is_blocker else f"Edificio: {bname}"
            if b_btn is not None:
                items.append(
                    VirtualItem(
                        item_id=f"planet:{'blocker' if is_blocker else 'bldg'}:{bkey[0]}:{bkey[1]}",
                        label=b_lbl,
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=bool(b_btn.enabled),
                        checked=None,
                        focused=bool(b_btn.focused),
                        section="Distretti ed Edifici",
                        target_point=b_btn.rect.client_center if b_btn.rect else None,
                        raw_path=b_btn.container_path,
                        **clip_kwargs(b_btn),
                    )
                )
            else:
                items.append(
                    VirtualItem(
                        item_id=f"planet:{'blocker' if is_blocker else 'bldg'}_txt:{bkey[0]}:{bkey[1]}",
                        label=b_lbl,
                        value="",
                        kind=VirtualItemKind.TEXT,
                        enabled=True,
                        checked=None,
                        focused=False,
                        section="Distretti ed Edifici",
                        target_point=None,
                    )
                )
        elif b_btn is not None:
            items.append(
                VirtualItem(
                    item_id=f"planet:{'blocker' if is_blocker else 'bldg'}:{bkey[0]}:{bkey[1]}",
                    label=resolve_widget_label(b_btn, fallback_index=bkey[1] + 1),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(b_btn.enabled),
                    checked=None,
                    focused=bool(b_btn.focused),
                    section="Distretti ed Edifici",
                    target_point=b_btn.rect.client_center if b_btn.rect else None,
                    raw_path=b_btn.container_path,
                    **clip_kwargs(b_btn),
                )
            )

    # 4. Coda di Costruzione (interagibile: clic destro o pulsanti annulla/priorità)
    bq_rows: dict[int, list[RawWidgetNode]] = {}
    for w in vis:
        if "/build_queue/" not in w.container_path.lower():
            continue
        m = _SLB_ROW_RE.search(w.container_path)
        if m:
            bq_rows.setdefault(int(m.group(1)), []).append(w)
    for ridx in sorted(bq_rows):
        rnodes = bq_rows[ridx]
        lbl = " ".join(_clean(w.text) for w in rnodes if w.kind == WidgetKind.TEXT and _clean(w.text))
        row_btn = next((w for w in rnodes if w.kind == WidgetKind.BUTTON and w.name.lower() in ("cancel_button", "bg", "background", "item_button") and w.rect and w.rect.client_center), None)
        if row_btn is None:
            row_btn = next((w for w in rnodes if w.kind == WidgetKind.BUTTON and w.rect and w.rect.client_center), None)
        if lbl:
            if row_btn is not None and row_btn.rect and row_btn.rect.client_center:
                items.append(
                    VirtualItem(
                        item_id=f"planet:queue:{ridx}",
                        label=lbl,
                        value="Clic destro o Invio per gestire",
                        kind=VirtualItemKind.BUTTON,
                        enabled=bool(row_btn.enabled),
                        checked=None,
                        focused=bool(row_btn.focused),
                        section="Coda di Costruzione",
                        target_point=row_btn.rect.client_center,
                        raw_path=row_btn.container_path,
                        **clip_kwargs(row_btn),
                    )
                )
            else:
                items.append(
                    VirtualItem(
                        item_id=f"planet:queue:{ridx}",
                        label=lbl,
                        value="",
                        kind=VirtualItemKind.TEXT,
                        enabled=True,
                        checked=None,
                        focused=False,
                        section="Coda di Costruzione",
                        target_point=None,
                    )
                )
        for qbtn in rnodes:
            if qbtn.kind == WidgetKind.BUTTON and qbtn.name.lower() in ("cancel_button", "priority_upwards", "priority_downwards") and qbtn is not row_btn and qbtn.rect and qbtn.rect.client_center:
                items.append(
                    VirtualItem(
                        item_id=f"planet:queue_act:{ridx}:{qbtn.name.lower()}",
                        label=f"{resolve_widget_label(qbtn)} ({lbl or ridx + 1})",
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=bool(qbtn.enabled),
                        checked=None,
                        focused=bool(qbtn.focused),
                        section="Coda di Costruzione",
                        target_point=qbtn.rect.client_center,
                        raw_path=qbtn.container_path,
                        **clip_kwargs(qbtn),
                    )
                )

    # 5. Altre schede visibili (Gestione / Popolazione / Armate / Filiali)
    for idx_t, w in enumerate(vis):
        path_low = w.container_path.lower()
        if not any(t in path_low for t in ("/management_window/", "/population_window/", "/armies_window/", "/corporate_window/")):
            continue
        if w.kind == WidgetKind.BUTTON and w.rect and w.rect.client_center:
            lbl = _clean(w.text) or resolve_widget_label(w, fallback_index=idx_t + 1)
            items.append(
                VirtualItem(
                    item_id=f"planet:tabitem:{_slug(w.name)}:{w.address & 0xFFFF:x}",
                    label=lbl,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(w.enabled),
                    checked=None,
                    focused=bool(w.focused),
                    section="Contenuto Scheda",
                    target_point=w.rect.client_center,
                    raw_path=w.container_path,
                    **clip_kwargs(w),
                )
            )
        elif w.kind == WidgetKind.CHECKBOX and w.rect and w.rect.client_center:
            lbl = _clean(w.text) or resolve_widget_label(w, fallback_index=idx_t + 1)
            items.append(
                VirtualItem(
                    item_id=f"planet:tabchk:{_slug(w.name)}:{w.address & 0xFFFF:x}",
                    label=lbl,
                    value="",
                    kind=VirtualItemKind.CHECKBOX,
                    enabled=bool(w.enabled),
                    checked=w.checked,
                    focused=bool(w.focused),
                    section="Contenuto Scheda",
                    target_point=w.rect.client_center,
                    raw_path=w.container_path,
                    **clip_kwargs(w),
                )
            )
        elif w.kind == WidgetKind.EDITBOX:
            items.append(
                VirtualItem(
                    item_id=f"planet:tabedit:{_slug(w.name)}:{w.address & 0xFFFF:x}",
                    label=resolve_widget_label(w, fallback_index=idx_t + 1),
                    value=_clean(w.text),
                    kind=VirtualItemKind.EDITBOX,
                    enabled=bool(w.enabled),
                    checked=None,
                    focused=bool(w.focused),
                    section="Contenuto Scheda",
                    target_point=w.rect.client_center if w.rect else None,
                    raw_path=w.container_path,
                    **clip_kwargs(w),
                )
            )
        elif w.kind == WidgetKind.TEXT and _clean(w.text):
            items.append(
                VirtualItem(
                    item_id=f"planet:tabtxt:{_slug(w.name)}:{w.address & 0xFFFF:x}",
                    label=_clean(w.text),
                    value="",
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section="Contenuto Scheda",
                    target_point=None,
                    raw_path=w.container_path,
                    **clip_kwargs(w),
                )
            )

    # 6. Azioni Rapide pianeta (rinomina, sposta capitale, anello orbitale, colonizza)
    for act_name, act_lbl in (
        ("colony_rename_button", "Rinomina colonia"),
        ("move_capital", "Sposta capitale"),
        ("open_orbital_ring", "Apri anello orbitale"),
        ("go_to_observation_post", "Apri stazione di osservazione"),
        ("colonize_button", "Colonizza"),
    ):
        abtn = _find_btn(vis, act_name)
        if abtn is not None and abtn.rect and abtn.rect.client_center:
            if not any(i.raw_path == abtn.container_path for i in items):
                items.append(
                    VirtualItem(
                        item_id=f"planet:action:{act_name}",
                        label=act_lbl,
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=bool(abtn.enabled),
                        checked=None,
                        focused=bool(abtn.focused),
                        section="Azioni Pianeta",
                        target_point=abtn.rect.client_center,
                        raw_path=abtn.container_path,
                    )
                )

    # 6. Azioni Pianeta
    for item_id, wname, tok, label in (
        ("planet:action:decisions", "decisions_button", "/planet_summary/", "Decisioni"),
        ("planet:action:terraform", "terraform_button", "/planet_summary/", "Terraforma"),
        ("planet:action:automation", "automated_development_button", "/designation_button_container/", "Automazione Colonia"),
        ("planet:action:prev_planet", "previous_planet", "/header_actions/", "Pianeta Precedente"),
        ("planet:action:next_planet", "next_planet", "/header_actions/", "Pianeta Successivo"),
        ("planet:action:zoom", "zoom_to_planet_button", "/header_actions/", "Centra Pianeta"),
        ("planet:action:close", "close", "/header_actions/", "Chiudi Pianeta"),
    ):
        btn = _find_btn(vis, wname, tok)
        if btn is not None:
            items.append(
                VirtualItem(
                    item_id=item_id,
                    label=label,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(btn.enabled and btn.rect and btn.rect.client_center),
                    checked=None,
                    focused=bool(btn.focused),
                    section="Azioni Pianeta",
                    target_point=btn.rect.client_center if btn.rect is not None else None,
                    raw_path=btn.container_path,
                )
            )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    sub = colony_type or planet_class or "Colonia"
    title = f"Pianeta {planet_name}" if planet_name else "Scheda Pianeta"
    return VirtualView(
        view_id="planet_view",
        title=title,
        subtitle=sub,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def format_planet_summary(view: VirtualView) -> str:
    """Format concise Italian summary of the active planet or sidebar subpanel (Numpad /)."""
    if view.title != "Scheda Pianeta" and not view.title.startswith("Pianeta "):
        return f"{view.title}, {view.subtitle}."
    parts = [f"{view.title}, {view.subtitle}."] if view.subtitle else [f"{view.title}."]
    stats = []
    for item_id, label in (
        ("planet:stat:stability", "Stabilità"),
        ("planet:stat:pops", "Popolazione"),
        ("planet:stat:crime", "Criminalità"),
        ("planet:stat:housing", "Abitazioni"),
        ("planet:stat:amenities", "Servizi"),
        ("planet:stat:unemployed", "Disoccupati"),
    ):
        it = next((i for i in view.items if i.item_id == item_id and i.value), None)
        if it is not None:
            stats.append(f"{label} {it.value}")
    if stats:
        parts.append(", ".join(stats) + ".")
    prod = next((i.value for i in view.items if i.item_id == "planet:stat:production" and i.value), "")
    if prod:
        parts.append(f"Produzione: {prod}.")
    deficit = next((i.value for i in view.items if i.item_id == "planet:stat:deficit" and i.value), "")
    if deficit:
        parts.append(f"Deficit: {deficit}.")
    return " ".join(parts)
