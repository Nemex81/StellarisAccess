"""Unit tests for Fase 8 Lotto A (console guard, async send_key_vk) and Lotto B (NumLock-only 4-level Numpad)."""

from __future__ import annotations

import pathlib
import sys
import types
import unittest
from unittest import mock

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

from stellaris_core import i18n
from stellaris_core.controller import AccessibilityController
from stellaris_core.help_catalog import build_context_help_view, build_global_help_categories
from stellaris_core.locales.help_en import CONTEXT_HINTS_EN, GLOBAL_CATEGORIES_EN
from stellaris_core.locales.help_it import CONTEXT_HINTS_IT, GLOBAL_CATEGORIES_IT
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
from stellaris_core.overlay_flow import guard_console_open, notify_console_nav_passthrough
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


class _DummyExecutor:
    def __init__(self) -> None:
        self.vks: list[int] = []

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        return (True, "ok")

    def send_escape(self) -> tuple[bool, str]:
        return (True, "ok")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        self.vks.append(vk)
        return (True, "ok")


class _FixedProvider:
    def __init__(self, snap: ProbeSnapshot) -> None:
        self._snap = snap

    def read_snapshot(self) -> ProbeSnapshot:
        return self._snap


def _make_snap(*, console_open: bool = False, name: str = "maingui") -> ProbeSnapshot:
    vp = ViewportInfo(1280, 720, 1.0, 1.0, 1280, 720, 0, 0)
    w = RawWidgetNode(1, "date_text", WidgetKind.TEXT, "2220.01.01", True, True, False, None, False, False, 10, GuiRect(10, 10, 80, 20, ScreenPoint(50, 20)), "date_text")
    win = WindowSnapshot(name, f"interface/{name}.gui", 0x1000, name, True, True, True, 10, (w,))
    return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1, "4.6.2", name, 0, vp, (win,), 0.5, {}, console_open=console_open)


