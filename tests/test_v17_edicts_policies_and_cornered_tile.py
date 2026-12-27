"""Tests for CCorneredTileSprite, compiled icon cleaning, and dedicated edicts_policies_view."""

from __future__ import annotations

from pathlib import Path
import struct
import sys
import unittest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_APP_MODULES = _REPO_ROOT / "addon" / "appModules"
if str(_APP_MODULES) not in sys.path:
    sys.path.insert(0, str(_APP_MODULES))

from stellaris_core.i18n import use_language  # noqa: E402
from stellaris_core.models import (  # noqa: E402
    GuiRect,
    ProbeSnapshot,
    ProviderStatus,
    RawWidgetNode,
    ScreenPoint,
    ViewportInfo,
    WidgetKind,
    WindowSnapshot,
)
from stellaris_core.text_cleaner import clean_stellaris_text  # noqa: E402
from stellaris_core.views.edicts_policies_view import (  # noqa: E402
    build_edicts_policies_view,
    format_edicts_policies_summary,
)
from stellaris_core.views.government_view import build_edicts_view  # noqa: E402
from stellaris_core.views.models import VirtualItemKind  # noqa: E402
from stellaris_platform.oldgui_structures import (  # noqa: E402
    compute_widget_rect,
    load_oldgui_schema,
    parse_int,
    read_cornered_tile_size,
)


class _DictReader:
    def __init__(self, blobs: dict[int, bytes]) -> None:
        self._blobs = blobs

    def read_bytes(self, address: int, size: int) -> bytes | None:
        for base, data in self._blobs.items():
            if base <= address and address + size <= base + len(data):
                off = address - base
                return data[off : off + size]
        return None


def _rect(x: float, y: float, w: float, h: float) -> GuiRect:
    cx = int(round(x + w / 2.0))
    cy = int(round(y + h / 2.0))
    return GuiRect(x=x, y=y, width=w, height=h, client_center=ScreenPoint(x=cx, y=cy))


def _w(
    addr: int,
    name: str,
    kind: WidgetKind,
    text: str,
    path: str,
    rect: GuiRect | None = None,
    *,
    visible: bool = True,
    enabled: bool = True,
    covered: bool = False,
) -> RawWidgetNode:
    return RawWidgetNode(
        address=addr,
        name=name,
        kind=kind,
        text=text,
        visible=visible,
        enabled=enabled,
        transparent=False,
        checked=None,
        focused=False,
        covered=covered,
        z_index=150,
        rect=rect,
        container_path=path,
    )


def _snap(widgets: tuple[RawWidgetNode, ...]) -> ProbeSnapshot:
    win = WindowSnapshot(
        name="edicts_view",
        template_name="interface/edicts_view.gui",
        address=0x2000,
        source="edicts_view",
        visible=True,
        enabled=True,
        active=True,
        z_index=181,
        widgets=widgets,
    )
    return ProbeSnapshot(
        status=ProviderStatus.READY,
        reason="ok",
        timestamp=1.0,
        process_id=1234,
        build_version="4.6.2",
        active_window_name="edicts_view",
        focused_widget_addr=0,
        viewport=ViewportInfo(
            logical_width=1536,
            logical_height=864,
            scale_x=1.0,
            scale_y=1.0,
            viewport_width=1536,
            viewport_height=864,
            viewport_offset_x=0,
            viewport_offset_y=0,
        ),
        windows=(win,),
        read_duration_ms=1.0,
        stats={"windows_count": 1, "widgets_total": len(widgets)},
    )


