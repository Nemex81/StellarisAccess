# Manuale Giocatore — StellarisAccess v2.1.0

Questo manuale descrive in formato lineare ottimizzato per **NVDA**, tastiera completa e tastierino numerico tutte le funzioni e i comandi di **StellarisAccess `v2.1.0`** per **Stellaris `4.6.2 (9281) Corona Borealis`** (Build Steam `27144646`).

---

## 1. Requisiti, Installazione e Sicurezza

- **Screen reader**: NVDA `2023.1` o successivo (collaudato su NVDA `2026.3.3`).
- **Gioco**: Stellaris `4.6.2 (9281)` in esecuzione.
- **Lingua dell'addon e del gioco**: StellarisAccess rileva automaticamente la lingua di NVDA (Italiano o Inglese) e consente di cambiarla in qualsiasi momento dalla finestra **Impostazioni StellarisAccess** (`Alt+Shift+S` o `NVDA+Alt+Shift+S`). Le stringhe del gioco restano gestite esclusivamente da Stellaris e dalle mod abilitate in `dlc_load.json`.
- **Mod consigliata**: *Stellaris Traduzione Italiana* (Steam Workshop ID `2611194666`). La vecchia mod *Screen reader friendly UI* (`2184749828`) non e' necessaria ed e' sostituita dalle viste virtualizzate native.
- **Installazione**: apri `dist\stellaris-2.1.0.nvda-addon` con NVDA, conferma l'installazione e riavvia NVDA.
- **Avvio pulito e controllo aggiornamenti (`v2.1.0`)**: durante lo splash screen iniziale StellarisAccess sopprime per `60` secondi i falsi avvisi di memoria non disponibile, annuncia in automatico nome e versione dell'addon (`"StellarisAccess versione 2.1.0."`) e verifica in background se è disponibile una nuova release pubblica su `Nemex81/StellarisAccess`. Se presente, propone una finestra accessibile `Sì, aggiorna ora` / `No, più tardi` / `Ignora questa versione` (verifica HTTPS, manifest e SHA-256 prima di installare e riavviare solo NVDA). Puoi disattivare il controllo automatico nelle Impostazioni (`Alt+Shift+S`).
- **Copertura semantica completa Fascia A (`v2.0.0`)**: tutte le viste di gioco principali, secondarie, DLC e di sistema (anomalie, archeologia, salvataggi, elezioni, leader, scambi, diplomazia avanzata, economia, specie, governo, flotta, megastrutture, Sudario, Banca Dati, Lettore Musicale, Consigliere, Tutorial, Fine Partita, Crediti, Contenuti Aggiuntivi) sono virtualizzate in italiano e inglese con riepilogo `Ctrl+R`.
- **Sicurezza memoria e checksum**: StellarisAccess legge solo tramite `PROCESS_VM_READ`, non scrive mai nella memoria del gioco, non modifica alcun file nella cartella di installazione di Stellaris (`checksum_manifest.txt` intatto) ed e' pienamente compatibile con **Ironman**, **Obiettivi Steam** e **Multiplayer**.
- **Nebbia di guerra rigorosa**: Atlante Galattico, segnalibri e monitor diplomatico espongono soltanto sistemi, iperlinee, corpi celesti e imperi legalmente conosciuti dal giocatore.

---

## 2. Aiuto e Guida Vocale in Gioco

- `NVDA+H` o `Alt+H`: apre o chiude l'Aiuto Generale a due livelli (prima l'elenco delle categorie con il numero di comandi presenti). Usa `Su`/`Giù` per scegliere la categoria o scorrere i comandi, `Freccia Destra` o `Invio` per entrare nella categoria, `Freccia Sinistra` per uscire tornando alla categoria precedente, ed `Escape` o `Backspace` come Indietro (dall'elenco categorie chiudono l'aiuto). Dentro una categoria `Freccia Destra` resta sulla voce corrente segnalando che non ci sono sottomenù disponibili. `F1` resta nativo di Stellaris per aprire Governo.
- `Alt+Shift+H`, `NVDA+Shift+H` o `Control+Alt+Numpad /` (Bloc Num acceso): apre o chiude l'aiuto contestuale filtrato sulla schermata, pannello o finestra modale attiva (copertura 100%). Include dinamicamente la sezione **Scorciatoie Dirette Controlli** con le combinazioni attive della finestra corrente e il riepilogo del tastierino numerico.

