"""Virtualized NVDA-first views for Empire Launcher, Government, Council, Edicts, Factions, and Situation Log."""

from __future__ import annotations

import re

from ..i18n import is_english, tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .edicts_policies_view import build_edicts_policies_view
from .generic_view_builder import build_structured_items, enrich_generic_items_hints
from .models import VirtualItem, VirtualItemKind, VirtualView

_WS_RE = re.compile(r"\s+")
_ICON_RE = re.compile(r"(?:\|\d+\s+|\b(?:unity|influence|edict_fund|military_power|diplomacy_weight)\s*)", re.IGNORECASE)

EMPIRE_MENU_ENTRIES: tuple[tuple[str, str, str, str, int], ...] = (
    ("government", "Governo e Consiglio", "Apre consiglio, agende, editti, politiche e fazioni.", "maingui/sidebar/government_button", 140),
    ("traditions", "Gestione Società e Tradizioni", "Apre tradizioni, benefici di ascensione e crisi.", "maingui/sidebar/traditions_button", 180),
    ("leaders", "Leader", "Apre elenco leader, reclutamento e tratti.", "maingui/sidebar/leaders_button", 260),
    ("species", "Specie", "Apre diritti, modifiche e tratti delle specie.", "maingui/sidebar/species_button", 300),
    ("empire", "Colonie e Settori", "Apre pianeti, settori e riepilogo amministrativo.", "maingui/sidebar/empire_button", 340),
    ("contacts", "Contatti e Diplomazia", "Apre imperi conosciuti, diplomazia, spionaggio e accordi.", "maingui/sidebar/contacts_button", 460),
    ("situation_log", "Rapporto Situazioni", "Apre situazioni, anomalie, progetti speciali e vittorie.", "maingui/sidebar/situation_log_button", 100),
    ("claims", "Rivendicazioni", "Apre gestione rivendicazioni sui sistemi stellari.", "maingui/sidebar/claims_button", 540),
    ("discoveries", "Scoperte", "Apre archivio scoperte e fenditure astrali.", "maingui/sidebar/discoveries_button", 500),
    ("expansion_planner", "Pianificatore Espansione", "Apre filtri e lista pianeti abitabili.", "maingui/sidebar/expansion_planner_button", 380),
    ("fleet_manager", "Gestore Flotte", "Apre capacità navale, modelli nave e rinforzi.", "maingui/sidebar/fleet_manager_button", 420),
    ("market", "Mercato Interno", "Apre compravendita e scambi mensili automatici.", "maingui/sidebar/market_button", 580),
)


EMPIRE_MENU_ENTRIES_EN: tuple[tuple[str, str, str, str, int], ...] = (
    ("government", "Government and Council", "Opens council, agendas, edicts, policies, and factions.", "maingui/sidebar/government_button", 140),
    ("traditions", "Society and Traditions", "Opens traditions, ascension perks, and crisis paths.", "maingui/sidebar/traditions_button", 180),
    ("leaders", "Leaders", "Opens leader roster, recruitment, and traits.", "maingui/sidebar/leaders_button", 260),
    ("species", "Species", "Opens species rights, modification, and traits.", "maingui/sidebar/species_button", 300),
    ("empire", "Colonies and Sectors", "Opens planets, sectors, and administrative overview.", "maingui/sidebar/empire_button", 340),
    ("contacts", "Contacts and Diplomacy", "Opens known empires, diplomacy, espionage, and agreements.", "maingui/sidebar/contacts_button", 460),
    ("situation_log", "Situation Log", "Opens situations, anomalies, special projects, and victories.", "maingui/sidebar/situation_log_button", 100),
    ("claims", "Claims", "Opens star system claim management.", "maingui/sidebar/claims_button", 540),
    ("discoveries", "Discoveries", "Opens discoveries archive and astral rifts.", "maingui/sidebar/discoveries_button", 500),
    ("expansion_planner", "Expansion Planner", "Opens filters and habitable planets list.", "maingui/sidebar/expansion_planner_button", 380),
    ("fleet_manager", "Fleet Manager", "Opens naval capacity, ship templates, and reinforcements.", "maingui/sidebar/fleet_manager_button", 420),
    ("market", "Internal Market", "Opens trading and automatic monthly trades.", "maingui/sidebar/market_button", 580),
)


