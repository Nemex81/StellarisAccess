"""AST-pure Italian translator for technical status codes and failure reasons."""

from __future__ import annotations

from .i18n import is_english
from .models import ProviderStatus

_STATUS_LABELS_EN: dict[str, str] = {
    "ready": "ready",
    "detached": "detached",
    "schema_mismatch": "incompatible version",
    "read_error": "read error",
}

_REASON_LABELS_EN: dict[str, str] = {
    "ok": "",
    "target_window_not_foreground": "Stellaris window is not in the foreground",
    "target_window_unavailable": "Stellaris window unavailable",
    "invalid_window": "invalid Stellaris window",
    "window_pid_mismatch": "window does not match game process",
    "client_rect_unavailable": "window size unavailable",
    "client_origin_unavailable": "window position unavailable",
    "client_to_screen_failed": "window coordinate conversion failed",
    "geometry_unavailable": "window geometry unavailable",
    "set_cursor_pos_failed": "failed to move cursor",
    "executor_closed": "command executor inactive",
    "process_not_running": "Stellaris process not running",
    "process_not_attached": "Stellaris process not attached",
    "invalid_g_pGui": "game interface not ready yet",
    "invalid_module_base": "game module address unavailable",
    "gamestate_null": "game not started yet",
    "no_players": "no active player in the game",
    "invalid_player_country": "player empire unavailable",
    "systems_array_empty": "star systems list is empty",
    "player_country_lookup_failed": "empire data unreadable",
    "intel_array_invalid": "exploration data invalid",
    "intel_array_unreadable": "exploration data unreadable",
    "fleet_pool_null": "fleet list not available yet",
    "fleet_pool_invalid": "fleet list invalid",
    "relations_owner_mismatch": "diplomatic relations data inconsistent",
    "relations_ids_unreadable": "diplomatic relations list unreadable",
    "missing_galaxy_schema": "missing galaxy schema",
    "missing_fleet_schema": "missing fleet schema",
    "missing_fleet_pool_rva": "missing fleet reference",
    "missing_country_schema": "missing empire schema",
    "timestamp_mismatch": "Stellaris version incompatible with schema",
    "size_of_image_mismatch": "executable size incompatible with schema",
    "entry_point_mismatch": "executable entry point incompatible",
    "unexpected_pe_magic": "unrecognized executable format",
    "missing_mz_signature": "invalid executable header",
    "missing_pe_signature": "invalid executable signature",
    "invalid_e_lfanew": "corrupted executable header",
    "clipped": "control outside visible area",
    "dispatched_async": "",
    "no_target_point": "control coordinates unavailable",
    "unsupported": "operation not supported",
    "right_click_unsupported": "right-click not supported",
    "scroll_unsupported": "scrolling not supported",
    "no_tooltip": "no tooltip available",
    "tooltip_unavailable": "tooltip unavailable",
    "invalid_viewport": "invalid window resolution",
    "empty_key": "invalid key",
}

_REASON_PREFIXES_EN: tuple[tuple[str, str], ...] = (
    ("client_point_out_of_bounds", "control coordinates outside window"),
    ("send_key_incomplete", "incomplete key send to game"),
    ("send_input_rclick_incomplete", "incomplete right-click send to game"),
    ("send_input_incomplete", "incomplete command send to game"),
    ("postmessage_rclick_incomplete", "right-click send to game failed"),
    ("postmessage_incomplete", "command send to game failed"),
    ("send_wheel_incomplete", "incomplete scroll send to game"),
    ("schema_mismatch", "Stellaris version incompatible with schema"),
    ("read_error", "game read error"),
    ("clicked_", "command sent"),
    ("rclicked_", "right-click sent"),
    ("wheel(", "scroll sent"),
    ("sent_nvda_gesture", "key sent"),
    ("sent_key", "key sent"),
)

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


def translate_status(status: ProviderStatus | str, *, lang: str | None = None) -> str:
    """Translate a ProviderStatus enum or string according to active language."""
    raw = status.value if isinstance(status, ProviderStatus) else str(status or "").strip()
    key = raw.lower()
    if is_english(lang):
        return _STATUS_LABELS_EN.get(key, "status unavailable")
    return _STATUS_LABELS_IT.get(key, "stato non disponibile")


def translate_reason(reason: str | None, *, lang: str | None = None) -> str:
    """Translate an internal snake_case reason code according to active language."""
    raw = str(reason or "").strip()
    if not raw:
        return ""
    en = is_english(lang)
    labels = _REASON_LABELS_EN if en else _REASON_LABELS_IT
    prefixes = _REASON_PREFIXES_EN if en else _REASON_PREFIXES_IT
    if raw in labels:
        return labels[raw]
    low = raw.lower()
    if low in labels:
        return labels[low]
    for prefix, label in prefixes:
        if low.startswith(prefix.lower()):
            return label
    if " " in raw and "_" not in raw:
        return raw
    return "operation failed" if en else "operazione non riuscita"


def translate_status_it(status: ProviderStatus | str) -> str:
    """Backward-compatible alias following active add-on language (default Italian)."""
    return translate_status(status)


def translate_reason_it(reason: str | None) -> str:
    """Backward-compatible alias following active add-on language (default Italian)."""
    return translate_reason(reason)
