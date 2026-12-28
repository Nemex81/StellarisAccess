"""Tests for Fase 5 Lotto 3: fleet_view, planet_view 4.6.2, market_view, council_view, DT-1/DT-4."""

from __future__ import annotations

import pathlib
import sys
import unittest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

from fake_oldgui_memory import OldGuiWorldBuilder
from stellaris_core import i18n
from stellaris_core.controller import AccessibilityController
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
from stellaris_core.speech_pipeline import SpeechPipeline
from stellaris_core.text_cleaner import clean_stellaris_text
from stellaris_core.views.fleet_view import build_fleet_view
from stellaris_core.views.government_view import build_council_view, format_government_summary
from stellaris_core.views.market_view import build_market_view
from stellaris_core.views.models import VirtualItemKind
from stellaris_core.views.planet_view import build_planet_view
from stellaris_core.widget_labels import resolve_widget_label
from stellaris_platform.localisation_loader import StellarisLocalisationResolver
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider


class _DummyClock:
    def __init__(self) -> None:
        self._t = 1.0

    def __call__(self) -> float:
        self._t += 0.01
        return self._t


def _node(
    name: str,
    kind: WidgetKind,
    text: str = "",
    *,
    path: str,
    x: int = 100,
    y: int = 100,
    enabled: bool = True,
    checked: bool | None = None,
    sprite_name: str = "",
    visible: bool = True,
) -> RawWidgetNode:
    return RawWidgetNode(
        address=abs(hash((name, path, x, y, text))) & 0xFFFFFF,
        name=name,
        kind=kind,
        text=text,
        visible=visible,
        enabled=enabled,
        transparent=False,
        checked=checked,
        focused=False,
        covered=False,
        z_index=10,
        rect=GuiRect(x, y, 24, 24, ScreenPoint(x, y)),
        container_path=path,
        sprite_name=sprite_name,
    )


def _snap(win: WindowSnapshot) -> ProbeSnapshot:
    vp = ViewportInfo(1536, 864, 1.0, 1.0, 1536, 864, 0, 0)
    return ProbeSnapshot(
        status=ProviderStatus.READY,
        reason="ok",
        timestamp=1.0,
        process_id=1234,
        build_version="4.6.2",
        active_window_name=win.name,
        focused_widget_addr=0,
        viewport=vp,
        windows=(win,),
        read_duration_ms=1.0,
    )


