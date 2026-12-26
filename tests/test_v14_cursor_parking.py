"""v1.4.0 tests: scalable safe cursor parking, edge-scroll guard, auto-park hooks, and router hygiene."""

from __future__ import annotations

import ast
import pathlib
import re
import sys
import threading
import time
import unittest
from unittest import mock

_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
_APPMODULES = _REPO_ROOT / "addon" / "appModules"
if str(_APPMODULES) not in sys.path:
    sys.path.insert(0, str(_APPMODULES))

from stellaris_core.controller import AccessibilityController
from stellaris_core.help_catalog import format_global_help_text
from stellaris_core.models import (
    GuiRect,
    ProbeSnapshot,
    ProviderStatus,
    RawWidgetNode,
    ScreenPoint,
    WidgetKind,
    WindowSnapshot,
)
from stellaris_core.speech_pipeline import SpeechPipeline
from stellaris_platform import action_executor as ae_mod
from stellaris_platform.action_executor import Win32ActionExecutor


class _Sink:
    def __init__(self) -> None:
        self.spoken: list[str] = []
        self.tones: list[tuple[float, int, int]] = []

    def speak(self, text: str, interrupt: bool = False) -> None:
        self.spoken.append(text)

    def cancel(self) -> None:
        pass

    def tone(self, hz: float, duration_ms: int, volume: int = 24) -> None:
        self.tones.append((hz, duration_ms, volume))


class _ParkingExec:
    def __init__(self, *, park_ok: bool = True, edge_ok: bool = False) -> None:
        self.parks: list[tuple[bool, tuple[int, int] | None]] = []
        self.edge_calls = 0
        self.hovers: list[tuple[int, int]] = []
        self.park_ok = park_ok
        self.edge_ok = edge_ok

    def park_cursor(
        self,
        *,
        force: bool = True,
        avoid_pt: tuple[int, int] | None = None,
    ) -> tuple[bool, str]:
        self.parks.append((force, avoid_pt))
        return (self.park_ok, "parked" if self.park_ok else "target_window_unavailable")

    def park_if_on_edge(self, margin_px: int = 24) -> tuple[bool, str]:
        self.edge_calls += 1
        return (self.edge_ok, "parked" if self.edge_ok else "not_on_edge")

    def hover_client(self, x: int, y: int, *, wait_s: float = 0.45, on_ready=None) -> tuple[bool, str]:
        self.hovers.append((x, y))
        if on_ready is not None:
            on_ready(True, "ok")
        return (True, "ok")

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        return (True, "ok")

    def send_escape(self) -> tuple[bool, str]:
        return (True, "ok")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        return (True, "ok")


class _SwitchProvider:
    def __init__(self, snaps: list[ProbeSnapshot], tooltip: str = "") -> None:
        self.snaps = list(snaps)
        self.idx = 0
        self.tooltip = tooltip

    def read_snapshot(self) -> ProbeSnapshot:
        snap = self.snaps[min(self.idx, len(self.snaps) - 1)]
        self.idx += 1
        return snap

    def read_active_tooltip(self) -> str:
        return self.tooltip


def _make_snap(win_name: str, label: str = "Voce") -> ProbeSnapshot:
    btn = RawWidgetNode(
        address=0x6000,
        name="btn_test",
        kind=WidgetKind.BUTTON,
        text=label,
        visible=True,
        enabled=True,
        transparent=False,
        checked=None,
        focused=False,
        covered=False,
        z_index=10,
        rect=GuiRect(150.0, 10.0, 50.0, 24.0, ScreenPoint(164, 16)),
        container_path=f"{win_name}/btn_test",
    )
    win = WindowSnapshot(win_name, f"interface/{win_name}.gui", 0x1000, win_name, True, True, True, 10, (btn,))
    return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 100, "4.6.2", win_name, 0, None, (win,), 1.0)


