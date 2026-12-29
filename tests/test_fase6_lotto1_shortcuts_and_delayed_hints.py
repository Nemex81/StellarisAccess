"""Tests for Fase 6 Lotto 1 (v1.8.1): direct control shortcuts, delayed hints, subview memory, dynamic help."""

from __future__ import annotations

import ast
import pathlib
import sys
import unittest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

from stellaris_core import i18n
from stellaris_core.controller import AccessibilityController
from stellaris_core.help_catalog import build_context_help_view
from stellaris_core.locales.common_en import COMMON_EN
from stellaris_core.locales.common_it import COMMON_IT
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
from stellaris_core.navigation import NavigationState
from stellaris_core.settings_model import AddonSettings, DEFAULT_SETTINGS, coerce_settings
from stellaris_core.shortcut_flow import (
    enrich_view_shortcuts_and_hints,
    format_item_delayed_hint,
)
from stellaris_core.speech_pipeline import SpeechPipeline
from stellaris_core.version import ADDON_VERSION
from stellaris_core.views.models import VirtualItem, VirtualItemKind, VirtualView
from stellaris_platform.nvda_settings import CONFIG_SPEC, NvdaSettingsManager


class _FakeTimerSink:
    def __init__(self) -> None:
        self.spoken: list[tuple[str, bool, bool]] = []
        self.pending_cb = None
        self.pending_delay = 0
        self.cancel_count = 0
        self.delayed_cancel_count = 0

    def speak(self, text: str, interrupt: bool = True, *, coalesce_braille: bool = False) -> None:
        self.spoken.append((text, interrupt, coalesce_braille))

    def cancel(self) -> None:
        self.cancel_count += 1

    def tone(self, hz: float, ms: int, volume: int = 28) -> None:
        pass

    def schedule_delayed(self, delay_ms: int, callback) -> None:
        self.pending_delay = delay_ms
        self.pending_cb = callback

    def cancel_delayed(self) -> None:
        self.delayed_cancel_count += 1
        self.pending_cb = None

    def fire_delayed(self) -> None:
        cb = self.pending_cb
        self.pending_cb = None
        if cb is not None:
            cb()


class _Exec:
    def __init__(self) -> None:
        self.clicks: list[tuple[int, int]] = []
        self.keys: list[int] = []

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        self.clicks.append((x, y))
        return True, "clicked"

    def send_escape(self) -> tuple[bool, str]:
        return True, "sent"

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        self.keys.append(vk)
        return True, "sent"


class _StaticProv:
    def __init__(self, snap: ProbeSnapshot) -> None:
        self.snap = snap

    def read_snapshot(self) -> ProbeSnapshot:
        return self.snap


def _vi(iid: str, label: str, kind: VirtualItemKind = VirtualItemKind.BUTTON, *, sec: str = "Main", x: int = 100, y: int = 100, checked=None, enabled: bool = True, hint: str = "") -> VirtualItem:
    return VirtualItem(
        item_id=iid,
        label=label,
        value="",
        kind=kind,
        enabled=enabled,
        checked=checked,
        focused=False,
        section=sec,
        target_point=ScreenPoint(x, y),
        hint=hint,
    )


def _snap_popup() -> ProbeSnapshot:
    vp = ViewportInfo(1536, 864, 1.0, 1.0, 1536, 864, 0, 0)
    win = WindowSnapshot(
        "popup_dialog", "interface/popup.gui", 0x100, "popup_dialog", True, True, True, 90,
        (
            RawWidgetNode(1, "description", WidgetKind.TEXT, "Confermare?", True, True, False, None, False, False, 10, GuiRect(200, 200, 300, 40, ScreenPoint(350, 220)), "popup_dialog/description"),
            RawWidgetNode(2, "declinebutton", WidgetKind.BUTTON, "Annulla", True, True, False, None, False, False, 10, GuiRect(200, 300, 100, 30, ScreenPoint(250, 315)), "popup_dialog/declinebutton"),
            RawWidgetNode(3, "agreebutton", WidgetKind.BUTTON, "Conferma", True, True, False, None, False, False, 10, GuiRect(320, 300, 100, 30, ScreenPoint(370, 315)), "popup_dialog/agreebutton"),
        ),
    )
    return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1234, "4.6.2", "popup_dialog", 0, vp, (win,), 1.0)


