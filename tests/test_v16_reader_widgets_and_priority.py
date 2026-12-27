"""v1.6.0 tests: window priority (advisor_window fix), generic row builder, interaction flows."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

_ADDON_MODS = Path(__file__).resolve().parent.parent / "addon" / "appModules"
if str(_ADDON_MODS) not in sys.path:
    sys.path.insert(0, str(_ADDON_MODS))

from stellaris_core.controller import AccessibilityController
from stellaris_core.models import (
    GuiRect,
    ProbeSnapshot,
    ProviderStatus,
    RawWidgetNode,
    ScreenPoint,
    ViewportInfo,
    WidgetKind,
    WindowSnapshot,
)
from stellaris_core.speech_pipeline import SpeechPipeline
from stellaris_core.views.generic_view_builder import build_enhanced_generic_view
from stellaris_core.views.models import VirtualItemKind
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider
from stellaris_platform.oldgui_structures import load_oldgui_schema


class _Sink:
    def __init__(self) -> None:
        self.spoken: list[str] = []

    def speak(self, text: str, interrupt: bool = False) -> None:
        self.spoken.append(text)

    def silence(self) -> None:
        pass

    def beep(self, hz: float, ms: int, volume: int = 50) -> None:
        pass

    def tone(self, hz: float, ms: int, volume: int = 50) -> None:
        pass


class _Exec:
    def __init__(self) -> None:
        self.clicks: list[tuple[int, int, int]] = []
        self.rclicks: list[tuple[int, int]] = []
        self.scrolls: list[tuple[int, int, int]] = []
        self.escapes = 0

    def click_client(self, x: int, y: int, *, repeat: int = 1) -> tuple[bool, str]:
        self.clicks.append((x, y, repeat))
        return (True, "clicked")

    def right_click_client(self, x: int, y: int) -> tuple[bool, str]:
        self.rclicks.append((x, y))
        return (True, "rclicked")

    def scroll_client(self, x: int, y: int, notches: int) -> tuple[bool, str]:
        self.scrolls.append((x, y, notches))
        return (True, "scrolled")

    def send_escape(self) -> tuple[bool, str]:
        self.escapes += 1
        return (True, "sent_esc")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        return (True, "sent_vk")


class _FakeProv:
    def __init__(self, snap: ProbeSnapshot) -> None:
        self._snap = snap

    def read_snapshot(self) -> ProbeSnapshot:
        return self._snap


def _w(addr: int, name: str, kind: WidgetKind, text: str = "", path: str = "win", x: int = 100, y: int = 100, focused: bool = False) -> RawWidgetNode:
    return RawWidgetNode(
        address=addr,
        name=name,
        kind=kind,
        text=text,
        visible=True,
        enabled=True,
        transparent=False,
        checked=False if kind == WidgetKind.CHECKBOX else None,
        focused=focused,
        covered=False,
        z_index=10,
        rect=GuiRect(float(x), float(y), 40.0, 24.0, ScreenPoint(x + 20, y + 12)),
        container_path=f"{path}/{name}",
    )


class TestV16ReaderWidgetsAndPriority(unittest.TestCase):
    def test_idle_advisor_window_never_obscures_maingui_or_planet_view(self) -> None:
        schema = load_oldgui_schema()
        self.assertEqual(schema["widgets"]["gridbox"]["gui_object_offset"], "0x00")
        self.assertEqual(schema["tooltip"]["tail_scan"], 24)
        prov = OldGuiMemoryProvider(reader=None, schema=schema)  # type: ignore[arg-type]

        maingui = WindowSnapshot("maingui", "interface/main.gui", 0x100, "maingui", True, True, False, 10, (_w(1, "ok", WidgetKind.BUTTON, "OK"),))
        planet = WindowSnapshot("planet_view", "interface/planet_view.gui", 0x200, "planet_view", True, True, False, 20, (_w(2, "close", WidgetKind.BUTTON, "Chiudi"),))
        advisor_idle = WindowSnapshot(
            "advisor_window",
            "interface/advisor_window.gui",
            0x300,
            "advisor_window",
            True,
            True,
            False,
            999,
            (
                _w(3, "3d_view", WidgetKind.BUTTON, ""),
                _w(4, "advisor_button", WidgetKind.BUTTON, ""),
            ),
        )
        active, _wins = prov._apply_active_and_coverage([maingui, planet, advisor_idle])
        self.assertEqual(active, "planet_view")

    def test_generic_view_builder_pairs_spinner_and_groups_rows(self) -> None:
        win = WindowSnapshot(
            name="trade_view",
            template_name="interface/trade_view.gui",
            address=0x400,
            source="trade_view",
            visible=True,
            enabled=True,
            active=True,
            z_index=50,
            widgets=(
                _w(10, "amount", WidgetKind.SPINNER, "10", path="trade_view", x=200, y=200),
                _w(11, "amount_prev", WidgetKind.BUTTON, "-", path="trade_view", x=160, y=200),
                _w(12, "amount_next", WidgetKind.BUTTON, "+", path="trade_view", x=260, y=200),
                _w(20, "title", WidgetKind.TEXT, "Leghe", path="trade_view/list/row_0", x=100, y=300),
                _w(21, "bg", WidgetKind.BUTTON, "", path="trade_view/list/row_0", x=200, y=300),
                _w(30, "opt", WidgetKind.BUTTON, "Terra", path="trade_view/dd/expanded", x=100, y=360),
                _w(40, "close", WidgetKind.BUTTON, "", path="trade_view", x=700, y=100),
            ),
        )
        view = build_enhanced_generic_view(win, {"trade_view": "Scambio Diplomatico"})
        self.assertEqual(view.title, "Scambio Diplomatico")
        spin = next(i for i in view.items if i.kind == VirtualItemKind.SPIN_OPTION)
        self.assertIsNotNone(spin.prev_point)
        self.assertIsNotNone(spin.next_point)
        self.assertTrue(spin.prev_enabled and spin.next_enabled)
        self.assertTrue(any(i.label == "Leghe" and i.kind == VirtualItemKind.BUTTON for i in view.items))
        self.assertTrue(any(i.section == "Opzioni Menu a Tendina" and i.label == "Terra" for i in view.items))
        self.assertTrue(any(i.item_id == "generic:action:close" for i in view.items))

    def test_controller_right_click_scroll_edit_escape_and_coarse_spinner(self) -> None:
        win = WindowSnapshot(
            name="custom_view",
            template_name="custom.gui",
            address=0x500,
            source="custom_view",
            visible=True,
            enabled=True,
            active=True,
            z_index=50,
            widgets=(
                _w(1, "name_box", WidgetKind.EDITBOX, "Sole", path="custom_view", x=100, y=100, focused=True),
                _w(2, "qty", WidgetKind.SPINNER, "1", path="custom_view", x=100, y=160),
                _w(3, "qty_prev", WidgetKind.BUTTON, "-", path="custom_view", x=70, y=160),
                _w(4, "qty_next", WidgetKind.BUTTON, "+", path="custom_view", x=150, y=160),
            ),
        )
        snap = ProbeSnapshot(
            status=ProviderStatus.READY,
            reason="ok",
            timestamp=1.0,
            process_id=123,
            build_version="4.6.2",
            active_window_name="custom_view",
            focused_widget_addr=1,
            viewport=ViewportInfo(1536, 864, 1.0, 1.0, 1536, 864, 0, 0),
            windows=(win,),
            read_duration_ms=1.0,
        )
        sink, ex = _Sink(), _Exec()
        ctrl = AccessibilityController(provider=_FakeProv(snap), executor=ex, speech=SpeechPipeline(sink=sink))
        ctrl.poll_once()

        # Escape while editing EDITBOX exits edit mode cleanly without closing window via send_escape.
        self.assertTrue(ctrl.is_editing_text())
        self.assertTrue(ctrl.go_back())
        self.assertEqual(ex.escapes, 0)
        self.assertTrue(any("Fine modifica testo" in s for s in sink.spoken))

        # Right-click current control sends right_click_client.
        ctrl.right_click_current()
        self.assertEqual(len(ex.rclicks), 1)

        # Coarse next on SPIN_OPTION sends repeat=5.
        ctrl.navigate_next()
        ctrl.adjust_coarse_next()
        self.assertEqual(ex.clicks[-1][2], 5)

        # Manual list scroll sends mouse wheel.
        ctrl.scroll_current_list(1)
        self.assertEqual(len(ex.scrolls), 1)