def get_empire_menu_entries() -> tuple[tuple[str, str, str, str, int], ...]:
    """Return localized Empire Menu entries according to active add-on language."""
    return EMPIRE_MENU_ENTRIES_EN if is_english() else EMPIRE_MENU_ENTRIES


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


def _add_tabs(
    items: list[VirtualItem],
    vis: list[RawWidgetNode],
    specs: tuple[tuple[str, tuple[str, ...], str], ...],
    section: str,
    *,
    active_tab_id: str | None = None,
) -> None:
    for iid, names, fb_lbl in specs:
        btn = _find_btn(vis, names)
        if btn is not None:
            is_act = (iid == active_tab_id) if active_tab_id is not None else btn.name.lower().endswith("_active")
            items.append(VirtualItem(item_id=iid, label=_clean(btn.text) or fb_lbl, value=tr("attiva", "active") if is_act else "", kind=VirtualItemKind.TAB, enabled=True, checked=is_act, focused=False, section=section, target_point=btn.rect.client_center if btn.rect else None, raw_path=btn.container_path, clipped=bool(btn.clipped)))


def _add_text_and_buttons(
    items: list[VirtualItem],
    vis: list[RawWidgetNode],
    *,
    prefix: str,
    exclude_names: set[str],
    section_text: str,
    section_btn: str,
    max_items: int = 240,
) -> None:
    items.extend(build_structured_items(vis, prefix=prefix, exclude_names=exclude_names, section_edit=tr("Campi di Testo", "Text Fields"), section_ctrl=section_btn, section_rows=section_btn, section_text=section_text, assign_generic_close=False, max_items=max_items))


def _add_close(items: list[VirtualItem], vis: list[RawWidgetNode], close_id: str, label: str, names: tuple[str, ...]) -> None:
    btn = _find_btn(vis, names)
    if btn is not None and btn.rect and btn.rect.client_center:
        items.append(VirtualItem(item_id=close_id, label=label, value="", kind=VirtualItemKind.BUTTON, enabled=bool(btn.enabled), checked=None, focused=False, section=tr("Azioni", "Actions"), target_point=btn.rect.client_center, raw_path=btn.container_path, clipped=bool(btn.clipped)))


def build_empire_launcher_view() -> VirtualView:
    """Build the Alt+U quick launcher covering all 12 left-sidebar panels."""
    entries = get_empire_menu_entries()
    sec = tr("Impero e Diplomazia", "Empire and Diplomacy")
    items = [VirtualItem(item_id=f"empire:open:{key}", label=label, value=desc, kind=VirtualItemKind.BUTTON, enabled=True, checked=None, focused=False, section=sec, target_point=None, hint=desc) for key, label, desc, _path, _fy in entries]
    items.append(VirtualItem(item_id="empire:close", label=tr("Chiudi Menu Impero", "Close Empire Menu"), value=tr("Torna alla schermata precedente.", "Returns to the previous screen."), kind=VirtualItemKind.BUTTON, enabled=True, checked=None, focused=False, section=sec, target_point=None, hint=tr("Chiude il Menu Impero (Escape).", "Closes the Empire Menu (Escape).")))
    from ..shortcut_flow import enrich_view_shortcuts_and_hints

    return enrich_view_shortcuts_and_hints(
        VirtualView(
            view_id="empire:menu",
            title=tr("Menu Impero e Diplomazia", "Empire and Diplomacy Menu"),
            subtitle=tr(f"{len(entries)} pannelli disponibili, Invio apre, Escape chiude", f"{len(entries)} panels available, Enter opens, Escape closes"),
            sections=(sec,),
            items=tuple(items),
            escape_closes=True,
        )
    )


