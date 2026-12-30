# Changelog — StellarisAccess

Tutte le modifiche rilevanti di **StellarisAccess** sono documentate in questo file.
Target verificato: **Stellaris `4.6.2 (9281) Corona Borealis`** (Build Steam `27144646`), NVDA `2023.1+` (testato su `2026.3.3`).

## [2.0.0] — 2026-12-30 (Fase 8 Lotto 5: 13 Viste Semantiche Sistema/Meta Fascia A, Hardening Live 100+ Anni e Completamento Promozione Fascia B a A)

### Aggiunto
- **Sistema Tastierino Numerico tematico a 4 livelli (solo con Bloc Num acceso, `numpad_keymap.py`)**: `66` binding attivi esclusivamente a Bloc Num acceso (`AppModule.getScript`), lasciando il tastierino 100% nativo a NVDA con Bloc Num spento, rimuovendo `Shift+Numpad` (instabile con `kbdclass` su Windows), evitando il rischio `Ctrl+Alt+Canc` su `Control+Alt+Numpad .` ed eliminando ogni conflitto con `clipboardEnhancement`. Livello 1 navigazione/lettura/pausa (`Numpad 0` pausa o attiva, `1/3` salto di 5 voci, `+`/`-` velocità nativa); Livello 2 `Control+Alt+Numpad` azioni estese finestra e cronologia (`7/1` inizio/fine, `4/6` 5 passi, `8/2` scorri elenco, `9/3` schede, `5` dove sono, `0` indietro, `Invio` clic destro, `/` aiuto contestuale, `*` Navigatore Rapido, `-`/`+` cronologia annunci; `.` lasciato vuoto); Livello 3 `Alt+Numpad` schermate e letture HUD; Livello 4 `Control+Numpad` (`1..9` vai a segnalibro, `0` elenco segnalibri, `.` salvataggio rapido) e `NVDA+Numpad` (`1..9` salva segnalibro, `0` parcheggia cursore). Aiuto generale, impostazioni e conferma primaria restano sulle scorciatoie principali. Aggiornati Aiuto Generale (`NVDA+H`), Aiuto Contestuale (`Alt+Shift+H`), IT/EN e documentazione utente.
- **Hardening finale pre-release (`announcement_feed.py`, `controller.py`, `message_reader.py`, `localisation_loader.py`, `oldgui_reader.py`, viste Fascia A)**: eliminato il falso ri-annuncio in fase di chiusura notifica (`OBS-F8-09`) e il flicker Z-order di `1` frame tramite memoria recente su `item_id` (`OrderedDict`, cap `64`); estratto `process_hud_feed_tick` (registrando tutte le notifiche simultanee in cronologia senza perderle e liberando margine in `controller.py`); estratta la formattazione `CMessage` in `message_reader.py` (liberando margine in `localisation_loader.py`); aggiunta guardia `_is_idle_tutorial_docked`; rifinite `databank_window` (`OBS-F8-03`), `home_base_view` (`OBS-F8-04`), `credits` (`OBS-F8-05`) e `galaxy_view` (`OBS-F8-01`).
- **Fix dalla simulazione live `100+` anni (`2268` fino a `2324.01.01`, `message_reader.py`, `localisation_loader.py`, `ingame_hud_view.py`, `market_view.py`, `quicksave_flow.py`)**: filtro chiavi grezze minuscole (`factions.2000.desc_type`), rimozione preventiva dei token `$LEFT_CLICK_...$` prima dell'espansione e fail-closed su scope non risolti `[...]` in notifiche e avvisi HUD (`AN-F8-11`, `AN-F8-12`); eliminazione di `.,` e `..` in `format_alerts_summary` preservando `...` (`OBS-F8-10`); inclusione suffisso `"_cap"` in `_RELEVANT_SUFFIXES` per `$spiritualism_cap$` e simili (`OBS-F8-11`); nome risorsa selezionata sui pulsanti acquisto/vendita di `market_view` (`OBS-F8-12`); singolo retry automatico di `VK_ESCAPE` in `wait_pause` (`AN-F8-13`), singolo retry `pause:resume`, timeout `8.0 s` dopo `save_confirmed=True` e annuncio onesto `quicksave_partial` in `wait_resume` (`OBS-F8-13`).
- **Fix notifiche HUD reali (`message_reader.py`, `oldgui_schema.json`, `localisation_loader.py`, `oldgui_reader.py`)**: eliminato il fallback `"Nuova notifica: Notifica 1."` dovuto alla lettura errata di `CButton+0x28` (`CWindow*` anziché `CMessage*`). Ora la catena observer `CButton+0xd8` viene risolta fail-closed (`[cmsg+0xc00] == parent_win`) leggendo `CMessageType`, `desc_key`, variabili `$TOKEN$` ed `extra_text`, con fallback Tier 2 su sprite `message_icon` e indice dinamico di `common/message_types/*.txt` (`437` tipi). ID notifiche reso stabile per istanza (`message_<addr>`) eliminando i falsi ri-annunci in `FeedDiffTracker` quando scade una notifica più vecchia.
- **Fix blocco `galactic_community_button_window` su `maingui` (`oldgui_reader.py`)**: scoperto durante il collaudo live su `2264.01.01` che `galactic_community_view_offset (0xD08)` punta al pulsante HUD persistente delle proposte non lette (`galactic_community_button`). Aggiunta guardia in `_apply_active_and_coverage` che impedisce al solo pulsante HUD chiuso di coprire `maingui`, lasciando attiva la vera finestra Comunità Galattica quando è aperta.
- **Fix stabilità console di debug e MainThread NVDA (`action_executor.py`, `overlay_flow.py`, `atlas_flow.py`, `controller.py`, `stellaris.py`)**: `send_key_vk` eseguito in modo asincrono su worker thread con attesa rilascio modificatori (`async_mode=True`), guardia esplicita `guard_console_open` con annuncio periodico `notify_console_nav_passthrough` quando la console di debug è aperta (eliminando lo stato ibrido bloccato) e backoff polling ammorbidito su viste pesanti come `planet_view`.
- **Salvataggio rapido con un solo tasto (`Control+S`, `quicksave_flow.py`)**: apre automaticamente il Menu di Pausa, clicca su `Salva Partita`, conferma `Salva` (gestendo eventuali avvisi di sovrascrittura), richiude i menu e conferma l'avvenuto salvataggio con un breve effetto sonoro ascendente (rispettando `earcons_enabled` ed `earcon_volume`) più annuncio vocale. Protezioni fail-closed su menu principale, Ironman, console di debug ed eventi/dialoghi attivi.
- **Nuovo modulo semantico dedicato bilingue IT/EN (`system_meta_views.py`)**: promosse da Fascia B a Fascia A con sezioni strategiche e riepiloghi `Ctrl+R`: `endscreen`, `endscreen_alt`, `advisor_window`, `tutorial_mission_window`, `tutorial_mission_window_docked`, `focus_completed`, `focus_progression`, `databank_window`, `musicplayer`, `bottombar_help_menu`, `startup_info_view`, `additional_content`, `credits`.
- **Hardening thread-safety auto-updater (`update_manager.py`)**: annunci vocali e dialogbox di aggiornamento eseguiti sempre sul main thread `wx.CallAfter` con ricontrollo `_is_active()`.
- **Completamento Fase 8 (`v1.9.1` - `v2.0.0`)**: boot pulito, annuncio versione, controllo aggiornamenti GitHub Releases e promozione semantica di tutte le 60 viste Fascia B a Fascia A.

## [1.9.5] — 2026-12-29 (Fase 8 Lotto 4: 11 Viste Semantiche DLC e Selezione Impero Fascia A)

### Aggiunto
- **Nuovo modulo semantico dedicato bilingue IT/EN (`dlc_expansion_views.py`)**: promosse da Fascia B a Fascia A con sezioni strategiche e riepiloghi `Ctrl+R`: `astral_rift_view`, `cosmic_storm_visible_view`, `the_tempest_invocator_relic_view`, `synaptic_lathe_view`, `ship_designer_creatures`, `waystation_view`, `waystation_network_view`, `ideologies_view`, `ideology_editor_view`, `select_new_tenet_view`, `country_select_view`.

## [1.9.4] — 2026-12-29 (Fase 8 Lotto 3: 13 Viste Semantiche Priorità 3 Fascia A)