class TestCursorParkingGeometry(unittest.TestCase):
    def test_inclient_park_point_avoids_edges_sidebar_and_bars(self) -> None:
        px, py = Win32ActionExecutor.compute_inclient_park_point(None, 1280, 720)
        self.assertGreaterEqual(px, 72)
        self.assertLessEqual(px, 1280 - 32)
        self.assertGreaterEqual(py, 64)
        self.assertLessEqual(py, 720 - 36)
        self.assertEqual((px, py), (282, 648))

    def test_inclient_park_point_shifts_when_avoiding_near_point(self) -> None:
        px, py = Win32ActionExecutor.compute_inclient_park_point((282, 648), 1280, 720)
        self.assertEqual((px, py), (922, 648))

    def test_is_cursor_on_client_edge(self) -> None:
        # Inside all four edge-scroll bands
        self.assertTrue(Win32ActionExecutor.is_cursor_on_client_edge(10, 300, 0, 0, 1280, 720, 24))
        self.assertTrue(Win32ActionExecutor.is_cursor_on_client_edge(1270, 300, 0, 0, 1280, 720, 24))
        self.assertTrue(Win32ActionExecutor.is_cursor_on_client_edge(640, 20, 0, 0, 1280, 720, 24))
        self.assertTrue(Win32ActionExecutor.is_cursor_on_client_edge(640, 700, 0, 0, 1280, 720, 24))
        # Safe interior
        self.assertFalse(Win32ActionExecutor.is_cursor_on_client_edge(300, 300, 0, 0, 1280, 720, 24))
        # Outside window bounds
        self.assertFalse(Win32ActionExecutor.is_cursor_on_client_edge(-5, 300, 0, 0, 1280, 720, 24))
        self.assertFalse(Win32ActionExecutor.is_cursor_on_client_edge(1300, 300, 0, 0, 1280, 720, 24))
        # Degenerate rect
        self.assertFalse(Win32ActionExecutor.is_cursor_on_client_edge(10, 10, 100, 100, 100, 200, 24))

    def test_offscreen_park_prefers_titlebar_then_multimonitor_then_none(self) -> None:
        # Titlebar available
        with mock.patch.object(ae_mod._U32, "IsWindow", return_value=True), \
             mock.patch.object(ae_mod._U32, "IsIconic", return_value=False), \
             mock.patch.object(ae_mod, "get_window_rect", return_value=(100, 50, 1380, 800)), \
             mock.patch.object(ae_mod, "get_client_rect_size", return_value=(1280, 720)), \
             mock.patch.object(ae_mod, "get_client_origin_screen", return_value=(100, 80)):
            self.assertEqual(Win32ActionExecutor.compute_offscreen_park_screen_point(42), (740, 65))

        # No titlebar, secondary monitor to the left
        def _metrics_left(idx: int) -> int:
            return {
                ae_mod.SM_XVIRTUALSCREEN: -1920,
                ae_mod.SM_YVIRTUALSCREEN: 0,
                ae_mod.SM_CXVIRTUALSCREEN: 3200,
                ae_mod.SM_CYVIRTUALSCREEN: 1080,
            }[idx]

        with mock.patch.object(ae_mod._U32, "IsWindow", return_value=True), \
             mock.patch.object(ae_mod._U32, "IsIconic", return_value=False), \
             mock.patch.object(ae_mod, "get_window_rect", return_value=(0, 0, 1280, 720)), \
             mock.patch.object(ae_mod, "get_client_rect_size", return_value=(1280, 720)), \
             mock.patch.object(ae_mod, "get_client_origin_screen", return_value=(0, 0)), \
             mock.patch.object(ae_mod._U32, "GetSystemMetrics", side_effect=_metrics_left):
            self.assertEqual(Win32ActionExecutor.compute_offscreen_park_screen_point(42), (-16, 360))

        # No titlebar, secondary monitor to the right
        def _metrics_right(idx: int) -> int:
            return {
                ae_mod.SM_XVIRTUALSCREEN: 0,
                ae_mod.SM_YVIRTUALSCREEN: 0,
                ae_mod.SM_CXVIRTUALSCREEN: 3200,
                ae_mod.SM_CYVIRTUALSCREEN: 1080,
            }[idx]

        with mock.patch.object(ae_mod._U32, "IsWindow", return_value=True), \
             mock.patch.object(ae_mod._U32, "IsIconic", return_value=False), \
             mock.patch.object(ae_mod, "get_window_rect", return_value=(0, 0, 1280, 720)), \
             mock.patch.object(ae_mod, "get_client_rect_size", return_value=(1280, 720)), \
             mock.patch.object(ae_mod, "get_client_origin_screen", return_value=(0, 0)), \
             mock.patch.object(ae_mod._U32, "GetSystemMetrics", side_effect=_metrics_right):
            self.assertEqual(Win32ActionExecutor.compute_offscreen_park_screen_point(42), (1296, 360))

        # Borderless single monitor -> None (fallback to Level 2)
        def _metrics_single(idx: int) -> int:
            return {
                ae_mod.SM_XVIRTUALSCREEN: 0,
                ae_mod.SM_YVIRTUALSCREEN: 0,
                ae_mod.SM_CXVIRTUALSCREEN: 1280,
                ae_mod.SM_CYVIRTUALSCREEN: 720,
            }[idx]

        with mock.patch.object(ae_mod._U32, "IsWindow", return_value=True), \
             mock.patch.object(ae_mod._U32, "IsIconic", return_value=False), \
             mock.patch.object(ae_mod, "get_window_rect", return_value=(0, 0, 1280, 720)), \
             mock.patch.object(ae_mod, "get_client_rect_size", return_value=(1280, 720)), \
             mock.patch.object(ae_mod, "get_client_origin_screen", return_value=(0, 0)), \
             mock.patch.object(ae_mod._U32, "GetSystemMetrics", side_effect=_metrics_single):
            self.assertIsNone(Win32ActionExecutor.compute_offscreen_park_screen_point(42))

        # Iconic window -> None
        with mock.patch.object(ae_mod._U32, "IsWindow", return_value=True), \
             mock.patch.object(ae_mod._U32, "IsIconic", return_value=True):
            self.assertIsNone(Win32ActionExecutor.compute_offscreen_park_screen_point(42))


