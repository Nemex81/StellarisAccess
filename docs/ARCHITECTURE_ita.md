# StellarisAccess — Architettura (`v2.1.0`)

[English version](ARCHITECTURE.md)

Questo documento descrive la struttura a strati, i confini architetturali, la mappa dei sottosistemi, i flussi lineari end-to-end e gli invarianti di **StellarisAccess `v2.1.0`** per **Stellaris `4.6.2 (9281) Corona Borealis`** (Build Steam `27144646`) su NVDA `2023.1+` (testato su `2026.3.3`).

Per i contratti Python, i modelli dati immutabili e le regole di estensione delle viste, consulta [docs/API_ita.md](API_ita.md). Per comandi e guida giocatore, consulta [docs/manuale_utente/README.md](manuale_utente/README.md).

---

## 1. Principi di Progettazione e Garanzie di Sicurezza

- **Sola Lettura Esterna (`PROCESS_VM_READ`)**: l'ispezione memoria non invoca mai `WriteProcessMemory` e non modifica alcun file di installazione di Stellaris (`checksum_manifest.txt` intatto). Pienamente compatibile con **Ironman**, **Obiettivi Steam** e **Multiplayer**.
- **Zero Mouse e Zero OCR**: ogni schermata, avviso, tooltip ed entità galattica viene letto direttamente dalle strutture `pdx_oldgui` e dello stato di gioco in memoria ed esposto in output lineare per NVDA (voce e Braille).
- **Fail-Closed su Memoria, Fail-Operational su NVDA**: letture di puntatori, verifiche vtable, collegamenti `CMessage*` e controlli di schema falliscono in modo chiuso evitando crash o dati corrotti. Sintesi vocale, ripieghi tastiera e passthrough dei tasti nativi degradano con annunci espliciti senza bloccare l'input del giocatore.
- **Nebbia di Guerra Rigorosa**: Atlante Galattico, Corpi Celesti del Sistema e monitor diplomatici/bellici espongono esclusivamente sistemi, iperlinee, corpi e imperi legalmente conosciuti dal giocatore.
- **Accessibilità Lineare NVDA-First**: ogni menu, vista, aiuto e documento segue un flusso lineare con memoria focus separata per sotto-finestra (`focus_key`) ed enunciazione esplicita di ruolo e stato.

---

## 2. Architettura a 3 Strati e Regole di Dipendenza

StellarisAccess comprende `96` moduli Python suddivisi in tre strati netti:

1. **Strato 1 — Router AppModule NVDA (`addon/appModules/stellaris.py`)**:
   - Punto d'ingresso sottile con limite `<= 250` righe (attualmente `247`).
   - Gestisce hook del ciclo di vita NVDA (`__init__`, `terminate`, `event_appGainFocus`, `event_foreground`), binding `@script`, registrazione `bindGestures` per il tastierino numerico a 4 livelli (solo Bloc Num acceso) e filtro in `getScript`.
   - Delega stato e logica operativa a `AccessibilityController`.

2. **Strato 2 — Core AST-Pure (`addon/appModules/stellaris_core/`)**:
   - Zero import da `ctypes`, `wx`, `api`, `gui`, `win32` o `stellaris_platform` (garantito da test AST automatici).
   - Composto da `25` moduli core, `7` cataloghi bilingue in `addon/appModules/stellaris_core/locales/` e `46` moduli di vista in `addon/appModules/stellaris_core/views/`.
   - Contiene modelli immutabili, builder semantici, stato navigazione, pipeline vocale, feed proattivo, motore scorciatoie dirette, validazione impostazioni, finestra di grazia avvio, parsing release GitHub e flussi modulari.

3. **Strato 3 — Adattatore Platform (`addon/appModules/stellaris_platform/`)**:
   - `17` moduli più `addon/appModules/stellaris_platform/oldgui_schema.json`.
   - Incapsula accesso Win32 `PROCESS_VM_READ`, scansione `pdx_oldgui`, lettura galassia/flotte/diplomazia, lettura notifiche `CMessage*`, input hardware asincrono (`SendInput`), voce/Braille/`wx.Timer` di NVDA, persistenza `config.conf`, dialoghi `wx.Dialog` (Impostazioni, Navigatore Rapido, Aggiornamento), caricamento localizzazioni da Steam e `dlc_load.json`, segnalibri JSON, logging runtime e rete GitHub Releases.

