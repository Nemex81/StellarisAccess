"""Italian help catalog entries for StellarisAccess."""

from __future__ import annotations

GLOBAL_CATEGORIES_IT: tuple[tuple[str, str, tuple[tuple[str, str], ...]], ...] = (
    (
        "navigation",
        "Navigazione e Lettura",
        (
            ("Su e Giù o Numpad 8 e 2", "Sposta la selezione alla voce precedente o successiva con ciclo sicuro."),
            ("Tab e Shift Tab o Numpad 9 e 7", "Salta alla sezione o categoria successiva o precedente."),
            ("Pagina Su e Pagina Giù", "Salta avanti o indietro di 5 voci (o regola rapidamente i cursori)."),
            ("Home e Fine", "Salta alla prima o all'ultima voce della schermata corrente."),
            ("Alt Shift N o NVDA Shift N", "Apre il Navigatore Rapido ricercabile sulle voci della schermata attiva."),
            ("Alt da 1 a 9 e Alt 0", "Attiva o focalizza direttamente i controlli prioritari da 1 a 10 della finestra attiva."),
            ("Control Tab, Control Shift Tab e Alt Shift da 1 a 9", "Passa direttamente alla scheda successiva, precedente o numerata della finestra attiva."),
            ("Control Invio", "Esegue la conferma primaria della finestra attiva (Conferma, Applica, Gioca, Salva, Carica, Colonizza)."),
            ("Control F", "Porta il fuoco al campo di ricerca della finestra oppure apre il Navigatore Rapido."),
            ("Alt Sinistra e Alt Destra", "Passa all'elemento omologo precedente o successivo (pianeta o base stellare)."),
            ("NVDA Tab", "Annuncia dove sono: finestra, sezione, controllo e posizione corrente."),
            ("Numpad 5", "Rilegge il controllo attualmente selezionato."),
            ("NVDA D, Alt Shift D o Numpad asterisco", "Legge il suggerimento nativo (tooltip) completo del controllo selezionato."),
            ("Alt Shift P o NVDA Alt P", "Sposta il cursore del mouse fuori dall'area attiva e chiude eventuali suggerimenti aperti."),
            ("Tasto Menu Contestuale o Shift F10", "Esegue un clic destro sul controllo corrente (chiude avvisi, annulla code di costruzione o apre il menu contestuale)."),
            ("Alt Pagina Su e Alt Pagina Giù", "Scorre manualmente verso l'alto o verso il basso l'elenco attivo."),
            ("Ctrl R o Numpad diviso", "Legge il riepilogo della finestra attiva."),
            ("Numpad punto", "Silenzio vocale immediato."),
        ),
    ),
    (
        "controls",
        "Controlli, Selettori e Testo",
        (
            ("Sinistra e Destra o Numpad 4 e 6", "Regola il valore di selettori e cursori, oppure sposta la selezione."),
            ("Shift Sinistra e Shift Destra", "Regolazione rapida di 5 passi sui cursori audio o di gioco."),
            ("Invio o Numpad Invio", "Attiva il pulsante, scheda, casella o riga selezionata."),
            ("Spazio", "Attiva il controllo corrente nei menu; mette o toglie la pausa in partita."),
            ("Escape", "Chiude l'aiuto, l'Outliner, il Menu Ordini o la finestra secondaria attiva (nell'Aiuto Generale torna prima alle categorie)."),
        ),
    ),
    (
        "ingame_outliner",
        "HUD in Partita, Outliner e Flotte",
        (
            ("Alt O o NVDA Shift O", "Passa tra HUD di partita e Outliner virtualizzato (apre l'Outliner se chiuso)."),
            ("Alt G o NVDA Shift G", "Apre o chiude l'Atlante Galattico Dinamico (sistemi conosciuti, iperlinee, confini e corpi)."),
            ("Alt Home, Alt Shift C, NVDA Shift Home o NVDA Numpad Invio", "Porta in primo piano il sistema stellare capitale dell'impero chiudendo eventuali pannelli virtuali aperti."),
            ("Alt B o NVDA Alt B", "Apre o chiude la vista Corpi Celesti del sistema attivo per selezionare o dare ordini a un singolo pianeta, stella o asteroide."),
            ("Alt Shift B o NVDA Shift B", "Apre o chiude i Segnalibri Galattici persistenti della partita corrente."),
            ("NVDA Numpad da 1 a 9", "Salva il sistema attivo o selezionato nell'Atlante nello slot segnalibro."),
            ("Control Numpad da 1 a 9", "Apre direttamente nell'Atlante il sistema salvato nello slot segnalibro."),
            ("Alt M o NVDA Shift M", "Apre o chiude il Mercato Interno (acquisti, vendite e scambi mensili automatici)."),
            ("Alt I o NVDA Shift I", "Legge il Bilancio Imperiale raggruppato evidenziando subito eventuali risorse in deficit."),
            ("Alt F o NVDA Shift F", "Apre o chiude la Ricerca Rapida Sistemi."),
            ("Alt K o NVDA Shift K", "Apre o chiude la finestra Ricerca Scientifica (Fisica, Sociologia, Ingegneria)."),
            ("Alt Q o NVDA Shift Q", "Legge stato e coda ordini della flotta o nave selezionata."),
            ("Alt V o NVDA Shift V", "Apre o chiude il Gestore Flotte (capacità navale, modelli, rinforzi e potenziamenti)."),
            ("Alt P o NVDA Shift P", "Apre o chiude il Pianificatore Espansione (pianeti abitabili e colonizzazione)."),
            ("Alt C o NVDA Shift C", "Legge stato combattimenti attivi e posizione delle flotte del tuo impero."),
            ("Alt U o NVDA Shift U", "Apre o chiude il Menu Rapido Impero e Diplomazia (12 schermate laterali)."),
            ("Alt J o NVDA Shift J", "Apre o chiude Governo e Consiglio (agende, editti, politiche e fazioni)."),
            ("Alt W o NVDA Shift W", "Legge contatti diplomatici conosciuti, confini chiusi e guerre attive."),
            ("Alt Shift Invio (o Control Shift Invio)", "Apre il Menu Ordini sul singolo corpo celeste selezionato (in vista Corpi Celesti) oppure al centro della mappa."),
            ("Alt T o NVDA Shift T", "Legge data corrente, stato di pausa e velocità di gioco."),
            ("Alt R o NVDA Shift R", "Legge tutte le risorse principali con i saldi mensili."),
            ("Alt A o NVDA Shift A", "Legge gli avvisi e le notifiche attive."),
            ("Control S (o Control Numpad punto)", "Salvataggio rapido automatico della partita corrente con conferma sonora e vocale."),
            ("Più e Meno", "Aumenta o riduce la velocità di gioco in partita."),
        ),
    ),
    (
        "help_service",
        "Impostazioni Addon, Aiuto, Annunci e Servizio",
        (
            ("Alt Shift S o NVDA Alt Shift S", "Apre la finestra Impostazioni StellarisAccess (lingua addon, verbosità annunci, lettura automatica finestre, suggerimenti ritardati controlli, feedback sonori, log, parcheggio cursore e prestazioni)."),
            ("NVDA H o Alt H", "Apre o chiude questo Aiuto Generale a categorie (Su e Giù sceglie, Destra o Invio apre, Sinistra torna indietro, Escape o Backspace torna indietro o chiude; F1 resta nativo di Stellaris)."),
            ("Alt Shift H o NVDA Shift H", "Apre o chiude l'Aiuto Contestuale filtrato sulla schermata attiva."),
            ("Alt Shift F", "Alterna il profilo verbosità degli annunci automatici (Standard, Essenziale, Silenzioso)."),
            ("Control Alt Pagina Su, Pagina Giù, Home e Fine", "Scorre la cronologia degli ultimi 100 annunci e notifiche."),
            ("Alt Shift L o NVDA Shift L", "Alterna il livello di log runtime tra Leggero standard e Debug completo."),
            ("NVDA Shift S", "Annuncia versione, stato del lettore, livello log e finestra attiva."),
            ("NVDA Shift D", "Salva una segnalazione diagnostica JSON con telemetria, comandi recenti e snapshot."),
            ("NVDA Shift E", "Sospende o riattiva temporaneamente StellarisAccess."),
        ),
    ),
    (
        "numpad",
        "Tastierino Numerico (Bloc Num Acceso)",
        (
            ("Livello 1 (senza modificatore) — Navigazione e controllo", "8 e 2 voce precedente o successiva; 4 e 6 valore o categoria; 7 e 9 sezione; 1 e 3 salto di 5 voci; 5 rilegge; 0 Pausa o attiva; Invio attiva; / riepilogo; * tooltip nativo; . silenzio; + e - velocità nativa di gioco."),
            ("Livello 2 (Control + Alt + Numpad) — Azioni estese finestra e cronologia", "7 e 1 prima e ultima voce; 4 e 6 regolazione rapida di 5 passi; 8 e 2 scorri elenco; 9 e 3 scheda successiva o precedente; 5 dove sono; 0 indietro; Invio clic destro; / aiuto contestuale; * Navigatore Rapido; - e + cronologia annunci. Punto lasciato vuoto per evitare Ctrl+Alt+Canc su Windows."),
            ("Livello 3 (Alt + Numpad) — Schermate e letture HUD", "Alt 7 Outliner; Alt 8 Atlante; Alt 9 Corpi Celesti; Alt 4 Ricerca; Alt 5 Governo; Alt 6 Mercato; Alt 1 Gestore Flotte; Alt 2 Espansione; Alt 3 Menu Impero; Alt 0 Ricerca Sistemi; Alt / data; Alt * risorse; Alt - avvisi; Alt + ordini flotta; Alt Invio ordini mappa; Alt . bilancio."),
            ("Livello 4 (Control + Numpad e NVDA + Numpad) — Segnalibri, salvataggio e cursore", "Control 1..9 vai allo slot segnalibro; Control 0 elenco segnalibri; Control . salvataggio rapido; NVDA 1..9 salva nello slot segnalibro; NVDA 0 parcheggia cursore; NVDA Invio sistema capitale. Aiuto generale, impostazioni e conferma primaria restano sulle scorciatoie principali."),
        ),
    ),
)