class TestExecutorParkingBehavior(unittest.TestCase):
    def _build_executor(self, *, async_mode: bool = False) -> Win32ActionExecutor:
        return Win32ActionExecutor(
            pid_getter=lambda: 1234,
            hwnd_getter=lambda: 99,
            viewport_getter=lambda: (1280, 720),
            async_mode=async_mode,
        )

    def test_force_false_skips_when_not_dirty(self) -> None:
        ex = self._build_executor(async_mode=False)
        self.assertEqual(ex.park_cursor(force=False), (False, "not_dirty"))

    def test_click_client_auto_parks_by_default_and_right_click_does_not(self) -> None:
        ex = self._build_executor(async_mode=False)
        with mock.patch.object(ae_mod, "is_valid_process_hwnd", return_value=True), \
             mock.patch.object(ae_mod, "send_single_left_click", return_value=(True, "ok")), \
             mock.patch.object(ae_mod, "send_single_right_click", return_value=(True, "ok")), \
             mock.patch.object(ex, "_park_cursor_locked", return_value=True) as mock_park, \
             mock.patch.object(ae_mod.time, "sleep"):
            ok_l, _ = ex.click_client(200, 300)
            self.assertTrue(ok_l)
            mock_park.assert_called_once_with(99, expected_pid=1234, avoid_pt=(200, 300))
            self.assertFalse(ex._cursor_dirty_from_hover)

            mock_park.reset_mock()
            ok_r, _ = ex.right_click_client(200, 300)
            self.assertTrue(ok_r)
            mock_park.assert_not_called()
            self.assertTrue(ex._cursor_dirty_from_hover)

            # Explicit force=False now parks because right click dirtied cursor
            ok_p, reason_p = ex.park_cursor(force=False)
            self.assertTrue(ok_p)
            self.assertEqual(reason_p, "parked")
            mock_park.assert_called_once()
            self.assertFalse(ex._cursor_dirty_from_hover)

    def test_hover_and_click_auto_parks_after_click(self) -> None:
        ex = self._build_executor(async_mode=False)

        def _fake_pid(_hwnd, out_pid) -> int:
            out_pid._obj.value = 1234
            return 1

        with mock.patch.object(ae_mod, "is_valid_process_hwnd", return_value=True), \
             mock.patch.object(ae_mod, "_focus_window_strict", return_value=True), \
             mock.patch.object(ae_mod, "get_client_rect_size", return_value=(1280, 720)), \
             mock.patch.object(ae_mod, "get_client_origin_screen", return_value=(0, 0)), \
             mock.patch.object(ae_mod._U32, "GetWindowThreadProcessId", side_effect=_fake_pid), \
             mock.patch.object(ae_mod._U32, "SetCursorPos", return_value=True), \
             mock.patch.object(ae_mod, "send_single_left_click", return_value=(True, "ok")), \
             mock.patch.object(ex, "_park_cursor_locked", return_value=True) as mock_park, \
             mock.patch.object(ae_mod.time, "sleep"):
            ok, _ = ex.hover_and_click_client(10, 200, 120, 220)
            self.assertTrue(ok)
            mock_park.assert_called_once_with(99, expected_pid=1234, avoid_pt=(120, 220))

    def test_async_motion_seq_prevents_stale_park(self) -> None:
        ex = self._build_executor(async_mode=True)
        park_calls: list[int] = []
        entered = threading.Event()
        release = threading.Event()

        def _slow_park(hwnd, *, expected_pid=None, avoid_pt=None) -> bool:
            entered.set()
            release.wait(timeout=1.0)
            park_calls.append(hwnd)
            return True

        with mock.patch.object(ae_mod, "is_valid_process_hwnd", return_value=True), \
             mock.patch.object(ex, "_park_cursor_locked", side_effect=_slow_park):
            # Acquire lock so worker1 queues up behind it
            ex._lock.acquire()
            try:
                self.assertEqual(ex.park_cursor(force=True)[1], "dispatched_async")
                # Bump sequence simulating a newer click/hover before worker1 runs
                ex._bump_motion_seq()
            finally:
                ex._lock.release()
            time.sleep(0.08)
            release.set()
            self.assertEqual(park_calls, [])
            self.assertFalse(entered.is_set())


