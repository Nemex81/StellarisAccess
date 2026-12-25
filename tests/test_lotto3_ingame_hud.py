"""Unit tests for Lotto 3 (v0.3.0): In-Game HUD, CDropDownBox, DC1 color tags, and pause_menu resume."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_APP_MODULES = _REPO_ROOT / "addon" / "appModules"
if str(_APP_MODULES) not in sys.path:
    sys.path.insert(0, str(_APP_MODULES))

from fake_oldgui_memory import OldGuiWorldBuilder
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
from stellaris_core.views import (
    VirtualItemKind,
    build_ingame_hud_view,
    build_virtual_view,
    format_alerts_summary,
    format_resources_summary,
    format_time_summary,
)
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider


class _Clock:
    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        self.t += 0.05
        return self.t


class _RecSink:
    def __init__(self) -> None:
        self.messages: list[str] = []

    def speak(self, text: str, interrupt: bool = True) -> None:
        self.messages.append(text)

    def cancel(self) -> None:
        pass

    def tone(self, hz: float, duration_ms: int, volume: int = 28) -> None:
        pass


class _RecExec:
    def __init__(self, on_click=None) -> None:
        self.clicks: list[tuple[int, int]] = []
        self._on_click = on_click

    def click_client(self, x: int, y: int, *, repeat: int = 1) -> tuple[bool, str]:
        self.clicks.append((x, y))
        if self._on_click:
            self._on_click(x, y)
        return (True, "ok")

    def send_escape(self) -> tuple[bool, str]:
        return (True, "ok")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        return (True, "ok")


def _make_hud_snapshot(
    date: str = "2200.01.01",
    speed: str = "In Pausa",
    energy: str = "200 +79",
    extra_msgs: tuple[str, ...] = (),
    pause_visible: bool = False,
) -> ProbeSnapshot:
    widgets = [
        RawWidgetNode(1, "time", WidgetKind.TEXT, date, True, True, True, None, False, False, 1, None, "maingui/time_window/time"),
        RawWidgetNode(2, "time_description", WidgetKind.TEXT, speed, True, True, True, None, False, False, 1, None, "maingui/time_window/time_description"),
        RawWidgetNode(3, "start_stop_icons", WidgetKind.BUTTON, "", True, True, False, None, False, False, 2, GuiRect(1080, 6, 32, 24, ScreenPoint(1096, 18)), "maingui/time_window/start_stop_icons"),
        RawWidgetNode(4, "increase_speed", WidgetKind.BUTTON, "", True, True, False, None, False, False, 2, GuiRect(1230, 6, 24, 22, ScreenPoint(1242, 17)), "maingui/time_window/increase_speed"),
        RawWidgetNode(5, "decrease_speed", WidgetKind.BUTTON, "", True, True, False, None, False, False, 2, GuiRect(1256, 6, 24, 22, ScreenPoint(1268, 17)), "maingui/time_window/decrease_speed"),
        RawWidgetNode(6, "amount", WidgetKind.TEXT, energy, True, True, True, None, False, False, 1, None, "maingui/topbar_static/tb_energy_group/amount"),
        RawWidgetNode(7, "amount", WidgetKind.TEXT, "+41", True, True, True, None, False, False, 1, None, "maingui/topbar_static/tb_research_group/amount"),
        RawWidgetNode(8, "alert_0", WidgetKind.BUTTON, "Avviso attivo 1", True, True, False, None, False, False, 5, GuiRect(318, 31, 55, 80, ScreenPoint(346, 71)), "maingui/alerts/alert_0"),
    ]
    for idx, msg in enumerate(extra_msgs):
        widgets.append(
            RawWidgetNode(100 + idx, f"message_{idx}", WidgetKind.BUTTON, msg, True, True, False, None, False, False, 6, GuiRect(492, 56, 43, 43, ScreenPoint(514, 78)), f"maingui/messages/message_{idx}")
        )
    main_win = WindowSnapshot("maingui", "interface/main.gui", 10, "maingui", True, True, not pause_visible, 10, tuple(widgets))
    wins = [main_win]
    active_name = "maingui"
    if pause_visible:
        pm_win = WindowSnapshot(
            "pause_menu", "interface/mainmenu_view.gui", 20, "pause_menu", True, True, True, 20,
            (
                RawWidgetNode(201, "resign", WidgetKind.BUTTON, "Torna al Menu", True, True, False, None, False, False, 20, GuiRect(540, 270, 208, 54, ScreenPoint(644, 297)), "pause_menu/resign"),
                RawWidgetNode(202, "resume", WidgetKind.BUTTON, "Riprendi", True, True, False, None, False, False, 20, GuiRect(540, 540, 208, 54, ScreenPoint(644, 567)), "pause_menu/resume"),
            ),
        )
        wins.append(pm_win)
        active_name = "pause_menu"
    return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 16796, "4.6.2", active_name, 0, None, tuple(wins), 1.0)


def _snapshot_from_json(path: Path) -> ProbeSnapshot:
    data = json.loads(path.read_text(encoding="utf-8"))
    vp_raw = data.get("viewport")
    vp = ViewportInfo(**vp_raw) if vp_raw else None
    wins: list[WindowSnapshot] = []
    for wr in data.get("windows", []):
        widgets: list[RawWidgetNode] = []
        for it in wr.get("widgets", []):
            r = it.get("rect")
            rect = None
            if r:
                cc = r.get("client_center")
                rect = GuiRect(r["x"], r["y"], r["width"], r["height"], ScreenPoint(cc["x"], cc["y"]) if cc else None)
            widgets.append(
                RawWidgetNode(
                    int(it["address"], 16), it["name"], WidgetKind(it["kind"]), it["text"],
                    it["visible"], it["enabled"], it["transparent"], it["checked"],
                    it["focused"], it["covered"], it["z_index"], rect, it["container_path"],
                    it.get("paired_text_name"),
                )
            )
        wins.append(
            WindowSnapshot(
                wr["name"], wr["template_name"], int(wr["address"], 16), wr["source"],
                wr["visible"], wr["enabled"], wr["active"], wr["z_index"], tuple(widgets),
            )
        )
    return ProbeSnapshot(
        ProviderStatus(data["status"]), data["reason"], data["timestamp"],
        data["process_id"], data["build_version"], data["active_window_name"],
        int(data["focused_widget_addr"], 16), vp, tuple(wins), data["read_duration_ms"], data["stats"],
    )


class TestLotto3IngameHud(unittest.TestCase):
    def test_text_cleaner_strips_dc1_color_tags(self) -> None:
        self.assertEqual(clean_stellaris_text("\x11W200 +79\x11!"), "200 +79")
        self.assertEqual(clean_stellaris_text("\x11G+41\x11!"), "+41")
        self.assertEqual(clean_stellaris_text("\x11#FF00AAabc\x11!"), "abc")

    def test_dropdown_header_window_decoded_from_memory(self) -> None:
        wb = OldGuiWorldBuilder()
        main = wb.make_container("maingui", visible=True)
        topbar = wb.make_container("topbar_static", visible=True)
        dd = wb.mem.alloc(0x320)
        wb._init_gui_obj(dd, wb.vts["CButton"], visible=True, enabled=True)
        hdr = wb.make_container("header_win", visible=True)
        amt = wb.make_instant_text("\x11W+41\x11!", transparent=True, visible=True)
        wb.set_collection(hdr, "instantTextBoxType", [("amount", amt)])
        wb.mem.write_u64(dd + 0x2F8, hdr)
        wb.set_collection(topbar, "dropDownBoxType", [("tb_research_group", dd)])
        wb.set_collection(main, "containerWindowType", [("topbar_static", topbar)])
        wb.schema["ingame"]["main_view_offset"] = "0xB58"
        ig = wb.mem.alloc(0xD00)
        view_obj = wb.mem.alloc(0x100)
        wb.mem.write_u64(view_obj + 0x78, main)
        wb.mem.write_u64(ig + 0xB58, view_obj)
        wb.mem.write_u64(wb.base + int(wb.schema["globals_rva"]["g_pIngameIdler"], 0), ig)

        snap = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=_Clock(), skip_hidden_subtrees=True).read_snapshot()
        self.assertEqual(snap.active_window_name, "maingui")
        view = build_virtual_view(snap)
        self.assertIsNotNone(view)
        assert view is not None
        res_item = next(i for i in view.items if i.item_id == "hud:res:tb_research_group")
        self.assertEqual(res_item.label, "Ricerca")
        self.assertEqual(res_item.value, "+41")

    def test_hud_shortcuts_speed_announcements_and_no_daily_spam(self) -> None:
        state = {"snap": _make_hud_snapshot(date="2200.01.01", speed="In Pausa", energy="200 +79")}

        class _Prov:
            def read_snapshot(self) -> ProbeSnapshot:
                return state["snap"]

        sink = _RecSink()
        ctrl = AccessibilityController(_Prov(), _RecExec(), SpeechPipeline(sink, clock=_Clock(), dedup_window_sec=0.0), clock=_Clock())
        ctrl.poll_once()
        self.assertTrue(ctrl.should_passthrough_space())
        self.assertEqual(len(sink.messages), 1)

        # Daily date tick with same speed -> NO spam!
        state["snap"] = _make_hud_snapshot(date="2200.01.02", speed="In Pausa", energy="205 +79")
        ctrl.poll_once()
        self.assertEqual(len(sink.messages), 1)

        # Speed change -> announced once!
        state["snap"] = _make_hud_snapshot(date="2200.01.03", speed="Velocissima", energy="210 +79")
        ctrl.poll_once()
        self.assertEqual(sink.messages[-1], "Velocissima")

        # New notification icon -> announced once!
        state["snap"] = _make_hud_snapshot(date="2200.01.04", speed="Velocissima", energy="210 +79", extra_msgs=("game_start.74.title",))
        ctrl.poll_once()
        self.assertIn("game_start.74.title", sink.messages[-1])

        ctrl.read_hud_time()
        self.assertIn("2200.01.04, Velocissima", sink.messages[-1])
        ctrl.read_hud_resources()
        self.assertIn("Crediti Energetici: 210 +79", sink.messages[-1])
        ctrl.read_hud_alerts()
        self.assertIn("Avvisi attivi: 1. Notifiche: 1.", sink.messages[-1])

    def test_go_back_on_pause_menu_clicks_resume_not_resign(self) -> None:
        state = {"paused_menu": True}

        class _Prov:
            def read_snapshot(self) -> ProbeSnapshot:
                return _make_hud_snapshot(pause_visible=state["paused_menu"])

        ex = _RecExec(on_click=lambda x, y: state.update(paused_menu=False) if (x, y) == (644, 567) else None)
        ctrl = AccessibilityController(_Prov(), ex, SpeechPipeline(_RecSink(), clock=_Clock()), clock=_Clock())
        ctrl.poll_once()
        self.assertEqual(ctrl.navigation.current_view.view_id, "pause_menu")
        self.assertFalse(ctrl.should_passthrough_space())
        self.assertTrue(ctrl.go_back())
        self.assertEqual(ex.clicks, [(644, 567)])
        self.assertEqual(ctrl.navigation.current_view.view_id, "maingui")

    def test_out_of_game_hud_shortcuts_are_fail_operational(self) -> None:
        sink = _RecSink()
        class _Prov:
            def read_snapshot(self) -> ProbeSnapshot:
                return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1, "4.6.2", "frontendgui", 0, None, (), 1.0)
        ctrl = AccessibilityController(_Prov(), _RecExec(), SpeechPipeline(sink, clock=_Clock()), clock=_Clock())
        ctrl.read_hud_time()
        self.assertIn("Non sei nell'HUD", sink.messages[-1])
        ctrl.read_hud_resources()
        self.assertIn("Non sei nell'HUD", sink.messages[-1])
        ctrl.read_hud_alerts()
        self.assertIn("Non sei nell'HUD", sink.messages[-1])

    def test_real_captured_lotto3_snapshot_if_present(self) -> None:
        fpath = _REPO_ROOT / "snapshots" / "lotto3_ingame_hud_it.json"
        if not fpath.is_file():
            self.skipTest("No captured lotto3_ingame_hud_it.json snapshot present")
        snap = _snapshot_from_json(fpath)
        view = build_ingame_hud_view(snap)
        self.assertEqual(view.view_id, "maingui")
        self.assertIn("Tempo", view.sections)
        self.assertIn("Risorse", view.sections)
        res = format_resources_summary(view)
        self.assertIn("Crediti Energetici:", res)
        self.assertIn("Ricerca:", res)
        self.assertNotIn("\x11", res)
        self.assertNotIn("!", res)
        self.assertIn("Tempo:", format_time_summary(view))
        self.assertIn("Avvisi attivi:", format_alerts_summary(view))


if __name__ == "__main__":
    unittest.main()
