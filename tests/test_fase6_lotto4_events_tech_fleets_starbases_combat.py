"""Tests for Fase 6 Lotto 4 (v1.8.4): event, technology, fleet, fleet_manager, ship_designer, starbase, combat."""

from __future__ import annotations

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
from stellaris_core.views.combat_view import build_combat_stats_view, build_combat_view, format_combat_summary
from stellaris_core.views.event_view import build_event_view
from stellaris_core.views.fleet_manager_view import build_fleet_manager_view
from stellaris_core.views.fleet_view import build_fleet_view
from stellaris_core.views.ship_designer_view import build_ship_subview
from stellaris_core.views.starbase_view import build_starbase_view
from stellaris_core.views.technology_view import build_technology_view


def _w(name: str, kind: WidgetKind, text: str, path: str, x: int = 100, y: int = 100, enabled: bool = True, checked: bool | None = None) -> RawWidgetNode:
    return RawWidgetNode(abs(hash((name, path, x, y, text))) & 0xFFFFFF, name, kind, text, True, enabled, False, checked, False, False, 10, GuiRect(x, y, 120, 28, ScreenPoint(x + 60, y + 14)), path)


def _snap(win: WindowSnapshot) -> ProbeSnapshot:
    vp = ViewportInfo(1536, 864, 1.0, 1.0, 1536, 864, 0, 0)
    return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1234, "4.6.2", win.name, 0, vp, (win,), 1.0)


