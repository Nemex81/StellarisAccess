"""Virtualized NVDA-first UI views for StellarisAccess."""

from .builder import build_virtual_view
from .frontend_view import build_frontend_view
from .models import VirtualItem, VirtualItemKind, VirtualView
from .settings_view import build_settings_view

__all__ = [
    "VirtualItem",
    "VirtualItemKind",
    "VirtualView",
    "build_frontend_view",
    "build_settings_view",
    "build_virtual_view",
]
