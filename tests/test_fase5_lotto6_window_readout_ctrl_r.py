"""Tests for Fase 5 Lotto 6: 3-level contextual window readout, Ctrl+R, anti-spam, settings, v1.8.0."""

from __future__ import annotations

import ast
import pathlib
import sys
import unittest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

from stellaris_core import i18n
from stellaris_core.controller import AccessibilityController
from stellaris_core.help_catalog import get_context_short_hints
from stellaris_core.hud_readout_flow import format_view_summary
from stellaris_core.locales.common_en import COMMON_EN
from stellaris_core.locales.common_it import COMMON_IT
from stellaris_core.locales.help_en import CONTEXT_HINTS_EN, GLOBAL_CATEGORIES_EN, GLOBAL_HELP_SUMMARY_EN
from stellaris_core.locales.help_it import CONTEXT_HINTS_IT, GLOBAL_CATEGORIES_IT, GLOBAL_HELP_SUMMARY_IT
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
from stellaris_core.navigation import NavigationState, normalize_volatile_label
from stellaris_core.settings_model import AddonSettings, DEFAULT_SETTINGS, coerce_settings
from stellaris_core.speech_pipeline import SpeechPipeline
from stellaris_core.version import ADDON_VERSION
from stellaris_core.views.models import VirtualItem, VirtualItemKind, VirtualView
from stellaris_core.window_readout import GOTOBOX_DEBOUNCE_SECONDS, format_window_readout
from stellaris_platform.nvda_settings import CONFIG_SPEC, NvdaSettingsManager


class _Sink:
    def __init__(self) -> None:
        self.messages: list[str] = []

    def speak(self, text: str, interrupt: bool = True) -> None:
        self.messages.append(text)

    def cancel(self) -> None:
        pass

    def tone(self, hz: float, ms: int, volume: int = 28) -> None:
        pass


class _FakeExec:
    def __init__(self) -> None:
        self.park_calls: int = 0

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        return (True, "clicked")

    def send_escape(self) -> tuple[bool, str]:
        return (True, "sent")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        return (True, "sent")

    def park_cursor(self, *, force: bool = False, avoid_pt=None) -> tuple[bool, str]:
        self.park_calls += 1
        return (True, "parked")


class _SeqProvider:
    def __init__(self, snaps: list[ProbeSnapshot]) -> None:
        self._snaps = list(snaps)
        self.idx = 0

    def read_snapshot(self) -> ProbeSnapshot:
        snap = self._snaps[min(self.idx, len(self._snaps) - 1)]
        self.idx += 1
        return snap


def _node(
    name: str,
    kind: WidgetKind,
    text: str = "",
    *,
    path: str,
    x: int = 100,
    y: int = 100,
    enabled: bool = True,
) -> RawWidgetNode:
    return RawWidgetNode(
        address=abs(hash((name, path, x, y, text))) & 0xFFFFFF,
        name=name,
        kind=kind,
        text=text,
        visible=True,
        enabled=enabled,
        transparent=False,
        checked=None,
        focused=False,
        covered=False,
        z_index=10,
        rect=GuiRect(x, y, 24, 24, ScreenPoint(x, y)),
        container_path=path,
    )


def _snap(win: WindowSnapshot, *, console_open: bool = False) -> ProbeSnapshot:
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
        console_open=console_open,
    )


def _vview(
    view_id: str,
    title: str,
    subtitle: str = "",
    items: tuple[VirtualItem, ...] = (),
    sections: tuple[str, ...] = (),
) -> VirtualView:
    return VirtualView(
        view_id=view_id,
        title=title,
        subtitle=subtitle,
        sections=sections or tuple(dict.fromkeys(i.section for i in items if i.section)),
        items=items,
    )


def _vitem(item_id: str, label: str, value: str = "", kind: VirtualItemKind = VirtualItemKind.BUTTON, section: str = "Main") -> VirtualItem:
    return VirtualItem(
        item_id=item_id,
        label=label,
        value=value,
        kind=kind,
        enabled=True,
        checked=None,
        focused=False,
        section=section,
        target_point=ScreenPoint(100, 100),
    )


