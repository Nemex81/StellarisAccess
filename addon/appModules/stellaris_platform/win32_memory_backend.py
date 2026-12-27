"""Read-only Win32 process attachment and explicit click helper for Stellaris."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import time
from typing import Any, Protocol

__all__ = (
    "INPUT_KEYBOARD",
    "INPUT_MOUSE",
    "INVALID_HANDLE_VALUE",
    "KEYEVENTF_KEYUP",
    "LIST_MODULES_ALL",
    "MOUSEEVENTF_MOVE",
    "PROCESS_QUERY_INFORMATION",
    "PROCESS_VM_READ",
    "SM_CXVIRTUALSCREEN",
    "SM_CYVIRTUALSCREEN",
    "SM_XVIRTUALSCREEN",
    "SM_YVIRTUALSCREEN",
    "TH32CS_SNAPPROCESS",
    "WM_MOUSELEAVE",
    "WM_MOUSEMOVE",
    "MemoryReader",
    "Win32MemoryBackend",
    "_INPUT",
    "_KEYBDINPUT",
    "_MOUSEINPUT",
    "_send_mouse_input",
    "_to_virtual_abs",
    "find_process_hwnd",
    "find_stellaris_pid",
    "get_client_origin_screen",
    "get_client_rect_size",
    "get_cursor_pos",
    "get_window_rect",
    "is_valid_process_hwnd",
    "send_mouse_wheel",
    "send_single_left_click",
    "send_single_right_click",
)

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
TH32CS_SNAPPROCESS = 0x00000002
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
LIST_MODULES_ALL = 0x03
STILL_ACTIVE = 259
SM_CXSCREEN = 0
SM_CYSCREEN = 1
SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79
INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_VIRTUALDESK = 0x4000
MOUSEEVENTF_ABSOLUTE = 0x8000
KEYEVENTF_KEYUP = 0x0002
WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_RBUTTONDOWN = 0x0204
WM_RBUTTONUP = 0x0205
WM_MOUSELEAVE = 0x02A3
MK_LBUTTON = 0x0001
MK_RBUTTON = 0x0002
MIN_USER_ADDR = 0x10000
MAX_USER_ADDR = 0x7FFFFFFFFFFF
MAX_READ_SIZE = 32 * 1024 * 1024


class MemoryReader(Protocol):
    """Minimal read-only interface consumed by the pdx_oldgui decoder."""

    def read_bytes(self, address: int, size: int) -> bytes | None: ...

    def get_module_base(self) -> int: ...

    def get_process_id(self) -> int: ...

    def is_attached(self) -> bool: ...

    def close(self) -> None: ...


class _PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("cntUsage", wt.DWORD),
        ("th32ProcessID", wt.DWORD),
        ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
        ("th32ModuleID", wt.DWORD),
        ("cntThreads", wt.DWORD),
        ("th32ParentProcessID", wt.DWORD),
        ("pcPriClassBase", wt.LONG),
        ("dwFlags", wt.DWORD),
        ("szExeFile", wt.WCHAR * 260),
    ]


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wt.LONG),
        ("dy", wt.LONG),
        ("mouseData", wt.DWORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wt.WORD),
        ("wScan", wt.WORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wt.DWORD),
        ("wParamL", wt.WORD),
        ("wParamH", wt.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", _MOUSEINPUT),
        ("ki", _KEYBDINPUT),
        ("hi", _HARDWAREINPUT),
    ]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("union", _INPUT_UNION)]


def _setup_win32() -> tuple[Any, Any, Any]:
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    u32 = ctypes.WinDLL("user32", use_last_error=True)

    k32.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
    k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
    k32.Process32FirstW.argtypes = [wt.HANDLE, ctypes.POINTER(_PROCESSENTRY32W)]
    k32.Process32FirstW.restype = wt.BOOL
    k32.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(_PROCESSENTRY32W)]
    k32.Process32NextW.restype = wt.BOOL

    k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    k32.OpenProcess.restype = wt.HANDLE
    k32.CloseHandle.argtypes = [wt.HANDLE]
    k32.CloseHandle.restype = wt.BOOL
    k32.ReadProcessMemory.argtypes = [
        wt.HANDLE,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_size_t,
        ctypes.POINTER(ctypes.c_size_t),
    ]
    k32.ReadProcessMemory.restype = wt.BOOL
    k32.GetExitCodeProcess.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD)]
    k32.GetExitCodeProcess.restype = wt.BOOL
    k32.QueryFullProcessImageNameW.argtypes = [
        wt.HANDLE,
        wt.DWORD,
        wt.LPWSTR,
        ctypes.POINTER(wt.DWORD),
    ]
    k32.QueryFullProcessImageNameW.restype = wt.BOOL

    psapi.EnumProcessModulesEx.argtypes = [
        wt.HANDLE,
        ctypes.c_void_p,
        wt.DWORD,
        ctypes.POINTER(wt.DWORD),
        wt.DWORD,
    ]
    psapi.EnumProcessModulesEx.restype = wt.BOOL
    psapi.GetModuleBaseNameW.argtypes = [
        wt.HANDLE,
        ctypes.c_void_p,
        wt.LPWSTR,
        wt.DWORD,
    ]
    psapi.GetModuleBaseNameW.restype = wt.DWORD
    psapi.GetModuleFileNameExW.argtypes = [
        wt.HANDLE,
        ctypes.c_void_p,
        wt.LPWSTR,
        wt.DWORD,
    ]
    psapi.GetModuleFileNameExW.restype = wt.DWORD

    wnd_enum_proc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    u32.EnumWindows.argtypes = [wnd_enum_proc, wt.LPARAM]
    u32.EnumWindows.restype = wt.BOOL
    u32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
    u32.GetWindowThreadProcessId.restype = wt.DWORD
    u32.IsWindowVisible.argtypes = [wt.HWND]
    u32.IsWindowVisible.restype = wt.BOOL
    u32.IsWindow.argtypes = [wt.HWND]
    u32.IsWindow.restype = wt.BOOL
    u32.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
    u32.GetClientRect.restype = wt.BOOL
    u32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
    u32.GetWindowRect.restype = wt.BOOL
    u32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
    u32.GetCursorPos.restype = wt.BOOL
    u32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    u32.GetAsyncKeyState.restype = wt.SHORT
    u32.ClientToScreen.argtypes = [wt.HWND, ctypes.POINTER(wt.POINT)]
    u32.ClientToScreen.restype = wt.BOOL
    u32.SetForegroundWindow.argtypes = [wt.HWND]
    u32.SetForegroundWindow.restype = wt.BOOL
    u32.GetForegroundWindow.argtypes = []
    u32.GetForegroundWindow.restype = wt.HWND
    u32.BringWindowToTop.argtypes = [wt.HWND]
    u32.BringWindowToTop.restype = wt.BOOL
    u32.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
    u32.ShowWindow.restype = wt.BOOL
    u32.IsIconic.argtypes = [wt.HWND]
    u32.IsIconic.restype = wt.BOOL
    u32.AttachThreadInput.argtypes = [wt.DWORD, wt.DWORD, wt.BOOL]
    u32.AttachThreadInput.restype = wt.BOOL
    u32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
    u32.SetCursorPos.restype = wt.BOOL
    u32.GetSystemMetrics.argtypes = [ctypes.c_int]
    u32.GetSystemMetrics.restype = ctypes.c_int
    u32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    u32.PostMessageW.restype = wt.BOOL
    u32.SendInput.argtypes = [wt.UINT, ctypes.POINTER(_INPUT), ctypes.c_int]
    u32.SendInput.restype = wt.UINT
    k32.GetCurrentThreadId.argtypes = []
    k32.GetCurrentThreadId.restype = wt.DWORD

    return k32, psapi, u32


_K32, _PSAPI, _U32 = _setup_win32()


def find_stellaris_pid(process_name: str = "stellaris.exe") -> int:
    """Locate the running Stellaris PID via Toolhelp snapshot without subprocesses."""
    target = process_name.lower()
    snap = _K32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snap or snap == INVALID_HANDLE_VALUE:
        return 0
    try:
        entry = _PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(_PROCESSENTRY32W)
        if not _K32.Process32FirstW(snap, ctypes.byref(entry)):
            return 0
        while True:
            if entry.szExeFile.lower() == target:
                return int(entry.th32ProcessID)
            if not _K32.Process32NextW(snap, ctypes.byref(entry)):
                break
        return 0
    finally:
        _K32.CloseHandle(snap)


def find_process_hwnd(pid: int) -> int | None:
    """Find the largest visible top-level window belonging to the given PID."""
    if pid <= 0:
        return None
    found: list[tuple[int, int]] = []
    wnd_enum_proc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    def _callback(hwnd: int, _lparam: int) -> bool:
        proc_id = wt.DWORD()
        _U32.GetWindowThreadProcessId(hwnd, ctypes.byref(proc_id))
        if proc_id.value == pid and _U32.IsWindowVisible(hwnd):
            rect = wt.RECT()
            if _U32.GetClientRect(hwnd, ctypes.byref(rect)):
                area = max(0, int(rect.right)) * max(0, int(rect.bottom))
                if area >= 40000:
                    found.append((area, int(hwnd)))
        return True

    _U32.EnumWindows(wnd_enum_proc(_callback), 0)
    if not found:
        return None
    found.sort(reverse=True)
    return found[0][1]


def get_client_rect_size(hwnd: int) -> tuple[int, int] | None:
    """Return (width, height) of a window's client area."""
    if not hwnd or not _U32.IsWindow(hwnd):
        return None
    rect = wt.RECT()
    if not _U32.GetClientRect(hwnd, ctypes.byref(rect)):
        return None
    width = int(rect.right) - int(rect.left)
    height = int(rect.bottom) - int(rect.top)
    if width <= 0 or height <= 0:
        return None
    return (width, height)


