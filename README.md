# StellarisAccess v2.0.0 (Fase 8: Avvio Pulito, Auto-Updater GitHub e Copertura Completa Fascia A)

Addon NVDA nativo, **Zero Mouse**, **Zero OCR** e **100% in sola lettura esterna** (`PROCESS_VM_READ`) per rendere *Stellaris* (`4.6.2 (9281) Corona Borealis`, Build Steam `27144646`) accessibile con sintesi vocale, tastiera completa e tastierino numerico.

## Novita' v2.0.0
- **Tastierino Numerico tematico a 4 livelli (solo Bloc Num acceso)**: navigazione e controllo immediato senza modificatore (`1/3` salto di 5 voci, `0` Pausa/attiva, `+`/`-` velocità nativa), azioni estese e cronologia annunci su `Control+Alt+Numpad` (senza `Shift` e con `.` lasciato vuoto per sicurezza anti `Ctrl+Alt+Canc`), schermate e letture HUD su `Alt+Numpad`, segnalibri e salvataggio rapido su `Control+Numpad` (`1..9`, `0`, `.`) più salva segnalibro e parcheggia cursore su `NVDA+Numpad` (`1..9`, `0`) — zero conflitti con `clipboardEnhancement`. Aiuto generale, impostazioni e conferma primaria restano sulle scorciatoie principali. Con Bloc Num spento il tastierino resta libero per NVDA.
- **Hardening notifiche e UX Fascia A (Lotto 9)**: anti-flicker e anti-downgrade sulle notifiche in chiusura (`OBS-F8-09`), storico completo per notifiche simultanee, guardia `tutorial_mission_window_docked`, sanitizzazione di chiavi grezze/token click/scope non risolti su notifiche e avvisi (`AN-F8-11`/`12`, `OBS-F8-10`/`11`), nome risorsa nei pulsanti acquisto/vendita del Mercato (`OBS-F8-12`), resilienza `wait_pause`/`wait_resume` su `Control+S` (`AN-F8-13`, `OBS-F8-13`) e rifiniture su `databank_window`, `home_base_view`, `credits` e `galaxy_view`.
- **Fix notifiche HUD reali (`message_reader.py`)**: lettura diretta e validata fail-closed di `CMessage*` (titolo, descrizione, variabili `$TOKEN$` ed extra), fallback automatico sull'icona `message_icon` tramite i `437` tipi in `common/message_types/*.txt`, e ID stabile anti-spam (`message_<addr>`) contro i falsi ri-annunci.
- **Fix blocco Comunità Galattica (`oldgui_reader.py`)**: il pulsante HUD persistente `galactic_community_button_window` (`2264+`) non maschera più `maingui` quando la finestra Comunità Galattica è chiusa.
- **Fix console di debug e fluidità NVDA**: `send_key_vk` asincrono con attesa rilascio modificatori, avvisi espliciti se la console di debug è aperta e backoff polling ammorbidito sulle viste pesanti (`planet_view`).
- **Salvataggio rapido (`Control+S`)**: apre il Menu di Pausa, clicca `Salva Partita`, conferma il salvataggio, richiude i menu e conferma con effetto sonoro dedicato e annuncio vocale (protetto su Ironman, menu principale, console e dialoghi).
- **Copertura semantica completa Fascia A (`v1.9.2` - `v2.0.0`)**: promosse 60 viste da Fascia B a Fascia A in moduli bilingue IT/EN dedicati (`anomaly_archaeology_views.py`, `savegame_election_views.py`, `diplomacy_trade_views.py`, `empire_mod_views.py`, `fleet_extra_views.py`, `megastructure_shroud_views.py`, `diplomacy_advanced_views.py`, `dlc_expansion_views.py`, `system_meta_views.py`) con sezioni strategiche e riepiloghi `Ctrl+R`.
- **Hardening thread-safety auto-updater**: annunci e dialoghi GitHub Releases sempre serializzati sul main thread `wx.CallAfter`.

## Novita' v1.9.1
- **Avvio pulito e auto-updater GitHub**: soppressione del falso errore di lettura memoria durante il caricamento iniziale (`BootGraceTracker` `60 s`), annuncio automatico nome e versione dell'addon all'avvio, controllo asincrono fail-silent delle release pubbliche su `Nemex81/StellarisAccess` con dialogbox Sì/No/Ignora, verifica manifest/SHA-256, installazione atomica `AddonBundle` e opzione in Impostazioni (`Alt+Shift+S`).

