"""Win32 read-only memory backend, schema loader, and pdx_oldgui reader."""

from .oldgui_reader import OldGuiMemoryProvider
from .oldgui_structures import load_oldgui_schema, validate_pe_header
from .win32_memory_backend import (
    MemoryReader,
    Win32MemoryBackend,
    find_process_hwnd,
    find_stellaris_pid,
    get_client_origin_screen,
    get_client_rect_size,
    send_single_left_click,
)

__all__ = [
    "MemoryReader",
    "OldGuiMemoryProvider",
    "Win32MemoryBackend",
    "find_process_hwnd",
    "find_stellaris_pid",
    "get_client_origin_screen",
    "get_client_rect_size",
    "load_oldgui_schema",
    "send_single_left_click",
    "validate_pe_header",
]
