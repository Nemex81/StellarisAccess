"""Unit tests for Fase 8 Lotto 3 (v1.9.4): 13 Priority-3 Fascia A views."""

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


def _w(addr: int, name: str, kind: WidgetKind, text: str = "", y: int = 100) -> RawWidgetNode:
    return RawWidgetNode(addr, name, kind, text, True, True, False, None, False, False, 10, GuiRect(100, y, 120, 28, ScreenPoint(160, y + 14)), name)


def _snap(name: str, widgets: list[RawWidgetNode]) -> ProbeSnapshot:
    vp = ViewportInfo(1280, 720, 1.0, 1.0, 1280, 720, 0, 0)
    win = WindowSnapshot(name, f"interface/{name}.gui", 0x1000, name, True, True, True, 10, tuple(widgets))
    return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1, "4.6.2", name, 0, vp, (win,), 0.5, {})


class TestFase8Lotto3Priority3Views(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_all_13_priority3_views_it_en_and_summary(self) -> None:
        cases = [
            ("megastructure_view", [_w(1, "name", WidgetKind.TEXT, "Sfera di Dyson"), _w(2, "complete", WidgetKind.BUTTON, "Potenzia"), _w(3, "close", WidgetKind.BUTTON)], "Sfera di Dyson"),
            ("megastructure_selection", [_w(1, "name", WidgetKind.TEXT, "Anello Orbitale"), _w(2, "cost", WidgetKind.TEXT, "1000 Leghe"), _w(3, "close", WidgetKind.BUTTON)], "Anello Orbitale"),
            ("the_shroud", [_w(1, "name", WidgetKind.TEXT, "Il Sudario"), _w(2, "attunement", WidgetKind.TEXT, "Alta"), _w(3, "close", WidgetKind.BUTTON)], "Alta"),
            ("slave_pool_view", [_w(1, "selected_species", WidgetKind.TEXT, "Xeno"), _w(2, "estimated_price", WidgetKind.TEXT, "500"), _w(3, "close", WidgetKind.BUTTON)], "Xeno"),
            ("ambient_object_view", [_w(1, "name", WidgetKind.TEXT, "Relitto Antico"), _w(2, "focus", WidgetKind.BUTTON), _w(3, "close", WidgetKind.BUTTON)], "Relitto Antico"),
            ("destination_selection", [_w(1, "title", WidgetKind.TEXT, "Scegli Sistema"), _w(2, "close", WidgetKind.BUTTON)], "Scegli Sistema"),
            ("federation_creation_view", [_w(1, "federation_type_name", WidgetKind.TEXT, "Unione Galattica"), _w(2, "confirm_button", WidgetKind.BUTTON, "Crea"), _w(3, "close", WidgetKind.BUTTON)], "Unione Galattica"),
            ("federation_switch_type_view", [_w(1, "federation_type_name", WidgetKind.TEXT, "Lega Commerciale"), _w(2, "close", WidgetKind.BUTTON)], "Lega Commerciale"),
            ("diplomatic_favors_view", [_w(1, "total_power", WidgetKind.TEXT, "1200"), _w(2, "call_in_favors", WidgetKind.BUTTON, "Usa"), _w(3, "close", WidgetKind.BUTTON)], "1200"),
            ("alliance_view", [_w(1, "name", WidgetKind.TEXT, "Patto Stellare"), _w(2, "close", WidgetKind.BUTTON)], "Patto Stellare"),
            ("proxy_war_view", [_w(1, "ally_name", WidgetKind.TEXT, "Vael"), _w(2, "confirm", WidgetKind.BUTTON, "Avvia"), _w(3, "close", WidgetKind.BUTTON)], "Vael"),
            ("contract_selection_view", [_w(1, "contract_name", WidgetKind.TEXT, "Scorta"), _w(2, "accept", WidgetKind.BUTTON, "Accetta"), _w(3, "close", WidgetKind.BUTTON)], "Scorta"),
            ("contract_accept_view", [_w(1, "contract_issuer", WidgetKind.TEXT, "Curatori"), _w(2, "contract_reward", WidgetKind.TEXT, "300 Energia"), _w(3, "close", WidgetKind.BUTTON)], "Curatori"),
        ]
        for vid, widgets, expected in cases:
            i18n.set_language("it")
            v = build_virtual_view(_snap(vid, widgets))
            self.assertEqual(v.view_id, vid)
            self.assertIn(expected, format_view_summary(None, v))
            self.assertTrue(any(i.item_id.endswith(":action:close") for i in v.items), vid)
            i18n.set_language("en")
            self.assertTrue(build_virtual_view(_snap(vid, widgets)).title)


if __name__ == "__main__":
    unittest.main()