### Aggiunto
- **Nuovi moduli semantici dedicati bilingue IT/EN (`megastructure_shroud_views.py`, `diplomacy_advanced_views.py`)**: promosse da Fascia B a Fascia A con sezioni strategiche e riepiloghi `Ctrl+R`: `megastructure_view`, `megastructure_selection`, `the_shroud`, `slave_pool_view`, `ambient_object_view`, `destination_selection`, `federation_creation_view`, `federation_switch_type_view`, `diplomatic_favors_view`, `alliance_view`, `proxy_war_view`, `contract_selection_view`, `contract_accept_view`.

## [1.9.3] — 2026-12-29 (Fase 8 Lotto 2: 15 Viste Semantiche Priorità 2 Fascia A)

### Aggiunto
- **Nuovi moduli semantici dedicati bilingue IT/EN (`empire_mod_views.py`, `fleet_extra_views.py`)**: promosse da Fascia B a Fascia A con sezioni strategiche e riepiloghi `Ctrl+R` dedicati: `manual_resettlement_view`, `sector_edit_view`, `sector_resources_transfer_view`, `species_mod_window`, `species_mod_apply_window`, `government_mod_window`, `category_policies_view`, `envoy_selection_view`, `ship_designer_role_selection`, `ship_view`, `ship_design_view`, `army_view`, `home_base_view`, `fleet_action_view` (con `ship_designer_view` già dedicato).

## [1.9.2] — 2026-12-29 (Fase 8 Lotto 1: 9 Viste Semantiche Priorità 1 Fascia A)

### Aggiunto
- **Nuovi moduli semantici dedicati bilingue IT/EN (`anomaly_archaeology_views.py`, `savegame_election_views.py`, `diplomacy_trade_views.py`)**: promosse da Fascia B a Fascia A con sezioni strategiche e riepiloghi `Ctrl+R` dedicati: `anomaly_view`, `archaeology_view`, `savegame_view`, `election_view`, `democratic_election_view`, `leader_view`, `trade_view`, `diplomacy_incoming_view`, `diplomacy_voting_view`.

## [1.9.1] — 2026-12-29 (Fase 8 Lotto 0: Avvio Pulito, Annuncio Versione e Auto-Updater GitHub Releases)

### Aggiunto e Corretto
- **Soppressione falso `READ_ERROR` al caricamento (`update_model.py`, `controller.py`)**: `BootGraceTracker` (`60 s`) sopprime `invalid_g_pGui` prima del primo stato `READY` durante lo splash screen di Stellaris; continua ad annunciare regolarmente eventuali errori dopo il timeout di grazia o dopo il primo `READY`.
- **Annuncio versione e auto-updater asincrono GitHub Releases (`update_model.py`, `update_manager.py`, `settings_model.py`, `nvda_settings.py`, `settings_dialog.py`)**: all'avvio annuncia `"StellarisAccess versione X.Y.Z"` e (se abilitato in Impostazioni `Alt+Shift+S`, default attivo) verifica in background l'ultima release pubblica su `Nemex81/StellarisAccess` con timeout `4.5 s`, dialogbox accessibile Sì/No/Ignora, controllo HTTPS/manifest/SHA-256, installazione atomica `AddonBundle` e riavvio automatico di NVDA senza chiudere Stellaris.

## [1.9.0] — 2026-12-29 (Fase 7: Stabilità, Fallback Eventi/Dialoghi e Aiuto Generale Categorizzato)

### Aggiunto
- **Aiuto Generale categorizzato a due livelli (`help_catalog.py`, `overlay_flow.py`, `controller.py`, `stellaris.py`)**: `NVDA+H` / `Alt+H` apre ora l'elenco categorie con nome e conteggio comandi per categoria (`help:global:categories`). `Su`/`Giù` scorre, `Freccia Destra`/`Invio` entra nella categoria selezionata, `Freccia Sinistra` esce riposizionandosi sulla stessa categoria, `Escape` e `Backspace` fungono da Indietro (dall'elenco categorie chiudono l'aiuto). Dentro una categoria, `Freccia Destra` mantiene la voce corrente segnalando che non ci sono sottomenù disponibili. `Backspace` fuori dall'aiuto passa nativamente al gioco senza interferenze su campi di testo o console.
- **Fallback Z-order ancorato per le 14 varianti evento (`oldgui_schema.json`, `oldgui_reader.py`)**: estesa la rilevazione di `_read_event_window` a `option_button`, `hire_leader_button` e `dismiss_leader_button` esclusivamente se ancorati nello stesso intorno Z-order a marcatori specifici di evento (`alien_message`, `alien_message_background`, `confirm_button`, `hire_leader_button`, `dismiss_leader_button`, `speech_replay_button`, `tts_button`), escludendo gli indirizzi appartenenti ad altre finestre note.

### Corretto
- **Stop flood log in stato `detached` (`telemetry.py`)**: i poll ripetuti in stato non-`READY` vengono ora registrati solo al cambio di stato o come heartbeat ogni `60 s` (con contatore `suppressed=N`), con log `INFO` di recupero al rientro in `READY`, preservando `polls_total` e la diagnostica reale.
- **Hardening `popup_dialog` e priorità `rename_dialog` (`oldgui_reader.py`)**: `_read_popup_dialog_window` estende automaticamente la scansione della coda Z-order da `40` a `80` nodi se non trova match nei primi `40`; `_apply_active_and_coverage` assegna `tier = 3` anche per `win.name` (oltre a `win.source`) così dialoghi scoperti via `dynamic_overlay` come `rename_dialog` prevalgono sulle viste sottostanti.
- **Fix emersi dalla simulazione live (`oldgui_reader.py`, `generic_view_builder.py`, `widget_labels.py`, `localisation_loader.py`)**: `popup_dialog`/`popup_view` promossi a `tier = 4` e `pause_menu`/`settings_view` a `tier = 3` (evita che `event_window` intercetti clic dietro al menu di pausa senza coprire i dialoghi di conferma); opzioni `/options_box/row_N/text` di Primo Contatto, Archeologia e Fenditure Astrali promosse a `BUTTON` cliccabili; etichette bilingue per `pin_button` e `selected` in `situation_log`; corretta risoluzione del segnaposto ordinale `Cª`/`C°` nei nomi flotta `%SEQ%` (`1ª Flotta` invece di `Cª Flotta 1`).

## [1.8.6] — 2026-12-28 (Stabilità Finestre Evento: Anti-Flicker Z-Order, Avviso Console e Controlli Accessori)

### Corretto e Migliorato
- **Anti-flicker `event_window` (`oldgui_reader.py`, `window_readout.py`)**: aggiunto retry breve (`2` tentativi da `6ms`) su lettura array Z-order vuoti a metà frame in `_read_zorder_map_with_vtables`; aggiunta validazione diretta fail-closed sui puntatori dei pulsanti dell'ultimo evento visto (`_last_event_cache`, azzerata appena `visible == 0` o cambia PID); aggiunta deduplica sulla firma completa `(titolo, descrizione, opzioni)` per `2.5s` in `announce_view_change` per eliminare ri-annunci `CRITICAL` ripetuti dello stesso evento senza ritardare eventi nuovi.
- **Avviso esplicito console di debug aperta su evento (`window_readout.py`)**: quando un evento è annunciato o riletto con `Ctrl+R` / `Numpad /` mentre la console di debug di Stellaris è aperta (`console_open=True`), aggiunge il promemoria bilingue IT/EN di premere backslash o `Escape` per chiuderla prima di rispondere.
- **Copertura pulsanti accessori negli eventi letti via Z-order (`oldgui_reader.py`)**: estesa la scansione Z-order di `_read_event_window` per includere il testo `alien_message` e i pulsanti accessori specifici degli eventi (`focus_button`, `tts_button`, `speech_replay_button`, `message_settings_button`, `event_chain_goto_button`, `situation_goto_button`), escludendo gli indirizzi già appartenenti ad altre finestre note e mantenendo il solo `event_option_button` nel fallback Z-order per zero falsi positivi.

## [1.8.5] — 2026-12-28 (Fase 6 Lotto 5: Governo, Consiglio Agende, Editti, Leader, Tradizioni, Diplomazia, Guerra, Scoperte, Esplorazione e Motore Generico)

