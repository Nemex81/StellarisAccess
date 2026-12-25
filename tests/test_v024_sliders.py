"""Unit tests for v0.2.4 CScrollbar value/button reading and fine/coarse slider adjustment."""

from __future__ import annotations

import ctypes
from pathlib import Path
import sys
import unittest
from unittest import mock

_REPO_ROOT = Path(__file__).resolve().parent.parent
_APP_MODULES = _REPO_ROOT / "addon" / "appModules"
if str(_APP_MODULES) not in sys.path:
    sys.path.insert(0, str(_APP_MODULES))

from fake_oldgui_memory import OldGuiWorldBuilder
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
from stellaris_core.views import VirtualItemKind, build_settings_view
from stellaris_platform import win32_memory_backend as wmb
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider


class _Clock:
    def __init__(self) -> None:
        self.t = 10.0

    def __call__(self) -> float:
        self.t += 0.01
        return self.t


class _RecSink:
    def __init__(self) -> None:
        self.messages: list[str] = []

    def speak(self, text: str, interrupt: bool = True) -> None:
        self.messages.append(text)

    def cancel(self) -> None:
        pass

    def tone(self, hz: float, duration_ms: int, volume: int = 28) -> None:
        pass


class _RepeatExec:
    def __init__(self, on_click=None) -> None:
        self.calls: list[tuple[int, int, int]] = []
        self._on_click = on_click

    def click_client(self, x: int, y: int, *, repeat: int = 1) -> tuple[bool, str]:
        self.calls.append((x, y, repeat))
        if self._on_click:
            self._on_click(x, y, repeat)
        return (True, "ok")

    def send_escape(self) -> tuple[bool, str]:
        return (True, "ok")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        return (True, "ok")


