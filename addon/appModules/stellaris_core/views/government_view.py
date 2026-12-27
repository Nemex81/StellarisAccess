"""Virtualized NVDA-first views for Empire Launcher, Government, Council, Edicts, Factions, and Situation Log."""

from __future__ import annotations

import re

from ..i18n import is_english, tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .generic_view_builder import build_structured_items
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


def _add_tabs(items: list[VirtualItem], vis: list[RawWidgetNode], specs: tuple[tuple[str, tuple[str, ...], str], ...], section: str) -> None:
    for iid, names, fb_lbl in specs:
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
                    section=section,
                    target_point=btn.rect.client_center if btn.rect else None,
                    raw_path=btn.container_path,
                )
            )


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
    built = build_structured_items(
        vis,
        prefix=prefix,
        exclude_names=exclude_names,
        section_edit="Campi di Testo",
        section_ctrl=section_btn,
        section_rows=section_btn,
        section_text=section_text,
        assign_generic_close=False,
        max_items=max_items,
    )
    items.extend(built)


def _add_close(items: list[VirtualItem], vis: list[RawWidgetNode], close_id: str, label: str, names: tuple[str, ...]) -> None:
    btn = _find_btn(vis, names)
    if btn is not None and btn.rect and btn.rect.client_center:
        items.append(
            VirtualItem(
                item_id=close_id,
                label=label,
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(btn.enabled),
                checked=None,
                focused=False,
                section="Azioni",
                target_point=btn.rect.client_center,
                raw_path=btn.container_path,
            )
        )


def build_empire_launcher_view() -> VirtualView:
    """Build the Alt+U quick launcher covering all 12 left-sidebar panels."""
    items = [
        VirtualItem(
            item_id=f"empire:open:{key}",
            label=label,
            value=desc,
            kind=VirtualItemKind.BUTTON,
            enabled=True,
            checked=None,
            focused=False,
            section="Impero e Diplomazia",
            target_point=None,
        )
        for key, label, desc, _path, _fy in EMPIRE_MENU_ENTRIES
    ]
    items.append(
        VirtualItem(
            item_id="empire:close",
            label="Chiudi Menu Impero",
            value="Torna alla schermata precedente.",
            kind=VirtualItemKind.BUTTON,
            enabled=True,
            checked=None,
            focused=False,
            section="Impero e Diplomazia",
            target_point=None,
        )
    )
    return VirtualView(
        view_id="empire:menu",
        title="Menu Impero e Diplomazia",
        subtitle=f"{len(EMPIRE_MENU_ENTRIES)} pannelli disponibili, Invio apre, Escape chiude",
        sections=("Impero e Diplomazia",),
        items=tuple(items),
        escape_closes=True,
    )


def _build_gov_family_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None,
    *,
    view_id: str,
    title: str,
    tab_specs: tuple[tuple[str, tuple[str, ...], str], ...],
    side_close_names: tuple[str, ...] = (),
    main_section: str = "Informazioni e Voci",
    action_section: str = "Controlli",
) -> VirtualView:
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView(view_id, title, "", (), (), escape_closes=True)
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    if side_close_names:
        sc_btn = _find_btn(vis, side_close_names)
        if sc_btn is not None and sc_btn.rect and sc_btn.rect.client_center:
            items.append(
                VirtualItem(
                    item_id="gov:side:close",
                    label="Chiudi pannello agenda o sblocco",
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(sc_btn.enabled),
                    checked=None,
                    focused=False,
                    section="Pannello Secondario",
                    target_point=sc_btn.rect.client_center,
                    raw_path=sc_btn.container_path,
                )
            )

    _add_tabs(items, vis, tab_specs, "Schede")
    exclude = {"close", "close_button", "close_agenda_button", "close_council_unlock_button"}
    for _iid, names, _lbl in tab_specs:
        exclude.update(n.lower() for n in names)
    _add_text_and_buttons(
        items,
        vis,
        prefix="gov",
        exclude_names=exclude,
        section_text=main_section,
        section_btn=action_section,
    )
    _add_close(items, vis, "gov:action:close", f"Chiudi {title}", ("close", "close_button"))

    subtitle = ""
    first_txt = next((i.label for i in items if i.kind == VirtualItemKind.TEXT and i.label), "")
    if first_txt:
        subtitle = first_txt[:80]
    return VirtualView(
        view_id=view_id,
        title=title,
        subtitle=subtitle,
        sections=_dedup_sections(items),
        items=tuple(items),
        escape_closes=True,
    )


