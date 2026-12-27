"""Unit tests for Fase 5 Lotto 1: technology_view, traditions_alt/view, and outliner_options."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

APP_MODULES = Path(__file__).resolve().parents[1] / "addon" / "appModules"
if str(APP_MODULES) not in sys.path:
    sys.path.insert(0, str(APP_MODULES))

from stellaris_core.i18n import set_language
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
from stellaris_core.views.leaders_traditions_view import (
    build_traditions_view,
    format_leaders_traditions_summary,
)
from stellaris_core.views.models import VirtualItemKind
from stellaris_core.views.resettlement_economy_views import build_resettlement_economy_view
from stellaris_core.views.technology_view import build_technology_view
from stellaris_platform.localisation_loader import _KNOWN_KEY_PREFIXES, _RELEVANT_PREFIXES
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider


def _w(
    name: str,
    kind: WidgetKind,
    text: str = "",
    *,
    path: str = "",
    x: float = 100.0,
    y: float = 100.0,
    w: float = 120.0,
    h: float = 28.0,
    enabled: bool = True,
    checked: bool | None = None,
    visible: bool = True,
    z: int = 10,
    clipped: bool = False,
    scroll_direction: int = 0,
    scroll_container_point: ScreenPoint | None = None,
) -> RawWidgetNode:
    cx = int((x + w / 2) * 1.2)
    cy = int((y + h / 2) * 1.2)
    return RawWidgetNode(
        address=abs(hash((name, path, x, y))) & 0xFFFFFF,
        name=name,
        kind=kind,
        text=text,
        visible=visible,
        enabled=enabled,
        transparent=False,
        checked=checked,
        focused=False,
        covered=False,
        z_index=z,
        rect=GuiRect(x=x, y=y, width=w, height=h, client_center=ScreenPoint(cx, cy)),
        container_path=path or f"win/{name}",
        clipped=clipped,
        scroll_container_point=scroll_container_point,
        scroll_direction=scroll_direction,
    )


def _snap(win: WindowSnapshot, *, vp_h: int = 864) -> ProbeSnapshot:
    return ProbeSnapshot(
        status=ProviderStatus.READY,
        reason="ok",
        timestamp=1.0,
        process_id=1234,
        build_version="4.6.2",
        active_window_name=win.name,
        focused_widget_addr=0,
        viewport=ViewportInfo(
            logical_width=1280,
            logical_height=720,
            scale_x=1.2,
            scale_y=1.2,
            viewport_width=1536,
            viewport_height=vp_h,
            viewport_offset_x=0,
            viewport_offset_y=0,
        ),
        windows=(win,),
        read_duration_ms=1.0,
    )


class TestFase5Lotto1(unittest.TestCase):
    def tearDown(self) -> None:
        set_language("it")

    def test_l11_technology_grid_row_areas_exposed(self) -> None:
        set_language("it")
        widgets = (
            _w("area_name", WidgetKind.TEXT, "Fisica", path="technology_view/areas_window/grid/row_0/area_name", y=100),
            _w("modifier_value", WidgetKind.TEXT, "+20%", path="technology_view/areas_window/grid/row_0/modifier_value", y=120),
            _w("name", WidgetKind.TEXT, "Laboratori Zero-G", path="technology_view/areas_window/grid/row_0/research/name", y=140),
            _w("area_name", WidgetKind.TEXT, "Sociologia", path="technology_view/areas_window/grid/row_1/area_name", y=240),
            _w("select", WidgetKind.BUTTON, "Scegli", path="technology_view/areas_window/grid/row_1/choose/select", y=260),
            _w("area_name", WidgetKind.TEXT, "Ingegneria", path="technology_view/areas_window/grid/row_2/area_name", y=380),
            _w("name", WidgetKind.TEXT, "Nanomeccanica", path="technology_view/areas_window/grid/row_2/research/name", y=400),
            _w("close", WidgetKind.BUTTON, "Chiudi", path="technology_view/close", x=800, y=40),
        )
        win = WindowSnapshot("technology_view", "interface/technology_view.gui", 0x100, "technology_view", True, True, True, 20, widgets)
        view = build_technology_view(_snap(win), win)
        ids = {i.item_id for i in view.items}
        self.assertIn("tech:area:fisica", ids)
        self.assertIn("tech:active:fisica", ids)
        self.assertIn("tech:area:sociologia", ids)
        self.assertIn("tech:choose:sociologia", ids)
        self.assertIn("tech:area:ingegneria", ids)
        self.assertIn("tech:active:ingegneria", ids)

    def test_l12_select_subview_ignores_nested_unlock_header(self) -> None:
        set_language("it")
        widgets = (
            _w("header", WidgetKind.TEXT, "Sblocca Componente: Acceleratore a Bobina", path="technology_view/select_window/list/row_0/unlocks/row_0/header"),
            _w("header", WidgetKind.TEXT, "Scegli Tecnologia Ingegneria", path="technology_view/select_window/header"),
            _w("name", WidgetKind.TEXT, "Esoscheletri Potenziati", path="technology_view/select_window/list/row_0/name"),
            _w("select", WidgetKind.BUTTON, "Ricerca", path="technology_view/select_window/list/row_0/select"),
            _w("close", WidgetKind.BUTTON, "Chiudi", path="technology_view/select_window/close"),
        )
        win = WindowSnapshot("technology_view", "interface/technology_view.gui", 0x100, "technology_view", True, True, True, 20, widgets)
        view = build_technology_view(_snap(win), win)
        self.assertIn("Scegli Tecnologia Ingegneria", view.subtitle)
        self.assertNotIn("Acceleratore a Bobina", view.subtitle)

    def test_l13_l14_traditions_alt_tree_names_perks_and_clipping(self) -> None:
        set_language("it")
        widgets = (
            _w("tradition_category_gridbox_container", WidgetKind.CONTAINER, path="traditions_alt/tradition_category_gridbox_container", x=100, y=100, w=800, h=600),
            _w("category_label", WidgetKind.TEXT, "Adattabilità", path="traditions_alt/tradition_category_gridbox_container/tradition_category_gridbox/row_0/category_name_container/category_label", y=150),
            _w("category_desc", WidgetKind.TEXT, "Bonus abitabilità", path="traditions_alt/tradition_category_gridbox_container/tradition_category_gridbox/row_0/category_desc", y=170),
            _w("category_adopt_button", WidgetKind.BUTTON, "Adotta", path="traditions_alt/tradition_category_gridbox_container/tradition_category_gridbox/row_0/category_adopt_button", y=190),
            _w("category_label", WidgetKind.TEXT, "Prosperità", path="traditions_alt/tradition_category_gridbox_container/tradition_category_gridbox/row_8/category_name_container/category_label", y=300),
            _w("category_desc", WidgetKind.TEXT, "Nascosto", visible=False, path="traditions_alt/tradition_category_gridbox_container/tradition_category_gridbox/row_8/category_desc", y=320),
            _w("tradition_adopt_button", WidgetKind.BUTTON, "", path="traditions_alt/tradition_category_gridbox_container/tradition_category_gridbox/row_8/tree/tradition_prosperity/tree_12_11_tradition_1/tr_prosperity_administrative_operations/tradition_adopt_button", x=120, y=350),
            _w("tradition_adopt_button", WidgetKind.BUTTON, "Modelli Standard", path="traditions_alt/tradition_category_gridbox_container/tradition_category_gridbox/row_8/tree/tradition_prosperity/tree_12_11_tradition_2/tr_prosperity_sct/tradition_adopt_button", x=220, y=350),
            _w("category_label", WidgetKind.TEXT, "Psionica", path="traditions_alt/tradition_category_gridbox_container/tradition_category_gridbox/row_12/category_name_container/category_label", y=951),
            _w("category_adopt_button", WidgetKind.BUTTON, "Adotta", enabled=False, path="traditions_alt/tradition_category_gridbox_container/tradition_category_gridbox/row_12/category_adopt_button", y=951),
            _w("header", WidgetKind.TEXT, "Selezione Tradizione", path="traditions_alt/header", x=400, y=40),
            _w("close", WidgetKind.BUTTON, "Chiudi", path="traditions_alt/close", x=900, y=40),
        )
        win = WindowSnapshot("traditions_alt", "interface/topbar_traditions_view.gui", 0x200, "traditions_alt", True, True, True, 30, widgets)
        view = build_traditions_view(_snap(win, vp_h=864), win)
        self.assertEqual(view.view_id, "traditions_view")
        self.assertEqual(view.title, "Selezione Tradizione")
        self.assertFalse(any(i.item_id.startswith("lt:txt:alt:") and i.label.lower() == "selezione tradizione" for i in view.items))
        self.assertEqual(format_leaders_traditions_summary(view).count("Selezione Tradizione"), 1)
        by_id = {i.item_id: i for i in view.items}
        self.assertIn("Adattabilità", by_id["lt:btn:trad_cat:0"].label)
        self.assertIn("Bonus abitabilità", by_id["lt:btn:trad_cat:0"].label)
        self.assertIn("Administrative operations", by_id["lt:btn:trad_perk:8:0"].label)
        self.assertIn("Modelli Standard", by_id["lt:btn:trad_perk:8:1"].label)
        self.assertTrue(by_id["lt:btn:trad_cat:12"].clipped)
        self.assertFalse(by_id["lt:btn:trad_cat:0"].clipped)
        self.assertIn("4 comandi disponibili", format_leaders_traditions_summary(view))

    def test_l14_long_subtitle_not_duplicated_in_summary(self) -> None:
        set_language("it")
        long_txt = "Costo della prossima tradizione basato sulle dimensioni dell'impero e sul numero di colonie attive nel territorio galattico."
        widgets = (
            _w("cost_text", WidgetKind.TEXT, long_txt, path="traditions_view/cost_text"),
            _w("category_label", WidgetKind.TEXT, "Vuoto", path="traditions_view/traditions_window/tradition_category_gridbox/row_0/category_label"),
            _w("category_adopt_button", WidgetKind.BUTTON, "Seleziona", path="traditions_view/traditions_window/tradition_category_gridbox/row_0/category_adopt_button"),
        )
        win = WindowSnapshot("traditions_view", "interface/topbar_traditions_view.gui", 0x202, "traditions_view", True, True, True, 20, widgets)
        view = build_traditions_view(_snap(win), win)
        summary = format_leaders_traditions_summary(view)
        self.assertEqual(summary.count(long_txt[:40]), 1)

    def test_l14_traditions_overview_numbered_slots_and_ap(self) -> None:
        set_language("en")
        widgets = [
            _w("tab_traditions_active", WidgetKind.BUTTON, "Traditions", path="traditions_view/tab_traditions_active"),
            _w("category_label", WidgetKind.TEXT, "Empty", path="traditions_view/traditions_window/tradition_category_gridbox/row_0/category_label"),
            _w("category_adopt_button", WidgetKind.BUTTON, "Select", path="traditions_view/traditions_window/tradition_category_gridbox/row_0/category_adopt_button"),
        ]
        for idx in range(8):
            widgets.append(
                _w("ascension_perk_button", WidgetKind.BUTTON, "", path=f"traditions_view/traditions_window/ascension_perks/ap_{idx}/ascension_perk_button", x=100 + idx * 50, y=500)
            )
        widgets.append(_w("close", WidgetKind.BUTTON, "Close", path="traditions_view/close", x=900, y=40))
        win = WindowSnapshot("traditions_view", "interface/topbar_traditions_view.gui", 0x201, "traditions_view", True, True, True, 20, tuple(widgets))
        view = build_traditions_view(_snap(win), win)
        self.assertEqual(view.title, "Traditions and Ascension")
        ap_items = [i for i in view.items if i.item_id.startswith("lt:btn:ap:")]
        self.assertEqual(len(ap_items), 8)
        self.assertIn("Ascension Perk Slot 1", ap_items[0].label)
        self.assertIn("Ascension Perk Slot 8", ap_items[7].label)
        slot0 = next(i for i in view.items if i.item_id == "lt:btn:trad_slot:0")
        self.assertIn("Tradition Slot 1: Empty", slot0.label)

    def test_l14_localisation_loader_tr_prefixes(self) -> None:
        self.assertIn("tr_", _RELEVANT_PREFIXES)
        self.assertIn("tr_", _KNOWN_KEY_PREFIXES)

    def test_l15_outliner_options_dual_spinner_and_checkboxes(self) -> None:
        set_language("it")
        # Z-order fallback style (spinner_upButton / spinner_downButton)
        w_fb = (
            _w("header", WidgetKind.TEXT, "Opzioni Menu Rapido", path="outliner_options/header", x=900, y=150),
            _w("title", WidgetKind.TEXT, "Pianeti", path="outliner_options/row_1/title", x=940, y=200),
            _w("disable", WidgetKind.CHECKBOX, "", checked=True, path="outliner_options/row_1/disable", x=905, y=200),
            _w("up", WidgetKind.BUTTON, "", path="outliner_options/row_1/up", x=1120, y=200),
            _w("down", WidgetKind.BUTTON, "", path="outliner_options/row_1/down", x=1150, y=200),
            _w("planet_display_mode_spinner_title", WidgetKind.TEXT, "Modalità Pianeti", path="outliner_options/planet_mode_container/planet_display_mode_spinner_title", x=920, y=500),
            _w("planet_display_mode_spinner_value", WidgetKind.TEXT, "Icone", path="outliner_options/planet_mode_container/planet_display_mode_spinner_value", x=940, y=520),
            _w("spinner_upButton", WidgetKind.BUTTON, "", path="outliner_options/planet_mode_container/spinner_upButton", x=910, y=520),
            _w("spinner_downButton", WidgetKind.BUTTON, "", path="outliner_options/planet_mode_container/spinner_downButton", x=1120, y=520),
            _w("notification_checkbox", WidgetKind.CHECKBOX, "", checked=False, path="outliner_options/notification_toggle_container/notification_checkbox", x=910, y=580),
            _w("notification_checkbox_text", WidgetKind.TEXT, "Tipo notifica messaggi", path="outliner_options/notification_toggle_container/notification_checkbox_text", x=950, y=580),
            _w("custom_tab_checkbox", WidgetKind.CHECKBOX, "", checked=True, path="outliner_options/custom_tab_toggle_container/custom_tab_checkbox", x=910, y=620),
            _w("custom_tab_checkbox_text", WidgetKind.TEXT, "Scheda personalizzata", path="outliner_options/custom_tab_toggle_container/custom_tab_checkbox_text", x=950, y=620),
            _w("close", WidgetKind.BUTTON, "", path="outliner_options/close", x=1160, y=150),
        )
        win_fb = WindowSnapshot("outliner_options", "outliner_options_zorder", 0x300, "outliner_options", True, True, True, 50, w_fb)
        view_fb = build_resettlement_economy_view(_snap(win_fb), win_fb)
        by_id = {i.item_id: i for i in view_fb.items}
        self.assertEqual(by_id["outliner_options:cat:1:toggle"].label, "Pianeti")
        self.assertTrue(by_id["outliner_options:cat:1:toggle"].checked)
        self.assertEqual(by_id["outliner_options:cat:1:up"].label, "Pianeti: Sposta su")
        sp = by_id["outliner_options:opt:planet_display_mode"]
        self.assertEqual(sp.kind, VirtualItemKind.SPIN_OPTION)
        self.assertEqual(sp.value, "Icone")
        self.assertTrue(sp.prev_enabled)
        self.assertTrue(sp.next_enabled)
        self.assertEqual(by_id["outliner_options:opt:notification_checkbox"].label, "Tipo notifica messaggi")
        self.assertFalse(by_id["outliner_options:opt:notification_checkbox"].checked)
        self.assertEqual(by_id["outliner_options:opt:custom_tab_checkbox"].label, "Scheda personalizzata")
        self.assertIn("outliner_options:action:close", by_id)

        # Container traversal style (SPINNER + _prev / _next)
        w_cnt = (
            _w("header", WidgetKind.TEXT, "Outliner Options", path="outliner_options/header"),
            _w("planet_display_mode_spinner", WidgetKind.SPINNER, "", path="outliner_options/planet_mode_container/planet_display_mode_spinner"),
            _w("planet_display_mode_spinner_prev", WidgetKind.BUTTON, "", path="outliner_options/planet_mode_container/planet_display_mode_spinner_prev", x=910, y=520),
            _w("planet_display_mode_spinner_next", WidgetKind.BUTTON, "", path="outliner_options/planet_mode_container/planet_display_mode_spinner_next", x=1120, y=520),
        )
        win_cnt = WindowSnapshot("outliner_options", "interface/outliner.gui", 0x301, "outliner_options", True, True, True, 50, w_cnt)
        view_cnt = build_resettlement_economy_view(_snap(win_cnt), win_cnt)
        sp_cnt = next(i for i in view_cnt.items if i.item_id == "outliner_options:opt:planet_display_mode")
        self.assertTrue(sp_cnt.prev_enabled)
        self.assertTrue(sp_cnt.next_enabled)

        # Clipped category row propagates clipped, scroll_direction, and scroll_container_point
        spt = ScreenPoint(1100, 380)
        w_clip = (
            _w("header", WidgetKind.TEXT, "Opzioni Menu Rapido", path="outliner_options/header", x=900, y=150),
            _w("title", WidgetKind.TEXT, "Basi Stellari", path="outliner_options/row_15/title", x=940, y=794, clipped=True, scroll_direction=1, scroll_container_point=spt),
            _w("disable", WidgetKind.CHECKBOX, "", checked=True, path="outliner_options/row_15/disable", x=905, y=794, clipped=True, scroll_direction=1, scroll_container_point=spt),
            _w("up", WidgetKind.BUTTON, "", path="outliner_options/row_15/up", x=1120, y=794, clipped=True, scroll_direction=1, scroll_container_point=spt),
            _w("down", WidgetKind.BUTTON, "", path="outliner_options/row_15/down", x=1150, y=794, clipped=True, scroll_direction=1, scroll_container_point=spt),
        )
        win_clip = WindowSnapshot("outliner_options", "outliner_options_zorder", 0x302, "outliner_options", True, True, True, 50, w_clip)
        view_clip = build_resettlement_economy_view(_snap(win_clip), win_clip)
        for iid in ("outliner_options:cat:15:toggle", "outliner_options:cat:15:up", "outliner_options:cat:15:down"):
            it_c = next(i for i in view_clip.items if i.item_id == iid)
            self.assertTrue(it_c.clipped)
            self.assertEqual(it_c.scroll_direction, 1)
            self.assertEqual(it_c.scroll_container_point, spt)

        # Direct test of reader row-clip helper & uppercase/EN title dedup
        spt_fb = ScreenPoint(1100, 400)
        self.assertEqual(OldGuiMemoryProvider._row_clip_state(None, 205.0, 595.0, spt_fb), (False, 0, None))
        self.assertEqual(OldGuiMemoryProvider._row_clip_state(300.0, 205.0, 595.0, spt_fb), (False, 0, None))
        self.assertEqual(OldGuiMemoryProvider._row_clip_state(604.0, 205.0, 595.0, spt_fb), (True, 1, spt_fb))
        self.assertEqual(OldGuiMemoryProvider._row_clip_state(190.0, 205.0, 595.0, spt_fb), (True, -1, spt_fb))
        self.assertEqual(OldGuiMemoryProvider._row_clip_state(604.0, 205.0, 595.0, None), (True, 1, None))

        set_language("en")
        w_en_dup = (
            _w("header", WidgetKind.TEXT, "SELECT TRADITION", path="traditions_alt/header", x=400, y=40),
            _w("close", WidgetKind.BUTTON, "Close", path="traditions_alt/close", x=900, y=40),
        )
        win_en_dup = WindowSnapshot("traditions_alt", "interface/topbar_traditions_view.gui", 0x203, "traditions_alt", True, True, True, 30, w_en_dup)
        view_en_dup = build_traditions_view(_snap(win_en_dup), win_en_dup)
        self.assertFalse(any(i.item_id.startswith("lt:txt:alt:") for i in view_en_dup.items))


if __name__ == "__main__":
    unittest.main()
