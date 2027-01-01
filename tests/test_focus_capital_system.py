"""Unit tests for the quick 'Focus Capital Star System' shortcut."""

from __future__ import annotations

import pathlib
import sys
import unittest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

from stellaris_core import i18n
from stellaris_core.atlas_flow import VK_HOME
from stellaris_core.controller import AccessibilityController
from stellaris_core.galaxy_atlas import GalaxySnapshot, GalaxyStatus, StarSystemNode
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
from stellaris_platform import numpad_keymap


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


class _RecordingExecutor:
    def __init__(self, *, ok: bool = True, reason: str = "ok") -> None:
        self.clicks: list[tuple[int, int]] = []
        self.vks: list[int] = []
        self._ok = ok
        self._reason = reason

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        self.clicks.append((x, y))
        return (self._ok, self._reason)

    def send_escape(self) -> tuple[bool, str]:
        return (self._ok, self._reason)

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        self.vks.append(vk)
        return (self._ok, self._reason)


class _FixedProvider:
    def __init__(self, snap: ProbeSnapshot) -> None:
        self._snap = snap

    def read_snapshot(self) -> ProbeSnapshot:
        return self._snap


class _FixedGalaxyProvider:
    def __init__(self, gsnap: GalaxySnapshot | None) -> None:
        self._gsnap = gsnap
        self.calls = 0

    def read_galaxy_snapshot(self) -> GalaxySnapshot:
        self.calls += 1
        if self._gsnap is None:
            raise RuntimeError("boom")
        return self._gsnap


def _make_galaxy_snapshot(capital_name: str = "Sol") -> GalaxySnapshot:
    node = StarSystemNode(
        system_id=10,
        name=capital_name,
        x=0.0,
        y=0.0,
        star_class="G",
        intel_level=3,
        owner_country_id=1,
        owner_name="UNE",
        transit_status="open",
        surveyed_count=10,
        total_bodies=10,
        bodies_hidden_by_intel=False,
        hyperlanes=(),
        bodies=(),
    )
    return GalaxySnapshot(
        status=GalaxyStatus.READY,
        reason="ok",
        campaign_key="test_camp",
        player_country_id=1,
        player_name="UNE",
        capital_system_id=10,
        total_galaxy_systems=100,
        systems=(node,),
    )


def _make_ingame_snap(*, include_home_button: bool = True, home_enabled: bool = True) -> ProbeSnapshot:
    vp = ViewportInfo(1536, 864, 1.0, 1.0, 1536, 864, 0, 0)
    date_w = RawWidgetNode(
        1,
        "time",
        WidgetKind.TEXT,
        "2210.09.29",
        True,
        True,
        False,
        None,
        False,
        False,
        10,
        GuiRect(1300, 10, 120, 20, ScreenPoint(1360, 20)),
        "maingui/time_window/time",
    )
    main_win = WindowSnapshot("maingui", "interface/main.gui", 0x1000, "maingui", True, True, True, 10, (date_w,))
    bottom_widgets: list[RawWidgetNode] = []
    if include_home_button:
        bottom_widgets.append(
            RawWidgetNode(
                2,
                "home_button",
                WidgetKind.BUTTON,
                "",
                True,
                home_enabled,
                False,
                None,
                False,
                False,
                20,
                GuiRect(1194, 819, 84, 53, ScreenPoint(1236, 846)),
                "main_bottom/toolbar/home_button",
            )
        )
    bottom_win = WindowSnapshot(
        "main_bottom",
        "interface/main_bottom.gui",
        0x2000,
        "main_bottom",
        True,
        True,
        False,
        20,
        tuple(bottom_widgets),
    )
    return ProbeSnapshot(
        ProviderStatus.READY,
        "ok",
        1.0,
        1,
        "4.6.2",
        "maingui",
        0,
        vp,
        (main_win, bottom_win),
        0.5,
        {},
    )


def _make_frontend_snap() -> ProbeSnapshot:
    vp = ViewportInfo(1536, 864, 1.0, 1.0, 1536, 864, 0, 0)
    w = RawWidgetNode(
        1,
        "singleplayer",
        WidgetKind.BUTTON,
        "Nuova Partita",
        True,
        True,
        False,
        None,
        False,
        False,
        10,
        GuiRect(100, 100, 180, 40, ScreenPoint(190, 120)),
        "frontendgui/singleplayer",
    )
    win = WindowSnapshot("frontendgui", "interface/frontend.gui", 0x1000, "frontendgui", True, True, True, 10, (w,))
    return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1, "4.6.2", "frontendgui", 0, vp, (win,), 0.5, {})