## Novita' v1.9.0
- **Aiuto Generale categorizzato a due livelli (`NVDA+H` / `Alt+H`)**: elenco categorie con nome e conteggio comandi, `Su`/`Giù` scorre, `Freccia Destra`/`Invio` apre categoria, `Freccia Sinistra` esce ripristinando la stessa categoria, `Escape` e `Backspace` fungono da Indietro (chiudono l'aiuto dall'elenco categorie). Dentro una categoria `Freccia Destra` resta sulla voce segnalando che non ci sono sottomenù disponibili. `Backspace` fuori dall'aiuto passa nativamente al gioco.
- **Stabilità log e copertura eventi/dialoghi**: stop flood `WARNING` in stato `detached` (transizione + heartbeat ogni `60 s` e log di recupero a `READY`), fallback Z-order ancorato per le `14` varianti evento `option_button` (enclavi, crisi, reclutamento leader), scansione estesa coda `popup_dialog` (`40` → `80` nodi), priorità `tier = 4` su `popup_dialog`/`popup_view` e `tier = 3` su `pause_menu`/`settings_view`/`rename_dialog`.
- **Fix da simulazione live (`2211 → 2213`)**: opzioni cliccabili `BUTTON` su `options_box` (Primo Contatto, Archeologia e Fenditure Astrali), etichette bilingue per `pin_button` e `selected` in `situation_log` e correzione ordinali flotta `%SEQ%` (`1ª Flotta` anziché `Cª Flotta 1`).

## Novita' v1.8.6
- **Stabilità finestre evento (`oldgui_reader.py`, `window_readout.py`)**: retry breve su Z-order vuoto a metà frame, cache validata fail-closed sui soli pulsanti opzione dell'evento attivo, deduplica per firma `(titolo, descrizione, opzioni)` (`2.5s`), avviso bilingue IT/EN se la console di debug è aperta durante un evento ed estensione scansione pulsanti accessori specifici su Z-order (esclusi controlli di altre finestre note).

## Novita' v1.8.5
- **Revisione finale Fase 6 (`10` moduli + manuale utente)**: estrazione del pannello secondario agende/seggi in `council_view` (`focus_key="council_view:side"` vs `"council_view:main"`) e `hint=desc` su `empire:menu`; hint bilingui sicuri in `edicts_policies_view.py` (tupla sezioni invariata), `leaders_traditions_view.py` (`focus_key` `traditions_view:alt`/`overview`), `diplomacy_view.py` (filtro `filters` invariato), `federation_war_view.py`, `discoveries_view.py` (`cull` protetto), `exploration_views.py` (`info_first=True`), `politics_extra_views.py`, `megastructure_system_views.py`; `generic_view_builder.py` con `announce_value=True` sui dropdown, `info_first: bool = False`, opzioni `/expanded` portate in cima (`focus_key="...:dropdown"`) e helper `enrich_generic_items_hints`. Manuale giocatore aggiornato a `v1.8.5`.

## Novita' v1.8.4
- **Revisione `7` moduli militari/ricerca/eventi**: memoria focus separata (`focus_key`) in `technology_view`, `fleet_manager_view` e `starbase_view`; stato `checked` su `tech:res_tab:*`; `"Ordini Rapidi"` prima di `"Navi della Flotta"` e ID stabili in `fleet_view`; avvisi progettista isolati in `"Avvisi Progetto"` (`ship_designer_view`); `announce_value=True` su modelli/moduli/code; prefisso `Alleati`/`Nemici` su `combat_stats_view`; hint bilingui con guardie `enabled`/`clipped`/distruttive.

## Novita' v1.8.3
- **Revisione `4` moduli economici/planetari**: memoria focus separata per ciascuno dei `9` pannelli laterali di `planet_view` (`focus_key`) con raggruppamento `/row_\d+` e spostamento istruzioni `planet:queue:*` in `hint`; `announce_value=True` su `market:res:*` e stato `checked` su `monthly_trade:buy`/`sell`; `announce_value=True` e `clip_kwargs` su `exp:planet:*`/`col:source:*` con descrizione conferma colonizzazione in `hint`; `announce_value=True` sui `DROPDOWN` e hint contestuali in `resettlement_economy_views.py`.

## Novita' v1.8.2
- **Revisione `12` finestre base e spaziali**: stato scheda attiva in `settings_view`, righe salvataggio `BUTTON` raggruppate in `loadgame_view`, `focus_key` separato in `game_setup` ed `empire_creation`, `announce_value=True` su `galaxy_atlas.py`, hint contestuali di dominio su menu, pause, popup, HUD, `start_screen`, `outliner`/`outliner_options`, `gotobox` e `system_bodies`, e fix `_smart_close_map["savegame_view"]`.