---

## 3. Navigazione Schermate, Sezioni, Cursori e Testo

- **Tastierino Numerico tematico a 4 livelli (solo con Bloc Num acceso)**: con Bloc Num spento l'intero tastierino resta libero per il cursore di controllo di NVDA; nei campi di testo le cifre `0..9` e `.` passano al gioco per scrivere numeri.
  - **Livello 1 (nessun modificatore — navigazione e controllo immediato)**: `8`/`2` voce precedente/successiva, `4`/`6` valore/categoria, `7`/`9` sezione, `1`/`3` salto di `5` voci, `5` rilegge, `0` Pausa o attiva, `Invio` attiva, `/` riepilogo, `*` tooltip nativo, `.` silenzio, `+`/`-` velocità nativa di Stellaris.
  - **Livello 2 (`Control + Alt + Numpad` — azioni estese finestra e cronologia)**: `7`/`1` prima/ultima voce, `4`/`6` regolazione di `5` passi, `8`/`2` scorri elenco, `9`/`3` scheda successiva/precedente, `5` dove sono, `0` indietro/chiudi, `Invio` clic destro, `/` aiuto contestuale, `*` Navigatore Rapido, `-`/`+` cronologia annunci. `Control+Alt+Numpad .` è lasciato intenzionalmente vuoto per evitare `Ctrl+Alt+Canc` su Windows.
  - **Livello 3 (`Alt + Numpad` — schermate e letture HUD)**: `Alt+7` Outliner, `Alt+8` Atlante, `Alt+9` Corpi Celesti, `Alt+4` Ricerca, `Alt+5` Governo, `Alt+6` Mercato, `Alt+1` Gestore Flotte, `Alt+2` Espansione, `Alt+3` Menu Impero, `Alt+0` Ricerca Sistemi, `Alt+/` data, `Alt+*` risorse, `Alt+-` avvisi, `Alt++` ordini flotta, `Alt+Invio` menu ordini mappa, `Alt+.` bilancio.
  - **Livello 4 (`Control + Numpad` e `NVDA + Numpad` — segnalibri, salvataggio, cursore e capitale)**: `Control+1..9` vai allo slot segnalibro, `Control+0` elenco segnalibri, `Control+.` salvataggio rapido, `NVDA+1..9` salva nello slot segnalibro, `NVDA+0` parcheggia cursore, `NVDA+Invio` sistema capitale. Aiuto generale (`NVDA+H` / `Alt+H`), impostazioni (`Alt+Shift+S`) e conferma primaria (`Control+Invio`) restano solo sulle scorciatoie principali per evitare conflitti con `clipboardEnhancement`.

