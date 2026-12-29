"""Lotto 12C (v1.3.0) tests: native tooltip reading (Smart Hover), clipping guard, bindings, governance."""

from __future__ import annotations

import pathlib
import sys
import unittest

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
from stellaris_core.version import ADDON_VERSION


class _Sink:
    def __init__(self) -> None:
        self.spoken: list[str] = []

    def speak(self, text: str, interrupt: bool = False) -> None:
        self.spoken.append(text)

    def cancel(self) -> None:
        pass

    def tone(self, hz: float, duration_ms: int, volume: int = 24) -> None:
        pass


class _HoverExec:
    def __init__(self, ok: bool = True) -> None:
        self.hovers: list[tuple[int, int]] = []
        self.ok = ok

    def hover_client(self, x: int, y: int, *, wait_s: float = 0.45, on_ready=None) -> tuple[bool, str]:
        self.hovers.append((x, y))
        if on_ready is not None:
            on_ready(self.ok, "ok" if self.ok else "not_fg")
        return (True, "ok")

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        return (True, "ok")

    def send_escape(self) -> tuple[bool, str]:
        return (True, "ok")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        return (True, "ok")


class _TTProvider:
    def __init__(self, snap: ProbeSnapshot, tooltip: str) -> None:
        self.snap = snap
        self.tooltip = tooltip

    def read_snapshot(self) -> ProbeSnapshot:
        return self.snap

    def read_active_tooltip(self) -> str:
        return self.tooltip


def _win_with_btn(clipped: bool = False) -> ProbeSnapshot:
    btn = RawWidgetNode(
        address=0x5000,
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
        rect=GuiRect(300.0, 50.0, 60.0, 30.0, ScreenPoint(346, 71)),
        container_path="maingui/alerts/alert_0",
        clipped=clipped,
    )
    win = WindowSnapshot("maingui", "interface/main.gui", 0x1000, "maingui", True, True, True, 10, (btn,))
    return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 100, "4.6.2", "maingui", 0, None, (win,), 1.0)


class TestLotto12CNativeTooltips(unittest.TestCase):
    def test_smart_hover_reads_tooltip_and_records_history(self) -> None:
        sink = _Sink()
        ex = _HoverExec(ok=True)
        prov = _TTProvider(_win_with_btn(clipped=False), "Minerali Quantità: 200/15000 Entrate Mensili: +16.37")
        ctrl = AccessibilityController(provider=prov, executor=ex, speech=SpeechPipeline(sink=sink))
        ctrl.poll_once()
        # Move to alert button
        while ctrl.navigation.current_item() and "Ricerca Fisica" not in ctrl.navigation.current_item().label:
            ctrl.navigate_next()
        ctrl.read_current_tooltip()
        self.assertEqual(ex.hovers, [(346, 71)])
        self.assertIn("Minerali Quantità", sink.spoken[-1])
        self.assertGreaterEqual(len(ctrl.feed_history), 1)

    def test_tooltip_refuses_hover_on_clipped_item(self) -> None:
        sink = _Sink()
        ex = _HoverExec(ok=True)
        btn = RawWidgetNode(
            address=0x5100,
            name="background",
            kind=WidgetKind.BUTTON,
            text="Stazione Sole",
            visible=True,
            enabled=True,
            transparent=False,
            checked=None,
            focused=False,
            covered=False,
            z_index=10,
            rect=GuiRect(1100.0, 610.0, 120.0, 28.0, ScreenPoint(1160, 624)),
            container_path="outliner/tab_0/list/row_0/list/row_0/background",
            clipped=True,
            scroll_container_point=ScreenPoint(1182, 366),
            scroll_direction=1,
        )
        win = WindowSnapshot("outliner", "interface/outliner.gui", 0x1100, "outliner", True, True, True, 10, (btn,))
        snap = ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 100, "4.6.2", "outliner", 0, None, (win,), 1.0)
        prov = _TTProvider(snap, "Should not be read")
        ctrl = AccessibilityController(provider=prov, executor=ex, speech=SpeechPipeline(sink=sink))
        ctrl.poll_once()
        while ctrl.navigation.current_item() and "Stazione Sole" not in ctrl.navigation.current_item().label:
            ctrl.navigate_next()
        ctrl.read_current_tooltip()
        self.assertEqual(ex.hovers, [])
        self.assertIn("fuori dall'area visibile", sink.spoken[-1].lower())

    def test_tooltip_empty_and_bindings_and_governance(self) -> None:
        sink = _Sink()
        ex = _HoverExec(ok=True)
        prov = _TTProvider(_win_with_btn(clipped=False), "")
        ctrl = AccessibilityController(provider=prov, executor=ex, speech=SpeechPipeline(sink=sink))
        ctrl.poll_once()
        while ctrl.navigation.current_item() and "Ricerca Fisica" not in ctrl.navigation.current_item().label:
            ctrl.navigate_next()
        ctrl.read_current_tooltip()
        self.assertIn("Nessun tooltip disponibile", sink.spoken[-1])

        router_src = (_APPMODULES / "stellaris.py").read_text(encoding="utf-8")
        self.assertLessEqual(len(router_src.splitlines()), 250)
        self.assertIn('"kb:NVDA+d"', router_src)
        self.assertIn('"kb:alt+shift+d"', router_src)
        self.assertIn('"kb:numpadMultiply"', router_src)
        self.assertIn('"kb:NVDA+shift+d"', router_src)
        self.assertIn("NVDA D", format_global_help_text())
        self.assertRegex(ADDON_VERSION, r"^\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
