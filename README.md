# StellarisAccess v1.0.0

Addon NVDA nativo, **Zero Mouse**, **Zero OCR** e **100% in sola lettura esterna** (`PROCESS_VM_READ`) per rendere *Stellaris* (`4.6.2 (9281) Corona Borealis`, Build Steam `27144646`) accessibile con sintesi vocale, tastiera completa e tastierino numerico.

## Copertura v1.0.0

- Menu Principale, Impostazioni con regolazione cursori e selettori, Carica Partita, Nuova Partita.
- **Creazione Impero Personalizzato** (`customize_species` e sotto-editor con `CEditBox`, tratti, origine, governo, etiche, bandiera, consigliere, riepilogo e validazione).
- HUD di partita, tempo, velocita', risorse, **Bilancio Imperiale** (`Alt+I`), avvisi, notifiche e **Outliner** virtualizzato (`Alt+O`).
- **Atlante Galattico Dinamico** (`Alt+G`) con rispetto assoluto della nebbia di guerra, iperlinee, confini chiusi, corpi celesti decodificati ricorsivamente, ricerca rapida (`Alt+F`) e segnalibri persistenti per partita (`Alt+Shift+B`, `Control+Shift+Numpad 1..9`, `Control+Numpad 1..9`).
- Flotte, ordini (`Alt+Q`), menu ordini contestuale (`Control+Shift+Invio`), Gestore Flotte (`Alt+V`), Pianificatore Espansione e Colonizzazione (`Alt+P`), Basi Stellari e Cantieri (`Z/X/C/V`), monitor combattimenti (`Alt+C`).
- Eventi prioritari, Ricerca Scientifica (`Alt+K`), Scheda Pianeta (`CGridBox`), Mercato Interno e Scambi Mensili Automatici (`Alt+M`).
- **Governo, Diplomazia e Guerra**: Menu Rapido 12 schermate laterali (`Alt+U`), Governo e Consiglio (`Alt+J`), Leader, Tradizioni, Benefici di Ascensione, Specie, Contatti, Diplomazia, Primo Contatto, Spionaggio, Accordi, Federazione, Comunita' Galattica, Rivendicazioni e monitor RAM read-only (`Alt+W`).
- Aiuto generale (`F1` / `Alt+H` / `NVDA+H`), aiuto contestuale (`Alt+Shift+H`), telemetria a 2 livelli (`Alt+Shift+L`) ed export diagnostico JSON (`NVDA+Shift+D`).

## Architettura

- `addon/appModules/stellaris.py`: router NVDA sottile (entro 250 righe).
- `addon/appModules/stellaris_core/`: logica pure-Python (AST-Pure, zero dipendenze da `ctypes`, `wx` o `api`), viste virtualizzate, Atlante Galattico, matrice DLC/checksum (`dlc_compat.py`), help catalog, pipeline vocale e telemetria.
- `addon/appModules/stellaris_platform/`: lettore read-only `pdx_oldgui` (`oldgui_reader.py`), lettore galattico read-only (`galaxy_reader.py`), schema `oldgui_schema.json`, localizzazione lazy, action executor e archivio segnalibri JSON.
- `addon/doc/it/readme.html` e `addon/doc/en/readme.html`: manuali utente completi v1.0.0.

## Garanzia Checksum, DLC e Multiplayer

- Nessuna scrittura in memoria del gioco (`PROCESS_VM_READ` esclusivo) e nessuna modifica ai file di installazione di Stellaris (`checksum_manifest.txt` intatto).
- Compatibile con **Ironman**, **Obiettivi Steam** e **Multiplayer**.
- Verificato su `Stellaris 4.6.2 (9281)` con Utopia, Synthetic Dawn, Horizon Signal, Arachnoid Portrait Pack e mod `Stellaris Traduzione Italiana` (`2611194666`).
- Le altre espansioni ufficiali (Federations, Nemesis, Overlord, Galactic Paragons, First Contact, The Machine Age, Astral Planes, Cosmic Storms, Grand Archive, BioGenesis) sono supportate tramite scansione dinamica `pdx_oldgui` e fallback generico navigabile.

## Test

```powershell
python -m unittest discover -s tests -q
```

## Licenza e Autori

Sviluppato da Luca & Antigravity (con revisione di Codex) secondo governance Astralis 3.
