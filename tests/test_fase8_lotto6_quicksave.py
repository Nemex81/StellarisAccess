"""Unit tests for Quick Save (Ctrl+S) state machine and confirmation chime."""

from __future__ import annotations

import pathlib
import sys
import unittest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

from stellaris_core import i18n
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
from stellaris_core.settings_model import AddonSettings
from stellaris_core.speech_pipeline import SpeechPipeline


class _MemSink:
    def __init__(self) -> None:
        self.spoken: list[str] = []
        self.tones: list[tuple[float, int, int]] = []

    def speak(self, text: str, interrupt: bool = True) -> None:
        self.spoken.append(text)

    def tone(self, hz: float, duration_ms: int, volume: int = 28) -> None:
        self.tones.append((hz, duration_ms, volume))

    def cancel(self) -> None:
        pass


class _FakeExecutor:
    def __init__(self) -> None:
        self.clicks: list[tuple[int, int]] = []
        self.escapes: int = 0
        self.modifiers_down: bool = False

    def are_modifiers_down(self) -> bool:
        return self.modifiers_down

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        self.clicks.append((x, y))
        return (True, "ok")

    def send_escape(self) -> tuple[bool, str]:
        self.escapes += 1
        return (True, "ok")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        if vk == 0x1B:
            self.escapes += 1
        return (True, "ok")


class _SeqProvider:
    def __init__(self, snaps: list[ProbeSnapshot]) -> None:
        self._snaps = snaps
        self._idx = 0

    def set_snap(self, snap: ProbeSnapshot) -> None:
        self._snaps = [snap]
        self._idx = 0

    def read_snapshot(self) -> ProbeSnapshot:
        return self._snaps[min(self._idx, len(self._snaps) - 1)]


def _w(addr: int, name: str, kind: WidgetKind, text: str = "", x: int = 100, y: int = 100, enabled: bool = True) -> RawWidgetNode:
    return RawWidgetNode(
        addr,
        name,
        kind,
        text,
        True,
        enabled,
        False,
        None,
        False,
        False,
        10,
        GuiRect(x, y, 120, 28, ScreenPoint(x + 60, y + 14)),
        name,
    )


def _snap(name: str, widgets: list[RawWidgetNode]) -> ProbeSnapshot:
    vp = ViewportInfo(1280, 720, 1.0, 1.0, 1280, 720, 0, 0)
    win = WindowSnapshot(name, f"interface/{name}.gui", 0x1000, name, True, True, True, 10, tuple(widgets))
    return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1, "4.6.2", name, 0, vp, (win,), 0.5, {})


