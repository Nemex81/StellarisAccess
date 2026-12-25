"""Regression tests for v0.2.2 NVDA lifecycle, async C-06 clicks, focus guard, and Fail-Operational UX."""

from __future__ import annotations

import ast
from pathlib import Path
import sys
import threading
import unittest
from unittest import mock

_REPO_ROOT = Path(__file__).resolve().parent.parent
_APP_MODULES = _REPO_ROOT / "addon" / "appModules"
if str(_APP_MODULES) not in sys.path:
    sys.path.insert(0, str(_APP_MODULES))

from stellaris_core.controller import AccessibilityController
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
from stellaris_core.version import ADDON_VERSION
from stellaris_platform import action_executor as ae
from stellaris_platform import win32_memory_backend as wmb


class _Clock:
    def __init__(self) -> None:
        self.t = 50.0

    def __call__(self) -> float:
        self.t += 0.01
        return self.t


class _RecSink:
    def __init__(self) -> None:
        self.messages: list[tuple[str, bool]] = []
        self.tones: list[tuple[float, int, int]] = []

    def speak(self, text: str, interrupt: bool = True) -> None:
        self.messages.append((text, interrupt))

    def cancel(self) -> None:
        pass

    def tone(self, hz: float, duration_ms: int, volume: int = 28) -> None:
        self.tones.append((hz, duration_ms, volume))


class _AsyncFakeExecutor:
    def __init__(self, on_click=None, on_escape=None) -> None:
        self.clicks: list[tuple[int, int]] = []
        self.escapes: int = 0
        self._on_click = on_click
        self._on_escape = on_escape

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        self.clicks.append((x, y))
        if self._on_click:
            self._on_click(x, y)
        return (True, "dispatched_async")

    def send_escape(self) -> tuple[bool, str]:
        self.escapes += 1
        if self._on_escape:
            self._on_escape()
        return (True, "dispatched_async")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        return (True, f"vk:{vk}")