def _build_gov_family_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None,
    *,
    view_id: str,
    title: str,
    tab_specs: tuple[tuple[str, tuple[str, ...], str], ...],
    side_close_names: tuple[str, ...] = (),
    main_section: str = "",
    action_section: str = "",
    active_tab_id: str | None = None,
) -> VirtualView:
    sec_main = main_section or tr("Informazioni e Voci", "Information and Items")
    sec_act = action_section or tr("Controlli", "Controls")
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView(view_id, title, "", (), (), escape_closes=True)
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    has_side = False
    if side_close_names:
        sc_btn = _find_btn(vis, side_close_names)
        if sc_btn is not None and sc_btn.rect and sc_btn.rect.client_center:
            has_side = True
            sc_parent = (sc_btn.container_path.rsplit("/", 1)[0].lower() + "/") if ("/" in sc_btn.container_path and sc_btn.container_path.count("/") >= 2) else ""
            if sc_parent:
                side_nodes = [w for w in vis if w.container_path.lower().startswith(sc_parent)]
                if side_nodes:
                    items.extend(build_structured_items(side_nodes, prefix="gov:side", exclude_names=set(side_close_names) | {"close", "close_button"}, section_edit=tr("Pannello Secondario", "Secondary Panel"), section_ctrl=tr("Pannello Secondario", "Secondary Panel"), section_rows=tr("Pannello Secondario", "Secondary Panel"), section_text=tr("Pannello Secondario", "Secondary Panel"), assign_generic_close=False, max_items=120))
                    side_addrs = {w.address for w in side_nodes}
                    vis = [w for w in vis if w.address not in side_addrs]
            items.append(VirtualItem(item_id="gov:side:close", label=tr("Chiudi pannello agenda o sblocco", "Close agenda or unlock panel"), value="", kind=VirtualItemKind.BUTTON, enabled=bool(sc_btn.enabled), checked=None, focused=False, section=tr("Pannello Secondario", "Secondary Panel"), target_point=sc_btn.rect.client_center, raw_path=sc_btn.container_path, clipped=bool(sc_btn.clipped)))

    _add_tabs(items, vis, tab_specs, tr("Schede", "Tabs"), active_tab_id=active_tab_id)
    exclude = {"close", "close_button", "close_agenda_button", "close_council_unlock_button"}
    for _iid, names, _lbl in tab_specs:
        exclude.update(n.lower() for n in names)
    _add_text_and_buttons(items, vis, prefix="gov", exclude_names=exclude, section_text=sec_main, section_btn=sec_act)
    _add_close(items, vis, "gov:action:close", tr(f"Chiudi {title}", f"Close {title}"), ("close", "close_button"))
    items = enrich_generic_items_hints(items)

    dd_sec_lbl = tr("Opzioni Menu a Tendina", "Dropdown Options")
    fk = f"{view_id}:side" if has_side else (f"{view_id}:dropdown" if any(i.section == dd_sec_lbl for i in items) else "")
    first_txt = next((i.label for i in items if i.kind == VirtualItemKind.TEXT and i.label), "")
    return VirtualView(view_id=view_id, title=title, subtitle=first_txt[:80] if first_txt else "", sections=_dedup_sections(items), items=tuple(items), escape_closes=True, focus_key=fk)


def _council_tabs() -> tuple[tuple[str, tuple[str, ...], str], ...]:
    return (
        ("gov:tab:council", ("tab_council", "tab_council_active"), tr("Consiglio", "Council")),
        ("gov:tab:edicts", ("tab_edicts_and_policies", "tab_edicts_policies", "tab_edicts_and_policies_active", "tab_edicts_policies_active"), tr("Editti e Politiche", "Edicts and Policies")),
        ("gov:tab:factions", ("tab_factions", "tab_factions_active"), tr("Fazioni", "Factions")),
        ("gov:tab:ideologies", ("tab_ideologies", "tab_ideologies_active"), tr("Ideologie", "Ideologies")),
    )


def _government_tabs() -> tuple[tuple[str, tuple[str, ...], str], ...]:
    return (
        ("gov:tab:overview", ("tab_government", "tab_government_active"), tr("Governo", "Government")),
        ("gov:tab:budget", ("tab_budget", "tab_budget_active"), tr("Bilancio", "Budget")),
        ("gov:tab:demographics", ("tab_demographics", "tab_demographics_active"), tr("Demografia", "Demographics")),
        ("gov:tab:advisor", ("tab_advisor", "tab_advisor_active"), tr("Consigliere", "Advisor")),
    )


def _sitlog_tabs() -> tuple[tuple[str, tuple[str, ...], str], ...]:
    return (
        ("gov:tab:log", ("tab_log", "tab_log_active"), tr("Situazioni", "Situations")),
        ("gov:tab:anomalies", ("tab_anomalies", "tab_anomalies_active"), tr("Anomalie", "Anomalies")),
        ("gov:tab:focus", ("tab_focus", "tab_focus_active"), tr("Obiettivi", "Goals")),
        ("gov:tab:victories", ("tab_victories", "tab_victories_active"), tr("Vittorie", "Victories")),
    )


