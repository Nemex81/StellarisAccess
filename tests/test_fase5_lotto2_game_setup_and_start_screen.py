"""Tests for Fase 5 Lotto 2: game_setup, TAB active state, anti-bleed, and start_screen/COverlappingElementsBox."""

from __future__ import annotations

import json
import pathlib
import struct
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
from stellaris_core.views.game_setup_view import build_game_setup_view
from stellaris_core.views.ingame_hud_view import build_start_screen_view
from stellaris_core.views.models import VirtualItem, VirtualItemKind
from stellaris_platform.localisation_loader import StellarisLocalisationResolver
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider
from fake_oldgui_memory import OldGuiWorldBuilder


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
    x: int = 0,
    y: int = 0,
    enabled: bool = True,
    checked: bool | None = None,
    path: str = "game_setup",
) -> RawWidgetNode:
    return RawWidgetNode(
        address=abs(hash((name, x, y, text))) & 0xFFFFFF,
        name=name,
        kind=kind,
        text=text,
        visible=True,
        enabled=enabled,
        transparent=False,
        checked=checked,
        focused=False,
        covered=False,
        z_index=10,
        rect=GuiRect(0, 0, 20, 20, ScreenPoint(x, y)),
        container_path=f"{path}/{name}",
    )


def _snap(win: WindowSnapshot, vp_w: int = 1536, vp_h: int = 864, scale: float = 1.0, extra: tuple[WindowSnapshot, ...] = ()) -> ProbeSnapshot:
    vp = ViewportInfo(
        logical_width=vp_w,
        logical_height=vp_h,
        scale_x=scale,
        scale_y=scale,
        viewport_width=vp_w,
        viewport_height=vp_h,
        viewport_offset_x=0,
        viewport_offset_y=0,
    )
    return ProbeSnapshot(
        status=ProviderStatus.READY,
        reason="ok",
        timestamp=1.0,
        process_id=1234,
        build_version="4.6.2",
        active_window_name=win.name,
        focused_widget_addr=0,
        viewport=vp,
        windows=(win,) + extra,
        read_duration_ms=1.0,
    )


