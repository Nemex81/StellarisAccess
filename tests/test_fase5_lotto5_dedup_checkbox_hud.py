"""Tests for Fase 5 Lotto 5: text dedup, transient None CCheckBox retry, stable hud:bottom IDs, v1.7.2."""

from __future__ import annotations

import pathlib
import sys
import unittest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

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
from stellaris_core.version import ADDON_VERSION
from stellaris_core.views.fleet_manager_view import build_fleet_manager_view
from stellaris_core.views.fleet_view import build_fleet_view
from stellaris_core.views.ingame_hud_view import build_ingame_hud_view
from stellaris_core.views.leaders_traditions_view import build_leaders_view
from stellaris_core.views.market_view import build_market_view
from stellaris_core.views.planet_view import build_planet_view
from stellaris_core.views.technology_view import _clean_unlock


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


class _SeqProv:
    def __init__(self, states: list[bool | None]) -> None:
        self._states = list(states)
        self.calls = 0

    def read_snapshot(self) -> ProbeSnapshot:
        idx = min(self.calls, len(self._states) - 1)
        self.calls += 1
        st = self._states[idx]
        win = WindowSnapshot(
            "expansion_planner_view",
            "interface/expansion_planner_view.gui",
            0x200,
            "expansion_planner_view",
            True,
            True,
            True,
            50,
            (_node("checked", WidgetKind.CHECKBOX, "", path="expansion_planner_view/filter_is_surveyed/checked", checked=st),),
        )
        return _snap(win)


class _Exec:
    def __init__(self, *, async_mode: bool = False) -> None:
        self.async_mode = async_mode

    def click_client(self, x: int, y: int):
        return True, ("dispatched_async" if self.async_mode else "clicked")