class TestFocusCapitalSystem(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_clicks_home_button_and_announces_capital_name_it_and_en(self) -> None:
        for lang, expected in (("it", "Sistema capitale in primo piano: Sol."), ("en", "Capital system focused: Sol.")):
            i18n.set_language(lang)
            sink = _MemSink()
            execu = _RecordingExecutor()
            gal = _FixedGalaxyProvider(_make_galaxy_snapshot("Sol"))
            ctrl = AccessibilityController(
                provider=_FixedProvider(_make_ingame_snap(include_home_button=True)),
                executor=execu,
                speech=SpeechPipeline(sink=sink),
                galaxy_provider=gal,
                settings=AddonSettings(language=lang),
            )
            ctrl.poll_once()
            sink.spoken.clear()
            sink.tones.clear()

            ctrl.focus_capital_system()

            self.assertEqual(execu.clicks, [(1236, 846)])
            self.assertEqual(execu.vks, [])
            self.assertIn(expected, sink.spoken)
            self.assertTrue(sink.tones)

    def test_falls_back_to_vk_home_when_home_button_missing(self) -> None:
        i18n.set_language("it")
        sink = _MemSink()
        execu = _RecordingExecutor()
        ctrl = AccessibilityController(
            provider=_FixedProvider(_make_ingame_snap(include_home_button=False)),
            executor=execu,
            speech=SpeechPipeline(sink=sink),
            galaxy_provider=_FixedGalaxyProvider(None),
            settings=AddonSettings(language="it"),
        )
        ctrl.poll_once()
        sink.spoken.clear()

        ctrl.focus_capital_system()

        self.assertEqual(execu.clicks, [])
        self.assertEqual(execu.vks, [VK_HOME])
        self.assertEqual(VK_HOME, 0x24)
        self.assertIn("Sistema capitale in primo piano.", sink.spoken)

    def test_closes_active_virtual_overlays_before_jumping(self) -> None:
        i18n.set_language("it")
        sink = _MemSink()
        execu = _RecordingExecutor()
        ctrl = AccessibilityController(
            provider=_FixedProvider(_make_ingame_snap(include_home_button=True)),
            executor=execu,
            speech=SpeechPipeline(sink=sink),
            galaxy_provider=_FixedGalaxyProvider(_make_galaxy_snapshot("Terra")),
            settings=AddonSettings(language="it"),
        )
        ctrl.poll_once()
        ctrl._help_mode = "global"
        ctrl._atlas_mode = "overview"
        ctrl._outliner_mode = True
        ctrl._system_bodies_mode = True
        ctrl._empire_menu_mode = True
        sink.spoken.clear()

        ctrl.focus_capital_system()

        self.assertEqual(ctrl._help_mode, "")
        self.assertEqual(ctrl._atlas_mode, "")
        self.assertFalse(ctrl._outliner_mode)
        self.assertFalse(ctrl._system_bodies_mode)
        self.assertIsNone(ctrl._system_bodies_return_view)
        self.assertFalse(ctrl._empire_menu_mode)
        self.assertIsNone(ctrl._empire_menu_return_view)
        self.assertEqual(execu.clicks, [(1236, 846)])
        self.assertIn("Sistema capitale in primo piano: Terra.", sink.spoken)

    def test_blocks_outside_game_with_explicit_announcement(self) -> None:
        i18n.set_language("it")
        sink = _MemSink()
        execu = _RecordingExecutor()
        ctrl = AccessibilityController(
            provider=_FixedProvider(_make_frontend_snap()),
            executor=execu,
            speech=SpeechPipeline(sink=sink),
            settings=AddonSettings(language="it"),
        )
        ctrl.poll_once()
        sink.spoken.clear()
        sink.tones.clear()

        ctrl.focus_capital_system()

        self.assertEqual(execu.clicks, [])
        self.assertEqual(execu.vks, [])
        self.assertIn("Il salto al sistema capitale è disponibile solo in partita.", sink.spoken)
        self.assertTrue(sink.tones)

    def test_router_gestures_numpad_binding_and_line_cap(self) -> None:
        router = (_ROOT / "addon" / "appModules" / "stellaris.py").read_text(encoding="utf-8")
        lines = router.splitlines()
        self.assertLessEqual(len(lines), 250)
        self.assertIn("def script_focusCapitalSystem(", router)
        for gesture in ("kb:alt+home", "kb:alt+shift+c", "kb:NVDA+shift+home"):
            self.assertIn(gesture, router)
        self.assertEqual(numpad_keymap.NUMPAD_GESTURE_MAP.get("kb:nvda+numpadEnter"), "focusCapitalSystem")


if __name__ == "__main__":
    unittest.main()
