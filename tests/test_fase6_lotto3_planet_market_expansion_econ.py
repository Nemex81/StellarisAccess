"""Tests for Fase 6 Lotto 3 (v1.8.3): planet_view + sidebars, market/monthly_trade, expansion/colonize, resettlement_economy."""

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
from stellaris_core.views.expansion_planner_view import build_colonize_planet_view, build_expansion_planner_view
from stellaris_core.views.market_view import build_market_view, build_monthly_trade_view
from stellaris_core.views.models import VirtualItemKind
from stellaris_core.views.planet_view import build_planet_view
from stellaris_core.views.resettlement_economy_views import build_resettlement_economy_view


def _w(
    name: str,
    kind: WidgetKind,
    text: str,
    path: str,
    x: int = 100,
    y: int = 100,
    enabled: bool = True,
    checked: bool | None = None,
) -> RawWidgetNode:
    return RawWidgetNode(
        abs(hash((name, path, x, y, text))) & 0xFFFFFF,
        name,
        kind,
        text,
        True,
        enabled,
        False,
        checked,
        False,
        False,
        10,
        GuiRect(x, y, 120, 28, ScreenPoint(x + 60, y + 14)),
        path,
    )


def _snap(win: WindowSnapshot) -> ProbeSnapshot:
    vp = ViewportInfo(1536, 864, 1.0, 1.0, 1536, 864, 0, 0)
    return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1234, "4.6.2", win.name, 0, vp, (win,), 1.0)