### Aggiunto e Migliorato
- **Consiglio di Governo e Menu Impero (`government_view.py`)**: estratto il contenuto del pannello secondario agende/seggi (`choose_agenda_view`, `choose_council_slot_view`) in `"Pannello Secondario"` sopra `gov:side:close` con `focus_key="council_view:side"` vs `"council_view:main"`; aggiunto `hint=desc` su `empire:open:*` (mantenendo `announce_value=False`).
- **Motore Generico (`generic_view_builder.py`)**: aggiunto `enrich_generic_items_hints` con guardie `enabled`/`clipped`/distruttive; `announce_value=True` e hint sui `WidgetKind.DROPDOWN`; parametro `info_first: bool = False` (default invariato); opzioni `/expanded` portate in cima con `focus_key=f"{vid}:dropdown"`.
- **Editti, Leader, Tradizioni, Diplomazia, Guerra, Scoperte ed Esplorazione (`edicts_policies_view.py`, `leaders_traditions_view.py`, `diplomacy_view.py`, `federation_war_view.py`, `discoveries_view.py`, `exploration_views.py`, `politics_extra_views.py`, `megastructure_system_views.py`)**: preservate sezioni di `edicts_view` e filtro `filters` di `galaxy_view`; aggiunto `focus_key` in `traditions_view`; `info_first=True` sulle viste narrative di esplorazione/proposte/guida; `announce_value=True` e hint sicuri su tutti i controlli (senza mascherare azioni distruttive come `cull`/`disband`/`surrender`).
- **Manuale Giocatore (`docs/manuale_utente/README.md`)**: aggiornato a `v1.8.5` in formato lineare italiano NVDA-friendly con tutte le scorciatoie e opzioni Fase 5 Lotto 6 e Fase 6.

### Corretto (Micro-patch e Verifica E2E Live `v1.8.5`)
- **Tradizioni (`leaders_traditions_view.py`)**: propagato `clipped=bool(btn.clipped)` sulle schede `trad:tab:traditions` e `trad:tab:crisis` in `_build_traditions_overview_view` (chiusura ultima nota minore audit Lotto 5).
- **Ripristino overlay dopo chiusura Aiuto (`overlay_flow.py`, `controller.py`)**: in `close_help_overlay`, ripristinato `fallback` (`_help_return_view`, esclusi `help:global`/`help:context`) quando `_empire_menu_mode`, `_atlas_mode` o `_system_bodies_mode` è attivo; in `apply_settings(..., rebuild_view=True)`, ricostruito `_help_mode` prima di `_empire_menu_mode` preservando la vista di ritorno originale per evitare loop nella vista aiuto.
- **Chiusura pannello laterale pianeta fuori viewport (`planet_view.py`)**: quando `planet_view/side_bar_window/close` è mancante, disabilitato, clippato o fuori dal viewport (es. `x=1556` su `1536×864`, dove Stellaris `4.6.2` ignora `Escape`), `planet:sidebar:close` ricade sul pulsante toggle abilitato e non clippato dentro il viewport (`decisions_button`, `terraform_button`, `designation_button`, `automated_development_button`), propagando `clipped` e sopprimendo `hint` se disabilitato/clippato.
- **Impostazioni in partita (`oldgui_schema.json`, `oldgui_reader.py`)**: aggiunto offset `pause_settings_view_offset` (`0xA8` su `CPauseMenu`), rendendo visibile `settings_view` aperto dal Menu di Pausa con pre-check visibilità fail-closed su `read_u8 -> None`.
- **Sicurezza pulsanti eliminazione (`generic_view_builder.py`)**: anteposto `Elimina:` / `Delete:` ai pulsanti riga `delete`/`delete_button`/`remove_button` privi di parola distruttiva (es. `savegame_view:row:*:delete` che mostrava solo il nome salvataggio), escludendo `rimuovi`/`remove` dal doppio prefisso; si attivano così automaticamente l'avviso di azione irreversibile e il blocco delle scorciatoie `Alt+1..0`.
- **Designazione Colonia (`planet_view.py`)**: esposto `planet:action:designation` (`designation_button`) nella scheda pianeta subito prima di `planet:action:automation`.
- **Rifinitura finale da audit live (`navigation.py`, `edicts_policies_view.py`, `fleet_manager_view.py`, `ingame_hud_view.py`, `widget_labels.py`, `leaders_traditions_view.py`, `interaction_flow.py`, `controller.py`, `planet_view.py`)**:
  - Fallback `(section, kind)` / `section` in `NavigationState.apply_view()` (esclusi `event_window`/`popup_dialog`) quando un `item_id` viene sostituito in-place (es. `tech:change:*` → `tech:choose:*`).
  - Titolo/focus `building_details_window` (*Dettagli Edificio*) e chiusura sicura fuori viewport (`try_close_offscreen_planet_sidebar` via `click_client(..., repeat=2)` su `decisions_button` visibile, con guardie `enabled` e `w.visible`, ripristino cursore `36/36`).
  - `clip_kwargs` e hint bilingui mancanti in `edicts_policies_view.py` (`collapse_all`, categorie, politiche, opzioni) e `fleet_manager_view.py` (`reinforce_all`, `create_new_fleet`); `focus_key` separato `leaders_view:pool` / `leaders_view:main` in `leaders_traditions_view.py`.
  - Etichette bilingui selettive e hint su `7` pulsanti utili di `main_bottom` (`system_rename_button`, `button_topbar_menu`, `button_topbar_help`, `toggle_gotobox`, `toggle_mapmode_sectors`/`hyperlanes`/`details`, con propagazione `clipped`) e `4` etichette + hint protetti sulle schede `planet_view` `2–5` (`collapsed_arrow`, `sector_edit_button`, `open_sector_view`, `holdings_planet_owner_consumption_title_background`).

## [1.8.4] — 2026-12-28 (Fase 6 Lotto 4: Eventi, Ricerca Scientifica, Flotte, Gestore Flotte, Progettista Navi, Basi Stellari e Combattimento)

### Aggiunto e Migliorato
- **Ricerca Scientifica (`technology_view.py`)**: aggiunto `focus_key` separato (`overview`, `select`, `researched`), stato `checked` booleano sulle schede `tech:res_tab:*` e hint bilingui con guardia `enabled`.
- **Flotte e Gestore Flotte (`fleet_view.py`, `fleet_manager_view.py`)**: emesso `"Ordini Rapidi"` prima di `"Navi della Flotta"`, stabilizzati gli ID di `fleet:chk:*` e `fleet:order:*`, aggiunto `focus_key` separato per il pannello aggiunta modelli, `announce_value=True` su modelli/template e hint sicuri (senza mascherare `disband`).
- **Progettista Navi e Basi Stellari (`ship_designer_view.py`, `starbase_view.py`)**: spostati gli avvisi in `"Avvisi Progetto"` per non bloccare `Tab` sulle statistiche, aggiunto `focus_key` separato sul pannello laterale di `starbase_view`, `announce_value=True` su slot/moduli/code e hint `Alt+Sinistra`/`Alt+Destra`.
- **Eventi e Combattimento (`event_view.py`, `combat_view.py`)**: aggiunti hint bilingui con guardia `enabled`, prefisso `Alleati`/`Nemici` sulle perdite in `combat_stats_view` quando noto dal percorso e hint sicuri sulla ritirata FTL.

## [1.8.3] — 2026-12-28 (Fase 6 Lotto 3: Pianeta 4.6.2 + 9 Sotto-Finestre, Mercato, Scambi Mensili, Espansione, Colonizzazione e Reinsediamento)

