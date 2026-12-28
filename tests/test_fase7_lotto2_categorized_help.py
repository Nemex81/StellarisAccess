"""Unit tests for Fase 7 Lotto 2: two-level categorized General Help (NVDA+H / Alt+H)."""

from __future__ import annotations

import pathlib
import sys
import unittest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

from stellaris_core import i18n
from stellaris_core.controller import AccessibilityController
from stellaris_core.help_catalog import (
    build_global_help_categories,
    build_global_help_categories_view,
    build_global_help_category_view,
)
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


class _MemSpeechSink:
    def __init__(self) -> None:
        self.spoken: list[str] = []
        self.beeps: list[float] = []

    def speak(self, text: str, *, interrupt: bool = True, braille: bool = True) -> None:
        self.spoken.append(text)

    def tone(self, freq_hz: float, duration_ms: int, volume: int = 25) -> None:
        self.beeps.append(freq_hz)

    def cancel(self) -> None:
        pass


class _StubProvider:
    def __init__(self, snap: ProbeSnapshot) -> None:
        self._snap = snap

    def read_snapshot(self) -> ProbeSnapshot:
        return self._snap


class _StubExecutor:
    def __init__(self) -> None:
        self.clicks: list[tuple[int, int]] = []
        self.keys: list[int] = []

    def click_client(self, x: int, y: int, **_kw) -> tuple[bool, str]:
        self.clicks.append((x, y))
        return (True, "ok")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        self.keys.append(vk)
        return (True, "ok")


def _make_ctrl() -> tuple[AccessibilityController, _MemSpeechSink, _StubExecutor]:
    vp = ViewportInfo(1280, 720, 1.0, 1.0, 1280, 720, 0, 0)
    win = WindowSnapshot(
        "frontendgui",
        "interface/frontend.gui",
        0x1000,
        "frontendgui",
        True,
        True,
        True,
        10,
        (
            RawWidgetNode(
                0x2000,
                "start_game",
                WidgetKind.BUTTON,
                "Nuova Partita",
                True,
                True,
                False,
                None,
                False,
                False,
                10,
                GuiRect(100, 100, 200, 40, ScreenPoint(200, 120)),
                "frontendgui/start_game",
            ),
        ),
    )
    snap = ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 100, "4.6.2", "frontendgui", 0, vp, (win,), 1.0, {})
    sink = _MemSpeechSink()
    ex = _StubExecutor()
    ctrl = AccessibilityController(
        provider=_StubProvider(snap),
        executor=ex,
        speech=SpeechPipeline(sink=sink),
        settings=AddonSettings(language="it", announce_control_hints=False),
    )
    ctrl.poll_once()
    sink.spoken.clear()
    return (ctrl, sink, ex)