- `Freccia Su` e `Freccia Giu'` (oppure `Numpad 8` e `Numpad 2`): sposta la selezione alla voce precedente o successiva con ciclo sicuro (`Safe Loop`).
- `Tab` e `Shift+Tab` (oppure `Numpad 9` e `Numpad 7`): salta alla sezione o categoria successiva o precedente.
- `Alt+PagSu` e `Alt+PagGiu'`: scorre manualmente verso l'alto o verso il basso l'elenco attivo.
- `Tasto Menu Contestuale` o `Shift+F10`: esegue un clic destro sul controllo corrente (chiude avvisi, annulla code di costruzione o apre menu contestuali).
- `Pagina Su` e `Pagina Giu'`: sposta di 5 voci alla volta oppure regola di 5 passi i cursori e i selettori (`SPIN_OPTION`).
- `Home` e `Fine`: salta alla prima o all'ultima voce della schermata (passa al gioco durante la digitazione nei campi di testo).
- `Alt+Shift+N` o `NVDA+Shift+N`: apre il Navigatore Rapido ricercabile sulle voci della schermata corrente.
- `NVDA+D`, `Alt+Shift+D` o `Numpad asterisco`: **Smart Hover**, legge in italiano il tooltip nativo completo del controllo selezionato (tratti, costi, effetti, entrate e uscite mensili, descrizioni) e sposta automaticamente via il cursore subito dopo la lettura.
- `Alt+Shift+P` o `NVDA+Alt+P`: sposta manualmente il cursore del mouse fuori dall'area attiva e chiude eventuali tooltip aperti (prevenendo anche lo scorrimento involontario ai bordi). `NVDA+Shift+P` resta dedicato al Pianificatore Espansione.
- `NVDA+Tab`: annuncia dove sono (finestra, sezione, controllo e posizione).
- `Freccia Sinistra` e `Freccia Destra` (oppure `Numpad 4` e `Numpad 6`): regola i selettori e cursori (tieni premuto `Shift` per passi da 5).
- `Invio` (oppure `Numpad Invio`): attiva il controllo selezionato, apre una scheda o entra in un campo di testo.
- `Spazio`: attiva il controllo nei menu; mette o toglie la pausa quando sei in partita.
- `Escape`: chiusura intelligente. Se e' attivo un campo di testo esce prima dalla modifica; se e' aperta la console di debug di Stellaris passa nativo per chiuderla; se e' aperto un popup modale sceglie `Annulla` in sicurezza; se e' aperto un editor o pannello laterale chiude prima il sottopannello; se sei nell'Outliner torna all'HUD senza aprire il menu di pausa.
- `Numpad 5`: rilegge il controllo corrente.
- `Ctrl+R` o `Numpad diviso`: legge il riepilogo completo della finestra attiva (contenuto principale e controlli chiave).
- `Numpad punto`: silenzio vocale immediato.

---

## 3B. Scorciatoie Dirette Controlli, Lettura Contestuale e Suggerimenti Ritardati (`v1.8.0` - `v1.8.5`)

- `Alt+1` fino a `Alt+9` e `Alt+0`: attiva o raggiunge direttamente i controlli prioritari da `1` a `10` della finestra attiva (escludendo azioni distruttive come *Sciogli* o *Elimina* fuori dai menu).
- `Ctrl+Tab` e `Ctrl+Shift+Tab`: passa alla scheda successiva o precedente da qualunque sezione della finestra.
- `Alt+Shift+1` fino a `Alt+Shift+9`: apre direttamente la scheda corrispondente (`VirtualItemKind.TAB`).
- `Ctrl+Invio`: esegue la conferma primaria universale (*Conferma*, *Applica*, *Gioca*, *Salva*, *Carica*, *Colonizza*, primo risultato di *Ricerca Rapida Sistemi*).
- `Ctrl+F`: porta subito il fuoco sul campo di ricerca della finestra attiva oppure apre il **Navigatore Rapido**.
- `Alt+Freccia Sinistra` e `Alt+Freccia Destra`: passa all'entita' omologa precedente o successiva (esempio: pianeta o base stellare precedente/successiva).
- **Lettura automatica contestuale a `3` livelli**: all'apertura di dialoghi, eventi o menu compatti legge contenuto integrale e tasti rapidi (Livello 1); sulle finestre gestionali legge sintesi di stato, sezioni e tasti rapidi (Livello 2); sui cambi interni aggiorna solo il titolo o sottotitolo senza spam (Livello 3). Disattivabile dalle Impostazioni con **Leggi automaticamente contenuto e tasti rapidi all'apertura delle finestre**.
- **Suggerimenti e combinazioni tasti ritardati**: fermandosi su un controllo, dopo la pausa configurata nelle Impostazioni (`Alt+Shift+S`, campo **Pausa per suggerimenti nativi e tasti rapidi controllo (ms):**), NVDA annuncia senza interrompere la riga Braille la scorciatoia assegnata e una breve descrizione contestuale. Disattivabile con la casella **Annuncia tasti rapidi e suggerimenti dei controlli dopo la pausa**.
- **Memoria di focus separata per sotto-finestre**: aprendo e chiudendo pannelli laterali (pianeta, ricerca, tradizioni, gestore flotte, base stellare, consiglio, menu a tendina espansi) la posizione del cursore nella schermata principale resta preservata.
- **Chiusura sicura fuori schermo**: se un pulsante di chiusura o annullamento si trova oltre il bordo del viewport (su schermi portatili o DPI scalati), nei pannelli laterali del pianeta (*Decisioni*, *Terraformazione*, *Designazione*, *Automazione*) StellarisAccess usa prima il relativo pulsante di apertura/chiusura visibile dentro lo schermo; negli altri casi (o se quel pulsante non è disponibile), sia `Invio` sia `Escape` ricadono automaticamente su `Escape` nativo.