class TestFase6Lotto4Views(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_version_is_semver(self) -> None:
        self.assertRegex(ADDON_VERSION, r"^\d+\.\d+\.\d+$")

    def test_event_and_combat_hints_and_loss_prefixes(self) -> None:
        i18n.set_language("it")
        ew = WindowSnapshot("event_window", "interface/eventwindow.gui", 0x1, "event_window", True, True, True, 80, (_w("title", WidgetKind.TEXT, "Anomalia", "event_window/title"), _w("event_option_button", WidgetKind.BUTTON, "Esplora", "event_window/options/event_option_button"), _w("event_option_button", WidgetKind.BUTTON, "Ignora", "event_window/options/opt2/event_option_button", enabled=False)))
        ev = build_event_view(_snap(ew), ew)
        self.assertTrue(bool(next(i for i in ev.items if i.item_id == "event:opt:0").hint))
        self.assertEqual(next(i for i in ev.items if i.item_id == "event:opt:1").hint, "")

        csw = WindowSnapshot("combat_stats_view", "interface/combat_stats.gui", 0x2, "combat_stats_view", True, True, True, 70, (_w("ship_count_lost", WidgetKind.TEXT, "2", "combat_stats_view/left/ship_count_lost"), _w("ship_count_lost", WidgetKind.TEXT, "5", "combat_stats_view/right/ship_count_lost")))
        csv = build_combat_stats_view(_snap(csw), csw)
        lost = [i for i in csv.items if i.item_id.startswith("combat_stats:lost:")]
        self.assertEqual([i.label for i in lost], ["Navi alleate perse", "Navi nemiche perse"])
        summary = format_combat_summary(csv)
        self.assertIn("Navi alleate perse: 2", summary)
        self.assertIn("Navi nemiche perse: 5", summary)

        cw = WindowSnapshot("combat_view", "interface/combat_view.gui", 0x3, "combat_view", True, True, True, 70, (_w("emergency_ftl", WidgetKind.BUTTON, "Ritirata", "combat_view/emergency_ftl"), _w("focus_on", WidgetKind.BUTTON, "Centra", "combat_view/focus_on")))
        cv = build_combat_view(_snap(cw), cw)
        self.assertEqual(next(i for i in cv.items if i.item_id == "combat:action:retreat").hint, "")
        self.assertTrue(bool(next(i for i in cv.items if i.item_id == "combat:action:focus").hint))

    def test_technology_focus_keys_and_tab_checked(self) -> None:
        i18n.set_language("it")
        ov = WindowSnapshot("technology_view", "interface/technology_view.gui", 0x10, "technology_view", True, True, True, 50, (_w("area_name", WidgetKind.TEXT, "Fisica", "technology_view/area_0/area_name"), _w("select", WidgetKind.BUTTON, "Seleziona", "technology_view/area_0/choose/select")))
        self.assertEqual(build_technology_view(_snap(ov), ov).focus_key, "technology_view:overview")

        sw = WindowSnapshot("technology_view", "interface/technology_view.gui", 0x11, "technology_view", True, True, True, 50, (_w("name", WidgetKind.TEXT, "Laser", "technology_view/select_window/list/row_0/name"), _w("select", WidgetKind.BUTTON, "Ricerca", "technology_view/select_window/list/row_0/select")))
        sv = build_technology_view(_snap(sw), sw)
        self.assertEqual(sv.focus_key, "technology_view:select")
        self.assertTrue(bool(next(i for i in sv.items if i.item_id.startswith("tech:pick:")).hint))

        rw = WindowSnapshot("technology_view", "interface/technology_view.gui", 0x12, "technology_view", True, True, True, 50, (_w("tab_physics_active", WidgetKind.BUTTON, "Fisica", "technology_view/researched_window/tab_physics_active"), _w("tab_society", WidgetKind.BUTTON, "Sociologia", "technology_view/researched_window/tab_society")))
        rv = build_technology_view(_snap(rw), rw)
        self.assertEqual(rv.focus_key, "technology_view:researched")
        self.assertTrue(next(i for i in rv.items if i.item_id == "tech:res_tab:tab_physics_active").checked)
        self.assertFalse(next(i for i in rv.items if i.item_id == "tech:res_tab:tab_society").checked)

    def test_fleet_order_section_before_ships_and_stable_ids(self) -> None:
        i18n.set_language("it")
        fw = WindowSnapshot(
            "fleet_view", "interface/fleet_view.gui", 0x20, "fleet_view", True, True, True, 50,
            (
                _w("ship_name", WidgetKind.TEXT, "Corvetta Alfa", "fleet_view/ships/row_0/ship_name"),
                _w("inspect", WidgetKind.BUTTON, "", "fleet_view/ships/row_0/inspect"),
                _w("move", WidgetKind.BUTTON, "Muovi", "fleet_view/orders/move"),
                _w("disband", WidgetKind.BUTTON, "Sciogli", "fleet_view/orders/disband"),
            ),
        )
        fv = build_fleet_view(_snap(fw), fw)
        self.assertLess(fv.sections.index("Ordini Rapidi"), fv.sections.index("Navi della Flotta"))
        order_ids = [i.item_id for i in fv.items if i.item_id.startswith("fleet:order:")]
        self.assertEqual(order_ids, ["fleet:order:move", "fleet:order:disband"])
        self.assertTrue(bool(next(i for i in fv.items if i.item_id == "fleet:order:move").hint))
        self.assertEqual(next(i for i in fv.items if i.item_id == "fleet:order:disband").hint, "")

    def test_fleet_manager_ship_designer_and_starbase(self) -> None:
        i18n.set_language("it")
        fm_side = WindowSnapshot(
            "fleet_manager_view", "interface/fleet_manager_view.gui", 0x30, "fleet_manager_view", True, True, True, 50,
            (
                _w("name", WidgetKind.TEXT, "Corvetta", "fleet_manager_view/fleet_manager_side_view/available_designs_grid/row_0/name"),
                _w("cost", WidgetKind.TEXT, "100 Leghe", "fleet_manager_view/fleet_manager_side_view/available_designs_grid/row_0/cost"),
                _w("select", WidgetKind.BUTTON, "", "fleet_manager_view/fleet_manager_side_view/available_designs_grid/row_0/select"),
                _w("close", WidgetKind.BUTTON, "", "fleet_manager_view/fleet_manager_side_view/close"),
            ),
        )
        fmv = build_fleet_manager_view(_snap(fm_side), fm_side)
        self.assertEqual(fmv.focus_key, "fleet_manager_view:side")
        des = next(i for i in fmv.items if i.item_id == "fm:side:design:0")
        self.assertTrue(des.announce_value)
        self.assertIn("100 Leghe", des.describe(1, 2))

        sd = WindowSnapshot(
            "ship_designer_view", "interface/ship_designer.gui", 0x31, "ship_designer_view", True, True, True, 50,
            (
                _w("auto_design", WidgetKind.CHECKBOX, "Auto", "ship_designer_view/auto_design", checked=True),
                _w("hp", WidgetKind.TEXT, "Scafo 300", "ship_designer_view/stats/hp"),
            ),
        )
        sdv = build_ship_subview(_snap(sd), sd)
        warn = next(i for i in sdv.items if i.item_id.endswith(":info:auto_design_warning"))
        self.assertEqual(warn.section, "Avvisi Progetto")
        self.assertIn("Specifiche e Statistiche", sdv.sections)

        sb = WindowSnapshot(
            "starbase_view", "interface/starbase_view.gui", 0x32, "starbase_view", True, True, True, 50,
            (
                _w("name", WidgetKind.TEXT, "Cantiere", "starbase_view/starbase_side_view/row_0/name"),
                _w("desc", WidgetKind.TEXT, "Costruisce navi", "starbase_view/starbase_side_view/row_0/desc"),
                _w("build", WidgetKind.BUTTON, "", "starbase_view/starbase_side_view/row_0/build"),
                _w("previous_starbase", WidgetKind.BUTTON, "", "starbase_view/previous_starbase"),
            ),
        )
        sbv = build_starbase_view(_snap(sb), sb)
        self.assertEqual(sbv.focus_key, "starbase_view:side")
        si = next(i for i in sbv.items if i.item_id == "starbase:side:item:0")
        self.assertTrue(si.announce_value)
        self.assertIn("Alt Freccia Sinistra", next(i for i in sbv.items if i.item_id == "starbase:action:previous_starbase").hint)

        sb_q = WindowSnapshot(
            "starbase_view", "interface/starbase_view.gui", 0x33, "starbase_view", True, True, True, 50,
            (
                _w("name", WidgetKind.TEXT, "Corvetta in coda", "starbase_view/build_queue_list/row_0/name"),
                _w("bg", WidgetKind.BUTTON, "", "starbase_view/build_queue_list/row_0/bg"),
            ),
        )
        sbqv = build_starbase_view(_snap(sb_q), sb_q)
        q0 = next(i for i in sbqv.items if i.item_id == "starbase:queue:0")
        self.assertNotIn("avvia la costruzione", q0.hint.lower())
        self.assertIn("coda", q0.hint.lower())

        fm_main = WindowSnapshot(
            "fleet_manager_view", "interface/fleet_manager_view.gui", 0x34, "fleet_manager_view", True, True, True, 50,
            (
                _w("reinforce_all", WidgetKind.BUTTON, "Rinforza Tutte", "fleet_manager_view/reinforce_all"),
                _w("create_new_fleet", WidgetKind.BUTTON, "Crea Nuovo", "fleet_manager_view/create_new_fleet"),
            ),
        )
        fmm = build_fleet_manager_view(_snap(fm_main), fm_main)
        self.assertTrue(bool(next(i for i in fmm.items if i.item_id == "fm:global:reinforce_all").hint))
        self.assertTrue(bool(next(i for i in fmm.items if i.item_id == "fm:global:create_new_fleet").hint))

    def test_navigation_section_kind_fallback_after_item_replaced(self) -> None:
        from stellaris_core.navigation import NavigationState
        from stellaris_core.views.models import VirtualItem, VirtualItemKind, VirtualView

        nav = NavigationState()
        ov1 = VirtualView(
            "technology_view", "Ricerca", "", ("Fisica", "Ingegneria"),
            (
                VirtualItem("tech:area:fisica", "Fisica", "", VirtualItemKind.TEXT, True, None, False, "Fisica", None),
                VirtualItem("tech:change:fisica", "Cambia", "", VirtualItemKind.BUTTON, True, None, False, "Fisica", None),
                VirtualItem("tech:area:ingegneria", "Ingegneria", "", VirtualItemKind.TEXT, True, None, False, "Ingegneria", None),
                VirtualItem("tech:change:ingegneria", "Cambia", "", VirtualItemKind.BUTTON, True, None, False, "Ingegneria", None),
            ),
            focus_key="technology_view:overview",
        )
        nav.apply_view(ov1)
        nav.jump_to_index(3)
        sub = VirtualView(
            "technology_view", "Scegli", "", ("Tech",),
            (VirtualItem("tech:pick:0", "Laser", "", VirtualItemKind.BUTTON, True, None, False, "Tech", None),),
            focus_key="technology_view:select",
        )
        nav.apply_view(sub)
        ov2 = VirtualView(
            "technology_view", "Ricerca", "", ("Fisica", "Ingegneria"),
            (
                VirtualItem("tech:area:fisica", "Fisica", "", VirtualItemKind.TEXT, True, None, False, "Fisica", None),
                VirtualItem("tech:change:fisica", "Cambia", "", VirtualItemKind.BUTTON, True, None, False, "Fisica", None),
                VirtualItem("tech:area:ingegneria", "Ingegneria", "", VirtualItemKind.TEXT, True, None, False, "Ingegneria", None),
                VirtualItem("tech:choose:ingegneria", "Seleziona", "", VirtualItemKind.BUTTON, True, None, False, "Ingegneria", None),
            ),
            focus_key="technology_view:overview",
        )
        nav.apply_view(ov2)
        self.assertEqual(nav.current_item().item_id, "tech:choose:ingegneria")


if __name__ == "__main__":
    unittest.main()
