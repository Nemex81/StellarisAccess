# Changelog — StellarisAccess

[English version](CHANGELOG.md)

Tutte le modifiche rilevanti di **StellarisAccess** sono documentate in questo file.
Target verificato: **Stellaris `4.6.2 (9281) Corona Borealis`** (Build Steam `27144646`), NVDA `2023.1+` (testato su `2026.3.3`).

## [2.1.0] — 2027-01-01 (Fase 9: Accessibilità Multiplayer/Cooperativa, Fix UI Live, Revisione Elezioni e Scorciatoia Sistema Capitale)

### Aggiunto
- **Accessibilità Multiplayer, Cooperativa, Browser Server e Lobby (`multiplayer_reader.py`, `multiplayer_views.py`, `multiplayer_lobby_views.py`, `oldgui_schema.json`, `oldgui_reader.py`)**: scoperta Z-order fail-closed per `multiplayer_view`, `multiplayer_coop_view`, `matchmaking.gui`, `matchmaking_coop.gui`, modali host/connessione/attesa, lobby pre-partita, hotjoin, impostazioni e password impero, e chat lobby/in-game (`16` viste semantiche bilingue IT/EN). Include traversal `CListBox` (`0x278CC58`) con deduplica, pairing `filter_*_title`, filtro controlli off-screen, mascheramento password in `Ctrl+R`, guardia azioni distruttive (`kick`, `ban`, `abandon`, `espelli`, `bandisci`, `abbandona`), `Ctrl+F` sulla ricerca server e `Ctrl+Invio` sulle conferme sicure.
- **Scorciatoia rapida "Vai al sistema stellare capitale" (`atlas_flow.py`, `controller.py`, `stellaris.py`, `numpad_keymap.py`)**: `Alt+Home`, `Alt+Shift+C`, `NVDA+Shift+Home` e `NVDA+NumpadInvio` (Bloc Num acceso, portando `NUMPAD_GESTURE_MAP` a `67` binding) chiudono silenziosamente eventuali overlay virtuali attivi, cliccano `main_bottom/toolbar/home_button` (con fallback attivo `VK_HOME`), risolvono in modalità best-effort il nome reale del sistema capitale da `GalaxyMemoryProvider`, emettono un feedback sonoro e pronunciano conferma bilingue. Fuori partita bloccano l'azione con annuncio esplicito. Aggiornati Aiuto Generale (`help_it.py`, `help_en.py`) e gettext (`nvda.po`/`.mo`).

