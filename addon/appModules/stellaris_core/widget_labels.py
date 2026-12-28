"""AST-pure Italian widget label resolver and safe decorative filter for pdx_oldgui."""

from __future__ import annotations

import re

from .i18n import is_english
from .models import RawWidgetNode, WidgetKind

_INLINE_TOKEN_RE = re.compile(
    r"(?:£[A-Za-z0-9_.\-]+£|\|\d+\s+|\b(?:influence|unity|edict_fund|military_power|diplomacy_weight)\s+(?=[0-9+\-]))",
    re.I,
)
_INTERACTIVE_PATH_RE = re.compile(
    r"(?:list|grid|entry|row|item|option|choice|tile|slot|card|tab|button_overlay|claim_system)",
    re.I,
)
_HARD_DECORATIVE_NAME_TOKENS: tuple[str, ...] = (
    "portrait_",
    "stellarisita_",
    "discord",
    "hex_bg",
    "backdrop",
    "input_blocker",
    "render_target",
    "3d_view",
    "3d_icon",
    "planetoid_render_target",
    "picture_background",
    "desc_background",
    "level_background",
    "level_duration_background",
    "filename_editbox_bg",
    "button_animation",
    "dummy_3d",
    "header_line",
    "divider",
)

_WIDGET_NAME_LABELS_IT: dict[str, str] = {
    "close": "Chiudi",
    "close_button": "Chiudi",
    "leader_pool_close": "Chiudi",
    "back": "Indietro",
    "back_button": "Indietro",
    "cancel": "Annulla",
    "cancel_button": "Annulla",
    "ok": "OK",
    "okbutton": "OK",
    "confirm": "Conferma",
    "agree": "Accetta",
    "agreeall": "Accetta tutto",
    "decline": "Rifiuta",
    "yes": "Sì",
    "no": "No",
    "apply": "Applica",
    "save": "Salva",
    "save_game": "Salva partita",
    "load": "Carica",
    "load_game": "Carica partita",
    "delete": "Elimina",
    "remove": "Rimuovi",
    "add": "Aggiungi",
    "rename": "Rinomina",
    "upgrade": "Potenzia",
    "repair": "Ripara",
    "disband": "Sciogli",
    "disband_all": "Sciogli tutto",
    "dismantle": "Smantella",
    "retrofit": "Riadatta",
    "merge": "Unisci",
    "split": "Dividi",
    "transfer": "Trasferisci",
    "reinforce": "Rinforza",
    "home": "Base natale",
    "home_base": "Base natale",
    "system_rename_button": "Rinomina sistema",
    "button_topbar_menu": "Menu di pausa",
    "button_topbar_help": "Aiuto in gioco",
    "toggle_gotobox": "Ricerca rapida sistemi",
    "toggle_mapmode_sectors": "Modalità mappa: Settori",
    "toggle_mapmode_hyperlanes": "Modalità mappa: Iperlinee",
    "toggle_mapmode_details": "Modalità mappa: Dettagli",
    "collapsed_arrow": "Espandi o comprimi sezione",
    "sector_edit_button": "Modifica settore",
    "open_sector_view": "Apri vista settori",
    "holdings_planet_owner_consumption_title_background": "Consumi del proprietario",
    "go_to": "Vai a",
    "goto": "Vai a",
    "goto_site": "Vai al sito",
    "zoom": "Centra",
    "refresh": "Aggiorna",
    "focus": "Centra",
    "focus_on": "Centra",
    "follow": "Segui",
    "patrol": "Pattuglia",
    "bombard": "Bombarda",
    "orbital_bombardment": "Bombardamento orbitale",
    "return": "Rientra",
    "return_to_base": "Rientra alla base",
    "stop": "Ferma",
    "clear": "Svuota",
    "clear_filter": "Azzera filtri",
    "clear_blocker": "Rimuovi ostacolo",
    "reset": "Ripristina",
    "default": "Predefinito",
    "sort": "Ordina",
    "filter": "Filtra",
    "prev": "Precedente",
    "previous": "Precedente",
    "next": "Successivo",
    "increase": "Aumenta",
    "decrease": "Riduci",
    "plus": "Aumenta",
    "minus": "Riduci",
    "expand": "Espandi",
    "unexpand": "Comprimi",
    "collapse": "Comprimi",
    "auto_explore": "Esplorazione automatica",
    "auto_survey": "Rilevamento automatico",
    "auto_build": "Costruzione automatica",
    "auto_construct": "Costruzione automatica",
    "auto_generate": "Genera automaticamente",
    "auto_upgrade": "Aggiornamento automatico",
    "auto_design": "Progettazione automatica",
    "build": "Costruisci",
    "construct": "Costruisci",
    "demolish": "Demolisci",
    "destroy": "Distruggi",
    "replace": "Sostituisci",
    "enable": "Attiva",
    "disable": "Disattiva",
    "toggle": "Alterna",
    "play": "Avvia",
    "continue": "Continua",
    "pause": "Pausa",
    "resume": "Riprendi",
    "exit": "Esci",
    "quit": "Esci",
    "settings": "Impostazioni",
    "options": "Opzioni",
    "help": "Aiuto",
    "info": "Informazioni",
    "details": "Dettagli",
    "research": "Ricerca",
    "investigate": "Indaga",
    "leave": "Lascia",
    "accept": "Accetta",
    "reject": "Rifiuta",
    "propose": "Proponi",
    "offer": "Offri",
    "trade": "Scambia",
    "colonize": "Colonizza",
    "terraform": "Terraforma",
    "resettle": "Reinsedia",
    "recruit": "Recluta",
    "hire": "Ingaggia",
    "dismiss": "Congeda",
    "assign": "Assegna",
    "unassign": "Rimuovi assegnazione",
    "random": "Casuale",
    "randomize": "Casuale",
    "reroll": "Rigenera",
    "buy": "Acquista",
    "sell": "Vendi",
    "open": "Apri",
    "show": "Mostra",
    "hide": "Nascondi",
    "lock": "Blocca",
    "unlock": "Sblocca",
    "mute": "Silenzia",
    "shuffle": "Casuale",
    "volume": "Volume",
    "refresh": "Aggiorna",
    "copy": "Copia",
    "create": "Crea",
    "new": "Nuovo",
    "start": "Inizia",
    "done": "Fatto",
    "send": "Invia",
    "vote": "Vota",
    "vote_yes": "Vota a favore",
    "vote_no": "Vota contro",
    "support": "Sostieni",
    "oppose": "Opponiti",
    "abstain": "Astieniti",
    "elect": "Eleggi",
    "retreat": "Ritirata",
    "embark": "Imbarca",
    "land": "Sbarca",
    "survey": "Rileva",
    "excavate": "Scava",
    "explore": "Esplora",
    "cloak": "Occultamento",
    "passive": "Assetto passivo",
    "aggressive": "Assetto aggressivo",
    "evasive": "Assetto evasivo",
    "jump_drive": "Salto iperspaziale",
    "take_point": "Punto di raccolta",
    "call_in_favors": "Richiama favori",
    "put_on_market": "Metti sul mercato",
    "validate": "Convalida",
    "observe": "Osserva",
    "resign": "Abbandona",
    "tts": "Lettura vocale nativa",
    "wiki": "Wiki",
    "move_capital": "Sposta capitale",
    "local_saves": "Salvataggi locali",
    "cloud_saves": "Salvataggi cloud",
    "cloud": "Salvataggio Cloud",
    "cloud_save": "Salvataggio Cloud",
    "ironman": "Modalità Ironman",
    "overwrite": "Sovrascrivi",
    "edit": "Modifica",
    "select": "Seleziona",
    "policy": "Politica",
    "edict": "Editto",
    "decision": "Decisione",
    "discoveries": "Scoperte",
    "new_design": "Nuovo progetto",
    "save_design": "Salva progetto",
    "delete_design": "Elimina progetto",
    "clear_design": "Svuota progetto",
    "save_name": "Nome Salvataggio",
    "filename": "Nome file",
    "name": "Nome",
    "search": "Cerca",
    "search_box": "Ricerca",
    "add_claim": "Aggiungi rivendicazione",
    "remove_claim": "Rimuovi rivendicazione",
    "priority_upwards": "Sposta in alto",
    "priority_downwards": "Sposta in basso",
    "up_arrow": "Sposta in alto",
    "down_arrow": "Sposta in basso",
    "inspect": "Ispeziona",
    "track": "Traccia",
    "pin_button": "Traccia progetto",
    "selected": "Apri dettagli",
    "view_site": "Apri sito",
    "scientist": "Assegna scienziato",
    "advisor_button": "Consigliere",
    "toggle_topic": "Apri o chiudi argomento",
    "play_track": "Riproduci brano",
    "disable_track": "Attiva o disattiva brano",
    "optiona": "Opzione A",
    "optionb": "Opzione B",
    "optionc": "Opzione C",
    "set_war_goal": "Imposta obiettivo di guerra",
    "open_catalog": "Apri catalogo",
    "open_diplomacy": "Apri diplomazia",
    "open_espionage": "Apri spionaggio",
    "open_fleet_manager": "Apri Gestore Flotte",
    "open_designer": "Apri Progettista Navi",
    "go_to_planet_view": "Apri pianeta",
    "rename_button": "Rinomina",
    "empire_rename": "Rinomina impero",
    "colony_rename": "Rinomina colonia",
    "starbase_rename": "Rinomina base stellare",
    "federation_rename": "Rinomina federazione",
    "alliance_rename": "Rinomina alleanza",
    "army_rename": "Rinomina armata",
    "filter_checkbox_default": "Mostra imperi regolari",
    "filter_checkbox_fallen_empire": "Mostra imperi decaduti",
    "filter_checkbox_primitive": "Mostra civiltà pre-FTL",
    "filter_checkbox_other": "Mostra altri imperi",
    "filter_checkbox_non_player": "Mostra solo imperi controllati dall'IA",
    "activate_council_agenda": "Attiva agenda del Consiglio",
    "activate_council_agenda_button": "Attiva agenda del Consiglio",
    "council_agenda_button": "Seleziona agenda del Consiglio",
    "early_activate_council_agenda": "Attiva agenda in anticipo",
    "early_activate_council_agenda_button": "Attiva agenda in anticipo",
    "assign_character_button": "Assegna leader",
    "expand_leader_button": "Espandi dettagli leader",
    "hire_leader_button": "Ingaggia leader",
    "dismiss_leader_button": "Licenzia leader",
    "ascension_perk_button": "Slot beneficio di ascensione",
    "tradition_adopt_button": "Adotta tradizione",
    "category_adopt_button": "Adotta ramo tradizioni",
    "set_rights_or_policy_button": "Diritti e politiche",
    "modify_button": "Modifica specie",
    "apply_template_or_uplift_button": "Applica modello",
    "species_entry_expand": "Espandi sottospecie",
    "unlock_slot_button": "Sblocca seggio",
    "government_reform": "Riforma governo",
    "emergency_election_button": "Elezione straordinaria",
    "collapse_all_button": "Comprimi tutto",
    "notification_checkbox": "Notifiche messaggi",
    "custom_tab_checkbox": "Scheda personalizzata Outliner",
    "planet_display_mode_spinner": "Modalità visualizzazione pianeti",
    "empire_relations": "Ordina per relazioni",
    "planets": "Ordina per pianeti",
    "power": "Ordina per potenza",
    "alliance_federation": "Alleanza o Federazione",
    "ideology": "Ordina per ideologie",
    "war_status": "Stato guerra",
    "war_status_fow": "Stato guerra",
    "selected_empire_flag": "Bandiera impero selezionato",
    "flag": "Bandiera",
    "close_patron_view": "Chiudi vista Patrono",
    "species_name_button": "Ordina per nome specie",
    "traits_button": "Ordina per tratti",
    "planet_button": "Ordina per pianeta",
    "population_button": "Ordina per popolazione",
    "trait_points_button": "Punti tratto",
    "trait_picks_button": "Slot tratto",
    "rights_button": "Diritti",
    "set_default_rights_button": "Imposta diritti predefiniti",
    "expand_all_button": "Espandi tutto",
    "selected_species_home_planet_type_button": "Tipo mondo natale",
    "species_selection": "Selezione specie",
    "set_default": "Imposta predefinito",
    "species_info_borders": "Informazioni specie",
    "edit_sector": "Modifica settore",
    "delete_sector": "Elimina settore",
    "create_vassal": "Crea vassallo",
}

