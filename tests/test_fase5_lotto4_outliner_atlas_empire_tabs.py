"""Tests for Fase 5 Lotto 4: outliner, atlas/gotobox, system_bodies, empire views, starbase queue, TAB uniformity."""

from __future__ import annotations

import pathlib
import sys
import unittest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

from stellaris_core import i18n
from stellaris_core.atlas_flow import activate_atlas_item
from stellaris_core.controller import AccessibilityController
from stellaris_core.galaxy_atlas import (
    GalaxySnapshot,
    GalaxyStatus,
    StarSystemNode,
)
from stellaris_core.hud_readout_flow import issue_map_center_order
from stellaris_core.interaction_flow import right_click_current
from stellaris_core.models import (
    GuiRect,
    ProbeSnapshot,
    ProviderStatus,
    RawWidgetNode,
    ScreenPoint,
    SystemBodyMapIcon,
    ViewportInfo,
    WidgetKind,
    WindowSnapshot,
)
from stellaris_core.overlay_flow import handle_gotobox_row_async_done
from stellaris_core.speech_pipeline import SpeechPipeline
from stellaris_core.views.diplomacy_view import build_contacts_view
from stellaris_core.views.discoveries_view import build_discoveries_view
from stellaris_core.views.expansion_planner_view import build_expansion_planner_view
from stellaris_core.views.federation_war_view import build_federation_view
from stellaris_core.views.fleet_manager_view import build_fleet_manager_view
from stellaris_core.views.gotobox_view import build_gotobox_view
from stellaris_core.views.government_view import build_council_view, build_factions_view
from stellaris_core.views.leaders_traditions_view import build_leaders_view, build_species_view, build_traditions_view
from stellaris_core.views.models import VirtualItem, VirtualItemKind
from stellaris_core.views.outliner_view import _clean_entity_name, _clean_power_value
from stellaris_core.views.ship_designer_view import build_ship_subview, format_ship_designer_summary
from stellaris_core.views.starbase_view import build_starbase_view, format_starbase_summary
from stellaris_core.views.system_bodies_view import build_system_bodies_view
from stellaris_core.widget_labels import _translate_sprite, resolve_widget_label


def _node(
    name: str,
    kind: WidgetKind,
    text: str = "",
    *,
    path: str,
    x: int = 100,
    y: int = 100,
    w: int = 24,
    h: int = 24,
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
        rect=GuiRect(x, y, w, h, ScreenPoint(x, y)),
        container_path=path,
        sprite_name=sprite_name,
    )


def _snap(win: WindowSnapshot, *, extra_windows: tuple[WindowSnapshot, ...] = ()) -> ProbeSnapshot:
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
        windows=(win,) + extra_windows,
        read_duration_ms=1.0,
    )


class _Sink:
    def __init__(self) -> None:
        self.messages: list[str] = []

    def speak(self, text: str, interrupt: bool = True) -> None:
        self.messages.append(text)

    def cancel(self) -> None:
        pass

    def tone(self, hz: float, ms: int, volume: int = 28) -> None:
        pass


class _Exec:
    def __init__(self, *, async_mode: bool = False) -> None:
        self.async_mode = async_mode
        self.clicks: list[tuple[int, int]] = []
        self.rclicks: list[tuple[int, int]] = []
        self.gotobox: list[str] = []

    def click_client(self, x: int, y: int):
        self.clicks.append((x, y))
        return True, ("dispatched_async" if self.async_mode else "clicked")

    def right_click_client(self, x: int, y: int):
        self.rclicks.append((x, y))
        return True, ("dispatched_async" if self.async_mode else "rclicked")

    def open_gotobox_and_type(self, text: str):
        self.gotobox.append(text)
        return True, ("dispatched_async" if self.async_mode else "typed")

    def send_key_vk(self, vk: int):
        return True, "sent"

    def send_escape(self):
        return True, "escaped"