def get_client_origin_screen(hwnd: int) -> tuple[int, int] | None:
    """Return screen-space coordinates for client point (0, 0)."""
    if not hwnd or not _U32.IsWindow(hwnd):
        return None
    point = wt.POINT(0, 0)
    if not _U32.ClientToScreen(hwnd, ctypes.byref(point)):
        return None
    return (int(point.x), int(point.y))


def get_window_rect(hwnd: int) -> tuple[int, int, int, int] | None:
    """Return (left, top, right, bottom) of a window in screen coordinates."""
    if not hwnd or not _U32.IsWindow(hwnd):
        return None
    rect = wt.RECT()
    if not _U32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None
    return (int(rect.left), int(rect.top), int(rect.right), int(rect.bottom))


def get_cursor_pos() -> tuple[int, int] | None:
    """Return current screen-space mouse cursor position (x, y)."""
    pt = wt.POINT()
    if not _U32.GetCursorPos(ctypes.byref(pt)):
        return None
    return (int(pt.x), int(pt.y))


def _focus_window_strict(hwnd: int) -> bool:
    """Bring target HWND to foreground only when needed and verify ownership."""
    cur_fg = _U32.GetForegroundWindow()
    if cur_fg == hwnd and not _U32.IsIconic(hwnd):
        return True

    if _U32.IsIconic(hwnd):
        _U32.ShowWindow(hwnd, 9)  # SW_RESTORE
    else:
        _U32.ShowWindow(hwnd, 5)  # SW_SHOW

    cur_fg = _U32.GetForegroundWindow()
    if cur_fg == hwnd:
        return True

    cur_tid = _K32.GetCurrentThreadId()
    fg_tid = _U32.GetWindowThreadProcessId(cur_fg, None) if cur_fg else 0
    attached = False
    if fg_tid and fg_tid != cur_tid:
        attached = bool(_U32.AttachThreadInput(fg_tid, cur_tid, True))
    try:
        _U32.BringWindowToTop(hwnd)
        _U32.SetForegroundWindow(hwnd)
    finally:
        if attached:
            _U32.AttachThreadInput(fg_tid, cur_tid, False)
    time.sleep(0.15)
    return _U32.GetForegroundWindow() == hwnd


