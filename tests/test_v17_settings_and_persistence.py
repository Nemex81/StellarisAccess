"""v1.7.0 Lotto 1 tests: AddonSettings, NVDA config persistence, speech/executor/logger/controller hooks."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

_ADDON_MODS = Path(__file__).resolve().parent.parent / "addon" / "appModules"
if str(_ADDON_MODS) not in sys.path:
    sys.path.insert(0, str(_ADDON_MODS))

from stellaris_core.announcement_feed import FeedVerbosity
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
from stellaris_core.settings_model import (
    AddonSettings,
    DEFAULT_SETTINGS,
    coerce_settings,
    normalize_language_code,
)
from stellaris_core.speech_pipeline import SpeechPipeline
from stellaris_core.views.models import VirtualItem, VirtualItemKind
from stellaris_platform.action_executor import Win32ActionExecutor
from stellaris_platform.nvda_settings import CONFIG_SECTION, NvdaSettingsManager
from stellaris_platform.nvda_speech import NvdaSpeechSink
from stellaris_platform.runtime_logger import RuntimeFileLogger, RuntimeLogLevel
from stellaris_platform.settings_dialog import collect_settings_from_values


class _FakeConf(dict):
    def __init__(self) -> None:
        super().__init__()
        self.spec: dict = {}


class _FakeProfileAction:
    def __init__(self) -> None:
        self.handlers: list = []

    def register(self, fn) -> None:
        self.handlers.append(fn)

    def unregister(self, fn) -> None:
        self.handlers = [h for h in self.handlers if h is not fn]

    def notify(self, **kwargs) -> None:
        for h in list(self.handlers):
            h(**kwargs)


class _Sink:
    def __init__(self) -> None:
        self.spoken: list[str] = []
        self.tones: list[tuple[float, int, int]] = []

    def speak(self, text: str, interrupt: bool = True) -> None:
        self.spoken.append(text)

    def cancel(self) -> None:
        pass

    def tone(self, hz: float, duration_ms: int, volume: int = 28) -> None:
        self.tones.append((hz, duration_ms, volume))


class _FakeExec:
    def __init__(self) -> None:
        self.park_calls: list[tuple[bool, tuple[int, int] | None]] = []
        self.edge_calls: int = 0
        self.hover_waits: list[float] = []

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        return (True, "ok")

    def send_escape(self) -> tuple[bool, str]:
        return (True, "ok")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        return (True, "ok")

    def park_cursor(self, *, force: bool = False, avoid_pt=None) -> tuple[bool, str]:
        self.park_calls.append((force, avoid_pt))
        return (True, "parked")

    def park_if_on_edge(self) -> tuple[bool, str]:
        self.edge_calls += 1
        return (True, "parked")

    def hover_client(self, x: int, y: int, *, wait_s: float = 0.45, on_ready=None) -> tuple[bool, str]:
        self.hover_waits.append(wait_s)
        if on_ready is not None:
            on_ready(True, "ok")
        return (True, "ok")


class _FakeProvider:
    def __init__(self, snap: ProbeSnapshot, tooltip: str = "Suggerimento prova") -> None:
        self.snap = snap
        self.tooltip = tooltip

    def read_snapshot(self) -> ProbeSnapshot:
        return self.snap

    def read_active_tooltip(self) -> str:
        return self.tooltip


def _sample_snapshot(win_name: str = "frontendgui") -> ProbeSnapshot:
    btn = RawWidgetNode(
        address=0x1001,
        name="settings",
        kind=WidgetKind.BUTTON,
        text="Impostazioni",
        visible=True,
        enabled=True,
        transparent=False,
        checked=None,
        focused=False,
        covered=False,
        z_index=10,
        rect=GuiRect(10.0, 20.0, 100.0, 30.0, ScreenPoint(60, 35)),
        container_path=f"{win_name}/menu/buttons/settings_container/settings",
    )
    win = WindowSnapshot(
        name=win_name,
        template_name=win_name,
        address=0x2000,
        source=win_name,
        visible=True,
        enabled=True,
        active=True,
        z_index=10,
        widgets=(btn,),
    )
    return ProbeSnapshot(
        status=ProviderStatus.READY,
        reason="ok",
        timestamp=1.0,
        process_id=1,
        build_version="4.6.2",
        active_window_name=win_name,
        focused_widget_addr=0,
        viewport=None,
        windows=(win,),
        read_duration_ms=1.0,
    )


class TestV17SettingsAndPersistence(unittest.TestCase):
    def test_coerce_settings_fail_closed_and_clamping(self) -> None:
        s = coerce_settings(
            {
                "language": "fr",
                "feed_verbosity": "LOUD",
                "announce_position": "no",
                "braille_enabled": 0,
                "earcons_enabled": "true",
                "earcon_volume": 999,
                "auto_park_enabled": "off",
                "tooltip_wait_ms": 10,
                "poll_interval_ms": 230,
                "log_level": "verbose",
            }
        )
        self.assertEqual(s.language, "auto")
        self.assertEqual(s.feed_verbosity, "standard")
        self.assertFalse(s.announce_position)
        self.assertFalse(s.braille_enabled)
        self.assertTrue(s.earcons_enabled)
        self.assertEqual(s.earcon_volume, 40)
        self.assertFalse(s.auto_park_enabled)
        self.assertEqual(s.tooltip_wait_ms, 350)
        self.assertEqual(s.poll_interval_ms, 200)
        self.assertEqual(s.log_level, "light")
        self.assertEqual(coerce_settings(None), DEFAULT_SETTINGS)
        self.assertEqual(normalize_language_code("it_IT"), "it")
        self.assertEqual(normalize_language_code("en_US"), "en")
        self.assertEqual(normalize_language_code("de"), "en")
        self.assertEqual(collect_settings_from_values({"earcon_volume": 27}).earcon_volume, 25)

    def test_nvda_settings_manager_persistence_and_profile_switch(self) -> None:
        conf = _FakeConf()
        action = _FakeProfileAction()
        mgr = NvdaSettingsManager(
            conf_obj=conf,
            nvda_lang_getter=lambda: "en_GB",
            profile_switch_action=action,
        )
        self.assertIn(CONFIG_SECTION, conf.spec)
        self.assertEqual(mgr.resolve_language(DEFAULT_SETTINGS), "en")
        self.assertEqual(mgr.resolve_language(DEFAULT_SETTINGS.with_field("language", "it")), "it")

        saved = mgr.save(AddonSettings(language="it", feed_verbosity="essential", earcon_volume=35, log_level="debug"))
        self.assertEqual(saved.earcon_volume, 35)
        self.assertEqual(mgr.load().feed_verbosity, "essential")
        self.assertEqual(mgr.update_field("announce_position", False).announce_position, False)

        seen: list[AddonSettings] = []
        self.assertTrue(mgr.subscribe_profile_switch(seen.append))
        conf[CONFIG_SECTION]["earcon_volume"] = 15
        action.notify(prevConf=conf)
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].earcon_volume, 15)

        mgr.close()
        self.assertEqual(len(action.handlers), 0)
        action.notify(prevConf=conf)
        self.assertEqual(len(seen), 1)

    def test_nvda_speech_sink_earcons_volume_and_braille(self) -> None:
        sink = NvdaSpeechSink()
        beeps: list[tuple] = []
        braille_msgs: list[str] = []
        fake_tones = types.SimpleNamespace(beep=lambda hz, ms, left=0, right=0: beeps.append((hz, ms, left, right)))
        fake_handler = types.SimpleNamespace(enabled=True, message=lambda msg: braille_msgs.append(msg))
        fake_braille = types.SimpleNamespace(handler=fake_handler)
        with (
            patch("stellaris_platform.nvda_speech._nvda_tones", fake_tones),
            patch("stellaris_platform.nvda_speech._nvda_braille", fake_braille),
            patch("stellaris_platform.nvda_speech._is_braille_speech_mode", return_value=False),
        ):
            sink.configure(earcons_enabled=False, earcon_volume=30, braille_enabled=False)
            sink.tone(520.0, 25, volume=24)
            sink._emit_braille("ciao", interrupt=True)
            self.assertEqual(beeps, [])
            self.assertEqual(braille_msgs, [])

            sink.configure(earcons_enabled=True, earcon_volume=40, braille_enabled=True)
            sink.tone(520.0, 25, volume=24)
            sink._emit_braille("ciao", interrupt=True)
            self.assertEqual(len(beeps), 1)
            self.assertEqual(beeps[0][2], 38)
            self.assertEqual(braille_msgs, ["ciao"])

            sink.configure(earcons_enabled=True, earcon_volume=10, braille_enabled=True)
            sink.tone(520.0, 25, volume=24)
            self.assertEqual(beeps[1][2], 10)

    def test_runtime_logger_use_config_file_false_ignores_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg_file = tmp_path / "logger_config.json"
            cfg_file.write_text('{"level": "debug"}', encoding="utf-8")
            logger = RuntimeFileLogger(log_dir=tmp_path, default_level="light", use_config_file=False)
            try:
                self.assertEqual(logger.level, RuntimeLogLevel.LIGHT)
                logger.set_level("debug")
                self.assertEqual(logger.level, RuntimeLogLevel.DEBUG)
                # Separate standalone logger reading json must remain untouched if json started light
                cfg_file.write_text('{"level": "light"}', encoding="utf-8")
                logger.set_level("debug")
                self.assertIn("light", cfg_file.read_text(encoding="utf-8"))
            finally:
                logger.close()

    def test_virtual_item_describe_include_position(self) -> None:
        item = VirtualItem(
            item_id="btn:1",
            label="Gioca",
            value="",
            kind=VirtualItemKind.BUTTON,
            enabled=True,
            checked=None,
            focused=False,
            section="Menu",
            target_point=ScreenPoint(10, 10),
        )
        self.assertEqual(item.describe(2, 5), "Gioca, pulsante, 2 di 5")
        self.assertEqual(item.describe(2, 5, include_position=False), "Gioca, pulsante")

    def test_controller_autopark_sites_tooltip_wait_and_bidirectional_sync(self) -> None:
        changes: list[tuple[str, object]] = []
        sink = _Sink()
        ex = _FakeExec()
        prov = _FakeProvider(_sample_snapshot("frontendgui"))
        logger = RuntimeFileLogger(enabled=False)
        ctrl = AccessibilityController(
            provider=prov,
            executor=ex,
            speech=SpeechPipeline(sink=sink),
            logger=logger,
            settings=AddonSettings(
                auto_park_enabled=False,
                announce_position=False,
                tooltip_wait_ms=750,
            ),
            on_setting_changed=lambda k, v: changes.append((k, v)),
        )
        ctrl.poll_once()
        # All 3 automatic park sites must be skipped when auto_park_enabled=False
        self.assertEqual(ex.park_calls, [])
        self.assertFalse(ctrl.park_cursor_if_on_edge())
        self.assertEqual(ex.edge_calls, 0)
        ctrl.read_current_tooltip()
        self.assertEqual(ex.hover_waits, [0.75])
        self.assertEqual(ex.park_calls, [])

        # Manual park_cursor MUST still run even when auto_park_enabled=False
        self.assertTrue(ctrl.park_cursor())
        self.assertEqual(ex.park_calls, [(True, None)])

        # announce_position=False respected in navigation announcements
        ctrl.read_current()
        self.assertNotIn("1 di 1", sink.spoken[-1])

        # Bidirectional sync on verbosity cycle
        new_verb = ctrl.cycle_feed_verbosity()
        self.assertEqual(new_verb, FeedVerbosity.ESSENTIAL)
        self.assertIn(("feed_verbosity", "essential"), changes)

        # Re-enabling auto_park resumes edge and post-tooltip parking
        ctrl.apply_settings(ctrl.settings.with_field("auto_park_enabled", True))
        self.assertTrue(ctrl.park_cursor_if_on_edge())
        self.assertEqual(ex.edge_calls, 1)
        ctrl.read_current_tooltip()
        self.assertEqual(len(ex.park_calls), 2)

        # Bidirectional sync on log level toggle with active temp logger
        with tempfile.TemporaryDirectory() as tmp:
            active_logger = RuntimeFileLogger(log_dir=tmp, default_level="light", use_config_file=False)
            try:
                ctrl2 = AccessibilityController(
                    provider=prov,
                    executor=ex,
                    speech=SpeechPipeline(sink=sink),
                    logger=active_logger,
                    settings=DEFAULT_SETTINGS,
                    on_setting_changed=lambda k, v: changes.append((k, v)),
                )
                self.assertEqual(ctrl2.toggle_log_level(), "debug")
                self.assertIn(("log_level", "debug"), changes)
            finally:
                active_logger.close()

    def test_executor_auto_park_flag(self) -> None:
        ex = Win32ActionExecutor(pid_getter=lambda: 0)
        self.assertTrue(ex._auto_park_enabled)
        ex.set_auto_park_enabled(False)
        self.assertFalse(ex._auto_park_enabled)
        ex.set_auto_park_enabled(True)
        self.assertTrue(ex._auto_park_enabled)