## Novita' v1.8.1
- **Scorciatoie dirette in-finestra (`shortcut_flow.py`)**: `Alt+1..9`/`Alt+0` sui controlli prioritari, `Ctrl+Tab`/`Ctrl+Shift+Tab`/`Alt+Shift+1..9` sulle schede, `Ctrl+Invio` conferma primaria, `Ctrl+F` ricerca/Navigatore Rapido, `Alt+Sinistra`/`Alt+Destra` entita' omologhe.
- **Suggerimenti ritardati e Help Contestuale Dinamico**: lettura non interrompente di scorciatoia e descrizione del controllo dopo la pausa configurata in `Alt+Shift+S` (`announce_control_hints` + `tooltip_wait_ms`), con protezione Braille e sezione dinamica `Scorciatoie Dirette Controlli` in `Alt+Shift+H`.
- **Memoria focus per sotto-finestre (`VirtualView.focus_key`)**: preserva la posizione cursore aprendo e chiudendo pannelli laterali.

## Novita' v1.8.0
- **Lettura automatica contestuale a `3` livelli (`window_readout.py`)**: annuncio completo su dialoghi/eventi/menu compatti (Livello 1), riepilogo strutturato con sezioni/controlli/tasti rapidi sulle finestre gestionali (Livello 2) e aggiornamento sintetico anti-spam sui cambi interni con debounce `0.6s` su `gotobox` (Livello 3).
- **Rilettura universale `Ctrl+R`**: affiancata a `Numpad /` con copertura completa tramite `format_view_summary` (inclusi `fleet_view`, `outliner`, `gotobox`, `settings_view`, `empire:menu`, aiuti e viste generiche).
- **Impostazione `auto_read_window_content` (`Alt+Shift+S`)**: attiva o disattiva la lettura automatica di contenuto e tasti rapidi all'apertura delle finestre (gli eventi prioritari restano sempre `CRITICAL`).

## Novita' v1.7.2
- **Bonifica Playtest Cieco (Lotti 1–5)**: ripristinati slot ricerca, tradizioni/ascensione, opzioni Outliner, nuova partita/`start_screen`, ordini flotta e chiusura `Escape`, slot edifici `4.6.2`/armate, nomi risorse mercato, parser dedicato `council_view` con tratti `leader_trait_*`, `outliner`/`system_bodies`/`gotobox`/atlante, viste Gestione Impero, coda `starbase_view`, uniformità `VirtualItemKind.TAB`, deduplica testuale IT/EN, retry singolo `CCheckBox` su stato transitorio `None` e ID stabili `hud:bottom:<nome>`.

## Novita' v1.7.1

- **Vista dedicata Editti e Politiche (`edicts_policies_view.py`)**: sezioni `Politiche`, `Editti`, `Schede` e `Azioni`, supporto `CCorneredTileSprite` (`0x27925E8`) per categorie, politiche e opzioni nidificate cliccabili (e intestazioni Outliner), `Fondo Editti`, stato attivo/inattivo editti e pulizia token icona `\x13nome|frame`.
- **Revisione completa caselle di controllo (`CCheckBox` / `CButton` checkbox)**: corretto `checked_state_value = 1` con fallback su frame sprite `0x1A8`, annuncio esplicito del cambio stato post-clic (`selezionata`/`non selezionata`/`invariata`) e stato ignoto (`stato non disponibile`).
- **Fix `gotobox`, anti-loop `Escape` e `main_bottom`**: priorita' Z corretta per `gotobox` e `ambient_object_view`, chiusura diretta e navigazione risultati/opzioni in `gotobox`, protezione anti-loop su `Escape` negli editbox, e coesistenza `main_bottom` con `maingui` (*Base natale* e barra inferiore attivi).

## Novita' v1.7.0