class TestFase7Lotto2CategorizedHelp(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_categories_view_counts_it_and_en(self) -> None:
        i18n.set_language("it")
        cats = build_global_help_categories()
        cview = build_global_help_categories_view()
        self.assertEqual(cview.view_id, "help:global")
        self.assertEqual(cview.focus_key, "help:global:categories")
        self.assertEqual(len(cview.items), len(cats))
        for cat, item in zip(cats, cview.items):
            self.assertEqual(item.item_id, f"help:cat:{cat.key}")
            self.assertEqual(item.label, cat.title)
            self.assertIn(str(len(cat.entries)), item.value)
            self.assertTrue(item.announce_value)
            desc = item.describe(1, len(cview.items))
            self.assertIn(cat.title, desc)
            self.assertIn(f"{len(cat.entries)} comandi", desc)

        i18n.set_language("en")
        cview_en = build_global_help_categories_view()
        self.assertIn("commands", cview_en.items[0].value)
        self.assertIn("categories", cview_en.subtitle.lower())
        cat_en = build_global_help_category_view("controls")
        self.assertIsNotNone(cat_en)
        self.assertEqual(cat_en.focus_key, "help:global:cat:controls")
        self.assertIn("General Help:", cat_en.title)

    def test_navigation_enter_exit_backspace_escape_and_no_submenu(self) -> None:
        ctrl, sink, ex = _make_ctrl()
        # Outside help: Backspace MUST pass through to game (returns False).
        self.assertFalse(ctrl.handle_backspace())

        # Open General Help -> lands on categories list.
        ctrl.toggle_global_help()
        self.assertEqual(ctrl.help_mode, "global")
        self.assertEqual(ctrl.navigation.current_view.focus_key, "help:global:categories")
        self.assertEqual(ctrl.navigation.current_item().item_id, "help:cat:navigation")

        # Left on categories stays on categories and explains how to close.
        sink.spoken.clear()
        ctrl.adjust_prev()
        self.assertEqual(ctrl.navigation.current_view.focus_key, "help:global:categories")
        self.assertTrue(any("elenco categorie" in s.lower() for s in sink.spoken))

        # Down moves to 2nd category (controls), Right enters it.
        ctrl.navigate_next()
        self.assertEqual(ctrl.navigation.current_item().item_id, "help:cat:controls")
        sink.spoken.clear()
        ctrl.adjust_next()
        self.assertEqual(ctrl.navigation.current_view.focus_key, "help:global:cat:controls")
        self.assertEqual(ctrl.navigation.current_index, 0)
        self.assertTrue(any("Controlli, Selettori e Testo" in s for s in sink.spoken))

        # Up/Down browses inside category; Right stays on same item and announces no submenu.
        ctrl.navigate_next()
        cur_id = ctrl.navigation.current_item().item_id
        sink.spoken.clear()
        ctrl.adjust_next()
        self.assertEqual(ctrl.navigation.current_view.focus_key, "help:global:cat:controls")
        self.assertEqual(ctrl.navigation.current_item().item_id, cur_id)
        self.assertTrue(any("nessun sottomenù disponibile" in s.lower() for s in sink.spoken))

        # Left exits category and restores exact focus on help:cat:controls.
        sink.spoken.clear()
        ctrl.adjust_prev()
        self.assertEqual(ctrl.navigation.current_view.focus_key, "help:global:categories")
        self.assertEqual(ctrl.navigation.current_item().item_id, "help:cat:controls")

        # Enter opens category again; Backspace returns to categories on same category.
        ctrl.activate_current()
        self.assertEqual(ctrl.navigation.current_view.focus_key, "help:global:cat:controls")
        self.assertTrue(ctrl.handle_backspace())
        self.assertEqual(ctrl.navigation.current_view.focus_key, "help:global:categories")
        self.assertEqual(ctrl.navigation.current_item().item_id, "help:cat:controls")

        # Backspace from categories closes help and restores frontendgui.
        self.assertTrue(ctrl.handle_backspace())
        self.assertEqual(ctrl.help_mode, "")
        self.assertEqual(ctrl.navigation.current_view.view_id, "frontendgui")
        self.assertEqual(ex.clicks, [])

        # Re-open, enter category, Escape returns to categories, Escape closes.
        ctrl.toggle_global_help()
        ctrl.navigate_next()
        ctrl.activate_current()
        self.assertTrue(ctrl.go_back())
        self.assertEqual(ctrl.navigation.current_view.focus_key, "help:global:categories")
        self.assertTrue(ctrl.go_back())
        self.assertEqual(ctrl.help_mode, "")
        self.assertEqual(ctrl.navigation.current_view.view_id, "frontendgui")

    def test_language_switch_preserves_open_category(self) -> None:
        ctrl, _sink, _ex = _make_ctrl()
        ctrl.toggle_global_help()
        ctrl.navigate_next()
        ctrl.activate_current()
        self.assertEqual(ctrl.navigation.current_view.focus_key, "help:global:cat:controls")
        ctrl.apply_settings(AddonSettings(language="en", announce_control_hints=False), rebuild_view=True)
        self.assertEqual(ctrl.help_mode, "global")
        self.assertEqual(ctrl.navigation.current_view.focus_key, "help:global:cat:controls")
        self.assertIn("General Help:", ctrl.navigation.current_view.title)

    def test_file_size_invariants(self) -> None:
        st_lines = len((_ROOT / "addon" / "appModules" / "stellaris.py").read_text(encoding="utf-8").splitlines())
        ct_lines = len((_ROOT / "addon" / "appModules" / "stellaris_core" / "controller.py").read_text(encoding="utf-8").splitlines())
        hi_lines = len((_ROOT / "addon" / "appModules" / "stellaris_core" / "locales" / "help_it.py").read_text(encoding="utf-8").splitlines())
        he_lines = len((_ROOT / "addon" / "appModules" / "stellaris_core" / "locales" / "help_en.py").read_text(encoding="utf-8").splitlines())
        self.assertLessEqual(st_lines, 250)
        self.assertLess(ct_lines, 1500)
        self.assertLess(hi_lines, 800)
        self.assertLess(he_lines, 800)


if __name__ == "__main__":
    unittest.main()