_SPRITE_LABELS_IT: dict[str, str] = {
    "auto_explore": "Esplorazione automatica",
    "auto_survey": "Rilevamento automatico",
    "auto_construct": "Costruzione automatica",
    "auto_build": "Costruzione automatica",
    "auto_upgrade": "Aggiornamento automatico",
    "fleet_action_move": "Sposta",
    "fleet_action_attack": "Attacca",
    "fleet_action_repair": "Ripara",
    "fleet_action_upgrade": "Potenzia",
    "fleet_action_return": "Rientra",
    "fleet_action_stop": "Ferma",
    "fleet_action_merge": "Unisci",
    "fleet_action_split": "Dividi",
    "fleet_action_disband": "Sciogli",
    "fleet_action_patrol": "Pattuglia",
    "fleet_action_bombard": "Bombarda",
    "fleet_action_follow": "Segui",
    "fleet_action_cloak": "Occultamento",
    "fleet_action_jump": "Salto iperspaziale",
    "fleet_action_survey": "Rileva sistema",
    "fleet_action_build_mining": "Costruisci stazioni minerarie",
    "fleet_action_build_research": "Costruisci stazioni di ricerca",
    "fleet_action_build_starbase": "Costruisci avamposto",
    "fleet_action_colonize": "Colonizza",
    "fleet_action_excavate": "Scava sito",
    "fleet_action_assist_research": "Assisti ricerca",
    "fleet_action_land": "Sbarca armate",
    "fleet_action_embark": "Imbarca armate",
    "fleet_action_home": "Base natale",
    "fleet_action_passive": "Assetto passivo",
    "fleet_action_aggressive": "Assetto aggressivo",
    "fleet_action_evasive": "Assetto evasivo",
    "fleet_order_move": "Sposta flotta",
    "fleet_order_stop": "Ferma flotta",
    "fleet_order_return": "Rientra alla base",
    "fleet_order_attack": "Attacca",
    "fleet_order_survey": "Rileva sistema",
    "fleet_order_research": "Ricerca progetto",
    "fleet_order_assist_research": "Assisti ricerca",
    "fleet_order_special_project": "Progetto speciale",
    "fleet_order_auto_explore": "Esplorazione automatica",
    "fleet_order_auto_construct": "Costruzione automatica",
    "fleet_order_automate": "Automatizza flotta",
    "fleet_order_colonize": "Colonizza",
    "fleet_order_build_mining_station": "Costruisci stazione mineraria",
    "fleet_order_build_research_station": "Costruisci stazione di ricerca",
    "fleet_order_build_observation_station": "Costruisci stazione di osservazione",
    "fleet_order_build_starbase_station": "Costruisci avamposto stellare",
    "fleet_order_build_military_station": "Costruisci stazione militare",
    "fleet_order_build_megastructure": "Costruisci megastruttura",
    "fleet_order_build_wormhole_station": "Costruisci stazione wormhole",
    "fleet_order_build_terraforming_station": "Costruisci stazione di terraformazione",
    "fleet_order_land_armies": "Sbarca armate",
    "fleet_order_merge": "Unisci flotte",
    "fleet_order_shipyard": "Vai al cantiere",
    "fleet_order_set_home_base": "Imposta base natale",
    "fleet_order_stance_aggressive": "Assetto aggressivo",
    "fleet_order_stance_evasive": "Assetto evasivo",
    "fleet_order_stance_passive": "Assetto passivo",
    "fleet_order_follow_friendlies": "Segui flotte alleate",
    "fleet_order_rally_armies": "Raduna armate",
    "fleet_order_mia_jump": "Salto di emergenza",
    "fleet_order_ground_support_selective": "Bombardamento selettivo",
    "fleet_order_ground_support_indiscriminate": "Bombardamento indiscriminato",
    "fleet_order_ground_support_armageddon": "Bombardamento Armageddon",
    "fleet_order_ground_support_raiding": "Incursione orbitale",
    "fleet_order_ground_support_pox": "Bombardamento virale",
    "fleet_action_reinforce": "Rinforza flotta",
    "fleet_action_toggle_cloak": "Attiva o disattiva occultamento",
    "fleet_action_upgrade_station": "Potenzia base stellare",
    "fleet_action_astral_jump": "Salto astrale",
    "fleet_action_quantum_catapult": "Catapulta quantica",
    "fleet_action_active_reconnaissance": "Ricognizione attiva",
    "fleet_action_assist_detection": "Assisti rilevamento",
    "fleet_action_deselect": "Deseleziona",
    "fleet_action_new": "Nuova flotta",
    "fleet_action_turn_into_merc": "Crea enclave mercenaria",
    "fleet_task_passive_observation": "Osservazione passiva",
    "fleet_task_indoctrination": "Indottrinamento",
    "fleet_task_covert_infiltration": "Infiltrazione segreta",
    "fleet_task_covert_infiltration_action": "Infiltrazione segreta",
    "fleet_task_technological_enlightenment_action": "Illuminazione tecnologica",
    "fleet_task_specimen_collection": "Raccolta campioni",
    "fleet_task_planetfall": "Discesa sul pianeta",
    "fleet_task_planetfall_action": "Discesa sul pianeta",
    "fleetview_inspect_army": "Ispeziona armata",
    "ship_designer": "Progettista Navi",
    "settings": "Impostazioni",
    "close": "Chiudi",
    "plus": "Aumenta",
    "minus": "Riduci",
    "add": "Aggiungi",
    "remove": "Rimuovi",
    "delete": "Elimina",
    "rename": "Rinomina",
    "refresh": "Aggiorna",
    "zoom": "Centra",
    "focus": "Centra",
    "focus_on": "Centra",
    "goto": "Vai a",
    "sort": "Ordina",
    "filter": "Filtra",
    "search": "Cerca",
    "locked": "Bloccato",
    "unlocked": "Sbloccato",
}