Regola delle dipendenze: lo Strato 1 dipende dagli Strati 2 e 3; lo Strato 3 dipende dallo Strato 2; lo Strato 2 dipende solo dalla libreria standard Python e da se stesso.

---

## 3. Mappa dei Sottosistemi per Dominio

### Orchestrazione Core e Flussi Modulari
- `addon/appModules/stellaris_core/controller.py`: orchestratore centrale `AccessibilityController` (`1472` righe, limite `< 1500`).
- `addon/appModules/stellaris_core/overlay_flow.py`: gestione overlay (`help:global` a due livelli, `help:context`, `empire:menu`, `outliner`, `system_bodies`, `gotobox`, `technology_view`, apertura sidebar sinistra, guardia console di debug).
- `addon/appModules/stellaris_core/atlas_flow.py`: navigazione Atlante Galattico (`overview`, `system`, `bookmarks`), aggiornamento snapshot e gestione slot segnalibri.
- `addon/appModules/stellaris_core/hud_readout_flow.py`: letture HUD, monitor guerra/combattimento, routing riepiloghi (`format_view_summary`), `issue_map_center_order` ed export diagnostico.
- `addon/appModules/stellaris_core/interaction_flow.py`: attivazione elementi, retry singolo `CCheckBox` su stato transitorio `None`, chiusura sidebar fuori viewport e helper cursore.
- `addon/appModules/stellaris_core/shortcut_flow.py`: scorciatoie dirette in-finestra (`Alt+1..0`, `Ctrl+Tab`, `Alt+Shift+1..9`, `Ctrl+Invio`, `Ctrl+F`, `Alt+Sinistra`/`Alt+Destra`) e suggerimenti ritardati non interrompenti.
- `addon/appModules/stellaris_core/quicksave_flow.py`: state machine AST-pure per salvataggio rapido (`Control+S` / `Control+Numpad .`) con effetto sonoro, retry singoli su `wait_pause` e `wait_resume`, e segnalazione onesta `quicksave_partial`.

### Motore Viste e Builder Semantici (`46` Moduli in `addon/appModules/stellaris_core/views/`)
- Infrastruttura: `models.py`, `builder.py`, `generic_view_builder.py`.
- Frontend, menu, setup e dialoghi: `frontend_view.py`, `game_setup_view.py`, `empire_creation_view.py`, `loadgame_view.py`, `settings_view.py`, `pause_menu_view.py`, `popup_dialog_view.py`.
- Multiplayer, cooperativa, lobby e chat: `multiplayer_views.py`, `multiplayer_lobby_views.py`.
- HUD, Outliner e navigazione spaziale: `ingame_hud_view.py`, `outliner_view.py`, `gotobox_view.py`, `system_bodies_view.py`.
- Economia, pianeti e ricerca: `planet_view.py`, `market_view.py`, `expansion_planner_view.py`, `resettlement_economy_views.py`, `technology_view.py`.
- Flotte, basi stellari e combattimento: `fleet_view.py`, `fleet_manager_view.py`, `fleet_extra_views.py`, `ship_designer_view.py`, `starbase_view.py`, `combat_view.py`.
- Governo, impero e società: `government_view.py`, `edicts_policies_view.py`, `leaders_traditions_view.py`, `empire_mod_views.py`, `savegame_election_views.py`.
- Diplomazia, guerra, esplorazione e DLC: `diplomacy_view.py`, `diplomacy_trade_views.py`, `diplomacy_advanced_views.py`, `federation_war_view.py`, `politics_extra_views.py`, `event_view.py`, `exploration_views.py`, `anomaly_archaeology_views.py`, `discoveries_view.py`, `megastructure_shroud_views.py`, `megastructure_system_views.py`, `dlc_expansion_views.py`.
- Sistema e schermate meta: `system_meta_views.py` (`endscreen`, `advisor_window`, `tutorial_mission_window`, `focus_*`, `databank_window`, `musicplayer`, `bottombar_help_menu`, `startup_info_view`, `additional_content`, `credits`).