---

## 4. Menu Principale, Impostazioni, Nuova Partita e Creazione Impero

- **Menu Principale**: scorri `Nuova Partita`, `Carica Partita`, `Impostazioni` ed `Esci` con `Su` e `Giu'`, poi premi `Invio`.
- **Impostazioni**: usa `Tab` e `Shift+Tab` per cambiare scheda; `Sinistra` e `Destra` per regolare selettori e cursori audio o di gioco; `Invio` o `Spazio` su caselle e campi di testo; `Escape` per tornare indietro.
- **Nuova Partita / Dettagli Partita e Galassia**:
  - Sezione `Schede`: `Impostazioni Generali`, `Impostazioni Avanzate`.
  - Sezione `Impostazioni Partita`: selettori regolabili con `Sinistra` e `Destra` (`Difficolta'`, `Dimensione Galassia`, `Densita' Iperlinee`, `Imperi IA`, `IA Avanzate`, `Imperi Caduti`) e caselle etichettate (`Modalita' Ironman`, `Imperi IA (Casuale)`, `IA Avanzate (Casuale)`, `Imperi Caduti (Casuale)`).
  - Sezione `Forma Galassia`: 9 pulsanti diretti (`Ellisse`, `Spirale 2/3/4 Bracci`, `Anello`, `Spirale Barrata`, `Primordiale`, `Ruota di Carro`, `A Raggi`), con indicazione `(selezionata)` su quella attiva.
  - Sezione `Scorrimento Lista`: `Scorri Impostazioni Su` e `Scorri Impostazioni Giu'` per mostrare altri parametri.
  - Sezione `Impero Selezionato` e `Azioni` (`Indietro`, `Gioca`, `Ripristina Predefinite`).
  - `Numpad diviso`: legge impero selezionato, parametri principali e forma galassia.
- **Creazione Impero Personalizzato**:
  - Dal Menu Categorie Impero accedi ad Aspetto Specie, Nome Specie, Tratti, Pianeta Natale, Origine, Governo ed Etiche, Governante, Bandiera, Aspetto Navi e Citta', Voce Consigliere e Specie Secondaria.
  - Negli Editor di Singola Sezione i campi `CEditBox` sono separati in `Campi di Testo`; premi `Invio` per digitare, `Numpad diviso` per leggere riepilogo e punti rimanenti, `Applica e Chiudi` o `Salva` per confermare, `Escape` per tornare indietro.
- **Finestre Modali di Conferma** (esempio: *Torna al Menu Principale* dal menu di pausa):
  - Intercettate automaticamente sopra qualsiasi schermata.
  - `Su` e `Giu'` leggono il messaggio e alternano tra `Annulla` (sempre proposto per primo per sicurezza) e `Conferma`.
  - `Escape` annulla in sicurezza. `Numpad diviso` rilegge titolo, messaggio e opzioni.

---

## 5. HUD in Partita, Outliner, Avvisi e Notifiche

