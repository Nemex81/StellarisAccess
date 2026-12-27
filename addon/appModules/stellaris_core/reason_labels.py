"""AST-pure Italian translator for technical status codes and failure reasons."""

from __future__ import annotations

from .models import ProviderStatus

_STATUS_LABELS_IT: dict[str, str] = {
    "ready": "pronto",
    "detached": "non agganciato",
    "schema_mismatch": "versione non compatibile",
    "read_error": "errore di lettura",
}

_REASON_LABELS_IT: dict[str, str] = {
    "ok": "",
    "target_window_not_foreground": "finestra di Stellaris non in primo piano",
    "target_window_unavailable": "finestra di Stellaris non disponibile",
    "invalid_window": "finestra di Stellaris non valida",
    "window_pid_mismatch": "finestra non corrispondente al processo di gioco",
    "client_rect_unavailable": "dimensioni della finestra non disponibili",
    "client_origin_unavailable": "posizione della finestra non disponibile",
    "client_to_screen_failed": "conversione coordinate finestra non riuscita",
    "geometry_unavailable": "geometria della finestra non disponibile",
    "set_cursor_pos_failed": "spostamento del cursore non riuscito",
    "executor_closed": "esecutore comandi non attivo",
    "process_not_running": "processo di Stellaris non attivo",
    "process_not_attached": "processo di Stellaris non agganciato",
    "invalid_g_pGui": "interfaccia di gioco non ancora pronta",
    "invalid_module_base": "indirizzo del modulo di gioco non disponibile",
    "gamestate_null": "partita non ancora avviata",
    "no_players": "nessun giocatore attivo nella partita",
    "invalid_player_country": "impero del giocatore non disponibile",
    "systems_array_empty": "elenco dei sistemi stellari vuoto",
    "player_country_lookup_failed": "dati dell'impero non leggibili",
    "intel_array_invalid": "dati di esplorazione non validi",
    "intel_array_unreadable": "dati di esplorazione non leggibili",
    "fleet_pool_null": "elenco flotte non ancora disponibile",
    "fleet_pool_invalid": "elenco flotte non valido",
    "relations_owner_mismatch": "dati relazioni diplomatiche non coerenti",
    "relations_ids_unreadable": "elenco relazioni diplomatiche non leggibile",
    "missing_galaxy_schema": "schema galassia mancante",
    "missing_fleet_schema": "schema flotte mancante",
    "missing_fleet_pool_rva": "riferimento flotte mancante",
    "missing_country_schema": "schema imperi mancante",
    "timestamp_mismatch": "versione di Stellaris non compatibile con lo schema",
    "size_of_image_mismatch": "dimensione dell'eseguibile non compatibile con lo schema",
    "entry_point_mismatch": "punto di ingresso dell'eseguibile non compatibile",
    "unexpected_pe_magic": "formato eseguibile non riconosciuto",
    "missing_mz_signature": "intestazione eseguibile non valida",
    "missing_pe_signature": "firma eseguibile non valida",
    "invalid_e_lfanew": "intestazione eseguibile danneggiata",
    "clipped": "controllo fuori dall'area visibile",
    "dispatched_async": "",
    "no_target_point": "coordinate del controllo non disponibili",
    "unsupported": "operazione non supportata",
    "right_click_unsupported": "clic destro non supportato",
    "scroll_unsupported": "scorrimento non supportato",
    "no_tooltip": "nessun suggerimento disponibile",
    "tooltip_unavailable": "suggerimento non disponibile",
    "invalid_viewport": "risoluzione finestra non valida",
    "empty_key": "tasto non valido",
}

_REASON_PREFIXES_IT: tuple[tuple[str, str], ...] = (
    ("client_point_out_of_bounds", "coordinate del controllo fuori dalla finestra"),
    ("send_key_incomplete", "invio del tasto al gioco incompleto"),
    ("send_input_rclick_incomplete", "invio del clic destro al gioco incompleto"),
    ("send_input_incomplete", "invio del comando al gioco incompleto"),
    ("postmessage_rclick_incomplete", "invio del clic destro al gioco non riuscito"),
    ("postmessage_incomplete", "invio del comando al gioco non riuscito"),
    ("send_wheel_incomplete", "invio dello scorrimento al gioco incompleto"),
    ("schema_mismatch", "versione di Stellaris non compatibile con lo schema"),
    ("read_error", "errore di lettura dal gioco"),
    ("clicked_", "comando inviato"),
    ("rclicked_", "clic destro inviato"),
    ("wheel(", "scorrimento inviato"),
    ("sent_nvda_gesture", "tasto inviato"),
    ("sent_key", "tasto inviato"),
)


def translate_status_it(status: ProviderStatus | str) -> str:
    """Translate a ProviderStatus enum or string into natural Italian."""
    raw = status.value if isinstance(status, ProviderStatus) else str(status or "").strip()
    key = raw.lower()
    return _STATUS_LABELS_IT.get(key, "stato non disponibile")


def translate_reason_it(reason: str | None) -> str:
    """Translate an internal English snake_case reason code into natural Italian."""
    raw = str(reason or "").strip()
    if not raw:
        return ""
    if raw in _REASON_LABELS_IT:
        return _REASON_LABELS_IT[raw]
    low = raw.lower()
    if low in _REASON_LABELS_IT:
        return _REASON_LABELS_IT[low]
    for prefix, label in _REASON_PREFIXES_IT:
        if low.startswith(prefix.lower()):
            return label
    # Preserve already-localized Italian messages (contain spaces and accented letters or Italian terms).
    if " " in raw and "_" not in raw:
        return raw
    return "operazione non riuscita"