class TestFase6Lotto3Views(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_version_is_semver(self) -> None:
        self.assertRegex(ADDON_VERSION, r"^\d+\.\d+\.\d+$")

    def test_planet_main_and_sidebar_focus_keys_and_row_grouping(self) -> None:
        i18n.set_language("it")
        pw = WindowSnapshot(
            "planet_view", "interface/planet_view.gui", 0x30, "planet_view", True, True, True, 50,
            (
                _w("planet_name", WidgetKind.TEXT, "Terra", "planet_view/planet_name"),
                _w("summary_tab_active", WidgetKind.BUTTON, "Infrastrutture", "planet_view/summary_tab_active"),
                _w("label", WidgetKind.TEXT, "Distretto Minerario", "planet_view/build_queue/row_0/label"),
                _w("item_button", WidgetKind.BUTTON, "", "planet_view/build_queue/row_0/item_button"),
                _w("previous_planet", WidgetKind.BUTTON, "", "planet_view/header_actions/previous_planet"),
                _w("next_planet", WidgetKind.BUTTON, "", "planet_view/header_actions/next_planet"),
            ),
        )
        pv = build_planet_view(_snap(pw), pw)
        self.assertEqual(pv.focus_key, "planet_view:main")
        q_it = next(i for i in pv.items if i.item_id == "planet:queue:0")
        self.assertEqual(q_it.value, "")
        self.assertTrue(bool(q_it.hint))
        prev_it = next(i for i in pv.items if i.item_id == "planet:action:prev_planet")
        self.assertIn("Alt Freccia Sinistra", prev_it.hint)

        sbw = WindowSnapshot(
            "planet_view", "interface/planet_view.gui", 0x31, "planet_view", True, True, True, 50,
            (
                _w("planet_name", WidgetKind.TEXT, "Terra", "planet_view/planet_name"),
                _w("header", WidgetKind.TEXT, "Costruisci Edificio", "planet_view/side_bar_window/construction_window/header"),
                _w("name", WidgetKind.TEXT, "Fonderia", "planet_view/side_bar_window/construction_window/list/row_0/name", x=100, y=200),
                _w("cost", WidgetKind.TEXT, "400 Minerali", "planet_view/side_bar_window/construction_window/list/row_0/cost", x=220, y=200),
                _w("build_btn", WidgetKind.BUTTON, "Costruisci", "planet_view/side_bar_window/construction_window/list/row_0/build_btn", x=340, y=200),
                _w("close", WidgetKind.BUTTON, "Chiudi", "planet_view/side_bar_window/close", x=500, y=100),
            ),
        )
        sbv = build_planet_view(_snap(sbw), sbw)
        self.assertEqual(sbv.focus_key, "planet_view:construction_window")
        rows = [i for i in sbv.items if i.item_id.startswith("planet:sb_row:")]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].label, "Fonderia")
        self.assertIn("400 Minerali", rows[0].value)
        self.assertTrue(rows[0].announce_value)
        self.assertTrue(bool(rows[0].hint))

        job_sb = WindowSnapshot(
            "planet_view", "interface/planet_view.gui", 0x32, "planet_view", True, True, True, 50,
            (
                _w("planet_name", WidgetKind.TEXT, "Terra", "planet_view/planet_name"),
                _w("header", WidgetKind.TEXT, "Riepilogo Lavori", "planet_view/side_bar_window/job_summary_window/header"),
                _w("name", WidgetKind.TEXT, "Lavoro 10", "planet_view/side_bar_window/job_summary_window/list/row_10/name", x=100, y=300),
                _w("plus", WidgetKind.BUTTON, "+", "planet_view/side_bar_window/job_summary_window/list/row_10/plus", x=220, y=300),
                _w("name", WidgetKind.TEXT, "Lavoro 2", "planet_view/side_bar_window/job_summary_window/list/row_2/name", x=100, y=200),
                _w("plus", WidgetKind.BUTTON, "+", "planet_view/side_bar_window/job_summary_window/list/row_2/plus", x=220, y=200),
                _w("minus", WidgetKind.BUTTON, "-", "planet_view/side_bar_window/job_summary_window/list/row_2/minus", x=260, y=200),
            ),
        )
        jv = build_planet_view(_snap(job_sb), job_sb)
        self.assertEqual(jv.focus_key, "planet_view:job_summary_window")
        jrows = [i for i in jv.items if i.item_id.startswith("planet:sb_row:")]
        self.assertEqual(len(jrows), 3)
        self.assertEqual(jrows[0].label, "Lavoro 2: +")
        self.assertEqual(jrows[1].label, "Lavoro 2: -")
        self.assertEqual(jrows[2].label, "Lavoro 10")

    def test_market_announce_value_and_monthly_trade_checked(self) -> None:
        i18n.set_language("it")
        mw = WindowSnapshot(
            "market_view", "interface/market_view.gui", 0x40, "market_view", True, True, True, 50,
            (
                _w("resource_amount", WidgetKind.TEXT, "energy|1 1250", "market_view/resources_grid/row_0/resource_amount"),
                _w("tile", WidgetKind.BUTTON, "", "market_view/resources_grid/row_0/tile", checked=True),
                _w("close", WidgetKind.BUTTON, "", "market_view/close"),
            ),
        )
        mv = build_market_view(_snap(mw), mw)
        res = next(i for i in mv.items if i.item_id == "market:res:energy")
        self.assertTrue(res.announce_value)
        self.assertIn("1250", res.describe(1, 2))
        self.assertTrue(bool(res.hint))

        mtw = WindowSnapshot(
            "monthly_trade_view", "interface/market_view.gui", 0x41, "monthly_trade_view", True, True, True, 50,
            (
                _w("buy", WidgetKind.BUTTON, "Acquista", "monthly_trade_view/buy", checked=True),
                _w("sell", WidgetKind.BUTTON, "Vendi", "monthly_trade_view/sell", checked=False),
                _w("add", WidgetKind.BUTTON, "Aggiungi", "monthly_trade_view/add"),
            ),
        )
        mtv = build_monthly_trade_view(_snap(mtw), mtw)
        buy = next(i for i in mtv.items if i.item_id == "monthly_trade:buy")
        sell = next(i for i in mtv.items if i.item_id == "monthly_trade:sell")
        self.assertTrue(buy.checked)
        self.assertIn("selezionata", buy.describe(1, 2))
        self.assertFalse(sell.checked)
        add = next(i for i in mtv.items if i.item_id == "monthly_trade:add")
        self.assertIn("Ctrl Invio", add.hint)

    def test_expansion_and_colonize_announce_value_and_hints(self) -> None:
        i18n.set_language("it")
        epw = WindowSnapshot(
            "expansion_planner_view", "interface/expansion_planner_view.gui", 0x50, "expansion_planner_view", True, True, True, 50,
            (
                _w("planet_name", WidgetKind.TEXT, "Beta", "expansion_planner_view/list/row_0/planet_name"),
                _w("habitability_amount", WidgetKind.TEXT, "80%", "expansion_planner_view/list/row_0/habitability_amount"),
                _w("zoom_to_planet", WidgetKind.BUTTON, "", "expansion_planner_view/list/row_0/zoom_to_planet"),
                _w("close", WidgetKind.BUTTON, "", "expansion_planner_view/close"),
            ),
        )
        epv = build_expansion_planner_view(_snap(epw), epw)
        p0 = next(i for i in epv.items if i.item_id == "exp:planet:0")
        self.assertTrue(p0.announce_value)
        self.assertIn("80%", p0.describe(1, 2))
        self.assertTrue(bool(p0.hint))

        cw = WindowSnapshot(
            "colonize_planet_view", "interface/colonize_planet_view.gui", 0x51, "colonize_planet_view", True, True, True, 50,
            (
                _w("title", WidgetKind.TEXT, "Beta", "colonize_planet_view/title"),
                _w("species_name_text", WidgetKind.TEXT, "Umani", "colonize_planet_view/expansion_source_list/row_0/species_name_text"),
                _w("habitability_percentage", WidgetKind.TEXT, "80%", "colonize_planet_view/expansion_source_list/row_0/habitability_percentage"),
                _w("background", WidgetKind.BUTTON, "", "colonize_planet_view/expansion_source_list/row_0/background"),
                _w("colonize_button", WidgetKind.BUTTON, "Colonizza", "colonize_planet_view/colonize_button"),
            ),
        )
        cv = build_colonize_planet_view(_snap(cw), cw)
        src0 = next(i for i in cv.items if i.item_id == "col:source:0")
        self.assertTrue(src0.announce_value)
        self.assertIn("80%", src0.describe(1, 2))
        conf = next(i for i in cv.items if i.item_id == "col:action:confirm")
        self.assertEqual(conf.value, "")
        self.assertIn("Ctrl Invio", conf.hint)

    def test_resettlement_economy_dropdown_announce_value_and_hints(self) -> None:
        i18n.set_language("it")
        rw = WindowSnapshot(
            "manual_resettlement_view", "interface/manual_resettlement_view.gui", 0x60, "manual_resettlement_view", True, True, True, 50,
            (
                _w("source_dropdown", WidgetKind.DROPDOWN, "Terra", "manual_resettlement_view/source_dropdown"),
                _w("transfer_btn", WidgetKind.BUTTON, "Trasferisci", "manual_resettlement_view/transfer_btn"),
                _w("disabled_btn", WidgetKind.BUTTON, "Conferma", "manual_resettlement_view/disabled_btn", enabled=False),
                _w("del_btn", WidgetKind.BUTTON, "Elimina", "manual_resettlement_view/del_btn"),
                _w("close", WidgetKind.BUTTON, "Chiudi", "manual_resettlement_view/close"),
            ),
        )
        rv = build_resettlement_economy_view(_snap(rw), rw)
        dd = next(i for i in rv.items if ":dd:" in i.item_id)
        self.assertEqual(dd.kind, VirtualItemKind.BUTTON)
        self.assertTrue(dd.announce_value)
        self.assertTrue(bool(dd.hint))
        tr_btn = next(i for i in rv.items if i.label == "Trasferisci")
        self.assertEqual(tr_btn.hint, "Invio applica questa azione.")
        dis_btn = next(i for i in rv.items if i.label == "Conferma")
        self.assertEqual(dis_btn.hint, "")
        del_btn = next(i for i in rv.items if i.label == "Elimina")
        self.assertEqual(del_btn.hint, "")

        sw = WindowSnapshot(
            "savegame_view", "interface/savegame_view.gui", 0x61, "savegame_view", True, True, True, 50,
            (
                _w("save_btn", WidgetKind.BUTTON, "Salva", "savegame_view/save_btn"),
                _w("close", WidgetKind.BUTTON, "Chiudi", "savegame_view/close"),
            ),
        )
        sv = build_resettlement_economy_view(_snap(sw), sw)
        self.assertIn("Ctrl Invio", next(i for i in sv.items if i.label == "Salva").hint)

    def test_offscreen_close_falls_back_to_escape_on_activate_and_go_back(self) -> None:
        from stellaris_core.controller import AccessibilityController
        from stellaris_core.speech_pipeline import SpeechPipeline

        class _FakeProvider:
            def __init__(self, sn: ProbeSnapshot) -> None:
                self._sn = sn

            def read_snapshot(self) -> ProbeSnapshot:
                return self._sn

        class _FakeExec:
            def __init__(self) -> None:
                self.clicks: list[tuple[int, int]] = []
                self.escapes = 0

            def click_client(self, x: int, y: int) -> tuple[bool, str]:
                self.clicks.append((x, y))
                return True, "ok"

            def send_escape(self) -> tuple[bool, str]:
                self.escapes += 1
                return True, "ok"

        class _FakeSink:
            def speak(self, *_a, **_kw) -> None:
                pass

            def cancel(self) -> None:
                pass

            def tone(self, *_a, **_kw) -> None:
                pass

        sbw = WindowSnapshot(
            "planet_view", "interface/planet_view.gui", 0x33, "planet_view", True, True, True, 50,
            (
                _w("planet_name", WidgetKind.TEXT, "Terra", "planet_view/planet_name"),
                _w("header", WidgetKind.TEXT, "Decisioni", "planet_view/side_bar_window/decisions_window/header"),
                _w("close", WidgetKind.BUTTON, "Chiudi", "planet_view/side_bar_window/close", x=1546, y=117),
            ),
        )
        # x=1546 -> center x=1606 > viewport_width=1536
        sn = _snap(sbw)
        ex = _FakeExec()
        ctrl = AccessibilityController(provider=_FakeProvider(sn), executor=ex, speech=SpeechPipeline(sink=_FakeSink()))
        ctrl.poll_once()
        v = ctrl.navigation.current_view
        self.assertIsNotNone(v)
        close_idx = next(idx for idx, i in enumerate(v.items) if i.item_id == "planet:sidebar:close")
        ctrl.jump_to_item_index(close_idx)
        ctrl.activate_current()
        self.assertEqual(ex.escapes, 1)
        self.assertEqual(ex.clicks, [])
        self.assertTrue(ctrl.go_back())
        self.assertEqual(ex.escapes, 2)
        self.assertEqual(ex.clicks, [])

    def test_sidebar_close_uses_in_viewport_toggle_fallback(self) -> None:
        i18n.set_language("it")
        # Off-viewport close (x=1556 > 1536) + enabled decisions_button inside viewport -> uses toggle point
        sb_dec = WindowSnapshot(
            "planet_view", "interface/planet_view.gui", 0x34, "planet_view", True, True, True, 50,
            (
                _w("planet_name", WidgetKind.TEXT, "Terra", "planet_view/planet_name"),
                _w("header", WidgetKind.TEXT, "Decisioni", "planet_view/side_bar_window/decisions_window/header"),
                _w("close", WidgetKind.BUTTON, "Chiudi", "planet_view/side_bar_window/close", x=1496, y=117),
                _w("decisions_button", WidgetKind.BUTTON, "Decisioni", "planet_view/summary_window/summary_side_window/planet_summary/decisions_button", x=980, y=262, enabled=True),
            ),
        )
        v_dec = build_planet_view(_snap(sb_dec), sb_dec)
        c_dec = next(i for i in v_dec.items if i.item_id == "planet:sidebar:close")
        self.assertTrue(c_dec.enabled)
        self.assertEqual((c_dec.target_point.x, c_dec.target_point.y), (1040, 276))
        self.assertIn("decisions_button", c_dec.raw_path)

        # In-viewport close -> preserves native side_bar_window/close point
        sb_in = WindowSnapshot(
            "planet_view", "interface/planet_view.gui", 0x35, "planet_view", True, True, True, 50,
            (
                _w("planet_name", WidgetKind.TEXT, "Terra", "planet_view/planet_name"),
                _w("header", WidgetKind.TEXT, "Decisioni", "planet_view/side_bar_window/decisions_window/header"),
                _w("close", WidgetKind.BUTTON, "Chiudi", "planet_view/side_bar_window/close", x=1340, y=117),
                _w("decisions_button", WidgetKind.BUTTON, "Decisioni", "planet_view/summary_window/summary_side_window/planet_summary/decisions_button", x=980, y=262, enabled=True),
            ),
        )
        v_in = build_planet_view(_snap(sb_in), sb_in)
        c_in = next(i for i in v_in.items if i.item_id == "planet:sidebar:close")
        self.assertEqual((c_in.target_point.x, c_in.target_point.y), (1400, 131))
        self.assertIn("/side_bar_window/close", c_in.raw_path)

        # Off-viewport close + disabled terraform_button -> does NOT overwrite close point
        sb_tf = WindowSnapshot(
            "planet_view", "interface/planet_view.gui", 0x36, "planet_view", True, True, True, 50,
            (
                _w("planet_name", WidgetKind.TEXT, "Terra", "planet_view/planet_name"),
                _w("header", WidgetKind.TEXT, "Terraforma", "planet_view/side_bar_window/terraform_window/header"),
                _w("close", WidgetKind.BUTTON, "Chiudi", "planet_view/side_bar_window/close", x=1496, y=117),
                _w("terraform_button", WidgetKind.BUTTON, "Terraforma", "planet_view/summary_window/summary_side_window/planet_summary/terraform_button", x=1115, y=262, enabled=False),
            ),
        )
        v_tf = build_planet_view(_snap(sb_tf), sb_tf)
        c_tf = next(i for i in v_tf.items if i.item_id == "planet:sidebar:close")
        self.assertEqual((c_tf.target_point.x, c_tf.target_point.y), (1556, 131))
        self.assertIn("/side_bar_window/close", c_tf.raw_path)

        # Missing side_bar_window/close + enabled decisions_button -> still emits fallback close
        sb_missing = WindowSnapshot(
            "planet_view", "interface/planet_view.gui", 0x37, "planet_view", True, True, True, 50,
            (
                _w("planet_name", WidgetKind.TEXT, "Terra", "planet_view/planet_name"),
                _w("header", WidgetKind.TEXT, "Decisioni", "planet_view/side_bar_window/decisions_window/header"),
                _w("decisions_button", WidgetKind.BUTTON, "Decisioni", "planet_view/summary_window/summary_side_window/planet_summary/decisions_button", x=980, y=262, enabled=True),
            ),
        )
        v_miss = build_planet_view(_snap(sb_missing), sb_missing)
        c_miss = next(i for i in v_miss.items if i.item_id == "planet:sidebar:close")
        self.assertTrue(c_miss.enabled)
        self.assertFalse(c_miss.clipped)
        self.assertEqual((c_miss.target_point.x, c_miss.target_point.y), (1040, 276))

        # Clipped decisions_button -> NOT used as fallback; close keeps clipped=True and empty hint
        from dataclasses import replace as _replace
        sb_clipped = WindowSnapshot(
            "planet_view", "interface/planet_view.gui", 0x38, "planet_view", True, True, True, 50,
            (
                _w("planet_name", WidgetKind.TEXT, "Terra", "planet_view/planet_name"),
                _w("header", WidgetKind.TEXT, "Decisioni", "planet_view/side_bar_window/decisions_window/header"),
                _replace(_w("close", WidgetKind.BUTTON, "Chiudi", "planet_view/side_bar_window/close", x=1496, y=117), clipped=True),
                _replace(_w("decisions_button", WidgetKind.BUTTON, "Decisioni", "planet_view/summary_window/summary_side_window/planet_summary/decisions_button", x=980, y=262, enabled=True), clipped=True),
            ),
        )
        v_clip = build_planet_view(_snap(sb_clipped), sb_clipped)
        c_clip = next(i for i in v_clip.items if i.item_id == "planet:sidebar:close")
        self.assertTrue(c_clip.clipped)
        self.assertEqual(c_clip.hint, "")
        self.assertIn("/side_bar_window/close", c_clip.raw_path)

    def test_planet_designation_action_and_savegame_delete_guard(self) -> None:
        from stellaris_core.shortcut_flow import enrich_view_shortcuts_and_hints

        i18n.set_language("it")
        pw = WindowSnapshot(
            "planet_view", "interface/planet_view.gui", 0x39, "planet_view", True, True, True, 50,
            (
                _w("planet_name", WidgetKind.TEXT, "Terra", "planet_view/planet_name"),
                _w("designation_button", WidgetKind.BUTTON, "", "planet_view/summary_window/summary_side_window/designation_button_container/designation_button", x=1046, y=315, enabled=True),
                _w("automated_development_button", WidgetKind.BUTTON, "", "planet_view/summary_window/summary_side_window/designation_button_container/automated_development_button", x=1180, y=315, enabled=True),
            ),
        )
        pv = build_planet_view(_snap(pw), pw)
        des = next(i for i in pv.items if i.item_id == "planet:action:designation")
        self.assertTrue(des.enabled)
        self.assertEqual(des.label, "Designazione Colonia")
        self.assertTrue(bool(des.hint))

        sw = WindowSnapshot(
            "savegame_view", "interface/savegame_view.gui", 0x62, "savegame_view", True, True, True, 50,
            (
                _w("name", WidgetKind.TEXT, "autosave_2205.07.01", "savegame_view/list/row_0/name", x=200, y=200),
                _w("delete", WidgetKind.BUTTON, "autosave_2205.07.01", "savegame_view/list/row_0/delete", x=500, y=200, enabled=True),
                _w("name", WidgetKind.TEXT, "autosave_2205.01.01", "savegame_view/list/row_1/name", x=200, y=240),
                _w("delete", WidgetKind.BUTTON, "", "savegame_view/list/row_1/delete", x=500, y=240, enabled=True),
                _w("close", WidgetKind.BUTTON, "Chiudi", "savegame_view/close", x=600, y=100),
            ),
        )
        raw_sv = build_resettlement_economy_view(_snap(sw), sw)
        raw_dels = [i for i in raw_sv.items if i.item_id.endswith(":delete")]
        self.assertEqual(raw_dels[0].label, "Elimina: autosave_2205.07.01")
        self.assertEqual(raw_dels[0].hint, "")
        self.assertIn("elimina", raw_dels[1].label.lower())
        self.assertEqual(raw_dels[1].hint, "")
        sv = enrich_view_shortcuts_and_hints(raw_sv)
        del_items = [i for i in sv.items if i.item_id.endswith(":delete")]
        self.assertIn("irreversibile", del_items[0].hint.lower())
        self.assertFalse(del_items[0].shortcut.startswith("Alt "))
        self.assertIn("irreversibile", del_items[1].hint.lower())
        self.assertFalse(del_items[1].shortcut.startswith("Alt "))

    def test_building_details_offscreen_close_uses_decisions_double_click(self) -> None:
        import inspect
        from stellaris_core.controller import AccessibilityController
        from stellaris_core.speech_pipeline import SpeechPipeline
        from stellaris_platform.action_executor import Win32ActionExecutor

        sig = inspect.signature(Win32ActionExecutor.click_client)
        self.assertIn("repeat", sig.parameters)

        class _Prov:
            def __init__(self, sn: ProbeSnapshot) -> None:
                self._sn = sn

            def read_snapshot(self) -> ProbeSnapshot:
                return self._sn

        class _Exec:
            def __init__(self) -> None:
                self.clicks: list[tuple[int, int, int]] = []
                self.escapes = 0

            def click_client(self, x: int, y: int, *, repeat: int = 1, auto_park: bool = True) -> tuple[bool, str]:
                self.clicks.append((x, y, repeat))
                return True, "ok"

            def send_escape(self) -> tuple[bool, str]:
                self.escapes += 1
                return True, "ok"

        class _Sink:
            def speak(self, *_a, **_kw) -> None:
                pass

            def cancel(self) -> None:
                pass

            def tone(self, *_a, **_kw) -> None:
                pass

        i18n.set_language("it")
        bw = WindowSnapshot(
            "planet_view", "interface/planet_view.gui", 0x3A, "planet_view", True, True, True, 50,
            (
                _w("planet_name", WidgetKind.TEXT, "Terra", "planet_view/planet_name"),
                _w("building_name", WidgetKind.TEXT, "Amministrazione Planetaria", "planet_view/side_bar_window/building_details_window/building_info/building_name/building_name"),
                _w("close", WidgetKind.BUTTON, "Chiudi", "planet_view/side_bar_window/close", x=1496, y=117),
                _w("decisions_button", WidgetKind.BUTTON, "Decisioni", "planet_view/summary_window/summary_side_window/planet_summary/decisions_button", x=980, y=262, enabled=True),
            ),
        )
        bv = build_planet_view(_snap(bw), bw)
        self.assertEqual(bv.title, "Dettagli Edificio")
        self.assertEqual(bv.focus_key, "planet_view:building_details_window")

        ex = _Exec()
        ctrl = AccessibilityController(provider=_Prov(_snap(bw)), executor=ex, speech=SpeechPipeline(sink=_Sink()))
        ctrl.poll_once()
        v = ctrl.navigation.current_view
        c_idx = next(idx for idx, i in enumerate(v.items) if i.item_id == "planet:sidebar:close")
        ctrl.jump_to_item_index(c_idx)
        ctrl.activate_current()
        self.assertEqual(ex.clicks, [(1040, 276, 2)])
        self.assertEqual(ex.escapes, 0)
        self.assertTrue(ctrl.go_back())
        self.assertEqual(ex.clicks, [(1040, 276, 2), (1040, 276, 2)])
        self.assertEqual(ex.escapes, 0)


if __name__ == "__main__":
    unittest.main()
