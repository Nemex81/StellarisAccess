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
    MOUSEEVENTF_MOVE,
    SM_CXVIRTUALSCREEN,
    SM_CYVIRTUALSCREEN,
    SM_XVIRTUALSCREEN,
    SM_YVIRTUALSCREEN,
    WM_MOUSELEAVE,
    WM_MOUSEMOVE,
    _INPUT,
    _KEYBDINPUT,
    _U32,
    _focus_window_strict,
    _send_mouse_input,
    _to_virtual_abs,
    find_process_hwnd,
    get_client_origin_screen,
    get_client_rect_size,
    get_cursor_pos,
    get_window_rect,
    is_valid_process_hwnd,
    send_mouse_wheel,
    send_single_left_click,
    send_single_right_click,
)

VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12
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
        self._seq_lock = threading.Lock()
        self._motion_seq = 0
        self._cursor_dirty_from_hover = False
        self._auto_park_enabled = True
        self._closed = False

    def set_auto_park_enabled(self, enabled: bool) -> None:
        """Enable or disable automatic post-click cursor parking (manual park stays active)."""
        self._auto_park_enabled = bool(enabled)

    def _bump_motion_seq(self) -> int:
        with self._seq_lock:
            self._motion_seq += 1
            return self._motion_seq

    def are_modifiers_down(self) -> bool:
        """Return True while Shift, Ctrl, or Alt is physically held down."""
        return any((int(_U32.GetAsyncKeyState(vk)) & 0x8000) != 0 for vk in (VK_SHIFT, VK_CONTROL, VK_MENU))

    def _wait_modifiers_release(self, max_wait_s: float = 0.35) -> None:
        if not self._async_mode:
            return
        deadline = time.monotonic() + max_wait_s
        while time.monotonic() < deadline:
            if not self.are_modifiers_down():
                return
            time.sleep(0.015)

    @staticmethod
    def compute_inclient_park_point(
        avoid_pt: tuple[int, int] | None,
        vp_w: int,
        vp_h: int,
    ) -> tuple[int, int]:
        """Compute safe in-client dead-zone coordinates tailored to Stellaris HUD."""
        w = int(vp_w) if vp_w > 0 else 1280
        h = int(vp_h) if vp_h > 0 else 720
        park_x = max(72, min(w - 32, int(round(w * 0.22))))
        park_y = max(64, min(h - 36, int(round(h * 0.90))))
        if avoid_pt is not None and abs(int(avoid_pt[0]) - park_x) < 60 and abs(int(avoid_pt[1]) - park_y) < 60:
            park_x = max(72, min(w - 32, int(round(w * 0.72))))
        return (park_x, park_y)

    @staticmethod
    def is_cursor_on_client_edge(
        pt_x: int,
        pt_y: int,
        cl_left: int,
        cl_top: int,
        cl_right: int,
        cl_bottom: int,
        margin_px: int = 24,
    ) -> bool:
        """Return True if screen cursor sits inside the window's edge-scroll band."""
        if cl_right <= cl_left or cl_bottom <= cl_top:
            return False
        if pt_x < cl_left or pt_x > cl_right or pt_y < cl_top or pt_y > cl_bottom:
            return False
        m = max(0, int(margin_px))
        return (
            (pt_x - cl_left) <= m
            or (cl_right - pt_x) <= m
            or (pt_y - cl_top) <= m
            or (cl_bottom - pt_y) <= m
        )

    @staticmethod
    def compute_offscreen_park_screen_point(hwnd: int) -> tuple[int, int] | None:
        """Return Level-1 screen coordinates outside client area (titlebar or virtual desktop margin)."""
        if not hwnd or not _U32.IsWindow(wt.HWND(hwnd)) or _U32.IsIconic(wt.HWND(hwnd)):
            return None
        wr = get_window_rect(hwnd)
        csize = get_client_rect_size(hwnd)
        origin = get_client_origin_screen(hwnd)
        if wr is None or csize is None or origin is None:
            return None
        wl, wt_y, wr_x, _wb = wr
        cw, ch = csize
        cl_left, cl_top = origin
        cl_right, cl_bottom = cl_left + cw, cl_top + ch
        titlebar_h = cl_top - wt_y
        if titlebar_h >= 12 and (wr_x - wl) >= 120:
            return ((wl + wr_x) // 2, wt_y + max(6, titlebar_h // 2))
        vx = int(_U32.GetSystemMetrics(SM_XVIRTUALSCREEN))
        vy = int(_U32.GetSystemMetrics(SM_YVIRTUALSCREEN))
        vw = int(_U32.GetSystemMetrics(SM_CXVIRTUALSCREEN))
        vh = int(_U32.GetSystemMetrics(SM_CYVIRTUALSCREEN))
        if vw <= 1 or vh <= 1:
            return None
        vright = vx + vw
        vbottom = vy + vh
        mid_x = (cl_left + cl_right) // 2
        mid_y = (cl_top + cl_bottom) // 2
        if (cl_left - vx) >= 24:
            return (cl_left - 16, mid_y)
        if (vright - cl_right) >= 24:
            return (cl_right + 16, mid_y)
        if (cl_top - vy) >= 24:
            return (mid_x, cl_top - 16)
        if (vbottom - cl_bottom) >= 24:
            return (mid_x, cl_bottom + 16)
        return None

    def _park_cursor_locked(
        self,
        hwnd: int,
        *,
        expected_pid: int | None = None,
        avoid_pt: tuple[int, int] | None = None,
    ) -> bool:
        if not hwnd or not _U32.IsWindow(wt.HWND(hwnd)) or _U32.IsIconic(wt.HWND(hwnd)):
            return False
        if expected_pid is not None and expected_pid > 0:
            proc_id = wt.DWORD()
            _U32.GetWindowThreadProcessId(hwnd, ctypes.byref(proc_id))
            if int(proc_id.value) != int(expected_pid):
                return False
        csize = get_client_rect_size(hwnd)
        if csize is None:
            return False
        off_sc = self.compute_offscreen_park_screen_point(hwnd)
        if off_sc is not None:
            px, py = int(off_sc[0]), int(off_sc[1])
            _U32.SetCursorPos(px, py)
            ax, ay, abs_flag = _to_virtual_abs(px, py)
            _send_mouse_input(ax, ay, abs_flag, MOUSEEVENTF_MOVE)
            _U32.PostMessageW(wt.HWND(hwnd), WM_MOUSELEAVE, 0, 0)
            return True
        raw_vp = self._viewport_getter() if self._viewport_getter is not None else None
        vp_w, vp_h = raw_vp if (raw_vp is not None and raw_vp[0] > 0 and raw_vp[1] > 0) else csize
        park_vp_x, park_vp_y = self.compute_inclient_park_point(avoid_pt, vp_w, vp_h)
        cw, ch = csize
        phys_x = max(0, min(cw - 1, int(round(park_vp_x * (cw / float(vp_w)))))) if vp_w > 0 else park_vp_x
        phys_y = max(0, min(ch - 1, int(round(park_vp_y * (ch / float(vp_h)))))) if vp_h > 0 else park_vp_y
        origin = get_client_origin_screen(hwnd)
        if origin is None:
            return False
        px, py = int(origin[0] + phys_x), int(origin[1] + phys_y)
        _U32.SetCursorPos(px, py)
        ax, ay, abs_flag = _to_virtual_abs(px, py)
        sent = _send_mouse_input(ax, ay, abs_flag, MOUSEEVENTF_MOVE)
        if sent == 0:
            lparam = ((phys_y & 0xFFFF) << 16) | (phys_x & 0xFFFF)
            _U32.PostMessageW(wt.HWND(hwnd), WM_MOUSEMOVE, 0, lparam)
        return True

    def park_cursor(
        self,
        *,
        force: bool = True,
        avoid_pt: tuple[int, int] | None = None,
    ) -> tuple[bool, str]:
        """Move cursor safely off controls/edge-scroll bands (Level-1 off-client or Level-2 dead zone)."""
        if self._closed:
            return (False, "executor_closed")
        if not force and not self._cursor_dirty_from_hover:
            return (False, "not_dirty")
        hwnd, pid = self._resolve_hwnd()
        if hwnd is None:
            return (False, "target_window_unavailable")
        expected_pid = pid if pid > 0 else None
        my_seq = self._bump_motion_seq()
        if not self._async_mode:
            ok = self._park_cursor_locked(hwnd, expected_pid=expected_pid, avoid_pt=avoid_pt)
            if ok:
                self._cursor_dirty_from_hover = False
            return (ok, "parked" if ok else "park_failed")

        def _worker() -> None:
            with self._lock:
                if self._closed or self._motion_seq != my_seq:
                    return
                if self._park_cursor_locked(hwnd, expected_pid=expected_pid, avoid_pt=avoid_pt):
                    self._cursor_dirty_from_hover = False

        threading.Thread(target=_worker, daemon=True).start()
        return (True, "dispatched_async")

    def park_if_on_edge(self, margin_px: int = 24) -> tuple[bool, str]:
        """Park cursor only when it sits inside Stellaris's client edge-scroll band."""
        if self._closed:
            return (False, "executor_closed")
        hwnd, _pid = self._resolve_hwnd()
        if hwnd is None or _U32.IsIconic(wt.HWND(hwnd)):
            return (False, "target_window_unavailable")
        csize = get_client_rect_size(hwnd)
        origin = get_client_origin_screen(hwnd)
        cur = get_cursor_pos()
        if csize is None or origin is None or cur is None:
            return (False, "geometry_unavailable")
        cl_left, cl_top = origin
        cl_right, cl_bottom = cl_left + csize[0], cl_top + csize[1]
        if self.is_cursor_on_client_edge(cur[0], cur[1], cl_left, cl_top, cl_right, cl_bottom, margin_px=margin_px):
            return self.park_cursor(force=True)
        return (False, "not_on_edge")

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

    def click_client(self, x: int, y: int, *, repeat: int = 1, auto_park: bool = True) -> tuple[bool, str]:
        hwnd, pid = self._resolve_hwnd()
        if hwnd is None:
            return (False, "target_window_unavailable")
        expected_pid = pid if pid > 0 else None
        raw_vp = self._viewport_getter() if self._viewport_getter is not None else None
        src_vp = raw_vp if (raw_vp is not None and raw_vp[0] > 0 and raw_vp[1] > 0) else None
        cx, cy = int(x), int(y)
        clicks = max(1, min(15, int(repeat)))
        my_seq = self._bump_motion_seq()
        if not self._async_mode:
            if clicks > 1:
                ok, reason = send_single_left_click(
                    hwnd, cx, cy, expected_pid=expected_pid, source_viewport=src_vp, repeat=clicks
                )
            else:
                ok, reason = send_single_left_click(
                    hwnd, cx, cy, expected_pid=expected_pid, source_viewport=src_vp
                )
            if ok and auto_park and self._auto_park_enabled and self._motion_seq == my_seq:
                time.sleep(0.03)
                if self._park_cursor_locked(hwnd, expected_pid=expected_pid, avoid_pt=(cx, cy)):
                    self._cursor_dirty_from_hover = False
            elif ok:
                self._cursor_dirty_from_hover = True
            return (ok, reason)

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
                if ok and auto_park and self._auto_park_enabled and self._motion_seq == my_seq and not self._closed:
                    time.sleep(0.05)
                    if self._motion_seq == my_seq and self._park_cursor_locked(
                        hwnd, expected_pid=expected_pid, avoid_pt=(cx, cy)
                    ):
                        self._cursor_dirty_from_hover = False
                elif ok:
                    self._cursor_dirty_from_hover = True
                    if not self._closed:
                        time.sleep(0.05)
            self._emit_done(ok, reason)

        threading.Thread(target=_worker, daemon=True).start()
        return (True, "dispatched_async")

    def right_click_client(self, x: int, y: int, *, auto_park: bool = False) -> tuple[bool, str]:
        hwnd, pid = self._resolve_hwnd()
        if hwnd is None:
            return (False, "target_window_unavailable")
        expected_pid = pid if pid > 0 else None
        raw_vp = self._viewport_getter() if self._viewport_getter is not None else None
        src_vp = raw_vp if (raw_vp is not None and raw_vp[0] > 0 and raw_vp[1] > 0) else None
        cx, cy = int(x), int(y)
        my_seq = self._bump_motion_seq()
        if not self._async_mode:
            ok, reason = send_single_right_click(
                hwnd, cx, cy, expected_pid=expected_pid, source_viewport=src_vp
            )
            if ok and auto_park and self._auto_park_enabled and self._motion_seq == my_seq:
                time.sleep(0.03)
                if self._park_cursor_locked(hwnd, expected_pid=expected_pid, avoid_pt=(cx, cy)):
                    self._cursor_dirty_from_hover = False
            elif ok:
                self._cursor_dirty_from_hover = True
            return (ok, reason)

        def _worker() -> None:
            with self._lock:
                if self._closed:
                    return
                self._wait_modifiers_release()
                time.sleep(0.03)
                if self._closed:
                    return
                ok, reason = send_single_right_click(
                    hwnd, cx, cy, expected_pid=expected_pid, source_viewport=src_vp
                )
                if ok and auto_park and self._auto_park_enabled and self._motion_seq == my_seq and not self._closed:
                    time.sleep(0.05)
                    if self._motion_seq == my_seq and self._park_cursor_locked(
                        hwnd, expected_pid=expected_pid, avoid_pt=(cx, cy)
                    ):
                        self._cursor_dirty_from_hover = False
                elif ok:
                    self._cursor_dirty_from_hover = True
                    if not self._closed:
                        time.sleep(0.05)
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
        auto_park: bool = True,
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
        my_seq = self._bump_motion_seq()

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
                csize = get_client_rect_size(hwnd)
                if csize is not None and csize[0] > 0 and csize[1] > 0:
                    shx = int(round(hx * (csize[0] / float(src_vp[0]))))
                    shy = int(round(hy * (csize[1] / float(src_vp[1]))))
            origin = get_client_origin_screen(hwnd)
            if origin is None:
                return (False, "client_origin_unavailable")
            ox, oy = origin
            _U32.SetCursorPos(int(ox + shx), int(oy + shy))
            time.sleep(0.12)
            _U32.SetCursorPos(int(ox + shx + 6), int(oy + shy))
            time.sleep(wait_s)
            ok, reason = send_single_left_click(
                hwnd, cx, cy, expected_pid=expected_pid, source_viewport=src_vp
            )
            if ok and auto_park and self._auto_park_enabled and self._motion_seq == my_seq and not self._closed:
                time.sleep(0.03)
                if self._motion_seq == my_seq and self._park_cursor_locked(
                    hwnd, expected_pid=expected_pid, avoid_pt=(cx, cy)
                ):
                    self._cursor_dirty_from_hover = False
            elif ok:
                self._cursor_dirty_from_hover = True
            return (ok, reason)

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
        self._bump_motion_seq()
        if not self._async_mode:
            ok, reason = send_mouse_wheel(
                hwnd, cx, cy, delta, expected_pid=expected_pid, source_viewport=src_vp
            )
            if ok:
                self._cursor_dirty_from_hover = True
            return (ok, reason)

        def _worker() -> None:
            with self._lock:
                if self._closed:
                    return
                ok, reason = send_mouse_wheel(
                    hwnd, cx, cy, delta, expected_pid=expected_pid, source_viewport=src_vp
                )
                if ok:
                    self._cursor_dirty_from_hover = True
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
        self._bump_motion_seq()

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
            self._cursor_dirty_from_hover = True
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
        expected_pid = pid if pid > 0 else None
        vk_int = int(vk)

        def _do_send() -> tuple[bool, str]:
            if expected_pid is not None:
                proc_id = wt.DWORD()
                _U32.GetWindowThreadProcessId(hwnd, ctypes.byref(proc_id))
                if int(proc_id.value) != expected_pid:
                    return (False, "window_pid_mismatch")
            if not _focus_window_strict(hwnd):
                return (False, "target_window_not_foreground")
            scan = int(_U32.MapVirtualKeyW(vk_int, 0))
            down = _INPUT()
            down.type = INPUT_KEYBOARD
            down.union.ki = _KEYBDINPUT(vk_int, scan, 0, 0, 0)
            up = _INPUT()
            up.type = INPUT_KEYBOARD
            up.union.ki = _KEYBDINPUT(vk_int, scan, KEYEVENTF_KEYUP, 0, 0)
            sent_down = int(_U32.SendInput(1, ctypes.byref(down), ctypes.sizeof(_INPUT)))
            time.sleep(0.05)
            sent_up = int(_U32.SendInput(1, ctypes.byref(up), ctypes.sizeof(_INPUT)))
            time.sleep(0.06)
            if sent_down != 1 or sent_up != 1:
                return (False, f"send_key_incomplete:{sent_down}:{sent_up}")
            return (True, f"sent_vk(0x{vk_int:X},scan=0x{scan:X})")

        if not self._async_mode:
            return _do_send()

        def _worker() -> None:
            with self._lock:
                if self._closed:
                    return
                self._wait_modifiers_release(max_wait_s=0.45)
                if self._closed:
                    return
                ok, reason = _do_send()
            self._emit_done(ok, reason)

        threading.Thread(target=_worker, daemon=True).start()
        return (True, "dispatched_async")

    def send_escape(self) -> tuple[bool, str]:
        if self._nvda_key_sender is not None:
            if self._async_mode:
                self._wait_modifiers_release(max_wait_s=0.45)
                if self.are_modifiers_down():
                    return self.send_key_vk(VK_ESCAPE)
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
