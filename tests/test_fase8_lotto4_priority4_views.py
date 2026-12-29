"""Unit tests for Fase 8 Lotto 4 (v1.9.5): 11 DLC and country-select Fascia A views."""

from __future__ import annotations

import pathlib
import sys
import unittest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

from stellaris_core import i18n
from stellaris_core.hud_readout_flow import format_view_summary
from stellaris_core.models import GuiRect, ProbeSnapshot, ProviderStatus, RawWidgetNode, ScreenPoint, ViewportInfo, WidgetKind, WindowSnapshot
from stellaris_core.views.builder import build_virtual_view
from stellaris_core.views.models import VirtualItemKind


def _w(addr: int, name: str, kind: WidgetKind, text: str = "", path: str = "", y: int = 100) -> RawWidgetNode:
    return RawWidgetNode(addr, name, kind, text, True, True, False, None, False, False, 10, GuiRect(100, y, 120, 28, ScreenPoint(160, y + 14)), path or name)


def _snap(name: str, widgets: list[RawWidgetNode]) -> ProbeSnapshot:
    vp = ViewportInfo(1280, 720, 1.0, 1.0, 1280, 720, 0, 0)
    win = WindowSnapshot(name, f"interface/{name}.gui", 0x1000, name, True, True, True, 10, tuple(widgets))
    return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1, "4.6.2", name, 0, vp, (win,), 0.5, {})


class TestFase8Lotto4Priority4Views(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_all_11_priority4_views_it_en_and_summary(self) -> None:
        cases = [
            ("astral_rift_view", [_w(1, "site_name", WidgetKind.TEXT, "Fenditura Alpha"), _w(2, "text", WidgetKind.TEXT, "Esplora", path="astral_rift_view/options_box/row_0/text"), _w(3, "close", WidgetKind.BUTTON)], "Fenditura Alpha"),
            ("cosmic_storm_visible_view", [_w(1, "Title", WidgetKind.TEXT, "Tempesta Ionica"), _w(2, "close", WidgetKind.BUTTON)], "Tempesta Ionica"),
            ("the_tempest_invocator_relic_view", [_w(1, "header_text", WidgetKind.TEXT, "Invocatore"), _w(2, "close_button", WidgetKind.BUTTON)], "Invocatore"),
            ("synaptic_lathe_view", [_w(1, "crisis_level", WidgetKind.TEXT, "Livello 3"), _w(2, "close", WidgetKind.BUTTON)], "Livello 3"),
            ("ship_designer_creatures", [_w(1, "design_name", WidgetKind.TEXT, "Tiyanki Alfa"), _w(2, "close", WidgetKind.BUTTON)], "Tiyanki Alfa"),
            ("waystation_view", [_w(1, "name", WidgetKind.TEXT, "Snodo Beta"), _w(2, "close", WidgetKind.BUTTON)], "Snodo Beta"),
            ("waystation_network_view", [_w(1, "stations_count", WidgetKind.TEXT, "4"), _w(2, "close", WidgetKind.BUTTON)], "4"),
            ("ideologies_view", [_w(1, "header", WidgetKind.TEXT, "Armonia"), _w(2, "close", WidgetKind.BUTTON)], "Armonia"),
            ("ideology_editor_view", [_w(1, "selected_category_name", WidgetKind.TEXT, "Etica"), _w(2, "validate_button", WidgetKind.BUTTON, "OK"), _w(3, "close", WidgetKind.BUTTON)], "Etica"),
            ("select_new_tenet_view", [_w(1, "tenet_name", WidgetKind.TEXT, "Sapienza"), _w(2, "close_button", WidgetKind.BUTTON)], "Sapienza"),
            ("country_select_view", [_w(1, "country_name", WidgetKind.TEXT, "Terra"), _w(2, "quit", WidgetKind.BUTTON, "Esci")], "Terra"),
        ]
        for vid, widgets, expected in cases:
            i18n.set_language("it")
            v = build_virtual_view(_snap(vid, widgets))
            self.assertEqual(v.view_id, vid)
            self.assertIn(expected, format_view_summary(None, v))
            self.assertTrue(any(i.item_id.endswith(":action:close") for i in v.items), vid)
            if vid == "astral_rift_view":
                self.assertTrue(any(i.kind == VirtualItemKind.BUTTON and "Esplora" in i.label for i in v.items))
            i18n.set_language("en")
            self.assertTrue(build_virtual_view(_snap(vid, widgets)).title)


if __name__ == "__main__":
    unittest.main()