### Aggiunto e Migliorato
- **Scheda Pianeta e `9` pannelli laterali (`planet_view.py`)**: aggiunto `focus_key="planet_view:main"` e `focus_key=f"planet_view:{panel_key}"` per isolare la memoria di focus; raggruppate per `/row_\d+` le voci degli `8` pannelli laterali diversi da `decisions_window`; spostate le istruzioni `planet:queue:*` da `value` a `hint`; aggiunti hint su schede, costruzione distretti, decisioni, terraformazione, automazione e navigazione `Alt+Sinistra`/`Alt+Destra`.
- **Mercato e Scambi Mensili (`market_view.py`)**: abilitato `announce_value=True` sulle risorse `market:res:*` (scorta corrente), esposto `checked=btn.checked` sulla direzione attiva `monthly_trade:buy`/`sell` e aggiunti hint su azioni, spinner e conferma (`Ctrl+Invio`).
- **Espansione e Colonizzazione (`expansion_planner_view.py`)**: abilitati `announce_value=True` e `clip_kwargs` su `exp:planet:*` e `col:source:*`, preservata la priorità `zoom_to_planet`, spostata la descrizione di `col:action:confirm` in `hint` (`Ctrl+Invio`) e aggiunti hint su filtri/ordinamento/automazione.
- **Reinsediamento, Settori e Tornio Sinaptico (`resettlement_economy_views.py`)**: abilitato `announce_value=True` sui `DROPDOWN` con valore e aggiunti hint contestuali su pulsanti, checkbox e campi di testo.
- **Fix chiusura pannello laterale fuori viewport (`interaction_flow.py`, `controller.py`)**: quando un pulsante di chiusura/annullamento (`planet:sidebar:close`, ecc.) cade oltre i bordi del viewport (es. `x=1556` su `1536×864`), sia `Invio` sia `Escape` (`go_back()`) ricadono automaticamente su `Escape` nativo invece di cliccare nel vuoto.

## [1.8.2] — 2026-12-28 (Fase 6 Lotto 2: Menu, Setup, Creazione Impero, Dialoghi, HUD, Outliner e Atlante)

### Aggiunto e Migliorato
- **Stato scheda attiva in `settings_view`**: impostato `checked` booleano sulle `5` schede (`Grafica`, `Audio`, `Gioco`, `Messaggi e Avvisi`, `Accessibilità`) con hint dedicati su ricerca, filtri, `Applica` (`Ctrl+Invio`) e `Ripristina`.
- **Righe salvataggio cliccabili in `loadgame_view`**: raggruppati i testi sciolti per coordinata Y in `VirtualItemKind.BUTTON` (`load_row:{ridx}`, `announce_value=True`) con hint per selezione e `Ctrl+Invio` carica.
- **Memoria focus separata (`focus_key`)**: distinta in `game_setup` (`game_setup:empires` vs `game_setup:galaxy`) e in `empire_creation` (`empire_creation:categories` vs `empire_creation:editor`).
- **Dati primari parlati e hint di dominio**: abilitato `announce_value=True` su `atlas:sys:*`, `atlas:hl:*`, `atlas:body:*`, `atlas:bm:open:*` (`galaxy_atlas.py`); spostate le descrizioni di `sysbody:action:*` e `atlas:action:*` in `hint`; aggiunti hint mirati su `frontendgui`, `pause_menu`, `popup_dialog`, `maingui`/`start_screen`, `outliner`/`outliner_options`, `gotobox`; allineato `_smart_close_map["savegame_view"]`.

## [1.8.1] — 2026-12-28 (Fase 6 Lotto 1: Motore Scorciatoie Dirette Controlli e Suggerimenti Ritardati)

### Aggiunto
- **Motore universale scorciatoie dirette (`shortcut_flow.py`, AST-pure)**: arricchimento automatico e idempotente di `VirtualItem.shortcut` e `VirtualItem.hint` su tutte le viste (`builder.py`, `empire:menu`, `system_bodies`, `outliner`, `atlas:*`).
- **Nuovi comandi rapidi in-finestra (`stellaris.py`, `<= 250` righe, `nvda.po`/`.mo`)**: `Alt+1..9`/`Alt+0` (controlli prioritari `1..10`, escludendo azioni distruttive), `Ctrl+Tab`/`Ctrl+Shift+Tab` e `Alt+Shift+1..9` (cambio diretto schede), `Ctrl+Invio` (conferma primaria), `Ctrl+F` (campo ricerca o Navigatore Rapido), `Alt+Sinistra`/`Alt+Destra` (entità omologa precedente/successiva).
- **Suggerimenti e combinazioni tasti ritardati (`nvda_speech.py`, `speech_pipeline.py`, `settings_model.py`)**: singolo `wx.Timer` one-shot riutilizzabile in `NvdaSpeechSink` con accodamento Braille protetto (`coalesce_braille=True`), cancellazione immediata su movimento cursore/azioni/silenzio/cambio finestra/console/chiusura/perdita focus, interruttore `announce_control_hints: bool = True` in Impostazioni (`Alt+Shift+S`) e pausa condivisa con `tooltip_wait_ms`.
- **Memoria focus per sotto-finestre (`models.py`, `navigation.py`, `window_readout.py`)**: aggiunto `VirtualView.focus_key` / `memory_key` e `last_change_kind = "subview"`.
- **Help Contestuale Dinamico (`help_catalog.py`)**: nuova sezione `Scorciatoie Dirette Controlli` con tutte le combinazioni attive della vista corrente e relative descrizioni.

## [1.8.0] — 2026-12-28 (Fase 5 Lotto 6: Lettura Contestuale a 3 Livelli, Ctrl+R e Opzione Impostazioni)

### Aggiunto
- **Lettura automatica contestuale a `3` livelli (`window_readout.py`)**:
  - **Livello 1** (dialoghi, eventi, popup, `context_orders`, `gotobox`, `start_screen`, `pause_menu`, `rename_dialog`): annuncia titolo, contenuto principale integrale, riepilogo controlli/scelte e tasti rapidi essenziali.
  - **Livello 2** (finestre gestionali complesse, overlay e viste generiche): annuncia titolo, sintesi di stato (`format_view_summary`), sezioni/controlli principali e tasti rapidi da `help_catalog.get_context_short_hints()`.
  - **Livello 3** (aggiornamenti interni `title`/`subtitle` sulla stessa vista): annuncia solo l'aggiornamento sintetico senza ripetere la lista dei tasti rapidi, con debounce `0.6s` su `gotobox`.
- **Anti-spam e classificazione cambi (`navigation.py`)**: nuovo helper puro `normalize_volatile_label()` (esclude `event_window` e `gotobox` per preservare eventi distinti e conteggi risultati in tempo reale) e proprietà `last_change_kind` (`"view"`, `"title"`, `"subtitle"`, `""`); il parcheggio automatico cursore si attiva ora solo su `"view"`.
- **Comando universale `Ctrl+R` (`stellaris.py`, `help_it.py`, `help_en.py`)**: affiancato a `Numpad /` su `script_readSummary` (`0` righe aggiunte in `stellaris.py`) e coperto su tutte le viste tramite `format_view_summary` in `hud_readout_flow.py` (inclusi `fleet_view`, `outliner`, `gotobox`, `settings_view`, `frontendgui`, `loadgame_view`, `pause_menu`, `start_screen`, `context_orders`, `empire:menu`, `help:global`, `help:context`, `ship_designer_role_selection` e `rename_dialog`).
- **Opzione `auto_read_window_content` in Impostazioni (`Alt+Shift+S`)**: casella persistita in `config.conf["stellarisAccess"]` (default `True`); se disattivata annuncia solo l'header sintetico sulle finestre non-evento, mantenendo `event_window` sempre `CRITICAL`.

### Verificato
- Chiusura completa della Fase 5 (`Lotti 1–6`) con suite `unittest` aggiornata, purezza AST e pacchetto `dist/stellaris-1.8.0.nvda-addon`.

## [1.7.2] — 2026-12-28 (Fase 5 Lotti 1–5: Bonifica Completa Playtest Cieco)