CONTEXT_HINTS_IT: dict[str, tuple[str, tuple[tuple[str, str], ...]]] = {
    "frontendgui": (
        "Menu Principale",
        (
            ("Su e Giù", "Scorri le voci del menu principale (Nuova Partita, Carica Partita, Impostazioni, Esci)."),
            ("Invio", "Apre la sezione selezionata."),
            ("Alt Shift S o NVDA Alt Shift S", "Apre le Impostazioni StellarisAccess."),
            ("Ctrl R o Numpad diviso", "Legge titolo e versione corrente di Stellaris."),
        ),
    ),
    "settings_view": (
        "Impostazioni",
        (
            ("Tab e Shift Tab", "Passa tra le cinque schede e le sezioni delle impostazioni."),
            ("Sinistra e Destra", "Regola selettori e cursori di un passo."),
            ("Pagina Su e Pagina Giù o Shift Sinistra e Destra", "Regola i cursori e i selettori di 5 passi alla volta."),
            ("Invio o Spazio", "Cambia scheda, attiva o disattiva caselle, oppure entra in un campo di testo."),
            ("Alt Shift S o NVDA Alt Shift S", "Apre le Impostazioni interne di StellarisAccess."),
            ("Escape", "Chiude le Impostazioni senza salvare e torna al menu principale."),
        ),
    ),
    "game_setup": (
        "Nuova Partita",
        (
            ("Tab e Shift Tab o Numpad 9 e 7", "Salta tra Schede, Impostazioni Partita, Forma Galassia, Scorrimento Lista, Impero Selezionato e Azioni."),
            ("Su e Giù o Numpad 8 e 2", "Scorri le impostazioni, gli imperi disponibili o le forme galassia."),
            ("Sinistra e Destra o Numpad 4 e 6", "Modifica direttamente i valori dei selettori di partita e galassia."),
            ("Invio", "Attiva schede, caselle (come Ironman o Casuale), forme galassia, Scorrimento Lista, Creazione Impero oppure Gioca."),
            ("Ctrl R o Numpad diviso", "Legge riepilogo impero, impostazioni principali e forma galassia selezionata."),
            ("Escape", "Torna alla schermata precedente o al menu principale."),
        ),
    ),
    "empire_creation": (
        "Creazione Impero",
        (
            ("Tab e Shift Tab o Numpad 9 e 7", "Salta tra Categorie Impero, Campi di Testo, Opzioni, Riepilogo e Azioni."),
            ("Su e Giù o Numpad 8 e 2", "Scorri le categorie dell'impero o i controlli dell'editor corrente."),
            ("Invio", "Apre la categoria selezionata, entra in un campo di testo per digitare, oppure attiva Salva o Applica e Chiudi."),
            ("Sinistra e Destra o Numpad 4 e 6", "Regola i selettori o cambia scelta quando disponibile."),
            ("Ctrl R o Numpad diviso", "Legge riepilogo, valori dei campi e stato di validazione."),
            ("Escape", "Torna indietro dall'editor corrente al menu categorie o a Nuova Partita."),
        ),
    ),
    "popup_dialog": (
        "Finestra di Conferma",
        (
            ("Su e Giù o Numpad 8 e 2", "Leggi il messaggio e spostati tra Annulla e Conferma."),
            ("Invio", "Attiva il pulsante selezionato (Annulla è sempre proposto per primo per sicurezza)."),
            ("Ctrl R o Numpad diviso", "Rilegge titolo, messaggio completo e opzioni disponibili."),
            ("Escape", "Annulla in sicurezza e chiude la finestra di conferma."),
        ),
    ),
    "loadgame_view": (
        "Carica Partita",
        (
            ("Su e Giù", "Scorri i salvataggi disponibili."),
            ("Invio", "Seleziona o carica il salvataggio corrente."),
            ("Escape", "Annulla e torna al menu precedente."),
        ),
    ),
    "atlas:overview": (
        "Atlante Galattico",
        (
            ("Su e Giù o Numpad 8 e 2", "Scorri i sistemi conosciuti ordinati per distanza in salti dall'origine."),
            ("Tab e Shift Tab o Numpad 9 e 7", "Salta tra Riepilogo Galassia, Sistemi Conosciuti, Segnalibri e Azioni Atlante."),
            ("Invio su un sistema", "Apre il dettaglio completo con iperlinee, corpi celesti, transito e rotta."),
            ("NVDA Numpad da 1 a 9", "Salva il sistema selezionato nello slot segnalibro scelto."),
            ("Control Numpad da 1 a 9", "Salta subito al dettaglio di un sistema salvato nei segnalibri."),
            ("Ctrl R o Numpad diviso", "Legge il riepilogo di sistemi conosciuti e nebbia di guerra."),
            ("Escape o Alt G", "Chiude l'Atlante e torna alla vista precedente."),
        ),
    ),
    "atlas:system": (
        "Dettaglio Sistema",
        (
            ("Tab e Shift Tab o Numpad 9 e 7", "Salta tra Stato Sistema, Iperlinee, Corpi Celesti e Azioni Sistema."),
            ("Invio su un'iperlinea conosciuta", "Si sposta direttamente al sistema collegato restando nell'Atlante."),
            ("Invio su Imposta come origine salti", "Ricalcola tutte le distanze e rotte partendo da questo sistema."),
            ("Invio su Aggiungi o Rimuovi segnalibro", "Salva o rimuove il sistema nei segnalibri della partita."),
            ("Invio su Centra sulla mappa", "Apre la Ricerca Rapida cercando il nome del sistema."),
            ("NVDA Numpad da 1 a 9", "Salva questo sistema direttamente nello slot da 1 a 9."),
            ("Ctrl R o Numpad diviso", "Legge classe, controllo, transito, salti, iperlinee e corpi."),
            ("Escape", "Torna all'elenco sistemi o ai segnalibri."),
        ),
    ),
    "atlas:bookmarks": (
        "Segnalibri Galattici",
        (
            ("Su e Giù o Numpad 8 e 2", "Scorri i segnalibri salvati nella partita corrente (filtrati sulla nebbia di guerra)."),
            ("Invio su uno slot", "Apre direttamente il dettaglio del sistema salvato."),
            ("Invio su Rimuovi slot", "Elimina il segnalibro dalla partita corrente."),
            ("Control Numpad da 1 a 9", "Salta rapidamente al segnalibro corrispondente anche fuori da questa vista (NVDA Numpad da 1 a 9 salva uno slot)."),
            ("Escape o Alt Shift B", "Chiude i Segnalibri Galattici."),
        ),
    ),
    "maingui": (
        "HUD Partita",
        (
            ("Alt O o NVDA Shift O", "Apre la navigazione dell'Outliner per settori, pianeti, flotte, navi e cantieri."),
            ("Alt F o NVDA Shift F", "Apre la Ricerca Rapida Sistemi per centrare la mappa su un sistema conosciuto."),
            ("Alt Q o NVDA Shift Q", "Legge stato e coda ordini della flotta o nave selezionata."),
            ("Alt V o NVDA Shift V", "Apre o chiude il Gestore Flotte (capacità navale, modelli, rinforzi e potenziamenti)."),
            ("Alt P o NVDA Shift P", "Apre o chiude il Pianificatore Espansione (pianeti abitabili e colonizzazione)."),
            ("Alt C o NVDA Shift C", "Legge stato combattimenti attivi e posizione delle flotte del tuo impero."),
            ("Alt U o NVDA Shift U", "Apre o chiude il Menu Rapido Impero e Diplomazia (12 schermate laterali)."),
            ("Alt J o NVDA Shift J", "Apre o chiude Governo e Consiglio (agende, editti, politiche e fazioni)."),
            ("Alt W o NVDA Shift W", "Legge contatti diplomatici conosciuti, confini chiusi e guerre attive."),
            ("Alt Shift Invio (o Control Shift Invio)", "Apre il Menu Ordini sul singolo corpo celeste selezionato oppure al centro della mappa."),
            ("Alt T o NVDA Shift T", "Legge data corrente, pausa e velocità."),
            ("Alt R o NVDA Shift R", "Legge tutte le risorse con i saldi mensili."),
            ("Alt A o NVDA Shift A", "Legge avvisi e notifiche attive."),
            ("Alt Shift S o NVDA Alt Shift S", "Apre le Impostazioni StellarisAccess."),
            ("Spazio, Più e Meno", "Comandi nativi di pausa e velocità di gioco."),
            ("Escape", "Apre il menu di pausa di Stellaris."),
        ),
    ),
    "outliner": (
        "Outliner",
        (
            ("Tab e Shift Tab o Numpad 9 e 7", "Salta rapidamente tra Schede Outliner, categorie (Settori, Flotte, Navi, Cantieri) e Azioni."),
            ("Su e Giù", "Scorri intestazioni di categoria, settori e singole entità."),
            ("Invio", "Su una categoria o settore la espande o comprime; su pianeti, flotte o navi apre la scheda."),
            ("Alt F e Alt Q", "Apre la Ricerca Rapida Sistemi o legge gli ordini della flotta selezionata."),
            ("Alt T, Alt R, Alt A", "Legge al volo tempo, risorse e avvisi anche restando nell'Outliner."),
            ("Spazio", "Mette o toglie la pausa in partita."),
            ("Escape o Alt O", "Esce dall'Outliner e torna all'HUD di partita senza aprire il menu di pausa."),
        ),
    ),
    "gotobox": (
        "Ricerca Rapida Sistemi",
        (
            ("Invio sul campo di ricerca", "Entra in modifica e digita il nome di un sistema conosciuto per filtrare i risultati."),
            ("Su e Giù", "Scorri i sistemi trovati nella lista risultati."),
            ("Invio su un sistema", "Centra la mappa sul sistema selezionato."),
            ("Escape", "Chiude la ricerca rapida e torna alla vista precedente."),
        ),
    ),
    "planet_view": (
        "Scheda Pianeta",
        (
            ("Tab e Shift Tab o Numpad 9 e 7", "Salta tra Schede Pianeta, Stato Pianeta, Distretti ed Edifici, Coda di Costruzione e Azioni."),
            ("Su e Giù", "Scorri indicatori, distretti, code di costruzione, decisioni e azioni planetarie."),
            ("Invio", "Cambia scheda (Z X C V B), costruisce un distretto o apre pannelli come Decisioni."),
            ("Ctrl R o Numpad diviso", "Legge il riepilogo economico e demografico della colonia."),
            ("Escape", "Chiude prima il pannello laterale (come Decisioni) e poi la Scheda Pianeta."),
        ),
    ),
    "market_view": (
        "Mercato Interno",
        (
            ("Tab e Shift Tab o Numpad 9 e 7", "Salta tra Stato Mercato, Risorse, Acquista, Vendi, Scambi Mensili Automatici e Azioni."),
            ("Su e Giù", "Scorri le risorse negoziabili, i tagli di acquisto o vendita e gli scambi mensili attivi."),
            ("Invio", "Seleziona una risorsa, esegue un ordine immediato oppure apre o modifica uno scambio mensile."),
            ("Ctrl R o Numpad diviso", "Legge stato mercato, prezzi unitari e numero di scambi mensili attivi."),
            ("Escape o Alt M", "Chiude il Mercato Interno."),
        ),
    ),
    "monthly_trade_view": (
        "Scambio Mensile Automatico",
        (
            ("Su e Giù", "Scorri Tipo Scambio (Acquista o Vendi), Risorsa, Quantità mensile, Prezzo limite e Azioni."),
            ("Sinistra e Destra o Numpad 4 e 6", "Regola la quantità mensile o il prezzo limite unitario."),
            ("Invio", "Seleziona tipo e risorsa oppure conferma o annulla lo scambio mensile."),
            ("Ctrl R o Numpad diviso", "Legge risorsa, quantità e prezzo limite correnti."),
            ("Escape", "Annulla o rimuove lo scambio mensile e torna al Mercato Interno."),
        ),
    ),
    "fleet_view": (
        "Scheda Flotta",
        (
            ("Alt Q o NVDA Shift Q", "Legge subito nome, tipo, coda ordini e attività corrente della flotta."),
            ("Alt F o NVDA Shift F", "Apre la Ricerca Rapida Sistemi mantenendo la nave selezionata."),
            ("Alt Shift Invio (o Control Shift Invio)", "Apre il Menu Ordini sul singolo corpo celeste selezionato (in vista Corpi Celesti) oppure al centro della mappa."),
            ("Su e Giù", "Scorri stato, ordini, integrità e azioni della flotta."),
            ("Escape", "Chiude la scheda flotta e ritorna alla riga precedente dell'Outliner."),
        ),
    ),
    "event_window": (
        "Evento",
        (
            ("Ctrl R o Numpad diviso", "Legge integralmente titolo, descrizione ed elenco opzioni dell'evento."),
            ("Su e Giù", "Scorri il testo narrativo e le opzioni disponibili (incluse quelle disabilitate)."),
            ("Invio", "Sceglie l'opzione selezionata."),
        ),
    ),
    "technology_view": (
        "Ricerca Scientifica",
        (
            ("Tab e Shift Tab o Numpad 9 e 7", "Salta direttamente tra Fisica, Sociologia, Ingegneria e Azioni Tecnologia."),
            ("Su e Giù", "Scorri bonus, ricerca attiva, progresso, effetti e pulsanti di scelta o cambio."),
            ("Invio", "Apre la scelta tecnologie, seleziona una tecnologia oppure attiva o disattiva la ricerca automatica."),
            ("Ctrl R o Numpad diviso", "Legge il riepilogo rapido di tutti e tre i rami."),
            ("Escape o Alt K", "Chiude prima l'elenco di scelta e poi la finestra Ricerca Scientifica."),
        ),
    ),
    "fleet_action_view": (
        "Menu Ordini Flotta",
        (
            ("Su e Giù", "Scorri le azioni disponibili."),
            ("Invio", "Esegue l'ordine selezionato."),
            ("Escape", "Chiude il menu ordini."),
        ),
    ),
    "starbase_view": (
        "Base Stellare e Cantiere",
        (
            ("Tab e Shift Tab o Numpad 9 e 7", "Salta tra Schede Base Stellare, Stato, Moduli ed Edifici, Cantiere Navale, Coda e Azioni."),
            ("Invio su una scheda", "Cambia scheda tramite tasti nativi Z Base, X Difese, C Costruttore Flotta, V Cantiere Navale."),
            ("Invio su un modulo, edificio o nave", "Costruisce o annulla la voce selezionata."),
            ("Ctrl R o Numpad diviso", "Legge classe, capacità moduli, difese e costruzioni in coda."),
            ("Escape", "Chiude prima il pannello laterale e poi la Base Stellare."),
        ),
    ),
    "fleet_manager_view": (
        "Gestore Flotte",
        (
            ("Tab e Shift Tab o Numpad 9 e 7", "Salta tra Schede, Capacità e Rinforzi, Flotte Gestite, Flotta Selezionata e Azioni."),
            ("Sinistra e Destra o Numpad 4 e 6", "Regola la quantità desiderata di ogni modello nave nella flotta selezionata."),
            ("Invio su una scheda", "Passa tra Gestore Flotte (Z), Progettista Navi (X) e Progettista Creature (C)."),
            ("Ctrl R o Numpad diviso", "Legge capacità navale, flotta selezionata e numero di flotte gestite."),
            ("Escape o Alt V", "Chiude prima l'aggiunta modelli e poi il Gestore Flotte."),
        ),
    ),
    "expansion_planner_view": (
        "Pianificatore Espansione",
        (
            ("Tab e Shift Tab o Numpad 9 e 7", "Salta tra Filtri Espansione, Pianeti Abitabili e Ordinamento."),
            ("Invio o Spazio su un filtro", "Attiva o disattiva il filtro (ispezionato, colonizzabile, terraformazione)."),
            ("Invio su un pianeta", "Seleziona il pianeta per centrarlo o avviare la colonizzazione."),
            ("Ctrl R o Numpad diviso", "Legge il numero di pianeti trovati e i dettagli del primo."),
            ("Escape o Alt P", "Chiude il Pianificatore Espansione."),
        ),
    ),
    "colonize_planet_view": (
        "Colonizzazione Pianeta",
        (
            ("Su e Giù o Numpad 8 e 2", "Scorri dati del pianeta, specie o navi colonia disponibili e conferma."),
            ("Invio su una specie o nave colonia", "Seleziona la sorgente di colonizzazione."),
            ("Invio su Colonizza", "Avvia la colonizzazione del pianeta."),
            ("Ctrl R o Numpad diviso", "Legge pianeta, classe, taglia e numero di opzioni disponibili."),
            ("Escape", "Annulla la colonizzazione e chiude il dialogo."),
        ),
    ),
    "combat_view": (
        "Combattimento Spaziale",
        (
            ("Su e Giù o Numpad 8 e 2", "Scorri danni alleati e nemici, flotte coinvolte e azioni battaglia."),
            ("Invio su Ritirata FTL di Emergenza", "Ordina la ritirata immediata della flotta in difficoltà."),
            ("Alt C, Ctrl R o Numpad diviso", "Rilegge il riepilogo sintetico del combattimento in corso."),
            ("Escape", "Chiude la finestra del combattimento."),
        ),
    ),
    "empire:menu": (
        "Menu Impero e Diplomazia",
        (
            ("Su e Giù o Numpad 8 e 2", "Scorri tutte le 12 schermate della barra laterale sinistra."),
            ("Invio", "Apre direttamente la schermata selezionata (Governo, Tradizioni, Leader, Specie, Contatti, ecc.)."),
            ("Escape o Alt U", "Chiude il menu rapido."),
        ),
    ),
    "council_view": (
        "Consiglio di Governo",
        (
            ("Invio sulle schede", "Passa tra Consiglio (Z), Editti e Politiche (X), Fazioni (C) e Ideologie (V)."),
            ("Escape o Alt J", "Chiude eventuali pannelli agenda o il Consiglio."),
        ),
    ),
    "government_view": (
        "Governo dell'Impero",
        (
            ("Invio sulle schede", "Passa tra Governo (Z), Bilancio (X), Demografia (C) e Consigliere (V)."),
            ("Escape", "Chiude la schermata Governo."),
        ),
    ),
    "edicts_view": (
        "Editti e Politiche",
        (
            ("Invio sulle schede", "Passa tra Consiglio (Z), Editti e Politiche (X), Fazioni (C) e Ideologie (V)."),
            ("Invio su una voce", "Attiva o modifica un editto o una politica."),
            ("Escape", "Chiude Editti e Politiche."),
        ),
    ),
    "factions_view": (
        "Fazioni Politiche",
        (
            ("Su e Giù", "Scorri fazioni, approvazione, supporto e richieste."),
            ("Escape", "Chiude le Fazioni Politiche."),
        ),
    ),
    "situation_log": (
        "Rapporto Situazioni",
        (
            ("Invio sulle schede", "Passa tra Situazioni (Z), Anomalie (X), Obiettivi (C) e Vittorie (V)."),
            ("Escape", "Chiude il Rapporto Situazioni."),
        ),
    ),
    "leaders_view": (
        "Leader dell'Impero",
        (
            ("Su e Giù", "Scorri leader, classe, livello e azioni (assumi, congeda, assegna)."),
            ("Escape", "Chiude i Leader."),
        ),
    ),
    "traditions_view": (
        "Tradizioni e Ascensione",
        (
            ("Invio sulle schede", "Passa tra Tradizioni (Z) e Crisi (C)."),
            ("Invio", "Adotta una tradizione o apre i Benefici di Ascensione."),
            ("Escape", "Chiude Tradizioni e Ascensione."),
        ),
    ),
    "species_view": (
        "Specie",
        (
            ("Su e Giù", "Scorri specie, popolazione, diritti e modelli genetici."),
            ("Escape", "Chiude le Specie."),
        ),
    ),
    "galaxy_view": (
        "Contatti e Imperi",
        (
            ("Invio sulle schede", "Passa tra Contatti (Z), Accordi (X) e Sudario (C)."),
            ("Alt W, Ctrl R o Numpad diviso", "Legge riepilogo imperi contattati e guerre."),
            ("Escape", "Chiude Contatti e Imperi."),
        ),
    ),
    "diplomacy_view": (
        "Diplomazia e Spionaggio",
        (
            ("Invio sulle schede", "Passa tra Diplomazia (Z) e Spionaggio (X)."),
            ("Alt W, Ctrl R o Numpad diviso", "Legge riepilogo relazioni e spionaggio."),
            ("Escape", "Chiude Diplomazia."),
        ),
    ),
    "first_contact_view": (
        "Primo Contatto",
        (
            ("Su e Giù", "Leggi indizi, difficoltà, progressi e assegna uno scienziato."),
            ("Escape", "Chiude Primo Contatto."),
        ),
    ),
    "federation_view": (
        "Federazione",
        (
            ("Invio sulle schede", "Passa tra Livelli (Z), Membri (X), Flotte (C) e Leggi (V)."),
            ("Escape", "Chiude Federazione."),
        ),
    ),
    "galactic_community_view": (
        "Comunità Galattica",
        (
            ("Invio sulle schede", "Passa tra Comunità (Z), Senato (X) e Risoluzioni (C)."),
            ("Escape", "Chiude Comunità Galattica."),
        ),
    ),
    "waroverview": (
        "Panoramica Guerra",
        (
            ("Su e Giù", "Leggi esaurimento bellico, scontri e proposte di pace."),
            ("Alt W, Ctrl R o Numpad diviso", "Legge riepilogo guerra corrente."),
            ("Escape", "Chiude Panoramica Guerra."),
        ),
    ),
    "war_goals_view": (
        "Obiettivi di Guerra",
        (
            ("Su e Giù", "Scegli obiettivo di guerra, alleati e conferma."),
            ("Escape", "Annulla e chiude Obiettivi di Guerra."),
        ),
    ),
    "claims_view": (
        "Rivendicazioni",
        (
            ("Su e Giù", "Scorri sistemi, costo e pulsanti aggiungi o rimuovi rivendicazione."),
            ("Escape", "Chiude Rivendicazioni."),
        ),
    ),
    "combat_stats_view": (
        "Rapporto Battaglia",
        (
            ("Su e Giù o Numpad 8 e 2", "Scorri luogo, flotte coinvolte e navi perse."),
            ("Alt C, Ctrl R o Numpad diviso", "Rilegge esito e perdite principali della battaglia."),
            ("Escape", "Chiude il rapporto battaglia."),
        ),
    ),
    "pause_menu": (
        "Menu di Pausa",
        (
            ("Su e Giù", "Scorri Salva Partita, Carica Partita, Impostazioni, Torna al Menu, Esci e Riprendi."),
            ("Invio", "Attiva la voce selezionata."),
            ("Escape", "Riprende la partita."),
        ),
    ),
    "start_screen": (
        "Benvenuto Impero",
        (
            ("Su e Giù", "Leggi la descrizione dell'impero iniziale."),
            ("Invio o Escape", "Chiude la schermata iniziale e inizia la partita."),
        ),
    ),
    "leader_pool_view": (
        "Reclutamento Leader",
        (
            ("Su e Giù", "Scorri candidati disponibili, classe, età, tratti e costo di reclutamento."),
            ("Invio", "Recluta il leader selezionato."),
            ("Escape", "Chiude Reclutamento Leader."),
        ),
    ),
    "assign_trait_view": (
        "Assegna Tratto",
        (
            ("Su e Giù", "Scorri i tratti disponibili per il leader."),
            ("Invio", "Applica il tratto selezionato."),
            ("Escape", "Chiude senza assegnare tratti."),
        ),
    ),
    "assign_leader_view": (
        "Assegnazione Leader",
        (
            ("Su e Giù", "Scorri i leader disponibili per l'incarico selezionato."),
            ("Invio", "Assegna il leader scelto."),
            ("Escape", "Annulla e chiude la selezione."),
        ),
    ),
    "select_leader_view": (
        "Selezione Leader",
        (
            ("Su e Giù", "Scorri i leader candidati."),
            ("Invio", "Conferma la scelta del leader."),
            ("Escape", "Chiude senza modificare la selezione."),
        ),
    ),
    "ascension_perks_view": (
        "Benefici di Ascensione",
        (
            ("Su e Giù", "Scorri benefici sbloccabili, requisiti e descrizioni."),
            ("Invio", "Seleziona e conferma il beneficio scelto."),
            ("Escape", "Chiude Benefici di Ascensione."),
        ),
    ),
    "espionage_operation_view": (
        "Operazione di Spionaggio",
        (
            ("Su e Giù", "Scorri fasi, progressi, infiltrazione e azioni dell'operazione."),
            ("Invio", "Attiva o conferma l'azione selezionata."),
            ("Escape", "Chiude il pannello operazione."),
        ),
    ),
    "agreement_negotiation_view": (
        "Negoziazione Accordo",
        (
            ("Tab e Shift Tab", "Salta tra condizioni, termini, risorse e azioni."),
            ("Su e Giù", "Scorri le clausole dell'accordo."),
            ("Invio", "Modifica la clausola o invia la proposta."),
            ("Escape", "Chiude senza inviare l'accordo."),
        ),
    ),
    "empire_view": (
        "Colonie e Settori",
        (
            ("Tab e Shift Tab", "Salta tra schede, settori, pianeti e azioni."),
            ("Su e Giù", "Scorri pianeti, governatori e indicatori del settore."),
            ("Invio", "Apre la scheda del pianeta o del controllo selezionato."),
            ("Escape", "Chiude Colonie e Settori."),
        ),
    ),
    "savegame_view": (
        "Salva Partita",
        (
            ("Tab e Shift Tab", "Passa tra Campi di Testo, Controlli e Azioni, e Informazioni."),
            ("Invio su Nome Salvataggio", "Entra in modifica per digitare il nome del salvataggio."),
            ("Invio su Salva", "Conferma il salvataggio della partita."),
            ("Escape", "Chiude senza salvare."),
        ),
    ),
    "ship_designer_view": (
        "Progettista Navi",
        (
            ("Tab e Shift Tab", "Salta tra campi testo, controlli e informazioni."),
            ("Su e Giù", "Scorri progetti nave, auto-genera, salva o elimina."),
            ("Invio", "Attiva il controllo o entra in modifica nome progetto."),
            ("Escape", "Chiude Progettista Navi."),
        ),
    ),
    "discoveries_view": (
        "Scoperte e Reliquie",
        (
            ("Tab e Shift Tab", "Salta tra Schede, Riepilogo, Reliquie, Azioni Manufatti, Azioni Astrali, Collezione, Vivario e Azioni."),
            ("Su e Giù", "Scorri reliquie, azioni manufatti, esemplari o creature."),
            ("Invio", "Cambia scheda (Z, X, C, V), attiva una reliquia o un'azione manufatti, oppure chiude la finestra."),
            ("NVDA D o Alt Shift D", "Legge il tooltip nativo della reliquia, azione o esemplare selezionato."),
            ("Ctrl R o Numpad diviso", "Legge il riepilogo di reliquie ritrovate, tripudio, manufatti e azioni disponibili."),
            ("Escape", "Chiude Scoperte e Reliquie."),
        ),
    ),
    "context_orders": (
        "Menu Ordini",
        (
            ("Su e Giù o Numpad 8 e 2", "Scorri le azioni disponibili per la flotta o nave sul bersaglio scelto."),
            ("Invio", "Conferma ed esegue l'ordine selezionato."),
            ("Escape", "Chiude il Menu Ordini senza annullare la selezione della flotta."),
        ),
    ),
    "outliner_options": (
        "Opzioni Outliner",
        (
            ("Su e Giù", "Scorri categorie, caselle di visibilità e pulsanti sposta su o giù."),
            ("Invio", "Attiva o disattiva la categoria oppure modifica l'ordine."),
            ("Escape", "Chiude Opzioni Outliner."),
        ),
    ),
    "anomaly_view": (
        "Anomalia",
        (
            ("Su e Giù", "Scorri livello, difficoltà, scienziato e opzioni di ricerca."),
            ("Invio", "Avvia ricerca, assegna scienziato o lascia l'anomalia."),
            ("Escape", "Chiude la schermata anomalia."),
        ),
    ),
    "archaeology_view": (
        "Sito Archeologico",
        (
            ("Tab e Shift Tab", "Salta tra storia, capitoli, opzioni scavo e azioni."),
            ("Invio", "Sceglie l'opzione di scavo o assegna uno scienziato."),
            ("Escape", "Chiude il sito archeologico."),
        ),
    ),
    "astral_rift_view": (
        "Fenditura Astrale",
        (
            ("Tab e Shift Tab", "Salta tra storia, fasi, opzioni e azioni."),
            ("Invio", "Sceglie l'opzione o avanza alla fase successiva."),
            ("Escape", "Chiude la fenditura astrale."),
        ),
    ),
    "manual_resettlement_view": (
        "Reinsediamento Manuale",
        (
            ("Tab e Shift Tab", "Passa tra menu a tendina pianeti, elenco popolazione e azioni."),
            ("Invio", "Apre un menu a tendina pianeta o sposta l'unità selezionata."),
            ("Escape", "Chiude il reinsediamento."),
        ),
    ),
    "trade_view": (
        "Scambio Diplomatico",
        (
            ("Tab e Shift Tab", "Salta tra offerte, richieste, saldo scambio e conferma."),
            ("Su e Giù", "Scorri risorse, trattati e pulsanti aumenta o riduci."),
            ("Escape", "Chiude senza inviare lo scambio."),
        ),
    ),
    "category_policies_view": (
        "Politiche",
        (
            ("Su e Giù", "Scorri le opzioni disponibili per la politica selezionata."),
            ("Invio", "Applica l'opzione scelta."),
            ("Escape", "Chiude il pannello politiche."),
        ),
    ),
    "megastructure_view": (
        "Megastruttura",
        (
            ("Tab e Shift Tab", "Salta tra stato, moduli, cantiere e azioni."),
            ("Invio", "Potenzia, gestisce i moduli o apre il catalogo."),
            ("Escape", "Chiude la scheda megastruttura."),
        ),
    ),
    "system_bodies": (
        "Corpi Celesti del Sistema",
        (
            ("Tab e Shift Tab", "Salta tra Riepilogo Sistema, Corpi con Opportunità, Altri Corpi Inquadrati, Corpi Fuori Vista e Azioni Sistema."),
            ("Su e Giù", "Scorri pianeti, stelle, asteroidi, depositi sfruttati o non sfruttati, anomalie e siti archeologici."),
            ("Invio su un corpo inquadrato", "Seleziona direttamente quel singolo corpo celeste nella vista sistema."),
            ("Alt Shift Invio su un corpo inquadrato", "Apre il Menu Ordini (clic destro) direttamente su quel singolo corpo celeste (alias Control Shift Invio; richiede una flotta selezionata)."),
            ("NVDA D o Alt Shift D", "Legge il tooltip nativo del controllo evidenziato."),
            ("Ctrl R o Numpad diviso", "Legge il riepilogo del sistema, depositi non sfruttati e anomalie."),
            ("Escape o Alt B", "Chiude la vista Corpi Celesti e torna all'HUD."),
        ),
    ),
    "multiplayer_view": (
        "Cerca Partite Multiplayer",
        (
            ("Tab e Shift Tab", "Salta tra Profilo e Ricerca, Azioni Principali, Server Disponibili, Filtri e Ordinamento."),
            ("Ctrl F", "Porta subito il focus sul campo di ricerca per nome server."),
            ("Invio", "Scansiona i server, apre Ospita Partita, Partecipa o attiva un filtro."),
            ("Escape", "Torna al menu principale."),
        ),
    ),
    "multiplayer_coop_view": (
        "Cerca Partite Cooperativa",
        (
            ("Tab e Shift Tab", "Salta tra Profilo e Ricerca, Azioni Principali, Server Disponibili, Filtri e Ordinamento."),
            ("Ctrl F", "Porta subito il focus sul campo di ricerca per nome server."),
            ("Invio", "Scansiona i server, apre Ospita Partita, Partecipa o attiva un filtro."),
            ("Escape", "Torna al menu principale."),
        ),
    ),
    "mp_host_window": (
        "Ospita Partita",
        (
            ("Tab e Shift Tab", "Salta tra Configurazione Server e Azioni."),
            ("Sinistra e Destra", "Cambia la visibilità del server."),
            ("Ctrl Invio", "Conferma e avvia l'hosting della partita."),
            ("Escape", "Annulla e torna al browser server."),
        ),
    ),
    "mp_connect_window": (
        "Connessione Diretta al Server",
        (
            ("Su e Giù", "Scorre indirizzo o ID server, password e azioni."),
            ("Ctrl Invio", "Si connette al server indicato."),
            ("Escape", "Annulla e torna al browser server."),
        ),
    ),
    "mp_game_setup": (
        "Lobby Multiplayer",
        (
            ("Tab e Shift Tab", "Salta tra Schede, Giocatori, Chat Lobby, Impostazioni Galassia e Azioni."),
            ("Invio", "Seleziona impero, invia messaggi o copia l'ID del server."),
            ("Escape", "Torna al menu precedente."),
        ),
    ),
    "ingame_mp_lobby": (
        "Lobby di Partita",
        (
            ("Tab e Shift Tab", "Salta tra Schede, Chat, Giocatori e Azioni."),
            ("Invio", "Apre l'input chat o attiva i comandi della lobby."),
            ("Escape", "Chiude la lobby in partita."),
        ),
    ),
}

