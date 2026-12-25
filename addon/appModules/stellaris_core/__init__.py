"""Pure domain models and text utilities for StellarisAccess."""

from .models import (
    GuiRect,
    ProbeSnapshot,
    ProviderStatus,
    RawWidgetNode,
    ScreenPoint,
    ViewportInfo,
    WidgetKind,
    WindowSnapshot,
)
from .text_cleaner import clean_stellaris_text

__all__ = [
    "GuiRect",
    "ProbeSnapshot",
    "ProviderStatus",
    "RawWidgetNode",
    "ScreenPoint",
    "ViewportInfo",
    "WidgetKind",
    "WindowSnapshot",
    "clean_stellaris_text",
]