### Corretto
- **Lotto 1 — Ricerca Scientifica, Tradizioni e Opzioni Outliner**: ripristinati i 3 slot ricerca in `technology_view`, corretto il sottotitolo di `Scegli Tecnologia`, distinte `traditions_alt` e `traditions_view` con perk localizzati e 8 slot ascensione numerati, e ripristinata la vista `outliner_options_window`.
- **Lotto 2 — Nuova Partita (`game_setup`) e `start_screen`**: convertita la lista imperi in `BUTTON` reali con clipping Y, corretti DLC/scrollbar/`Tipo di Crisi: Casuale`/`Vicini Avanzati`/`Precursori`, stato attivo delle schede (`VirtualItemKind.TAB`), lettura `COverlappingElementsBox` (`ethics`/`civics`/`traits`), rimosso il bleed `hud:bottom:` da `start_screen` e spostati `savegame_view`/`loadgame_view` a `tier=2`.
- **Lotto 3 — Flotte, Pianeta `4.6.2`, Mercato e Consiglio di Governo**: esposto `sprite_name` in diagnostica, tradotti tutti gli ordini rapidi di `fleet_view` (incl. `Crea enclave mercenaria`) e `Escape` dedicato, supportati gli slot edifici multi-zona `4.6.2` e la scheda `Armate` su `planet_view`, ripristinati i nomi reali delle 5 risorse in `market_view`, e introdotto il parser dedicato di `council_view` con tratti `leader_trait_*` localizzati, avanzamento agenda e `Fondo Editti`.
- **Lotto 4 — Outliner, Atlante/`gotobox`/`system_bodies`, Viste Impero, `starbase_view` e `TAB` uniformi**: ripuliti i prefissi localizzati post `DT-1` in `outliner_view`, aggiunta chiusura deterministica `gotobox` e guardie su `system_bodies` con `announce_value` opt-in e hint `0` corpi, rimossi `Pulsante N` e leak in `galaxy_view`/`leaders_view`/`species_view`/`expansion_planner_view`/`fleet_manager_view`/`ship_designer_view`, corretto il conteggio coda e il pulsante `Potenzia Base Stellare` in `starbase_view`, e uniformate tutte le schede a `VirtualItemKind.TAB` con `active_tab_id`.
- **Lotto 5 — Deduplica Testuale, Retry `CCheckBox` e ID Stabili `hud:bottom:`**: aggiunta deduplica allowlist sicura IT/EN in `text_cleaner.py` e rimozione prefissi duplicati in `technology_view`, `fleet_view`, `fleet_manager_view`, `planet_view`, `market_view` e `leaders_view`; estratto `retry_checkbox_poll_if_needed` in `interaction_flow.py` (retry singolo su `checked is None` transitorio senza alterare il contratto fail-closed di `oldgui_reader.py`, riducendo `controller.py` a `1485/1500` righe); stabilizzati gli ID `hud:bottom:<nome>` con suffisso `#{cnt}` solo in caso di collisione.

## [1.7.1] — 2026-12-27 (Editti e Politiche dedicata, Fix Caselle di Controllo, Gotobox e Barra Inferiore)

### Aggiunto
- **Vista virtualizzata dedicata per Editti e Politiche (`edicts_policies_view.py`)**:
  - Sezioni dedicate bilingue IT/EN (`Politiche`/`Policies`, `Editti`/`Edicts`, `Schede`/`Tabs`, `Azioni`/`Actions`), pulsante `Espandi o comprimi tutte le politiche`, eventuale avviso `In violazione della Legge Galattica`, categorie politiche e opzioni nidificate (`selezionata`/`non selezionata`), `Fondo Editti`, editti con stato attivo/inattivo e costo/mantenimento integrati nella voce, e riepilogo `Numpad /` dedicato.
- **Supporto `CCorneredTileSprite` (`oldgui_schema.json`, `oldgui_structures.py`, `oldgui_reader.py`)**:
  - Riconoscimento fail-closed tramite vtable `0x27925E8` e dimensioni `(width, height)` agli offset `0x15C` / `0x160` (`cartesian_top_anchored=True`), sbloccando clic e coordinate reali su categorie politiche, politiche, opzioni e intestazioni dell'Outliner (*Flotte Militari*, *Navi di Servizio*, *Cantieri Navali*).
- **Pulizia token icona compilati (`text_cleaner.py`)**:
  - Traduzione di `\x13nome|frame` prima della rimozione dei byte di controllo e supporto al suffisso `|frame` nei token `£...£`, eliminando prefissi sporchi come `unity6` o `economyPolitiche Economiche`.

### Corretto
- **Caselle di controllo (`CCheckBox` e `CButton` checkbox)**:
  - Corretto `"checked_state_value"` da `2` a `1` (`0` = non selezionata, `1` = selezionata, verificato sul codice macchina `CCheckBox::UpdateVisualState` a `RVA 0x1E00D90` e su 22 checkbox reali in partita), con fallback su frame sprite `gfx_node + 0x1A8`.
  - Estesa la lettura dello stato ai `CButton` con sprite `checkbox` (promossi a `VirtualItemKind.CHECKBOX` in `generic_view_builder.py`).
  - Introdotto settle delay post-clic (`50 ms`) anche con `auto_park_enabled=False`, confronto `_pending_before_checked`, ricerca per `item_id` se la lista scorre, ri-poll di conferma e annuncio esplicito (`selezionata`/`non selezionata`/`invariata`).
  - Stato ignoto (`checked is None`) annunciato esplicitamente come *"stato non disponibile"* / *"state unavailable"* invece di *"non selezionata"*.
- **Ricerca Rapida Sistemi (`gotobox`) e loop `Escape` sugli editbox**:
  - Aggiunti `gotobox` e `ambient_object_view` al `tier = 1` in `_apply_active_and_coverage`, impedendo a una finestra `gotobox` sepolta sotto `planet_view`/`situation_log` di mascherare la finestra realmente in primo piano.
  - Chiusura diretta di `gotobox:close` in `go_back()`, protezione anti-loop `_last_exit_edit_key` per tutti gli editbox e navigazione `Su`/`Giù`/`Tab`/`Shift+Tab` consentita in `gotobox` (`allow_gotobox_nav=True`) preservando `console_open`.
- **Coesistenza `main_bottom` con `maingui`**:
  - Esteso `coexists_with_main` in `oldgui_reader.py` a `("outliner", "main_bottom")`, eliminando il falso stato `disabilitato` sui pulsanti attivi della barra inferiore come *Base natale*.

### Verificato
- Suite automatica `unittest`: **`201/201` test superati**, `stellaris.py = 245` righe (`<= 250`), `controller.py = 1486` righe (`< 1500`), purezza AST e UTF-8 senza BOM / CRLF confermati.
- Collaudo live superato con Luca su Stellaris `4.6.2 (9281)` per `gotobox`, **Editti e Politiche**, caselle di controllo (`7/7` attive, `15/15` non attive) e **Base natale** (`enabled=True`).

## [1.7.0] — 2026-12-27 (Finestra Impostazioni Interna e Output Bilingue IT/EN)

### Aggiunto
- **Rilevamento e annuncio bilingue console di debug (`interface/console.gui` / `console_edit`)**:
  - Nuovo campo retrocompatibile `ProbeSnapshot.console_open` (`models.py`), rilevamento in sola lettura con cache `(focused_addr, type_ptr)` in `oldgui_reader.py` e annunci automatici di apertura/chiusura in `controller.py` (`is_editing_text()` attivo e passthrough nativo di `Escape` quando la console è aperta).
- **Finestra Impostazioni interna (`Alt+Shift+S` / `NVDA+Alt+Shift+S`)**:
  - Nuovo modello AST-pure `settings_model.py` con 10 opzioni validate (`language`: `auto`/`it`/`en`, `feed_verbosity`, `announce_position`, `earcons_enabled`, `earcon_volume`, `braille_enabled`, `log_level`, `auto_park_cursor`, `tooltip_wait_ms`, `poll_interval_ms`) e 2 azioni (`Apri cartella log`, `Ripristina predefiniti`).
  - Persistenza nativa tramite `config.conf["stellarisAccess"]` in `nvda_settings.py`, con gestione del cambio profilo NVDA (`config.post_configProfileSwitch` con strong reference) e sincronizzazione bidirezionale con `Alt+Shift+F` e `Alt+Shift+L`.
  - Dialogo modale `wx.Dialog` (`settings_dialog.py`) con import `wx`/`gui.guiHelper` strettamente lazy, nessuna registrazione di `GlobalPlugin` e zero conflitti con `NVDA+Alt+S` (Cycle Sound Split Mode in NVDA `2026.3.3`).
- **Engine bilingue IT/EN completo per l'output dell'addon**:
  - Nuovo motore AST-pure `i18n.py` e cataloghi modulari `locales/common_{it,en}.py`, `locales/views_{it,en}.py`, `locales/help_{it,en}.py`.
  - Copertura IT/EN su viste virtualizzate, titoli finestra, `reason_labels.py`, `announcement_feed.py`, `text_cleaner.py`, `widget_labels.py`, `oldgui_reader.py`, `dlc_compat.py`, `interaction_flow.py`, `hud_readout_flow.py`, `overlay_flow.py`, `atlas_flow.py`, `galaxy_atlas.py`, `quick_navigator_dialog.py` e `help_catalog.py`.
  - Gettext NVDA nativo: `addon/manifest.ini` in inglese, `addon/locale/it/manifest.ini`, `addon/locale/it/LC_MESSAGES/nvda.po`, compilatore pure-Python `tools/compile_po.py` e compilazione automatica `.po` -> `.mo` negli script di build e deploy.

