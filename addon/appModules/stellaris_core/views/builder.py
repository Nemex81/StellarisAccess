"""Dispatcher mapping ProbeSnapshot active windows to virtual views."""

from __future__ import annotations

from ..models import ProbeSnapshot, ProviderStatus, WidgetKind, WindowSnapshot
from ..widget_labels import is_decorative_widget, resolve_widget_label
from .combat_view import build_combat_stats_view, build_combat_view
from .discoveries_view import build_discoveries_view
from .empire_creation_view import build_empire_creation_view, is_empire_creation_window
from .diplomacy_view import (
    build_agreement_view,
    build_contacts_view,
    build_diplomacy_view,
    build_espionage_operation_view,
    build_first_contact_view,
)
from .event_view import build_event_view
from .expansion_planner_view import build_colonize_planet_view, build_expansion_planner_view
from .federation_war_view import (
    build_claims_view,
    build_federation_view,
    build_galactic_community_view,
    build_war_goals_view,
    build_waroverview_view,
)
from .fleet_manager_view import build_fleet_manager_view
from .fleet_view import build_fleet_view
from .frontend_view import build_frontend_view
from .game_setup_view import build_game_setup_view
from .gotobox_view import build_gotobox_view
from .government_view import (
    build_council_view,
    build_edicts_view,
    build_empire_view,
    build_factions_view,
    build_government_view,
    build_situation_log_view,
)
from .ingame_hud_view import build_ingame_hud_view, build_start_screen_view
from .leaders_traditions_view import (
    build_ascension_perks_view,
    build_leaders_view,
    build_species_view,
    build_traditions_view,
)
from .loadgame_view import build_loadgame_view
from .market_view import build_market_view, build_monthly_trade_view
from .models import VirtualItem, VirtualItemKind, VirtualView
from .outliner_view import build_outliner_view
from .pause_menu_view import build_pause_menu_view
from .popup_dialog_view import build_popup_dialog_view
from .planet_view import build_planet_view
from .settings_view import build_settings_view
from .starbase_view import build_starbase_view
from .technology_view import build_technology_view

_WINDOW_TITLES_IT: dict[str, str] = {
    "planet_view": "Scheda Pianeta",
    "market_view": "Mercato Interno",
    "monthly_trade_view": "Scambio Mensile Automatico",
    "fleet_view": "Scheda Flotta",
    "fleet_action_view": "Menu Ordini Flotta",
    "context_orders": "Menu Ordini",
    "event_window": "Evento",
    "technology_view": "Ricerca Scientifica",
    "starbase_view": "Base Stellare e Cantiere",
    "fleet_manager_view": "Gestore Flotte",
    "expansion_planner_view": "Pianificatore Espansione",
    "colonize_planet_view": "Colonizzazione Pianeta",
    "combat_view": "Combattimento Spaziale",
    "combat_stats_view": "Rapporto Battaglia",
    "council_view": "Consiglio di Governo",
    "government_view": "Governo dell'Impero",
    "edicts_view": "Editti e Politiche",
    "factions_view": "Fazioni Politiche",
    "situation_log": "Rapporto Situazioni",
    "empire_view": "Colonie e Settori",
    "leaders_view": "Leader dell'Impero",
    "leader_pool_view": "Reclutamento Leader",
    "traditions_view": "Tradizioni e Ascensione",
    "ascension_perks_view": "Benefici di Ascensione",
    "species_view": "Specie",
    "galaxy_view": "Contatti e Imperi",
    "diplomacy_view": "Diplomazia e Spionaggio",
    "first_contact_view": "Primo Contatto",
    "espionage_operation_view": "Operazione di Spionaggio",
    "agreement_negotiation_view": "Negoziazione Accordo",
    "federation_view": "Federazione",
    "galactic_community_view": "Comunità Galattica",
    "waroverview": "Panoramica Guerra",
    "war_goals_view": "Obiettivi di Guerra",
    "claims_view": "Rivendicazioni",
    "customize_species_view": "Creazione Impero",
    "gamesetup_customization": "Creazione Impero",
    "popup_dialog": "Finestra di Conferma",
    "savegame_view": "Salva Partita",
    "discoveries_view": "Scoperte e Reliquie",
    "anomaly_view": "Anomalia",
    "archaeology_view": "Sito Archeologico",
    "leader_view": "Scheda Leader",
    "ship_view": "Scheda Nave",
    "ship_design_view": "Progetto Nave",
    "army_view": "Esercito",
    "megastructure_view": "Megastruttura",
    "megastructure_selection": "Selezione Megastruttura",
    "manual_resettlement_view": "Reinsediamento Manuale",
    "slave_pool_view": "Mercato Schiavi",
    "sector_edit_view": "Gestione Settore",
    "category_policies_view": "Politiche",
    "diplomatic_favors_view": "Favori Diplomatici",
    "envoy_selection_view": "Selezione Inviati",
    "astral_rift_view": "Fenditura Astrale",
    "synaptic_lathe_view": "Tornio Sinaptico",
    "cosmic_storm_visible_view": "Tempesta Cosmica",
    "alliance_view": "Alleanza",
    "proxy_war_view": "Guerra per Procura",
    "home_base_view": "Base Natale",
    "election_view": "Elezione",
    "democratic_election_view": "Elezione Democratica",
    "endscreen": "Fine Partita",
    "databank_window": "Banca Dati",
    "contract_selection_view": "Selezione Contratto",
    "contract_accept_view": "Conferma Contratto",
    "musicplayer": "Lettore Musicale",
    "advisor_window": "Consigliere",
    "tutorial_mission_window": "Missione Tutorial",
}