_COUNCIL_TABS = (
    ("gov:tab:council", ("tab_council",), "Consiglio"),
    ("gov:tab:edicts", ("tab_edicts_and_policies", "tab_edicts_policies"), "Editti e Politiche"),
    ("gov:tab:factions", ("tab_factions",), "Fazioni"),
    ("gov:tab:ideologies", ("tab_ideologies",), "Ideologie"),
)
_GOVERNMENT_TABS = (
    ("gov:tab:overview", ("tab_government", "tab_government_active"), "Governo"),
    ("gov:tab:budget", ("tab_budget", "tab_budget_active"), "Bilancio"),
    ("gov:tab:demographics", ("tab_demographics", "tab_demographics_active"), "Demografia"),
    ("gov:tab:advisor", ("tab_advisor", "tab_advisor_active"), "Consigliere"),
)
_SITLOG_TABS = (
    ("gov:tab:log", ("tab_log", "tab_log_active"), "Situazioni"),
    ("gov:tab:anomalies", ("tab_anomalies", "tab_anomalies_active"), "Anomalie"),
    ("gov:tab:focus", ("tab_focus", "tab_focus_active"), "Obiettivi"),
    ("gov:tab:victories", ("tab_victories", "tab_victories_active"), "Vittorie"),
)


def build_council_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_gov_family_view(
        snapshot,
        window,
        view_id="council_view",
        title="Consiglio di Governo",
        tab_specs=_COUNCIL_TABS,
        side_close_names=("close_agenda_button", "close_council_unlock_button"),
        main_section="Consiglio e Agende",
    )


def build_government_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_gov_family_view(
        snapshot,
        window,
        view_id="government_view",
        title="Governo dell'Impero",
        tab_specs=_GOVERNMENT_TABS,
        main_section="Governo e Bilancio",
    )


def build_edicts_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_gov_family_view(
        snapshot,
        window,
        view_id="edicts_view",
        title="Editti e Politiche",
        tab_specs=_COUNCIL_TABS,
        main_section="Editti e Politiche",
    )


def build_factions_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_gov_family_view(
        snapshot,
        window,
        view_id="factions_view",
        title="Fazioni Politiche",
        tab_specs=_COUNCIL_TABS,
        main_section="Fazioni e Approvazione",
    )


def build_situation_log_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_gov_family_view(
        snapshot,
        window,
        view_id="situation_log",
        title="Rapporto Situazioni",
        tab_specs=_SITLOG_TABS,
        main_section="Situazioni e Progetti",
    )


def build_empire_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_gov_family_view(
        snapshot,
        window,
        view_id="empire_view",
        title="Colonie e Settori",
        tab_specs=(),
        main_section="Pianeti e Settori",
    )


def format_government_summary(view: VirtualView) -> str:
    """Return concise linear Italian readout for Numpad Divide on government views."""
    texts = [i.label for i in view.items if i.kind == VirtualItemKind.TEXT and i.label][:4]
    btns = sum(1 for i in view.items if i.kind == VirtualItemKind.BUTTON and i.item_id.startswith("gov:btn:"))
    head = f"{view.title}."
    if texts:
        head += " " + ", ".join(texts) + "."
    if btns:
        lbl = "1 comando disponibile" if btns == 1 else f"{btns} comandi disponibili"
        head += f" {lbl}."
    return head