### Corretto
- **Fallback Z-order live per `envoy_selection_view` (`oldgui_schema.json`, `oldgui_reader.py`, `empire_mod_views.py`)**: aggiunto traversal `CSmoothListBox` (`0x278D748`) quando `g_pIngameIdler+0xD20` è nascosto (`vis=0`), preservando nelle righe emissario incarico, disponibilità e cooldown.
- **Vista dedicata `research_completed_view` (`oldgui_reader.py`, `technology_view.py`, `builder.py`, `hud_readout_flow.py`, `quicksave_flow.py`, `shortcut_flow.py`)**: fallback Z-order fail-closed (`tier 3`) quando il popup *Ricerca Completata!* appare dietro gli eventi, vista e riepilogo `Ctrl+R` bilingue IT/EN, e `Ctrl+Invio` su `Nuova Ricerca`.
- **Ottimizzazione leggibilità elezioni (`savegame_election_views.py`, `shortcut_flow.py`)**: righe candidato aggregate in `democratic_election_view` / `election_view` con nome, carica, punteggio supporto, conteggio voti, stato selezionato e tratti da `traits_overlapping_box`; rimozione prefissi duplicati; indicazione del candidato in testa in `Ctrl+R`; `Ctrl+Invio` su `election:action:elect`.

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
- **Impostazioni in partita (`oldgui_schema.json`, `oldgui_reader.py`)**: aggiunto offset `pause_settings_view_offset` (`0xA8` su `CPauseMenu`), rendendo visibile `settings_view` aperto dal Menu di Pausa con pre-check visibilità fail-closed su `read_u8` uguale a `None`.
- **Sicurezza pulsanti eliminazione (`generic_view_builder.py`)**: anteposto `Elimina:` / `Delete:` ai pulsanti riga `delete`/`delete_button`/`remove_button` privi di parola distruttiva (es. `savegame_view:row:*:delete` che mostrava solo il nome salvataggio), escludendo `rimuovi`/`remove` dal doppio prefisso; si attivano così automaticamente l'avviso di azione irreversibile e il blocco delle scorciatoie `Alt+1..0`.
- **Designazione Colonia (`planet_view.py`)**: esposto `planet:action:designation` (`designation_button`) nella scheda pianeta subito prima di `planet:action:automation`.
- **Rifinitura finale da audit live (`navigation.py`, `edicts_policies_view.py`, `fleet_manager_view.py`, `ingame_hud_view.py`, `widget_labels.py`, `leaders_traditions_view.py`, `interaction_flow.py`, `controller.py`, `planet_view.py`)**:
  - Fallback `(section, kind)` / `section` in `NavigationState.apply_view()` (esclusi `event_window`/`popup_dialog`) quando un `item_id` viene sostituito in-place (es. `tech:change:*` sostituito da `tech:choose:*`).
  - Titolo/focus `building_details_window` (*Dettagli Edificio*) e chiusura sicura fuori viewport (`try_close_offscreen_planet_sidebar` via `click_client(..., repeat=2)` su `decisions_button` visibile, con guardie `enabled` e `w.visible`, ripristino cursore `36/36`).
  - `clip_kwargs` e hint bilingui mancanti in `edicts_policies_view.py` e `fleet_manager_view.py`; `focus_key` separato `leaders_view:pool` / `leaders_view:main` in `leaders_traditions_view.py`.
  - Etichette bilingui selettive e hint su `7` pulsanti utili di `main_bottom` e `4` etichette + hint protetti sulle schede `planet_view` `2–5`.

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
- **Lettura automatica contestuale a `3` livelli (`window_readout.py`)**: Livello 1 (dialoghi, eventi, popup, `context_orders`, `gotobox`, `start_screen`, `pause_menu`, `rename_dialog`), Livello 2 (finestre gestionali complesse, overlay e viste generiche con `format_view_summary` e tasti rapidi da `help_catalog.get_context_short_hints()`), Livello 3 (aggiornamenti interni `title`/`subtitle` con debounce `0.6s` su `gotobox`).
- **Anti-spam e classificazione cambi (`navigation.py`)**: helper puro `normalize_volatile_label()` e proprietà `last_change_kind`.
- **Comando universale `Ctrl+R` (`stellaris.py`, `help_it.py`, `help_en.py`)**: affiancato a `Numpad /` su `script_readSummary` con copertura completa tramite `format_view_summary`.
- **Opzione `auto_read_window_content` in Impostazioni (`Alt+Shift+S`)**: default `True`, eventi prioritari sempre `CRITICAL`.

## [1.7.2] — 2026-12-28 (Fase 5 Lotti 1–5: Bonifica Completa Playtest Cieco)

### Corretto
- **Lotti 1–5**: ripristinati 3 slot ricerca in `technology_view`, `traditions_alt`/`traditions_view`, `outliner_options_window`, `game_setup` (`BUTTON`, DLC, scrollbar, `COverlappingElementsBox`), `start_screen`, `fleet_view`/`planet_view` `4.6.2`/`market_view`/`council_view`, `outliner_view`/`gotobox`/`system_bodies`, viste impero e `starbase_view`, `VirtualItemKind.TAB` uniforme, deduplica IT/EN, retry singolo `CCheckBox` (`interaction_flow.py`) e ID stabili `hud:bottom:<nome>`.

## [1.7.1] — 2026-12-27 (Editti e Politiche dedicata, Fix Caselle di Controllo, Gotobox e Barra Inferiore)