class TestLotto6WindowReadoutCtrlR(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_version_semver(self) -> None:
        self.assertRegex(ADDON_VERSION, r"^\d+\.\d+\.\d+$")

    def test_normalize_volatile_label_and_navigation_change_kind(self) -> None:
        self.assertEqual(normalize_volatile_label("2200.01.01 Energia +12.5% (3/10)"), "# Energia # (#)")
        self.assertEqual(normalize_volatile_label("Terra 12 distretti"), normalize_volatile_label("Terra 15 distretti"))
        # Entity names and numbered colonies/fleets/sectors/systems must NOT collide!
        self.assertNotEqual(normalize_volatile_label("Colonia 1"), normalize_volatile_label("Colonia 2"))
        self.assertNotEqual(normalize_volatile_label("1ª Flotta"), normalize_volatile_label("2ª Flotta"))
        self.assertNotEqual(normalize_volatile_label("Settore 1"), normalize_volatile_label("Settore 2"))
        self.assertNotEqual(normalize_volatile_label("Sistema KE-451"), normalize_volatile_label("Sistema KE-999"))
        self.assertNotEqual(normalize_volatile_label("Terra 1"), normalize_volatile_label("Terra 2"))

        nav = NavigationState()
        v1 = _vview("planet_view", "Terra", "2200.01.01 12/20 pop", (_vitem("p:1", "Distretto"),))
        changed, _ = nav.apply_view(v1)
        self.assertTrue(changed)
        self.assertEqual(nav.last_change_kind, "view")

        # Numeric-only subtitle change suppressed on planet_view
        v2 = _vview("planet_view", "Terra", "2200.02.15 15/20 pop", (_vitem("p:1", "Distretto"),))
        changed, _ = nav.apply_view(v2)
        self.assertFalse(changed)
        self.assertEqual(nav.last_change_kind, "")

        # Switching numbered colonies/fleets on same view_id MUST trigger title change
        f1 = _vview("fleet_view", "1ª Flotta", "", (_vitem("f:1", "Nome", "1ª Flotta", VirtualItemKind.TEXT),))
        f2 = _vview("fleet_view", "2ª Flotta", "", (_vitem("f:1", "Nome", "2ª Flotta", VirtualItemKind.TEXT),))
        nav.apply_view(f1)
        f_changed, _ = nav.apply_view(f2)
        self.assertTrue(f_changed)
        self.assertEqual(nav.last_change_kind, "title")

        nav.apply_view(v1)

        # Semantic subtitle change triggers "subtitle"
        v3 = _vview("planet_view", "Terra", "Scheda Armate", (_vitem("p:1", "Distretto"),))
        changed, _ = nav.apply_view(v3)
        self.assertTrue(changed)
        self.assertEqual(nav.last_change_kind, "subtitle")

        # Title change triggers "title"
        v4 = _vview("planet_view", "Marte", "Scheda Armate", (_vitem("p:1", "Distretto"),))
        changed, _ = nav.apply_view(v4)
        self.assertTrue(changed)
        self.assertEqual(nav.last_change_kind, "title")

        # event_window and gotobox are excluded from numeric normalization
        ev1 = _vview("event_window", "Evento", "Anomalia 1", (_vitem("e:1", "OK"),))
        ev2 = _vview("event_window", "Evento", "Anomalia 2", (_vitem("e:1", "OK"),))
        nav.apply_view(ev1)
        ev_changed, _ = nav.apply_view(ev2)
        self.assertTrue(ev_changed)
        self.assertEqual(nav.last_change_kind, "subtitle")

        gb1 = _vview("gotobox", "Ricerca", "12 risultati", (_vitem("gotobox:row:0", "Sole"),))
        gb2 = _vview("gotobox", "Ricerca", "3 risultati", (_vitem("gotobox:row:0", "Sole"),))
        nav.apply_view(gb1)
        gb_changed, _ = nav.apply_view(gb2)
        self.assertTrue(gb_changed)
        self.assertEqual(nav.last_change_kind, "subtitle")

        nav.clear()
        self.assertEqual(nav.last_change_kind, "")

    def test_get_context_short_hints_it_en_and_unmapped(self) -> None:
        i18n.set_language("it")
        hint_it = get_context_short_hints("planet_view", max_entries=3)
        self.assertTrue(hint_it.startswith("Tasti rapidi:"))
        sys_hint = get_context_short_hints("atlas:system:42", max_entries=2)
        self.assertTrue(sys_hint.startswith("Tasti rapidi:"))
        self.assertEqual(get_context_short_hints("rename_dialog"), "")
        self.assertEqual(get_context_short_hints("help:global"), "")

        i18n.set_language("en")
        hint_en = get_context_short_hints("planet_view", max_entries=3)
        self.assertTrue(hint_en.startswith("Shortcuts:"))

    def test_three_level_readout_it_en_and_view_summaries(self) -> None:
        sink = _Sink()
        ctrl = AccessibilityController(provider=_SeqProvider([]), executor=_FakeExec(), speech=SpeechPipeline(sink=sink))

        # Level 1 compact/dialog views (IT)
        i18n.set_language("it")
        ev = _vview(
            "event_window",
            "Evento",
            "Segnale Antico",
            (
                _vitem("event:desc", "Testo", "Un segnale misterioso proviene dal pianeta.", VirtualItemKind.TEXT, "Testo"),
                _vitem("event:opt:0", "Indaga subito", "", VirtualItemKind.BUTTON, "Opzioni"),
            ),
        )
        ctrl._nav.apply_view(ev)
        ev_full = format_window_readout(ctrl, ev, force_full=True, summary_fn=format_view_summary)
        self.assertIn("Opzioni:", ev_full)
        self.assertIn("Ctrl R", ev_full)

        pop = _vview("popup_dialog", "Conferma", "Uscire dalla partita?", (_vitem("p:cancel", "Annulla"), _vitem("p:ok", "Conferma")))
        ctrl._nav.apply_view(pop)
        pop_msg = format_window_readout(ctrl, pop, force_full=False, summary_fn=format_view_summary)
        self.assertIn("Conferma", pop_msg)
        self.assertIn("Tasti rapidi:", pop_msg)

        for vid, title, items in (
            ("gotobox", "Ricerca Rapida", (_vitem("gotobox:row:0", "Sole"), _vitem("gotobox:row:1", "Alfa"))),
            ("pause_menu", "Menu Pausa", (_vitem("pm:0", "Riprendi"), _vitem("pm:1", "Salva"))),
            ("start_screen", "Benvenuto", (_vitem("ss:0", "Inizia"),)),
            ("fleet_view", "Flotta 1", (_vitem("fleet:name", "1ª Flotta", "", VirtualItemKind.TEXT),)),
            ("outliner", "Outliner", (_vitem("o:0", "Terra", "", VirtualItemKind.BUTTON, "Pianeti"),)),
            ("empire:menu", "Menu Impero", (_vitem("em:0", "Governo"),)),
            ("custom_unknown_view", "Finestra Nuova", (_vitem("c:0", "Info", "Valore", VirtualItemKind.TEXT), _vitem("c:1", "Chiudi"))),
        ):
            v = _vview(vid, title, "", items)
            ctrl._nav.apply_view(v)
            msg = format_window_readout(ctrl, v, force_full=True, summary_fn=format_view_summary)
            self.assertIn(title, msg, f"Missing title in summary for {vid}: {msg}")

        # Level 2 in English
        i18n.set_language("en")
        pv = _vview(
            "planet_view",
            "Earth",
            "Capital",
            (
                _vitem("planet:tab:summary", "Summary", "", VirtualItemKind.TAB, "Tabs"),
                _vitem("planet:btn:0", "Build District", "", VirtualItemKind.BUTTON, "Districts"),
            ),
            ("Tabs", "Districts"),
        )
        ctrl._nav.apply_view(pv)
        pv_msg = format_window_readout(ctrl, pv, force_full=False, summary_fn=format_view_summary)
        self.assertIn("Earth", pv_msg)
        self.assertIn("Shortcuts:", pv_msg)
        self.assertIn("Ctrl R", pv_msg)

    def test_controller_autopark_level3_debounce_console_and_setting(self) -> None:
        i18n.set_language("it")
        now = [10.0]

        gb1 = WindowSnapshot(
            "gotobox", "interface/gotobox.gui", 0x300, "gotobox", True, True, True, 80,
            (_node("title", WidgetKind.TEXT, "Ricerca 12 risultati", path="gotobox/title"), _node("row0", WidgetKind.BUTTON, "Sole", path="gotobox/list/row_0/btn")),
        )
        gb2 = WindowSnapshot(
            "gotobox", "interface/gotobox.gui", 0x300, "gotobox", True, True, True, 80,
            (_node("title", WidgetKind.TEXT, "Ricerca 5 risultati", path="gotobox/title"), _node("row0", WidgetKind.BUTTON, "Sole", path="gotobox/list/row_0/btn")),
        )
        # Test Level 3 + auto_park only on "view" + gotobox 0.6s debounce using direct views
        sink = _Sink()
        ex = _FakeExec()
        prov = _SeqProvider([_snap(gb1)])
        ctrl = AccessibilityController(provider=prov, executor=ex, speech=SpeechPipeline(sink=sink), clock=lambda: now[0])
        from stellaris_core import window_readout

        v_open = _vview("gotobox", "Ricerca", "1 risultato", (_vitem("gotobox:row:0", "Sole"),))
        ctrl._nav.apply_view(v_open)
        self.assertEqual(ctrl._nav.last_change_kind, "view")
        window_readout.announce_view_change(ctrl, v_open, console_open=False)
        self.assertEqual(len(sink.messages), 1)
        self.assertTrue(sink.messages[0].startswith("Ricerca."), sink.messages[0])
        self.assertIn("1 risultato", sink.messages[0])
        self.assertIn("Tasti rapidi:", sink.messages[0])

        # Verify gotobox title-before-subtitle ordering even if subtitle diverges
        v_div = _vview("gotobox", "Ricerca", "12 risultati", (_vitem("gotobox:row:0", "Sole"),))
        div_msg = format_window_readout(ctrl, v_div, force_full=False, summary_fn=format_view_summary)
        self.assertTrue(div_msg.startswith("Ricerca."), div_msg)
        self.assertNotIn("12 risultati", div_msg)

        # Within 0.6s debounce -> suppressed
        now[0] += 0.2
        v_upd1 = _vview("gotobox", "Ricerca", "5 risultati", (_vitem("gotobox:row:0", "Sole"),))
        ctrl._nav.apply_view(v_upd1)
        self.assertEqual(ctrl._nav.last_change_kind, "subtitle")
        window_readout.announce_view_change(ctrl, v_upd1, console_open=False)
        self.assertEqual(len(sink.messages), 1)

        # Past 0.6s debounce -> Level 3 concise update without full shortcut repeat
        now[0] += GOTOBOX_DEBOUNCE_SECONDS
        v_upd2 = _vview("gotobox", "Ricerca", "2 risultati", (_vitem("gotobox:row:0", "Sole"),))
        ctrl._nav.apply_view(v_upd2)
        window_readout.announce_view_change(ctrl, v_upd2, console_open=False)
        self.assertEqual(len(sink.messages), 2)
        self.assertIn("2 risultati", sink.messages[1])
        self.assertNotIn("Tasti rapidi:", sink.messages[1])

        # console_open=True suppresses non-event readout, keeps event_window CRITICAL
        sink.messages.clear()
        v_pl = _vview("planet_view", "Terra", "Riepilogo", (_vitem("p:0", "Edificio"),))
        ctrl._nav.apply_view(v_pl)
        window_readout.announce_view_change(ctrl, v_pl, console_open=True)
        self.assertEqual(sink.messages, [])

        v_ev = _vview("event_window", "Evento", "Crisi!", (_vitem("e:0", "Affronta"),))
        ctrl._nav.apply_view(v_ev)
        window_readout.announce_view_change(ctrl, v_ev, console_open=True)
        self.assertEqual(len(sink.messages), 1)
        self.assertIn("Crisi!", sink.messages[0])

        # auto_read_window_content=False emits header-only for non-event, full for event
        ctrl.apply_settings(DEFAULT_SETTINGS.with_field("auto_read_window_content", False))
        sink.messages.clear()
        v_mkt = _vview("market_view", "Mercato", "Interno", (_vitem("m:0", "Compra"),))
        ctrl._nav.apply_view(v_mkt)
        window_readout.announce_view_change(ctrl, v_mkt, console_open=False)
        self.assertEqual(len(sink.messages), 1)
        self.assertNotIn("Tasti rapidi:", sink.messages[0])

        # poll_once parks cursor ONLY on "view", not on "subtitle"
        ex_park = _FakeExec()
        s1 = _snap(WindowSnapshot("planet_view", "interface/planet_view.gui", 0x10, "planet_view", True, True, True, 50, (_node("planet_name", WidgetKind.TEXT, "Terra", path="planet_view/planet_name"),)))
        s2 = _snap(WindowSnapshot("planet_view", "interface/planet_view.gui", 0x10, "planet_view", True, True, True, 50, (_node("planet_name", WidgetKind.TEXT, "Marte", path="planet_view/planet_name"),)))
        c_park = AccessibilityController(provider=_SeqProvider([s1, s2]), executor=ex_park, speech=SpeechPipeline(sink=_Sink()))
        c_park.poll_once()
        self.assertEqual(ex_park.park_calls, 1)
        c_park.poll_once()
        self.assertEqual(ex_park.park_calls, 1)

    def test_settings_persistence_and_locales_parity(self) -> None:
        self.assertTrue(DEFAULT_SETTINGS.auto_read_window_content)
        self.assertIn("auto_read_window_content", CONFIG_SPEC)
        self.assertFalse(coerce_settings({"auto_read_window_content": "false"}).auto_read_window_content)
        self.assertTrue(coerce_settings({"auto_read_window_content": "invalid"}).auto_read_window_content)

        fake_conf: dict = {}
        mgr = NvdaSettingsManager(conf_obj=fake_conf)
        saved = mgr.save(AddonSettings(auto_read_window_content=False))
        self.assertFalse(saved.auto_read_window_content)
        self.assertFalse(mgr.load().auto_read_window_content)

        # Verify settings_dialog wires auto_read_chk in both sizer branches, populate, and read
        dlg_src = (_ROOT / "addon" / "appModules" / "stellaris_platform" / "settings_dialog.py").read_text(encoding="utf-8")
        self.assertGreaterEqual(dlg_src.count("auto_read_chk = "), 2)
        self.assertIn("auto_read_chk.SetValue(bool(cfg.auto_read_window_content))", dlg_src)
        self.assertIn('"auto_read_window_content": bool(auto_read_chk.GetValue())', dlg_src)

        # Minimal fake controller without _atlas_snapshot must not crash format_view_summary
        class _MinimalCtrl:
            pass
        atlas_v = _vview("atlas:system:42", "Sistema Sole", "Capitale", (_vitem("a:0", "Terra"),))
        self.assertIn("Sistema Sole", format_view_summary(_MinimalCtrl(), atlas_v))
        self.assertIn("Tasti rapidi:", format_window_readout(_MinimalCtrl(), atlas_v, force_full=True, summary_fn=format_view_summary))

        self.assertIn("settings.auto_read_window_content", COMMON_IT)
        self.assertIn("settings.auto_read_window_content", COMMON_EN)
        self.assertEqual(set(CONTEXT_HINTS_IT.keys()), set(CONTEXT_HINTS_EN.keys()))
        self.assertIn("Ctrl R", GLOBAL_HELP_SUMMARY_IT)
        self.assertIn("Ctrl R", GLOBAL_HELP_SUMMARY_EN)

        it_ctrl_r = sum(
            1
            for _k, _t, entries in GLOBAL_CATEGORIES_IT
            for keys, _d in entries
            if "Ctrl R" in keys
        ) + sum(
            1
            for _t, entries in CONTEXT_HINTS_IT.values()
            for keys, _d in entries
            if "Ctrl R" in keys
        )
        en_ctrl_r = sum(
            1
            for _k, _t, entries in GLOBAL_CATEGORIES_EN
            for keys, _d in entries
            if "Ctrl R" in keys
        ) + sum(
            1
            for _t, entries in CONTEXT_HINTS_EN.values()
            for keys, _d in entries
            if "Ctrl R" in keys
        )
        self.assertEqual(it_ctrl_r, en_ctrl_r)
        self.assertEqual(it_ctrl_r, 23)

        for rel in ("locales/help_it.py", "locales/help_en.py"):
            lines = (_ROOT / "addon" / "appModules" / "stellaris_core" / rel).read_text(encoding="utf-8").splitlines()
            self.assertLess(len(lines), 800, rel)

    def test_stellaris_py_ctrl_r_binding_unique_and_budget(self) -> None:
        st_path = _ROOT / "addon" / "appModules" / "stellaris.py"
        src = st_path.read_text(encoding="utf-8")
        self.assertLessEqual(len(src.splitlines()), 250)
        tree = ast.parse(src)
        ctrl_r_handlers: list[str] = []
        summary_gestures: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                for dec in node.decorator_list:
                    if isinstance(dec, ast.Call) and getattr(dec.func, "id", "") == "script":
                        gestures: list[str] = []
                        for kw in dec.keywords:
                            if kw.arg == "gesture" and isinstance(kw.value, ast.Constant):
                                gestures.append(str(kw.value.value))
                            elif kw.arg == "gestures" and isinstance(kw.value, ast.List):
                                for elt in kw.value.elts:
                                    if isinstance(elt, ast.Constant):
                                        gestures.append(str(elt.value))
                        if "kb:control+r" in gestures:
                            ctrl_r_handlers.append(node.name)
                        if node.name == "script_readSummary":
                            summary_gestures.extend(gestures)
        self.assertEqual(ctrl_r_handlers, ["script_readSummary"])
        self.assertIn("kb:numpadDivide", summary_gestures)
        self.assertIn("kb:control+r", summary_gestures)


if __name__ == "__main__":
    unittest.main()