class TestLotto2GameSetupAndStartScreen(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_tab_describe_active_state_it_en_and_no_false_dedup(self) -> None:
        t_active = VirtualItem("t1", "Impostazioni Avanzate", "", VirtualItemKind.TAB, True, True, False, "Schede", ScreenPoint(10, 10))
        t_coop = VirtualItem("t2", "Modalità Cooperativa", "", VirtualItemKind.TAB, True, True, False, "Schede", ScreenPoint(10, 10))
        t_already = VirtualItem("t3", "Riepilogo, attiva", "", VirtualItemKind.TAB, True, True, False, "Schede", ScreenPoint(10, 10))
        t_inactive = VirtualItem("t4", "Impostazioni Generali", "", VirtualItemKind.TAB, True, False, False, "Schede", ScreenPoint(10, 10))

        i18n.set_language("it")
        self.assertIn(", attiva", t_active.describe(1, 2))
        self.assertIn(", attiva", t_coop.describe(1, 2))
        self.assertIn(", attiva", t_already.describe(1, 2))
        self.assertEqual(t_already.describe(1, 2).lower().count("attiva"), 1)
        t_paren = VirtualItem("t3p", "Riepilogo (attiva)", "", VirtualItemKind.TAB, True, True, False, "Schede", ScreenPoint(10, 10))
        self.assertEqual(t_paren.describe(1, 2).lower().count("attiva"), 1)
        self.assertNotIn(", attiva", t_inactive.describe(1, 2))

        i18n.set_language("en")
        t_inter = VirtualItem("t5", "Interactive Mode", "", VirtualItemKind.TAB, True, True, False, "Tabs", ScreenPoint(10, 10))
        t_en_val = VirtualItem("t6", "Overview", "active", VirtualItemKind.TAB, True, None, False, "Tabs", ScreenPoint(10, 10))
        self.assertIn(", active", t_active.describe(1, 2))
        self.assertIn(", active", t_inter.describe(1, 2))
        self.assertIn(", active", t_en_val.describe(1, 2))
        self.assertNotIn(", active", t_inactive.describe(1, 2))

    def test_empire_selection_separates_special_buttons_groups_empires_and_clips(self) -> None:
        i18n.set_language("it")
        win = WindowSnapshot(
            name="game_setup",
            template_name="interface/game_setup/main.gui",
            address=0x1000,
            source="game_setup",
            visible=True,
            enabled=True,
            active=True,
            z_index=10,
            widgets=(
                _node("btn_play", WidgetKind.BUTTON, "Seleziona", 1247, 756),
                _node("btn_back", WidgetKind.BUTTON, "Torna al Menu", 114, 756),
                _node("btn_sb_up", WidgetKind.BUTTON, "", 295, 50),
                _node("btn_sb_dn", WidgetKind.BUTTON, "", 295, 784),
                _node("txt_hdr", WidgetKind.TEXT, "Seleziona Impero", 115, 100),
                _node("txt_rnd", WidgetKind.TEXT, "Casuale", 112, 150),
                _node("txt_new", WidgetKind.TEXT, "Crea Nuovo", 112, 240),
                _node("txt_stale", WidgetKind.TEXT, "Continua", 500, 100),
                _node("btn_stale_mp", WidgetKind.BUTTON, "Multigiocatore", 500, 150),
                _node("btn_stale_sp", WidgetKind.BUTTON, "Single Player", 500, 180),
                _node("txt_e1a", WidgetKind.TEXT, "Nazioni Unite della Terra", 112, 238),
                _node("txt_e1b", WidgetKind.TEXT, "Democrazia Rappresentativa", 112, 238),
                _node("txt_e1c", WidgetKind.TEXT, "Umanoide", 112, 238),
                _node("txt_e2a", WidgetKind.TEXT, "Comunanza Blorg", 112, 1358),
                _node("txt_e2b", WidgetKind.TEXT, "Giunta Militare", 112, 1358),
                _node("txt_e2c", WidgetKind.TEXT, "Fungoide", 112, 1358),
                _node("txt_title", WidgetKind.TEXT, "Nazioni Unite della Terra", 743, 71),
            ),
        )
        view = build_game_setup_view(_snap(win, 1536, 864, 1.0), win)
        self.assertEqual(view.subtitle, "Selezione Impero")
        self.assertNotIn("Continua", [i.label for i in view.items])
        self.assertNotIn("Multigiocatore", [i.label for i in view.items])
        self.assertNotIn("Single Player", [i.label for i in view.items])

        # Crea Nuovo must NOT be merged into Nazioni Unite della Terra
        crea = next(i for i in view.items if i.item_id == "gs:emp_special:crea_nuovo")
        self.assertEqual(crea.kind, VirtualItemKind.BUTTON)
        self.assertEqual(crea.label, "Crea Nuovo")

        une = next(i for i in view.items if i.item_id.startswith("gs:empire:") and "Nazioni Unite della Terra" in i.label)
        self.assertEqual(une.kind, VirtualItemKind.BUTTON)
        self.assertNotIn("Crea Nuovo", une.label)
        self.assertIn("Democrazia Rappresentativa", une.label)
        self.assertFalse(une.clipped)

        blorg = next(i for i in view.items if i.item_id.startswith("gs:empire:") and "Comunanza Blorg" in i.label)
        self.assertTrue(blorg.clipped)
        self.assertEqual(blorg.scroll_direction, 1)
        self.assertIsNotNone(blorg.scroll_container_point)

    def test_galaxy_details_1536x864_general_and_advanced_contracts(self) -> None:
        i18n.set_language("it")
        # General tab at 1536x864 (scale=1.0)
        win_gen = WindowSnapshot(
            name="game_setup",
            template_name="interface/game_setup/main.gui",
            address=0x2000,
            source="game_setup",
            visible=True,
            enabled=True,
            active=True,
            z_index=10,
            widgets=(
                _node("btn_back", WidgetKind.BUTTON, "Indietro", 290, 756),
                _node("btn_play", WidgetKind.BUTTON, "Gioca", 1247, 756),
                _node("btn_bg", WidgetKind.BUTTON, "", 768, 432),
                _node("btn_dlc1", WidgetKind.BUTTON, "", 1449, 244),
                _node("btn_dlc2", WidgetKind.BUTTON, "", 1499, 244),
                _node("btn_gen", WidgetKind.BUTTON, "Impostazioni Generali", 848, 159),
                _node("btn_adv", WidgetKind.BUTTON, "Impostazioni Avanzate", 1038, 159),
                _node("txt_hdr", WidgetKind.TEXT, "Dettagli Partita", 333, 106),
                _node("txt_emp", WidgetKind.TEXT, "Nazioni Unite della Terra", 282, 459),
                _node("txt_diff", WidgetKind.TEXT, "Difficoltà", 876, 242),
                _node("txt_diff_v", WidgetKind.TEXT, "Civile", 1176, 244),
                _node("btn_diff_p", WidgetKind.BUTTON, "", 1080, 244),
                _node("btn_diff_n", WidgetKind.BUTTON, "", 1360, 244),
                _node("txt_ai", WidgetKind.TEXT, "Imperi IA", 876, 721),
                _node("txt_ai_v", WidgetKind.TEXT, "9", 798, 720),
                _node("chk_ai", WidgetKind.CHECKBOX, "", 993, 724, checked=False),
                _node("btn_ai_p", WidgetKind.BUTTON, "", 1080, 724),
                _node("btn_ai_n", WidgetKind.BUTTON, "", 1360, 724),
                _node("txt_fe", WidgetKind.TEXT, "Imperi Caduti", 876, 803),
                _node("txt_fe_v", WidgetKind.TEXT, "2", 798, 802),
                _node("btn_fe_p", WidgetKind.BUTTON, "", 1080, 806),
                _node("btn_fe_n", WidgetKind.BUTTON, "", 1360, 806),
                _node("btn_sb_up", WidgetKind.BUTTON, "", 1386, 174),
                _node("btn_sb_dn", WidgetKind.BUTTON, "", 1386, 706),
            ),
        )
        v_gen = build_game_setup_view(_snap(win_gen, 1536, 864, 1.0), win_gen)
        self.assertEqual(v_gen.subtitle, "Dettagli Partita e Galassia")
        tab_gen = next(i for i in v_gen.items if i.label == "Impostazioni Generali")
        tab_adv = next(i for i in v_gen.items if i.label == "Impostazioni Avanzate")
        self.assertTrue(tab_gen.checked)
        self.assertFalse(tab_adv.checked)
        ai = next(i for i in v_gen.items if i.kind == VirtualItemKind.SPIN_OPTION and i.label == "Imperi IA")
        self.assertEqual(ai.value, "9")
        self.assertFalse(ai.clipped)
        fe = next(i for i in v_gen.items if i.kind == VirtualItemKind.SPIN_OPTION and i.label == "Imperi Caduti")
        self.assertTrue(fe.clipped)
        self.assertEqual(fe.scroll_direction, 1)
        self.assertIn(", fuori vista", fe.describe(1, 2))

        # Advanced tab at 1536x864 (scale=1.0)
        win_adv = WindowSnapshot(
            name="game_setup",
            template_name="interface/game_setup/main.gui",
            address=0x2001,
            source="game_setup",
            visible=True,
            enabled=True,
            active=True,
            z_index=10,
            widgets=(
                _node("btn_play", WidgetKind.BUTTON, "Gioca", 1247, 756),
                _node("btn_gen", WidgetKind.BUTTON, "Impostazioni Generali", 848, 159),
                _node("btn_adv", WidgetKind.BUTTON, "Impostazioni Avanzate", 1038, 159),
                _node("txt_hdr", WidgetKind.TEXT, "Dettagli Partita", 333, 106),
                _node("txt_cr", WidgetKind.TEXT, "Tipo di Crisi", 876, 242),
                _node("txt_cr_v", WidgetKind.TEXT, "Casuale", 1176, 244),
                _node("btn_cr_p", WidgetKind.BUTTON, "", 1080, 244),
                _node("btn_cr_n", WidgetKind.BUTTON, "", 1360, 244),
                _node("txt_an", WidgetKind.TEXT, "Vicini Avanzati", 876, 1068),
                _node("chk_an", WidgetKind.CHECKBOX, "", 1084, 1071, checked=False),
                _node("txt_an_v", WidgetKind.TEXT, "Disattivato", 1176, 1070),
                _node("txt_pr_hdr", WidgetKind.TEXT, "Precursori", 963, 1281),
                _node("btn_p1", WidgetKind.BUTTON, "", 847, 1355),
                _node("txt_p1", WidgetKind.TEXT, "Adunanza Vultaum", 847, 1315),
                _node("btn_p2", WidgetKind.BUTTON, "", 847, 1435, enabled=False),
                _node("txt_p2", WidgetKind.TEXT, "Cybrex", 847, 1395),
                _node("txt_gl_hdr", WidgetKind.TEXT, "Durata del Gioco", 963, 1509),
                _node("btn_sb_up", WidgetKind.BUTTON, "", 1386, 174),
                _node("btn_sb_dn", WidgetKind.BUTTON, "", 1386, 706),
            ),
        )
        v_adv = build_game_setup_view(_snap(win_adv, 1536, 864, 1.0), win_adv)
        self.assertEqual(v_adv.subtitle, "Dettagli Partita — Impostazioni Avanzate")
        self.assertTrue(next(i for i in v_adv.items if i.label == "Impostazioni Avanzate").checked)
        self.assertFalse(next(i for i in v_adv.items if i.label == "Impostazioni Generali").checked)

        crisis = next(i for i in v_adv.items if i.label == "Tipo di Crisi")
        self.assertEqual(crisis.value, "Casuale")

        adv_nb = next(i for i in v_adv.items if i.kind == VirtualItemKind.CHECKBOX and i.label == "Vicini Avanzati")
        self.assertEqual(adv_nb.value, "Disattivato")
        self.assertTrue(adv_nb.clipped)

        vultaum = next(i for i in v_adv.items if i.item_id == "gs:precursor:adunanza_vultaum")
        cybrex = next(i for i in v_adv.items if i.item_id == "gs:precursor:cybrex")
        self.assertEqual(vultaum.section, "Precursori")
        self.assertIsNone(vultaum.checked)
        self.assertIsNone(cybrex.checked)
        self.assertTrue(vultaum.clipped)
        self.assertFalse(any(i.item_id.startswith("gs:shape:") and "cybrex" in i.item_id for i in v_adv.items))

    def test_start_screen_excludes_main_bottom_and_aggregates_overlapping_boxes(self) -> None:
        i18n.set_language("it")
        ss_win = WindowSnapshot(
            name="start_screen",
            template_name="interface/start_screen.gui",
            address=0x3000,
            source="start_screen",
            visible=True,
            enabled=True,
            active=True,
            z_index=20,
            widgets=(
                _node("close", WidgetKind.BUTTON, "INIZIA!", 400, 600, path="start_screen"),
                _node("empire_name", WidgetKind.TEXT, "Nazioni Unite della Terra", 300, 100, path="start_screen"),
                _node("ethics_label", WidgetKind.TEXT, "Etica:", 300, 150, path="start_screen"),
                _node("ov_0", WidgetKind.TEXT, "Egualitario Fanatico", 300, 170, path="start_screen/ethics/ethic_fanatic_egalitarian"),
                _node("ov_1", WidgetKind.TEXT, "Xenofilo", 320, 170, path="start_screen/ethics/ethic_xenophile"),
                _node("civics_label", WidgetKind.TEXT, "Scelte Civiche:", 400, 150, path="start_screen"),
                _node("ov_0", WidgetKind.TEXT, "Faro di Libertà", 400, 170, path="start_screen/civics/civic_beacon_of_liberty"),
                _node("ov_0", WidgetKind.TEXT, "Adattabile", 400, 230, path="start_screen/traits/trait_adaptive"),
            ),
        )
        mb_win = WindowSnapshot(
            name="main_bottom",
            template_name="interface/main_bottom.gui",
            address=0x3001,
            source="main_bottom",
            visible=True,
            enabled=True,
            active=False,
            z_index=5,
            widgets=(_node("empire_button", WidgetKind.BUTTON, "Impero", 100, 700, path="main_bottom"),),
        )
        view = build_start_screen_view(_snap(ss_win, extra=(mb_win,)), ss_win)
        self.assertFalse(any(i.item_id.startswith("hud:bottom:") for i in view.items))
        eth = next(i for i in view.items if i.item_id == "start_screen:txt:ethics_label")
        self.assertEqual(eth.label, "Etica")
        self.assertEqual(eth.value, "Egualitario Fanatico, Xenofilo")
        civ = next(i for i in view.items if i.item_id == "start_screen:txt:civics_label")
        self.assertEqual(civ.value, "Faro di Libertà")
        trt = next(i for i in view.items if i.item_id == "start_screen:ov:traits")
        self.assertEqual(trt.value, "Adattabile")

    def test_oldgui_overlapping_box_reader_and_frontend_antibleed(self) -> None:
        wb = OldGuiWorldBuilder()
        fe = wb.make_container("frontendgui", visible=True)
        stale_btn = wb.make_button(text="Continua", raw_x=0.0, raw_y=0.0, sprite_frames=3)
        wb.set_collection(fe, "buttonType", [("continue_btn", stale_btn)])
        gs = wb.make_container("game_setup", visible=False)
        wb.set_frontend_views({0: fe, 4: gs})

        # Build a synthetic COverlappingElementsBox with 2 valid entries + 1 invalid key
        box = wb.mem.alloc(0x200)
        ov_vt = wb.base + int(wb.schema["vtables_rva"]["COverlappingElementsBox"], 16)
        wb.mem.write_u64(box + 0x00, ov_vt)
        wb.mem.write_u8(box + 0x09, 1)  # visible
        wb.mem.write_u8(box + 0x15, 1)  # enabled
        wb.mem.write_u64(box + 0x40, wb.gui_ptr)

        def _make_ov_entry(key: str, with_cwin: bool = True) -> int:
            item = wb.mem.alloc(0x100)
            data = wb.mem.alloc(0x80)
            raw_b = key.encode("ascii")
            if len(raw_b) <= 15:
                wb.mem.write(data + 0x20, raw_b + b"\x00")
                wb.mem.write_u64(data + 0x20 + 0x10, len(raw_b))
                wb.mem.write_u64(data + 0x20 + 0x18, 15)
            else:
                buf = wb.mem.alloc(len(raw_b) + 8)
                wb.mem.write(buf, raw_b + b"\x00")
                wb.mem.write_u64(data + 0x20, buf)
                wb.mem.write_u64(data + 0x20 + 0x10, len(raw_b))
                wb.mem.write_u64(data + 0x20 + 0x18, len(raw_b) + 7)
            wb.mem.write_u64(item + 0x80, data)
            if with_cwin:
                cwin = wb.make_container("ov_child", visible=True)
                wb.mem.write_u64(item + 0x50, cwin)
            return item

        n0 = wb.mem.alloc(0x20)
        n1 = wb.mem.alloc(0x20)
        n2 = wb.mem.alloc(0x20)
        wb.mem.write_u64(n0 + 0x00, _make_ov_entry("ethic_fanatic_egalitarian"))
        wb.mem.write_u64(n0 + 0x10, n1)
        wb.mem.write_u64(n1 + 0x00, _make_ov_entry("BAD-KEY!"))
        wb.mem.write_u64(n1 + 0x10, n2)
        wb.mem.write_u64(n2 + 0x00, _make_ov_entry("ethic_xenophile"))
        wb.mem.write_u64(n2 + 0x10, 0)
        wb.mem.write_u64(box + 0x120, n0)
        wb.mem.write_u64(box + 0x128, n2)
        wb.mem.write_i32(box + 0x130, 3)

        # Register on frontendgui container so full _traverse_container invokes overlappingElementsBoxType
        wb.set_collection(fe, "overlappingElementsBoxType", [("ethics", box)])

        loc = StellarisLocalisationResolver(entries={
            "ethic_fanatic_egalitarian": "Egualitario Fanatico",
            "ethic_xenophile": "Xenofilo",
        })
        prov = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=_DummyClock(), skip_hidden_subtrees=True, localisation=loc)
        # First snapshot traverses overlappingElementsBoxType AND caches frontendgui widget addresses
        s1 = prov.read_snapshot()
        self.assertEqual(s1.active_window_name, "frontendgui")
        fe_win = next(w for w in s1.windows if w.name == "frontendgui")
        ov_texts = [w.text for w in fe_win.widgets if "/ethics/" in w.container_path]
        self.assertEqual(ov_texts, ["Egualitario Fanatico", "Xenofilo"])

        # localisation=None -> clean humanized fallback without disk scan
        prov_noloc = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=_DummyClock(), skip_hidden_subtrees=True, localisation=None)
        noloc_entries = prov_noloc._read_overlapping_box_entries(
            box_ptr=box, box_path="start_screen/ethics", gui_ptr=wb.gui_ptr,
            module_base=wb.base, viewport=s1.viewport, ancestor_visible=True,
            focused_addr=0, zmap={}, remaining_budget=10,
        )
        self.assertEqual([e.text for e in noloc_entries], ["Fanatic egalitarian", "Xenophile"])

        # Fail-closed guard: list_count <= 0 and > 1024
        wb.mem.write_i32(box + 0x130, 0)
        self.assertEqual(
            prov._read_overlapping_box_entries(
                box_ptr=box, box_path="start_screen/ethics", gui_ptr=wb.gui_ptr,
                module_base=wb.base, viewport=s1.viewport, ancestor_visible=True,
                focused_addr=0, zmap={}, remaining_budget=10,
            ),
            [],
        )
        wb.mem.write_i32(box + 0x130, 2000)
        self.assertEqual(
            prov._read_overlapping_box_entries(
                box_ptr=box, box_path="start_screen/ethics", gui_ptr=wb.gui_ptr,
                module_base=wb.base, viewport=s1.viewport, ancestor_visible=True,
                focused_addr=0, zmap={}, remaining_budget=10,
            ),
            [],
        )
        # Fail-closed guard: list_tail == 0 on non-empty list
        wb.mem.write_u64(box + 0x128, 0)
        self.assertEqual(
            prov._read_overlapping_box_entries(
                box_ptr=box, box_path="start_screen/ethics", gui_ptr=wb.gui_ptr,
                module_base=wb.base, viewport=s1.viewport, ancestor_visible=True,
                focused_addr=0, zmap={}, remaining_budget=10,
            ),
            [],
        )
        wb.mem.write_u64(box + 0x128, n2)
        # Fail-closed guard: remaining_budget == 0
        self.assertEqual(
            prov._read_overlapping_box_entries(
                box_ptr=box, box_path="start_screen/ethics", gui_ptr=wb.gui_ptr,
                module_base=wb.base, viewport=s1.viewport, ancestor_visible=True,
                focused_addr=0, zmap={}, remaining_budget=0,
            ),
            [],
        )
        # Fail-closed guard: cyclic linked list terminates cleanly
        wb.mem.write_i32(box + 0x130, 10)
        wb.mem.write_u64(n1 + 0x10, n0)
        cyc_entries = prov._read_overlapping_box_entries(
            box_ptr=box, box_path="start_screen/ethics", gui_ptr=wb.gui_ptr,
            module_base=wb.base, viewport=s1.viewport, ancestor_visible=True,
            focused_addr=0, zmap={}, remaining_budget=10,
        )
        self.assertEqual([e.text for e in cyc_entries], ["Egualitario Fanatico"])
        wb.mem.write_u64(n1 + 0x10, n2)
        wb.mem.write_i32(box + 0x130, 3)

        # Corrupt vtable -> empty
        wb.mem.write_u64(box + 0x00, wb.base + 0x100)
        self.assertEqual(
            prov._read_overlapping_box_entries(
                box_ptr=box, box_path="start_screen/ethics", gui_ptr=wb.gui_ptr,
                module_base=wb.base, viewport=s1.viewport, ancestor_visible=True,
                focused_addr=0, zmap={}, remaining_budget=10,
            ),
            [],
        )
        # Transition frontendgui (hidden) -> game_setup (empty) must exclude cached stale_btn
        wb.mem.write_u8(fe + int(wb.schema["ccontainer_window"]["gui_object_offset"], 16) + 0x09, 0)
        wb.mem.write_u8(gs + int(wb.schema["ccontainer_window"]["gui_object_offset"], 16) + 0x09, 1)
        fresh_btn = wb.make_button(text="Seleziona", raw_x=100.0, raw_y=-200.0, sprite_frames=3)
        wb.push_zorder(stale_btn)
        wb.push_zorder(fresh_btn)
        wb.commit_zorder()
        s2 = prov.read_snapshot()
        gs_win = next(w for w in s2.windows if w.name == "game_setup")
        texts = [w.text for w in gs_win.widgets if w.text]
        self.assertIn("Seleziona", texts)
        self.assertNotIn("Continua", texts)

    def test_galaxy_details_advanced_tab_english(self) -> None:
        i18n.set_language("en")
        win_en = WindowSnapshot(
            name="game_setup",
            template_name="interface/game_setup/main.gui",
            address=0x2100,
            source="game_setup",
            visible=True,
            enabled=True,
            active=True,
            z_index=10,
            widgets=(
                _node("btn_play", WidgetKind.BUTTON, "Play", 1247, 756),
                _node("btn_gen", WidgetKind.BUTTON, "General Settings", 848, 159),
                _node("btn_adv", WidgetKind.BUTTON, "Advanced Settings", 1038, 159),
                _node("txt_hdr", WidgetKind.TEXT, "Game Details", 333, 106),
                _node("txt_cr", WidgetKind.TEXT, "Crisis Type", 876, 242),
                _node("txt_cr_v", WidgetKind.TEXT, "Random", 1176, 244),
                _node("btn_cr_p", WidgetKind.BUTTON, "", 1080, 244),
                _node("btn_cr_n", WidgetKind.BUTTON, "", 1360, 244),
                _node("txt_pr_hdr", WidgetKind.TEXT, "Precursors", 963, 1281),
                _node("btn_p1", WidgetKind.BUTTON, "", 847, 1355),
                _node("txt_p1", WidgetKind.TEXT, "Cybrex", 847, 1315),
                _node("txt_gl_hdr", WidgetKind.TEXT, "Game Length", 963, 1509),
                _node("btn_sb_up", WidgetKind.BUTTON, "", 1386, 174),
                _node("btn_sb_dn", WidgetKind.BUTTON, "", 1386, 706),
            ),
        )
        v_en = build_game_setup_view(_snap(win_en, 1536, 864, 1.0), win_en)
        self.assertEqual(v_en.subtitle, "Game Details — Advanced Settings")
        adv_tab = next(i for i in v_en.items if i.label == "Advanced Settings")
        self.assertTrue(adv_tab.checked)
        self.assertIn(", active", adv_tab.describe(1, 2))
        crisis = next(i for i in v_en.items if i.label == "Crisis Type")
        self.assertEqual(crisis.value, "Random")
        prec = next(i for i in v_en.items if i.item_id == "gs:precursor:cybrex")
        self.assertEqual(prec.section, "Precursors")
        self.assertIsNone(prec.checked)
        self.assertTrue(prec.clipped)

    def test_empire_select_1280_1920_and_empire_named_precursori_on_general_tab(self) -> None:
        # 1280x720: scrollbar at x=215, empire at x=170 must stay in left list
        win_1280 = WindowSnapshot(
            name="game_setup", template_name="interface/game_setup/main.gui", address=0x4000,
            source="game_setup", visible=True, enabled=True, active=True, z_index=10,
            widgets=(
                _node("btn_play", WidgetKind.BUTTON, "Seleziona", 1100, 680),
                _node("btn_sb_up", WidgetKind.BUTTON, "", 215, 50),
                _node("btn_sb_dn", WidgetKind.BUTTON, "", 215, 640),
                _node("txt_e1", WidgetKind.TEXT, "Impero Test", 170, 200),
                _node("txt_e2", WidgetKind.TEXT, "Impero Remoto", 170, 700),
                _node("txt_det", WidgetKind.TEXT, "Dettagli Destra", 400, 200),
            ),
        )
        v1280 = build_game_setup_view(_snap(win_1280, 1280, 720, 1.0), win_1280)
        self.assertTrue(any(i.item_id.startswith("gs:empire:") and "Impero Test" in i.label and not i.clipped for i in v1280.items))
        self.assertTrue(any(i.item_id.startswith("gs:empire:") and "Impero Remoto" in i.label and i.clipped for i in v1280.items))

        # 1920x1080: scrollbar at x=295, details at x=420 must NOT become empire BUTTONs
        win_1920 = WindowSnapshot(
            name="game_setup", template_name="interface/game_setup/main.gui", address=0x4001,
            source="game_setup", visible=True, enabled=True, active=True, z_index=10,
            widgets=(
                _node("btn_play", WidgetKind.BUTTON, "Seleziona", 1600, 990),
                _node("btn_sb_up", WidgetKind.BUTTON, "", 295, 50),
                _node("btn_sb_dn", WidgetKind.BUTTON, "", 295, 1000),
                _node("txt_e1", WidgetKind.TEXT, "Impero Uno", 112, 238),
                _node("txt_det", WidgetKind.TEXT, "Faro della Libertà", 420, 238),
            ),
        )
        v1920 = build_game_setup_view(_snap(win_1920, 1920, 1080, 1.0), win_1920)
        self.assertTrue(any(i.item_id.startswith("gs:empire:") and "Impero Uno" in i.label for i in v1920.items))
        self.assertFalse(any(i.item_id.startswith("gs:empire:") and "Faro della Libertà" in i.label for i in v1920.items))

        # General tab must stay General even if left-panel empire name contains "Precursori"
        win_gen_prec = WindowSnapshot(
            name="game_setup", template_name="interface/game_setup/main.gui", address=0x4002,
            source="game_setup", visible=True, enabled=True, active=True, z_index=10,
            widgets=(
                _node("btn_play", WidgetKind.BUTTON, "Gioca", 1247, 756),
                _node("btn_gen", WidgetKind.BUTTON, "Impostazioni Generali", 848, 159),
                _node("btn_adv", WidgetKind.BUTTON, "Impostazioni Avanzate", 1038, 159),
                _node("txt_hdr", WidgetKind.TEXT, "Dettagli Partita", 333, 106),
                _node("txt_emp", WidgetKind.TEXT, "Eredi dei Precursori", 282, 459),
                _node("txt_diff", WidgetKind.TEXT, "Difficoltà", 876, 242),
                _node("txt_diff_v", WidgetKind.TEXT, "Civile", 1176, 244),
                _node("btn_diff_p", WidgetKind.BUTTON, "", 1080, 244),
                _node("btn_diff_n", WidgetKind.BUTTON, "", 1360, 244),
                _node("btn_sb_up", WidgetKind.BUTTON, "", 1386, 174),
                _node("btn_sb_dn", WidgetKind.BUTTON, "", 1386, 706),
            ),
        )
        v_gp = build_game_setup_view(_snap(win_gen_prec, 1536, 864, 1.0), win_gen_prec)
        self.assertEqual(v_gp.subtitle, "Dettagli Partita e Galassia")
        self.assertTrue(next(i for i in v_gp.items if i.label == "Impostazioni Generali").checked)
        self.assertFalse(next(i for i in v_gp.items if i.label == "Impostazioni Avanzate").checked)

    def test_savegame_and_loadgame_priority_over_pause_menu(self) -> None:
        wb = OldGuiWorldBuilder()
        prov = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=_DummyClock())
        pause = WindowSnapshot(
            name="pause_menu", template_name="interface/mainmenu_view.gui",
            address=0x5000, source="pause_menu", visible=True, enabled=True, active=False, z_index=268, widgets=(),
        )
        save_w = WindowSnapshot(
            name="savegame_view", template_name="interface/save_game_window.gui",
            address=0x5001, source="savegame_view", visible=True, enabled=True, active=False, z_index=331, widgets=(),
        )
        load_w = WindowSnapshot(
            name="loadgame_view", template_name="interface/loadgame_view.gui",
            address=0x5002, source="loadgame_view", visible=True, enabled=True, active=False, z_index=331, widgets=(),
        )
        popup = WindowSnapshot(
            name="popup_dialog", template_name="interface/popup.gui",
            address=0x5003, source="popup_dialog", visible=True, enabled=True, active=False, z_index=100, widgets=(),
        )
        active_s, _ = prov._apply_active_and_coverage([pause, save_w])
        self.assertEqual(active_s, "savegame_view")
        active_l, _ = prov._apply_active_and_coverage([pause, load_w])
        self.assertEqual(active_l, "loadgame_view")
        active_p, _ = prov._apply_active_and_coverage([pause, save_w, popup])
        self.assertEqual(active_p, "popup_dialog")

    def test_real_diagnostics_replay_1536x864(self) -> None:
        diag_dir = pathlib.Path.home() / "AppData" / "Local" / "StellarisAccess" / "diagnostics"
        if not (diag_dir / "diag_stellaris_1798408676.json").exists():
            self.skipTest("Live diagnostics not present on this machine")
        i18n.set_language("it")

        def _load_snap(fn: str) -> ProbeSnapshot:
            d = json.loads((diag_dir / fn).read_text(encoding="utf-8"))
            s = d.get("snapshot", d)
            vp_d = s["viewport"]
            vp = ViewportInfo(**vp_d)
            wins = []
            for wd in s["windows"]:
                widgets = []
                for x in wd["widgets"]:
                    rd = x.get("rect")
                    rect = None
                    if rd:
                        c = rd.get("client_center")
                        rect = GuiRect(rd["x"], rd["y"], rd["width"], rd["height"], ScreenPoint(c["x"], c["y"]) if c else None)
                    widgets.append(
                        RawWidgetNode(
                            address=int(str(x["address"]), 0),
                            name=x["name"],
                            kind=WidgetKind(x["kind"]),
                            text=x.get("text", ""),
                            visible=bool(x["visible"]),
                            enabled=bool(x["enabled"]),
                            transparent=bool(x.get("transparent", False)),
                            checked=x.get("checked"),
                            focused=bool(x.get("focused", False)),
                            covered=bool(x.get("covered", False)),
                            z_index=int(x.get("z_index", -1)),
                            rect=rect,
                            container_path=x.get("container_path", ""),
                        )
                    )
                wins.append(
                    WindowSnapshot(
                        name=wd["name"], template_name=wd.get("template_name", ""), address=int(str(wd["address"]), 0),
                        source=wd.get("source", wd["name"]), visible=bool(wd["visible"]), enabled=bool(wd["enabled"]),
                        active=bool(wd.get("active", False)), z_index=int(wd.get("z_index", -1)), widgets=tuple(widgets),
                    )
                )
            return ProbeSnapshot(
                status=ProviderStatus.READY, reason="ok", timestamp=1.0, process_id=1, build_version="4.6.2",
                active_window_name=s["active_window_name"], focused_widget_addr=0, viewport=vp, windows=tuple(wins), read_duration_ms=1.0,
            )

        # Empire Select
        v_emp = build_game_setup_view(_load_snap("diag_stellaris_1798408676.json"))
        self.assertTrue(any(i.item_id.startswith("gs:empire:") and "Nazioni Unite della Terra" in i.label for i in v_emp.items))
        self.assertTrue(any(i.item_id.startswith("gs:empire:") and i.clipped for i in v_emp.items))
        # General Tab
        v_gen = build_game_setup_view(_load_snap("diag_stellaris_1798408688.json"))
        self.assertEqual(next(i for i in v_gen.items if i.label == "Imperi IA").value, "9")
        self.assertTrue(next(i for i in v_gen.items if i.label == "Impostazioni Generali").checked)
        self.assertTrue(next(i for i in v_gen.items if i.label == "Imperi Caduti").clipped)
        # Advanced Tab
        v_adv = build_game_setup_view(_load_snap("diag_stellaris_1798408707.json"))
        self.assertEqual(next(i for i in v_adv.items if i.label == "Tipo di Crisi").value, "Casuale")
        self.assertTrue(next(i for i in v_adv.items if i.label == "Impostazioni Avanzate").checked)
        self.assertEqual(next(i for i in v_adv.items if i.item_id == "gs:precursor:cybrex").section, "Precursori")
        self.assertTrue(any(i.kind == VirtualItemKind.CHECKBOX and i.label == "Vicini Avanzati" for i in v_adv.items))


if __name__ == "__main__":
    unittest.main()