_TOKEN_TRANSLATIONS_IT: dict[str, str] = {
    "close": "Chiudi",
    "back": "Indietro",
    "cancel": "Annulla",
    "confirm": "Conferma",
    "apply": "Applica",
    "save": "Salva",
    "load": "Carica",
    "delete": "Elimina",
    "remove": "Rimuovi",
    "add": "Aggiungi",
    "rename": "Rinomina",
    "upgrade": "Potenzia",
    "repair": "Ripara",
    "disband": "Sciogli",
    "dismantle": "Smantella",
    "merge": "Unisci",
    "split": "Dividi",
    "reinforce": "Rinforza",
    "build": "Costruisci",
    "replace": "Sostituisci",
    "demolish": "Demolisci",
    "destroy": "Distruggi",
    "research": "Ricerca",
    "survey": "Rileva",
    "explore": "Esplora",
    "excavate": "Scava",
    "colonize": "Colonizza",
    "terraform": "Terraforma",
    "resettle": "Reinsedia",
    "hire": "Ingaggia",
    "recruit": "Recluta",
    "dismiss": "Congeda",
    "assign": "Assegna",
    "select": "Seleziona",
    "edit": "Modifica",
    "open": "Apri",
    "sort": "Ordina",
    "filter": "Filtra",
    "search": "Cerca",
    "expand": "Espandi",
    "collapse": "Comprimi",
    "increase": "Aumenta",
    "decrease": "Riduci",
    "enable": "Attiva",
    "disable": "Disattiva",
    "toggle": "Alterna",
    "auto": "automatico",
    "claim": "rivendicazione",
    "claims": "rivendicazioni",
    "leader": "leader",
    "leaders": "leader",
    "planet": "pianeta",
    "system": "sistema",
    "fleet": "flotta",
    "ship": "nave",
    "army": "armata",
    "species": "specie",
    "empire": "impero",
    "sector": "settore",
    "edict": "editto",
    "policy": "politica",
    "trait": "tratto",
    "tradition": "tradizione",
    "agenda": "agenda",
    "council": "consiglio",
    "diplomacy": "diplomazia",
    "espionage": "spionaggio",
    "war": "guerra",
    "peace": "pace",
    "trade": "scambio",
    "market": "mercato",
    "starbase": "base stellare",
    "shipyard": "cantiere navale",
    "weapon": "arma",
    "utility": "utilità",
    "component": "componente",
    "design": "progetto",
    "template": "modello",
    "module": "modulo",
    "building": "edificio",
    "district": "distretto",
    "zone": "zona",
    "blocker": "ostacolo",
    "refresh": "Aggiorna",
    "zoom": "centra",
    "focus": "centra",
    "next": "Successivo",
    "prev": "Precedente",
    "reset": "Ripristina",
    "play": "Riproduci",
    "pause": "Pausa",
    "stop": "Ferma",
    "return": "Rientra",
    "patrol": "Pattuglia",
    "bombard": "Bombarda",
    "follow": "Segui",
    "cloak": "Occultamento",
    "jump": "Salto",
    "yes": "Sì",
    "no": "No",
    "all": "Tutto",
    "none": "Nessuno",
    "locked": "bloccato",
    "unlocked": "sbloccato",
    "active": "attivo",
    "inactive": "inattivo",
    "button": "",
    "btn": "",
    "icon": "",
    "checkbox": "",
    "editbox": "",
    "box": "",
    "tab": "",
    "bg": "",
    "background": "",
    "window": "",
}


