"""Tests for gotobox soft-lock fix, editbox Escape anti-loop, and console guard."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_APP_MODULES = _REPO_ROOT / "addon" / "appModules"
if str(_APP_MODULES) not in sys.path:
    sys.path.insert(0, str(_APP_MODULES))

from stellaris_core.controller import AccessibilityController  # noqa: E402
from stellaris_core.i18n import use_language  # noqa: E402
from stellaris_core.models import (  # noqa: E402
    GuiRect,
    ProbeSnapshot,
    ProviderStatus,
    RawWidgetNode,
    ScreenPoint,
    ViewportInfo,
    WidgetKind,
    WindowSnapshot,
)
from stellaris_core.speech_pipeline import SpeechPipeline  # noqa: E402
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider, load_oldgui_schema  # noqa: E402


class _FakeSink:
    def __init__(self) -> None:
        self.spoken: list[str] = []

    def speak(self, text: str, *, interrupt: bool = False) -> None:
        self.spoken.append(text)

    def cancel(self) -> None:
        pass

    def tone(self, hz: float, duration_ms: int, volume: int = 50) -> None:
        pass


class _FakeExecutor:
    def __init__(self) -> None:
        self.clicks: list[tuple[int, int]] = []
        self.escapes: int = 0

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        self.clicks.append((int(x), int(y)))
        return True, "clicked"

    def right_click_client(self, x: int, y: int) -> tuple[bool, str]:
        return True, "right_clicked"

    def move_client(self, x: int, y: int) -> tuple[bool, str]:
        return True, "moved"

    def scroll_client(self, x: int, y: int, direction: int, notches: int = 4) -> tuple[bool, str]:
        return True, "scrolled"

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        return True, "sent"

    def send_escape(self) -> tuple[bool, str]:
        self.escapes += 1
        return True, "escape_sent"


class _FakeProvider:
    def __init__(self, snapshot: ProbeSnapshot) -> None:
        self.snapshot = snapshot

    def read_snapshot(self) -> ProbeSnapshot:
        return self.snapshot


def _rect(x: float, y: float, w: float, h: float) -> GuiRect:
    cx = int(round(x + w / 2.0))
    cy = int(round(y + h / 2.0))
    return GuiRect(x=x, y=y, width=w, height=h, client_center=ScreenPoint(x=cx, y=cy))


def _make_snapshot(
    window_name: str,
    widgets: tuple[RawWidgetNode, ...],
    *,
    template_name: str = "",
    console_open: bool = False,
) -> ProbeSnapshot:
    win = WindowSnapshot(
        name=window_name,
        template_name=template_name or f"interface/{window_name}.gui",
        address=0x2000,
        source=window_name,
        visible=True,
        enabled=True,
        active=True,
        z_index=200,
        widgets=widgets,
    )
    return ProbeSnapshot(
        status=ProviderStatus.READY,
        reason="ok",
        timestamp=1.0,
        process_id=1234,
        build_version="4.6.2",
        active_window_name=window_name,
        focused_widget_addr=next((w.address for w in widgets if w.focused), 0),
        viewport=ViewportInfo(
            logical_width=1536,
            logical_height=864,
            scale_x=1.0,
            scale_y=1.0,
            viewport_width=1536,
            viewport_height=864,
            viewport_offset_x=0,
            viewport_offset_y=0,
        ),
        windows=(win,),
        read_duration_ms=1.0,
        stats={"windows_count": 1, "widgets_total": len(widgets)},
        console_open=console_open,
    )


def _gotobox_widgets(*, include_close: bool = True, include_row: bool = True) -> tuple[RawWidgetNode, ...]:
    nodes: list[RawWidgetNode] = [
        RawWidgetNode(
            address=0x3001,
            name="edit",
            kind=WidgetKind.EDITBOX,
            text="sol",
            visible=True,
            enabled=True,
            transparent=False,
            checked=None,
            focused=True,
            covered=False,
            z_index=10,
            rect=_rect(956.0, 167.0, 265.0, 40.0),
            container_path="gotobox/edit",
        ),
    ]
    if include_row:
        nodes.extend(
            [
                RawWidgetNode(
                    address=0x3002,
                    name="button",
                    kind=WidgetKind.BUTTON,
                    text="",
                    visible=True,
                    enabled=True,
                    transparent=False,
                    checked=None,
                    focused=False,
                    covered=False,
                    z_index=11,
                    rect=_rect(956.0, 220.0, 240.0, 26.0),
                    container_path="gotobox/list/row_0/button",
                ),
                RawWidgetNode(
                    address=0x3003,
                    name="name",
                    kind=WidgetKind.TEXT,
                    text="Sol",
                    visible=True,
                    enabled=True,
                    transparent=False,
                    checked=None,
                    focused=False,
                    covered=False,
                    z_index=12,
                    rect=_rect(961.0, 224.0, 200.0, 20.0),
                    container_path="gotobox/list/row_0/name",
                ),
            ]
        )
    if include_close:
        nodes.append(
            RawWidgetNode(
                address=0x3004,
                name="close",
                kind=WidgetKind.BUTTON,
                text="",
                visible=True,
                enabled=True,
                transparent=False,
                checked=None,
                focused=False,
                covered=False,
                z_index=15,
                rect=_rect(1191.0, 116.0, 38.0, 38.0),
                container_path="gotobox/close",
            )
        )
    return tuple(nodes)


class TestGotoboxAndEditboxEscape(unittest.TestCase):
    def _build_controller(self, snap: ProbeSnapshot) -> tuple[AccessibilityController, _FakeExecutor, _FakeSink]:
        sink = _FakeSink()
        exe = _FakeExecutor()
        ctrl = AccessibilityController(
            provider=_FakeProvider(snap),
            executor=exe,
            speech=SpeechPipeline(sink=sink),
        )
        ctrl.poll_once()
        return ctrl, exe, sink

    def test_gotobox_go_back_clicks_close_directly_not_corner(self) -> None:
        with use_language("it"):
            ctrl, exe, sink = self._build_controller(_make_snapshot("gotobox", _gotobox_widgets()))
            self.assertTrue(ctrl.is_editing_text())
            self.assertTrue(ctrl.go_back())
            self.assertEqual(exe.clicks, [(1210, 135)])
            self.assertFalse(any("Fine modifica testo." in msg for msg in sink.spoken))

    def test_gotobox_go_back_without_close_sends_escape_natively(self) -> None:
        with use_language("it"):
            ctrl, exe, _sink = self._build_controller(
                _make_snapshot("gotobox", _gotobox_widgets(include_close=False))
            )
            self.assertTrue(ctrl.is_editing_text())
            self.assertTrue(ctrl.go_back())
            self.assertEqual(exe.clicks, [])
            self.assertEqual(exe.escapes, 1)

    def test_gotobox_allows_nav_flag_without_disabling_edit_guard(self) -> None:
        with use_language("it"):
            ctrl, _exe, _sink = self._build_controller(_make_snapshot("gotobox", _gotobox_widgets()))
            self.assertTrue(ctrl.is_editing_text())
            self.assertTrue(ctrl.is_editing_text(allow_gotobox_nav=False))
            self.assertFalse(ctrl.is_editing_text(allow_gotobox_nav=True))

    def test_gotobox_navigate_next_reaches_result_and_activates(self) -> None:
        with use_language("it"):
            ctrl, exe, _sink = self._build_controller(_make_snapshot("gotobox", _gotobox_widgets()))
            ctrl.navigate_next()
            cur = ctrl.navigation.current_item()
            self.assertIsNotNone(cur)
            self.assertEqual(cur.label, "Sol")
            self.assertFalse(ctrl.is_editing_text())
            ctrl.activate_current()
            self.assertEqual(exe.clicks, [(1076, 233)])

    def test_generic_editbox_second_escape_breaks_loop_and_closes(self) -> None:
        with use_language("it"):
            widgets = (
                RawWidgetNode(
                    address=0x4001,
                    name="editbox",
                    kind=WidgetKind.EDITBOX,
                    text="test_save",
                    visible=True,
                    enabled=True,
                    transparent=False,
                    checked=None,
                    focused=True,
                    covered=False,
                    z_index=10,
                    rect=_rect(500.0, 300.0, 240.0, 30.0),
                    container_path="savegame_view/editbox",
                ),
                RawWidgetNode(
                    address=0x4002,
                    name="close",
                    kind=WidgetKind.BUTTON,
                    text="Close",
                    visible=True,
                    enabled=True,
                    transparent=False,
                    checked=None,
                    focused=False,
                    covered=False,
                    z_index=12,
                    rect=_rect(900.0, 120.0, 36.0, 36.0),
                    container_path="savegame_view/close",
                ),
            )
            ctrl, exe, sink = self._build_controller(_make_snapshot("savegame_view", widgets))
            self.assertTrue(ctrl.is_editing_text())
            self.assertTrue(ctrl.go_back())
            self.assertEqual(exe.clicks, [(8, 856)])
            self.assertTrue(any("Fine modifica testo." in msg for msg in sink.spoken))
            # Editbox remained focused on poll: second Escape must NOT repeat (8, 856)
            self.assertTrue(ctrl.go_back())
            self.assertEqual(exe.clicks, [(8, 856), (918, 138)])

    def test_console_open_overrides_allow_gotobox_nav_and_blocks_go_back(self) -> None:
        with use_language("it"):
            ctrl, exe, _sink = self._build_controller(
                _make_snapshot("gotobox", _gotobox_widgets(), console_open=True)
            )
            self.assertTrue(ctrl.is_editing_text())
            self.assertTrue(ctrl.is_editing_text(allow_gotobox_nav=True))
            self.assertFalse(ctrl.go_back())
            self.assertEqual(exe.clicks, [])

    def test_buried_gotobox_yields_to_higher_z_planet_and_situation_log(self) -> None:
        prov = OldGuiMemoryProvider(reader=None, schema=load_oldgui_schema())  # type: ignore[arg-type]
        maingui = WindowSnapshot("maingui", "interface/main.gui", 0x100, "maingui", True, True, False, 507, ())
        gotobox = WindowSnapshot("gotobox", "interface/gotobox.gui", 0x200, "gotobox", True, True, False, 201, ())
        planet = WindowSnapshot("planet_view", "interface/planet_view.gui", 0x300, "planet_view", True, True, False, 438, ())
        sitlog = WindowSnapshot("situation_log", "interface/situation_log.gui", 0x400, "situation_log", True, True, False, 451, ())

        active, _ = prov._apply_active_and_coverage([maingui, gotobox, planet, sitlog])
        self.assertEqual(active, "situation_log")

        active, _ = prov._apply_active_and_coverage([maingui, gotobox, planet])
        self.assertEqual(active, "planet_view")

        active, _ = prov._apply_active_and_coverage([maingui, gotobox])
        self.assertEqual(active, "gotobox")

    def test_topmost_gotobox_beats_lower_z_fleet_view(self) -> None:
        prov = OldGuiMemoryProvider(reader=None, schema=load_oldgui_schema())  # type: ignore[arg-type]
        maingui = WindowSnapshot("maingui", "interface/main.gui", 0x100, "maingui", True, True, False, 273, ())
        fleet = WindowSnapshot("fleet_view", "interface/fleet_view.gui", 0x200, "fleet_view", True, True, False, 200, ())
        gotobox = WindowSnapshot("gotobox", "interface/gotobox.gui", 0x300, "gotobox", True, True, False, 217, ())

        active, _ = prov._apply_active_and_coverage([maingui, fleet, gotobox])
        self.assertEqual(active, "gotobox")


if __name__ == "__main__":
    unittest.main()