def is_valid_process_hwnd(hwnd: int, expected_pid: int | None = None) -> bool:
    """Return True if hwnd is a visible window with game-sized client area matching PID."""
    if not hwnd or not _U32.IsWindow(hwnd) or not _U32.IsWindowVisible(hwnd):
        return False
    if expected_pid is not None and expected_pid > 0:
        proc_id = wt.DWORD()
        _U32.GetWindowThreadProcessId(hwnd, ctypes.byref(proc_id))
        if int(proc_id.value) != int(expected_pid):
            return False
    size = get_client_rect_size(hwnd)
    if size is None:
        return False
    return (size[0] * size[1]) >= 40000


def _to_virtual_abs(screen_x: int, screen_y: int) -> tuple[int, int, int]:
    vx = int(_U32.GetSystemMetrics(SM_XVIRTUALSCREEN))
    vy = int(_U32.GetSystemMetrics(SM_YVIRTUALSCREEN))
    vw = int(_U32.GetSystemMetrics(SM_CXVIRTUALSCREEN))
    vh = int(_U32.GetSystemMetrics(SM_CYVIRTUALSCREEN))
    if vw > 1 and vh > 1:
        ax = int((screen_x - vx) * 65535 / max(1, vw - 1))
        ay = int((screen_y - vy) * 65535 / max(1, vh - 1))
        return (ax, ay, MOUSEEVENTF_VIRTUALDESK | MOUSEEVENTF_ABSOLUTE)
    sw = max(2, int(_U32.GetSystemMetrics(SM_CXSCREEN)))
    sh = max(2, int(_U32.GetSystemMetrics(SM_CYSCREEN)))
    return (int(screen_x * 65535 / (sw - 1)), int(screen_y * 65535 / (sh - 1)), MOUSEEVENTF_ABSOLUTE)