GLOBAL_HELP_SUMMARY_IT = (
    "Comandi StellarisAccess: "
    "Su e Giù o Numpad 8 e 2 per navigare. "
    "Sinistra e Destra o Numpad 4 e 6 per regolare selettori e cursori. "
    "Pagina Su e Pagina Giù o Shift Sinistra e Shift Destra per regolazione rapida dei cursori o salto di 5 voci. "
    "Tab e Shift Tab o Numpad 7 e 9 per cambiare sezione. "
    "Invio per attivare. Spazio mette in pausa in partita. "
    "Escape per chiudere aiuto, Outliner, Menu Ordini o finestre. "
    "Alt O per Outliner, Alt U menu impero, Alt J governo e consiglio, Alt W diplomazia e guerre, Alt G atlante galattico, Alt Home o Alt Shift C sistema capitale, Alt B corpi celesti del sistema, Alt Shift B segnalibri, Alt V gestore flotte, Alt P pianificatore espansione, Alt C stato combattimenti, Alt M mercato, Alt I bilancio, Alt K tecnologia, Alt F ricerca sistemi, Alt Q ordini flotta, Alt Shift Invio menu ordini su corpo o centro mappa. "
    "Alt T tempo e pausa, Alt R risorse, Alt A avvisi e notifiche. "
    "Numpad 5 per rileggere. NVDA D, Alt Shift D o Numpad asterisco legge il tooltip. Alt Shift P o NVDA Alt P sposta il cursore fuori area e chiude i tooltip. NVDA Tab per dove sono. Ctrl R o Numpad diviso per il riepilogo. "
    "Home e Fine prima e ultima voce. Alt Shift N Navigatore Rapido. "
    "Numpad punto per silenzio. "
    "Alt Shift S o NVDA Alt Shift S per Impostazioni addon. "
    "NVDA H o Alt H per Aiuto Generale. Alt Shift H o NVDA Shift H per Aiuto Contestuale. "
    "Alt Shift F profilo verbosità annunci. Control Alt Pagina Su, Pagina Giù, Home e Fine cronologia annunci. "
    "Alt Shift L per livello log leggero o debug. "
    "NVDA Shift S per lo stato. NVDA Shift E per sospendere o riattivare. "
    "NVDA Shift D per salvare diagnostica."
)
