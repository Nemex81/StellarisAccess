# StellarisAccess v1.5.2 (Hotfix Chiusura Escape Menu Ordini + Clic Destro Ordini + Corpi Celesti)

Addon NVDA nativo, **Zero Mouse**, **Zero OCR** e **100% in sola lettura esterna** (`PROCESS_VM_READ`) per rendere *Stellaris* (`4.6.2 (9281) Corona Borealis`, Build Steam `27144646`) accessibile con sintesi vocale, tastiera completa e tastierino numerico.

## Copertura v1.5.2

- Menu Principale, Impostazioni con regolazione cursori e selettori, Carica Partita, **Menu di Pausa** e **finestre modali di conferma** (`popup_dialog_view.py` con `Annulla` sicuro e supporto `Escape`).
- **Nuova Partita / Dettagli Partita e Galassia** con righe accoppiate (`Difficolta'`, `Dimensione Galassia`, `Densita' Iperlinee`, `Imperi IA`, `IA Avanzate`, `Imperi Caduti`, caselle `Ironman` e `Casuale`, 9 forme galassia, `Scorri Impostazioni Su/Giu'`).
- **Creazione Impero Personalizzato** (`customize_species` e sotto-editor con `CEditBox`, tratti, origine, governo, etiche, bandiera, consigliere, riepilogo e validazione).
- HUD di partita, tempo, velocita', risorse, **Bilancio Imperiale** (`Alt+I`), avvisi e notifiche HUD localizzati in italiano (`alerticon` `GFX_alert_*` e chiavi messaggio), e **Outliner** virtualizzato (`Alt+O`).
- **Atlante Galattico Dinamico** (`Alt+G`) con rispetto assoluto della nebbia di guerra, iperlinee, confini chiusi, corpi celesti interattivi, ricerca rapida (`Alt+F`) e segnalibri persistenti per partita (`Alt+Shift+B`, `Control+Shift+Numpad 1..9`, `Control+Numpad 1..9`).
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

- `addon/appModules/stellaris.py`: router NVDA sottile (`247` righe, limite `<= 250`).
- `addon/appModules/stellaris_core/`: logica pure-Python (AST-Pure, zero dipendenze da `ctypes`, `wx` o `api`), controller modularizzato con `atlas_flow.py`, `overlay_flow.py` e `hud_readout_flow.py`, viste virtualizzate, Atlante Galattico, Corpi Celesti, matrice DLC/checksum (`dlc_compat.py`), help catalog, pipeline vocale e telemetria.
- `addon/appModules/stellaris_platform/`: lettore read-only `pdx_oldgui` (`oldgui_reader.py`), lettore galattico read-only (`galaxy_reader.py`), schema `oldgui_schema.json`, localizzazione lazy estesa (`localisation_loader.py`), action executor e archivio segnalibri JSON.
- `docs/manuale_utente/README.md`: manuale giocatore completo con tutti i comandi in stile `CK3Access`.
- `CHANGELOG.md`: cronologia completa delle versioni da `v0.1.0` a `v1.0.3`.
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

Stato verificato su `v1.5.2`: **146/146 test superati**.

## Autori

Sviluppato da Luca & Antigravity (con revisione di Codex) secondo governance Astralis 3.
