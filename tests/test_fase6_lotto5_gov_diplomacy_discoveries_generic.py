"""Tests for Fase 6 Lotto 5 (v1.8.5): council side panel, empire menu, edicts, traditions, discoveries, exploration, generic builder."""

from __future__ import annotations

from dataclasses import replace
import pathlib
import sys
import unittest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

from stellaris_core import i18n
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
from stellaris_core.version import ADDON_VERSION
from stellaris_core.views.discoveries_view import build_discoveries_view
from stellaris_core.views.edicts_policies_view import build_edicts_policies_view
from stellaris_core.views.exploration_views import build_exploration_view
from stellaris_core.views.generic_view_builder import build_enhanced_generic_view, build_structured_items
from stellaris_core.views.government_view import build_council_view, build_empire_launcher_view
from stellaris_core.views.leaders_traditions_view import build_traditions_view
from stellaris_core.views.models import VirtualItemKind


def _w(name: str, kind: WidgetKind, text: str, path: str, x: int = 100, y: int = 100, enabled: bool = True, checked: bool | None = None) -> RawWidgetNode:
    return RawWidgetNode(abs(hash((name, path, x, y, text))) & 0xFFFFFF, name, kind, text, True, enabled, False, checked, False, False, 10, GuiRect(x, y, 120, 28, ScreenPoint(x + 60, y + 14)), path)


def _snap(win: WindowSnapshot) -> ProbeSnapshot:
    vp = ViewportInfo(1536, 864, 1.0, 1.0, 1536, 864, 0, 0)
    return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1234, "4.6.2", win.name, 0, vp, (win,), 1.0)