def _send_mouse_input(ax: int, ay: int, abs_flag: int, flags: int) -> int:
    ev = _INPUT()
    ev.type = INPUT_MOUSE
    ev.union.mi = _MOUSEINPUT(ax, ay, 0, abs_flag | flags, 0, 0)
    return int(_U32.SendInput(1, ctypes.byref(ev), ctypes.sizeof(_INPUT)))


def send_single_left_click(
    hwnd: int,
    client_x: int,
    client_y: int,
    expected_pid: int | None = None,
    *,
    source_viewport: tuple[int, int] | None = None,
    repeat: int = 1,
    hover_delay_s: float = 0.045,
    hold_delay_s: float = 0.055,
    post_delay_s: float = 0.060,
) -> tuple[bool, str]:
    """Send 1..15 Clausewitz-safe foreground left-clicks, scaling for Per-Monitor DPI."""
    if not hwnd or not _U32.IsWindow(hwnd) or not _U32.IsWindowVisible(hwnd):
        return (False, "target_window_unavailable")

    if expected_pid is not None and expected_pid > 0:
        proc_id = wt.DWORD()
        _U32.GetWindowThreadProcessId(hwnd, ctypes.byref(proc_id))
        if int(proc_id.value) != int(expected_pid):
            return (False, "window_pid_mismatch")

    size = get_client_rect_size(hwnd)
    if size is None:
        return (False, "client_rect_unavailable")
    client_w, client_h = size

    if source_viewport is not None and source_viewport[0] > 0 and source_viewport[1] > 0:
        src_w, src_h = int(source_viewport[0]), int(source_viewport[1])
        if not (0 <= client_x < src_w and 0 <= client_y < src_h):
            return (
                False,
                f"client_point_out_of_bounds: ({client_x},{client_y}) outside ({src_w},{src_h})",
            )
        phys_x = max(0, min(client_w - 1, int(round(client_x * (client_w / float(src_w))))))
        phys_y = max(0, min(client_h - 1, int(round(client_y * (client_h / float(src_h))))))
    else:
        if not (0 <= client_x < client_w and 0 <= client_y < client_h):
            return (
                False,
                f"client_point_out_of_bounds: ({client_x},{client_y}) outside ({client_w},{client_h})",
            )
        phys_x, phys_y = int(client_x), int(client_y)

    if not _focus_window_strict(hwnd):
        return (False, "target_window_not_foreground")

    origin = get_client_origin_screen(hwnd)
    if origin is None:
        return (False, "client_origin_unavailable")
    screen_x = origin[0] + phys_x
    screen_y = origin[1] + phys_y

    if not _U32.SetCursorPos(screen_x, screen_y):
        return (False, "set_cursor_pos_failed")

    clicks = max(1, min(15, int(repeat)))
    ax, ay, abs_flag = _to_virtual_abs(screen_x, screen_y)
    _send_mouse_input(ax, ay, abs_flag, MOUSEEVENTF_MOVE)
    if hover_delay_s > 0:
        time.sleep(hover_delay_s)

    lparam = ((phys_y & 0xFFFF) << 16) | (phys_x & 0xFFFF)
    method = "sendinput"
    for idx in range(clicks):
        sent_down = _send_mouse_input(ax, ay, abs_flag, MOUSEEVENTF_LEFTDOWN)
        if hold_delay_s > 0:
            time.sleep(hold_delay_s)
        sent_up = _send_mouse_input(ax, ay, abs_flag, MOUSEEVENTF_LEFTUP)

        if sent_down == 1 and sent_up == 1:
            method = "sendinput"
        elif sent_down == 0 and sent_up == 0:
            _U32.PostMessageW(hwnd, WM_MOUSEMOVE, 0, lparam)
            ok_down = bool(_U32.PostMessageW(hwnd, WM_LBUTTONDOWN, MK_LBUTTON, lparam))
            if hold_delay_s > 0:
                time.sleep(hold_delay_s)
            ok_up = bool(_U32.PostMessageW(hwnd, WM_LBUTTONUP, 0, lparam))
            if not (ok_down and ok_up):
                return (False, f"postmessage_incomplete:{int(ok_down)}:{int(ok_up)}")
            method = "postmessage"
        else:
            if sent_down == 1 and sent_up == 0:
                _U32.PostMessageW(hwnd, WM_LBUTTONUP, 0, lparam)
            return (False, f"send_input_incomplete:{sent_down}:{sent_up}")

        if idx + 1 < clicks:
            time.sleep(0.025)

    if post_delay_s > 0:
        time.sleep(post_delay_s)
    return (True, f"clicked_vp({client_x},{client_y})_client({phys_x},{phys_y})_screen({screen_x},{screen_y})_via={method}")


