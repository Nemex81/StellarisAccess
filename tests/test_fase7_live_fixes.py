"""Unit tests for Fase 7 live-playthrough fixes (pause_menu tier, options_box buttons, situation_log labels, %SEQ% fleet ordinals)."""

from __future__ import annotations

import pathlib
import sys
import unittest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

from stellaris_core import i18n
from stellaris_core.models import GuiRect, RawWidgetNode, ScreenPoint, WidgetKind, WindowSnapshot
from stellaris_core.views.generic_view_builder import build_structured_items
from stellaris_core.views.models import VirtualItemKind
from stellaris_core.widget_labels import resolve_widget_label
from stellaris_platform.localisation_loader import StellarisLocalisationResolver
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider, load_oldgui_schema


class TestFase7LiveFixes(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_pause_menu_and_settings_beat_event_window(self) -> None:
        schema = load_oldgui_schema()
        prov = OldGuiMemoryProvider(reader=object(), schema=schema, skip_hidden_subtrees=True)
        ev = WindowSnapshot("event_window", "interface/eventwindow.gui", 0x1000, "event_window", True, True, False, 370, ())
        pm = WindowSnapshot("pause_menu", "interface/mainmenu_view.gui", 0x2000, "pause_menu", True, True, False, 383, ())
        active, updated = prov._apply_active_and_coverage([ev, pm])
        self.assertEqual(active, "pause_menu")
        by_name = {w.name: w for w in updated}
        self.assertTrue(by_name["pause_menu"].active)
        self.assertFalse(by_name["event_window"].active)

        sv = WindowSnapshot("settings_view", "interface/settings_view.gui", 0x3000, "settings_view", True, True, False, 400, ())
        active2, _ = prov._apply_active_and_coverage([ev, pm, sv])
        self.assertEqual(active2, "settings_view")

        pd = WindowSnapshot("popup_dialog", "popup_dialog_zorder", 0x4000, "popup_dialog", True, True, False, 350, ())
        active3, _ = prov._apply_active_and_coverage([ev, pm, sv, pd])
        self.assertEqual(active3, "popup_dialog")

    def test_options_box_text_promoted_to_clickable_button(self) -> None:
        node = RawWidgetNode(
            address=0x5000,
            name="text",
            kind=WidgetKind.TEXT,
            text="Interessante.",
            visible=True,
            enabled=True,
            transparent=False,
            checked=None,
            focused=False,
            covered=False,
            z_index=20,
            rect=GuiRect(400, 630, 374, 38, ScreenPoint(587, 649)),
            container_path="first_contact_view/options_box_container/options_box/row_0/text",
        )
        items = build_structured_items([node], prefix="dip", section_rows="Azioni")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].kind, VirtualItemKind.BUTTON)
        self.assertEqual(items[0].label, "Interessante.")
        self.assertEqual(items[0].target_point, ScreenPoint(587, 649))
        self.assertTrue(items[0].enabled)

    def test_situation_log_pin_and_selected_labels_it_en(self) -> None:
        pin = RawWidgetNode(0x1, "pin_button", WidgetKind.BUTTON, "", True, True, False, None, False, False, 1, None, "situation_log/row_1/pin_button")
        sel = RawWidgetNode(0x2, "selected", WidgetKind.BUTTON, "", True, True, False, None, False, False, 1, None, "situation_log/row_1/selected")
        i18n.set_language("it")
        self.assertEqual(resolve_widget_label(pin, fallback_index=1), "Traccia progetto")
        self.assertEqual(resolve_widget_label(sel, fallback_index=2), "Apri dettagli")
        i18n.set_language("en")
        self.assertEqual(resolve_widget_label(pin, fallback_index=1), "Track project")
        self.assertEqual(resolve_widget_label(sel, fallback_index=2), "Open details")

    def test_seq_fleet_ordinal_template_resolution(self) -> None:
        loc = StellarisLocalisationResolver(exe_path_getter=lambda: "")
        self.assertEqual(loc.resolve_template("%SEQ%", {"fmt": "Cª Flotta", "num": "1"}), "1ª Flotta")
        self.assertEqual(loc.resolve_template("%SEQ%", {"fmt": "C° Gruppo", "num": "3"}), "3° Gruppo")
        self.assertEqual(loc.resolve_template("%SEQ%", {"fmt": "Fleet", "num": "2"}), "Fleet 2")


if __name__ == "__main__":
    unittest.main()