### Pipeline Vocale, Feed Proattivo e Navigazione
- `addon/appModules/stellaris_core/navigation.py`: `NavigationState` con ripristino cursore per `memory_key`, `normalize_volatile_label` e `last_change_kind`.
- `addon/appModules/stellaris_core/speech_priority.py` e `addon/appModules/stellaris_core/speech_pipeline.py`: coda vocale a priorità con deduplica e astrazione `SpeechSink`.
- `addon/appModules/stellaris_core/announcement_feed.py`: `FeedDiffTracker` (`OrderedDict` anti-flicker/anti-downgrade cap `64`), `AnnouncementHistory` (ultimi `100` annunci), `FeedVerbosity` e `process_hud_feed_tick`.
- `addon/appModules/stellaris_core/window_readout.py`: lettura contestuale automatica a 3 livelli, deduplica firma `event_window` (`2.5 s`) e avvisi console aperta.
- `addon/appModules/stellaris_platform/nvda_speech.py`: output voce/Braille NVDA, earcon con volumi di sicurezza e `wx.Timer` one-shot riutilizzabile per i suggerimenti ritardati.

### Atlante Galattico, Localizzazione e Notifiche Reali `CMessage*`
- `addon/appModules/stellaris_platform/win32_memory_backend.py`: handle processo Win32 in sola lettura e `get_exe_path()`.
- `addon/appModules/stellaris_platform/oldgui_structures.py`, `addon/appModules/stellaris_platform/oldgui_reader.py`, `addon/appModules/stellaris_platform/multiplayer_reader.py`, `addon/appModules/stellaris_platform/oldgui_schema.json`: decodifica widget Clausewitz, livelli di priorità Z-order, clipping (`CSmoothListBox`), `CCorneredTileSprite`, guardie pulsanti HUD inattivi (`galactic_community_button_window`, `tutorial_mission_window_docked`), scoperta Z-order multiplayer/cooperativa/lobby/chat e scansione `CListBox` server, lettura tooltip (`interface/core.gui`) e icone corpi celesti.
- `addon/appModules/stellaris_platform/galaxy_reader.py` e `addon/appModules/stellaris_core/galaxy_atlas.py`: stelle, iperlinee, confini, BFS, monitor flotte e diplomazia nel rispetto della nebbia di guerra.
- `addon/appModules/stellaris_platform/bookmark_store.py`: segnalibri JSON persistenti per campagna.
- `addon/appModules/stellaris_platform/localisation_loader.py` e `addon/appModules/stellaris_platform/message_reader.py`: risolutore localizzazioni dinamico da Steam/`dlc_load.json` (incluso suffisso `_cap`), lettore `CMessage*` fail-closed via lista observer `CButton+0xd8`, fallback Tier 2 su `message_icon` e `common/message_types/*.txt`, sanitizzazione chiavi grezze/token click/scope.
- `addon/appModules/stellaris_core/text_cleaner.py`, `addon/appModules/stellaris_core/widget_labels.py`, `addon/appModules/stellaris_core/reason_labels.py`: pulizia icone inline, deduplica IT/EN, etichette universali per pulsanti sola-icona e traduzione codici stato.