### Aggiunto e Corretto
- Vista dedicata `edicts_policies_view.py`, supporto `CCorneredTileSprite` (`0x27925E8`), pulizia token `\x13nome|frame`, fix `checked_state_value = 1` con fallback sprite `0x1A8` e stato ignoto esplicito, priorità Z `gotobox`/`ambient_object_view` con anti-loop `_last_exit_edit_key`, e coesistenza `main_bottom` con `maingui`. Suite `201/201` test superati.

## [1.7.0] — 2026-12-27 (Finestra Impostazioni Interna e Output Bilingue IT/EN)

### Aggiunto e Modificato
- Rilevamento e annuncio bilingue console di debug (`ProbeSnapshot.console_open`), finestra Impostazioni interna (`Alt+Shift+S` / `NVDA+Alt+Shift+S`, `settings_model.py`, `nvda_settings.py`, `settings_dialog.py`), engine bilingue IT/EN (`i18n.py`, `locales/*.py`, `nvda.po`/`.mo`, `tools/compile_po.py`) e pulizia `localisation_loader.py` senza priorità hardcoded. Suite `184/184` test verdi.

## [1.6.0] — 2026-12-27 (Copertura Totale Finestre, Widget Clausewitz e Localizzazione Italiana)

### Aggiunto e Corretto
- Scoperta dinamica Steam/`dlc_load.json` (`Win32MemoryBackend.get_exe_path()`), `reason_labels.py`, `text_cleaner.py`, `widget_labels.py`, clic destro (`Shift+F10`), scorrimento elenchi (`Alt+PagSu`/`Alt+PagGiù`), passo rapido `5` su `SPIN_OPTION`, `dropDownBoxType.expanded_window`, `CGridBox`, `popup_dialog_view.py`, 14 varianti eventi, `generic_view_builder.py`, 5 nuovi moduli dedicati, fix `VirtualItemKind.SPINNER` sostituito da `SPIN_OPTION`, `advisor_window`, clipping logico e scaling sidebar sinistra. Suite `158/158` test verdi.

## [1.5.2] — 2026-12-26 (Hotfix Chiusura Escape di Menu Ordini)
- Chiusura `Escape` su `context_orders` via clic sinistro in zona morta sicura preservando la flotta selezionata (`fleet_view`).

## [1.5.1] — 2026-12-26 (Hotfix Clic Destro Ordini su Corpi e Mappa)
- Fix `send_single_right_click()` con `MOUSEEVENTF_MOVE`, attesa rilascio modificatori in `right_click_client()`, nuova combinazione `Alt+Shift+Invio` e guardia fail-operational in `issue_map_center_order()`.

## [1.5.0] — 2026-12-26 (Scoperte, Modularizzazione Controller e Corpi Celesti)
- Vista dedicata `discoveries_view.py`, puntamento singolo corpo celeste (`Alt+B` / `system_bodies`), fusione con `GalaxySnapshot` e modularizzazione di `controller.py` (`atlas_flow.py`, `overlay_flow.py`, `hud_readout_flow.py`).

## [1.4.0] — 2026-12-26 (Safe Cursor Parking Scalabile)
- Safe Cursor Parking manuale (`Alt+Shift+P` / `NVDA+Alt+P`) e automatico a 2 livelli (off-client/titlebar e zona morta in-client fullscreen) con guardia `_motion_seq` e anti edge-scroll.

## [1.3.0] — 2026-12-26 (Lotto 12C · Lettura Nativa Tooltip / Smart Hover)
- Lettura nativa dei tooltip (`NVDA+D`, `Alt+Shift+D`, `Numpad *`) tramite `OldGuiMemoryProvider.read_active_tooltip()`, `hover_client()` asincrono e `read_current_tooltip()`.