def build_council_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    """Dedicated linear parser for council_view (role, counselor name, traits, agenda, edict fund)."""
    title = tr("Consiglio di Governo", "Government Council")
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("council_view", title, "", (), (), escape_closes=True)
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    sec_tabs = tr("Schede", "Tabs")
    sec_agenda = tr("Consiglio e Agende", "Council and Agendas")
    sec_councilors = tr("Consiglieri", "Councilors")
    sec_edicts = tr("Editti Attivi", "Active Edicts")
    sec_side = tr("Pannello Secondario", "Secondary Panel")

    sc_btn = _find_btn(vis, ("close_agenda_button", "close_council_unlock_button"))
    sc_parent = (
        sc_btn.container_path.rsplit("/", 1)[0].lower() + "/"
        if (sc_btn is not None and "/" in sc_btn.container_path and sc_btn.container_path.count("/") >= 2)
        else ""
    )
    _side_tokens = (
        "/choose_agenda_view/", "/choose_council_slot_view/",
        "/agenda_list_window/", "/agenda_list_box/",
        "/council_slots_container/", "/unlock_council_list_box/",
    )
    side_nodes = [
        w for w in vis
        if any(t in w.container_path.lower() for t in _side_tokens)
        or (sc_parent and w.container_path.lower().startswith(sc_parent))
    ]
    has_side = bool((sc_btn is not None and sc_btn.rect and sc_btn.rect.client_center) or side_nodes)
    if side_nodes:
        items.extend(
            build_structured_items(
                side_nodes,
                prefix="gov:side",
                exclude_names={"close_agenda_button", "close_council_unlock_button", "close", "close_button"},
                section_edit=sec_side,
                section_ctrl=sec_side,
                section_rows=sec_side,
                section_text=sec_side,
                assign_generic_close=False,
                max_items=120,
            )
        )
        side_addrs = {w.address for w in side_nodes}
        vis = [w for w in vis if w.address not in side_addrs]
    if sc_btn is not None and sc_btn.rect and sc_btn.rect.client_center:
        items.append(
            VirtualItem(
                item_id="gov:side:close",
                label=tr("Chiudi pannello agenda o sblocco", "Close agenda or unlock panel"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(sc_btn.enabled),
                checked=None,
                focused=False,
                section=sec_side,
                target_point=sc_btn.rect.client_center,
                raw_path=sc_btn.container_path,
                clipped=bool(sc_btn.clipped),
                hint=tr("Chiude il pannello agenda o sblocco seggio (Escape).", "Closes the agenda or council seat panel (Escape).") if (sc_btn.enabled and not sc_btn.clipped) else "",
            )
        )

    _add_tabs(items, vis, _council_tabs(), sec_tabs, active_tab_id="gov:tab:council")

    # First TEXT items: preserve government_name inside first 4 TEXT for format_government_summary compatibility
    gov_node = next((w for w in vis if w.kind == WidgetKind.TEXT and w.name.lower() == "government_name" and _clean(w.text)), None)
    gov_name = _clean(gov_node.text) if gov_node else ""
    if gov_name:
        items.append(
            VirtualItem(
                item_id="gov:council:name",
                label=gov_name,
                value="",
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_agenda,
                target_point=None,
                raw_path=gov_node.container_path if gov_node else "",
            )
        )

    # Sidebar ethics (from COverlappingElementsBox)
    ethics_vals = [
        _clean(w.text)
        for w in vis
        if w.kind == WidgetKind.TEXT and "/council_sidebar_small/ethics/" in w.container_path.lower() and _clean(w.text)
    ]
    if ethics_vals:
        items.append(
            VirtualItem(
                item_id="gov:council:ethics",
                label=tr("Etica", "Ethics"),
                value=", ".join(ethics_vals),
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_agenda,
                target_point=None,
            )
        )

    # Agenda container
    agenda_name = next((_clean(w.text) for w in vis if w.kind == WidgetKind.TEXT and w.name.lower() == "agenda_name" and _clean(w.text)), "")
    no_agenda_txt = next((_clean(w.text) for w in vis if w.kind == WidgetKind.TEXT and w.name.lower() == "no_agenda_selected_text" and _clean(w.text)), "")
    prog_txt = next(
        (
            _clean(w.text)
            for w in vis
            if w.kind == WidgetKind.ICON and w.name.lower() == "agenda_progress_bar" and _clean(w.text)
        ),
        "",
    )
    if agenda_name:
        ag_val = tr(f"avanzamento {prog_txt}", f"progress {prog_txt}") if prog_txt else ""
        items.append(
            VirtualItem(
                item_id="gov:council:agenda",
                label=tr(f"Agenda: {agenda_name}", f"Agenda: {agenda_name}"),
                value=ag_val,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_agenda,
                target_point=None,
            )
        )
    elif no_agenda_txt:
        items.append(
            VirtualItem(
                item_id="gov:council:agenda_none",
                label=no_agenda_txt,
                value="",
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_agenda,
                target_point=None,
            )
        )

    for btn_name, btn_id, btn_lbl in (
        ("activate_council_agenda_button", "gov:btn:agenda_activate", tr("Attiva agenda del Consiglio", "Activate council agenda")),
        ("early_activate_council_agenda_button", "gov:btn:agenda_early", tr("Attiva agenda in anticipo", "Activate agenda early")),
        ("council_agenda_button", "gov:btn:agenda_open", tr("Seleziona agenda del Consiglio", "Select council agenda")),
        ("select_council_agenda_button", "gov:btn:agenda_select", tr("Scegli agenda del Consiglio", "Choose council agenda")),
    ):
        abtn = next((w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() == btn_name and w.rect and w.rect.client_center), None)
        if abtn is not None:
            items.append(
                VirtualItem(
                    item_id=btn_id,
                    label=_clean(abtn.text) or btn_lbl,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(abtn.enabled),
                    checked=None,
                    focused=bool(abtn.focused),
                    section=sec_agenda,
                    target_point=abtn.rect.client_center,
                    raw_path=abtn.container_path,
                )
            )

    # Active edicts & edict fund
    edict_fund = next((_clean(w.text) for w in vis if w.kind == WidgetKind.TEXT and w.name.lower() == "edict_fund" and _clean(w.text)), "")
    if edict_fund:
        items.append(
            VirtualItem(
                item_id="gov:council:edict_fund",
                label=tr("Fondo Editti", "Edict Fund"),
                value=edict_fund,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_edicts,
                target_point=None,
            )
        )
    no_edicts = next((_clean(w.text) for w in vis if w.kind == WidgetKind.TEXT and w.name.lower() == "no_edicts_active_text" and _clean(w.text)), "")
    if no_edicts:
        items.append(
            VirtualItem(
                item_id="gov:council:no_edicts",
                label=no_edicts,
                value="",
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_edicts,
                target_point=None,
            )
        )
    open_edicts_btn = _find_btn(vis, ("no_active_edicts_button",))
    if open_edicts_btn is not None and open_edicts_btn.rect and open_edicts_btn.rect.client_center:
        items.append(
            VirtualItem(
                item_id="gov:btn:open_edicts",
                label=_clean(open_edicts_btn.text) or tr("Apri gli Editti", "Open Edicts"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(open_edicts_btn.enabled),
                checked=None,
                focused=bool(open_edicts_btn.focused),
                section=sec_edicts,
                target_point=open_edicts_btn.rect.client_center,
                raw_path=open_edicts_btn.container_path,
            )
        )

    # Group councilors (ruler_container + council_positions_grid/row_N)
    c_row_re = re.compile(r"/council_positions_grid/row_(\d+)/", re.IGNORECASE)
    c_groups: dict[str, list[RawWidgetNode]] = {}
    for w in vis:
        pl = w.container_path.lower()
        if "/ruler_container/" in pl:
            c_groups.setdefault("ruler", []).append(w)
        else:
            rm = c_row_re.search(pl)
            if rm:
                c_groups.setdefault(f"row_{rm.group(1)}", []).append(w)

    ordered_keys = sorted(c_groups.keys(), key=lambda k: (0 if k == "ruler" else 1, int(k.split("_")[1]) if "_" in k else 0))
    for gkey in ordered_keys:
        gnodes = c_groups[gkey]
        role = next((_clean(w.text) for w in gnodes if w.kind == WidgetKind.TEXT and w.name.lower() == "councilor_title" and _clean(w.text)), "")
        cname_node = next(
            (
                w
                for w in gnodes
                if w.kind == WidgetKind.TEXT and w.name.lower() in ("name_with_title_text", "name_without_title_text") and _clean(w.text)
            ),
            None,
        )
        cname = _clean(cname_node.text) if cname_node else ""
        if role and cname and cname_node and cname_node.name.lower() == "name_with_title_text" and cname.lower().startswith(role.lower() + " "):
            cname = cname[len(role) :].strip()
        traits = [
            _clean(w.text)
            for w in gnodes
            if w.kind == WidgetKind.TEXT and "/traits_overlapping_box/" in w.container_path.lower() and _clean(w.text)
        ]
        if role or cname or traits:
            lbl = role or tr("Consigliere", "Councilor")
            val_parts = [p for p in (cname, tr(f"tratti: {', '.join(traits)}", f"traits: {', '.join(traits)}") if traits else "") if p]
            items.append(
                VirtualItem(
                    item_id=f"gov:councilor:{gkey}",
                    label=lbl,
                    value=", ".join(val_parts),
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec_councilors,
                    target_point=None,
                )
            )
        assign_btn = next((w for w in gnodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "assign_character_button" and w.rect and w.rect.client_center), None)
        if assign_btn is not None:
            a_lbl = tr(f"Assegna consigliere ({role})", f"Assign councilor ({role})") if role else tr("Assegna consigliere", "Assign councilor")
            items.append(
                VirtualItem(
                    item_id=f"gov:btn:assign_{gkey}",
                    label=a_lbl,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(assign_btn.enabled),
                    checked=None,
                    focused=bool(assign_btn.focused),
                    section=sec_councilors,
                    target_point=assign_btn.rect.client_center,
                    raw_path=assign_btn.container_path,
                )
            )
        ren_btn = next(
            (
                w
                for w in gnodes
                if w.kind == WidgetKind.BUTTON and w.name.lower() in ("rename_council_position", "rename_leader_title") and w.rect and w.rect.client_center
            ),
            None,
        )
        if ren_btn is not None:
            r_lbl = tr(f"Rinomina carica ({role})", f"Rename position ({role})") if role else (_clean(ren_btn.text) or tr("Rinomina carica", "Rename position"))
            items.append(
                VirtualItem(
                    item_id=f"gov:btn:rename_{gkey}",
                    label=r_lbl,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(ren_btn.enabled),
                    checked=None,
                    focused=bool(ren_btn.focused),
                    section=sec_councilors,
                    target_point=ren_btn.rect.client_center,
                    raw_path=ren_btn.container_path,
                )
            )

    _add_close(items, vis, "gov:action:close", tr(f"Chiudi {title}", f"Close {title}"), ("close", "close_button"))
    items = enrich_generic_items_hints(items)
    return VirtualView(
        view_id="council_view",
        title=title,
        subtitle=gov_name,
        sections=_dedup_sections(items),
        items=tuple(items),
        escape_closes=True,
        focus_key="council_view:side" if has_side else "council_view:main",
    )


def build_government_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_gov_family_view(snapshot, window, view_id="government_view", title=tr("Governo dell'Impero", "Empire Government"), tab_specs=_government_tabs(), main_section=tr("Governo e Bilancio", "Government and Budget"))


def build_edicts_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return build_edicts_policies_view(snapshot, window)


def build_factions_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_gov_family_view(snapshot, window, view_id="factions_view", title=tr("Fazioni Politiche", "Political Factions"), tab_specs=_council_tabs(), main_section=tr("Fazioni e Approvazione", "Factions and Approval"), active_tab_id="gov:tab:factions")


def build_situation_log_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_gov_family_view(snapshot, window, view_id="situation_log", title=tr("Rapporto Situazioni", "Situation Log"), tab_specs=_sitlog_tabs(), main_section=tr("Situazioni e Progetti", "Situations and Projects"))


def build_empire_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_gov_family_view(snapshot, window, view_id="empire_view", title=tr("Colonie e Settori", "Colonies and Sectors"), tab_specs=(), main_section=tr("Pianeti e Settori", "Planets and Sectors"))


def format_government_summary(view: VirtualView) -> str:
    """Return concise linear bilingual (IT/EN) readout for Numpad Divide on government views."""
    texts = [
        f"{i.label}: {i.value}" if i.value else i.label
        for i in view.items
        if i.kind == VirtualItemKind.TEXT and i.label
    ][:4]
    btns = sum(1 for i in view.items if i.kind == VirtualItemKind.BUTTON and i.item_id.startswith("gov:btn:"))
    head = f"{view.title}."
    if texts:
        head += " " + ", ".join(texts) + "."
    if btns:
        lbl = tr("1 comando disponibile", "1 command available") if btns == 1 else tr(f"{btns} comandi disponibili", f"{btns} commands available")
        head += f" {lbl}."
    return head
