"""Virtualized NVDA-first view builder for Stellaris planet_view (planet_view.gui)."""

from __future__ import annotations

import re

from ..i18n import is_english, tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from ..widget_labels import resolve_widget_label
from .generic_view_builder import clip_kwargs
from .models import VirtualItem, VirtualItemKind, VirtualView

_WS_RE = re.compile(r"\s+")
_GRID_ROW_RE = re.compile(r"/(main_districts_grid_box|districts_grid_box)/row_(\d+)/", re.IGNORECASE)
_BLDG_ROW_RE = re.compile(r"/(buildings_grid_box|zone_buildings_grid_box|buildings_grid|blockers_grid)/row_(\d+)/", re.IGNORECASE)
_ZONE_BLDG_RE = re.compile(
    r"/(main_districts_grid_box|districts_grid_box)/row_(\d+)/(zones_grid_box/row_\d+|zone)/buildings_box/row_(\d+)/",
    re.IGNORECASE,
)
_ZONE_INFO_RE = re.compile(
    r"/(main_districts_grid_box|districts_grid_box)/row_(\d+)/(zones_grid_box/row_\d+|zone)/([^/]+)$",
    re.IGNORECASE,
)
_TRAILING_DOT_ZERO_RE = re.compile(r"\.0$")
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

_RESOURCE_NAMES_EN: dict[str, str] = {
    "energy": "Energy Credits",
    "minerals": "Minerals",
    "food": "Food",
    "consumer_goods": "Consumer Goods",
    "alloys": "Alloys",
    "trade": "Trade",
    "influence": "Influence",
    "unity": "Unity",
    "physics_research": "Physics",
    "society_research": "Society",
    "engineering_research": "Engineering",
    "minor_artifacts": "Minor Artifacts",
    "volatile_motes": "Volatile Motes",
    "exotic_gases": "Exotic Gases",
    "rare_crystals": "Rare Crystals",
    "sr_living_metal": "Living Metal",
    "sr_zro": "Zro",
    "sr_dark_matter": "Dark Matter",
    "nanites": "Nanites",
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

_SIDEBAR_TITLES_EN: tuple[tuple[str, str], ...] = (
    ("decisions_window", "Planet Decisions"),
    ("district_details_window", "District Details"),
    ("construction_window", "Build Building"),
    ("district_construction_window", "Build District"),
    ("zone_construction_window", "Build Specialized District"),
    ("designation_selection_window", "Colony Designation"),
    ("terraform_window", "Terraforming"),
    ("automation_settings_window", "Colony Automation"),
    ("job_summary_window", "Job Summary"),
)


def _resource_names() -> dict[str, str]:
    return _RESOURCE_NAMES_EN if is_english() else _RESOURCE_NAMES_IT


def _sidebar_titles() -> tuple[tuple[str, str], ...]:
    return _SIDEBAR_TITLES_EN if is_english() else _SIDEBAR_TITLES_IT


def _clean(value: str) -> str:
    txt = (value or "").replace("\xa0", " ").strip()
    txt = re.sub(r"\bjob_[a-z_]+(?:\|\d+)?\b\s*", "", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\bmod_planet_max_districts_add\|\d+\s*", tr("Distretti massimi ", "Max districts "), txt, flags=re.IGNORECASE)
    txt = re.sub(r"\bresource_time\s*", tr("Tempo: ", "Time: "), txt, flags=re.IGNORECASE)
    txt = re.sub(r"\bblocker\s+(?=[A-ZÀ-ÖØ-Ý])", tr("Ostacolo: ", "Blocker: "), txt)
    txt = re.sub(r"\b(?:planetsize|districtadd)\b\s*", "", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\bpop\s+(?=[A-ZÀ-ÖØ-Ý])", "", txt)
    for key, label in _resource_names().items():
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
    panel_title = tr("Pannello Laterale Pianeta", "Planet Side Panel")
    for key, title in _sidebar_titles():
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
            dname = _clean(name_node.text) if name_node else tr(f"Decisione {ridx + 1}", f"Decision {ridx + 1}")
            parts = [dname]
            if cost_txt:
                parts.append(tr(f"costo {cost_txt}", f"cost {cost_txt}"))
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
                    section=tr("Decisioni", "Decisions"),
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
                label=tr("Chiudi pannello laterale", "Close side panel"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=bool(close_btn.focused),
                section=tr("Azioni", "Actions"),
                target_point=close_btn.rect.client_center if close_btn.rect is not None else None,
                raw_path=close_btn.container_path,
            )
        )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    cnt_txt = tr(f"{len(items)} voci", f"{len(items)} entries")
    sub = f"{planet_name}, {cnt_txt}" if planet_name else cnt_txt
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
    sec_dist = tr("Distretti ed Edifici", "Districts and Buildings")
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
                section=sec_dist,
                target_point=None,
            )
        )
        if build_btn is not None:
            items.append(
                VirtualItem(
                    item_id=f"planet:build_district:{slug}",
                    label=tr(f"Costruisci {label}", f"Build {label}"),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(build_btn.enabled and build_btn.rect and build_btn.rect.client_center),
                    checked=None,
                    focused=bool(build_btn.focused),
                    section=sec_dist,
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
        return VirtualView("planet_view", tr("Scheda Pianeta", "Planet View"), "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    planet_name = _find_text(vis, "planet_name")
    display_name = planet_name or tr("Pianeta", "Planet")

    if any("/side_bar_window/" in w.container_path.lower() for w in vis):
        return _build_sidebar_subview(vis, planet_name)

    items: list[VirtualItem] = []

    sec_tabs = tr("Schede Pianeta", "Planet Tabs")
    sec_status = tr("Stato Pianeta", "Planet Status")
    sec_dist = tr("Distretti ed Edifici", "Districts and Buildings")
    sec_queue = tr("Coda di Costruzione", "Build Queue")
    sec_tab_content = tr("Contenuto Scheda", "Tab Content")
    sec_actions = tr("Azioni Pianeta", "Planet Actions")

    # 1. Planet tabs (activated via native Z/X/C/V/B shortcuts in controller)
    for tab_key, names, fallback in (
        ("summary", ("summary_tab", "summary_tab_active"), tr("Infrastrutture", "Summary")),
        ("management", ("management_tab", "management_tab_active"), tr("Gestione", "Management")),
        ("population", ("population_tab", "population_tab_active"), tr("Economia", "Economy")),
        ("armies", ("armies_tab", "armies_tab_active"), tr("Armate", "Armies")),
        ("corporate", ("corporate_tab", "corporate_tab_active"), tr("Filiali", "Corporate")),
    ):
        btn = next((w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() in names), None)
        if btn is not None:
            is_active = btn.name.lower().endswith("_active")
            lbl = _clean(btn.text) or fallback
            items.append(
                VirtualItem(
                    item_id=f"planet:tab:{tab_key}",
                    label=tr(f"{lbl}, attiva", f"{lbl}, active") if is_active else lbl,
                    value="",
                    kind=VirtualItemKind.TAB,
                    enabled=bool(btn.enabled),
                    checked=is_active,
                    focused=bool(btn.focused or is_active),
                    section=sec_tabs,
                    target_point=btn.rect.client_center if btn.rect is not None else None,
                    raw_path=btn.container_path,
                )
            )

    # 2. Planet status
    colony_type = _find_text(vis, "colony_type_text")
    gov_name = _find_text(vis, "name_without_title_text", "/governor_window/")
    planet_class = _find_text(vis, "management_planet_class_text")
    hab = _find_text(vis, "management_habitability")
    size = _find_text(vis, "planet_size")
    col_date = _find_text(vis, "colonization_date")
    desig = _find_text(vis, "designation_name")
    size_clean = (
        re.sub(
            r"^(?:(?:dimensioni|size)\s*:?\s*|(?:dimensione\s+pianeta|planet\s+size)\s*:?\s*)+",
            "",
            size,
            flags=re.IGNORECASE,
        ).strip()
        if size
        else ""
    )
    id_parts = [p for p in (colony_type, planet_class, hab, tr(f"Dimensioni {size_clean}", f"Size {size_clean}") if size_clean else "", col_date) if p]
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
                section=sec_status,
                target_point=None,
            )
        )
    if gov_name:
        items.append(
            VirtualItem(
                item_id="planet:stat:governor",
                label=tr("Governatore", "Governor"),
                value=gov_name,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_status,
                target_point=None,
            )
        )
    for item_id, label, widget_name in (
        ("planet:stat:stability", tr("Stabilità", "Stability"), "planet_stability_amount"),
        ("planet:stat:pops", tr("Popolazione", "Pops"), "planet_pops_amount"),
        ("planet:stat:crime", tr("Criminalità", "Crime"), "planet_crime_amount"),
        ("planet:stat:housing", tr("Abitazioni", "Housing"), "planet_housing_amount"),
        ("planet:stat:amenities", tr("Servizi", "Amenities"), "planet_amenities_amount"),
        ("planet:stat:jobs", tr("Lavori disponibili", "Available jobs"), "planet_jobs_amount"),
        ("planet:stat:unemployed", tr("Disoccupati", "Unemployed"), "planet_unemployed_amount"),
    ):
        val = _find_text(vis, widget_name)
        if val:
            if widget_name == "planet_housing_amount":
                val = _TRAILING_DOT_ZERO_RE.sub("", val)
            items.append(
                VirtualItem(
                    item_id=item_id,
                    label=label,
                    value=val,
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec_status,
                    target_point=None,
                )
            )
    if desig:
        items.append(
            VirtualItem(
                item_id="planet:stat:designation",
                label=tr("Designazione", "Designation"),
                value=desig,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_status,
                target_point=None,
            )
        )
    prod = _find_text(vis, "planetary_production_output_amount")
    if prod:
        items.append(
            VirtualItem(
                item_id="planet:stat:production",
                label=tr("Produzione coloniale", "Colony output"),
                value=prod,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_status,
                target_point=None,
            )
        )
    deficit = _find_text(vis, "planetary_consumption_output_amount")
    if deficit:
        items.append(
            VirtualItem(
                item_id="planet:stat:deficit",
                label=tr("Deficit coloniale", "Colony deficit"),
                value=deficit,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_status,
                target_point=None,
            )
        )

    is_uncolonizable = any("/uncolonizable_planet_window/" in w.container_path.lower() for w in vis) and not any(
        "/colonizable_planet_window/" in w.container_path.lower() for w in vis
    )
    if is_uncolonizable:
        pr_title = _find_text(vis, "planetary_resources_title", "/uncolonizable_planet_window/") or tr("Risorse planetarie", "Planetary resources")
        pr_amt = _find_text(vis, "planetary_resources_amount", "/uncolonizable_planet_window/")
        if pr_amt:
            items.append(
                VirtualItem(
                    item_id="planet:stat:planetary_resources",
                    label=pr_title,
                    value=pr_amt,
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec_status,
                    target_point=None,
                )
            )
        pdesc = _find_text(vis, "planet_desc", "/uncolonizable_planet_window/")
        if pdesc:
            items.append(
                VirtualItem(
                    item_id="planet:stat:desc",
                    label=tr("Descrizione", "Description"),
                    value=pdesc,
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec_status,
                    target_point=None,
                )
            )

    # 3. Districts and buildings (summary tab)
    items.extend(_build_district_items(vis))
    # 4.6.2 zone titles, zone info buttons, and multi-zone buildings_box slots
    zone_titles: dict[tuple[str, int, str], str] = {}
    zone_info_btns: dict[tuple[str, int, str], RawWidgetNode] = {}
    zone_bldg_groups: dict[tuple[str, int, str, int], list[RawWidgetNode]] = {}
    for w in vis:
        zm = _ZONE_BLDG_RE.search(w.container_path)
        if zm:
            zkey = (zm.group(1).lower(), int(zm.group(2)), zm.group(3).lower(), int(zm.group(4)))
            zone_bldg_groups.setdefault(zkey, []).append(w)
            continue
        zim = _ZONE_INFO_RE.search(w.container_path)
        if zim:
            zk = (zim.group(1).lower(), int(zim.group(2)), zim.group(3).lower())
            wn = zim.group(4).lower()
            if w.kind == WidgetKind.TEXT and wn in ("zone_title", "zone_unavailable") and _clean(w.text):
                if zk not in zone_titles or wn == "zone_title":
                    zone_titles[zk] = _clean(w.text)
            elif w.kind == WidgetKind.BUTTON and wn == "zone_info_button":
                zone_info_btns[zk] = w

    zones_seen: set[tuple[str, int, str]] = set()
    for zk in sorted(set(zone_titles) | set(zone_info_btns) | {(k[0], k[1], k[2]) for k in zone_bldg_groups}):
        zlabel = zone_titles.get(zk, "")
        zbtn = zone_info_btns.get(zk)
        if zk not in zones_seen and (zlabel or zbtn is not None):
            zones_seen.add(zk)
            if zbtn is not None and zbtn.rect and zbtn.rect.client_center:
                items.append(
                    VirtualItem(
                        item_id=f"planet:zone:{zk[0]}:{zk[1]}:{_slug(zk[2])}",
                        label=zlabel or _clean(zbtn.text) or tr("Zona distretto", "District zone"),
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=bool(zbtn.enabled),
                        checked=None,
                        focused=bool(zbtn.focused),
                        section=sec_dist,
                        target_point=zbtn.rect.client_center,
                        raw_path=zbtn.container_path,
                        **clip_kwargs(zbtn),
                    )
                )
            elif zlabel:
                items.append(
                    VirtualItem(
                        item_id=f"planet:zone_txt:{zk[0]}:{zk[1]}:{_slug(zk[2])}",
                        label=tr(f"Zona: {zlabel}", f"Zone: {zlabel}"),
                        value="",
                        kind=VirtualItemKind.TEXT,
                        enabled=True,
                        checked=None,
                        focused=False,
                        section=sec_dist,
                        target_point=None,
                    )
                )
        for zbkey in sorted(k for k in zone_bldg_groups if (k[0], k[1], k[2]) == zk):
            snodes = zone_bldg_groups[zbkey]
            slot_idx = zbkey[3]
            open_btn = next((w for w in snodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "open_building_button"), None)
            upg_btn = next((w for w in snodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "upgrade_building"), None)
            ic_node = next((w for w in snodes if w.kind == WidgetKind.ICON and w.name.lower() == "building_icon"), None)
            ruined = any(w.kind == WidgetKind.ICON and w.name.lower() == "ruined_building_icon" and w.visible for w in snodes)
            disabled_ic = any(w.kind == WidgetKind.ICON and w.name.lower() == "disabled_building" and w.visible for w in snodes)
            b_name_raw = _clean(ic_node.text) if (ic_node is not None and ic_node.text.strip()) else ""
            b_name = b_name_raw or tr("Slot edificio vuoto", "Empty building slot")
            state_tags: list[str] = []
            if ruined:
                state_tags.append(tr("rovinato", "ruined"))
            if disabled_ic:
                state_tags.append(tr("disattivato", "disabled"))
            prefix_z = f"{zlabel}: " if zlabel else ""
            slot_lbl = f"{prefix_z}{b_name} ({slot_idx + 1})"
            if state_tags:
                slot_lbl += f", {', '.join(state_tags)}"
            if open_btn is not None and open_btn.rect and open_btn.rect.client_center:
                items.append(
                    VirtualItem(
                        item_id=f"planet:bldg_slot:{zbkey[0]}:{zbkey[1]}:{_slug(zbkey[2])}:{slot_idx}",
                        label=slot_lbl,
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=bool(open_btn.enabled),
                        checked=None,
                        focused=bool(open_btn.focused),
                        section=sec_dist,
                        target_point=open_btn.rect.client_center,
                        raw_path=open_btn.container_path,
                        **clip_kwargs(open_btn),
                    )
                )
            elif b_name:
                items.append(
                    VirtualItem(
                        item_id=f"planet:bldg_slot_txt:{zbkey[0]}:{zbkey[1]}:{_slug(zbkey[2])}:{slot_idx}",
                        label=slot_lbl,
                        value="",
                        kind=VirtualItemKind.TEXT,
                        enabled=True,
                        checked=None,
                        focused=False,
                        section=sec_dist,
                        target_point=None,
                    )
                )
            if upg_btn is not None and upg_btn.rect and upg_btn.rect.client_center and upg_btn.enabled and b_name_raw:
                items.append(
                    VirtualItem(
                        item_id=f"planet:bldg_upg:{zbkey[0]}:{zbkey[1]}:{_slug(zbkey[2])}:{slot_idx}",
                        label=tr(f"Aggiorna {b_name}", f"Upgrade {b_name}"),
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=True,
                        checked=None,
                        focused=bool(upg_btn.focused),
                        section=sec_dist,
                        target_point=upg_btn.rect.client_center,
                        raw_path=upg_btn.container_path,
                        **clip_kwargs(upg_btn),
                    )
                )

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
            b_lbl = tr(f"Ostacolo: {bname}", f"Blocker: {bname}") if is_blocker else tr(f"Edificio: {bname}", f"Building: {bname}")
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
                        section=sec_dist,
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
                        section=sec_dist,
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
                    section=sec_dist,
                    target_point=b_btn.rect.client_center if b_btn.rect else None,
                    raw_path=b_btn.container_path,
                    **clip_kwargs(b_btn),
                )
            )

    # 4. Build queue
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
                        value=tr("Clic destro o Invio per gestire", "Right-click or Enter to manage"),
                        kind=VirtualItemKind.BUTTON,
                        enabled=bool(row_btn.enabled),
                        checked=None,
                        focused=bool(row_btn.focused),
                        section=sec_queue,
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
                        section=sec_queue,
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
                        section=sec_queue,
                        target_point=qbtn.rect.client_center,
                        raw_path=qbtn.container_path,
                        **clip_kwargs(qbtn),
                    )
                )

    # 5. Other visible tabs (Management / Population / Armies / Corporate)
    army_chk_labels: dict[str, str] = {}
    paired_army_txts: set[str] = set()
    deploy_txt = _find_text(vis, "deploy_in_orbit_text", "/armies_window/")
    builder_txt = _find_text(vis, "include_in_army_builder_text", "/armies_window/")
    has_deploy_chk = any(w.kind == WidgetKind.CHECKBOX and w.name.lower() == "deploy_in_orbit_checkbox" and "/armies_window/" in w.container_path.lower() for w in vis)
    has_builder_chk = any(w.kind == WidgetKind.CHECKBOX and w.name.lower() == "army_builder_checkbox" and "/armies_window/" in w.container_path.lower() for w in vis)
    army_chk_labels["deploy_in_orbit_checkbox"] = deploy_txt or tr("Schiera in orbita", "Deploy in orbit")
    army_chk_labels["army_builder_checkbox"] = builder_txt or tr("Includi nel costruttore armate", "Include in army builder")
    if deploy_txt and has_deploy_chk:
        paired_army_txts.add("deploy_in_orbit_text")
    if builder_txt and has_builder_chk:
        paired_army_txts.add("include_in_army_builder_text")

    for idx_t, w in enumerate(vis):
        path_low = w.container_path.lower()
        if not any(t in path_low for t in ("/management_window/", "/population_window/", "/armies_window/", "/corporate_window/")):
            continue
        if w.kind == WidgetKind.TEXT and "/armies_window/" in path_low and w.name.lower() in paired_army_txts:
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
                    section=sec_tab_content,
                    target_point=w.rect.client_center,
                    raw_path=w.container_path,
                    **clip_kwargs(w),
                )
            )
        elif w.kind == WidgetKind.CHECKBOX and w.rect and w.rect.client_center:
            lbl = _clean(w.text) or army_chk_labels.get(w.name.lower(), "") or resolve_widget_label(w, fallback_index=idx_t + 1)
            items.append(
                VirtualItem(
                    item_id=f"planet:tabchk:{_slug(w.name)}:{w.address & 0xFFFF:x}",
                    label=lbl,
                    value="",
                    kind=VirtualItemKind.CHECKBOX,
                    enabled=bool(w.enabled),
                    checked=w.checked,
                    focused=bool(w.focused),
                    section=sec_tab_content,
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
                    section=sec_tab_content,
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
                    section=sec_tab_content,
                    target_point=None,
                    raw_path=w.container_path,
                    **clip_kwargs(w),
                )
            )

    # 6. Quick planet actions
    for act_name, act_lbl in (
        ("colony_rename_button", tr("Rinomina colonia", "Rename colony")),
        ("move_capital", tr("Sposta capitale", "Move capital")),
        ("open_orbital_ring", tr("Apri anello orbitale", "Open orbital ring")),
        ("go_to_observation_post", tr("Apri stazione di osservazione", "Open observation post")),
        ("colonize_button", tr("Colonizza", "Colonize")),
    ):
        if is_uncolonizable and act_name == "colony_rename_button":
            continue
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
                        section=sec_actions,
                        target_point=abtn.rect.client_center,
                        raw_path=abtn.container_path,
                    )
                )

    for item_id, wname, tok, label in (
        ("planet:action:decisions", "decisions_button", "/planet_summary/", tr("Decisioni", "Decisions")),
        ("planet:action:terraform", "terraform_button", "/planet_summary/", tr("Terraforma", "Terraform")),
        ("planet:action:automation", "automated_development_button", "/designation_button_container/", tr("Automazione Colonia", "Colony Automation")),
        ("planet:action:prev_planet", "previous_planet", "/header_actions/", tr("Pianeta Precedente", "Previous Planet")),
        ("planet:action:next_planet", "next_planet", "/header_actions/", tr("Pianeta Successivo", "Next Planet")),
        ("planet:action:zoom", "zoom_to_planet_button", "/header_actions/", tr("Centra Pianeta", "Focus Planet")),
        ("planet:action:close", "close", "/header_actions/", tr("Chiudi Pianeta", "Close Planet")),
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
                    section=sec_actions,
                    target_point=btn.rect.client_center if btn.rect is not None else None,
                    raw_path=btn.container_path,
                )
            )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    sub = colony_type or planet_class or tr("Colonia", "Colony")
    title = tr(f"Pianeta {planet_name}", f"Planet {planet_name}") if planet_name else tr("Scheda Pianeta", "Planet View")
    return VirtualView(
        view_id="planet_view",
        title=title,
        subtitle=sub,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def format_planet_summary(view: VirtualView) -> str:
    """Format concise bilingual summary of the active planet or sidebar subpanel (Numpad /)."""
    if (
        view.title not in ("Scheda Pianeta", "Planet View")
        and not view.title.startswith(("Pianeta ", "Planet "))
    ):
        return f"{view.title}, {view.subtitle}."
    parts = [f"{view.title}, {view.subtitle}."] if view.subtitle else [f"{view.title}."]
    stats = []
    for item_id, label in (
        ("planet:stat:stability", tr("Stabilità", "Stability")),
        ("planet:stat:pops", tr("Popolazione", "Pops")),
        ("planet:stat:crime", tr("Criminalità", "Crime")),
        ("planet:stat:housing", tr("Abitazioni", "Housing")),
        ("planet:stat:amenities", tr("Servizi", "Amenities")),
        ("planet:stat:unemployed", tr("Disoccupati", "Unemployed")),
    ):
        it = next((i for i in view.items if i.item_id == item_id and i.value), None)
        if it is not None:
            stats.append(f"{label} {it.value}")
    if stats:
        parts.append(", ".join(stats) + ".")
    prod = next((i.value for i in view.items if i.item_id == "planet:stat:production" and i.value), "")
    if prod:
        parts.append(tr(f"Produzione: {prod}.", f"Output: {prod}."))
    deficit = next((i.value for i in view.items if i.item_id == "planet:stat:deficit" and i.value), "")
    if deficit:
        parts.append(tr(f"Deficit: {deficit}.", f"Deficit: {deficit}."))
    return " ".join(parts)