class TestLotto5DedupCheckboxHud(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_version_semver(self) -> None:
        self.assertRegex(ADDON_VERSION, r"^\d+\.\d+\.\d+$")

    def test_l51_text_cleaner_allowlist_and_stat_dedup(self) -> None:
        i18n.set_language("it")
        self.assertEqual(clean_stellaris_text("Unità Unità Unità"), "Unità")
        self.assertEqual(clean_stellaris_text("Distretto Distretto Minerario"), "Distretto Minerario")
        self.assertEqual(clean_stellaris_text("Scafo: Scafo 100%"), "Scafo: 100%")
        self.assertEqual(clean_stellaris_text("Corazza: Corazza 80%"), "Corazza: 80%")
        # Non-allowlist words, numbers, Roman numerals, and Yes/No/Sì preserved
        self.assertEqual(clean_stellaris_text("molto molto bene"), "molto molto bene")
        self.assertEqual(clean_stellaris_text("I I II 1 1 Yes Yes Sì Sì No No"), "I I II 1 1 Yes Yes Sì Sì No No")
        self.assertEqual(clean_stellaris_text("Crediti energetici Minerali"), "Crediti energetici Minerali")
        self.assertEqual(_clean_unlock("Conferisce una piccola quantità di unity Unità Unità Mensile: +2.50%"), "Conferisce una piccola quantità di Unità Mensile: +2.50%")

        i18n.set_language("en")
        self.assertEqual(clean_stellaris_text("Unity Unity"), "Unity")
        self.assertEqual(clean_stellaris_text("Hull: Hull 100%"), "Hull: 100%")
        self.assertEqual(clean_stellaris_text("had had"), "had had")
        self.assertEqual(_clean_unlock("Grants a small amount of unity Unity Unity Monthly: +2.50%"), "Grants a small amount of Unity Monthly: +2.50%")

    def test_l51_view_prefix_cleanup_and_leaders_anti_dup(self) -> None:
        i18n.set_language("it")
        fv_win = WindowSnapshot(
            "fleet_view", "interface/fleet_view.gui", 0x100, "fleet_view", True, True, True, 50,
            (
                _node("fleet_name", WidgetKind.TEXT, "1ª Flotta", path="fleet_view/top/fleet_name"),
                _node("fleet_power", WidgetKind.TEXT, "Potenza militare 188", path="fleet_view/fleet_power"),
                _node("size_limit", WidgetKind.TEXT, "Dimensione flotta 15/50 (15)", path="fleet_view/size_limit"),
                _node("hull_points", WidgetKind.TEXT, "Scafo 100%", path="fleet_view/bottom/hull_points"),
                _node("armor_points", WidgetKind.TEXT, "Corazza 100%", path="fleet_view/bottom/armor_points"),
                _node("shield_points", WidgetKind.TEXT, "Scudi 100%", path="fleet_view/bottom/shield_points"),
            ),
        )
        fv = build_fleet_view(_snap(fv_win), fv_win)
        vals = {i.item_id: i.value for i in fv.items}
        self.assertEqual(vals["fleet:power"], "188")
        self.assertEqual(vals["fleet:size_limit"], "15/50 (15)")
        self.assertEqual(vals["fleet:hull"], "100%")
        self.assertEqual(vals["fleet:armor"], "100%")
        self.assertEqual(vals["fleet:shield"], "100%")

        fm_win = WindowSnapshot(
            "fleet_manager_view", "interface/fleet_manager_view.gui", 0x101, "fleet_manager_view", True, True, True, 50,
            (
                _node("naval_capacity_text", WidgetKind.TEXT, "Capacità Navale 15/100", path="fleet_manager_view/naval_capacity_text"),
                _node("fleet_name", WidgetKind.TEXT, "Scudi della Terra", path="fleet_manager_view/fleet_orders/fleet_name"),
                _node("template_size", WidgetKind.TEXT, "Dimensione flotta 15/50 (15)", path="fleet_manager_view/template_size"),
                _node("offensive_power", WidgetKind.TEXT, "Potenza militare 188", path="fleet_manager_view/offensive_power"),
                _node("health", WidgetKind.TEXT, "Scafo 100%", path="fleet_manager_view/health"),
                _node("armor", WidgetKind.TEXT, "Corazza 100%", path="fleet_manager_view/armor"),
                _node("shields", WidgetKind.TEXT, "Scudi 100%", path="fleet_manager_view/shields"),
            ),
        )
        fm = build_fleet_manager_view(_snap(fm_win), fm_win)
        fvals = {i.item_id: i.value for i in fm.items}
        self.assertEqual(fvals["fm:info:naval_cap"], "15/100")
        self.assertEqual(fvals["fm:sel:name"], "Scudi della Terra")  # fleet proper name untouched!
        self.assertEqual(fvals["fm:sel:size"], "15/50 (15)")
        self.assertEqual(fvals["fm:sel:power"], "188")
        self.assertEqual(fvals["fm:sel:health"], "100%")

        pl_win = WindowSnapshot(
            "planet_view", "interface/planet_view.gui", 0x102, "planet_view", True, True, True, 50,
            (
                _node("planet_name", WidgetKind.TEXT, "Terra", path="planet_view/planet_name"),
                _node("planet_size", WidgetKind.TEXT, "Dimensioni: Dimensione pianeta 18", path="planet_view/planet_size"),
            ),
        )
        pl = build_planet_view(_snap(pl_win), pl_win)
        ident = next(i for i in pl.items if i.item_id == "planet:stat:identity")
        self.assertEqual(ident.value, "Dimensioni 18")

        mk_win = WindowSnapshot(
            "market_view", "interface/market_view.gui", 0x103, "market_view", True, True, True, 50,
            (
                _node("total_bought_text", WidgetKind.TEXT, "Crediti energetici - Totale Acquistato: energy 0", path="market_view/total_bought_text"),
                _node("total_sold_text", WidgetKind.TEXT, "Crediti energetici - Totale Venduto: energy 25", path="market_view/total_sold_text"),
            ),
        )
        mk = build_market_view(_snap(mk_win), mk_win)
        self.assertEqual(next(i for i in mk.items if i.item_id == "market:buy:total").value, "Crediti Energetici 0")
        self.assertEqual(next(i for i in mk.items if i.item_id == "market:sell:total").value, "Crediti Energetici 25")

        # leaders_view expand_leader_button must NOT repeat Dolores Muwanga twice
        ld_win = WindowSnapshot(
            "leaders_view", "interface/topbar_leaders_view.gui", 0x104, "leaders_view", True, True, True, 50,
            (
                _node("name_without_title_text", WidgetKind.TEXT, "Dolores Muwanga", path="leaders_view/list/row_0/item_gridbox/row_0/portrait/name_without_title_text"),
                _node("upkeep_text", WidgetKind.TEXT, "Unità 4.0", path="leaders_view/list/row_0/item_gridbox/row_0/portrait/upkeep_text"),
                _node("expand_leader_button", WidgetKind.BUTTON, "", path="leaders_view/list/row_0/item_gridbox/row_0/expand_leader_button"),
            ),
        )
        ldv = build_leaders_view(_snap(ld_win), ld_win)
        eb = next(i for i in ldv.items if "expand_leader_button" in i.raw_path)
        self.assertEqual(eb.label.count("Dolores Muwanga"), 1)
        self.assertIn("Unità 4.0", eb.label)

    def test_l52_checkbox_transient_none_retry_async_and_sync(self) -> None:
        i18n.set_language("it")
        # Async: [False (init), None (transient 1st poll), True (retry 2nd poll)] -> "selezionata"
        p_async = _SeqProv([False, None, True])
        s_async = _Sink()
        c_async = AccessibilityController(provider=p_async, executor=_Exec(async_mode=True), speech=SpeechPipeline(sink=s_async))
        c_async.poll_once()
        c_async.activate_current()
        c_async.on_async_action_done(True, "clicked")
        self.assertEqual(p_async.calls, 3)
        self.assertTrue(any("selezionata" in m.lower() and "non disponibile" not in m.lower() for m in s_async.messages))

        # Async persistent None: stops after exactly 1 retry (init + 1st + retry = 3 calls)
        p_none = _SeqProv([False, None, None, True])
        s_none = _Sink()
        c_none = AccessibilityController(provider=p_none, executor=_Exec(async_mode=True), speech=SpeechPipeline(sink=s_none))
        c_none.poll_once()
        c_none.activate_current()
        c_none.on_async_action_done(True, "clicked")
        self.assertEqual(p_none.calls, 3)
        self.assertTrue(any("stato non disponibile" in m.lower() for m in s_none.messages))

        # Sync: [False (init), None (transient), True (retry)]
        p_sync = _SeqProv([False, None, True])
        s_sync = _Sink()
        c_sync = AccessibilityController(provider=p_sync, executor=_Exec(async_mode=False), speech=SpeechPipeline(sink=s_sync))
        c_sync.poll_once()
        c_sync.activate_current()
        self.assertEqual(p_sync.calls, 3)
        self.assertTrue(any("selezionata" in m.lower() for m in s_sync.messages))

    def test_l53_stable_hud_bottom_ids_and_collision_suffix(self) -> None:
        i18n.set_language("it")
        mg = WindowSnapshot("maingui", "interface/maingui.gui", 0x10, "maingui", True, True, True, 1, ())
        mb = WindowSnapshot(
            "main_bottom", "interface/main_bottom.gui", 0x11, "main_bottom", True, True, True, 5,
            (
                _node("home_button", WidgetKind.BUTTON, "Base natale", path="main_bottom/home_button", x=100, y=800),
                _node("mapmode_button", WidgetKind.BUTTON, "Mappa 1", path="main_bottom/mapmode_button", x=150, y=800),
                _node("mapmode_button", WidgetKind.BUTTON, "Mappa 2", path="main_bottom/mapmode_button", x=200, y=800),
            ),
        )
        hud = build_ingame_hud_view(_snap(mg, extra_windows=(mb,)))
        b_ids = [i.item_id for i in hud.items if i.item_id.startswith("hud:bottom:")]
        self.assertEqual(b_ids, ["hud:bottom:home_button", "hud:bottom:mapmode_button", "hud:bottom:mapmode_button#2"])


if __name__ == "__main__":
    unittest.main()
