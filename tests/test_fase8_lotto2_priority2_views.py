"""Unit tests for Fase 8 Lotto 2 (v1.9.3): 15 Priority-2 Fascia A views."""

from __future__ import annotations

import pathlib
import sys
import unittest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

from stellaris_core import i18n
from stellaris_core.hud_readout_flow import format_view_summary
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
from stellaris_core.views.builder import build_virtual_view


def _w(addr: int, name: str, kind: WidgetKind, text: str = "", y: int = 100) -> RawWidgetNode:
    return RawWidgetNode(addr, name, kind, text, True, True, False, None, False, False, 10, GuiRect(100, y, 120, 28, ScreenPoint(160, y + 14)), name)


def _snap(name: str, widgets: list[RawWidgetNode]) -> ProbeSnapshot:
    vp = ViewportInfo(1280, 720, 1.0, 1.0, 1280, 720, 0, 0)
    win = WindowSnapshot(name, f"interface/{name}.gui", 0x1000, name, True, True, True, 10, tuple(widgets))
    return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1, "4.6.2", name, 0, vp, (win,), 0.5, {})


class TestFase8Lotto2Priority2Views(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_resettlement_species_gov_and_sector_views(self) -> None:
        cases = [
            ("manual_resettlement_view", [_w(1, "current", WidgetKind.TEXT, "100 Energia"), _w(2, "resettle", WidgetKind.BUTTON, "Reinsedia"), _w(3, "close", WidgetKind.BUTTON)], "100 Energia"),
            ("sector_edit_view", [_w(1, "title", WidgetKind.TEXT, "Settore Terra"), _w(2, "close_button", WidgetKind.BUTTON)], "Settore Terra"),
            ("sector_resources_transfer_view", [_w(1, "sector_name", WidgetKind.TEXT, "Settore Alfa"), _w(2, "stored", WidgetKind.TEXT, "500"), _w(3, "transfer", WidgetKind.BUTTON, "Trasferisci")], "Settore Alfa"),
            ("species_mod_window", [_w(1, "title", WidgetKind.TEXT, "Umani"), _w(2, "points", WidgetKind.TEXT, "2"), _w(3, "create_new_template", WidgetKind.BUTTON, "Crea")], "Umani"),
            ("species_mod_apply_window", [_w(1, "template_label", WidgetKind.TEXT, "Neo-Umani"), _w(2, "affected_pops", WidgetKind.TEXT, "12"), _w(3, "apply_template", WidgetKind.BUTTON, "Applica")], "Neo-Umani"),
            ("government_mod_window", [_w(1, "points_left", WidgetKind.TEXT, "1"), _w(2, "unity_cost", WidgetKind.TEXT, "250 Unità"), _w(3, "ok", WidgetKind.BUTTON, "OK"), _w(4, "cancel", WidgetKind.BUTTON, "Annulla")], "250 Unità"),
            ("category_policies_view", [_w(1, "policy_name", WidgetKind.TEXT, "Economia"), _w(2, "selected_option_name", WidgetKind.TEXT, "Mista"), _w(3, "close_button", WidgetKind.BUTTON)], "Economia"),
            ("envoy_selection_view", [_w(1, "ui_title", WidgetKind.TEXT, "Inviato"), _w(2, "current_assignment", WidgetKind.TEXT, "Primo Contatto"), _w(3, "accept", WidgetKind.BUTTON, "Assegna")], "Primo Contatto"),
        ]
        for vid, widgets, expected in cases:
            v = build_virtual_view(_snap(vid, widgets))
            self.assertEqual(v.view_id, vid)
            self.assertIn(expected, format_view_summary(None, v))

    def test_fleet_extra_views_it_and_en(self) -> None:
        cases = [
            ("ship_designer_role_selection", [_w(1, "header", WidgetKind.TEXT, "Artiglieria"), _w(2, "close_button", WidgetKind.BUTTON)], "Artiglieria"),
            ("ship_view", [_w(1, "name", WidgetKind.TEXT, "UNS Valor"), _w(2, "hitpoints_value", WidgetKind.TEXT, "450"), _w(3, "open_designer", WidgetKind.BUTTON, "Progettista")], "UNS Valor"),
            ("ship_design_view", [_w(1, "name", WidgetKind.TEXT, "Classe Nova"), _w(2, "damage_value", WidgetKind.TEXT, "28"), _w(3, "close", WidgetKind.BUTTON)], "Classe Nova"),
            ("army_view", [_w(1, "name", WidgetKind.TEXT, "1ª Legione"), _w(2, "health", WidgetKind.TEXT, "200"), _w(3, "disband", WidgetKind.BUTTON, "Sciogli")], "1ª Legione"),
            ("home_base_view", [_w(1, "header", WidgetKind.TEXT, "Stazione Sole"), _w(2, "assign", WidgetKind.BUTTON, "Assegna")], "Stazione Sole"),
            ("fleet_action_view", [_w(1, "title", WidgetKind.TEXT, "Ordini Flotta"), _w(2, "close", WidgetKind.BUTTON)], "Ordini Flotta"),
        ]
        for vid, widgets, expected in cases:
            i18n.set_language("it")
            v = build_virtual_view(_snap(vid, widgets))
            self.assertEqual(v.view_id, vid)
            self.assertIn(expected, format_view_summary(None, v))
            i18n.set_language("en")
            v_en = build_virtual_view(_snap(vid, widgets))
            self.assertTrue(len(v_en.title) > 0)


if __name__ == "__main__":
    unittest.main()
