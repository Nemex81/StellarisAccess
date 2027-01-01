"""Dispatcher mapping ProbeSnapshot active windows to virtual views."""

from __future__ import annotations

from ..i18n import t, tr
from ..models import ProbeSnapshot, ProviderStatus, WidgetKind, WindowSnapshot
from ..widget_labels import is_decorative_widget, resolve_widget_label
from .anomaly_archaeology_views import build_anomaly_view, build_archaeology_view
from .combat_view import build_combat_stats_view, build_combat_view
from .diplomacy_advanced_views import (
    build_alliance_view,
    build_contract_accept_view,
    build_contract_selection_view,
    build_diplomatic_favors_view,
    build_federation_creation_view,
    build_federation_switch_type_view,
    build_proxy_war_view,
)
from .diplomacy_trade_views import (
    build_diplomacy_incoming_view,
    build_diplomacy_voting_view,
    build_trade_view,
)
from .dlc_expansion_views import (
    build_astral_rift_view,
    build_cosmic_storm_view,
    build_country_select_view,
    build_ideologies_view,
    build_ideology_editor_view,
    build_select_new_tenet_view,
    build_ship_designer_creatures_view,
    build_synaptic_lathe_view,
    build_tempest_relic_view,
    build_waystation_network_view,
    build_waystation_view,
)
from .empire_mod_views import (
    build_category_policies_view,
    build_envoy_selection_view,
    build_government_mod_view,
    build_manual_resettlement_view,
    build_sector_edit_view,
    build_sector_transfer_view,
    build_species_mod_apply_view,
    build_species_mod_view,
)
from .fleet_extra_views import (
    build_army_view,
    build_fleet_action_view,
    build_home_base_view,
    build_ship_design_view,
    build_ship_designer_role_view,
    build_ship_view,
)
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
from .generic_view_builder import build_enhanced_generic_view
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
from .multiplayer_lobby_views import (
    build_coop_sp_gamesetup_view,
    build_hotjoin_country_selection_view,
    build_ingame_mp_lobby_view,
    build_mp_chat_view,
    build_mp_country_password_view,
    build_mp_country_settings_view,
    build_mp_game_setup_view,
)
from .multiplayer_views import (
    build_mp_connect_window_view,
    build_mp_connecting_view,
    build_mp_host_window_view,
    build_multiplayer_browser_view,
)
from .megastructure_shroud_views import (
    build_ambient_object_view,
    build_destination_selection_view,
    build_megastructure_selection_view,
    build_megastructure_view,
    build_slave_pool_view,
    build_the_shroud_view,
)
from .models import VirtualItem, VirtualItemKind, VirtualView
from ..shortcut_flow import enrich_view_shortcuts_and_hints
from .outliner_view import build_outliner_view
from .pause_menu_view import build_pause_menu_view
from .popup_dialog_view import build_popup_dialog_view
from .planet_view import build_planet_view
from .resettlement_economy_views import build_resettlement_economy_view
from .savegame_election_views import (
    build_election_view,
    build_leader_view,
    build_savegame_view,
)
from .settings_view import build_settings_view
from .ship_designer_view import build_ship_subview
from .starbase_view import build_starbase_view
from .system_meta_views import (
    build_additional_content_view,
    build_advisor_view,
    build_bottombar_help_menu_view,
    build_credits_view,
    build_databank_view,
    build_endscreen_view,
    build_focus_completed_view,
    build_focus_progression_view,
    build_musicplayer_view,
    build_startup_info_view,
    build_tutorial_docked_view,
    build_tutorial_mission_view,
)
from .technology_view import build_research_completed_view, build_technology_view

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
    "tutorial_mission_window_docked": "Missione Tutorial",
    "ship_designer_view": "Progettista Navi",
    "ship_designer_creatures": "Progettista Creature",
    "credits": "Crediti",
    "additional_content": "Contenuti Aggiuntivi",
    "startup_info_view": "Informazioni Iniziali",
    "waystation_view": "Stazione di Transito",
    "waystation_network_view": "Rete Stazioni di Transito",
    "ambient_object_view": "Oggetto Spaziale",
    "destination_selection": "Selezione Destinazione",
    "select_new_tenet_view": "Selezione Nuovo Principio",
    "ideology_editor_view": "Editor Ideologia",
    "country_select_view": "Selezione Impero",
    "ship_designer_role_selection": "Selezione Ruolo Nave",
    "popup_view": "Finestra di Avviso",
    "outliner_options": "Opzioni Outliner",
    "ideologies_view": "Ideologie",
    "trade_view": "Scambio Diplomatico",
    "diplomacy_incoming_view": "Proposta Diplomatica",
    "diplomacy_voting_view": "Votazione Diplomatica",
    "rename_dialog": "Rinomina",
    "species_mod_window": "Modifica Specie",
    "species_mod_apply_window": "Applica Modifica Specie",
    "government_mod_window": "Riforma Governo",
    "federation_creation_view": "Creazione Federazione",
    "federation_switch_type_view": "Cambio Tipo Federazione",
    "espionage_asset_selection_window": "Selezione Risorse Spionaggio",
    "sector_resources_transfer_view": "Trasferimento Risorse Settore",
    "station_selection": "Selezione Stazione",
    "focus_completed": "Focus Completato",
    "focus_progression": "Progressione Focus",
    "the_tempest_invocator_relic_view": "Invocatore della Tempesta",
    "bottombar_help_menu": "Menu Aiuto",
    "the_shroud": "Il Sudario",
    "message_type_settings_view": "Impostazioni Messaggio",
    "trade_routes_view": "Rotte Commerciali",
    "waroverview_alt": "Panoramica Guerra",
    "endscreen_alt": "Fine Partita",
    "traditions_alt": "Tradizioni e Ascensione",
    "galactic_community_alt": "Comunità Galattica",
    "multiplayer_view": "Cerca Partite Multiplayer",
    "multiplayer_coop_view": "Cerca Partite Cooperativa",
    "mp_host_window": "Ospita Partita",
    "mp_connect_window": "Connessione Diretta al Server",
    "mp_connecting_window": "Connessione Multiplayer",
    "mp_game_setup": "Lobby Multiplayer",
    "mp_game_setup_coop": "Lobby Cooperativa",
    "coop_sp_gamesetup": "Configurazione Cooperativa",
    "hotjoin_view": "Hotjoin",
    "hotjoin_country_selection_view": "Selezione Impero Hotjoin",
    "mp_country_settings_view": "Impostazioni Impero Multiplayer",
    "mp_country_password_view": "Password Impero Cooperativa",
    "ingame_mp_lobby": "Lobby di Partita",
    "ingame_lobby_window": "Attesa Giocatori",
    "matchmaking_chat_window": "Chat Matchmaking",
    "chat_window": "Chat",
    "research_completed_view": "Ricerca Completata",
}