class TestFase8Lotto6Quicksave(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def _make_ctrl(self, initial: ProbeSnapshot, *, earcons_enabled: bool = True, clock_box: list[float] | None = None):
        now = clock_box if clock_box is not None else [10.0]
        prov = _SeqProvider([initial])
        ex = _FakeExecutor()
        sink = _MemSink()
        ctrl = AccessibilityController(
            provider=prov,
            executor=ex,
            speech=SpeechPipeline(sink=sink, clock=lambda: now[0]),
            settings=AddonSettings(language="it", earcons_enabled=earcons_enabled, earcon_volume=24),
            clock=lambda: now[0],
        )
        ctrl.poll_once()
        return ctrl, prov, ex, sink, now

    def test_happy_path_from_maingui_with_chime_and_voice(self) -> None:
        main_s = _snap("maingui", [_w(1, "date_text", WidgetKind.TEXT, "2220.01.01")])
        pause_s = _snap("pause_menu", [
            _w(10, "save", WidgetKind.BUTTON, "Salva Partita", x=500, y=150),
            _w(11, "resume", WidgetKind.BUTTON, "Riprendi", x=500, y=450),
        ])
        save_s = _snap("savegame_view", [
            _w(20, "filename_editbox", WidgetKind.EDITBOX, "2220.01.01", x=400, y=120),
            _w(21, "save", WidgetKind.BUTTON, "Salva", x=400, y=200),
            _w(22, "hide", WidgetKind.BUTTON, "Chiudi", x=700, y=100),
        ])
        ctrl, prov, ex, sink, now = self._make_ctrl(main_s)
        ex.modifiers_down = True
        ctrl.trigger_quicksave()
        # Must NOT send Escape while Ctrl is physically held (would trigger Windows Start menu!)
        self.assertEqual(ex.escapes, 0)
        now[0] += 0.3
        ctrl.poll_once()
        self.assertEqual(ex.escapes, 0)
        # Once Ctrl is released, Escape is sent cleanly
        ex.modifiers_down = False
        now[0] += 0.1
        ctrl.poll_once()
        self.assertEqual(ex.escapes, 1)

        prov.set_snap(pause_s)
        now[0] += 0.5
        ctrl.poll_once()
        self.assertEqual(ex.clicks[-1], (560, 164))

        prov.set_snap(save_s)
        now[0] += 0.5
        ctrl.poll_once()
        self.assertEqual(ex.clicks[-1], (460, 214))

        # After settle, closes savegame_view
        now[0] += 1.7
        ctrl.poll_once()
        self.assertEqual(ex.clicks[-1], (760, 114))

        # Back to pause_menu, clicks resume (after min gap)
        prov.set_snap(pause_s)
        now[0] += 0.5
        ctrl.poll_once()
        self.assertEqual(ex.clicks[-1], (560, 464))

        # Back to maingui -> chime + voice confirmation!
        prov.set_snap(main_s)
        now[0] += 0.3
        ctrl.poll_once()
        self.assertGreaterEqual(len(sink.tones), 2)
        self.assertEqual(sink.tones[-2], (587.33, 70, 24))
        self.assertEqual(sink.tones[-1], (880.0, 95, 24))
        self.assertTrue(any("Salvataggio rapido completato: 2220.01.01." in s for s in sink.spoken))
        self.assertFalse(any("Menu di Pausa" in s for s in sink.spoken))
        self.assertFalse(any("Salva Partita" in s for s in sink.spoken))
        self.assertEqual(sink.spoken[-1], "Salvataggio rapido completato: 2220.01.01.")

    def test_blocked_in_frontend_and_ironman(self) -> None:
        fe = _snap("frontendgui", [_w(1, "new_game", WidgetKind.BUTTON, "Nuova Partita")])
        ctrl, _prov, ex, sink, _now = self._make_ctrl(fe)
        ctrl.trigger_quicksave()
        self.assertEqual(ex.escapes, 0)
        self.assertEqual(ex.clicks, [])
        self.assertTrue(any("solo in partita" in s.lower() for s in sink.spoken))
        self.assertEqual(sink.tones[-1][0], 260.0)

        pause_iron = _snap("pause_menu", [
            _w(10, "save", WidgetKind.BUTTON, "Salva Partita", enabled=False),
            _w(11, "resume", WidgetKind.BUTTON, "Riprendi"),
        ])
        ctrl2, _p2, ex2, sink2, _n2 = self._make_ctrl(pause_iron)
        ctrl2.trigger_quicksave()
        self.assertEqual(ex2.clicks, [])
        self.assertTrue(any("ironman" in s.lower() for s in sink2.spoken))

    def test_earcons_disabled_respects_setting(self) -> None:
        save_s = _snap("savegame_view", [
            _w(20, "filename_editbox", WidgetKind.EDITBOX, "TestSave", x=400, y=120),
            _w(21, "save", WidgetKind.BUTTON, "Salva", x=400, y=200),
            _w(22, "hide", WidgetKind.BUTTON, "Chiudi", x=700, y=100),
        ])
        main_s = _snap("maingui", [_w(1, "date_text", WidgetKind.TEXT, "2220.01.01")])
        ctrl, prov, _ex, sink, now = self._make_ctrl(save_s, earcons_enabled=False)
        ctrl.trigger_quicksave()
        prov.set_snap(main_s)
        now[0] += 0.3
        ctrl.poll_once()
        self.assertEqual(sink.tones, [])
        self.assertTrue(any("TestSave" in s for s in sink.spoken))

    def test_timeout_logs_stage_and_view_and_prefers_hw_escape(self) -> None:
        main_s = _snap("maingui", [_w(1, "date_text", WidgetKind.TEXT, "2220.01.01")])
        ctrl, _prov, ex, sink, now = self._make_ctrl(main_s)
        nvda_esc_called = [0]

        def _broken_nvda_esc() -> tuple[bool, str]:
            nvda_esc_called[0] += 1
            return (True, "sent_nvda_gesture(escape)")

        ex.send_escape = _broken_nvda_esc
        ctrl.trigger_quicksave()
        now[0] += 0.3
        ctrl.poll_once()
        # Must use hardware send_key_vk(0x1B), never NVDA gesture sender
        self.assertEqual(ex.escapes, 1)
        self.assertEqual(nvda_esc_called[0], 0)
        # Advance past timeout -> logs stage & view
        now[0] += 5.5
        ctrl.poll_once()
        self.assertTrue(any("timeout" in s.lower() for s in sink.spoken))
        evts = list(ctrl._telemetry._events)
        self.assertTrue(
            any(
                e.get("category") == "quicksave_failed"
                and "stage=wait_pause" in str(e.get("message", ""))
                and "view=maingui" in str(e.get("message", ""))
                for e in evts
            )
        )

    def test_loadgame_view_disambiguates_load_latest_buttons(self) -> None:
        from stellaris_core.views.loadgame_view import build_loadgame_view

        def _rw(addr: int, name: str, kind: WidgetKind, text: str, path: str, y: int) -> RawWidgetNode:
            return RawWidgetNode(addr, name, kind, text, True, True, False, None, False, False, 10, GuiRect(100, y, 120, 28, ScreenPoint(160, y + 14)), path)

        win = WindowSnapshot(
            "loadgame_view",
            "interface/loadgame_view.gui",
            0x2000,
            "loadgame_view",
            True,
            True,
            True,
            50,
            (
                _rw(1, "load_latest", WidgetKind.BUTTON, "Carica Ultimo Salvataggio", "loadgame_view/list/row_0/load_latest", 100),
                _rw(2, "name", WidgetKind.TEXT, "Nazioni Unite della Terra 4", "loadgame_view/list/row_0/name", 100),
                _rw(3, "date", WidgetKind.TEXT, "2221.12.27", "loadgame_view/list/row_0/date", 100),
                _rw(4, "load_latest", WidgetKind.BUTTON, "Carica Ultimo Salvataggio", "loadgame_view/list/row_1/load_latest", 180),
                _rw(5, "name", WidgetKind.TEXT, "Nazioni Unite della Terra 3", "loadgame_view/list/row_1/name", 180),
                _rw(6, "date", WidgetKind.TEXT, "2206.07.01", "loadgame_view/list/row_1/date", 180),
            ),
        )
        vp = ViewportInfo(1280, 720, 1.0, 1.0, 1280, 720, 0, 0)
        snap = ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1, "4.6.2", "loadgame_view", 0, vp, (win,), 0.5, {})
        v = build_loadgame_view(snap, win)
        labels = [i.label for i in v.items if i.item_id.startswith("load_btn:")]
        self.assertEqual(labels, [
            "Carica Ultimo Salvataggio: Nazioni Unite della Terra 4 (2221.12.27)",
            "Carica Ultimo Salvataggio: Nazioni Unite della Terra 3 (2206.07.01)",
        ])


if __name__ == "__main__":
    unittest.main()
