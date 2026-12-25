"""Win32 explicit action executor using strict foreground checks and hardware scancodes."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import time
from typing import Callable

from .win32_memory_backend import (
    _U32,
    _focus_window_strict,
    find_process_hwnd,
    send_single_left_click,
)

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
VK_ESCAPE = 0x1B


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wt.WORD),
        ("wScan", wt.WORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _KINPUT_UNION(ctypes.Union):
    _fields_ = [("ki", _KEYBDINPUT), ("pad", ctypes.c_byte * 32)]


class _KINPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", _KINPUT_UNION)]


_U32.MapVirtualKeyW.argtypes = [wt.UINT, wt.UINT]
_U32.MapVirtualKeyW.restype = wt.UINT


class Win32ActionExecutor:
    """Executes verified single clicks and hardware-scancode keys on stellaris.exe."""

    def __init__(
        self,
        pid_getter: Callable[[], int],
        hwnd_getter: Callable[[], int] | None = None,
    ) -> None:
        self._pid_getter = pid_getter
        self._hwnd_getter = hwnd_getter

    def _resolve_hwnd(self) -> tuple[int | None, int]:
        pid = int(self._pid_getter() or 0)
        hwnd = int(self._hwnd_getter() or 0) if self._hwnd_getter is not None else 0
        if not hwnd and pid > 0:
            hwnd = int(find_process_hwnd(pid) or 0)
        return (hwnd if hwnd > 0 else None, pid)

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        hwnd, pid = self._resolve_hwnd()
        if hwnd is None:
            return (False, "target_window_unavailable")
        return send_single_left_click(hwnd, int(x), int(y), expected_pid=pid if pid > 0 else None)

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        hwnd, pid = self._resolve_hwnd()
        if hwnd is None:
            return (False, "target_window_unavailable")
        if pid > 0:
            proc_id = wt.DWORD()
            _U32.GetWindowThreadProcessId(hwnd, ctypes.byref(proc_id))
            if int(proc_id.value) != pid:
                return (False, "window_pid_mismatch")
        if not _focus_window_strict(hwnd):
            return (False, "target_window_not_foreground")

        scan = int(_U32.MapVirtualKeyW(int(vk), 0))
        down = _KINPUT(type=INPUT_KEYBOARD)
        down.u.ki = _KEYBDINPUT(int(vk), scan, 0, 0, 0)
        up = _KINPUT(type=INPUT_KEYBOARD)
        up.u.ki = _KEYBDINPUT(int(vk), scan, KEYEVENTF_KEYUP, 0, 0)

        sent_down = int(
            _U32.SendInput(1, ctypes.cast(ctypes.byref(down), ctypes.POINTER(_KINPUT)), ctypes.sizeof(_KINPUT))
        )
        time.sleep(0.05)
        sent_up = int(
            _U32.SendInput(1, ctypes.cast(ctypes.byref(up), ctypes.POINTER(_KINPUT)), ctypes.sizeof(_KINPUT))
        )
        if sent_down != 1 or sent_up != 1:
            return (False, f"send_key_incomplete:{sent_down}:{sent_up}")
        return (True, f"sent_vk(0x{int(vk):X},scan=0x{scan:X})")

    def send_escape(self) -> tuple[bool, str]:
        return self.send_key_vk(VK_ESCAPE)