def _get_window_titles() -> dict[str, str]:
    """Return dynamic window title map localized in active add-on language."""
    out: dict[str, str] = {}
    for key, it_val in _WINDOW_TITLES_IT.items():
        cat_key = f"view.{key}.title"
        translated = t(cat_key)
        out[key] = translated if translated != cat_key else it_val
    return out


def _build_generic_view(win: WindowSnapshot) -> VirtualView:
    return build_enhanced_generic_view(win, _get_window_titles())


def build_virtual_view(
    snapshot: ProbeSnapshot,
    *,
    prefer_outliner: bool = False,
) -> VirtualView | None:
    """Return the enriched virtualized view matching the active window, or None if unavailable."""
    view = _build_raw_virtual_view(snapshot, prefer_outliner=prefer_outliner)
    if view is None:
        return None
    return enrich_view_shortcuts_and_hints(view)


def _build_raw_virtual_view(
    snapshot: ProbeSnapshot,
    *,
    prefer_outliner: bool = False,
) -> VirtualView | None:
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
    if active.name in ("traditions_view", "traditions_alt") or active.source in ("traditions_view", "traditions_alt"):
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
    if active.name in ("galactic_community_view", "galactic_community_alt") or active.source in ("galactic_community_view", "galactic_community_alt"):
        return build_galactic_community_view(snapshot, active)
    if active.name in ("waroverview", "waroverview_alt") or active.source in ("waroverview", "waroverview_alt"):
        return build_waroverview_view(snapshot, active)
    if active.name == "war_goals_view" or active.source == "war_goals_view":
        return build_war_goals_view(snapshot, active)
    if active.name == "claims_view" or active.source == "claims_view":
        return build_claims_view(snapshot, active)
    if active.name == "start_screen" or active.source == "start_screen":
        return build_start_screen_view(snapshot, active)
    if active.name == "pause_menu" or active.source == "pause_menu":
        return build_pause_menu_view(snapshot, active)
    if active.name in ("popup_dialog", "popup_view") or active.source in ("popup_dialog", "popup_view"):
        return build_popup_dialog_view(snapshot, active)
    if active.name == "discoveries_view" or active.source == "discoveries_view":
        return build_discoveries_view(snapshot, active)
    if active.name == "anomaly_view" or active.source == "anomaly_view":
        return build_anomaly_view(snapshot, active)
    if active.name == "archaeology_view" or active.source == "archaeology_view":
        return build_archaeology_view(snapshot, active)
    if active.name == "savegame_view" or active.source == "savegame_view":
        return build_savegame_view(snapshot, active)
    if active.name in ("election_view", "democratic_election_view") or active.source in ("election_view", "democratic_election_view"):
        return build_election_view(snapshot, active)
    if active.name == "leader_view" or active.source == "leader_view":
        return build_leader_view(snapshot, active)
    if active.name == "trade_view" or active.source == "trade_view":
        return build_trade_view(snapshot, active)
    if active.name == "diplomacy_incoming_view" or active.source == "diplomacy_incoming_view":
        return build_diplomacy_incoming_view(snapshot, active)
    if active.name == "diplomacy_voting_view" or active.source == "diplomacy_voting_view":
        return build_diplomacy_voting_view(snapshot, active)
    if active.name == "megastructure_view" or active.source == "megastructure_view":
        return build_megastructure_view(snapshot, active)
    if active.name == "megastructure_selection" or active.source == "megastructure_selection":
        return build_megastructure_selection_view(snapshot, active)
    if active.name == "the_shroud" or active.source == "the_shroud":
        return build_the_shroud_view(snapshot, active)
    if active.name == "slave_pool_view" or active.source == "slave_pool_view":
        return build_slave_pool_view(snapshot, active)
    if active.name == "ambient_object_view" or active.source == "ambient_object_view":
        return build_ambient_object_view(snapshot, active)
    if active.name == "destination_selection" or active.source == "destination_selection":
        return build_destination_selection_view(snapshot, active)
    if active.name == "federation_creation_view" or active.source == "federation_creation_view":
        return build_federation_creation_view(snapshot, active)
    if active.name == "federation_switch_type_view" or active.source == "federation_switch_type_view":
        return build_federation_switch_type_view(snapshot, active)
    if active.name == "diplomatic_favors_view" or active.source == "diplomatic_favors_view":
        return build_diplomatic_favors_view(snapshot, active)
    if active.name == "alliance_view" or active.source == "alliance_view":
        return build_alliance_view(snapshot, active)
    if active.name == "proxy_war_view" or active.source == "proxy_war_view":
        return build_proxy_war_view(snapshot, active)
    if active.name == "contract_selection_view" or active.source == "contract_selection_view":
        return build_contract_selection_view(snapshot, active)
    if active.name == "contract_accept_view" or active.source == "contract_accept_view":
        return build_contract_accept_view(snapshot, active)
    if active.name == "astral_rift_view" or active.source == "astral_rift_view":
        return build_astral_rift_view(snapshot, active)
    if active.name == "cosmic_storm_visible_view" or active.source == "cosmic_storm_visible_view":
        return build_cosmic_storm_view(snapshot, active)
    if active.name == "the_tempest_invocator_relic_view" or active.source == "the_tempest_invocator_relic_view":
        return build_tempest_relic_view(snapshot, active)
    if active.name == "synaptic_lathe_view" or active.source == "synaptic_lathe_view":
        return build_synaptic_lathe_view(snapshot, active)
    if active.name == "ship_designer_creatures" or active.source == "ship_designer_creatures":
        return build_ship_designer_creatures_view(snapshot, active)
    if active.name == "waystation_view" or active.source == "waystation_view":
        return build_waystation_view(snapshot, active)
    if active.name == "waystation_network_view" or active.source == "waystation_network_view":
        return build_waystation_network_view(snapshot, active)
    if active.name == "ideologies_view" or active.source == "ideologies_view":
        return build_ideologies_view(snapshot, active)
    if active.name == "ideology_editor_view" or active.source == "ideology_editor_view":
        return build_ideology_editor_view(snapshot, active)
    if active.name == "select_new_tenet_view" or active.source == "select_new_tenet_view":
        return build_select_new_tenet_view(snapshot, active)
    if active.name == "country_select_view" or active.source == "country_select_view":
        return build_country_select_view(snapshot, active)
    if active.name == "manual_resettlement_view" or active.source == "manual_resettlement_view":
        return build_manual_resettlement_view(snapshot, active)
    if active.name == "sector_edit_view" or active.source == "sector_edit_view":
        return build_sector_edit_view(snapshot, active)
    if active.name == "sector_resources_transfer_view" or active.source == "sector_resources_transfer_view":
        return build_sector_transfer_view(snapshot, active)
    if active.name == "species_mod_window" or active.source == "species_mod_window":
        return build_species_mod_view(snapshot, active)
    if active.name == "species_mod_apply_window" or active.source == "species_mod_apply_window":
        return build_species_mod_apply_view(snapshot, active)
    if active.name == "government_mod_window" or active.source == "government_mod_window":
        return build_government_mod_view(snapshot, active)
    if active.name == "category_policies_view" or active.source == "category_policies_view":
        return build_category_policies_view(snapshot, active)
    if active.name == "envoy_selection_view" or active.source == "envoy_selection_view":
        return build_envoy_selection_view(snapshot, active)
    if active.name == "ship_designer_role_selection" or active.source == "ship_designer_role_selection":
        return build_ship_designer_role_view(snapshot, active)
    if active.name == "ship_view" or active.source == "ship_view":
        return build_ship_view(snapshot, active)
    if active.name == "ship_design_view" or active.source == "ship_design_view":
        return build_ship_design_view(snapshot, active)
    if active.name == "army_view" or active.source == "army_view":
        return build_army_view(snapshot, active)
    if active.name == "home_base_view" or active.source == "home_base_view":
        return build_home_base_view(snapshot, active)
    if active.name == "fleet_action_view" or active.source == "fleet_action_view":
        return build_fleet_action_view(snapshot, active)
    if active.name == "ship_designer_view" or active.source == "ship_designer_view":
        return build_ship_subview(snapshot, active)
    if active.name == "outliner_options" or active.source == "outliner_options":
        return build_resettlement_economy_view(snapshot, active)
    if active.name in ("endscreen", "endscreen_alt") or active.source in ("endscreen", "endscreen_alt"):
        return build_endscreen_view(snapshot, active)
    if active.name == "advisor_window" or active.source == "advisor_window":
        return build_advisor_view(snapshot, active)
    if active.name == "tutorial_mission_window" or active.source == "tutorial_mission_window":
        return build_tutorial_mission_view(snapshot, active)
    if active.name == "tutorial_mission_window_docked" or active.source == "tutorial_mission_window_docked":
        return build_tutorial_docked_view(snapshot, active)
    if active.name == "focus_completed" or active.source == "focus_completed":
        return build_focus_completed_view(snapshot, active)
    if active.name == "focus_progression" or active.source == "focus_progression":
        return build_focus_progression_view(snapshot, active)
    if active.name == "databank_window" or active.source == "databank_window":
        return build_databank_view(snapshot, active)
    if active.name == "musicplayer" or active.source == "musicplayer":
        return build_musicplayer_view(snapshot, active)
    if active.name == "bottombar_help_menu" or active.source == "bottombar_help_menu":
        return build_bottombar_help_menu_view(snapshot, active)
    if active.name == "startup_info_view" or active.source == "startup_info_view":
        return build_startup_info_view(snapshot, active)
    if active.name == "additional_content" or active.source == "additional_content":
        return build_additional_content_view(snapshot, active)
    if active.name == "credits" or active.source == "credits":
        return build_credits_view(snapshot, active)
    if active.name in ("multiplayer_view", "multiplayer_coop_view") or active.source in ("multiplayer_view", "multiplayer_coop_view"):
        return build_multiplayer_browser_view(snapshot, active)
    if active.name == "mp_host_window" or active.source == "mp_host_window":
        return build_mp_host_window_view(snapshot, active)
    if active.name == "mp_connect_window" or active.source == "mp_connect_window":
        return build_mp_connect_window_view(snapshot, active)
    if active.name == "mp_connecting_window" or active.source == "mp_connecting_window":
        return build_mp_connecting_view(snapshot, active)
    if active.name in ("mp_game_setup", "mp_game_setup_coop") or active.source in ("mp_game_setup", "mp_game_setup_coop"):
        return build_mp_game_setup_view(snapshot, active)
    if active.name == "coop_sp_gamesetup" or active.source == "coop_sp_gamesetup":
        return build_coop_sp_gamesetup_view(snapshot, active)
    if active.name in ("hotjoin_view", "hotjoin_country_selection_view") or active.source in ("hotjoin_view", "hotjoin_country_selection_view"):
        return build_hotjoin_country_selection_view(snapshot, active)
    if active.name == "mp_country_settings_view" or active.source == "mp_country_settings_view":
        return build_mp_country_settings_view(snapshot, active)
    if active.name == "mp_country_password_view" or active.source == "mp_country_password_view":
        return build_mp_country_password_view(snapshot, active)
    if active.name in ("ingame_mp_lobby", "ingame_lobby_window") or active.source in ("ingame_mp_lobby", "ingame_lobby_window"):
        return build_ingame_mp_lobby_view(snapshot, active)
    if active.name in ("matchmaking_chat_window", "chat_window") or active.source in ("matchmaking_chat_window", "chat_window"):
        return build_mp_chat_view(snapshot, active)
    if active.name == "research_completed_view" or active.source == "research_completed_view":
        return build_research_completed_view(snapshot, active)
    tpl_low = (active.template_name or "").lower()
    if any(k in tpl_low for k in ("matchmaking_coop.gui", "matchmaking.gui", "multiplayer_view.gui")):
        return build_multiplayer_browser_view(snapshot, active)
    return _build_generic_view(active)