def _clean_text(raw: str) -> str:
    return re.sub(r"\s+", " ", _INLINE_TOKEN_RE.sub("", raw or "")).strip()


def is_decorative_widget(widget: RawWidgetNode) -> bool:
    """Return True only when a widget is purely decorative (never drop clickable row/tile buttons)."""
    if widget.kind in (
        WidgetKind.EDITBOX,
        WidgetKind.CHECKBOX,
        WidgetKind.SPINNER,
        WidgetKind.SCROLLBAR,
        WidgetKind.DROPDOWN,
    ):
        return False
    name_low = widget.name.strip().lower()
    path_low = widget.container_path.lower()
    if any(tok in name_low or tok in path_low for tok in _HARD_DECORATIVE_NAME_TOKENS):
        return True
    if widget.text.strip():
        return False
    if name_low in ("frame", "lines", "line", "shadow", "glow", "border"):
        return True
    # Keep "bg" / "background" / "button_overlay" when nested inside interactive rows, lists, grids, or tabs.
    if name_low in ("bg", "background"):
        if _INTERACTIVE_PATH_RE.search(path_low):
            return False
        return True
    return False


_WIDGET_NAME_LABELS_EN: dict[str, str] = {
    "close": "Close", "close_button": "Close", "leader_pool_close": "Close",
    "back": "Back", "back_button": "Back", "cancel": "Cancel", "cancel_button": "Cancel",
    "ok": "OK", "okbutton": "OK", "confirm": "Confirm", "agree": "Accept",
    "agreeall": "Accept all", "decline": "Decline", "yes": "Yes", "no": "No",
    "apply": "Apply", "save": "Save", "save_game": "Save game", "load": "Load",
    "load_game": "Load game", "delete": "Delete", "remove": "Remove", "add": "Add",
    "rename": "Rename", "upgrade": "Upgrade", "repair": "Repair", "disband": "Disband",
    "disband_all": "Disband all", "dismantle": "Dismantle", "retrofit": "Retrofit",
    "merge": "Merge", "split": "Split", "transfer": "Transfer", "reinforce": "Reinforce",
    "home": "Home base", "home_base": "Home base", "go_to": "Go to", "goto": "Go to",
    "system_rename_button": "Rename system", "button_topbar_menu": "Pause menu",
    "button_topbar_help": "In-game help", "toggle_gotobox": "Quick system search",
    "toggle_mapmode_sectors": "Map mode: Sectors", "toggle_mapmode_hyperlanes": "Map mode: Hyperlanes",
    "toggle_mapmode_details": "Map mode: Details",
    "collapsed_arrow": "Expand or collapse section", "sector_edit_button": "Edit sector",
    "open_sector_view": "Open sectors view",
    "holdings_planet_owner_consumption_title_background": "Owner consumption",
    "goto_site": "Go to site", "zoom": "Focus", "refresh": "Refresh", "focus": "Focus",
    "focus_on": "Focus", "follow": "Follow", "patrol": "Patrol", "bombard": "Bombard",
    "orbital_bombardment": "Orbital bombardment", "return": "Return",
    "return_to_base": "Return to base", "stop": "Stop", "clear": "Clear",
    "clear_filter": "Clear filters", "clear_blocker": "Clear blocker", "reset": "Reset",
    "default": "Default", "sort": "Sort", "filter": "Filter", "prev": "Previous",
    "previous": "Previous", "next": "Next", "increase": "Increase", "decrease": "Decrease",
    "plus": "Increase", "minus": "Decrease", "expand": "Expand", "unexpand": "Collapse",
    "collapse": "Collapse", "auto_explore": "Auto explore", "auto_survey": "Auto survey",
    "auto_build": "Auto build", "auto_construct": "Auto construct",
    "auto_generate": "Auto generate", "auto_upgrade": "Auto upgrade",
    "auto_design": "Auto design", "build": "Build", "construct": "Build",
    "demolish": "Demolish", "destroy": "Destroy", "replace": "Replace",
    "enable": "Enable", "disable": "Disable", "toggle": "Toggle", "play": "Play",
    "continue": "Continue", "pause": "Pause", "resume": "Resume", "exit": "Exit",
    "quit": "Quit", "settings": "Settings", "options": "Options", "help": "Help",
    "info": "Information", "details": "Details", "research": "Research",
    "investigate": "Investigate", "leave": "Leave", "accept": "Accept", "reject": "Reject",
    "propose": "Propose", "offer": "Offer", "trade": "Trade", "colonize": "Colonize",
    "terraform": "Terraform", "resettle": "Resettle", "recruit": "Recruit", "hire": "Hire",
    "dismiss": "Dismiss", "assign": "Assign", "unassign": "Unassign", "random": "Random",
    "randomize": "Randomize", "reroll": "Reroll", "buy": "Buy", "sell": "Sell",
    "open": "Open", "show": "Show", "hide": "Hide", "lock": "Lock", "unlock": "Unlock",
    "mute": "Mute", "shuffle": "Shuffle", "volume": "Volume", "copy": "Copy",
    "create": "Create", "new": "New", "start": "Start", "done": "Done", "send": "Send",
    "vote": "Vote", "vote_yes": "Vote yes", "vote_no": "Vote no", "support": "Support",
    "oppose": "Oppose", "abstain": "Abstain", "elect": "Elect", "retreat": "Retreat",
    "embark": "Embark", "land": "Land", "survey": "Survey", "excavate": "Excavate",
    "explore": "Explore", "cloak": "Cloak", "passive": "Passive stance",
    "aggressive": "Aggressive stance", "evasive": "Evasive stance",
    "jump_drive": "Jump drive", "take_point": "Take point", "call_in_favors": "Call in favors",
    "put_on_market": "Put on market", "validate": "Validate", "observe": "Observe",
    "resign": "Resign", "tts": "Native TTS", "wiki": "Wiki", "move_capital": "Move capital",
    "local_saves": "Local saves", "cloud_saves": "Cloud saves", "cloud": "Cloud save",
    "cloud_save": "Cloud save", "ironman": "Ironman mode", "overwrite": "Overwrite",
    "edit": "Edit", "select": "Select", "policy": "Policy", "edict": "Edict",
    "decision": "Decision", "discoveries": "Discoveries", "new_design": "New design",
    "save_design": "Save design", "delete_design": "Delete design", "clear_design": "Clear design",
    "save_name": "Save name", "filename": "File name", "name": "Name", "search": "Search",
    "search_box": "Search", "add_claim": "Add claim", "remove_claim": "Remove claim",
    "priority_upwards": "Move up", "priority_downwards": "Move down",
    "up_arrow": "Move up", "down_arrow": "Move down", "inspect": "Inspect", "track": "Track",
    "pin_button": "Track project", "selected": "Open details",
    "view_site": "Open site", "scientist": "Assign scientist", "advisor_button": "Advisor",
    "toggle_topic": "Toggle topic", "play_track": "Play track", "disable_track": "Toggle track",
    "optiona": "Option A", "optionb": "Option B", "optionc": "Option C",
    "set_war_goal": "Set war goal", "open_catalog": "Open catalog",
    "open_diplomacy": "Open diplomacy", "open_espionage": "Open espionage",
    "open_fleet_manager": "Open Fleet Manager", "open_designer": "Open Ship Designer",
    "go_to_planet_view": "Open planet", "rename_button": "Rename",
    "empire_rename": "Rename empire", "colony_rename": "Rename colony",
    "starbase_rename": "Rename starbase", "federation_rename": "Rename federation",
    "alliance_rename": "Rename alliance", "army_rename": "Rename army",
    "filter_checkbox_default": "Show regular empires",
    "filter_checkbox_fallen_empire": "Show fallen empires",
    "filter_checkbox_primitive": "Show pre-FTL civilizations",
    "filter_checkbox_other": "Show other empires",
    "filter_checkbox_non_player": "Show AI empires only",
    "activate_council_agenda": "Activate council agenda",
    "activate_council_agenda_button": "Activate council agenda",
    "council_agenda_button": "Select council agenda",
    "early_activate_council_agenda": "Activate agenda early",
    "early_activate_council_agenda_button": "Activate agenda early",
    "assign_character_button": "Assign leader", "expand_leader_button": "Expand leader details",
    "hire_leader_button": "Hire leader", "dismiss_leader_button": "Dismiss leader",
    "ascension_perk_button": "Ascension perk slot", "tradition_adopt_button": "Adopt tradition",
    "category_adopt_button": "Adopt tradition tree",
    "set_rights_or_policy_button": "Rights and policies", "modify_button": "Modify species",
    "apply_template_or_uplift_button": "Apply template",
    "species_entry_expand": "Expand subspecies", "unlock_slot_button": "Unlock slot",
    "government_reform": "Reform government", "emergency_election_button": "Emergency election",
    "collapse_all_button": "Collapse all",
    "notification_checkbox": "Message notifications",
    "custom_tab_checkbox": "Custom Outliner tab",
    "planet_display_mode_spinner": "Planet display mode",
    "empire_relations": "Sort by relations",
    "planets": "Sort by planets",
    "power": "Sort by power",
    "alliance_federation": "Alliance or Federation",
    "ideology": "Sort by ideologies",
    "war_status": "War status",
    "war_status_fow": "War status",
    "selected_empire_flag": "Selected empire flag",
    "flag": "Flag",
    "close_patron_view": "Close Patron view",
    "species_name_button": "Sort by species name",
    "traits_button": "Sort by traits",
    "planet_button": "Sort by planet",
    "population_button": "Sort by population",
    "trait_points_button": "Trait points",
    "trait_picks_button": "Trait picks",
    "rights_button": "Rights",
    "set_default_rights_button": "Set default rights",
    "expand_all_button": "Expand all",
    "selected_species_home_planet_type_button": "Home planet type",
    "species_selection": "Species selection",
    "set_default": "Set default",
    "species_info_borders": "Species information",
    "edit_sector": "Edit sector",
    "delete_sector": "Delete sector",
    "create_vassal": "Create vassal",
}

