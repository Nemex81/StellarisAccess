"""Lotto 7 (v0.6.0) tests: CGridBox, Planet View, Empire Budget, Market & Monthly Trades."""

from __future__ import annotations

import ast
import json
from pathlib import Path
import struct
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
APP_MODULES = REPO_ROOT / "addon" / "appModules"
if str(APP_MODULES) not in sys.path:
    sys.path.insert(0, str(APP_MODULES))

from stellaris_core.controller import AccessibilityController, VK_X
from stellaris_core.help_catalog import format_global_help_text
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
from stellaris_core.version import ADDON_VERSION
from stellaris_core.views.event_view import build_event_view
from stellaris_core.views.ingame_hud_view import format_empire_budget_summary
from stellaris_core.views.market_view import (
    build_market_view,
    build_monthly_trade_view,
    format_market_summary,
    format_monthly_trade_summary,
)
from stellaris_core.views.models import VirtualItem, VirtualItemKind, VirtualView
from stellaris_core.views.planet_view import build_planet_view, format_planet_summary
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider


def _load_snapshot(path: Path) -> ProbeSnapshot:
    data = json.loads(path.read_text(encoding="utf-8"))
    vp_raw = data.get("viewport")
    vp = ViewportInfo(**vp_raw) if isinstance(vp_raw, dict) else None
    wins: list[WindowSnapshot] = []
    for w in data["windows"]:
        widgets: list[RawWidgetNode] = []
        for nd in w["widgets"]:
            rect_raw = nd.get("rect")
            rect = None
            if isinstance(rect_raw, dict):
                cp_raw = rect_raw.get("client_center")
                cp = ScreenPoint(**cp_raw) if isinstance(cp_raw, dict) else None
                rect = GuiRect(
                    x=float(rect_raw["x"]),
                    y=float(rect_raw["y"]),
                    width=float(rect_raw["width"]),
                    height=float(rect_raw["height"]),
                    client_center=cp,
                )
            widgets.append(
                RawWidgetNode(
                    address=int(nd["address"]),
                    name=str(nd["name"]),
                    kind=WidgetKind(nd["kind"]),
                    text=str(nd["text"]),
                    visible=bool(nd["visible"]),
                    enabled=bool(nd["enabled"]),
                    transparent=bool(nd["transparent"]),
                    checked=nd.get("checked"),
                    focused=bool(nd["focused"]),
                    covered=bool(nd["covered"]),
                    z_index=int(nd["z_index"]),
                    rect=rect,
                    container_path=str(nd["container_path"]),
                    paired_text_name=nd.get("paired_text_name"),
                )
            )
        wins.append(
            WindowSnapshot(
                name=str(w["name"]),
                template_name=str(w["template_name"]),
                address=int(w["address"]),
                source=str(w["source"]),
                visible=bool(w["visible"]),
                enabled=bool(w["enabled"]),
                active=bool(w["active"]),
                z_index=int(w["z_index"]),
                widgets=tuple(widgets),
            )
        )
    return ProbeSnapshot(
        status=ProviderStatus(data["status"]),
        reason=str(data["reason"]),
        timestamp=float(data["timestamp"]),
        process_id=int(data["process_id"]),
        build_version=str(data["build_version"]),
        active_window_name=str(data["active_window_name"]),
        focused_widget_addr=int(data["focused_widget_addr"]),
        viewport=vp,
        windows=tuple(wins),
        read_duration_ms=float(data["read_duration_ms"]),
        stats=dict(data.get("stats", {})),
    )


class _RecordingSink:
    def __init__(self) -> None:
        self.spoken: list[str] = []

    def speak(self, text: str, *, interrupt: bool = False) -> None:
        self.spoken.append(text)

    def beep(self, hz: float, duration_ms: int, volume: int = 30) -> None:
        pass

    def tone(self, hz: float, duration_ms: int, volume: int = 30) -> None:
        pass

    def cancel(self) -> None:
        pass


class _Provider:
    def __init__(self, snap: ProbeSnapshot) -> None:
        self.snap = snap

    def read_snapshot(self) -> ProbeSnapshot:
        return self.snap


class _Executor:
    def __init__(self) -> None:
        self.clicks: list[tuple[int, int]] = []
        self.hovers: list[tuple[int, int, int, int]] = []
        self.keys: list[int] = []
        self.escapes: int = 0

    def click_client(self, x: int, y: int, **kwargs) -> tuple[bool, str]:
        self.clicks.append((x, y))
        return (True, "ok")

    def hover_and_click_client(self, hx: int, hy: int, cx: int, cy: int, **kwargs) -> tuple[bool, str]:
        self.hovers.append((hx, hy, cx, cy))
        return (True, "ok")

    def send_escape(self) -> tuple[bool, str]:
        self.escapes += 1
        return (True, "ok")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        self.keys.append(vk)
        return (True, "ok")