class TestLotto4OutlinerAtlasEmpireTabs(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_l41_outliner_prefix_and_power_cleanup(self) -> None:
        self.assertEqual(_clean_entity_name("sector_capitalTerra"), "Terra")
        self.assertEqual(_clean_entity_name("Capitale di settore Terra"), "Terra")
        self.assertEqual(_clean_entity_name("Sector capital Earth"), "Earth")
        self.assertEqual(_clean_entity_name("Capitale"), "Capitale")
        self.assertEqual(_clean_entity_name("Capitalia"), "Capitalia")
        self.assertEqual(_clean_power_value("military_power 177"), "177")
        self.assertEqual(_clean_power_value("Potenza militare 188"), "188")
        self.assertEqual(_clean_power_value("Military power 245"), "245")

    def test_l42_gotobox_clip_empty_search_and_async_close(self) -> None:
        i18n.set_language("it")
        win_empty = WindowSnapshot(
            "gotobox", "interface/gotobox.gui", 0x100, "gotobox", True, True, True, 50,
            (_node("edit", WidgetKind.EDITBOX, "Zorgon", path="gotobox/edit"),),
        )
        v_empty = build_gotobox_view(_snap(win_empty), win_empty)
        self.assertEqual(v_empty.subtitle, "Nessun risultato per Zorgon")

        win_clip = WindowSnapshot(
            "gotobox", "interface/gotobox.gui", 0x101, "gotobox", True, True, True, 50,
            (
                _node("list", WidgetKind.LIST, "", path="gotobox/list", x=500, y=200, w=300, h=200),
                _node("name", WidgetKind.TEXT, "Alpha", path="gotobox/list/row_0/name", x=550, y=250),
                _node("button", WidgetKind.BUTTON, "", path="gotobox/list/row_0/button", x=550, y=250),
                _node("name", WidgetKind.TEXT, "Omega", path="gotobox/list/row_1/name", x=550, y=520),
                _node("button", WidgetKind.BUTTON, "", path="gotobox/list/row_1/button", x=550, y=520),
                _node("close", WidgetKind.BUTTON, "", path="gotobox/close", x=800, y=150),
            ),
        )
        v_clip = build_gotobox_view(_snap(win_clip), win_clip)
        omega = next(i for i in v_clip.items if i.label == "Omega")
        self.assertTrue(omega.clipped)
        self.assertEqual(omega.scroll_direction, 1)

        # Async gotobox:row close helper
        sink = _Sink()
        exe = _Exec(async_mode=True)

        class _Prov:
            def read_snapshot(self):
                return _snap(win_clip)

        ctrl = AccessibilityController(provider=_Prov(), executor=exe, speech=SpeechPipeline(sink=sink))
        ctrl.poll_once()
        closed = handle_gotobox_row_async_done(ctrl, "gotobox:row:alpha", "")
        self.assertTrue(closed)
        self.assertEqual(exe.clicks, [(800, 150)])
        self.assertEqual(ctrl._pending_action_kind, "go_back")
        self.assertTrue(any("Mappa centrata su Alpha" in m for m in sink.messages))

        # Atlas skips VK_F toggle when gotobox is already visible
        gal = GalaxySnapshot(
            status=GalaxyStatus.READY,
            reason="ok",
            campaign_key="test",
            player_country_id=0,
            player_name="UNE",
            capital_system_id=10,
            total_galaxy_systems=1,
            systems=(
                StarSystemNode(
                    system_id=10,
                    name="Sol",
                    x=0.0,
                    y=0.0,
                    star_class="G",
                    intel_level=3,
                    owner_country_id=0,
                    owner_name="UNE",
                    transit_status="open",
                    surveyed_count=1,
                    total_bodies=1,
                    bodies_hidden_by_intel=False,
                    hyperlanes=(),
                    bodies=(),
                ),
            ),
        )
        ctrl._atlas_snapshot = gal
        exe.gotobox.clear()
        activate_atlas_item(ctrl, "atlas:action:center:10")
        self.assertEqual(exe.gotobox, [])

    def test_l43_system_bodies_announce_value_title_right_click_and_order_guard(self) -> None:
        i18n.set_language("it")
        icon = SystemBodyMapIcon(
            name="Terra",
            on_screen=True,
            target_point=ScreenPoint(400, 300),
            is_capital=True,
            deposits=(),
            anomaly_point=None,
            arch_site_point=None,
            special_project_point=None,
        )
        v_no_name = build_system_bodies_view("", ())
        self.assertEqual(v_no_name.title, "Corpi Celesti del Sistema Attivo")
        self.assertEqual(v_no_name.items[0].label, "Sistema Attivo")
        self.assertIn("allontana lo zoom", v_no_name.subtitle.lower())

        v = build_system_bodies_view("Sol", (icon,))
        terra = next(i for i in v.items if i.label == "Terra")
        self.assertTrue(terra.announce_value)
        self.assertIn("capitale", terra.describe(2, len(v.items)).lower())

        # Standard buttons keep announce_value=False unchanged
        b_std = VirtualItem("b1", "Gioca", "desc", VirtualItemKind.BUTTON, True, None, False, "S", ScreenPoint(1, 1))
        self.assertEqual(b_std.describe(1, 1), "Gioca, pulsante, 1 di 1")

        # right_click_current closes system_bodies overlay on non-clipped sysbody item
        mg = WindowSnapshot("maingui", "interface/maingui.gui", 0x10, "maingui", True, True, True, 1, ())
        fv = WindowSnapshot("fleet_view", "interface/fleet_view.gui", 0x11, "fleet_view", True, True, True, 10, ())
        sink = _Sink()
        exe = _Exec()

        class _Prov:
            def read_snapshot(self):
                return _snap(mg, extra_windows=(fv,))

        ctrl = AccessibilityController(provider=_Prov(), executor=exe, speech=SpeechPipeline(sink=sink))
        ctrl._last_snapshot = _snap(mg, extra_windows=(fv,))
        ctrl._system_bodies_mode = True
        ctrl._nav.apply_view(v)
        # Move to sysbody:summary first -> issue_map_center_order must NOT click viewport center
        ctrl.jump_to_item_index(0)
        issue_map_center_order(ctrl)
        self.assertEqual(exe.rclicks, [])
        self.assertTrue(any("non azionabile" in m.lower() for m in sink.messages))

        # Move to Terra -> right_click_current closes overlay before right-clicking
        t_idx = next(idx for idx, i in enumerate(v.items) if i.label == "Terra")
        ctrl.jump_to_item_index(t_idx)
        right_click_current(ctrl)
        self.assertFalse(ctrl._system_bodies_mode)
        self.assertEqual(exe.rclicks, [(400, 300)])

    def test_l44_empire_views_labels_expansion_ship_designer_and_fleet_manager(self) -> None:
        i18n.set_language("it")
        self.assertEqual(_translate_sprite(None), "")
        self.assertEqual(resolve_widget_label(_node("edit_sector", WidgetKind.BUTTON, "", path="empire_view/edit_sector")), "Modifica settore")
        self.assertEqual(resolve_widget_label(_node("empire_relations", WidgetKind.BUTTON, "", path="galaxy_view/empire_relations")), "Ordina per relazioni")

        # galaxy_view filters empty disabled dropdown excluded
        gwin = WindowSnapshot(
            "galaxy_view", "interface/galaxy_view.gui", 0x200, "galaxy_view", True, True, True, 50,
            (
                _node("tab_galaxy_active", WidgetKind.BUTTON, "Contatti", path="galaxy_view/tab_galaxy_active"),
                _node("filters", WidgetKind.DROPDOWN, "", path="galaxy_view/filters", enabled=False),
                _node("close", WidgetKind.BUTTON, "", path="galaxy_view/close"),
            ),
        )
        gv = build_contacts_view(_snap(gwin), gwin)
        self.assertFalse(any("filters" in i.raw_path.lower() for i in gv.items))
        self.assertEqual(next(i for i in gv.items if i.item_id == "dip:tab:galaxy").kind, VirtualItemKind.TAB)

        # expansion_planner prefers enabled zoom_to_planet over disabled background
        ep_win = WindowSnapshot(
            "expansion_planner_view", "interface/expansion_planner_view.gui", 0x201, "expansion_planner_view", True, True, True, 50,
            (
                _node("planet_name", WidgetKind.TEXT, "Alpha Prime", path="expansion_planner_view/list/row_0/planet_name"),
                _node("background", WidgetKind.BUTTON, "", path="expansion_planner_view/list/row_0/background", enabled=False),
                _node("zoom_to_planet", WidgetKind.BUTTON, "90%", path="expansion_planner_view/list/row_0/zoom_to_planet", enabled=True, x=222, y=333),
            ),
        )
        epv = build_expansion_planner_view(_snap(ep_win), ep_win)
        ep_row = next(i for i in epv.items if i.label == "Alpha Prime")
        self.assertTrue(ep_row.enabled)
        self.assertEqual(ep_row.target_point, ScreenPoint(222, 333))

        # ship_designer_view suppresses creature_designer_tab_inactive leak & emits auto_design warning
        sd_win = WindowSnapshot(
            "ship_designer_view", "interface/ship_designer.gui", 0x202, "ship_designer_view", True, True, True, 50,
            (
                _node("fleet_manager_tab", WidgetKind.BUTTON, "Gestore Flotta", path="ship_designer_view/fleet_manager_tab"),
                _node("ship_designer_tab_active", WidgetKind.BUTTON, "Editor Nave", path="ship_designer_view/ship_designer_tab_active"),
                _node("creature_designer_tab_inactive", WidgetKind.BUTTON, "Fauna Spaziale", path="ship_designer_view/creature_designer_tab_inactive", enabled=False),
                _node("auto_design", WidgetKind.CHECKBOX, "Progettazione automatica", path="ship_designer_view/auto_design", checked=True),
                _node("design_name", WidgetKind.EDITBOX, "Atalanta", path="ship_designer_view/design_name"),
                _node("close", WidgetKind.BUTTON, "", path="ship_designer_view/close"),
            ),
        )
        sdv = build_ship_subview(_snap(sd_win), sd_win)
        self.assertEqual(sdv.subtitle, "Atalanta")
        self.assertFalse(any("creature_designer_tab_inactive" in i.raw_path.lower() for i in sdv.items if i.section == "Componenti e Slot"))
        self.assertTrue(any(i.item_id.endswith(":info:auto_design_warning") for i in sdv.items))
        self.assertIn("Progettazione automatica attiva", format_ship_designer_summary(sdv))

        # fleet_manager_view TAB + enriched composition row
        fm_win = WindowSnapshot(
            "fleet_manager_view", "interface/fleet_manager_view.gui", 0x203, "fleet_manager_view", True, True, True, 50,
            (
                _node("fleet_manager_tab", WidgetKind.BUTTON, "Gestore Flotte", path="fleet_manager_view/fleet_manager_tab", sprite_name="GFX_tab_1_active"),
                _node("ship_designer_tab", WidgetKind.BUTTON, "Editor Nave", path="fleet_manager_view/ship_designer_tab", sprite_name="GFX_tab_1_inactive"),
                _node("size", WidgetKind.TEXT, "Corvetta", path="fleet_manager_view/fleet_composition_grid/list/row_0/size"),
                _node("name", WidgetKind.TEXT, "Atalanta", path="fleet_manager_view/fleet_composition_grid/list/row_0/name"),
                _node("ship_count", WidgetKind.TEXT, "3/5", path="fleet_manager_view/fleet_composition_grid/list/row_0/ship_count"),
                _node("offensive_power", WidgetKind.TEXT, "245", path="fleet_manager_view/fleet_composition_grid/list/row_0/offensive_power"),
                _node("size", WidgetKind.TEXT, "Cacciatorpediniere", path="fleet_manager_view/fleet_composition_grid/list/row_1/size"),
                _node("name", WidgetKind.TEXT, "Vanguardia", path="fleet_manager_view/fleet_composition_grid/list/row_1/name"),
                _node("ship_count", WidgetKind.TEXT, "2/2", path="fleet_manager_view/fleet_composition_grid/list/row_1/ship_count"),
            ),
        )
        fmv = build_fleet_manager_view(_snap(fm_win), fm_win)
        fm_tab = next(i for i in fmv.items if i.item_id == "fm:tab:fleet_manager")
        self.assertEqual(fm_tab.kind, VirtualItemKind.TAB)
        self.assertTrue(fm_tab.checked)
        comp = next(i for i in fmv.items if i.item_id == "fm:comp:0")
        self.assertEqual(comp.label, "Corvetta - Atalanta")
        self.assertIn("3/5", comp.value)
        self.assertIn("potenza 245", comp.value)
        comp1 = next(i for i in fmv.items if i.item_id == "fm:comp:1")
        self.assertEqual(comp1.label, "Cacciatorpediniere - Vanguardia")

        # leaders_view enriches expand_leader_button using innermost row_N (NOT outer group row_0) and skips 'selected' overlay
        ld_win = WindowSnapshot(
            "leaders_view", "interface/topbar_leaders_view.gui", 0x204, "leaders_view", True, True, True, 50,
            (
                _node("selected", WidgetKind.BUTTON, "", path="leaders_view/all/selected"),
                _node("name_without_title_text", WidgetKind.TEXT, "Dolores Muwanga", path="leaders_view/list/row_0/item_gridbox/row_0/portrait/name_without_title_text"),
                _node("expand_leader_button", WidgetKind.BUTTON, "", path="leaders_view/list/row_0/item_gridbox/row_0/expand_leader_button"),
                _node("name_without_title_text", WidgetKind.TEXT, "Peng He", path="leaders_view/list/row_0/item_gridbox/row_1/portrait/name_without_title_text"),
                _node("expand_leader_button", WidgetKind.BUTTON, "", path="leaders_view/list/row_0/item_gridbox/row_1/expand_leader_button"),
            ),
        )
        ldv = build_leaders_view(_snap(ld_win), ld_win)
        self.assertFalse(any(i.raw_path.endswith("/selected") for i in ldv.items))
        self.assertTrue(any("Dolores Muwanga" in i.label for i in ldv.items if "row_0/expand_leader_button" in i.raw_path))
        self.assertTrue(any("Peng He" in i.label for i in ldv.items if "row_1/expand_leader_button" in i.raw_path))

    def test_l45_starbase_empty_queue_and_l46_tab_uniformity(self) -> None:
        i18n.set_language("it")
        sb_win = WindowSnapshot(
            "starbase_view", "interface/starbase_view.gui", 0x300, "starbase_view", True, True, True, 50,
            (
                _node("starbase_tab_active", WidgetKind.BUTTON, "Base Stellare", path="starbase_view/starbase_tab_active"),
                _node("name", WidgetKind.TEXT, "Stazione Sole", path="starbase_view/name"),
                _node("next_class_name", WidgetKind.TEXT, "Livello Successivo:", path="starbase_view/next_class_name"),
                _node("no_constructions", WidgetKind.TEXT, "Nessuna costruzione in corso", path="starbase_view/build_queue_info/no_constructions"),
                _node("name", WidgetKind.TEXT, "SIDE_NOISE", path="starbase_view/starbase_side_view/name"),
            ),
        )
        sbv = build_starbase_view(_snap(sb_win), sb_win)
        self.assertEqual(next(i for i in sbv.items if i.item_id == "starbase:tab:starbase").kind, VirtualItemKind.TAB)
        self.assertFalse(any(i.item_id == "starbase:info:next" for i in sbv.items))
        self.assertTrue(any(i.item_id == "starbase:queue:empty" for i in sbv.items))
        self.assertNotIn("1 costruzioni in coda", format_starbase_summary(sbv))

        # L4.6: council_view & factions_view active_tab_id + TAB kind across all remaining views
        cv_win = WindowSnapshot(
            "council_view", "interface/council_view.gui", 0x301, "council_view", True, True, True, 50,
            (
                _node("tab_council", WidgetKind.BUTTON, "Consiglio", path="council_view/tab_council"),
                _node("tab_factions", WidgetKind.BUTTON, "Fazioni", path="council_view/tab_factions"),
            ),
        )
        cv = build_council_view(_snap(cv_win), cv_win)
        c_tab = next(i for i in cv.items if i.item_id == "gov:tab:council")
        self.assertEqual(c_tab.kind, VirtualItemKind.TAB)
        self.assertTrue(c_tab.checked)
        self.assertEqual(c_tab.describe(1, 2), "Consiglio, scheda, attiva, 1 di 2")

        fv = build_factions_view(_snap(cv_win), cv_win)
        self.assertTrue(next(i for i in fv.items if i.item_id == "gov:tab:factions").checked)

        fed_win = WindowSnapshot(
            "federation_view", "interface/federation_view.gui", 0x302, "federation_view", True, True, True, 50,
            (_node("tab_levels_active", WidgetKind.BUTTON, "Livelli", path="federation_view/tab_levels_active"),),
        )
        self.assertEqual(next(i for i in build_federation_view(_snap(fed_win), fed_win).items if i.item_id == "fed:tab:levels").kind, VirtualItemKind.TAB)

        disc_win = WindowSnapshot(
            "discoveries_view", "interface/discoveries_view.gui", 0x303, "discoveries_view", True, True, True, 50,
            (_node("tab_relics_active", WidgetKind.BUTTON, "Reliquie", path="discoveries_view/tab_relics_active"),),
        )
        self.assertEqual(next(i for i in build_discoveries_view(_snap(disc_win), disc_win).items if i.item_id == "discoveries:tab:relics").kind, VirtualItemKind.TAB)

        sp_win = WindowSnapshot(
            "species_view", "interface/topbar_species_view.gui", 0x304, "species_view", True, True, True, 50,
            (
                _node("show_empire_species_tab_button", WidgetKind.BUTTON, "Specie dell'Impero", path="species_view/show_empire_species_tab_button"),
                _node("show_empire_species_tab_button_selected", WidgetKind.BUTTON, "", path="species_view/show_empire_species_tab_button_selected"),
                _node("selected_entry", WidgetKind.BUTTON, "", path="species_view/row_0/selected_entry"),
            ),
        )
        spv = build_species_view(_snap(sp_win), sp_win)
        sp_tab = next(i for i in spv.items if i.item_id == "lt:tab:empire_species")
        self.assertEqual(sp_tab.kind, VirtualItemKind.TAB)
        self.assertTrue(sp_tab.checked)
        self.assertEqual(sp_tab.label, "Specie dell'Impero")
        self.assertFalse(any(i.raw_path.endswith("/selected_entry") for i in spv.items))

        tr_win = WindowSnapshot(
            "traditions_view", "interface/topbar_traditions_view.gui", 0x305, "traditions_view", True, True, True, 50,
            (
                _node("tab_traditions_active", WidgetKind.BUTTON, "Tradizioni", path="traditions_view/tab_traditions_active"),
                _node("category_label", WidgetKind.TEXT, "Scoperta", path="traditions_view/row_0/category_label"),
            ),
        )
        self.assertEqual(next(i for i in build_traditions_view(_snap(tr_win), tr_win).items if i.item_id == "trad:tab:traditions").kind, VirtualItemKind.TAB)


if __name__ == "__main__":
    unittest.main()