_SPRITE_LABELS_EN: dict[str, str] = {
    "auto_explore": "Auto explore", "auto_survey": "Auto survey",
    "auto_construct": "Auto construct", "auto_build": "Auto build",
    "auto_upgrade": "Auto upgrade", "fleet_action_move": "Move",
    "fleet_action_attack": "Attack", "fleet_action_repair": "Repair",
    "fleet_action_upgrade": "Upgrade", "fleet_action_return": "Return",
    "fleet_action_stop": "Stop", "fleet_action_merge": "Merge",
    "fleet_action_split": "Split", "fleet_action_disband": "Disband",
    "fleet_action_patrol": "Patrol", "fleet_action_bombard": "Bombard",
    "fleet_action_follow": "Follow", "fleet_action_cloak": "Cloak",
    "fleet_action_jump": "Jump drive", "fleet_action_survey": "Survey system",
    "fleet_action_build_mining": "Build mining stations",
    "fleet_action_build_research": "Build research stations",
    "fleet_action_build_starbase": "Build outpost",
    "fleet_action_colonize": "Colonize", "fleet_action_excavate": "Excavate site",
    "fleet_action_assist_research": "Assist research",
    "fleet_action_land": "Land armies", "fleet_action_embark": "Embark armies",
    "fleet_action_home": "Home base", "fleet_action_passive": "Passive stance",
    "fleet_action_aggressive": "Aggressive stance", "fleet_action_evasive": "Evasive stance",
    "fleet_order_move": "Move fleet", "fleet_order_stop": "Stop fleet",
    "fleet_order_return": "Return to base", "fleet_order_attack": "Attack",
    "fleet_order_survey": "Survey system", "fleet_order_research": "Research project",
    "fleet_order_assist_research": "Assist research",
    "fleet_order_special_project": "Special project",
    "fleet_order_auto_explore": "Auto explore", "fleet_order_auto_construct": "Auto construct",
    "fleet_order_automate": "Automate fleet", "fleet_order_colonize": "Colonize",
    "fleet_order_build_mining_station": "Build mining station",
    "fleet_order_build_research_station": "Build research station",
    "fleet_order_build_observation_station": "Build observation station",
    "fleet_order_build_starbase_station": "Build starbase outpost",
    "fleet_order_build_military_station": "Build military station",
    "fleet_order_build_megastructure": "Build megastructure",
    "fleet_order_build_wormhole_station": "Build wormhole station",
    "fleet_order_build_terraforming_station": "Build terraforming station",
    "fleet_order_land_armies": "Land armies", "fleet_order_merge": "Merge fleets",
    "fleet_order_shipyard": "Go to shipyard", "fleet_order_set_home_base": "Set home base",
    "fleet_order_stance_aggressive": "Aggressive stance",
    "fleet_order_stance_evasive": "Evasive stance",
    "fleet_order_stance_passive": "Passive stance",
    "fleet_order_follow_friendlies": "Follow allied fleets",
    "fleet_order_rally_armies": "Rally armies", "fleet_order_mia_jump": "Emergency jump",
    "fleet_order_ground_support_selective": "Selective bombardment",
    "fleet_order_ground_support_indiscriminate": "Indiscriminate bombardment",
    "fleet_order_ground_support_armageddon": "Armageddon bombardment",
    "fleet_order_ground_support_raiding": "Raiding bombardment",
    "fleet_order_ground_support_pox": "Pox bombardment",
    "fleet_action_reinforce": "Reinforce fleet",
    "fleet_action_toggle_cloak": "Toggle cloak",
    "fleet_action_upgrade_station": "Upgrade starbase",
    "fleet_action_astral_jump": "Astral jump",
    "fleet_action_quantum_catapult": "Quantum catapult",
    "fleet_action_active_reconnaissance": "Active reconnaissance",
    "fleet_action_assist_detection": "Assist detection",
    "fleet_action_deselect": "Deselect", "fleet_action_new": "New fleet",
    "fleet_action_turn_into_merc": "Form mercenary enclave",
    "fleet_task_passive_observation": "Passive observation",
    "fleet_task_indoctrination": "Indoctrination",
    "fleet_task_covert_infiltration": "Covert infiltration",
    "fleet_task_covert_infiltration_action": "Covert infiltration",
    "fleet_task_technological_enlightenment_action": "Technological enlightenment",
    "fleet_task_specimen_collection": "Specimen collection",
    "fleet_task_planetfall": "Planetfall",
    "fleet_task_planetfall_action": "Planetfall",
    "fleetview_inspect_army": "Inspect army",
    "ship_designer": "Ship Designer", "settings": "Settings", "close": "Close",
    "plus": "Increase", "minus": "Decrease", "add": "Add", "remove": "Remove",
    "delete": "Delete", "rename": "Rename", "refresh": "Refresh",
    "zoom": "Focus", "focus": "Focus", "focus_on": "Focus", "goto": "Go to", "sort": "Sort",
    "filter": "Filter", "search": "Search", "locked": "Locked", "unlocked": "Unlocked",
}