class _MemReader:
    def __init__(self) -> None:
        self.mem: dict[int, bytes] = {}

    def put_u64(self, addr: int, val: int) -> None:
        self.mem[addr] = struct.pack("<Q", val)

    def put_i32(self, addr: int, val: int) -> None:
        self.mem[addr] = struct.pack("<i", val)

    def read_bytes(self, addr: int, size: int) -> bytes | None:
        out = bytearray()
        for off in range(size):
            # Find chunk covering addr + off
            found = None
            for base, blob in self.mem.items():
                if base <= addr + off < base + len(blob):
                    found = blob[addr + off - base]
                    break
            if found is None:
                return None
            out.append(found)
        return bytes(out)


class TestLotto7PlanetMarketAndBudget(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.pv_snap = _load_snapshot(REPO_ROOT / "snapshots" / "lotto7_planet_summary_it.json")
        cls.pv_dec_snap = _load_snapshot(REPO_ROOT / "snapshots" / "lotto7_planet_decisions_it.json")
        cls.mkt_snap = _load_snapshot(REPO_ROOT / "snapshots" / "lotto7_market_view_it.json")
        cls.mt_snap = _load_snapshot(REPO_ROOT / "snapshots" / "lotto7_monthly_trade_it.json")

    def test_gridbox_traversal_handles_valid_entries_and_guards_duplicates(self) -> None:
        reader = _MemReader()
        provider = OldGuiMemoryProvider(reader=reader, include_raw=False, skip_hidden_subtrees=True)
        grid_ptr = 0x200000
        arr_data = 0x210000
        entry_a = 0x220000
        cw_a = 0x230000
        # CArray at grid_ptr + 0x270: vtbl(+0), data(+8), cap(+16), cnt(+20)
        reader.put_u64(grid_ptr + 0x270 + 0x00, 0)
        reader.put_u64(grid_ptr + 0x270 + 0x08, arr_data)
        reader.put_i32(grid_ptr + 0x270 + 0x10, 4)
        reader.put_i32(grid_ptr + 0x270 + 0x14, 3)
        reader.put_u64(arr_data + 0x00, entry_a)
        reader.put_u64(arr_data + 0x08, entry_a)  # duplicate guard
        reader.put_u64(arr_data + 0x10, 0)        # null pointer guard
        reader.put_u64(entry_a + 0x08, cw_a)

        traversed: list[tuple[int, str]] = []
        provider._is_valid_container = lambda ptr, g, m: ptr == cw_a  # type: ignore[method-assign]
        provider._emit_grid_tile_node = lambda **kw: None  # type: ignore[method-assign]
        provider._traverse_container = lambda **kw: traversed.append((kw["win_ptr"], kw["container_path"]))  # type: ignore[method-assign]

        provider._traverse_gridbox_entries(
            grid_ptr=grid_ptr, grid_path="market_view/resources_grid",
            gui_ptr=0x100000, module_base=0x140000000, viewport=None,
            ancestor_visible=True, focused_addr=0, zmap={}, visited=set(),
            depth=0, out_widgets=[], raw_nodes=None,
        )
        self.assertEqual(traversed, [(cw_a, "market_view/resources_grid/row_0")])

    def test_real_planet_summary_snapshot_tabs_and_escape(self) -> None:
        view = build_planet_view(self.pv_snap)
        self.assertEqual(view.view_id, "planet_view")
        self.assertEqual(view.title, "Pianeta Terra")
        self.assertIn("Schede Pianeta", view.sections)
        self.assertIn("Stato Pianeta", view.sections)
        self.assertIn("Distretti ed Edifici", view.sections)
        self.assertIn("Azioni Pianeta", view.sections)

        prod = next(i for i in view.items if i.item_id == "planet:stat:production")
        self.assertNotIn("energy|1", prod.value)
        self.assertIn("Crediti Energetici:", prod.value)
        self.assertIn("Fisica:", prod.value)

        dist_btns = [i for i in view.items if i.item_id.startswith("planet:build_district:")]
        self.assertGreaterEqual(len(dist_btns), 4)

        summary = format_planet_summary(view)
        self.assertIn("Pianeta Terra", summary)
        self.assertIn("Stabilità 84%", summary)

        # Tab hotkey dispatch works at 1280x720 (bypassing y=759 overflow)
        sink = _RecordingSink()
        ex = _Executor()
        ctrl = AccessibilityController(_Provider(self.pv_snap), ex, SpeechPipeline(sink=sink))
        ctrl.poll_once()
        # Move to planet:tab:management
        for _ in range(len(view.items)):
            cur = ctrl.navigation.current_item()
            if cur and cur.item_id == "planet:tab:management":
                break
            ctrl.navigate_next()
        self.assertEqual(ctrl.navigation.current_item().item_id, "planet:tab:management")
        ctrl.activate_current()
        self.assertIn(VK_X, ex.keys)

        # Escape closes planet:action:close
        self.assertTrue(ctrl.go_back())
        self.assertEqual(ex.escapes, 0)
        close_item = next(i for i in view.items if i.item_id == "planet:action:close")
        self.assertEqual(ex.clicks[-1], (close_item.target_point.x, close_item.target_point.y))

    def test_real_planet_decisions_sidebar_and_smart_escape(self) -> None:
        view = build_planet_view(self.pv_dec_snap)
        self.assertEqual(view.title, "Decisioni")
        decisions = [i for i in view.items if i.item_id.startswith("planet:decision:")]
        self.assertGreaterEqual(len(decisions), 3)
        self.assertFalse(any("job_bureaucrat" in i.label for i in decisions))
        # Disabled decisions keep Zero Focus Drop and still have fallback text-center coordinates
        dis = [i for i in decisions if not i.enabled]
        self.assertGreaterEqual(len(dis), 1)
        self.assertIsNotNone(dis[0].target_point)

        ex = _Executor()
        ctrl = AccessibilityController(_Provider(self.pv_dec_snap), ex, SpeechPipeline(sink=_RecordingSink()))
        ctrl.poll_once()
        self.assertTrue(ctrl.go_back())
        sb_close = next(i for i in view.items if i.item_id == "planet:sidebar:close")
        self.assertEqual(ex.clicks[-1], (sb_close.target_point.x, sb_close.target_point.y))

    def test_real_market_and_monthly_trade_snapshots(self) -> None:
        mview = build_market_view(self.mkt_snap)
        self.assertEqual(mview.view_id, "market_view")
        self.assertIn("Risorse", mview.sections)
        self.assertIn("Acquista", mview.sections)
        self.assertIn("Vendi", mview.sections)
        self.assertIn("Scambi Mensili Automatici", mview.sections)
        energy = next(i for i in mview.items if i.item_id == "market:res:energy")
        self.assertTrue(energy.checked)
        self.assertIn("Crediti Energetici", energy.label)
        msum = format_market_summary(mview)
        self.assertIn("Mercato Interno", msum)
        self.assertIn("Scambi mensili attivi: 0", msum)

        # Open market via collapsed sidebar hover_and_click_client
        ex = _Executor()
        ctrl = AccessibilityController(_Provider(self.pv_snap), ex, SpeechPipeline(sink=_RecordingSink()))
        ctrl.poll_once()
        ctrl.open_market_view()
        self.assertEqual(len(ex.hovers), 1)
        self.assertEqual(ex.hovers[0][3], 580)

        # Monthly trade dialog
        mt_view = build_monthly_trade_view(self.mt_snap)
        self.assertEqual(mt_view.view_id, "monthly_trade_view")
        self.assertEqual(mt_view.subtitle, "Minerali")
        min_item = next(i for i in mt_view.items if i.item_id == "monthly_trade:res:minerals")
        self.assertTrue(min_item.checked)
        amt = next(i for i in mt_view.items if i.item_id == "monthly_trade:amount")
        self.assertEqual(amt.kind, VirtualItemKind.SPIN_OPTION)
        self.assertEqual(amt.value, "10")
        self.assertTrue(amt.prev_enabled and amt.next_enabled)
        self.assertIn("Minerali", format_monthly_trade_summary(mt_view))

        # Escape cancels monthly trade dialog first, SPIN_OPTION adjusts amount
        ex2 = _Executor()
        ctrl2 = AccessibilityController(_Provider(self.mt_snap), ex2, SpeechPipeline(sink=_RecordingSink()))
        ctrl2.poll_once()
        for _ in range(len(mt_view.items)):
            if ctrl2.navigation.current_item() and ctrl2.navigation.current_item().item_id == "monthly_trade:amount":
                break
            ctrl2.navigate_next()
        ctrl2.adjust_next()
        self.assertEqual(ex2.clicks[-1], (amt.next_point.x, amt.next_point.y))
        self.assertTrue(ctrl2.go_back())
        cancel_btn = next(i for i in mt_view.items if i.item_id == "monthly_trade:cancel")
        self.assertEqual(ex2.clicks[-1], (cancel_btn.target_point.x, cancel_btn.target_point.y))

    def test_empire_budget_flags_deficits_and_groups_resources(self) -> None:
        hud = VirtualView(
            view_id="maingui",
            title="HUD Partita",
            subtitle="",
            sections=("Risorse",),
            items=(
                VirtualItem("hud:res:tb_energy_group", "Crediti Energetici", "200 -12", VirtualItemKind.TEXT, True, None, False, "Risorse", None),
                VirtualItem("hud:res:tb_mineral_group", "Minerali", "500 +25", VirtualItemKind.TEXT, True, None, False, "Risorse", None),
                VirtualItem("hud:res:tb_alloys_group", "Leghe", "300 +10", VirtualItemKind.TEXT, True, None, False, "Risorse", None),
                VirtualItem("hud:res:navy_group", "Capacità Navale", "15 / 50", VirtualItemKind.TEXT, True, None, False, "Risorse", None),
            ),
            escape_closes=False,
        )
        msg = format_empire_budget_summary(hud)
        self.assertIn("Attenzione deficit: Crediti Energetici: 200 -12.", msg)
        self.assertIn("Risorse base:", msg)
        self.assertIn("Risorse avanzate:", msg)
        self.assertIn("Capacità impero:", msg)

    def test_event_view_strips_live_inline_icon_prefixes(self) -> None:
        ev_win = WindowSnapshot(
            name="event_window", template_name="interface/eventwindow.gui", address=0x1111,
            source="event_window", visible=True, enabled=True, active=True, z_index=500,
            widgets=(
                RawWidgetNode(0x1112, "title", WidgetKind.TEXT, "Tutorial", True, True, False, None, False, False, 501, None, "event_window/title"),
                RawWidgetNode(0x1113, "description", WidgetKind.TEXT, "La colony Colonia mostra stability Stabilità, crime Criminalità e housing Abitazioni.", True, True, False, None, False, False, 502, None, "event_window/description"),
            ),
        )
        snap = ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1, "4.6.2", "event_window", 0, None, (ev_win,), 1.0, {})
        ev = build_event_view(snap, ev_win)
        desc = next(i.value for i in ev.items if i.item_id == "event:desc")
        self.assertNotIn("colony Colonia", desc)
        self.assertNotIn("stability Stabilità", desc)
        self.assertIn("Colonia mostra Stabilità, Criminalità e Abitazioni.", desc)

    def test_v060_governance_invariants(self) -> None:
        self.assertRegex(ADDON_VERSION, r"^\d+\.\d+\.\d+$")
        self.assertIn("Alt M", format_global_help_text())
        self.assertIn("Alt I", format_global_help_text())
        router = APP_MODULES / "stellaris.py"
        lines = router.read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(len(lines), 250, f"stellaris.py has {len(lines)} lines (>250)")

        forbidden = {"ctypes", "wx", "api", "gui", "NVDAObjects", "appModuleHandler", "scriptHandler", "win32api", "win32gui"}
        for py in (APP_MODULES / "stellaris_core").rglob("*.py"):
            tree = ast.parse(py.read_text(encoding="utf-8"), filename=str(py))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotIn(alias.name.split(".")[0], forbidden, str(py))
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotIn(node.module.split(".")[0], forbidden, str(py))

        for py in APP_MODULES.rglob("*.py"):
            self.assertNotIn("WriteProcessMemory", py.read_text(encoding="utf-8"), str(py))

        for rel in (
            "addon/appModules/stellaris.py",
            "addon/appModules/stellaris_core/controller.py",
            "addon/appModules/stellaris_core/help_catalog.py",
            "addon/appModules/stellaris_core/version.py",
            "addon/appModules/stellaris_core/views/builder.py",
            "addon/appModules/stellaris_core/views/event_view.py",
            "addon/appModules/stellaris_core/views/ingame_hud_view.py",
            "addon/appModules/stellaris_core/views/planet_view.py",
            "addon/appModules/stellaris_core/views/market_view.py",
            "addon/appModules/stellaris_platform/action_executor.py",
            "addon/appModules/stellaris_platform/oldgui_reader.py",
            "addon/appModules/stellaris_platform/oldgui_schema.json",
            "addon/manifest.ini",
            "addon/doc/it/readme.html",
            "addon/doc/en/readme.html",
            "tests/test_lotto7_planet_market_and_budget.py",
        ):
            raw = (REPO_ROOT / rel).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM found in {rel}")
            self.assertNotIn(b"\n", raw.replace(b"\r\n", b""), f"Bare LF found in {rel}")


if __name__ == "__main__":
    unittest.main()