- `Alt+O` o `NVDA+Shift+O`: passa tra HUD di partita e Outliner virtualizzato.
- `Alt+T` o `NVDA+Shift+T`: legge data corrente, stato di pausa e velocita'.
- `Alt+R` o `NVDA+Shift+R`: legge tutte le risorse principali con i saldi mensili.
- `Alt+I` o `NVDA+Shift+I`: legge il Bilancio Imperiale evidenziando subito eventuali deficit.
- `Alt+A` o `NVDA+Shift+A`: legge avvisi attivi (`Ricerca Fisica`, `Ricerca Sociologica`, `Ricerca Ingegneristica`, ecc.) e notifiche tradotte in italiano.
- `Control+S` (o `Control+Numpad punto` con Bloc Num acceso): esegue un **salvataggio rapido automatico** della partita corrente (apre il menu di pausa, clicca `Salva Partita`, conferma `Salva`, richiude i menu e conferma l'esito con un breve effetto sonoro e annuncio vocale; protetto su Ironman, menu principale, console ed eventi attivi).
- `Piu'` e `Meno`: aumenta o riduce la velocita' di gioco.
- `Spazio`: mette o toglie la pausa in partita.

---

## 6. Atlante Galattico Dinamico e Segnalibri

- `Alt+G` o `NVDA+Shift+G`: apre o chiude l'Atlante Galattico Dinamico con i sistemi conosciuti ordinati per distanza in salti.
- `Alt+Home`, `Alt+Shift+C`, `NVDA+Shift+Home` o `NVDA+NumpadInvio` (Bloc Num acceso): porta subito in primo piano il sistema stellare capitale chiudendo eventuali pannelli virtuali aperti (con feedback sonoro e nome del sistema).
- `Alt+B` o `NVDA+Alt+B`: apre o chiude **Corpi Celesti del Sistema** nella vista sistema attiva. Mostra corpi inquadrati con depositi `(sfruttato)` o `(non sfruttato)`, anomalie, siti archeologici e progetti speciali: `Invio` seleziona direttamente il singolo corpo celeste, `Alt+Shift+Invio` (alias `Control+Shift+Invio`) apre il Menu Ordini direttamente su quel corpo (richiede una flotta selezionata).
- `Invio` su un sistema: apre il dettaglio con iperlinee, permessi di transito, confini chiusi e corpi celesti localizzati in italiano.
- `Invio` su un'iperlinea conosciuta: si sposta direttamente al sistema collegato restando nell'Atlante.
- `Alt+Shift+B` o `NVDA+Shift+B`: apre o chiude i Segnalibri Galattici persistenti della partita corrente.
- `NVDA+Numpad` da `1` a `9`: salva il sistema attivo o selezionato nello slot corrispondente.
- `Control+Numpad` da `1` a `9`: apre direttamente nell'Atlante il sistema salvato nello slot.

---

## 7. Esplorazione, Flotte, Basi Stellari e Combattimento

- `Alt+F` o `NVDA+Shift+F`: apre o chiude la Ricerca Rapida Sistemi (`gotobox`).
- `Alt+Q` o `NVDA+Shift+Q`: legge stato e coda ordini della flotta o nave selezionata.
- `Alt+Shift+Invio` (alias `Control+Shift+Invio`): apre il Menu Ordini sul corpo celeste selezionato (in vista `Corpi Celesti`) oppure al centro della mappa (richiede una flotta selezionata; `Escape` chiude il Menu Ordini preservando la selezione della flotta).
- `Alt+V` o `NVDA+Shift+V`: apre o chiude il Gestore Flotte (usa `Sinistra` e `Destra` per regolare la composizione navi).
- `Alt+P` o `NVDA+Shift+P`: apre o chiude il Pianificatore Espansione e Colonizzazione.
- `Alt+C` o `NVDA+Shift+C`: legge stato dei combattimenti attivi e posizione delle flotte del tuo impero.
- Nelle **Basi Stellari** usa le schede `Z`, `X`, `C`, `V` per moduli, difese, costruttore e cantiere.

---

## 8. Pianeti, Mercato Interno, Eventi e Ricerca Scientifica

- **Scheda Pianeta** (aperta dall'Outliner): usa le schede `Z`, `X`, `C`, `V`, `B`, costruisci distretti ed edifici, gestisci la coda di costruzione e apri `Decisioni`. `Escape` chiude prima i pannelli laterali.
- `Alt+M` o `NVDA+Shift+M`: apre o chiude il Mercato Interno (ordini immediati e scambi mensili automatici).
- `Alt+K` o `NVDA+Shift+K`: apre o chiude la Ricerca Scientifica (Fisica, Sociologia, Ingegneria).
- **Eventi**: interrompono automaticamente la vista corrente con annuncio prioritario; `Numpad diviso` rilegge titolo, testo e scelte disponibili.

---

## 9. Governo, Leader, Tradizioni, Diplomazia e Guerra

- `Alt+U` o `NVDA+Shift+U`: apre o chiude il Menu Rapido Impero e Diplomazia con tutte le 12 schermate laterali.
- **Scoperte e Reliquie** (raggiungibile da `Alt+U`): vista dedicata con schede `Z` (Reliquie), `X` (Collezione), `C` (Vivario) e `V` (Azioni Astrali), riepilogo su `Numpad diviso`, chiusura con `Escape` o `Chiudi`.
- `Alt+J` o `NVDA+Shift+J`: apre o chiude Governo e Consiglio (agende, editti, politiche, fazioni, rapporto situazioni, colonie e settori).
- `Alt+W` o `NVDA+Shift+W`: legge contatti diplomatici conosciuti, confini chiusi e guerre attive direttamente dalla memoria read-only.

---

## 10. Compatibilita' DLC, Mod e Checksum

- **Copertura completa verificata**: Stellaris Base `4.6.2 (9281)`, Utopia (`dlc014_utopia`), Synthetic Dawn (`dlc016_synthetic_dawn`), Horizon Signal (`dlc013_horizon_signal`), Arachnoid Portrait Pack (`dlc002_arachnoid`).
- **Espansioni compatibili dinamicamente**: Federations, Nemesis, Overlord, Galactic Paragons, First Contact, The Machine Age, Astral Planes, Cosmic Storms, Grand Archive e BioGenesis.
- **Mod**: *Stellaris Traduzione Italiana* (`2611194666`) consigliata e verificata.

---

## 11. Impostazioni Interne, Console di Debug, Servizio e Diagnostica

- `Alt+Shift+S` o `NVDA+Alt+Shift+S`: apre la finestra modale **Impostazioni StellarisAccess** (nessun `GlobalPlugin`, zero conflitti con `NVDA+Alt+S` di NVDA `2026.3.3`). Permette di regolare e salvare in `config.conf`:
  - Lingua dell'interfaccia dell'addon (`Automatica`, `Italiano`, `Inglese`) con aggiornamento immediato a caldo delle viste.
  - Verbosita' degli annunci automatici (`Standard`, `Essenziale`, `Silenzioso`, sincronizzata con `Alt+Shift+F`).
  - Annuncio posizione negli elenchi, output Braille, effetti sonori e volume earcon (`5-40` con tetto di sicurezza).
  - Parcheggio automatico sicuro del cursore, lettura automatica contenuto e tasti rapidi all'apertura, annuncio ritardato scorciatoie e suggerimenti controlli, controllo automatico aggiornamenti su GitHub all'avvio (`check_updates_on_startup`, attivo di default), attesa lettura tooltip/suggerimenti (ms), frequenza di aggiornamento interfaccia (`150`, `200`, `300` ms) e livello log runtime (`Leggero` / `Debug`, sincronizzato con `Alt+Shift+L`).
  - Azioni rapide: **Apri cartella log** e **Ripristina predefinite** (transazionale: si applica solo premendo `OK`).
- **Console di debug di Stellaris (`interface/console.gui` / `console_edit`)**: quando la console viene aperta o chiusa (tipicamente con `\` backslash o `Escape`), StellarisAccess lo annuncia subito vocalmente (`"Console di debug aperta. Premi backslash o Escape per chiuderla."` / `"Console di debug chiusa."`), proteggendo digitazione e `Spazio` mentre la console ha il focus.
- `NVDA+Shift+E`: sospende o riattiva temporaneamente StellarisAccess.
- `NVDA+Shift+S`: annuncia versione, stato del lettore, livello log e finestra attiva.
- `Alt+Shift+F`: alterna il profilo verbosita' degli annunci automatici (Standard, Essenziale, Silenzioso).
- `Control+Alt+Pagina Su`, `Control+Alt+Pagina Giu'`, `Control+Alt+Home` e `Control+Alt+Fine`: scorre la cronologia degli ultimi 100 annunci e notifiche (precedente, successivo, piu' vecchio, piu' recente).
- `Alt+Shift+L` o `NVDA+Shift+L`: alterna il livello di log runtime tra **Leggero** standard e **Debug** completo.
- `NVDA+Shift+D`: esporta una segnalazione diagnostica JSON completa (in `%LOCALAPPDATA%\StellarisAccess\diagnostics`).
- **Procedura consigliata per segnalare un problema**: attiva il livello Debug con `Alt+Shift+L`, riproduci il passaggio, premi `NVDA+Shift+D` per salvare lo snapshot e torna subito al livello Leggero con `Alt+Shift+L`.