def _build_generic_view(win: WindowSnapshot) -> VirtualView:
    def _sort_pos(w) -> tuple[int, int]:
        if w.rect is not None and w.rect.client_center is not None:
            return (int(w.rect.client_center.y), int(w.rect.client_center.x))
        return (9999, 9999)

    vis = [w for w in win.widgets if w.visible and not w.covered and not is_decorative_widget(w)]
    edit_items: list[VirtualItem] = []
    ctrl_items: list[VirtualItem] = []
    info_items: list[VirtualItem] = []
    seen_texts: set[str] = set()
    btn_fallback_idx = 0
    close_assigned = False

    for idx, w in enumerate(sorted(vis, key=_sort_pos)):
        tp = w.rect.client_center if w.rect is not None else None
        if w.kind == WidgetKind.EDITBOX:
            label = resolve_widget_label(w, fallback_index=len(edit_items) + 1)
            edit_items.append(
                VirtualItem(
                    item_id=f"{win.name}:edit:{idx}:{w.name}",
                    label=label,
                    value=w.text.strip(),
                    kind=VirtualItemKind.EDITBOX,
                    enabled=w.enabled,
                    checked=None,
                    focused=w.focused,
                    section="Campi di Testo",
                    target_point=tp,
                    raw_path=w.container_path,
                    clipped=w.clipped,
                    scroll_container_point=w.scroll_container_point,
                    scroll_direction=w.scroll_direction,
                )
            )
        elif w.kind == WidgetKind.BUTTON:
            btn_fallback_idx += 1
            label = resolve_widget_label(w, fallback_index=btn_fallback_idx)
            name_low = w.name.strip().lower()
            lbl_low = label.lower()
            is_close = (
                not close_assigned
                and (
                    name_low in ("close", "close_button", "cancel", "cancel_button", "back", "back_button")
                    or lbl_low in ("chiudi", "annulla", "close", "cancel", "indietro", "back")
                )
            )
            if is_close:
                close_assigned = True
                item_id = "generic:action:close"
            else:
                item_id = f"{win.name}:btn:{idx}:{w.name}"
            ctrl_items.append(
                VirtualItem(
                    item_id=item_id,
                    label=label,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=w.enabled,
                    checked=w.checked,
                    focused=w.focused,
                    section="Controlli e Azioni",
                    target_point=tp,
                    raw_path=w.container_path,
                    clipped=w.clipped,
                    scroll_container_point=w.scroll_container_point,
                    scroll_direction=w.scroll_direction,
                )
            )
        elif w.kind == WidgetKind.CHECKBOX:
            label = resolve_widget_label(w, fallback_index=len(ctrl_items) + 1)
            ctrl_items.append(
                VirtualItem(
                    item_id=f"{win.name}:chk:{idx}:{w.name}",
                    label=label,
                    value="",
                    kind=VirtualItemKind.CHECKBOX,
                    enabled=w.enabled,
                    checked=w.checked,
                    focused=w.focused,
                    section="Controlli e Azioni",
                    target_point=tp,
                    raw_path=w.container_path,
                    clipped=w.clipped,
                    scroll_container_point=w.scroll_container_point,
                    scroll_direction=w.scroll_direction,
                )
            )
        elif w.kind == WidgetKind.SPINNER:
            label = resolve_widget_label(w, fallback_index=len(ctrl_items) + 1)
            ctrl_items.append(
                VirtualItem(
                    item_id=f"{win.name}:spin:{idx}:{w.name}",
                    label=label,
                    value=w.text.strip(),
                    kind=VirtualItemKind.SPIN_OPTION,
                    enabled=w.enabled,
                    checked=None,
                    focused=w.focused,
                    section="Controlli e Azioni",
                    target_point=tp,
                    raw_path=w.container_path,
                )
            )
        elif w.kind == WidgetKind.SCROLLBAR:
            label = resolve_widget_label(w, fallback_index=len(ctrl_items) + 1)
            ctrl_items.append(
                VirtualItem(
                    item_id=f"{win.name}:slider:{idx}:{w.name}",
                    label=label,
                    value=w.text.strip(),
                    kind=VirtualItemKind.SLIDER,
                    enabled=w.enabled,
                    checked=None,
                    focused=w.focused,
                    section="Controlli e Azioni",
                    target_point=tp,
                    raw_path=w.container_path,
                )
            )
        elif w.kind == WidgetKind.TEXT and w.text.strip():
            cleaned = w.text.strip()
            if cleaned in seen_texts:
                continue
            seen_texts.add(cleaned)
            info_items.append(
                VirtualItem(
                    item_id=f"{win.name}:txt:{idx}:{w.name}",
                    label=cleaned,
                    value="",
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section="Informazioni",
                    target_point=None,
                    raw_path=w.container_path,
                )
            )

    items = edit_items + ctrl_items + info_items
    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    raw_title = _WINDOW_TITLES_IT.get(win.name) or _WINDOW_TITLES_IT.get(win.source)
    if raw_title:
        title = raw_title
    else:
        cleaned_name = (win.name or win.template_name or "Finestra").replace("interface/", "").replace(".gui", "").replace("_", " ").strip()
        title = cleaned_name.capitalize() if cleaned_name else "Finestra"
    return VirtualView(
        view_id=win.name or "generic",
        title=title,
        subtitle="",
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def build_virtual_view(
    snapshot: ProbeSnapshot,
    *,
    prefer_outliner: bool = False,
) -> VirtualView | None:
    """Return the virtualized view matching the active window, or None if unavailable."""
    if snapshot.status != ProviderStatus.READY:
        return None
    active = snapshot.active_window()
    if active is None:
        return None
    if prefer_outliner and (active.name == "maingui" or active.source == "maingui"):
        if any((w.name == "outliner" or w.source == "outliner") and w.visible for w in snapshot.windows):
            return build_outliner_view(snapshot)
    if active.name == "outliner" or active.source == "outliner":
        return build_outliner_view(snapshot, active)
    if active.name == "frontendgui" or active.source == "frontendgui":
        return build_frontend_view(snapshot, active)
    if active.name == "settings_view" or active.source == "settings_view":
        return build_settings_view(snapshot, active)
    if is_empire_creation_window(active):
        return build_empire_creation_view(snapshot, active)
    if active.name == "game_setup" or active.source == "game_setup":
        return build_game_setup_view(snapshot, active)
    if active.name == "loadgame_view" or active.source == "loadgame_view":
        return build_loadgame_view(snapshot, active)
    if active.name == "maingui" or active.source == "maingui":
        return build_ingame_hud_view(snapshot, active)
    if active.name == "event_window" or active.source == "event_window":
        return build_event_view(snapshot, active)
    if active.name == "technology_view" or active.source == "technology_view":
        return build_technology_view(snapshot, active)
    if active.name == "planet_view" or active.source == "planet_view":
        return build_planet_view(snapshot, active)
    if active.name == "market_view" or active.source == "market_view":
        return build_market_view(snapshot, active)
    if active.name == "monthly_trade_view" or active.source == "monthly_trade_view":
        return build_monthly_trade_view(snapshot, active)
    if active.name == "gotobox" or active.source == "gotobox":
        return build_gotobox_view(snapshot, active)
    if active.name == "fleet_view" or active.source == "fleet_view":
        return build_fleet_view(snapshot, active)
    if active.name == "starbase_view" or active.source == "starbase_view":
        return build_starbase_view(snapshot, active)
    if active.name == "fleet_manager_view" or active.source == "fleet_manager_view":
        return build_fleet_manager_view(snapshot, active)
    if active.name == "expansion_planner_view" or active.source == "expansion_planner_view":
        return build_expansion_planner_view(snapshot, active)
    if active.name == "colonize_planet_view" or active.source == "colonize_planet_view":
        return build_colonize_planet_view(snapshot, active)
    if active.name == "combat_view" or active.source == "combat_view":
        return build_combat_view(snapshot, active)
    if active.name == "combat_stats_view" or active.source == "combat_stats_view":
        return build_combat_stats_view(snapshot, active)
    if active.name == "council_view" or active.source == "council_view":
        return build_council_view(snapshot, active)
    if active.name == "government_view" or active.source == "government_view":
        return build_government_view(snapshot, active)
    if active.name == "edicts_view" or active.source == "edicts_view":
        return build_edicts_view(snapshot, active)
    if active.name == "factions_view" or active.source == "factions_view":
        return build_factions_view(snapshot, active)
    if active.name == "situation_log" or active.source == "situation_log":
        return build_situation_log_view(snapshot, active)
    if active.name == "empire_view" or active.source == "empire_view":
        return build_empire_view(snapshot, active)
    if active.name in ("leaders_view", "leader_pool_view", "assign_trait_view", "select_leader_view", "assign_leader_view"):
        return build_leaders_view(snapshot, active)
    if active.name == "traditions_view" or active.source == "traditions_view":
        return build_traditions_view(snapshot, active)
    if active.name == "ascension_perks_view" or active.source == "ascension_perks_view":
        return build_ascension_perks_view(snapshot, active)
    if active.name == "species_view" or active.source == "species_view":
        return build_species_view(snapshot, active)
    if active.name == "galaxy_view" or active.source == "galaxy_view":
        return build_contacts_view(snapshot, active)
    if active.name == "diplomacy_view" or active.source == "diplomacy_view":
        return build_diplomacy_view(snapshot, active)
    if active.name == "first_contact_view" or active.source == "first_contact_view":
        return build_first_contact_view(snapshot, active)
    if active.name == "espionage_operation_view" or active.source == "espionage_operation_view":
        return build_espionage_operation_view(snapshot, active)
    if active.name == "agreement_negotiation_view" or active.source == "agreement_negotiation_view":
        return build_agreement_view(snapshot, active)
    if active.name == "federation_view" or active.source == "federation_view":
        return build_federation_view(snapshot, active)
    if active.name == "galactic_community_view" or active.source == "galactic_community_view":
        return build_galactic_community_view(snapshot, active)
    if active.name == "waroverview" or active.source == "waroverview":
        return build_waroverview_view(snapshot, active)
    if active.name == "war_goals_view" or active.source == "war_goals_view":
        return build_war_goals_view(snapshot, active)
    if active.name == "claims_view" or active.source == "claims_view":
        return build_claims_view(snapshot, active)
    if active.name == "start_screen" or active.source == "start_screen":
        return build_start_screen_view(snapshot, active)
    if active.name == "pause_menu" or active.source == "pause_menu":
        return build_pause_menu_view(snapshot, active)
    if active.name == "popup_dialog" or active.source == "popup_dialog":
        return build_popup_dialog_view(snapshot, active)
    if active.name == "discoveries_view" or active.source == "discoveries_view":
        return build_discoveries_view(snapshot, active)
    return _build_generic_view(active)