class TestV022NvdaLifecycleAndAsync(unittest.TestCase):
    def test_focus_window_strict_skips_show_window_when_already_foreground(self) -> None:
        fake_u32 = mock.MagicMock()
        fake_u32.GetForegroundWindow.return_value = 999
        fake_u32.IsIconic.return_value = False
        with mock.patch.object(wmb, "_U32", fake_u32):
            self.assertTrue(wmb._focus_window_strict(999))
        fake_u32.ShowWindow.assert_not_called()
        fake_u32.AttachThreadInput.assert_not_called()
        fake_u32.SetForegroundWindow.assert_not_called()

    def test_action_executor_async_click_runs_off_thread_and_notifies(self) -> None:
        caller_tid = threading.get_ident()
        worker_tid: list[int] = []
        done_event = threading.Event()
        notified: list[tuple[bool, str]] = []

        def _fake_click(
            hwnd: int, x: int, y: int, expected_pid=None, source_viewport=None
        ) -> tuple[bool, str]:
            worker_tid.append(threading.get_ident())
            return (True, f"clicked({x},{y})")

        def _notify(fn, call_args) -> None:
            fn(*call_args)
            done_event.set()

        ex = ae.Win32ActionExecutor(
            pid_getter=lambda: 1234,
            hwnd_getter=lambda: 555,
            async_mode=True,
            notify_fn=_notify,
            on_action_done=lambda ok, reason: notified.append((ok, reason)),
        )
        with (
            mock.patch.object(ae, "is_valid_process_hwnd", return_value=True),
            mock.patch.object(ae, "send_single_left_click", side_effect=_fake_click),
            mock.patch.object(ae.time, "sleep"),
        ):
            ok, reason = ex.click_client(220, 435)
            self.assertTrue(ok)
            self.assertEqual(reason, "dispatched_async")
            self.assertTrue(done_event.wait(timeout=2.0))

        self.assertEqual(len(worker_tid), 1)
        self.assertNotEqual(worker_tid[0], caller_tid)
        self.assertEqual(notified, [(True, "clicked(220,435)")])
        ex.close()

    def test_controller_async_checkbox_feedback_and_view_change(self) -> None:
        state = {"checked": False}

        class _Prov:
            def read_snapshot(self) -> ProbeSnapshot:
                w = WindowSnapshot(
                    name="settings_view",
                    template_name="interface/settings_view.gui",
                    address=10,
                    source="settings_view",
                    visible=True,
                    enabled=True,
                    active=True,
                    z_index=10,
                    widgets=(
                        RawWidgetNode(
                            address=50,
                            name="auto_unpause_value",
                            kind=WidgetKind.CHECKBOX,
                            text="Auto-Unpause",
                            visible=True,
                            enabled=True,
                            transparent=False,
                            checked=state["checked"],
                            focused=False,
                            covered=False,
                            z_index=10,
                            rect=GuiRect(100.0, 100.0, 20.0, 20.0, ScreenPoint(110, 110)),
                            container_path="settings_view/window/settings_messages/auto_unpause_value",
                        ),
                    ),
                )
                return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 777, "4.6.2", "settings_view", 0, None, (w,), 1.0)

        ex = _AsyncFakeExecutor(on_click=lambda _x, _y: state.update(checked=not state["checked"]))
        sink = _RecSink()
        ctrl = AccessibilityController(_Prov(), ex, SpeechPipeline(sink, clock=_Clock()), clock=_Clock())
        ctrl.poll_once()
        # Move to checkbox (first non-tab item)
        while ctrl.navigation.current_item().item_id != "settings_messages:auto_unpause_value":
            ctrl.navigate_next()
        ctrl.activate_current()
        self.assertEqual(len(ex.clicks), 1)
        # Complete async callback -> polls and announces new checked state
        ctrl.on_async_action_done(True, "clicked_client(110,110)_via=sendinput")
        self.assertTrue(any("selezionata" in m[0].lower() for m in sink.messages))

    def test_fail_operational_navigation_and_ensure_view_ready(self) -> None:
        state = {"status": ProviderStatus.READ_ERROR, "reason": "invalid_g_pGui"}

        class _Prov:
            def read_snapshot(self) -> ProbeSnapshot:
                if state["status"] != ProviderStatus.READY:
                    return ProbeSnapshot(state["status"], state["reason"], 1.0, 777, "4.6.2", "", 0, None, (), 1.0)
                w = WindowSnapshot(
                    name="frontendgui",
                    template_name="interface/frontend.gui",
                    address=1,
                    source="frontendgui",
                    visible=True,
                    enabled=True,
                    active=True,
                    z_index=5,
                    widgets=(
                        RawWidgetNode(
                            address=10,
                            name="button",
                            kind=WidgetKind.BUTTON,
                            text="Nuova Partita",
                            visible=True,
                            enabled=True,
                            transparent=False,
                            checked=None,
                            focused=False,
                            covered=False,
                            z_index=5,
                            rect=GuiRect(100.0, 160.0, 240.0, 50.0, ScreenPoint(220, 185)),
                            container_path="frontendgui/menu/buttons/start_game_container/button",
                        ),
                    ),
                )
                return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 777, "4.6.2", "frontendgui", 0, None, (w,), 1.0)

        sink = _RecSink()
        ctrl = AccessibilityController(_Prov(), _AsyncFakeExecutor(), SpeechPipeline(sink, clock=_Clock()), clock=_Clock())
        self.assertFalse(ctrl.ensure_view_ready())
        self.assertIn("caricamento", sink.messages[-1][0].lower())
        self.assertGreater(len(sink.tones), 0)

        ctrl.navigate_next()
        self.assertIn("caricamento", sink.messages[-1][0].lower())

        # Now game finishes loading: ensure_view_ready announces header and returns False so first arrow does not skip item 1
        state["status"] = ProviderStatus.READY
        state["reason"] = "ok"
        self.assertFalse(ctrl.ensure_view_ready())
        self.assertIn("menu principale", sink.messages[-1][0].lower())
        self.assertTrue(ctrl.ensure_view_ready())

        status = ctrl.get_status_text()
        self.assertIn(ADDON_VERSION, status)
        self.assertIn("777", status)
        self.assertIn("Menu principale", status)

    def test_appmodule_static_lifecycle_and_script_contracts(self) -> None:
        src_path = _APP_MODULES / "stellaris.py"
        src = src_path.read_text(encoding="utf-8")
        lines = src.splitlines()
        self.assertLessEqual(len(lines), 250)
        self.assertNotIn("__gestures", src)
        self.assertIn("def event_foreground(", src)
        self.assertIn("def event_mouseMove(", src)
        self.assertIn("wx.IsMainThread()", src)
        self.assertIn("Unbind(wx.EVT_TIMER", src)
        self.assertIn("_purge_submodules()", src)
        self.assertIn('gesture="kb:NVDA+shift+s"', src)
        self.assertIn('gesture="kb:NVDA+shift+e"', src)

        tree = ast.parse(src)
        class_def = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "AppModule")
        term = next(n for n in class_def.body if isinstance(n, ast.FunctionDef) and n.name == "terminate")
        term_calls = {
            n.func.id
            for n in ast.walk(term)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
        }
        self.assertIn("_purge_submodules", term_calls)

    def test_send_single_left_click_scales_viewport_to_4k_dpi_client_rect(self) -> None:
        import ctypes

        events: list[tuple] = []
        fake_u32 = mock.MagicMock()
        fake_u32.IsWindow.return_value = True
        fake_u32.IsWindowVisible.return_value = True

        def _get_pid(hwnd: int, pid_ptr) -> int:
            ctypes.cast(pid_ptr, ctypes.POINTER(ctypes.wintypes.DWORD)).contents.value = 777
            return 1

        fake_u32.GetWindowThreadProcessId.side_effect = _get_pid
        fake_u32.GetSystemMetrics.side_effect = lambda idx: {76: 0, 77: 0, 78: 3840, 79: 2160, 0: 3840, 1: 2160}.get(idx, 0)
        fake_u32.SetCursorPos.side_effect = lambda x, y: events.append(("cursor", x, y)) or True

        def _si(count: int, ptr, cb_size: int) -> int:
            ev = ctypes.cast(ptr, ctypes.POINTER(wmb._INPUT)).contents
            events.append(("si", ev.union.mi.dx, ev.union.mi.dy, ev.union.mi.dwFlags))
            return 1

        fake_u32.SendInput.side_effect = _si
        with (
            mock.patch.object(wmb, "_U32", fake_u32),
            mock.patch.object(wmb, "get_client_rect_size", return_value=(3840, 2160)),
            mock.patch.object(wmb, "get_client_origin_screen", return_value=(0, 0)),
            mock.patch.object(wmb, "_focus_window_strict", return_value=True),
            mock.patch.object(wmb.time, "sleep"),
        ):
            ok, reason = wmb.send_single_left_click(
                55, 220, 435, expected_pid=777, source_viewport=(1280, 720)
            )

        self.assertTrue(ok, reason)
        self.assertIn("clicked_vp(220,435)_client(660,1305)_screen(660,1305)_via=sendinput", reason)
        self.assertEqual(events[0], ("cursor", 660, 1305))
        expected_ax = int(660 * 65535 / 3839)
        expected_ay = int(1305 * 65535 / 2159)
        self.assertEqual(events[1][1], expected_ax)
        self.assertEqual(events[1][2], expected_ay)

    def test_executor_forwards_viewport_getter_to_click(self) -> None:
        ex = ae.Win32ActionExecutor(
            pid_getter=lambda: 777,
            hwnd_getter=lambda: 55,
            viewport_getter=lambda: (1280, 720),
            async_mode=False,
        )
        with (
            mock.patch.object(ae, "is_valid_process_hwnd", return_value=True),
            mock.patch.object(ae, "send_single_left_click", return_value=(True, "ok")) as m_click,
        ):
            ok, reason = ex.click_client(220, 435)
        self.assertTrue(ok, reason)
        m_click.assert_called_once_with(
            55, 220, 435, expected_pid=777, source_viewport=(1280, 720)
        )

    def test_oldgui_reader_tracks_last_viewport_size(self) -> None:
        from fake_oldgui_memory import build_standard_frontend_world
        from stellaris_platform.oldgui_reader import OldGuiMemoryProvider

        wb, _refs = build_standard_frontend_world(settings_visible=False)
        provider = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=_Clock())
        self.assertEqual(provider.last_viewport_size(), (0, 0))
        snap = provider.read_snapshot()
        self.assertEqual(snap.status, ProviderStatus.READY)
        self.assertIsNotNone(snap.viewport)
        assert snap.viewport is not None
        self.assertEqual(
            provider.last_viewport_size(),
            (snap.viewport.viewport_width, snap.viewport.viewport_height),
        )


if __name__ == "__main__":
    unittest.main()