### Modificato
- `localisation_loader.py`: rimossi la priorita' hardcoded della mod italiana `2611194666` e il fallback assoluto `DEFAULT_ITALIAN_MOD_DIR`; ora rispetta esclusivamente `dlc_load.json` (`enabled_mods`) e la lingua attiva di `settings.txt`.
- `nvda_speech.py`, `runtime_logger.py`, `action_executor.py`, `views/models.py` e `controller.py`: collegati alle impostazioni dinamiche (volume earcon `5-40` scalato fino al tetto di sicurezza `40`, guardia Braille, `use_config_file=False` per evitare override, `auto_park_cursor` su tutti i 3 siti automatici, `tooltip_wait_ms`, `include_position`).

### Note
- Le stringhe di gioco restano interamente gestite da Stellaris e dalle mod abilitate nel launcher.
- Nessuna modifica al comportamento `PROCESS_VM_READ` read-only o al checksum.
- Verificato con `184/184` test automatici verdi (`unittest`), audit avversariale indipendente `CONVALIDATO`, `stellaris.py` = `245` righe (`<= 250`), `controller.py` = `1436` righe (`< 1500`).

## [1.6.0] — 2026-12-27 (Copertura Totale Finestre, Widget Clausewitz e Localizzazione Italiana)

### Aggiunto
- **Localizzazione italiana completa e scoperta dinamica Steam**:
  - `Win32MemoryBackend.get_exe_path()` (sola lettura) e scoperta dinamica in `localisation_loader.py` via percorso eseguibile, registro Steam, `libraryfolders.vdf` e `dlc_load.json` (`34.898` voci italiane caricate in `~0,7s` anche su installazioni non in `C:`, come `E:\SteamLibrary\...`).
  - Nuovo modulo AST-pure `reason_labels.py` per tradurre tutti i `ProviderStatus` e i codici tecnici `reason` in italiano naturale.
  - Estensione di `text_cleaner.py` (nuovi token icona `£...£` di Stellaris `4.6.2`) e di `widget_labels.py` (etichette italiane per checkbox filtro `galaxy_view`, bottoni icona di Consiglio/Leader/Tradizioni/Specie, azioni flotta e `leader_pool_close`, eliminando ogni fuoriuscita di inglese grezzo nei fallback).
- **Nuovi comandi da tastiera** (`stellaris.py` mantenuto `<= 250` righe, `controller.py < 1420` righe tramite nuovo `interaction_flow.py`):
  - **Clic destro sul controllo corrente** (`Tasto Menu Contestuale` / `Shift+F10`): utile per chiudere avvisi, annullare code di costruzione o aprire menu contestuali.
  - **Scorrimento manuale elenchi** (`Alt+PagSu` / `Alt+PagGiù`).
  - **Passo rapido (`5` voci) su `SPIN_OPTION`** (`PagSu`/`PagGiù` o `Shift+Sinistra/Destra`).
- **Copertura estesa di finestre, dialoghi e widget Clausewitz**:
  - Supporto `dropDownBoxType.expanded_window` (`+0x2F0`), `CIcon` mirato (`+0x40`/`+0x188`/`+0x18`), `CGridBox` (`gui_object_offset = 0x00`), `scrollbarType` generici, rilevamento `outliner_options` in Z-order e cablaggio dei 9 offset dimenticati + nuovi slot live `CInGameIdler`.
  - Supporto `CEditBox`/`CCheckBox`/`AgreeAll`/`OptionA-C`/`RandomizeButton` in `_read_popup_dialog_window` e `popup_dialog_view.py` (sblocco `rename_dialog` e `text_input_popup_window`).
  - Supporto alle 14 varianti di eventi diplomatici, enclavi, leader e crisi in `event_view.py` (`option_button`/`option_list`/`heading`/`alien_message`/`hire_leader_button`).
  - Nuovo `generic_view_builder.py` (raggruppamento per riga/contenitore, `SPIN_OPTION`/`SLIDER` accoppiati, chiusura smart universale, propagazione `clipped`) applicato al fallback generico e alle 21+ viste condivise (`government`, `diplomacy`, `federation_war`, `leaders_traditions`).
  - Completamento delle viste core (`planet_view` edifici/ostacoli/coda interagibile/checkbox, `fleet_view` barra ordini/automazione/navi, `market_view` Mercato Schiavi, `settings_view` checkbox/righe messaggi/fix falsi slider, `technology_view` tooltip in ricercate, `ingame_hud_view` `main_bottom.gui`, `discoveries_view` fallback IT puliti).
  - 5 nuovi moduli dedicati AST-pure (`exploration_views.py`, `ship_designer_view.py`, `resettlement_economy_views.py`, `politics_extra_views.py`, `megastructure_system_views.py`) e aggiornamento completo di `help_catalog.py`.

### Corretto
- Crash `AttributeError` (`VirtualItemKind.SPINNER` -> `VirtualItemKind.SPIN_OPTION`) in `empire_creation_view.py`.
- `advisor_window` in stato di sola icona flottante non oscura più `maingui` né le viste di gestione; corrette priorità tier per `tutorial_mission_window`, `musicplayer` e `main_bottom`.
- Calcolo `clipped` in `oldgui_reader.py` corretto in coordinate GUI logiche e propagato in tutte le viste; `Escape` in modifica testo (`EDITBOX`) esce dall'editing senza chiudere l'intera finestra.
- Scaling sidebar sinistra in `overlay_flow.py` corretto su `scale_x`/`scale_y` (verificato dal vivo su `1536x864`); invalidazione `_sidebar_cache` per viewport e scala; rimosso mismatch `logical`/`viewport` in `context_orders`, `discoveries_view` e `read_system_map_bodies`.

### Verificato
- Suite automatica `unittest`: `158/158` test verdi (`AST-purity`, `UTF-8 senza BOM + CRLF`, `stellaris.py <= 250`, `controller.py < 1500`, import NVDA simulato).
- Collaudo live sicuro su Stellaris `4.6.2 (9281)` aperto a `1536x864` (in pausa): `34.898` voci italiane caricate, polling `maingui` `avg=59.07 ms`, apertura/lettura/chiusura verificata su `technology_view`, `council_view`, `traditions_view`, `leaders_view`, `species_view`, `empire_view`, `expansion_planner_view`, `fleet_manager_view`, `galaxy_view`, `discoveries_view`, `claims_view`, `market_view`.

## [1.5.2] — 2026-12-26 (Hotfix Chiusura Escape di Menu Ordini)

### Corretto
- **Chiusura `Escape` su `context_orders`**: verificato dal vivo su Stellaris `4.6.2 (PID 25604)` che `VK_ESCAPE` non chiude il Menu Ordini contestuale, mentre un clic sinistro in zona morta sicura (`(282, 648)` su `1280x720`, con spostamento automatico a `0.72*w` se una voce d'ordine e' entro `80 px`) chiude subito `context_orders` preservando la flotta selezionata (`fleet_view`).

## [1.5.1] — 2026-12-26 (Hotfix Clic Destro Ordini su Corpi e Mappa)

### Corretto
- **Bug `send_single_right_click()`**: ora invia `_send_mouse_input(..., MOUSEEVENTF_MOVE)` subito dopo `SetCursorPos` prima di `RIGHTDOWN`/`RIGHTUP` (in precedenza Clausewitz eseguiva il clic destro sul punto parcheggiato precedente). Verificato dal vivo con `UNS Colorado` su `Terra (699, 464)`: apre regolarmente `context_orders` (`"Entra nell'Orbita"`).
- **Rilascio modificatori in `right_click_client()`**: attende fino a `0.35s` il rilascio di `Ctrl`, `Shift` e `Alt` via `GetAsyncKeyState` prima di inviare il clic destro in modalita' asincrona (come in `CK3Access`).
- **Nuova combinazione principale `Alt+Shift+Invio` (e `Alt+Shift+Numpad Invio`)**: evita il taglio della voce di NVDA causato dal tasto `Control`; `Control+Shift+Invio` resta disponibile come alias retrocompatibile.
- **Guardia fail-operational in `issue_map_center_order()`**: se nessuna flotta o nave e' selezionata, avvisa subito di selezionarne prima una dall'Outliner (`Alt+O`); se il clic destro su un corpo non apre `context_orders`, rilegge automaticamente la coda ordini della flotta.