- **Finestra Impostazioni interna (`Alt+Shift+S` / `NVDA+Alt+Shift+S`)**: dialogo modale `wx.Dialog` dentro Stellaris (zero `GlobalPlugin`, nessun conflitto con NVDA `2026.3.3`) persistito su `config.conf["stellarisAccess"]` con 10 opzioni essenziali (lingua addon `auto`/`it`/`en`, verbosita' annunci, annunci posizione lista, effetti sonori, volume earcon `5-40`, Braille, livello log, parcheggio automatico cursore, attesa tooltip, intervallo polling) e 2 azioni (`Apri cartella log`, `Ripristina predefiniti`).
- **Output bilingue IT/EN completo dell'addon**: motore pure-Python `i18n.py` + cataloghi `locales/*.py`, descrizione `manifest.ini` inglese con traduzione italiana in `addon/locale/it/manifest.ini` e `addon/locale/it/LC_MESSAGES/nvda.po`/`.mo` per tutte le descrizioni `@script`. Le stringhe di gioco restano gestite esclusivamente da Stellaris e dalle mod attive in `dlc_load.json`.
- **Pulizia `localisation_loader.py`**: rimossa la priorita' forzata verso la mod `2611194666` e il fallback assoluto su cartella italiana; ora rispetta fedelmente `dlc_load.json` (`enabled_mods`) e la lingua configurata in `settings.txt`.

## Copertura v1.6.0

- **Localizzazione italiana completa e scoperta dinamica Steam**: `localisation_loader.py` rileva automaticamente la libreria Steam e la mod italiana da eseguibile/registro/`libraryfolders.vdf`/`dlc_load.json` (`34.898` voci in `~0,7s` anche fuori da `C:`), nuovo `reason_labels.py` per tutti i codici di stato/errore, estensione `text_cleaner.py` e `widget_labels.py` (zero inglese grezzo nei fallback).
- **Copertura estesa finestre, dialoghi e widget**: `dropDownBoxType.expanded_window`, `CIcon` mirato, `CGridBox (gui_object_offset=0x00)`, `scrollbarType` generici, `outliner_options` in Z-order, popup modali con `CEditBox`/`CCheckBox`/`AgreeAll`/`OptionA-C` (`rename_dialog`, `text_input_popup_window`), 14 varianti di eventi diplomatici/enclavi/leader/crisi, `generic_view_builder.py` raggruppato per riga su fallback generico e 21+ viste condivise, completamento `planet_view`/`fleet_view`/`market_view`/`settings_view`/`technology_view`/`ingame_hud_view`, e 5 nuovi moduli dedicati (`exploration_views.py`, `ship_designer_view.py`, `resettlement_economy_views.py`, `politics_extra_views.py`, `megastructure_system_views.py`).
- **Nuovi comandi tastiera**: clic destro sul controllo corrente (`Menu Contestuale` / `Shift+F10`), scorrimento manuale elenco (`Alt+PagSu` / `Alt+PagGiù`), passo rapido `5` su `SPIN_OPTION`, uscita sicura con `Escape` dalla modifica testo (`EDITBOX`).

- Menu Principale, Impostazioni con regolazione cursori e selettori, Carica Partita, **Menu di Pausa** e **finestre modali di conferma** (`popup_dialog_view.py` con `Annulla` sicuro e supporto `Escape`).
- **Nuova Partita / Dettagli Partita e Galassia** con righe accoppiate (`Difficolta'`, `Dimensione Galassia`, `Densita' Iperlinee`, `Imperi IA`, `IA Avanzate`, `Imperi Caduti`, caselle `Ironman` e `Casuale`, 9 forme galassia, `Scorri Impostazioni Su/Giu'`).
- **Creazione Impero Personalizzato** (`customize_species` e sotto-editor con `CEditBox`, tratti, origine, governo, etiche, bandiera, consigliere, riepilogo e validazione).
- HUD di partita, tempo, velocita', risorse, **Bilancio Imperiale** (`Alt+I`), avvisi e notifiche HUD localizzati in italiano (`alerticon` `GFX_alert_*` e chiavi messaggio), e **Outliner** virtualizzato (`Alt+O`).
- **Atlante Galattico Dinamico** (`Alt+G`) con rispetto assoluto della nebbia di guerra, iperlinee, confini chiusi, corpi celesti interattivi, ricerca rapida (`Alt+F`) e segnalibri persistenti per partita (`Alt+Shift+B`, `NVDA+Numpad 1..9`, `Control+Numpad 1..9`).
- **Corpi Celesti del Sistema** (`Alt+B` / `NVDA+Alt+B`): puntamento e selezione diretta del singolo pianeta, stella o asteroide nella vista sistema con depositi sfruttati/non sfruttati, anomalie e ordini `Alt+Shift+Invio` (alias `Control+Shift+Invio`).
- **Scoperte e Reliquie dedicata** (`discoveries_view.py`): schede deduplicate `Z/X/C/V`, riepilogo, azioni manufatti, azioni astrali, collezione, vivario e chiusura sicura clampata nel viewport.
- Flotte, ordini (`Alt+Q`), menu ordini contestuale (`Control+Shift+Invio`), Gestore Flotte (`Alt+V`), Pianificatore Espansione e Colonizzazione (`Alt+P`), Basi Stellari e Cantieri (`Z/X/C/V`), monitor combattimenti (`Alt+C`).
- Eventi prioritari, Ricerca Scientifica (`Alt+K`), Scheda Pianeta (`CGridBox`), Mercato Interno e Scambi Mensili Automatici (`Alt+M`).
- **Governo, Diplomazia e Guerra**: Menu Rapido 12 schermate laterali (`Alt+U`), Governo e Consiglio (`Alt+J`), Leader, Tradizioni, Benefici di Ascensione, Specie, Contatti, Diplomazia, Primo Contatto, Spionaggio, Accordi, Federazione, Comunita' Galattica, Rivendicazioni e monitor RAM read-only (`Alt+W`).
- **Smart Hover Tooltip Nativi** (`NVDA+D`, `Alt+Shift+D`, `Numpad *`): lettura diretta dalla memoria `interface/core.gui` senza OCR, asincrona, con chiusura automatica del tooltip e parcheggio sicuro del cursore.
- **Safe Cursor Parking Scalabile** (`Alt+Shift+P`, `NVDA+Alt+P`): strategia a 2 livelli (off-client/titlebar/multi-monitor e zona morta in-client fullscreen) riusata automaticamente dopo click, dopo lettura tooltip, su cambio finestra e su recupero focus nei bordi edge-scroll.
- **31 nuovi offset `CInGameIdler`** (incluso `Scoperte`), rilevamento `dynamic_overlay` con `maingui` aperto, **guardia clipping e auto-scorrimento** elenchi lunghi (`CSmoothListBox + 0x278`).
- Risolutore etichette universale (`widget_labels.py`) con supporto `sprite_name`, vista generica potenziata (`EDITBOX`, `CHECKBOX`, `SPINNER`, `SLIDER`, pulsanti sola-icona) e copertura 100% aiuti contestuali.

## Architettura

- `addon/appModules/stellaris.py`: router NVDA sottile (`250` righe, limite `<= 250`).
- `addon/appModules/stellaris_core/`: logica pure-Python (AST-Pure, zero dipendenze da `ctypes`, `wx` o `api`), controller modularizzato con `atlas_flow.py`, `overlay_flow.py` e `hud_readout_flow.py`, viste virtualizzate, Atlante Galattico, Corpi Celesti, matrice DLC/checksum (`dlc_compat.py`), help catalog, pipeline vocale e telemetria.
- `addon/appModules/stellaris_platform/`: lettore read-only `pdx_oldgui` (`oldgui_reader.py`), lettore galattico read-only (`galaxy_reader.py`), schema `oldgui_schema.json`, localizzazione lazy estesa (`localisation_loader.py`), action executor e archivio segnalibri JSON.
- `docs/manuale_utente/README.md`: manuale giocatore completo con tutti i comandi in stile `CK3Access`.
- `CHANGELOG.md`: cronologia completa delle versioni da `v0.1.0` a `v2.0.0`.
- `addon/doc/it/readme.html` e `addon/doc/en/readme.html`: guide sintetiche accessibili direttamente da NVDA.

## Garanzia Checksum, DLC e Multiplayer

- Nessuna scrittura in memoria del gioco (`PROCESS_VM_READ` esclusivo) e nessuna modifica ai file di installazione di Stellaris (`checksum_manifest.txt` intatto).
- Compatibile con **Ironman**, **Obiettivi Steam** e **Multiplayer**.
- Verificato su `Stellaris 4.6.2 (9281)` con Utopia, Synthetic Dawn, Horizon Signal, Arachnoid Portrait Pack e mod `Stellaris Traduzione Italiana` (`2611194666`).
- Le altre espansioni ufficiali (Federations, Nemesis, Overlord, Galactic Paragons, First Contact, The Machine Age, Astral Planes, Cosmic Storms, Grand Archive, BioGenesis) sono supportate tramite scansione dinamica `pdx_oldgui` e fallback generico navigabile.

## Test

```powershell
python -m unittest discover -s tests -q
```

Stato verificato su `v2.0.0`: suite automatica `unittest` (`344/344` test superati, inclusa stabilità `event_window`, notifiche reali `CMessage*`, `Control+S` e tastierino 4 livelli), purezza AST, contratti di packaging e simulazione live oltre `100` anni (`2268` fino a `2324.01.01`).

## Autori

Sviluppato da Luca & Antigravity (con revisione di Codex) secondo governance Astralis 3.
