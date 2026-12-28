"""Italian domain catalog: common UI, settings dialog, roles, statuses, reasons, controller."""

from __future__ import annotations

COMMON_IT: dict[str, str] = {
    # Settings dialog
    "settings.title": "Impostazioni StellarisAccess",
    "settings.intro": "Configura il comportamento di StellarisAccess. Premi OK per salvare e applicare subito.",
    "settings.language": "Lingua dell'interfaccia di StellarisAccess:",
    "settings.language.auto": "Automatica (lingua di NVDA)",
    "settings.language.it": "Italiano",
    "settings.language.en": "Inglese",
    "settings.feed_verbosity": "Verbosità degli annunci automatici:",
    "settings.feed_verbosity.standard": "Standard",
    "settings.feed_verbosity.essential": "Essenziale",
    "settings.feed_verbosity.silent": "Silenzioso",
    "settings.announce_position": "Annuncia posizione negli elenchi (es. 3 di 12)",
    "settings.braille_enabled": "Invia output dedicato al display Braille",
    "settings.earcons_enabled": "Abilita effetti sonori (avvolgimento, conferme, errori)",
    "settings.earcon_volume": "Volume effetti sonori (5-40):",
    "settings.auto_park_enabled": "Parcheggio automatico sicuro del cursore",
    "settings.auto_read_window_content": "Leggi automaticamente contenuto e tasti rapidi all'apertura delle finestre",
    "settings.tooltip_wait_ms": "Attesa lettura suggerimento nativo (millisecondi):",
    "settings.poll_interval_ms": "Frequenza aggiornamento interfaccia:",
    "settings.poll_interval_ms.150": "Reattiva (150 ms)",
    "settings.poll_interval_ms.200": "Bilanciata (200 ms)",
    "settings.poll_interval_ms.300": "Risparmio risorse (300 ms)",
    "settings.log_level": "Livello registro diagnostico (log runtime):",
    "settings.log_level.light": "Leggero",
    "settings.log_level.debug": "Dettagliato (Debug)",
    "settings.btn.reset": "Ripristina predefinite",
    "settings.btn.open_logs": "Apri cartella log",
    "settings.btn.ok": "OK",
    "settings.btn.cancel": "Annulla",
    "settings.msg.saved": "Impostazioni salvate.",
    "settings.msg.reset_done": "Impostazioni predefinite ripristinate nei controlli. Premi OK per salvare.",
    "settings.msg.open_logs_failed": "Impossibile aprire la cartella dei log.",
    "settings.msg.unavailable": "Finestra impostazioni non disponibile.",
}