## [1.5.0] — 2026-12-26 (Scoperte, Modularizzazione Controller e Corpi Celesti)

### Aggiunto
- **Vista dedicata `discoveries_view.py` (Scoperte e Reliquie)**: schede deduplicate `Z/X/C/V` (`Reliquie`, `Collezione`, `Vivario`, `Azioni Astrali`), riepilogo reliquie/tripudio/manufatti/fili astrali/fenditure, gestione slot vuoti (`tile`), accoppiamento `title + cost + button` per azioni manufatti, azioni astrali, collezione, vivario, aiuto contestuale dedicato e pulsante `close` sempre etichettato `"Chiudi"` con clamp nel viewport (risolto `x=1281` su `1280x720` verificato dal vivo).
- **Puntamento e selezione del singolo corpo celeste (`Alt+B` / `NVDA+Alt+B`, vista `system_bodies`)**:
  - Lettura read-only `OldGuiMemoryProvider.read_system_map_bodies()` delle icone `planet_map_icon` (`interface/mapicons.gui`) in `CGuiGraphics` Z-order con depositi localizzati in italiano e stato `(sfruttato)`/`(non sfruttato)`.
  - Fusione con `GalaxySnapshot` (`Corpi con Opportunita'`, `Altri Corpi Inquadrati`, `Corpi Fuori Vista`, anomalie, siti archeologici e progetti speciali).
  - `Invio` seleziona il singolo corpo celeste; `Control+Shift+Invio` apre il Menu Ordini (`context_orders`) direttamente sul corpo evidenziato.
  - Dall'Atlante Galattico (`Alt+G`), le voci `atlas:body:<sid>:<idx>` diventano pulsanti interattivi: selezionano direttamente il corpo se sei gia' in vista sistema, oppure aprono `gotobox` sul sistema guida (`E` + `Alt+B`).
  - Verificato dal vivo su Stellaris `4.6.2 (PID 25604, sistema Sole)`: 9 icone rilevate, hover e clic sinistro su `Terra` `(699, 464)` e `Marte` `(976, 426)` aprono esattamente `planet_view` per ciascun pianeta.

### Modificato
- **Modularizzazione di `controller.py`**: ridotto da `2286` a `1395` righe (`-39%`, poi `~1421` con hook `system_bodies`), estraendo i moduli interni AST-pure `atlas_flow.py`, `overlay_flow.py` e `hud_readout_flow.py` senza modificare alcuna firma pubblica o test esistente.

## [1.4.0] — 2026-12-26 (Safe Cursor Parking Scalabile)