class TestFase6Lotto5Views(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_version_is_semver(self) -> None:
        self.assertRegex(ADDON_VERSION, r"^\d+\.\d+\.\d+$")

    def test_council_side_panel_extraction_and_empire_menu_hints(self) -> None:
        i18n.set_language("it")
        em = build_empire_launcher_view()
        open_items = [i for i in em.items if i.item_id.startswith("empire:open:")]
        self.assertTrue(all(i.hint and not i.announce_value for i in open_items))

        cv_main = WindowSnapshot("council_view", "interface/council_view.gui", 0x1, "council_view", True, True, True, 50, (_w("government_name", WidgetKind.TEXT, "Repubblica", "council_view/government_name"),))
        self.assertEqual(build_council_view(_snap(cv_main), cv_main).focus_key, "council_view:main")

        cv_side = WindowSnapshot(
            "council_view", "interface/council_view.gui", 0x2, "council_view", True, True, True, 50,
            (
                _w("government_name", WidgetKind.TEXT, "Repubblica", "council_view/government_name"),
                _w("name", WidgetKind.TEXT, "Agenda Espansione", "council_view/choose_agenda_view/agenda_list_window/agenda_list_box/row_0/name", x=950, y=150),
                _w("bg", WidgetKind.BUTTON, "", "council_view/choose_agenda_view/agenda_list_window/agenda_list_box/row_0/bg", x=950, y=150),
                _w("close_agenda_button", WidgetKind.BUTTON, "", "council_view/choose_agenda_view/close_agenda_button", x=1200, y=60),
            ),
        )
        v = build_council_view(_snap(cv_side), cv_side)
        self.assertEqual(v.focus_key, "council_view:side")
        side_items = [i for i in v.items if i.section == "Pannello Secondario"]
        self.assertTrue(any("Agenda Espansione" in i.label for i in side_items))
        self.assertEqual(side_items[-1].item_id, "gov:side:close")
        self.assertEqual(sum(1 for i in v.items if "Agenda Espansione" in i.label), 1)

    def test_edicts_sections_preserved_and_no_duplicate_value(self) -> None:
        i18n.set_language("it")
        ew = WindowSnapshot(
            "edicts_view", "interface/edicts_view.gui", 0x10, "edicts_view", True, True, True, 50,
            (
                _w("policy_name", WidgetKind.TEXT, "Filosofia Bellica", "edicts_view/policy_list/row_0/policy_name"),
                _w("selected_option_name", WidgetKind.TEXT, "Guerre Difensive", "edicts_view/policy_list/row_0/selected_option_name"),
                _w("background", WidgetKind.BUTTON, "", "edicts_view/policy_list/row_0/background"),
                _w("edicts_name", WidgetKind.TEXT, "Mappa le Stelle", "edicts_view/edict_list/row_0/edicts_name"),
                _w("select_button", WidgetKind.BUTTON, "", "edicts_view/edict_list/row_0/select_button"),
                _w("tab_council", WidgetKind.BUTTON, "Consiglio", "edicts_view/tab_council"),
                _w("close", WidgetKind.BUTTON, "Chiudi", "edicts_view/close"),
            ),
        )
        ev = build_edicts_policies_view(_snap(ew), ew)
        self.assertEqual(ev.sections, ("Politiche", "Editti", "Schede", "Azioni"))
        pol = next(i for i in ev.items if i.item_id == "edicts:policy:0")
        self.assertFalse(pol.announce_value)
        self.assertEqual(pol.describe(1, 2).count("Guerre Difensive"), 1)
        self.assertTrue(bool(pol.hint))

    def test_traditions_focus_keys_and_discoveries_hints(self) -> None:
        i18n.set_language("it")
        t_alt = WindowSnapshot("traditions_alt", "interface/traditions_view.gui", 0x20, "traditions_alt", True, True, True, 50, (_w("category_label", WidgetKind.TEXT, "Espansione", "traditions_alt/tradition_category_gridbox/row_0/category_label"), _w("category_adopt_button", WidgetKind.BUTTON, "Adotta", "traditions_alt/tradition_category_gridbox/row_0/category_adopt_button")))
        self.assertEqual(build_traditions_view(_snap(t_alt), t_alt).focus_key, "traditions_view:alt")
        t_ov = WindowSnapshot("traditions_view", "interface/traditions_view.gui", 0x21, "traditions_view", True, True, True, 50, (_w("category_label", WidgetKind.TEXT, "Espansione", "traditions_view/tradition_category_gridbox/row_0/category_label"), replace(_w("tab_traditions_active", WidgetKind.BUTTON, "Tradizioni", "traditions_view/tab_traditions_active"), clipped=True)))
        tov_view = build_traditions_view(_snap(t_ov), t_ov)
        self.assertEqual(tov_view.focus_key, "traditions_view:overview")
        trad_tab = next(i for i in tov_view.items if i.item_id == "trad:tab:traditions")
        self.assertTrue(trad_tab.clipped)
        self.assertEqual(trad_tab.hint, "")

        dw = WindowSnapshot(
            "discoveries_view", "interface/discoveries_view.gui", 0x22, "discoveries_view", True, True, True, 50,
            (
                _w("tile", WidgetKind.BUTTON, "Reliquia Antica", "discoveries_view/relics_grid/row_0/tile"),
                _w("title", WidgetKind.TEXT, "Scavo Minore", "discoveries_view/artifact_actions_grid/row_0/title"),
                _w("cost", WidgetKind.TEXT, "50", "discoveries_view/artifact_actions_grid/row_0/cost"),
                _w("button", WidgetKind.BUTTON, "", "discoveries_view/artifact_actions_grid/row_0/button"),
                _w("critter_name", WidgetKind.TEXT, "Ameba", "discoveries_view/vivarium_critters_list/row_0/critter_name"),
                _w("critter_ship_size_name", WidgetKind.TEXT, "Piccola", "discoveries_view/vivarium_critters_list/row_0/critter_ship_size_name"),
                _w("cull_button", WidgetKind.BUTTON, "", "discoveries_view/vivarium_critters_list/row_0/cull_button"),
                _w("close", WidgetKind.BUTTON, "Reliquie", "discoveries_view/close"),
            ),
        )
        dv = build_discoveries_view(_snap(dw), dw)
        self.assertFalse(next(i for i in dv.items if i.item_id == "discoveries:relic:0").announce_value)
        self.assertTrue(next(i for i in dv.items if i.item_id == "discoveries:artifact:0").announce_value)
        cull = next(i for i in dv.items if i.item_id == "discoveries:vivarium:cull:0")
        self.assertTrue(cull.announce_value)
        self.assertEqual(cull.hint, "")
        self.assertFalse(next(i for i in dv.items if i.item_id == "discoveries:action:close").announce_value)

    def test_exploration_info_first_and_generic_dropdown_top(self) -> None:
        i18n.set_language("it")
        aw = WindowSnapshot("anomaly_view", "interface/anomaly_view.gui", 0x30, "anomaly_view", True, True, True, 50, (_w("desc", WidgetKind.TEXT, "Segnale misterioso rilevato", "anomaly_view/desc"), _w("research", WidgetKind.BUTTON, "Indaga", "anomaly_view/research")))
        av = build_exploration_view(_snap(aw), aw)
        self.assertEqual(av.sections[0], "Dettagli e Ricerca")
        self.assertTrue(bool(next(i for i in av.items if i.label == "Indaga").hint))

        gw = WindowSnapshot(
            "custom_dd", "interface/custom.gui", 0x31, "custom_dd", True, True, True, 50,
            (
                _w("desc", WidgetKind.TEXT, "Testo info", "custom_dd/desc", y=50),
                _w("mode", WidgetKind.DROPDOWN, "Automatico", "custom_dd/mode", y=100),
                _w("opt", WidgetKind.BUTTON, "Manuale", "custom_dd/mode/expanded", y=140),
                _w("close", WidgetKind.BUTTON, "Chiudi", "custom_dd/close", y=200),
            ),
        )
        gv = build_enhanced_generic_view(gw, {"custom_dd": "Test Dropdown"})
        self.assertEqual(gv.focus_key, "custom_dd:dropdown")
        self.assertEqual(gv.items[0].section, "Opzioni Menu a Tendina")
        self.assertEqual(gv.items[0].label, "Manuale")
        dd = next(i for i in gv.items if ":dd:" in i.item_id)
        self.assertTrue(dd.announce_value)
        self.assertIn("Automatico", dd.describe(1, 4))
        self.assertTrue(bool(dd.hint))

        default_items = build_structured_items(
            [_w("info", WidgetKind.TEXT, "Info", "w/info"), _w("btn", WidgetKind.BUTTON, "Vai", "w/btn")],
            prefix="w",
        )
        self.assertEqual(default_items[0].kind, VirtualItemKind.BUTTON)

    def test_edicts_hints_clipped_leaders_focus_key_and_main_bottom_labels(self) -> None:
        from stellaris_core.views.ingame_hud_view import build_ingame_hud_view
        from stellaris_core.views.leaders_traditions_view import build_leaders_view

        i18n.set_language("it")
        ew = WindowSnapshot(
            "edicts_view", "interface/edicts_view.gui", 0x40, "edicts_view", True, True, True, 50,
            (
                _w("collapse_all_button", WidgetKind.BUTTON, "", "edicts_view/collapse_all_button"),
                _w("policy_name", WidgetKind.TEXT, "Economia", "edicts_view/policy_list/row_0/policy_name"),
                replace(_w("background", WidgetKind.BUTTON, "", "edicts_view/policy_list/row_0/background"), clipped=True),
            ),
        )
        ev = build_edicts_policies_view(_snap(ew), ew)
        self.assertTrue(bool(next(i for i in ev.items if i.item_id == "edicts:policies:collapse_all").hint))
        pol_clip = next(i for i in ev.items if i.item_id == "edicts:policy:0")
        self.assertTrue(pol_clip.clipped)
        self.assertEqual(pol_clip.hint, "")

        lw_main = WindowSnapshot("leaders_view", "interface/leaders_view.gui", 0x41, "leaders_view", True, True, True, 50, (_w("name", WidgetKind.TEXT, "Capitano", "leaders_view/list/row_0/name"),))
        lw_pool = WindowSnapshot("leaders_view", "interface/leaders_view.gui", 0x42, "leaders_view", True, True, True, 50, (_w("name", WidgetKind.TEXT, "Recluta", "leaders_view/leader_pool/row_0/name"),))
        self.assertEqual(build_leaders_view(_snap(lw_main), lw_main).focus_key, "leaders_view:main")
        self.assertEqual(build_leaders_view(_snap(lw_pool), lw_pool).focus_key, "leaders_view:pool")

        mg = WindowSnapshot("maingui", "interface/main.gui", 0x43, "maingui", True, True, True, 10, ())
        mb = WindowSnapshot(
            "main_bottom", "interface/main_bottom.gui", 0x44, "main_bottom", True, True, False, 12,
            (
                _w("system_rename_button", WidgetKind.BUTTON, "", "main_bottom/system_rename_button"),
                _w("button_topbar_help", WidgetKind.BUTTON, "", "main_bottom/button_topbar_help"),
                _w("toggle_mapmode_sectors", WidgetKind.BUTTON, "", "main_bottom/toggle_mapmode_sectors"),
                _w("button_topbar_chat", WidgetKind.BUTTON, "", "main_bottom/button_topbar_chat"),
                _w("button", WidgetKind.BUTTON, "", "main_bottom/button"),
            ),
        )
        sn = ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1234, "4.6.2", "maingui", 0, ViewportInfo(1536, 864, 1.0, 1.0, 1536, 864, 0, 0), (mg, mb), 1.0)
        hv = build_ingame_hud_view(sn, mg)
        b_ids = {i.item_id: i for i in hv.items if i.item_id.startswith("hud:bottom:")}
        self.assertIn("hud:bottom:system_rename_button", b_ids)
        self.assertIn("hud:bottom:button_topbar_help", b_ids)
        self.assertIn("hud:bottom:toggle_mapmode_sectors", b_ids)
        self.assertEqual(b_ids["hud:bottom:system_rename_button"].label, "Rinomina sistema")
        self.assertTrue(bool(b_ids["hud:bottom:toggle_mapmode_sectors"].hint))
        self.assertNotIn("hud:bottom:button_topbar_chat", b_ids)
        self.assertNotIn("hud:bottom:button", b_ids)


if __name__ == "__main__":
    unittest.main()