def send_single_right_click(
    hwnd: int,
    client_x: int,
    client_y: int,
    expected_pid: int | None = None,
    *,
    source_viewport: tuple[int, int] | None = None,
    hover_delay_s: float = 0.080,
    hold_delay_s: float = 0.065,
    post_delay_s: float = 0.080,
) -> tuple[bool, str]:
    """Send a Clausewitz-safe foreground right-click scaled for Per-Monitor DPI."""
    if not hwnd or not _U32.IsWindow(hwnd) or not _U32.IsWindowVisible(hwnd):
        return (False, "target_window_unavailable")

    if expected_pid is not None and expected_pid > 0:
        proc_id = wt.DWORD()
        _U32.GetWindowThreadProcessId(hwnd, ctypes.byref(proc_id))
        if int(proc_id.value) != int(expected_pid):
            return (False, "window_pid_mismatch")

    size = get_client_rect_size(hwnd)
    if size is None:
        return (False, "client_rect_unavailable")
    client_w, client_h = size

    if source_viewport is not None and source_viewport[0] > 0 and source_viewport[1] > 0:
        src_w, src_h = int(source_viewport[0]), int(source_viewport[1])
        if not (0 <= client_x < src_w and 0 <= client_y < src_h):
            return (
                False,
                f"client_point_out_of_bounds: ({client_x},{client_y}) outside ({src_w},{src_h})",
            )
        phys_x = max(0, min(client_w - 1, int(round(client_x * (client_w / float(src_w))))))
        phys_y = max(0, min(client_h - 1, int(round(client_y * (client_h / float(src_h))))))
    else:
        if not (0 <= client_x < client_w and 0 <= client_y < client_h):
            return (
                False,
                f"client_point_out_of_bounds: ({client_x},{client_y}) outside ({client_w},{client_h})",
            )
        phys_x, phys_y = int(client_x), int(client_y)

    if not _focus_window_strict(hwnd):
        return (False, "target_window_not_foreground")

    origin = get_client_origin_screen(hwnd)
    if origin is None:
        return (False, "client_origin_unavailable")
    screen_x = origin[0] + phys_x
    screen_y = origin[1] + phys_y

    if not _U32.SetCursorPos(screen_x, screen_y):
        return (False, "set_cursor_pos_failed")

    ax, ay, abs_flag = _to_virtual_abs(screen_x, screen_y)
    _send_mouse_input(ax, ay, abs_flag, MOUSEEVENTF_MOVE)
    lparam = ((phys_y & 0xFFFF) << 16) | (phys_x & 0xFFFF)
    _U32.PostMessageW(hwnd, WM_MOUSEMOVE, 0, lparam)
    if hover_delay_s > 0:
        time.sleep(hover_delay_s)

    sent_down = _send_mouse_input(ax, ay, abs_flag, MOUSEEVENTF_RIGHTDOWN)
    if hold_delay_s > 0:
        time.sleep(hold_delay_s)
    sent_up = _send_mouse_input(ax, ay, abs_flag, MOUSEEVENTF_RIGHTUP)

    if sent_down == 1 and sent_up == 1:
        method = "sendinput"
    elif sent_down == 0 and sent_up == 0:
        ok_down = bool(_U32.PostMessageW(hwnd, WM_RBUTTONDOWN, MK_RBUTTON, lparam))
        if hold_delay_s > 0:
            time.sleep(hold_delay_s)
        ok_up = bool(_U32.PostMessageW(hwnd, WM_RBUTTONUP, 0, lparam))
        if not (ok_down and ok_up):
            return (False, f"postmessage_rclick_incomplete:{int(ok_down)}:{int(ok_up)}")
        method = "postmessage"
    else:
        if sent_down == 1 and sent_up == 0:
            _U32.PostMessageW(hwnd, WM_RBUTTONUP, 0, lparam)
        return (False, f"send_input_rclick_incomplete:{sent_down}:{sent_up}")

    if post_delay_s > 0:
        time.sleep(post_delay_s)
    return (True, f"rclicked_vp({client_x},{client_y})_client({phys_x},{phys_y})_screen({screen_x},{screen_y})_via={method}")