### Aggiunto
- **Safe Cursor Parking manuale (`Alt+Shift+P` o `NVDA+Alt+P`)**: sposta istantaneamente il puntatore del mouse fuori dall'area attiva e chiude eventuali tooltip aperti (con `NVDA+Shift+P` preservato senza conflitti per il Pianificatore Espansione).
- **Strategia di parcheggio a 2 livelli** (`Win32ActionExecutor.park_cursor`, `park_if_on_edge`):
  - Livello 1 (off-client / offscreen): barra del titolo quando presente o margine desktop virtuale / monitor secondario (`SetCursorPos` + `SendInput` + `WM_MOUSELEAVE`).
  - Livello 2 (fallback in-client fullscreen): zona morta sicura per Stellaris `(0.22*w, 0.90*h)` lontana da fascia edge-scroll `24 px`, barra laterale sinistra, topbar, barra inferiore centrale e outliner (alternativa `0.72*w` se `avoid_pt` e' vicino).
- **Riuso automatico scalabile**:
  - Post-click automatico (`auto_park=True`) in `click_client` e `hover_and_click_client` (dopo l'ultimo click se `repeat > 1`).
  - `right_click_client` lascia `auto_park=False` per default per preservare il menu contestuale `context_orders`.
  - Chiusura automatica tooltip in `read_current_tooltip()` subito dopo la lettura da RAM.
  - Pulizia automatica al cambio finestra in `poll_once()` quando il cursore e' sporco da hover (`force=False`).
  - Guardia anti edge-scroll silenziosa su `event_appGainFocus` e `event_foreground` (`park_if_on_edge(margin_px=24)`).
  - Protezione anti-corsa `_motion_seq` in modalita' asincrona.
- Verificato dal vivo su Stellaris `4.6.2 (PID 25604, 1280x720)`: hover su `Minerali` (`667` caratteri) seguito da `park_cursor` azzera il tooltip (`0` caratteri) e `park_if_on_edge` ripulisce il bordo `(10, 10)`.

## [1.3.0] — 2026-12-26 (Lotto 12C · Lettura Nativa Tooltip / Smart Hover)

### Aggiunto
- **Lettura nativa dei tooltip (`NVDA+D`, `Alt+Shift+D`, `Numpad *`)**: nuovo metodo `OldGuiMemoryProvider.read_active_tooltip()` basato sulla firma verificata dal vivo `interface/core.gui` in coda alla Z-order di `CGuiGraphics`, `Win32ActionExecutor.hover_client()` asincrono senza clic e `AccessibilityController.read_current_tooltip()` con protezione fail-closed sulle righe fuori vista e salvataggio in cronologia annunci.
- Verificato dal vivo su Stellaris `4.6.2`: lettura integrale in italiano del tooltip dell'avviso *Ricerca Fisica* e del dettaglio mensile della risorsa *Minerali*.

## [1.2.0] — 2026-12-26 (Lotto 12B · Finestre Non Registrate e Scorrimento Elenchi)

### Aggiunto
- **Mappati 31 nuovi offset `CInGameIdler`** scoperti dal vivo su `Stellaris 4.6.2`: `discoveries_view` (`+0xE60`, `Scoperte` da `Alt+U`), `anomaly_view`, `archaeology_view`, `leader_view`, `ship_view`, `ship_design_view`, `army_view`, `megastructure_view`, `megastructure_selection`, `manual_resettlement_view`, `slave_pool_view`, `sector_edit_view`, `category_policies_view`, `diplomatic_favors_view`, `envoy_selection_view`, `astral_rift_view`, `synaptic_lathe_view`, `cosmic_storm_visible_view`, `alliance_view`, `proxy_war_view`, `home_base_view`, `election_view`, `democratic_election_view`, `endscreen`, `databank_window`, `contract_selection_view`, `contract_accept_view`, `musicplayer`, `advisor_window`, `tutorial_mission_window`.
- **Rilevamento dinamico finestre sovrapposte (`dynamic_overlay`)**: attivo anche quando `maingui` e' visibile, escludendo `interface/core.gui`, tooltip e contenitori HUD.
- **Guardia clipping e auto-scorrimento elenchi lunghi**: legge i bounds verticali reali di `CSmoothListBox` (`+0x278`), marca le righe fuori vista con `, fuori vista`, impedisce clic errati su coordinate nascoste e scorre automaticamente la lista via rotellina (`send_mouse_wheel`, `scroll_client`). Confermato dal vivo su `Stazione Sole` nell'Outliner!

## [1.1.0] — 2026-12-26 (Lotto 12A · Accessibilita' Offline Avanzata)

### Modificato
- **Restituito `F1` al gioco nativo**: l'Aiuto Generale e' ora attivabile solo con `NVDA+H` e `Alt+H` (come in `CK3Access`), lasciando libero `F1` per la schermata Governo di Stellaris.
- **Vista generica potenziata** (`_build_generic_view`): ordinamento geometrico `(y, x)`, filtro elementi decorativi, supporto completo a `EDITBOX` (esempio `Salva Partita`), `CHECKBOX`, `SPINNER`, `SLIDER`, pulsanti sola-icona mai scartati e chiusura intelligente `generic:action:close`.

### Aggiunto
- **Risolutore etichette universale** (`stellaris_core/widget_labels.py`) e metadato separato `RawWidgetNode.sprite_name` (senza toccare `text`, preservando i selettori freccia anonimi).
- **10 nuovi aiuti contestuali dedicati** (copertura 100% su tutte le finestre registrate): `leader_pool_view`, `assign_trait_view`, `assign_leader_view`, `select_leader_view`, `ascension_perks_view`, `espionage_operation_view`, `agreement_negotiation_view`, `empire_view`, `savegame_view`, `ship_designer_view`.
- **Feed annunci e cronologia** (`stellaris_core/announcement_feed.py`): rilevamento nuovi avvisi HUD e cambio contenuto notifiche nello stesso slot `(item_id, label)`, cronologia degli ultimi 100 annunci (`Control+Alt+Pagina Su/Giu'/Home/Fine`) e profili verbosita' (`Alt+Shift+F`: Standard, Essenziale, Silenzioso).
- **Navigazione rapida**: `Home`/`End` prima e ultima voce (rispettando modifica testo), `NVDA+Tab` ("dove sono": finestra, sezione, voce e posizione) e **Navigatore Rapido ricercabile** (`Alt+Shift+N` / `NVDA+Shift+N`, `wx.Dialog`).

## [1.0.3] — 2026-12-26 (Beta Giocabile Verificata)

### Corretto
- Risolte in italiano le etichette degli avvisi HUD (`alerticon_banner`): ora il lettore legge lo sprite `GFX_alert_*` dell'`alerticon` adiacente in Z-order e restituisce titolo e descrizione dalla mod attiva `2611194666` (esempio: *Ricerca Fisica: Tecnologie Fisiche pronte allo sviluppo.*).
- Risolte in italiano le chiavi delle notifiche HUD (`message_icon_button`, ad esempio `game_start.74.title`), con normalizzazione su riga singola dei ritorni a capo `\n`.
- Condivisa un'unica istanza di `StellarisLocalisationResolver` tra `OldGuiMemoryProvider` e `GalaxyMemoryProvider` in `addon/appModules/stellaris.py` (`247` righe, entro il limite `250`).
- Verificati dal vivo `110/110` test automatici, `17901` voci localizzate caricate in `319.9 ms` e latenza media `read_snapshot()` invariata (`32.61 ms`).

## [1.0.2] — 2026-12-26

### Corretto
- Riscritta la vista **Nuova Partita / Dettagli Partita e Galassia** (`game_setup_view.py`) con accoppiamento geometrico delle righe:
  - Eliminati i nomi grezzi delle caselle (`chk_110`, `chk_154`, `chk_163`, `chk_172`) e i testi fuori schermo (`Scorciatoia: return|1`).
  - Esclusi i pulsanti DLC di sfondo a destra (`x=1193/1243`).
  - Convertiti in veri selettori regolabili (`Sinistra`/`Destra` o `Numpad 4`/`6`): `Difficolta'`, `Dimensione Galassia`, `Densita' Iperlinee`, `Imperi IA`, `IA Avanzate`, `Imperi Caduti`.
  - Etichettate tutte le caselle (`Modalita' Ironman`, `Imperi IA (Casuale)`, `IA Avanzate (Casuale)`, `Imperi Caduti (Casuale)`).
  - Resi cliccabili i 9 pulsanti `Forma Galassia` con stato `(selezionata)` e aggiunti `Scorri Impostazioni Su/Giu'`.
- Aggiunto riepilogo dedicato `Numpad /` (`format_game_setup_summary`) e aggiornato l'aiuto contestuale.

## [1.0.1] — 2026-12-26

### Aggiunto
- Supporto universale per le **finestre modali di conferma** (`popup_dialog_view.py` + `_read_popup_dialog_window()` in `oldgui_reader.py`): intercetta in Z-order `AgreeButton`/`DeclineButton`, `YesButton`/`NoButton`, `ConfirmButton`/`CancelButton` con `title` e `description` sia nei menu sia in partita (priorita' Tier 3).
- `Annulla` sempre proposto per primo per sicurezza, `Escape` collegato a `popup:decline`, riepilogo completo su `Numpad /` e aiuto contestuale dedicato.

## [1.0.0] — 2026-12-26

### Aggiunto
- **Creazione Impero Personalizzato** (`empire_creation_view.py`): vista virtualizzata per `customize_species.gui` e gli editor di singola sezione (`customize_species_editors.gui`, `game_setup/customization.gui`), inclusi campi di testo `CEditBox`, opzioni, riepilogo/validazione, `Numpad /` e chiusura intelligente `Escape`.
- **Matrice dichiarata DLC, Mod e Checksum** (`dlc_compat.py`): copertura verificata su Stellaris Base `4.6.2 (9281)`, Utopia, Synthetic Dawn, Horizon Signal, Arachnoid Portrait Pack, compatibilita' dinamica per le principali espansioni e garanzia `PROCESS_VM_READ` (Ironman, Obiettivi Steam e Multiplayer).
- **Ottimizzazione latenza e polling**: lettura singola bulk in `_read_gui_object_flags()`, riuso vtable Z-order, fast-skip finestre nascoste, cache sicura dei 12 pulsanti laterali (`oldgui_reader.py`: `-20.1%` latenza media, `-36.0%` syscall), `pool_cache` per singola chiamata e lettura bulk `fleet_pool` in `galaxy_reader.py` (`-26.0%` latenza monitor flotte).
- Manuali utente completi in italiano e inglese (`addon/doc/it/readme.html`, `addon/doc/en/readme.html`) e `README.md`.

## [0.9.0] — Lotto 10

### Aggiunto
- Menu Rapido Impero e Diplomazia (`Alt+U`, tutti i 12 pannelli laterali), Governo e Consiglio (`Alt+J`), Leader, Tradizioni, Benefici di Ascensione, Specie, Contatti, Diplomazia, Primo Contatto, Spionaggio, Accordi, Federazione, Comunita' Galattica, Guerra, Obiettivi di Guerra, Rivendicazioni e monitor RAM read-only (`Alt+W`, filtrato su `has_communications`).

## [0.8.0] — Lotto 9

### Aggiunto
- Basi Stellari e Cantieri (`Z/X/C/V`), Gestore Flotte (`Alt+V`), Pianificatore Espansione e Colonizzazione (`Alt+P`), Scheda Flotta potenziata, Combattimento UI e monitor RAM solo flotte giocatore (`Alt+C`).

## [0.7.0] — Lotto 8

### Aggiunto
- Atlante Galattico Dinamico (`Alt+G`) con rispetto rigoroso della nebbia di guerra, iperlinee attraversabili, confini chiusi (`CRelationsManager`), distanze BFS, nomi procedurali in italiano (`CLocalisationString` ricorsiva) e segnalibri persistenti per partita (`Alt+Shift+B`, `Control+Shift+Numpad 1..9`, `Control+Numpad 1..9`).

## [0.6.0] — Lotto 7

### Aggiunto
- Scheda Pianeta (`CGridBox`, schede `Z/X/C/V/B`, `Decisioni` ed `Escape` intelligente), Bilancio Imperiale (`Alt+I`), Mercato Interno e Scambi Mensili Automatici (`Alt+M`).

## [0.5.0] — Lotto 6

### Aggiunto
- Finestre Evento ad alta priorita' (`CRITICAL`) e Ricerca Scientifica (`Alt+K`).

## [0.4.5] — Lotto 5

### Aggiunto
- Telemetria e logging centralizzati a 2 livelli (`LIGHT`/`DEBUG`, `Alt+Shift+L`, export JSON `NVDA+Shift+D`) e spike spaziale (`Alt+F` gotobox, `Control+Shift+Invio` menu ordini, `Alt+Q` coda ordini flotta).

## [0.4.0] — Lotto 4

### Aggiunto
- Outliner virtualizzato (`Alt+O`) e Aiuto Generale (`F1`/`Alt+H`/`NVDA+H`) e Contestuale (`Alt+Shift+H`).

## [0.3.0] — Lotto 3

### Aggiunto
- HUD in partita (`g_pIngameIdler`, `maingui`): tempo e velocita' (`Alt+T`), risorse e saldi mensili (`Alt+R`), avvisi e notifiche (`Alt+A`).

## [0.2.0] — Lotto 2

### Aggiunto
- Decodifica righe `CSmoothListBox`, fallback Z-order, Nuova Partita (`game_setup`), Carica Partita (`loadgame_view`) e Menu di Pausa (`pause_menu`).

## [0.1.0] — Lotto 0 e Lotto 1

### Aggiunto
- Struttura `AppModule` NVDA (`stellaris.py`, `stellaris_core`, `stellaris_platform`), pipeline vocale, viste `frontendgui` e `settings_view`, cursori regolabili e supporto DPI 4K.