## [1.2.0] — 2026-12-26 (Lotto 12B · Finestre Non Registrate e Scorrimento Elenchi)
- Mappati 31 nuovi offset `CInGameIdler`, rilevamento `dynamic_overlay` con `maingui` visibile, guardia clipping `CSmoothListBox (+0x278)` e auto-scorrimento (`scroll_client`).

## [1.1.0] — 2026-12-26 (Lotto 12A · Accessibilità Offline Avanzata)
- Restituito `F1` al gioco nativo, vista generica potenziata, `widget_labels.py`, 10 nuovi aiuti contestuali, `announcement_feed.py` (cronologia ultimi 100 annunci e verbosità), `Home`/`End`, `NVDA+Tab` e Navigatore Rapido (`Alt+Shift+N`).

## [1.0.3] — 2026-12-26 (Beta Giocabile Verificata)
- Etichette italiane per `alerticon_banner` e `message_icon_button`, istanza condivisa `StellarisLocalisationResolver`, `110/110` test verdi.

## [1.0.2] — 2026-12-26
- Riscritta `game_setup_view.py` con accoppiamento geometrico delle righe, selettori regolabili, caselle etichettate, 9 forme galassia e `format_game_setup_summary`.

## [1.0.1] — 2026-12-26
- Supporto universale finestre modali di conferma (`popup_dialog_view.py` e `_read_popup_dialog_window()`).

## [1.0.0] — 2026-12-26
- Creazione Impero Personalizzato (`empire_creation_view.py`), matrice DLC/Mod/Checksum (`dlc_compat.py`), ottimizzazione latenza `oldgui_reader.py`/`galaxy_reader.py` e guide HTML IT/EN.

## [0.9.0] — Lotto 10
- Menu Rapido Impero e Diplomazia (`Alt+U`), Governo e Consiglio (`Alt+J`), Leader, Tradizioni, Specie, Contatti, Diplomazia, Spionaggio, Federazione, Comunità Galattica, Guerra e monitor RAM (`Alt+W`).

## [0.8.0] — Lotto 9
- Basi Stellari, Gestore Flotte (`Alt+V`), Pianificatore Espansione (`Alt+P`), Scheda Flotta potenziata, Combattimento UI e monitor flotte giocatore (`Alt+C`).

## [0.7.0] — Lotto 8
- Atlante Galattico Dinamico (`Alt+G`), nebbia di guerra, iperlinee, confini chiusi, distanze BFS, nomi procedurali e segnalibri persistenti.

## [0.6.0] — Lotto 7
- Scheda Pianeta (`CGridBox`), Bilancio Imperiale (`Alt+I`), Mercato Interno e Scambi Mensili Automatici (`Alt+M`).

## [0.5.0] — Lotto 6
- Finestre Evento ad alta priorità (`CRITICAL`) e Ricerca Scientifica (`Alt+K`).

## [0.4.5] — Lotto 5
- Telemetria e logging centralizzati a 2 livelli (`Alt+Shift+L`, export JSON `NVDA+Shift+D`) e spike spaziale (`Alt+F` gotobox, menu ordini, `Alt+Q`).

## [0.4.0] — Lotto 4
- Outliner virtualizzato (`Alt+O`), Aiuto Generale (`NVDA+H`/`Alt+H`) e Contestuale (`Alt+Shift+H`).

## [0.3.0] — Lotto 3
- HUD in partita (`g_pIngameIdler`, `maingui`): tempo (`Alt+T`), risorse (`Alt+R`), avvisi e notifiche (`Alt+A`).

## [0.2.0] — Lotto 2
- Decodifica righe `CSmoothListBox`, fallback Z-order, Nuova Partita (`game_setup`), Carica Partita (`loadgame_view`) e Menu di Pausa (`pause_menu`).

## [0.1.0] — Lotto 0 e Lotto 1
- Struttura `AppModule` NVDA (`stellaris.py`, `stellaris_core`, `stellaris_platform`), pipeline vocale, viste `frontendgui` e `settings_view`, cursori regolabili e supporto DPI 4K.