def send_mouse_wheel(
    hwnd: int,
    client_x: int,
    client_y: int,
    delta_notches: int,
    *,
    expected_pid: int | None = None,
    source_viewport: tuple[int, int] | None = None,
    post_delay_s: float = 0.12,
) -> tuple[bool, str]:
    """Send a foreground-gated mouse wheel scroll at the given client coordinates."""
    if not hwnd or not _U32.IsWindow(hwnd):
        return (False, "invalid_window")
    if expected_pid is not None and expected_pid > 0:
        proc_id = wt.DWORD()
        _U32.GetWindowThreadProcessId(hwnd, ctypes.byref(proc_id))
        if int(proc_id.value) != int(expected_pid):
            return (False, "window_pid_mismatch")
    if not _focus_window_strict(hwnd):
        return (False, "target_window_not_foreground")
    rect_size = get_client_rect_size(hwnd)
    if rect_size is None:
        return (False, "client_rect_unavailable")
    cw, ch = rect_size
    phys_x, phys_y = int(client_x), int(client_y)
    if source_viewport is not None and source_viewport[0] > 0 and source_viewport[1] > 0:
        phys_x = int(round(client_x * (cw / float(source_viewport[0]))))
        phys_y = int(round(client_y * (ch / float(source_viewport[1]))))
    phys_x = max(0, min(cw - 1, phys_x))
    phys_y = max(0, min(ch - 1, phys_y))
    origin = get_client_origin_screen(hwnd)
    if origin is None:
        return (False, "client_to_screen_failed")
    sx, sy = origin[0] + phys_x, origin[1] + phys_y
    if not _U32.SetCursorPos(sx, sy):
        return (False, "set_cursor_pos_failed")
    time.sleep(0.03)
    notches = max(-10, min(10, int(delta_notches)))
    wheel_delta = notches * 120
    inp = _INPUT()
    inp.type = INPUT_MOUSE
    inp.union.mi = _MOUSEINPUT(0, 0, wheel_delta & 0xFFFFFFFF, MOUSEEVENTF_WHEEL, 0, 0)
    sent = int(_U32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT)))
    if sent != 1:
        return (False, f"send_wheel_incomplete:{sent}")
    if post_delay_s > 0:
        time.sleep(post_delay_s)
    return (True, f"wheel({notches})_vp({client_x},{client_y})")