_SORTED_SPRITE_LABELS_IT: tuple[tuple[str, str], ...] = tuple(
    sorted(_SPRITE_LABELS_IT.items(), key=lambda kv: len(kv[0]), reverse=True)
)
_SORTED_SPRITE_LABELS_EN: tuple[tuple[str, str], ...] = tuple(
    sorted(_SPRITE_LABELS_EN.items(), key=lambda kv: len(kv[0]), reverse=True)
)


def _translate_widget_name(name: str) -> str:
    raw = name.strip().lower()
    if not raw:
        return ""
    table = _WIDGET_NAME_LABELS_EN if is_english() else _WIDGET_NAME_LABELS_IT
    if raw in table:
        return table[raw]
    for suffix in ("_button", "_btn", "_checkbox", "_editbox", "_box", "_icon", "_tab", "button", "btn"):
        if raw.endswith(suffix):
            stem = raw[: -len(suffix)]
            if stem in table:
                return table[stem]
    return ""


def _translate_sprite(sprite_name: str | None) -> str:
    raw = (sprite_name or "").strip().lower()
    if not raw:
        return ""
    stem = raw[4:] if raw.startswith("gfx_") else raw
    for prefix in ("button_", "icon_", "btn_", "topbar_", "outliner_"):
        if stem.startswith(prefix):
            stem = stem[len(prefix) :]
    # Normalize internal '_button_' (e.g. fleet_order_button_survey -> fleet_order_survey)
    stem = stem.replace("_button_", "_")
    en = is_english()
    sp_table = _SPRITE_LABELS_EN if en else _SPRITE_LABELS_IT
    # Exact match BEFORE stripping _on/_off/_selected (preserves keys like focus_on)
    if stem in sp_table:
        return sp_table[stem]
    status_suffix = ""
    changed = True
    while changed:
        changed = False
        for tail in ("_large", "_small"):
            if stem.endswith(tail):
                stem = stem[: -len(tail)]
                changed = True
        if stem in sp_table:
            return sp_table[stem] + status_suffix
        if stem.endswith("_selected") and not status_suffix:
            stem = stem[: -len("_selected")]
            status_suffix = " (selected)" if en else " (attivo)"
            changed = True
        elif stem.endswith("_on") and not status_suffix:
            stem = stem[: -len("_on")]
            status_suffix = " (on)" if en else " (attivo)"
            changed = True
        elif stem.endswith("_off") and not status_suffix:
            stem = stem[: -len("_off")]
            status_suffix = " (off)" if en else " (disattivo)"
            changed = True
    if stem in sp_table:
        return sp_table[stem] + status_suffix
    sorted_items = _SORTED_SPRITE_LABELS_EN if en else _SORTED_SPRITE_LABELS_IT
    for key, label in sorted_items:
        if stem.endswith(key) or key == stem:
            return label + status_suffix
    parts = [p for p in stem.split("_") if p and not p.isdigit()]
    if not parts:
        return ""
    translated: list[str] = []
    for tok in parts:
        if en:
            if tok in _WIDGET_NAME_LABELS_EN:
                translated.append(_WIDGET_NAME_LABELS_EN[tok])
            elif tok in _TOKEN_TRANSLATIONS_IT:
                val = _TOKEN_TRANSLATIONS_IT[tok]
                if val:
                    translated.append(tok)
            else:
                return ""
        else:
            if tok in _TOKEN_TRANSLATIONS_IT:
                it_tok = _TOKEN_TRANSLATIONS_IT[tok]
                if it_tok:
                    translated.append(it_tok)
            else:
                return ""
    if not translated:
        return ""
    return " ".join(translated).capitalize()


