"""Win32 explicit action executor using strict foreground checks, hardware scancodes, and optional async C-06 dispatch."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import threading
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
    get_client_origin_screen,
    get_client_rect_size,
    is_valid_process_hwnd,
    send_mouse_wheel,
    send_single_left_click,
    send_single_right_click,
)

VK_ESCAPE = 0x1B
VK_F = 0x46
KEYEVENTF_UNICODE = 0x0004

_U32.MapVirtualKeyW.argtypes = [wt.UINT, wt.UINT]
_U32.MapVirtualKeyW.restype = wt.UINT


class Win32ActionExecutor:
    """Executes verified single clicks and hardware-scancode keys on stellaris.exe."""

    def __init__(
        self,
        pid_getter: Callable[[], int],
        hwnd_getter: Callable[[], int] | None = None,
        nvda_key_sender: Callable[[str], None] | None = None,
        *,
        viewport_getter: Callable[[], tuple[int, int]] | None = None,
        async_mode: bool = False,
        notify_fn: Callable[[Callable[..., None], tuple[object, ...]], None] | None = None,
        on_action_done: Callable[[bool, str], None] | None = None,
    ) -> None:
        self._pid_getter = pid_getter
        self._hwnd_getter = hwnd_getter
        self._nvda_key_sender = nvda_key_sender
        self._viewport_getter = viewport_getter
        self._async_mode = bool(async_mode)
        self._notify_fn = notify_fn
        self._on_action_done = on_action_done
        self._lock = threading.Lock()
        self._closed = False

    def close(self) -> None:
        """Suppress pending async actions and callbacks on AppModule terminate."""
        self._closed = True

    def _emit_done(self, ok: bool, reason: str) -> None:
        if self._closed or self._on_action_done is None:
            return
        if self._notify_fn is not None:
            self._notify_fn(self._on_action_done, (ok, reason))
        else:
            self._on_action_done(ok, reason)

    def _resolve_hwnd(self) -> tuple[int | None, int]:
        pid = int(self._pid_getter() or 0)
        expected_pid = pid if pid > 0 else None
        hwnd = int(self._hwnd_getter() or 0) if self._hwnd_getter is not None else 0
        if not is_valid_process_hwnd(hwnd, expected_pid):
            hwnd = int(find_process_hwnd(pid) or 0) if pid > 0 else 0
        return (hwnd if hwnd > 0 else None, pid)

    def click_client(self, x: int, y: int, *, repeat: int = 1) -> tuple[bool, str]:
        hwnd, pid = self._resolve_hwnd()
        if hwnd is None:
            return (False, "target_window_unavailable")
        expected_pid = pid if pid > 0 else None
        raw_vp = self._viewport_getter() if self._viewport_getter is not None else None
        src_vp = raw_vp if (raw_vp is not None and raw_vp[0] > 0 and raw_vp[1] > 0) else None
        cx, cy = int(x), int(y)
        clicks = max(1, min(15, int(repeat)))
        if not self._async_mode:
            if clicks > 1:
                return send_single_left_click(
                    hwnd, cx, cy, expected_pid=expected_pid, source_viewport=src_vp, repeat=clicks
                )
            return send_single_left_click(
                hwnd, cx, cy, expected_pid=expected_pid, source_viewport=src_vp
            )

        def _worker() -> None:
            with self._lock:
                if self._closed:
                    return
                time.sleep(0.03)
                if self._closed:
                    return
                if clicks > 1:
                    ok, reason = send_single_left_click(
                        hwnd, cx, cy, expected_pid=expected_pid, source_viewport=src_vp, repeat=clicks
                    )
                else:
                    ok, reason = send_single_left_click(
                        hwnd, cx, cy, expected_pid=expected_pid, source_viewport=src_vp
                    )
            self._emit_done(ok, reason)

        threading.Thread(target=_worker, daemon=True).start()
        return (True, "dispatched_async")

    def right_click_client(self, x: int, y: int) -> tuple[bool, str]:
        hwnd, pid = self._resolve_hwnd()
        if hwnd is None:
            return (False, "target_window_unavailable")
        expected_pid = pid if pid > 0 else None
        raw_vp = self._viewport_getter() if self._viewport_getter is not None else None
        src_vp = raw_vp if (raw_vp is not None and raw_vp[0] > 0 and raw_vp[1] > 0) else None
        cx, cy = int(x), int(y)
        if not self._async_mode:
            return send_single_right_click(
                hwnd, cx, cy, expected_pid=expected_pid, source_viewport=src_vp
            )

        def _worker() -> None:
            with self._lock:
                if self._closed:
                    return
                time.sleep(0.03)
                if self._closed:
                    return
                ok, reason = send_single_right_click(
                    hwnd, cx, cy, expected_pid=expected_pid, source_viewport=src_vp
                )
            self._emit_done(ok, reason)

        threading.Thread(target=_worker, daemon=True).start()
        return (True, "dispatched_async")

    def hover_and_click_client(
        self,
        hover_x: int,
        hover_y: int,
        click_x: int,
        click_y: int,
        *,
        hover_wait_s: float = 0.45,
    ) -> tuple[bool, str]:
        """Hover a client coordinate (e.g. left sidebar edge) then send a single left click."""
        hwnd, pid = self._resolve_hwnd()
        if hwnd is None:
            return (False, "target_window_unavailable")
        expected_pid = pid if pid > 0 else None
        raw_vp = self._viewport_getter() if self._viewport_getter is not None else None
        src_vp = raw_vp if (raw_vp is not None and raw_vp[0] > 0 and raw_vp[1] > 0) else None
        hx, hy = int(hover_x), int(hover_y)
        cx, cy = int(click_x), int(click_y)
        wait_s = max(0.05, min(1.5, float(hover_wait_s)))

        def _do_hover_click() -> tuple[bool, str]:
            if expected_pid is not None:
                proc_id = wt.DWORD()
                _U32.GetWindowThreadProcessId(hwnd, ctypes.byref(proc_id))
                if int(proc_id.value) != expected_pid:
                    return (False, "window_pid_mismatch")
            if not _focus_window_strict(hwnd):
                return (False, "target_window_not_foreground")
            shx, shy = hx, hy
            if src_vp is not None:
                cw, ch = get_client_rect_size(hwnd)
                if cw > 0 and ch > 0:
                    shx = int(round(hx * (cw / float(src_vp[0]))))
                    shy = int(round(hy * (ch / float(src_vp[1]))))
            ox, oy = get_client_origin_screen(hwnd)
            _U32.SetCursorPos(int(ox + shx), int(oy + shy))
            time.sleep(0.12)
            _U32.SetCursorPos(int(ox + shx + 6), int(oy + shy))
            time.sleep(wait_s)
            return send_single_left_click(
                hwnd, cx, cy, expected_pid=expected_pid, source_viewport=src_vp
            )

        if not self._async_mode:
            return _do_hover_click()

        def _worker() -> None:
            with self._lock:
                if self._closed:
                    return
                ok, reason = _do_hover_click()
            self._emit_done(ok, reason)

        threading.Thread(target=_worker, daemon=True).start()
        return (True, "dispatched_async")

    def scroll_client(self, x: int, y: int, delta_notches: int) -> tuple[bool, str]:
        hwnd, pid = self._resolve_hwnd()
        if hwnd is None:
            return (False, "target_window_unavailable")
        expected_pid = pid if pid > 0 else None
        raw_vp = self._viewport_getter() if self._viewport_getter is not None else None
        src_vp = raw_vp if (raw_vp is not None and raw_vp[0] > 0 and raw_vp[1] > 0) else None
        cx, cy, delta = int(x), int(y), int(delta_notches)
        if not self._async_mode:
            return send_mouse_wheel(
                hwnd, cx, cy, delta, expected_pid=expected_pid, source_viewport=src_vp
            )

        def _worker() -> None:
            with self._lock:
                if self._closed:
                    return
                ok, reason = send_mouse_wheel(
                    hwnd, cx, cy, delta, expected_pid=expected_pid, source_viewport=src_vp
                )
            self._emit_done(ok, reason)

        threading.Thread(target=_worker, daemon=True).start()
        return (True, "dispatched_async")

    def hover_client(
        self,
        x: int,
        y: int,
        *,
        wait_s: float = 0.45,
        on_ready: Callable[[bool, str], None] | None = None,
    ) -> tuple[bool, str]:
        """Move the cursor over a client coordinate without clicking (for native tooltips)."""
        hwnd, pid = self._resolve_hwnd()
        if hwnd is None:
            return (False, "target_window_unavailable")
        expected_pid = pid if pid > 0 else None
        raw_vp = self._viewport_getter() if self._viewport_getter is not None else None
        src_vp = raw_vp if (raw_vp is not None and raw_vp[0] > 0 and raw_vp[1] > 0) else None
        hx, hy = int(x), int(y)
        delay = max(0.05, min(1.5, float(wait_s)))

        def _do_hover() -> tuple[bool, str]:
            if expected_pid is not None:
                proc_id = wt.DWORD()
                _U32.GetWindowThreadProcessId(hwnd, ctypes.byref(proc_id))
                if int(proc_id.value) != expected_pid:
                    return (False, "window_pid_mismatch")
            if not _focus_window_strict(hwnd):
                return (False, "target_window_not_foreground")
            shx, shy = hx, hy
            if src_vp is not None:
                csize = get_client_rect_size(hwnd)
                if csize is not None and csize[0] > 0 and csize[1] > 0:
                    shx = int(round(hx * (csize[0] / float(src_vp[0]))))
                    shy = int(round(hy * (csize[1] / float(src_vp[1]))))
            origin = get_client_origin_screen(hwnd)
            if origin is None:
                return (False, "client_to_screen_failed")
            if not _U32.SetCursorPos(int(origin[0] + shx), int(origin[1] + shy)):
                return (False, "set_cursor_pos_failed")
            time.sleep(0.08)
            _U32.SetCursorPos(int(origin[0] + shx + 1), int(origin[1] + shy))
            time.sleep(delay)
            return (True, f"hovered_vp({hx},{hy})")

        if not self._async_mode:
            ok, reason = _do_hover()
            if on_ready is not None:
                on_ready(ok, reason)
            return (ok, reason)

        def _worker() -> None:
            with self._lock:
                if self._closed:
                    return
                ok, reason = _do_hover()
            if self._closed or on_ready is None:
                return
            if self._notify_fn is not None:
                self._notify_fn(on_ready, (ok, reason))
            else:
                on_ready(ok, reason)

        threading.Thread(target=_worker, daemon=True).start()
        return (True, "dispatched_async")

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
            if self._async_mode:
                def _wait_done() -> None:
                    time.sleep(0.10)
                    self._emit_done(True, "sent_nvda_gesture(escape)")

                threading.Thread(target=_wait_done, daemon=True).start()
                return (True, "dispatched_async")
            time.sleep(0.06)
            return (True, "sent_nvda_gesture(escape)")
        return self.send_key_vk(VK_ESCAPE)

    def open_gotobox_and_type(self, text: str) -> tuple[bool, str]:
        """Open Stellaris gotobox (F) and type a system name via Unicode SendInput."""
        hwnd, pid = self._resolve_hwnd()
        if hwnd is None:
            return (False, "target_window_unavailable")
        clean_text = str(text or "").strip()[:80]

        def _do_type() -> tuple[bool, str]:
            if pid > 0:
                proc_id = wt.DWORD()
                _U32.GetWindowThreadProcessId(hwnd, ctypes.byref(proc_id))
                if int(proc_id.value) != pid:
                    return (False, "window_pid_mismatch")
            if not _focus_window_strict(hwnd):
                return (False, "target_window_not_foreground")
            ok, reason = self.send_key_vk(VK_F)
            if not ok:
                return (False, reason)
            if not clean_text:
                return (True, "opened_gotobox")
            time.sleep(0.18)
            for ch in clean_text:
                code = ord(ch)
                if code > 0xFFFF:
                    continue
                down = _INPUT()
                down.type = INPUT_KEYBOARD
                down.union.ki = _KEYBDINPUT(0, code, KEYEVENTF_UNICODE, 0, 0)
                up = _INPUT()
                up.type = INPUT_KEYBOARD
                up.union.ki = _KEYBDINPUT(0, code, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, 0, 0)
                if int(_U32.SendInput(1, ctypes.byref(down), ctypes.sizeof(_INPUT))) != 1:
                    return (True, "opened_gotobox_partial")
                int(_U32.SendInput(1, ctypes.byref(up), ctypes.sizeof(_INPUT)))
                time.sleep(0.012)
            return (True, "opened_gotobox_typed")

        if not self._async_mode:
            return _do_type()

        def _worker() -> None:
            with self._lock:
                if self._closed:
                    return
                ok, reason = _do_type()
            self._emit_done(ok, reason)

        threading.Thread(target=_worker, daemon=True).start()
        return (True, "dispatched_async")
