"""Virtualized NVDA-first UI views for StellarisAccess."""

from .builder import build_virtual_view
from .frontend_view import build_frontend_view
from .game_setup_view import build_game_setup_view
from .ingame_hud_view import (
    build_ingame_hud_view,
    build_start_screen_view,
    format_alerts_summary,
    format_resources_summary,
    format_time_summary,
)
from .loadgame_view import build_loadgame_view
from .models import VirtualItem, VirtualItemKind, VirtualView
from .pause_menu_view import build_pause_menu_view
from .settings_view import build_settings_view

__all__ = [
    "VirtualItem",
    "VirtualItemKind",
    "VirtualView",
    "build_frontend_view",
    "build_game_setup_view",
    "build_ingame_hud_view",
    "build_loadgame_view",
    "build_pause_menu_view",
    "build_settings_view",
    "build_start_screen_view",
    "build_virtual_view",
    "format_alerts_summary",
    "format_resources_summary",
    "format_time_summary",
]