class Win32MemoryBackend:
    """Strictly read-only Win32 memory reader with explicit handle lifecycle."""

    def __init__(self, process_name: str = "stellaris.exe", pid: int = 0) -> None:
        self._process_name = process_name
        self._fixed_pid = int(pid) if pid > 0 else 0
        self._pid: int = 0
        self._hproc: int = 0
        self._exe_base: int = 0
        self._exe_path: str = ""
        self._rpm_count: int = 0

    @property
    def rpm_count(self) -> int:
        return self._rpm_count

    @property
    def exe_path(self) -> str:
        return self._exe_path

    def get_exe_path(self) -> str:
        """Return the resolved executable path of the attached Stellaris process."""
        if not self._exe_path and self._hproc:
            q_buf = ctypes.create_unicode_buffer(520)
            q_len = wt.DWORD(520)
            if _K32.QueryFullProcessImageNameW(self._hproc, 0, q_buf, ctypes.byref(q_len)):
                self._exe_path = q_buf.value
        return self._exe_path

    def get_process_id(self) -> int:
        return self._pid

    def get_module_base(self) -> int:
        return self._exe_base

    def is_attached(self) -> bool:
        return self.ensure_attached()

    def ensure_attached(self) -> bool:
        target_pid = self._fixed_pid or find_stellaris_pid(self._process_name)
        if target_pid <= 0:
            self.close()
            return False

        if self._hproc and self._pid == target_pid:
            code = wt.DWORD()
            if (
                _K32.GetExitCodeProcess(self._hproc, ctypes.byref(code))
                and code.value == STILL_ACTIVE
            ):
                return True
            self.close()

        self.close()
        hproc = _K32.OpenProcess(
            PROCESS_QUERY_INFORMATION | PROCESS_VM_READ,
            False,
            target_pid,
        )
        if not hproc or hproc == INVALID_HANDLE_VALUE:
            return False

        hmods = (ctypes.c_void_p * 1024)()
        needed = wt.DWORD()
        if not _PSAPI.EnumProcessModulesEx(
            hproc,
            hmods,
            ctypes.sizeof(hmods),
            ctypes.byref(needed),
            LIST_MODULES_ALL,
        ):
            _K32.CloseHandle(hproc)
            return False

        count = min(1024, int(needed.value) // ctypes.sizeof(ctypes.c_void_p))
        exe_base = 0
        exe_path = ""
        target_lower = self._process_name.lower()
        for index in range(count):
            mod = hmods[index]
            if not mod:
                continue
            name_buf = ctypes.create_unicode_buffer(260)
            if _PSAPI.GetModuleBaseNameW(hproc, mod, name_buf, 260):
                if name_buf.value.lower() == target_lower:
                    exe_base = int(mod)
                    path_buf = ctypes.create_unicode_buffer(520)
                    if _PSAPI.GetModuleFileNameExW(hproc, mod, path_buf, 520):
                        exe_path = path_buf.value
                    else:
                        q_buf = ctypes.create_unicode_buffer(520)
                        q_len = wt.DWORD(520)
                        if _K32.QueryFullProcessImageNameW(
                            hproc, 0, q_buf, ctypes.byref(q_len)
                        ):
                            exe_path = q_buf.value
                    break

        if exe_base <= 0:
            _K32.CloseHandle(hproc)
            return False

        self._pid = target_pid
        self._hproc = int(hproc)
        self._exe_base = exe_base
        self._exe_path = exe_path
        return True

    def read_bytes(self, address: int, size: int) -> bytes | None:
        if (
            not self._hproc
            or address < MIN_USER_ADDR
            or size <= 0
            or size > MAX_READ_SIZE
            or address + size - 1 > MAX_USER_ADDR
        ):
            return None
        self._rpm_count += 1
        buf = ctypes.create_string_buffer(size)
        nread = ctypes.c_size_t()
        ok = _K32.ReadProcessMemory(
            self._hproc,
            ctypes.c_void_p(address),
            buf,
            size,
            ctypes.byref(nread),
        )
        if not ok or nread.value != size:
            return None
        return buf.raw

    def close(self) -> None:
        if self._hproc:
            try:
                _K32.CloseHandle(self._hproc)
            except Exception:
                pass
        self._hproc = 0
        self._pid = 0
        self._exe_base = 0
        self._exe_path = ""