class TestV024Sliders(unittest.TestCase):
    def test_reader_decodes_cscrollbar_value_and_prev_next_buttons(self) -> None:
        wb = OldGuiWorldBuilder()
        root = wb.make_container("settings_view", visible=True)
        video_c = wb.make_container("settings_video", visible=True)
        lbl = wb.make_instant_text("Trasparenza Iperlinee", transparent=True, visible=True)
        sb = wb.mem.alloc(0x710)
        wb._init_gui_obj(sb, wb.vts["CButton"], visible=True, enabled=True)
        wb.mem.write_f32(sb + 0x520, 30.0)
        left_btn = wb.make_button(text="", raw_x=44.0, raw_y=148.0, sprite_frames=1)
        right_btn = wb.make_button(text="", raw_x=376.0, raw_y=148.0, sprite_frames=1)
        wb.mem.write_u64(sb + 0x320, left_btn)
        wb.mem.write_u64(sb + 0x3F8, right_btn)

        wb.set_collection(video_c, "instantTextBoxType", [("hyperlane_opacity_label", lbl)])
        wb.set_collection(video_c, "scrollbarType", [("hyperlane_opacity_slider", sb)])
        wb.set_collection(root, "containerWindowType", [("settings_video", video_c)])
        wb.set_frontend_views({12: root})

        snap = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=_Clock()).read_snapshot()
        view = build_settings_view(snap)
        self.assertEqual(len(view.items), 1)
        item = view.items[0]
        self.assertEqual(item.kind, VirtualItemKind.SLIDER)
        self.assertEqual(item.label, "Trasparenza Iperlinee")
        self.assertEqual(item.value, "30")
        self.assertIsNotNone(item.prev_point)
        self.assertIsNotNone(item.next_point)
        self.assertTrue(item.prev_enabled)
        self.assertTrue(item.next_enabled)

    def test_reader_formats_decimal_slider_value(self) -> None:
        wb = OldGuiWorldBuilder()
        root = wb.make_container("settings_view", visible=True)
        gp_c = wb.make_container("settings_gameplay", visible=True)
        lbl = wb.make_instant_text("Velocità Rotella", transparent=True, visible=True)
        sb = wb.mem.alloc(0x710)
        wb._init_gui_obj(sb, wb.vts["CButton"], visible=True, enabled=True)
        wb.mem.write_f32(sb + 0x520, 1.5)
        wb.set_collection(gp_c, "instantTextBoxType", [("mouse_wheel_speed_label", lbl)])
        wb.set_collection(gp_c, "scrollbarType", [("mouse_wheel_speed_slider", sb)])
        wb.set_collection(root, "containerWindowType", [("settings_gameplay", gp_c)])
        wb.set_frontend_views({12: root})

        snap = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=_Clock()).read_snapshot()
        view = build_settings_view(snap)
        self.assertEqual(view.items[0].kind, VirtualItemKind.SLIDER)
        self.assertEqual(view.items[0].value, "1.5")

    def test_controller_fine_and_coarse_slider_adjustment(self) -> None:
        state = {"val": 50}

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
                        RawWidgetNode(1, "mastervolume_label", WidgetKind.TEXT, "Volume Principale", True, True, True, None, False, False, 1, None, "settings_view/window/settings_audio/mastervolume_label"),
                        RawWidgetNode(2, "mastervolume_slider", WidgetKind.SCROLLBAR, str(state["val"]), True, True, False, None, False, False, 2, GuiRect(670, 175, 27, 27, ScreenPoint(684, 188)), "settings_view/window/settings_audio/mastervolume_slider"),
                        RawWidgetNode(3, "mastervolume_slider_prev", WidgetKind.BUTTON, "", True, True, False, None, False, False, 3, GuiRect(670, 175, 27, 27, ScreenPoint(684, 188)), "settings_view/window/settings_audio/mastervolume_slider/mastervolume_slider_prev"),
                        RawWidgetNode(4, "mastervolume_slider_next", WidgetKind.BUTTON, "", True, True, False, None, False, False, 3, GuiRect(1003, 175, 27, 27, ScreenPoint(1016, 188)), "settings_view/window/settings_audio/mastervolume_slider/mastervolume_slider_next"),
                    ),
                )
                return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1, "4.6.2", "settings_view", 0, None, (w,), 1.0)

        def _on_click(x: int, y: int, repeat: int) -> None:
            if x == 684:
                state["val"] = max(0, state["val"] - repeat)
            elif x == 1016:
                state["val"] = min(100, state["val"] + repeat)

        ex = _RepeatExec(on_click=_on_click)
        sink = _RecSink()
        ctrl = AccessibilityController(_Prov(), ex, SpeechPipeline(sink, clock=_Clock()), clock=_Clock())
        ctrl.poll_once()

        ctrl.adjust_prev()
        self.assertEqual(ex.calls[-1], (684, 188, 1))
        self.assertIn("49", sink.messages[-1])

        ctrl.adjust_next()
        self.assertEqual(ex.calls[-1], (1016, 188, 1))
        self.assertIn("50", sink.messages[-1])

        ctrl.adjust_coarse_prev()
        self.assertEqual(ex.calls[-1], (684, 188, 5))
        self.assertIn("45", sink.messages[-1])

        ctrl.adjust_coarse_next()
        self.assertEqual(ex.calls[-1], (1016, 188, 5))
        self.assertIn("50", sink.messages[-1])

    def test_send_single_left_click_repeat_sends_multiple_pulses(self) -> None:
        sent_flags: list[int] = []
        fake_u32 = mock.MagicMock()
        fake_u32.IsWindow.return_value = True
        fake_u32.IsWindowVisible.return_value = True

        def _pid(_h: int, p) -> int:
            ctypes.cast(p, ctypes.POINTER(ctypes.wintypes.DWORD)).contents.value = 10
            return 1

        fake_u32.GetWindowThreadProcessId.side_effect = _pid
        fake_u32.GetSystemMetrics.side_effect = lambda idx: {76: 0, 77: 0, 78: 1280, 79: 720, 0: 1280, 1: 720}.get(idx, 0)
        fake_u32.SetCursorPos.return_value = True

        def _si(_n: int, ptr, _cb: int) -> int:
            ev = ctypes.cast(ptr, ctypes.POINTER(wmb._INPUT)).contents
            sent_flags.append(int(ev.union.mi.dwFlags))
            return 1

        fake_u32.SendInput.side_effect = _si
        with (
            mock.patch.object(wmb, "_U32", fake_u32),
            mock.patch.object(wmb, "get_client_rect_size", return_value=(1280, 720)),
            mock.patch.object(wmb, "get_client_origin_screen", return_value=(0, 0)),
            mock.patch.object(wmb, "_focus_window_strict", return_value=True),
            mock.patch.object(wmb.time, "sleep"),
        ):
            ok, reason = wmb.send_single_left_click(55, 684, 188, expected_pid=10, repeat=5)

        self.assertTrue(ok, reason)
        moves = [f for f in sent_flags if f & wmb.MOUSEEVENTF_MOVE]
        downs = [f for f in sent_flags if f & wmb.MOUSEEVENTF_LEFTDOWN]
        ups = [f for f in sent_flags if f & wmb.MOUSEEVENTF_LEFTUP]
        self.assertEqual(len(moves), 1)
        self.assertEqual(len(downs), 5)
        self.assertEqual(len(ups), 5)


if __name__ == "__main__":
    unittest.main()
