"""Unit tests for SpeechPipeline and AccessibilityController (virtual clock)."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_APP_MODULES = _REPO_ROOT / "addon" / "appModules"
if str(_APP_MODULES) not in sys.path:
    sys.path.insert(0, str(_APP_MODULES))

from fake_oldgui_memory import OldGuiWorldBuilder, build_standard_frontend_world
from stellaris_core.controller import AccessibilityController
from stellaris_core.models import ProbeSnapshot, ProviderStatus
from stellaris_core.speech_pipeline import SpeechPipeline
from stellaris_core.speech_priority import SpeechPriority
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider


class VirtualClock:
    def __init__(self, start: float = 100.0) -> None:
        self.now = start

    def advance(self, delta: float) -> None:
        self.now += delta

    def __call__(self) -> float:
        return self.now


class RecordingSink:
    def __init__(self) -> None:
        self.messages: list[tuple[str, bool]] = []
        self.tones: list[tuple[float, int, int]] = []
        self.cancelled: int = 0

    def speak(self, text: str, interrupt: bool = True) -> None:
        self.messages.append((text, interrupt))

    def cancel(self) -> None:
        self.cancelled += 1

    def tone(self, hz: float, duration_ms: int, volume: int = 28) -> None:
        self.tones.append((hz, duration_ms, volume))


class RecordingExecutor:
    def __init__(self, on_click=None, on_escape=None) -> None:
        self.clicks: list[tuple[int, int]] = []
        self.escapes: int = 0
        self._on_click = on_click
        self._on_escape = on_escape

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        self.clicks.append((x, y))
        if self._on_click:
            self._on_click(x, y)
        return (True, "ok")

    def send_escape(self) -> tuple[bool, str]:
        self.escapes += 1
        if self._on_escape:
            self._on_escape()
        return (True, "ok")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        return (True, f"vk:{vk}")


class TestLotto1ControllerAndSpeech(unittest.TestCase):
    def test_speech_pipeline_dedup_and_silence(self) -> None:
        clk = VirtualClock()
        sink = RecordingSink()
        pipe = SpeechPipeline(sink=sink, clock=clk, dedup_window_sec=0.5)

        self.assertTrue(pipe.say("Settings", priority=SpeechPriority.NAVIGATION))
        self.assertFalse(pipe.say("Settings", priority=SpeechPriority.NAVIGATION))
        clk.advance(0.6)
        self.assertTrue(pipe.say("Settings", priority=SpeechPriority.NAVIGATION))
        pipe.silence()
        self.assertEqual(sink.cancelled, 1)
        self.assertEqual(len(sink.messages), 2)

    def test_controller_frontend_settings_escape_and_zero_focus_drop(self) -> None:
        wb, refs = build_standard_frontend_world(settings_visible=False)
        provider = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=VirtualClock())
        sink = RecordingSink()
        pipe = SpeechPipeline(sink=sink, clock=VirtualClock())

        def _handle_click(x: int, y: int) -> None:
            if ctrl.navigation.current_view and ctrl.navigation.current_view.view_id == "settings_view":
                # Closing settings_view via action:backbutton
                wb.mem.write_u8(refs["settings"] + 0x38 + 0x09, 0)
            else:
                wb.mem.write_u8(refs["settings"] + 0x38 + 0x09, 1)
                wb.push_zorder(refs["settings"] + 0x38)
                wb.commit_zorder()

        def _handle_esc() -> None:
            wb.mem.write_u8(refs["settings"] + 0x38 + 0x09, 0)

        executor = RecordingExecutor(on_click=_handle_click, on_escape=_handle_esc)
        ctrl = AccessibilityController(provider=provider, executor=executor, speech=pipe, clock=VirtualClock())

        ctrl.poll_once()
        self.assertEqual(ctrl.navigation.current_view.view_id, "frontendgui")
        while ctrl.navigation.current_item().item_id != "settings_container":
            ctrl.navigate_next()

        ctrl.activate_current()
        self.assertEqual(len(executor.clicks), 1)
        self.assertEqual(ctrl.navigation.current_view.view_id, "settings_view")

        # Move to ApplyButton (disabled in fake world) -> Zero Focus Drop
        while ctrl.navigation.current_item().item_id != "action:applybutton":
            ctrl.navigate_next()
        before_clicks = len(executor.clicks)
        ctrl.activate_current()
        self.assertEqual(len(executor.clicks), before_clicks)
        self.assertEqual(ctrl.navigation.current_item().item_id, "action:applybutton")
        self.assertIn("disabilitato", sink.messages[-1][0].lower())

        # go_back clicks BackButton on settings_view (avoiding WH_KEYBOARD_LL recursion) and restores focus
        self.assertTrue(ctrl.go_back())
        self.assertEqual(len(executor.clicks), before_clicks + 1)
        self.assertEqual(executor.escapes, 0)
        self.assertEqual(ctrl.navigation.current_view.view_id, "frontendgui")
        self.assertEqual(ctrl.navigation.current_item().item_id, "settings_container")

    def test_controller_go_back_falls_back_to_escape_without_back_button(self) -> None:
        from stellaris_core.models import GuiRect, ScreenPoint, WidgetKind, RawWidgetNode, WindowSnapshot

        state = {"open": True}

        class _Prov:
            def read_snapshot(self) -> ProbeSnapshot:
                if state["open"]:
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
                                address=20,
                                name="ApplyButton",
                                kind=WidgetKind.BUTTON,
                                text="Salva e Chiudi",
                                visible=True,
                                enabled=True,
                                transparent=False,
                                checked=None,
                                focused=False,
                                covered=False,
                                z_index=10,
                                rect=GuiRect(1100.0, 660.0, 120.0, 48.0, ScreenPoint(1160, 684)),
                                container_path="settings_view/ApplyButton",
                            ),
                        ),
                    )
                    return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1, "4.6.2", "settings_view", 0, None, (w,), 1.0)
                w = WindowSnapshot(
                    name="frontendgui",
                    template_name="interface/frontend.gui",
                    address=1,
                    source="frontendgui",
                    visible=True,
                    enabled=True,
                    active=True,
                    z_index=5,
                    widgets=(),
                )
                return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1, "4.6.2", "frontendgui", 0, None, (w,), 1.0)

        ex = RecordingExecutor(on_escape=lambda: state.update(open=False))
        ctrl = AccessibilityController(_Prov(), ex, SpeechPipeline(RecordingSink(), clock=VirtualClock()), clock=VirtualClock())
        ctrl.poll_once()
        self.assertEqual(ctrl.navigation.current_view.view_id, "settings_view")
        # Must NOT click "Salva e Chiudi" (action:applybutton)! Must fall back to Escape!
        self.assertTrue(ctrl.go_back())
        self.assertEqual(ex.clicks, [])
        self.assertEqual(ex.escapes, 1)
        self.assertEqual(ctrl.navigation.current_view.view_id, "frontendgui")

    def test_controller_editbox_passthrough_flag(self) -> None:
        wb = OldGuiWorldBuilder()
        root = wb.make_container("settings_view", visible=True)
        msg_c = wb.make_container("settings_messages", visible=True)
        edit = wb.make_editbox("abc", visible=True)
        wb.set_collection(msg_c, "editBoxType", [("search_box", edit)])
        wb.set_collection(root, "containerWindowType", [("settings_messages", msg_c)])
        wb.set_frontend_views({12: root})
        # Simulate focused editbox via g_pGui + 0x1F8
        wb.mem.write_u64(wb.gui_ptr + 0x1F8, edit)

        provider = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=VirtualClock())
        ctrl = AccessibilityController(
            provider=provider,
            executor=RecordingExecutor(),
            speech=SpeechPipeline(sink=RecordingSink(), clock=VirtualClock()),
            clock=VirtualClock(),
        )
        ctrl.poll_once()
        self.assertTrue(ctrl.is_editing_text())

    def test_controller_schema_mismatch_announces_once(self) -> None:
        class _BadProvider:
            def read_snapshot(self) -> ProbeSnapshot:
                return ProbeSnapshot(
                    status=ProviderStatus.SCHEMA_MISMATCH,
                    reason="timestamp_mismatch",
                    timestamp=1.0,
                    process_id=99,
                    build_version="4.6.2",
                    active_window_name="",
                    focused_widget_addr=0,
                    viewport=None,
                    windows=(),
                    read_duration_ms=1.0,
                )

        sink = RecordingSink()
        ctrl = AccessibilityController(
            provider=_BadProvider(),
            executor=RecordingExecutor(),
            speech=SpeechPipeline(sink=sink, clock=VirtualClock()),
            clock=VirtualClock(),
        )
        ctrl.poll_once()
        ctrl.poll_once()
        self.assertEqual(len(sink.messages), 1)
        self.assertIn("non compatibile", sink.messages[0][0].lower())


if __name__ == "__main__":
    unittest.main()