def _fallback_noun(kind: WidgetKind) -> str:
    en = is_english()
    if kind == WidgetKind.BUTTON:
        return "Button" if en else "Pulsante"
    if kind == WidgetKind.CHECKBOX:
        return "Checkbox" if en else "Casella"
    if kind == WidgetKind.EDITBOX:
        return "Text field" if en else "Campo di testo"
    if kind == WidgetKind.SPINNER:
        return "Selector" if en else "Selettore"
    if kind == WidgetKind.SCROLLBAR:
        return "Slider" if en else "Cursore"
    if kind == WidgetKind.DROPDOWN:
        return "Dropdown" if en else "Menu a tendina"
    return "Control" if en else "Controllo"


def resolve_widget_label(
    widget: RawWidgetNode,
    *,
    fallback_index: int = 1,
    sibling_text: str = "",
    sprite_label: str = "",
) -> str:
    """Resolve the clearest Italian label for any widget without emitting raw English identifiers."""
    if widget.kind != WidgetKind.EDITBOX:
        txt = _clean_text(widget.text)
        if txt:
            return txt
    sib = _clean_text(sibling_text)
    if sib:
        return sib
    translated = _translate_widget_name(widget.name)
    if translated:
        return translated
    sp_lbl = _clean_text(sprite_label)
    if sp_lbl:
        return sp_lbl
    sp_it = _translate_sprite(widget.sprite_name)
    if sp_it:
        return sp_it
    return f"{_fallback_noun(widget.kind)} {fallback_index}"