### Input, Tastierino, Impostazioni, Auto-Updater e Diagnostica
- `addon/appModules/stellaris_platform/action_executor.py`: clic asincroni Win32, rotellina, clic destro con attesa rilascio modificatori, `send_key_vk` asincrono e Safe Cursor Parking a 2 livelli (guardia `_motion_seq`).
- `addon/appModules/stellaris_platform/numpad_keymap.py`: `66` binding su 4 livelli tematici attivi solo con Bloc Num acceso, zero `Shift+Numpad`, `.` vuoto su `Control+Alt+Numpad`, zero conflitti con `clipboardEnhancement`.
- `addon/appModules/stellaris_core/i18n.py`, `addon/appModules/stellaris_core/locales/`, `addon/appModules/stellaris_core/help_catalog.py`, `addon/appModules/stellaris_platform/quick_navigator_dialog.py`: motore bilingue IT/EN, Aiuto Generale categorizzato, Aiuto Contestuale dinamico, Navigatore Rapido ricercabile.
- `addon/appModules/stellaris_core/settings_model.py`, `addon/appModules/stellaris_platform/nvda_settings.py`, `addon/appModules/stellaris_platform/settings_dialog.py`: impostazioni immutabili, persistenza `config.conf["stellarisAccess"]`, dialogo modale `wx.Dialog`.
- `addon/appModules/stellaris_core/update_model.py`, `addon/appModules/stellaris_platform/update_manager.py`: `BootGraceTracker` (`60 s`), annuncio versione all'avvio, auto-updater HTTPS asincrono su GitHub Releases con verifica SHA-256 e `manifest.ini`.
- `addon/appModules/stellaris_core/telemetry.py`, `addon/appModules/stellaris_platform/runtime_logger.py`, `addon/appModules/stellaris_core/dlc_compat.py`: log rotanti `LIGHT`/`DEBUG`, soppressione flood `detached` (`60 s`), export JSON sanitizzati, matrice compatibilità DLC.

---

## 4. Flussi End-to-End Lineari

### Ciclo di Polling e Resa Vocale
1. `stellaris.py` invoca `AccessibilityController.poll_once()` all'intervallo configurato (`150`, `200` o `300 ms`), con backoff più morbido sulle viste pesanti.
2. `OldGuiMemoryProvider.read_snapshot()` legge `g_pGui`, finestre dell'idler attivo, array Z-order (con breve retry a metà frame), `console_open`, avvisi e notifiche HUD, restituendo uno snapshot immutabile `ProbeSnapshot`.
3. `BootGraceTracker` sopprime gli errori attesi `invalid_g_pGui` durante i primi `60 s` di avvio prima del primo stato `READY`.
4. `quicksave_flow.tick_quicksave()` fa avanzare l'eventuale state machine attiva del salvataggio rapido prima della lettura ordinaria.
5. `views.builder.build_virtual_view()` trasforma la finestra attiva nella `VirtualView` semantica e `shortcut_flow.enrich_view_shortcuts_and_hints()` applica scorciatoie dirette e hint in modo idempotente.
6. `NavigationState.apply_view()` ripristina il cursore per `memory_key` e classifica `last_change_kind` (`view`, `subview`, `title`, `subtitle`).
7. Quando il silenzio del salvataggio rapido non è attivo, `window_readout.announce_view_change()` emette l'annuncio di Livello 1/2/3 e `announcement_feed.process_hud_feed_tick()` confronta avvisi/notifiche su `maingui`, registra tutte le notifiche simultanee in `AnnouncementHistory` e ne legge fino a 2 in coda.

### Salvataggio Rapido con Un Solo Tasto (`Control+S` / `Control+Numpad .`)
1. `trigger_quicksave()` chiude eventuali overlay virtuali, blocca in modo fail-closed menu principale, Ironman, console di debug e finestre modali, annuncia l'avvio ed entra in `pending_open_pause`.
2. Rilasciati i modificatori (`Ctrl`, `Shift`, `Alt`), `tick_quicksave()` invia `VK_ESCAPE` hardware asincrono via `SendInput` (evitando `Ctrl+Esc`) e passa a `wait_pause` (un singolo retry dopo `1.6 s` se resta su `maingui`).
3. Su `pause_menu` clicca `Salva Partita` (`wait_save_view`); su `savegame_view` legge `save_name`, clicca `Salva`, imposta `save_confirmed=True` ed entra in `after_save_click`.
4. Gestisce eventuali `popup_dialog` di sovrascrittura (`after_overwrite_click`); tornato su `pause_menu`, clicca `Riprendi` (fallback `VK_ESCAPE`) entrando in `wait_resume` (retry singolo dopo `1.6 s`, timeout esteso `8.0 s` con `save_confirmed=True`).
5. Su `maingui` riproduce il doppio suono ascendente e annuncia il completamento (`quicksave_ok`); se `wait_resume` scade dopo salvataggio confermato (ad esempio sotto autosave simultaneo), emette il suono di conferma, registra `quicksave_partial` e segnala chiaramente che il salvataggio è stato eseguito ma il menu di pausa è rimasto aperto.