class TestCorneredTileSpriteAndEdictsView(unittest.TestCase):
    def test_read_cornered_tile_size_and_top_anchored_rect(self) -> None:
        schema = load_oldgui_schema()
        mod_base = 0x140000000
        ct_vt = mod_base + parse_int(schema["vtables_rva"]["CCorneredTileSprite"])
        gfx_addr = 0x200000000
        buf = bytearray(0x200)
        struct.pack_into("<Q", buf, 0x00, ct_vt)
        struct.pack_into("<ff", buf, parse_int(schema["cgraphics_object"]["raw_x"]), -715.0, 327.0)
        struct.pack_into("<HH", buf, parse_int(schema["cgraphics_object"]["ref_width"]), 1536, 864)
        struct.pack_into("<ii", buf, parse_int(schema["cgraphics_object"]["cornered_tile_width"]), 580, 26)
        reader = _DictReader({gfx_addr: bytes(buf)})

        size = read_cornered_tile_size(reader, gfx_addr, mod_base, schema)
        self.assertEqual(size, (580, 26))

        vp = ViewportInfo(1536, 864, 1.0, 1.0, 1536, 864, 0, 0)
        rect = compute_widget_rect(
            reader,
            gfx_addr,
            vp,
            schema,
            override_size=size,
            centered_cartesian=True,
            cartesian_top_anchored=True,
        )
        self.assertIsNotNone(rect)
        self.assertEqual((rect.x, rect.y, rect.width, rect.height), (53.0, 105.0, 580.0, 26.0))
        self.assertEqual(rect.client_center, ScreenPoint(343, 118))

        # Fail-closed on non-matching vtable
        struct.pack_into("<Q", buf, 0x00, ct_vt + 8)
        self.assertIsNone(read_cornered_tile_size(_DictReader({gfx_addr: bytes(buf)}), gfx_addr, mod_base, schema))
        # Fail-closed on out-of-range size
        struct.pack_into("<Q", buf, 0x00, ct_vt)
        struct.pack_into("<ii", buf, parse_int(schema["cgraphics_object"]["cornered_tile_width"]), 0, 26)
        self.assertIsNone(read_cornered_tile_size(_DictReader({gfx_addr: bytes(buf)}), gfx_addr, mod_base, schema))

    def test_clean_stellaris_text_compiled_icons_it_and_en(self) -> None:
        with use_language("it"):
            self.assertEqual(clean_stellaris_text("\x11Y\x13unity|1 6\x11!"), "Unità 6")
            self.assertEqual(
                clean_stellaris_text("\x13diplo_weight|1  Politiche Diplomatiche"),
                "Peso diplomatico Politiche Diplomatiche",
            )
            self.assertEqual(
                clean_stellaris_text("\x13economy|1  Politiche Economiche"),
                "Politiche Economiche",
            )
            self.assertEqual(clean_stellaris_text("£unity|1£ 6"), "Unità 6")

        with use_language("en"):
            self.assertEqual(clean_stellaris_text("\x11Y\x13unity|1 6\x11!"), "Unity 6")
            self.assertEqual(
                clean_stellaris_text("\x13economy|1  Economic Policies"),
                "Economic Policies",
            )

    def test_edicts_policies_view_collapsed_and_edicts_it_en(self) -> None:
        widgets = (
            _w(1, "close", WidgetKind.BUTTON, "", "edicts_view/close", _rect(1263, 56, 38, 38)),
            _w(2, "tab_council", WidgetKind.BUTTON, "Consiglio", "edicts_view/tab_council", _rect(15, 678, 173, 42)),
            _w(3, "tab_edicts_policies", WidgetKind.BUTTON, "Politiche & Editti", "edicts_view/tab_edicts_policies", _rect(135, 678, 181, 42)),
            _w(4, "tab_factions", WidgetKind.BUTTON, "Fazioni", "edicts_view/tab_factions", _rect(255, 678, 181, 42)),
            _w(5, "edict_fund", WidgetKind.TEXT, "0 / 20", "edicts_view/edicts_view/edict_fund", _rect(650, 50, 100, 20)),
            _w(6, "select_button", WidgetKind.BUTTON, "Rafforzare i Confini", "edicts_view/edicts_view/edict_list_window/edict_list/row_0/select_button", _rect(660, 110, 30, 30)),
            _w(7, "edicts_name", WidgetKind.TEXT, "Rafforzare i Confini", "edicts_view/edicts_view/edict_list_window/edict_list/row_0/edicts_name", _rect(658, 105, 280, 200)),
            _w(8, "cost", WidgetKind.TEXT, clean_stellaris_text("\x11Y\x13unity|1 6\x11!"), "edicts_view/edicts_view/edict_list_window/edict_list/row_0/cost", _rect(658, 105, 55, 37)),
            _w(9, "upkeep", WidgetKind.TEXT, clean_stellaris_text("\x11Y\x13unity|1 6\x11!"), "edicts_view/edicts_view/edict_list_window/edict_list/row_0/upkeep", _rect(658, 105, 55, 37)),
            _w(10, "select_button", WidgetKind.BUTTON, "Editto Attivo", "edicts_view/edicts_view/edict_list_window/edict_list/row_1/select_button", _rect(660, 151, 30, 30)),
            _w(11, "edicts_name", WidgetKind.TEXT, "Editto Attivo", "edicts_view/edicts_view/edict_list_window/edict_list/row_1/edicts_name", _rect(658, 146, 280, 200)),
            _w(12, "active", WidgetKind.TEXT, "Attiva", "edicts_view/edicts_view/edict_list_window/edict_list/row_1/active", _rect(700, 146, 80, 18)),
            _w(13, "collapse_all_button", WidgetKind.BUTTON, "Politiche", "edicts_view/policies_view/collapse_all_button", _rect(598, 52, 42, 42)),
            _w(14, "in_breach_header", WidgetKind.TEXT, "In Violazione", "edicts_view/policies_view/in_breach_container/in_breach_header", _rect(325, 5, 120, 20)),
            _w(15, "background", WidgetKind.BUTTON, "", "edicts_view/policies_view/policy_list_window/policy_list/row_0/background", _rect(53, 105, 580, 26)),
            _w(16, "category_name", WidgetKind.TEXT, clean_stellaris_text("\x13diplo_weight|1  Politiche Diplomatiche"), "edicts_view/policies_view/policy_list_window/policy_list/row_0/category_name", _rect(53, 105, 500, 20)),
            _w(17, "background", WidgetKind.BUTTON, "", "edicts_view/policies_view/policy_list_window/policy_list/row_1/background", _rect(53, 134, 580, 26)),
            _w(18, "category_name", WidgetKind.TEXT, clean_stellaris_text("\x13economy|1  Politiche Economiche"), "edicts_view/policies_view/policy_list_window/policy_list/row_1/category_name", _rect(53, 134, 500, 20)),
        )
        snap = _snap(widgets)
        with use_language("it"):
            view = build_edicts_view(snap)
            self.assertEqual(view.view_id, "edicts_view")
            self.assertEqual(view.sections, ("Politiche", "Editti", "Schede", "Azioni"))
            collapse = next(i for i in view.items if i.item_id == "edicts:policies:collapse_all")
            self.assertEqual(collapse.label, "Espandi o comprimi tutte le politiche")
            cat0 = next(i for i in view.items if i.item_id == "edicts:policy_cat:0")
            self.assertEqual(cat0.label, "Politiche Diplomatiche")
            self.assertTrue(cat0.enabled)
            self.assertEqual(cat0.target_point, ScreenPoint(343, 118))
            cat1 = next(i for i in view.items if i.item_id == "edicts:policy_cat:1")
            self.assertEqual(cat1.label, "Politiche Economiche")
            fund = next(i for i in view.items if i.item_id == "edicts:fund")
            self.assertEqual((fund.label, fund.value), ("Fondo Editti", "0 / 20"))
            e0 = next(i for i in view.items if i.item_id == "edicts:edict:0")
            self.assertEqual(e0.kind, VirtualItemKind.CHECKBOX)
            self.assertFalse(e0.checked)
            self.assertIn("Costo: Unità 6, Mantenimento: Unità 6", e0.label)
            e1 = next(i for i in view.items if i.item_id == "edicts:edict:1")
            self.assertTrue(e1.checked)
            tab_ed = next(i for i in view.items if i.item_id == "gov:tab:edicts")
            self.assertEqual(tab_ed.kind, VirtualItemKind.TAB)
            self.assertTrue(tab_ed.checked)
            self.assertIn("attiva", tab_ed.label)
            close = next(i for i in view.items if i.item_id == "gov:action:close")
            self.assertEqual(close.target_point, ScreenPoint(1282, 75))
            summary = format_edicts_policies_summary(view)
            self.assertIn("in violazione", summary.lower())
            self.assertIn("Fondo Editti: 0 / 20", summary)
            self.assertIn("1 su 2", summary)
            self.assertIn("2 categorie", summary)

        with use_language("en"):
            view_en = build_edicts_policies_view(snap)
            self.assertEqual(view_en.sections, ("Policies", "Edicts", "Tabs", "Actions"))
            summary_en = format_edicts_policies_summary(view_en)
            self.assertIn("Edict Fund: 0 / 20", summary_en)
            self.assertIn("1 of 2", summary_en)

    def test_edicts_policies_view_expanded_policy_and_options(self) -> None:
        widgets = (
            _w(1, "background", WidgetKind.BUTTON, "", "edicts_view/policies_view/policy_list_window/policy_list/row_0/background", _rect(53, 105, 580, 26)),
            _w(2, "category_name", WidgetKind.TEXT, "Politiche Militari", "edicts_view/policies_view/policy_list_window/policy_list/row_0/category_name", _rect(53, 105, 500, 20)),
            _w(3, "background", WidgetKind.BUTTON, "", "edicts_view/policies_view/policy_list_window/policy_list/row_1/background", _rect(53, 134, 580, 27)),
            _w(4, "policy_name", WidgetKind.TEXT, "Filosofia di Guerra", "edicts_view/policies_view/policy_list_window/policy_list/row_1/policy_name", _rect(99, 139, 300, 20)),
            _w(5, "selected_option_name", WidgetKind.TEXT, "Guerre Difensive", "edicts_view/policies_view/policy_list_window/policy_list/row_1/selected_option_name", _rect(323, 139, 260, 20)),
            _w(6, "option_button", WidgetKind.BUTTON, "", "edicts_view/policies_view/policy_list_window/policy_list/row_1/options/row_0/option_button", _rect(68, 164, 553, 27)),
            _w(7, "name", WidgetKind.TEXT, "Guerre Illimitate", "edicts_view/policies_view/policy_list_window/policy_list/row_1/options/row_0/name", _rect(110, 170, 300, 20)),
            _w(8, "option_button", WidgetKind.BUTTON, "", "edicts_view/policies_view/policy_list_window/policy_list/row_1/options/row_1/option_button", _rect(68, 194, 553, 27)),
            _w(9, "name", WidgetKind.TEXT, "Guerre Difensive", "edicts_view/policies_view/policy_list_window/policy_list/row_1/options/row_1/name", _rect(110, 200, 300, 20)),
        )
        with use_language("it"):
            view = build_edicts_policies_view(_snap(widgets))
            pol = next(i for i in view.items if i.item_id == "edicts:policy:1")
            self.assertEqual(pol.label, "Filosofia di Guerra: Guerre Difensive")
            self.assertTrue(pol.enabled)
            self.assertEqual(pol.target_point, ScreenPoint(343, 148))
            opt0 = next(i for i in view.items if i.item_id == "edicts:policy:1:opt:0")
            opt1 = next(i for i in view.items if i.item_id == "edicts:policy:1:opt:1")
            self.assertEqual(opt0.kind, VirtualItemKind.CHECKBOX)
            self.assertFalse(opt0.checked)
            self.assertTrue(opt1.checked)
            self.assertTrue(opt0.enabled and opt1.enabled)
            summary = format_edicts_policies_summary(view)
            self.assertIn("1 categorie e 1 politiche", summary)


if __name__ == "__main__":
    unittest.main()
