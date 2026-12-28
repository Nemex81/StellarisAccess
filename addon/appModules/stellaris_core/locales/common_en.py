"""English domain catalog: common UI, settings dialog, roles, statuses, reasons, controller."""

from __future__ import annotations

COMMON_EN: dict[str, str] = {
    # Settings dialog
    "settings.title": "StellarisAccess Settings",
    "settings.intro": "Configure StellarisAccess behavior. Press OK to save and apply immediately.",
    "settings.language": "StellarisAccess interface language:",
    "settings.language.auto": "Automatic (NVDA language)",
    "settings.language.it": "Italian",
    "settings.language.en": "English",
    "settings.feed_verbosity": "Automatic announcements verbosity:",
    "settings.feed_verbosity.standard": "Standard",
    "settings.feed_verbosity.essential": "Essential",
    "settings.feed_verbosity.silent": "Silent",
    "settings.announce_position": "Announce list position (e.g. 3 of 12)",
    "settings.braille_enabled": "Send dedicated output to Braille display",
    "settings.earcons_enabled": "Enable sound effects (wrap, confirmations, errors)",
    "settings.earcon_volume": "Sound effects volume (5-40):",
    "settings.auto_park_enabled": "Automatic safe cursor parking",
    "settings.auto_read_window_content": "Automatically read window content and shortcuts when opened",
    "settings.tooltip_wait_ms": "Native tooltip hover delay (milliseconds):",
    "settings.poll_interval_ms": "Interface refresh rate:",
    "settings.poll_interval_ms.150": "Responsive (150 ms)",
    "settings.poll_interval_ms.200": "Balanced (200 ms)",
    "settings.poll_interval_ms.300": "Power saving (300 ms)",
    "settings.log_level": "Diagnostic runtime log level:",
    "settings.log_level.light": "Light",
    "settings.log_level.debug": "Detailed (Debug)",
    "settings.btn.reset": "Restore defaults",
    "settings.btn.open_logs": "Open log folder",
    "settings.btn.ok": "OK",
    "settings.btn.cancel": "Cancel",
    "settings.msg.saved": "Settings saved.",
    "settings.msg.reset_done": "Default settings restored in controls. Press OK to save.",
    "settings.msg.open_logs_failed": "Could not open the log folder.",
    "settings.msg.unavailable": "Settings dialog unavailable.",
}
