"""Win32 explicit action executor using strict foreground checks and hardware scancodes."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import time
from typing import Callable

from .win32_memory_backend import (
    INPUT_KEYBOARD,
    KEYEVENTF_KEYUP,
    _INPUT,
    _KEYBDINPUT,
    _U32,
    _focus_window_strict,
    find_process_hwnd,
    is_valid_process_hwnd,
    send_single_left_click,
)

VK_ESCAPE = 0x1B

_U32.MapVirtualKeyW.argtypes = [wt.UINT, wt.UINT]
_U32.MapVirtualKeyW.restype = wt.UINT


class Win32ActionExecutor:
    """Executes verified single clicks and hardware-scancode keys on stellaris.exe."""

    def __init__(
        self,
        pid_getter: Callable[[], int],
        hwnd_getter: Callable[[], int] | None = None,
        nvda_key_sender: Callable[[str], None] | None = None,
    ) -> None:
        self._pid_getter = pid_getter
        self._hwnd_getter = hwnd_getter
        self._nvda_key_sender = nvda_key_sender

    def _resolve_hwnd(self) -> tuple[int | None, int]:
        pid = int(self._pid_getter() or 0)
        expected_pid = pid if pid > 0 else None
        hwnd = int(self._hwnd_getter() or 0) if self._hwnd_getter is not None else 0
        if not is_valid_process_hwnd(hwnd, expected_pid):
            hwnd = int(find_process_hwnd(pid) or 0) if pid > 0 else 0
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
        down = _INPUT()
        down.type = INPUT_KEYBOARD
        down.union.ki = _KEYBDINPUT(int(vk), scan, 0, 0, 0)
        up = _INPUT()
        up.type = INPUT_KEYBOARD
        up.union.ki = _KEYBDINPUT(int(vk), scan, KEYEVENTF_KEYUP, 0, 0)

        sent_down = int(_U32.SendInput(1, ctypes.byref(down), ctypes.sizeof(_INPUT)))
        time.sleep(0.05)
        sent_up = int(_U32.SendInput(1, ctypes.byref(up), ctypes.sizeof(_INPUT)))
        time.sleep(0.06)
        if sent_down != 1 or sent_up != 1:
            return (False, f"send_key_incomplete:{sent_down}:{sent_up}")
        return (True, f"sent_vk(0x{int(vk):X},scan=0x{scan:X})")

    def send_escape(self) -> tuple[bool, str]:
        if self._nvda_key_sender is not None:
            self._nvda_key_sender("escape")
            time.sleep(0.06)
            return (True, "sent_nvda_gesture(escape)")
        return self.send_key_vk(VK_ESCAPE)