class TestFase8LottoAConsoleGuard(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_guard_console_open_clears_overlays_and_speaks(self) -> None:
        now = [100.0]
        sink = _MemSink()
        ctrl = AccessibilityController(
            provider=_FixedProvider(_make_snap(console_open=True)),
            executor=_DummyExecutor(),
            speech=SpeechPipeline(sink=sink, clock=lambda: now[0]),
            settings=AddonSettings(language="it"),
            clock=lambda: now[0],
        )
        ctrl._outliner_mode = True
        ctrl._system_bodies_mode = True
        ctrl._empire_menu_mode = True
        ctrl._atlas_mode = "overview"
        ctrl.poll_once()
        self.assertFalse(ctrl._outliner_mode)
        self.assertFalse(ctrl._system_bodies_mode)
        self.assertFalse(ctrl._empire_menu_mode)
        self.assertEqual(ctrl._atlas_mode, "")

        # Re-dirty and verify guard clears and announces
        ctrl._system_bodies_mode = True
        self.assertTrue(guard_console_open(ctrl))
        self.assertFalse(ctrl._system_bodies_mode)
        self.assertTrue(any("console di debug" in s.lower() for s in sink.spoken))
        self.assertTrue(sink.tones)

    def test_notify_console_nav_passthrough_respects_cooldown(self) -> None:
        now = [50.0]
        sink = _MemSink()
        ctrl = AccessibilityController(
            provider=_FixedProvider(_make_snap(console_open=True)),
            executor=_DummyExecutor(),
            speech=SpeechPipeline(sink=sink, clock=lambda: now[0]),
            settings=AddonSettings(language="it"),
            clock=lambda: now[0],
        )
        ctrl._last_console_open = True
        notify_console_nav_passthrough(ctrl)
        self.assertEqual(len(sink.spoken), 1)
        now[0] += 1.0
        notify_console_nav_passthrough(ctrl)
        self.assertEqual(len(sink.spoken), 1)
        now[0] += 4.0
        notify_console_nav_passthrough(ctrl)
        self.assertEqual(len(sink.spoken), 2)


class TestFase8LottoBNumpadKeymap(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_all_four_levels_defined_and_no_clipboard_enhancement_conflict(self) -> None:
        m = numpad_keymap.NUMPAD_GESTURE_MAP
        self.assertEqual(len(m), 67)
        # No Shift+Numpad bindings allowed (Windows kbdclass NumLock quirk)
        for gesture in m:
            self.assertNotIn("shift", gesture.lower(), f"Forbidden Shift binding: {gesture}")
        # Windows Ctrl+Alt+Del (SAS) safety guard
        self.assertNotIn("kb:control+alt+numpadDecimal", m)
        # Level 1 (14 bindings)
        for k in ("numLockNumpad8", "numLockNumpad2", "numLockNumpad4", "numLockNumpad6", "numLockNumpad7", "numLockNumpad9", "numLockNumpad1", "numLockNumpad3", "numLockNumpad5", "numLockNumpad0"):
            self.assertIn(f"kb:{k}", m)
        self.assertEqual(m["kb:numLockNumpad1"], "adjustCoarsePrev")
        self.assertEqual(m["kb:numLockNumpad3"], "adjustCoarseNext")
        self.assertEqual(m["kb:numLockNumpad0"], "activate")
        # Speed +/- stay native to Stellaris
        self.assertNotIn("kb:numpadPlus", m)
        self.assertNotIn("kb:numpadMinus", m)
        # Level 2 — Control + Alt + Numpad (15 bindings)
        self.assertEqual(m["kb:control+alt+numLockNumpad7"], "navEdge")
        self.assertEqual(m["kb:control+alt+numLockNumpad1"], "navEdge")
        self.assertEqual(m["kb:control+alt+numLockNumpad4"], "adjustCoarsePrev")
        self.assertEqual(m["kb:control+alt+numLockNumpad6"], "adjustCoarseNext")
        self.assertEqual(m["kb:control+alt+numLockNumpad8"], "scrollList")
        self.assertEqual(m["kb:control+alt+numLockNumpad2"], "scrollList")
        self.assertEqual(m["kb:control+alt+numLockNumpad9"], "switchTab")
        self.assertEqual(m["kb:control+alt+numLockNumpad3"], "switchTab")
        self.assertEqual(m["kb:control+alt+numLockNumpad5"], "whereAmI")
        self.assertEqual(m["kb:control+alt+numLockNumpad0"], "goBack")
        self.assertEqual(m["kb:control+alt+numpadEnter"], "rightClickCurrent")
        self.assertEqual(m["kb:control+alt+numpadDivide"], "contextHelp")
        self.assertEqual(m["kb:control+alt+numpadMultiply"], "quickNavigator")
        self.assertEqual(m["kb:control+alt+numpadMinus"], "historyNav")
        self.assertEqual(m["kb:control+alt+numpadPlus"], "historyNav")
        # Level 3 — Alt + Numpad (16 bindings)
        self.assertEqual(m["kb:alt+numLockNumpad7"], "toggleOutliner")
        self.assertEqual(m["kb:alt+numLockNumpad8"], "toggleAtlas")
        self.assertEqual(m["kb:alt+numLockNumpad0"], "openGotobox")
        self.assertEqual(m["kb:alt+numpadDecimal"], "readBudget")
        # Level 4 — Control + Numpad & NVDA + Numpad (21 bindings)
        # Zero conflicts with clipboardEnhancement GlobalPlugin!
        for slot in range(1, 10):
            self.assertEqual(m[f"kb:control+numLockNumpad{slot}"], "bookmarkJump")
            self.assertEqual(m[f"kb:nvda+numLockNumpad{slot}"], "bookmarkSave")
            self.assertNotIn(f"kb:control+numpad{slot}", m)
        for blocked in (
            "kb:control+numpadDivide",
            "kb:control+numpadMultiply",
            "kb:control+numpadMinus",
            "kb:control+numpadPlus",
            "kb:control+numpadEnter",
        ):
            self.assertNotIn(blocked, m, f"Conflicting clipboardEnhancement binding: {blocked}")
        self.assertEqual(m["kb:control+numLockNumpad0"], "toggleBookmarks")
        self.assertEqual(m["kb:control+numpadDecimal"], "quickSave")
        self.assertEqual(m["kb:nvda+numLockNumpad0"], "parkCursor")
        self.assertEqual(m["kb:nvda+numpadEnter"], "focusCapitalSystem")

    def test_all_mapped_scripts_exist_on_router(self) -> None:
        src = (_ROOT / "addon" / "appModules" / "stellaris.py").read_text(encoding="utf-8")
        targets = set(numpad_keymap.NUMPAD_GESTURE_MAP.values())
        for name in sorted(targets):
            self.assertIn(f"def script_{name}(", src, f"Missing script_{name} in stellaris.py")

    def test_is_numpad_gesture_detection(self) -> None:
        g_num = types.SimpleNamespace(mainKeyName="numLockNumpad5", identifiers=("kb:numLockNumpad5",))
        g_std = types.SimpleNamespace(mainKeyName="upArrow", identifiers=("kb:upArrow",))
        g_div = types.SimpleNamespace(mainKeyName="numpadDivide", identifiers=("kb:numpadDivide",))
        self.assertTrue(numpad_keymap.is_numpad_gesture(g_num))
        self.assertTrue(numpad_keymap.is_numpad_gesture(g_div))
        self.assertFalse(numpad_keymap.is_numpad_gesture(g_std))

    def test_numlock_toggle_gating_helper(self) -> None:
        with mock.patch("stellaris_platform.numpad_keymap.ctypes.windll.user32.GetKeyState", return_value=0):
            self.assertFalse(numpad_keymap.is_numlock_on())
        with mock.patch("stellaris_platform.numpad_keymap.ctypes.windll.user32.GetKeyState", return_value=1):
            self.assertTrue(numpad_keymap.is_numlock_on())

    def test_help_catalog_includes_numpad_category_it_en(self) -> None:
        self.assertEqual([k for k, _, _ in GLOBAL_CATEGORIES_IT], [k for k, _, _ in GLOBAL_CATEGORIES_EN])
        self.assertIn("numpad", [k for k, _, _ in GLOBAL_CATEGORIES_IT])
        i18n.set_language("it")
        self.assertEqual(len(build_global_help_categories()), len(GLOBAL_CATEGORIES_IT))
        ctx_it = build_context_help_view(None)
        self.assertTrue(any(it.item_id == "help:ctx:numpad" for it in ctx_it.items))
        self.assertTrue(any("Control Alt Numpad" in it.value for it in ctx_it.items if it.item_id == "help:ctx:numpad"))
        i18n.set_language("en")
        self.assertEqual(len(build_global_help_categories()), len(GLOBAL_CATEGORIES_EN))
        ctx_en = build_context_help_view(None)
        self.assertTrue(any(it.item_id == "help:ctx:numpad" for it in ctx_en.items))
        self.assertTrue(any("Control Alt Numpad" in it.value for it in ctx_en.items if it.item_id == "help:ctx:numpad"))

    def test_help_and_atlas_texts_have_no_legacy_shift_numpad(self) -> None:
        for path in (
            _ROOT / "addon" / "appModules" / "stellaris_core" / "locales" / "help_it.py",
            _ROOT / "addon" / "appModules" / "stellaris_core" / "locales" / "help_en.py",
            _ROOT / "addon" / "appModules" / "stellaris_core" / "galaxy_atlas.py",
        ):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("Control Shift Numpad", text, f"Legacy text in {path.name}")
            self.assertNotIn("Shift + Numpad", text, f"Legacy text in {path.name}")
            if path.name.startswith("help_"):
                self.assertIn("Control + Alt + Numpad", text, f"Missing new Level 2 in {path.name}")
            self.assertIn("NVDA Numpad", text, f"Missing NVDA Numpad in {path.name}")
        self.assertEqual(set(CONTEXT_HINTS_IT.keys()), set(CONTEXT_HINTS_EN.keys()))


if __name__ == "__main__":
    unittest.main()