### Lettura Asincrona Tooltip Nativi (`NVDA+D`)
1. `read_current_tooltip()` verifica che l'elemento corrente abbia un `target_point` valido e non clippato.
2. `Win32ActionExecutor.hover_client()` sposta il cursore in modo asincrono senza clic e attende `tooltip_wait_ms`.
3. `OldGuiMemoryProvider.read_active_tooltip()` legge il sotto-albero `interface/core.gui` in coda alla Z-order senza OCR.
4. Il testo viene ripulito, letto, registrato in `AnnouncementHistory`, e `park_cursor()` chiude subito il tooltip.

### Finestra di Grazia all'Avvio e Auto-Updater GitHub Releases
1. All'avvio dell'`AppModule` (fuori da `unittest`), `UpdateManager.start_startup_flow()` annuncia una volta `"StellarisAccess versione X.Y.Z"`.
2. Se `check_updates_on_startup` è attivo, un worker daemon interroga `https://api.github.com/repos/Nemex81/StellarisAccess/releases/latest` (timeout `4.5 s`, fail-silent su errori HTTP/rete).
3. `parse_github_release_payload()` restituisce `ReleaseInfo` solo per release pubbliche (non draft, non prerelease) strettamente più recenti di `ADDON_VERSION` con asset HTTPS in `ALLOWED_DOWNLOAD_HOSTS`.
4. Se la versione non è ignorata, `wx.CallAfter` apre il dialogo accessibile Sì/No/Ignora sul main thread.
5. Su `Sì`, scarica `.nvda-addon` e `.sha256` opzionale in `%TEMP%`, verifica SHA-256 e `manifest.ini`, installa via `addonHandler.installAddonBundle()` sul main thread e invoca `core.restart()` senza chiudere Stellaris.

### Guardia Console di Debug e Safe Cursor Parking
1. Quando `ProbeSnapshot.console_open` è `True`, `overlay_flow.guard_console_open()` blocca gli overlay virtuali ed emette un promemoria vocale (`notify_console_nav_passthrough`, cooldown `4 s`) lasciando passare i tasti nativamente alla console.
2. `Win32ActionExecutor.park_cursor()` applica parcheggio Livello 1 (barra titolo/fuori client) o Livello 2 (zona morta in-client fullscreen `(0.22*w, 0.90*h)`, alternativa `0.72*w`), protetto da `_motion_seq` contro azioni asincrone tardive.

---

## 5. Invarianti Architetturali, Test e Pipeline di Rilascio

- **Verifica automatica**: `python -m unittest discover -s tests -q` esegue `56+` file di test (`344+` test che includono purezza AST, assenza di `WriteProcessMemory`, UTF-8 senza BOM e CRLF, parità localizzazioni e guardia anti-drift documentale `tests/test_docs_architecture_api.py`).
- **Limiti dimensionali moduli**: `addon/appModules/stellaris.py <= 250` righe; `controller.py < 1500` righe; `localisation_loader.py < 800` righe; `locales/help_*.py < 800` righe.
- **Compilazione traduzioni**: `tools/compile_po.py` compila `addon/locale/it/LC_MESSAGES/nvda.po` in `nvda.mo` in pure Python.
- **Pacchettizzazione e deploy**: `scripts/build_nvda_addon_package.ps1` genera `dist/stellaris-<version>.nvda-addon` da `addon/` (escludendo `__pycache__`, `.pyc`, `.pyo`, `.gitkeep`) più `.sha256`; `scripts/deploy_nvda_addon.ps1` esegue il deploy `1:1` con verifica SHA-256.