class TestFase6Lotto1ShortcutsAndHints(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_version_semver(self) -> None:
        self.assertRegex(ADDON_VERSION, r"^\d+\.\d+\.\d+$")

    def test_subview_focus_memory_key(self) -> None:
        nav = NavigationState()
        ov = VirtualView("technology_view", "Ricerca", "", ("Fisica", "Sociologia"), (_vi("t:0", "F"), _vi("t:1", "S")))
        sub = VirtualView("technology_view", "Scegli", "", ("Tech",), (_vi("tech:pick:0", "A"),), focus_key="technology_view:select")
        nav.apply_view(ov)
        nav.jump_to_index(1)
        self.assertEqual(nav.current_item().item_id, "t:1")
        ch, _ = nav.apply_view(sub)
        self.assertTrue(ch)
        self.assertEqual(nav.last_change_kind, "subview")
        ch2, _ = nav.apply_view(ov)
        self.assertTrue(ch2)
        self.assertEqual(nav.last_change_kind, "subview")
        self.assertEqual(nav.current_item().item_id, "t:1")

    def test_enrichment_skips_destructive_and_assigns_tabs_confirm_search(self) -> None:
        i18n.set_language("it")
        raw = VirtualView(
            "planet_view",
            "Terra",
            "",
            ("Schede", "Azioni"),
            (
                _vi("planet:tab:summary", "Riepilogo", VirtualItemKind.TAB, sec="Schede", checked=True),
                _vi("planet:tab:armies", "Armate", VirtualItemKind.TAB, sec="Schede", checked=False),
                _vi("planet:search", "Cerca", VirtualItemKind.EDITBOX, sec="Azioni"),
                _vi("planet:action:disband", "Sciogli", VirtualItemKind.BUTTON, sec="Azioni"),
                _vi("planet:action:decisions", "Decisioni", VirtualItemKind.BUTTON, sec="Azioni"),
                _vi("planet:action:prev_planet", "Pianeta precedente", VirtualItemKind.BUTTON, sec="Azioni"),
                _vi("planet:action:next_planet", "Pianeta successivo", VirtualItemKind.BUTTON, sec="Azioni"),
                _vi("planet:action:close", "Chiudi", VirtualItemKind.BUTTON, sec="Azioni"),
            ),
            escape_closes=True,
        )
        enr = enrich_view_shortcuts_and_hints(raw)
        by_id = {i.item_id: i for i in enr.items}
        self.assertEqual(by_id["planet:tab:summary"].shortcut, "Alt Shift 1")
        self.assertEqual(by_id["planet:tab:armies"].shortcut, "Alt Shift 2")
        self.assertIn("Ctrl F", by_id["planet:search"].shortcut)
        self.assertNotIn("Alt ", by_id["planet:action:disband"].shortcut)
        self.assertIn("Alt ", by_id["planet:action:decisions"].shortcut)
        self.assertIn("Alt Freccia Sinistra", by_id["planet:action:prev_planet"].shortcut)
        self.assertIn("Alt Freccia Destra", by_id["planet:action:next_planet"].shortcut)
        self.assertEqual(by_id["planet:action:close"].shortcut, "")
        # Idempotent
        self.assertEqual(enrich_view_shortcuts_and_hints(enr), enr)
        # Dynamic contextual help section lists direct shortcuts
        ch = build_context_help_view(enr)
        self.assertIn("Scorciatoie Dirette Controlli", ch.sections)

    def test_delayed_hint_scheduling_cancellation_and_braille_flag(self) -> None:
        i18n.set_language("it")
        sink = _FakeTimerSink()
        ex = _Exec()
        ctrl = AccessibilityController(
            provider=_StaticProv(_snap_popup()),
            executor=ex,
            speech=SpeechPipeline(sink=sink),
            settings=AddonSettings(announce_control_hints=True, tooltip_wait_ms=650),
        )
        ctrl.poll_once()
        ctrl.navigate_next()  # popup:decline (Annulla) -> Escape hint
        self.assertEqual(sink.pending_delay, 650)
        self.assertIsNotNone(sink.pending_cb)
        sink.fire_delayed()
        self.assertTrue(sink.spoken)
        last_txt, interrupt, coal = sink.spoken[-1]
        self.assertFalse(interrupt)
        self.assertTrue(coal)
        self.assertIn("Escape", last_txt)
        ctrl.navigate_next()  # popup:agree (Conferma) -> Alt 1, Ctrl Invio
        sink.fire_delayed()
        last_txt, interrupt, coal = sink.spoken[-1]
        self.assertFalse(interrupt)
        self.assertTrue(coal)
        self.assertIn("Tasto rapido:", last_txt)
        # Moving again cancels previous pending timer
        ctrl.navigate_next()
        prev_cancel = sink.delayed_cancel_count
        ctrl.silence()
        self.assertGreater(sink.delayed_cancel_count, prev_cancel)
        self.assertIsNone(sink.pending_cb)
        # Toggle off -> no timer armed
        ctrl.apply_settings(DEFAULT_SETTINGS.with_field("announce_control_hints", False))
        ctrl.navigate_next()
        self.assertIsNone(sink.pending_cb)

    def test_direct_slot_tab_confirm_and_settings(self) -> None:
        i18n.set_language("it")
        sink = _FakeTimerSink()
        ex = _Exec()
        ctrl = AccessibilityController(provider=_StaticProv(_snap_popup()), executor=ex, speech=SpeechPipeline(sink=sink))
        ctrl.poll_once()
        ctrl.activate_primary_confirm()
        self.assertEqual(ex.clicks[-1], (370, 315))
        # Direct slot Alt+1 activates agree (only non-close button in popup_dialog)
        ctrl.activate_direct_slot(1)
        self.assertEqual(ex.clicks[-1], (370, 315))
        # Unassigned slot announces cleanly
        sink.spoken.clear()
        ctrl.activate_direct_slot(9)
        self.assertTrue(any("Alt 9" in t for t, _, _ in sink.spoken))
        # Settings persistence & parity
        self.assertTrue(DEFAULT_SETTINGS.announce_control_hints)
        self.assertIn("announce_control_hints", CONFIG_SPEC)
        self.assertFalse(coerce_settings({"announce_control_hints": "no"}).announce_control_hints)
        mgr = NvdaSettingsManager(conf_obj={})
        mgr.save(AddonSettings(announce_control_hints=False))
        self.assertFalse(mgr.load().announce_control_hints)
        self.assertIn("settings.announce_control_hints", COMMON_IT)
        self.assertIn("settings.announce_control_hints", COMMON_EN)

    def test_stellaris_py_budget_and_new_bindings(self) -> None:
        p = _ROOT / "addon" / "appModules" / "stellaris.py"
        src = p.read_text(encoding="utf-8")
        self.assertLessEqual(len(src.splitlines()), 250)
        ast.parse(src)
        for token in ("script_directSlot", "script_switchTab", "script_primaryConfirm", "script_inWindowSearch", "script_cycleSibling", "kb:control+f", "kb:control+tab", "kb:control+enter", "kb:alt+leftArrow", "kb:alt+rightArrow"):
            self.assertIn(token, src)
        self.assertIn("self._speech_sink.close()", src)

    def test_close_help_overlay_restores_active_virtual_overlays(self) -> None:
        i18n.set_language("it")
        sink = _FakeTimerSink()
        ex = _Exec()
        ctrl = AccessibilityController(provider=_StaticProv(_snap_popup()), executor=ex, speech=SpeechPipeline(sink=sink))
        ctrl.poll_once()

        # 1. Empire menu overlay: open Context Help -> close -> stays in empire:menu with cursor & shortcut
        ctrl.toggle_empire_menu()
        self.assertTrue(ctrl._empire_menu_mode)
        self.assertEqual(ctrl.navigation.current_view.view_id, "empire:menu")
        ctrl.navigate_next()
        saved_idx = ctrl.navigation.current_index
        saved_id = ctrl.navigation.current_item().item_id
        ctrl.toggle_context_help()
        self.assertEqual(ctrl._help_mode, "context")
        ctrl.toggle_context_help()
        self.assertEqual(ctrl._help_mode, "")
        self.assertTrue(ctrl._empire_menu_mode)
        self.assertEqual(ctrl.navigation.current_view.view_id, "empire:menu")
        self.assertEqual(ctrl.navigation.current_index, saved_idx)
        self.assertEqual(ctrl.navigation.current_item().item_id, saved_id)
        sink.spoken.clear()
        ctrl.read_where_am_i()
        self.assertTrue(sink.spoken)
        self.assertIn("tasto rapido", sink.spoken[-1][0].lower())
        ctrl.toggle_empire_menu()
        self.assertFalse(ctrl._empire_menu_mode)

        # 2. Atlas overlay flag: closing help restores fallback view instead of rebuilding snapshot
        atlas_view = VirtualView("atlas:overview", "Atlante", "", ("Sistemi",), (_vi("atlas:sys:1", "Sol", sec="Sistemi"),))
        ctrl._atlas_mode = "overview"
        ctrl._nav.apply_view(atlas_view)
        ctrl.toggle_context_help()
        ctrl.toggle_context_help()
        self.assertEqual(ctrl._atlas_mode, "overview")
        self.assertEqual(ctrl.navigation.current_view.view_id, "atlas:overview")
        ctrl._atlas_mode = ""

        # 3. System bodies overlay flag: closing help restores fallback view instead of rebuilding snapshot
        sb_view = VirtualView("system_bodies", "Corpi Celesti", "", ("Corpi",), (_vi("sysbody:1", "Terra", sec="Corpi"),))
        ctrl._system_bodies_mode = True
        ctrl._nav.apply_view(sb_view)
        ctrl.toggle_context_help()
        ctrl.toggle_context_help()
        self.assertTrue(ctrl._system_bodies_mode)
        self.assertEqual(ctrl.navigation.current_view.view_id, "system_bodies")
        ctrl._system_bodies_mode = False

        # 4. apply_settings(rebuild_view=True) with help open over empire:menu does not trap user in help view
        ctrl.toggle_empire_menu()
        ctrl.toggle_context_help()
        self.assertEqual(ctrl._help_mode, "context")
        ctrl.apply_settings(DEFAULT_SETTINGS.with_field("language", "en"), rebuild_view=True)
        self.assertEqual(ctrl._help_mode, "context")
        self.assertTrue(ctrl._empire_menu_mode)
        ctrl.toggle_context_help()
        self.assertEqual(ctrl._help_mode, "")
        self.assertEqual(ctrl.navigation.current_view.view_id, "empire:menu")
        ctrl.toggle_empire_menu()
        i18n.set_language("it")


if __name__ == "__main__":
    unittest.main()