class TestLotto3FleetPlanetMarketCouncil(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_raw_widget_to_dict_includes_sprite_name(self) -> None:
        n = _node("btn", WidgetKind.BUTTON, "", path="fleet_view/orders/row_0/button", sprite_name="GFX_fleet_order_button_survey")
        self.assertEqual(n.to_dict()["sprite_name"], "GFX_fleet_order_button_survey")

    def test_dt1_compiled_icon_closing_delimiter_preserves_planet_name(self) -> None:
        i18n.set_language("it")
        self.assertEqual(clean_stellaris_text("\x13sector_capital\x13Terra"), "Capitale di settore Terra")
        self.assertEqual(clean_stellaris_text("\x13energy\x13\x13minerals\x13"), "Crediti energetici Minerali")
        self.assertEqual(clean_stellaris_text("\x13energy|0 100"), "Crediti energetici 100")

    def test_fleet_view_orders_sprites_ship_disband_and_escape_close(self) -> None:
        i18n.set_language("it")
        b_survey = _node(
            "button", WidgetKind.BUTTON, "",
            path="fleet_view/fleets/row_0/orders_small/orders/row_0/button",
            sprite_name="GFX_fleet_order_button_survey_selected",
        )
        b_survey_dup = _node(
            "button", WidgetKind.BUTTON, "",
            path="fleet_view/header/orders/orders/row_0/button",
            sprite_name="GFX_fleet_order_button_survey_selected",
        )
        b_hdr = _node("header_button", WidgetKind.BUTTON, "", path="fleet_view/fleets/row_0/top/header_button")
        b_ren_ldr = _node("rename_leader", WidgetKind.BUTTON, "René Hébert", path="fleet_view/fleets/row_0/portrait_container/rename_leader")
        t_ship = _node("ship_name", WidgetKind.TEXT, "UNS Pioniere", path="fleet_view/fleets/row_0/ships/row_0/ship_name")
        b_ship_dis = _node("disband", WidgetKind.BUTTON, "", path="fleet_view/fleets/row_0/ships/row_0/disband")
        b_ship_ins = _node("inspect", WidgetKind.BUTTON, "", path="fleet_view/fleets/row_0/ships/row_0/inspect")
        b_fleet_dis = _node("disband", WidgetKind.BUTTON, "", path="fleet_view/fleets/row_0/top/disband")
        b_close = _node("close", WidgetKind.BUTTON, "", path="fleet_view/header/close")
        b_cancel_auto = _node("cancel_fleet_automation", WidgetKind.BUTTON, "", path="fleet_view/fleets/row_0/cancel_fleet_automation")

        self.assertEqual(resolve_widget_label(b_survey), "Rileva sistema (attivo)")
        win = WindowSnapshot(
            "fleet_view", "interface/fleet_view.gui", 0x100, "fleet_view", True, True, True, 50,
            (b_survey, b_survey_dup, b_hdr, b_ren_ldr, t_ship, b_ship_dis, b_ship_ins, b_fleet_dis, b_close, b_cancel_auto),
        )
        view = build_fleet_view(_snap(win), win)
        labels = [i.label for i in view.items]
        self.assertEqual(labels.count("Rileva sistema (attivo)"), 1)
        self.assertNotIn("René Hébert", labels)
        self.assertFalse(any("header_button" in i.item_id for i in view.items))
        self.assertIn("Sciogli nave UNS Pioniere", labels)
        self.assertIn("Ispeziona nave UNS Pioniere", labels)
        self.assertIn("Sciogli flotta", labels)
        self.assertFalse(any(i.item_id == "fleet:btn:inspect" for i in view.items))

        # EN check for fleetview_inspect_army & focus_on exact match
        i18n.set_language("en")
        army_btn = _node("inspect_army", WidgetKind.BUTTON, "", path="planet_view/armies_window/inspect_army", sprite_name="GFX_fleetview_inspect_army")
        self.assertEqual(resolve_widget_label(army_btn), "Inspect army")
        focus_btn = _node("btn", WidgetKind.BUTTON, "", path="fleet_view/top/btn", sprite_name="GFX_focus_on")
        self.assertEqual(resolve_widget_label(focus_btn), "Focus")
        merc_btn = _node("button", WidgetKind.BUTTON, "", path="fleet_view/orders/button", sprite_name="GFX_fleet_action_button_turn_into_merc")
        self.assertEqual(resolve_widget_label(merc_btn), "Form mercenary enclave")
        i18n.set_language("it")
        self.assertEqual(resolve_widget_label(merc_btn), "Crea enclave mercenaria")

        # Controller Escape smart-close targets fleet:btn:close (not cancel_fleet_automation)
        clicked: list[tuple[int, int]] = []

        class _Prov:
            def read_snapshot(self):
                return _snap(win)

        class _Exec:
            def click_client(self, x: int, y: int):
                clicked.append((x, y))
                return True, "ok"

            def send_escape(self):
                return True, "ok"

        class _Sink:
            def speak(self, text, interrupt=True):
                pass

            def cancel(self):
                pass

            def tone(self, hz, ms, vol=28):
                pass

        ctrl = AccessibilityController(provider=_Prov(), executor=_Exec(), speech=SpeechPipeline(sink=_Sink()))
        ctrl.poll_once()
        self.assertTrue(ctrl.go_back())
        self.assertEqual(clicked, [(b_close.rect.client_center.x, b_close.rect.client_center.y)])

    def test_planet_view_462_buildings_armies_uncolonized_and_housing(self) -> None:
        i18n.set_language("it")
        win = WindowSnapshot(
            "planet_view", "interface/planet_view.gui", 0x200, "planet_view", True, True, True, 50,
            (
                _node("planet_name", WidgetKind.TEXT, "Terra", path="planet_view/planet_name"),
                _node("planet_housing_amount", WidgetKind.TEXT, "272.0", path="planet_view/planet_housing_amount"),
                _node("zone_title", WidgetKind.TEXT, "Archivi", path="planet_view/summary_window/colonizable_planet_window/districts_window/main_districts_grid_box/row_0/zones_grid_box/row_0/zone_title"),
                _node("open_building_button", WidgetKind.BUTTON, "", path="planet_view/summary_window/colonizable_planet_window/districts_window/main_districts_grid_box/row_0/zones_grid_box/row_0/buildings_box/row_0/open_building_button"),
                _node("building_icon", WidgetKind.ICON, "Laboratori di Ricerca", path="planet_view/summary_window/colonizable_planet_window/districts_window/main_districts_grid_box/row_0/zones_grid_box/row_0/buildings_box/row_0/building_icon"),
                _node("upgrade_building", WidgetKind.BUTTON, "", path="planet_view/summary_window/colonizable_planet_window/districts_window/main_districts_grid_box/row_0/zones_grid_box/row_0/buildings_box/row_0/upgrade_building"),
                _node("open_building_button", WidgetKind.BUTTON, "", path="planet_view/summary_window/colonizable_planet_window/districts_window/main_districts_grid_box/row_0/zones_grid_box/row_0/buildings_box/row_1/open_building_button"),
                _node("zone_title", WidgetKind.TEXT, "Industria Mista", path="planet_view/summary_window/colonizable_planet_window/districts_window/main_districts_grid_box/row_0/zones_grid_box/row_1/zone_title"),
                _node("open_building_button", WidgetKind.BUTTON, "", path="planet_view/summary_window/colonizable_planet_window/districts_window/main_districts_grid_box/row_0/zones_grid_box/row_1/buildings_box/row_0/open_building_button"),
                _node("building_icon", WidgetKind.ICON, "Fonderia", path="planet_view/summary_window/colonizable_planet_window/districts_window/main_districts_grid_box/row_0/zones_grid_box/row_1/buildings_box/row_0/building_icon"),
                _node("deploy_in_orbit_text", WidgetKind.TEXT, "Schiera in orbita", path="planet_view/armies_window/deploy_in_orbit_text"),
                _node("deploy_in_orbit_checkbox", WidgetKind.CHECKBOX, "", path="planet_view/armies_window/deploy_in_orbit_checkbox", checked=True),
                _node("include_in_army_builder_text", WidgetKind.TEXT, "Includi nel costruttore armate", path="planet_view/armies_window/include_in_army_builder_text"),
                _node("army_builder_checkbox", WidgetKind.CHECKBOX, "", path="planet_view/armies_window/army_builder_checkbox", checked=False),
            ),
        )
        view = build_planet_view(_snap(win), win)
        housing = next(i for i in view.items if i.item_id == "planet:stat:housing")
        self.assertEqual(housing.value, "272")
        slot_items = [i for i in view.items if i.item_id.startswith("planet:bldg_slot:")]
        self.assertEqual(len(slot_items), 3)
        self.assertTrue(any("Archivi: Laboratori di Ricerca (1)" in i.label for i in slot_items))
        self.assertTrue(any("Archivi: Slot edificio vuoto (2)" in i.label for i in slot_items))
        self.assertTrue(any("Industria Mista: Fonderia (1)" in i.label for i in slot_items))
        self.assertTrue(any(i.label == "Aggiorna Laboratori di Ricerca" for i in view.items))
        chk_dep = next(i for i in view.items if i.kind == VirtualItemKind.CHECKBOX and i.label == "Schiera in orbita")
        self.assertTrue(chk_dep.checked)
        self.assertFalse(any(i.kind == VirtualItemKind.TEXT and i.label == "Schiera in orbita" for i in view.items))

        # Uncolonizable planet suppresses colony_rename_button and exposes resources & description
        win_unc = WindowSnapshot(
            "planet_view", "interface/planet_view.gui", 0x201, "planet_view", True, True, True, 50,
            (
                _node("planet_name", WidgetKind.TEXT, "Marte", path="planet_view/planet_name"),
                _node("colony_rename_button", WidgetKind.BUTTON, "", path="planet_view/colony_rename_button"),
                _node("planetary_resources_title", WidgetKind.TEXT, "Risorse", path="planet_view/summary_window/uncolonizable_planet_window/planetary_resources_title"),
                _node("planetary_resources_amount", WidgetKind.TEXT, "10", path="planet_view/summary_window/uncolonizable_planet_window/planetary_resources_amount"),
                _node("planet_desc", WidgetKind.TEXT, "Pianeta arido.", path="planet_view/summary_window/uncolonizable_planet_window/planet_desc"),
            ),
        )
        v_unc = build_planet_view(_snap(win_unc), win_unc)
        self.assertFalse(any(i.item_id == "planet:action:colony_rename_button" for i in v_unc.items))
        self.assertEqual(next(i for i in v_unc.items if i.item_id == "planet:stat:planetary_resources").value, "10")
        self.assertEqual(next(i for i in v_unc.items if i.item_id == "planet:stat:desc").value, "Pianeta arido.")

    def test_market_view_resolves_resource_names_and_clean_stock(self) -> None:
        i18n.set_language("it")
        win = WindowSnapshot(
            "market_view", "interface/market_view.gui", 0x300, "market_view", True, True, True, 50,
            (
                _node("resource_amount", WidgetKind.TEXT, "Crediti energetici 8.6K", path="market_view/market/resources_grid/row_0/resource_amount"),
                _node("tile", WidgetKind.BUTTON, "", path="market_view/market/resources_grid/row_0/tile", checked=True),
                _node("resource_amount", WidgetKind.TEXT, "3.1K", path="market_view/market/resources_grid/row_1/resource_amount"),
                _node("tile", WidgetKind.BUTTON, "", path="market_view/market/resources_grid/row_1/tile"),
                _node("resource_amount", WidgetKind.TEXT, "5.3K", path="market_view/market/resources_grid/row_2/resource_amount"),
                _node("resource_amount", WidgetKind.TEXT, "2.2K", path="market_view/market/resources_grid/row_3/resource_amount"),
                _node("resource_amount", WidgetKind.TEXT, "1.1K", path="market_view/market/resources_grid/row_4/resource_amount"),
            ),
        )
        view = build_market_view(_snap(win), win)
        res_items = [i for i in view.items if i.item_id.startswith("market:res:")]
        self.assertEqual([i.item_id for i in res_items], [
            "market:res:energy", "market:res:minerals", "market:res:food",
            "market:res:consumer_goods", "market:res:alloys",
        ])
        self.assertEqual(res_items[0].value, "8.6K")
        self.assertFalse(any("Risorsa " in i.label for i in res_items))

    def test_council_view_dedicated_parser_and_legacy_summary_compat(self) -> None:
        i18n.set_language("it")
        win = WindowSnapshot(
            "council_view", "interface/council_view.gui", 0x400, "council_view", True, True, True, 50,
            (
                _node("tab_council", WidgetKind.BUTTON, "Consiglio", path="council_view/tab_council"),
                _node("tab_edicts_and_policies", WidgetKind.BUTTON, "Politiche & Editti", path="council_view/tab_edicts_and_policies"),
                _node("government_name", WidgetKind.TEXT, "Democrazia Rappresentativa", path="council_view/government_name"),
                _node("ov_0", WidgetKind.TEXT, "Xenofilo", path="council_view/council_sidebar_small/ethics/ethic_xenophile"),
                _node("agenda_name", WidgetKind.TEXT, "Opportunità Infinite", path="council_view/council_agenda_container/agenda_name"),
                _node("agenda_progress_bar", WidgetKind.ICON, "62%", path="council_view/council_agenda_container/agenda_progress_bar"),
                _node("edict_fund", WidgetKind.TEXT, "0 / 15", path="council_view/active_edicts_container/edict_fund"),
                _node("councilor_title", WidgetKind.TEXT, "Presidente", path="council_view/ruler_container/councilor_title"),
                _node("name_with_title_text", WidgetKind.TEXT, "Presidente Dolores Muwanga", path="council_view/ruler_container/on_hover_container/name_with_title_text"),
                _node("ov_0", WidgetKind.TEXT, "Occhio per il Talento", path="council_view/ruler_container/traits_overlapping_box/trait_ruler_eye_for_talent"),
                _node("assign_character_button", WidgetKind.BUTTON, "", path="council_view/ruler_container/assign_character_button"),
                _node("close_button", WidgetKind.BUTTON, "", path="council_view/close_button"),
            ),
        )
        view = build_council_view(_snap(win), win)
        self.assertIn("Democrazia Rappresentativa", format_government_summary(view))
        self.assertIn("Xenofilo", format_government_summary(view))
        self.assertIn("62%", format_government_summary(view))
        self.assertTrue(any(i.item_id == "gov:tab:edicts" for i in view.items))
        self.assertTrue(any(i.item_id == "gov:action:close" for i in view.items))
        self.assertEqual(next(i for i in view.items if i.item_id == "gov:council:edict_fund").label, "Fondo Editti")
        self.assertEqual(next(i for i in view.items if i.item_id == "gov:council:edict_fund").value, "0 / 15")
        self.assertEqual(next(i for i in view.items if i.item_id == "gov:council:agenda").value, "avanzamento 62%")
        ruler = next(i for i in view.items if i.item_id == "gov:councilor:ruler")
        self.assertEqual(ruler.label, "Presidente")
        self.assertIn("Dolores Muwanga", ruler.value)
        self.assertNotIn("Presidente ", ruler.value)
        self.assertIn("Occhio per il Talento", ruler.value)
        self.assertEqual(next(i for i in view.items if i.item_id == "gov:council:ethics").value, "Xenofilo")

    def test_oldgui_council_hover_names_and_agenda_progress_fail_closed(self) -> None:
        wb = OldGuiWorldBuilder()
        cv = wb.make_container("council_view", visible=True)
        hover = wb.make_container("on_hover_container", visible=False)
        t_name = wb.make_instant_text(text="Dolores Muwanga", visible=True)
        t_secret = wb.make_instant_text(text="HIDDEN_NOISE", visible=True)
        wb.set_collection(hover, "instantTextBoxType", [("name_with_title_text", t_name), ("other_text", t_secret)])
        wb.set_collection(cv, "containerWindowType", [("on_hover_container", hover)])

        # agenda_progress_bar with bogus +0x160 (must NOT be dereferenced!) and frame=45
        ic_bar = wb.mem.alloc(0x200)
        ic_vt = wb.base + 0x2500000
        wb.mem.write_u64(ic_bar + 0x00, ic_vt)
        wb.mem.write_u8(ic_bar + 0x09, 1)
        wb.mem.write_u8(ic_bar + 0x15, 1)
        wb.mem.write_u64(ic_bar + 0x40, wb.gui_ptr)
        gn = wb.mem.alloc(0x200)
        wb.mem.write_u64(gn + 0x160, 0xDEAD0000BEEF)  # invalid ptr; must be skipped!
        wb.mem.write_u16(gn + 0x1A8, 45)
        wb.mem.write_u64(ic_bar + 0x188, gn)
        ag_box = wb.make_container("council_agenda_container", visible=True)
        wb.set_collection(ag_box, "iconType", [("agenda_progress_bar", ic_bar)])
        wb.set_collection(cv, "containerWindowType", [("on_hover_container", hover), ("council_agenda_container", ag_box)])

        wb.set_frontend_views({0: cv})
        loc = StellarisLocalisationResolver(entries={"building_research_lab_1": "Laboratori di Ricerca"})
        prov = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=_DummyClock(), skip_hidden_subtrees=True, localisation=loc)
        s0 = prov.read_snapshot()
        cv_win = prov._build_window_snapshot(cv, "council_view", "council_view", wb.gui_ptr, wb.base, s0.viewport, 0, {}, None)
        assert cv_win is not None
        texts = [w.text for w in cv_win.widgets if w.text]
        self.assertIn("Dolores Muwanga", texts)
        self.assertNotIn("HIDDEN_NOISE", texts)
        bar = next(w for w in cv_win.widgets if w.name == "agenda_progress_bar")
        self.assertEqual(bar.text, "45%")

        # agenda_progress_bar frame=0 emits "0%"
        wb.mem.write_u16(gn + 0x1A8, 0)
        cv_win0 = prov._build_window_snapshot(cv, "council_view", "council_view", wb.gui_ptr, wb.base, s0.viewport, 0, {}, None)
        assert cv_win0 is not None
        bar0 = next(w for w in cv_win0.widgets if w.name == "agenda_progress_bar")
        self.assertEqual(bar0.text, "0%")

        # building_icon GFX_building_research_lab_1 resolves via localisation
        bi = wb.mem.alloc(0x200)
        wb.mem.write_u64(bi + 0x00, ic_vt)
        wb.mem.write_u8(bi + 0x09, 1)
        wb.mem.write_u8(bi + 0x15, 1)
        wb.mem.write_u64(bi + 0x40, wb.gui_ptr)
        b_gn = wb.mem.alloc(0x200)
        b_sp = wb.mem.alloc(0x100)
        sp_b = b"GFX_building_research_lab_1"
        sp_buf = wb.mem.alloc(len(sp_b) + 8)
        wb.mem.write(sp_buf, sp_b + b"\x00")
        wb.mem.write_u64(b_sp + 0x18, sp_buf)
        wb.mem.write_u64(b_sp + 0x18 + 0x10, len(sp_b))
        wb.mem.write_u64(b_sp + 0x18 + 0x18, len(sp_b) + 7)
        wb.mem.write_u64(b_gn + 0x160, b_sp)
        wb.mem.write_u64(bi + 0x188, b_gn)
        bbox = wb.make_container("buildings_box", visible=True)
        wb.set_collection(bbox, "iconType", [("building_icon", bi)])
        b_snap = prov._build_window_snapshot(bbox, "buildings_box", "planet_view", wb.gui_ptr, wb.base, s0.viewport, 0, {}, None)
        assert b_snap is not None
        self.assertEqual(next(w for w in b_snap.widgets if w.name == "building_icon").text, "Laboratori di Ricerca")

        # leader_trait_ prefix fallback stripping (when key is absent from loc map)
        ov_node = wb.mem.alloc(0x80)
        ov_item = wb.mem.alloc(0xC0)
        ov_data = wb.mem.alloc(0x80)
        lt_b = b"leader_trait_spycraft"
        lt_buf = wb.mem.alloc(len(lt_b) + 8)
        wb.mem.write(lt_buf, lt_b + b"\x00")
        wb.mem.write_u64(ov_data + 0x20, lt_buf)
        wb.mem.write_u64(ov_data + 0x20 + 0x10, len(lt_b))
        wb.mem.write_u64(ov_data + 0x20 + 0x18, len(lt_b) + 7)
        wb.mem.write_u64(ov_item + 0x80, ov_data)
        wb.mem.write_u64(ov_node + 0x00, ov_item)
        ov_box = wb.make_container("traits_overlapping_box", visible=True)
        ov_vt = wb.base + 0x2792228
        wb.mem.write_u64(ov_box + 0x00, ov_vt)
        wb.mem.write_u64(ov_box + 0x120, ov_node)
        wb.mem.write_u64(ov_box + 0x128, ov_node)
        wb.mem.write_i32(ov_box + 0x130, 1)
        wb.schema["vtables_rva"]["COverlappingElementsBox"] = "0x2792228"
        wb.schema["widgets"]["overlapping_box"] = {
            "gui_object_offset": "0x00",
            "list_head": "0x120",
            "list_tail": "0x128",
            "list_count": "0x130",
            "node_item": "0x00",
            "node_next": "0x10",
            "item_container_offset": "0x50",
            "item_data_offset": "0x80",
            "data_key_std_string": "0x20",
            "max_items": 32,
        }
        ov_res = prov._read_overlapping_box_entries(
            ov_box, "council_view/ruler_container/traits_overlapping_box",
            wb.gui_ptr, wb.base, s0.viewport, True, 0, {}, 10,
        )
        self.assertEqual([w.text for w in ov_res], ["Spycraft"])


if __name__ == "__main__":
    unittest.main()