class TestControllerAndRouterParking(unittest.TestCase):
    def test_controller_park_cursor_speaks_feedback_and_records_telemetry(self) -> None:
        sink = _Sink()
        ex = _ParkingExec(park_ok=True)
        prov = _SwitchProvider([_make_snap("maingui", "Minerali")])
        ctrl = AccessibilityController(provider=prov, executor=ex, speech=SpeechPipeline(sink=sink))
        ctrl.poll_once()
        self.assertTrue(ctrl.park_cursor())
        self.assertEqual(ex.parks[-1], (True, None))
        self.assertIn("Cursore spostato fuori area", sink.spoken[-1])

        ex_fail = _ParkingExec(park_ok=False)
        ctrl_fail = AccessibilityController(provider=prov, executor=ex_fail, speech=SpeechPipeline(sink=sink))
        self.assertFalse(ctrl_fail.park_cursor())
        self.assertIn("Spostamento cursore non disponibile", sink.spoken[-1])

    def test_read_current_tooltip_parks_after_read_even_when_empty(self) -> None:
        for tt in ("Minerali Quantità: 200/15000", ""):
            sink = _Sink()
            ex = _ParkingExec(park_ok=True)
            btn = RawWidgetNode(
                address=0x6000,
                name="alert_0",
                kind=WidgetKind.BUTTON,
                text="Ricerca Fisica",
                visible=True,
                enabled=True,
                transparent=False,
                checked=None,
                focused=False,
                covered=False,
                z_index=10,
                rect=GuiRect(150.0, 10.0, 50.0, 24.0, ScreenPoint(164, 16)),
                container_path="maingui/alerts/alert_0",
            )
            win = WindowSnapshot("maingui", "interface/main.gui", 0x1000, "maingui", True, True, True, 10, (btn,))
            snap = ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 100, "4.6.2", "maingui", 0, None, (win,), 1.0)
            prov = _SwitchProvider([snap], tooltip=tt)
            ctrl = AccessibilityController(provider=prov, executor=ex, speech=SpeechPipeline(sink=sink))
            ctrl.poll_once()
            while ctrl.navigation.current_item() and "Ricerca Fisica" not in ctrl.navigation.current_item().label:
                ctrl.navigate_next()
            ex.parks.clear()
            ctrl.read_current_tooltip()
            self.assertEqual(ex.hovers, [(164, 16)])
            self.assertEqual(ex.parks, [(True, (164, 16))])

    def test_poll_once_window_change_calls_soft_park_and_edge_park_is_silent(self) -> None:
        sink = _Sink()
        ex = _ParkingExec(park_ok=True, edge_ok=True)
        prov = _SwitchProvider([_make_snap("frontendgui", "Gioca"), _make_snap("settings_view", "Video")])
        ctrl = AccessibilityController(provider=prov, executor=ex, speech=SpeechPipeline(sink=sink))
        ctrl.poll_once()
        ctrl.poll_once()
        self.assertIn((False, None), ex.parks)
        spoken_before = len(sink.spoken)
        self.assertTrue(ctrl.park_cursor_if_on_edge())
        self.assertEqual(ex.edge_calls, 1)
        self.assertEqual(len(sink.spoken), spoken_before)

    def test_router_line_budget_unique_gestures_and_core_ast_pure(self) -> None:
        router = _REPO_ROOT / "addon" / "appModules" / "stellaris.py"
        text = router.read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertLessEqual(len(lines), 250, f"stellaris.py has {len(lines)} lines (>250)")

        gestures: list[str] = []
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                for dec in node.decorator_list:
                    if isinstance(dec, ast.Call):
                        for kw in dec.keywords:
                            if kw.arg == "gesture" and isinstance(kw.value, ast.Constant):
                                gestures.append(str(kw.value.value).lower())
                            elif kw.arg == "gestures" and isinstance(kw.value, ast.List):
                                for elt in kw.value.elts:
                                    if isinstance(elt, ast.Constant):
                                        gestures.append(str(elt.value).lower())
        self.assertIn("kb:alt+shift+p", gestures)
        self.assertIn("kb:nvda+alt+p", gestures)
        self.assertIn("kb:nvda+shift+p", gestures)
        self.assertEqual(len(gestures), len(set(gestures)), f"Duplicate gestures found: {gestures}")

        help_text = format_global_help_text()
        self.assertIn("Alt Shift P o NVDA Alt P", help_text)

        # AST-purity check for stellaris_core
        forbidden = {"ctypes", "wx", "api", "gui", "appModuleHandler", "scriptHandler", "logHandler", "win32api"}
        core_dir = _REPO_ROOT / "addon" / "appModules" / "stellaris_core"
        for py_file in core_dir.rglob("*.py"):
            mod_tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for n in ast.walk(mod_tree):
                if isinstance(n, ast.Import):
                    for alias in n.names:
                        self.assertNotIn(alias.name.split(".")[0], forbidden, f"{py_file}: {alias.name}")
                elif isinstance(n, ast.ImportFrom) and n.module:
                    self.assertNotIn(n.module.split(".")[0], forbidden, f"{py_file}: {n.module}")


if __name__ == "__main__":
    unittest.main()
