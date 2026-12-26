"""Lotto 9 (v0.8.0) tests: Starbase/Shipyard, Fleet Manager, Expansion, Colonize, Combat."""

from __future__ import annotations

import ast
from pathlib import Path
import struct
import sys
import unittest

_REPO_ROOT = Path(__file__).resolve().parents[1]
_APPMODULES = _REPO_ROOT / "addon" / "appModules"
if str(_APPMODULES) not in sys.path:
    sys.path.insert(0, str(_APPMODULES))

from stellaris_core.controller import AccessibilityController
from stellaris_core.galaxy_atlas import (
    FleetStatusSnapshot,
    GalaxyStatus,
    PlayerFleetEntry,
    format_fleet_combat_status,
)
from stellaris_core.help_catalog import (
    build_context_help_view,
    build_global_help_view,
    format_global_help_text,
)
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
from stellaris_core.views.builder import build_virtual_view
from stellaris_core.views.combat_view import format_combat_summary
from stellaris_core.views.expansion_planner_view import (
    format_colonize_summary,
    format_expansion_planner_summary,
)
from stellaris_core.views.fleet_manager_view import format_fleet_manager_summary
from stellaris_core.views.models import VirtualItemKind
from stellaris_core.views.starbase_view import format_starbase_summary
from stellaris_platform.galaxy_reader import GalaxyMemoryProvider
from stellaris_platform.localisation_loader import StellarisLocalisationResolver
from stellaris_platform.oldgui_structures import load_oldgui_schema, parse_int


def _w(
    name: str,
    kind: WidgetKind,
    text: str = "",
    *,
    path: str = "",
    addr: int = 0x1000,
    x: int = 100,
    y: int = 100,
    enabled: bool = True,
    checked: bool | None = None,
    visible: bool = True,
) -> RawWidgetNode:
    return RawWidgetNode(
        address=addr,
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
        rect=GuiRect(x=float(x), y=float(y), width=80.0, height=24.0, client_center=ScreenPoint(x, y)),
        container_path=path or f"win/{name}",
    )


def _snap(win: WindowSnapshot, extra: tuple[WindowSnapshot, ...] = ()) -> ProbeSnapshot:
    return ProbeSnapshot(
        status=ProviderStatus.READY,
        reason="",
        timestamp=1.0,
        process_id=1234,
        build_version="4.6.2",
        active_window_name=win.name,
        focused_widget_addr=0,
        viewport=ViewportInfo(1280, 720, 1.0, 1.0, 1280, 720, 0, 0),
        windows=(win,) + extra,
        read_duration_ms=1.0,
        stats={"windows_count": 1 + len(extra), "widgets_total": len(win.widgets)},
    )


class _Sink:
    def __init__(self) -> None:
        self.spoken: list[str] = []

    def speak(self, text: str, interrupt: bool = True) -> None:
        self.spoken.append(text)

    def stop(self) -> None:
        pass

    def tone(self, hz: float, ms: int, volume: int = 28) -> None:
        pass


class _Exec:
    def __init__(self) -> None:
        self.clicks: list[tuple[int, int]] = []
        self.hover_clicks: list[tuple[int, int, int, int]] = []
        self.keys: list[int] = []
        self.escapes = 0

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        self.clicks.append((x, y))
        return (True, "ok")

    def hover_and_click_client(self, hx: int, hy: int, cx: int, cy: int) -> tuple[bool, str]:
        self.hover_clicks.append((hx, hy, cx, cy))
        return (True, "ok")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        self.keys.append(vk)
        return (True, "ok")

    def send_escape(self) -> tuple[bool, str]:
        self.escapes += 1
        return (True, "ok")


class _FakeProvider:
    def __init__(self, snap: ProbeSnapshot) -> None:
        self.snap = snap

    def read_snapshot(self) -> ProbeSnapshot:
        return self.snap


class _FakeFleetMonitor:
    def __init__(self, fsnap: FleetStatusSnapshot) -> None:
        self.fsnap = fsnap

    def read_player_fleets_status(self) -> FleetStatusSnapshot:
        return self.fsnap


class _SparseMem:
    def __init__(self, base: int = 0x140000000) -> None:
        self.base = base
        self.mem: dict[int, bytearray] = {}
        self.next_addr = 0x200000000

    def alloc(self, size: int) -> int:
        addr = self.next_addr
        self.next_addr += max(0x100, (size + 0xF) & ~0xF)
        self.mem[addr] = bytearray(size)
        return addr

    def write(self, addr: int, data: bytes) -> None:
        for base, buf in self.mem.items():
            if base <= addr and addr + len(data) <= base + len(buf):
                buf[addr - base : addr - base + len(data)] = data
                return
        raise AssertionError(f"out of bounds {hex(addr)}")

    def write_u32(self, a: int, v: int) -> None:
        self.write(a, struct.pack("<I", v & 0xFFFFFFFF))

    def write_i32(self, a: int, v: int) -> None:
        self.write(a, struct.pack("<i", v))

    def write_u64(self, a: int, v: int) -> None:
        self.write(a, struct.pack("<Q", v & 0xFFFFFFFFFFFFFFFF))

    def write_std_str(self, a: int, text: str) -> None:
        raw = text.encode("utf-8")
        if len(raw) <= 15:
            self.write(a, raw + b"\x00" * (16 - len(raw)) + struct.pack("<QQ", len(raw), 15))
        else:
            hp = self.alloc(len(raw) + 1)
            self.write(hp, raw + b"\x00")
            self.write(a, struct.pack("<QQQQ", hp, 0, len(raw), len(raw)))

    def read_bytes(self, addr: int, size: int) -> bytes | None:
        for base, buf in self.mem.items():
            if base <= addr and addr + size <= base + len(buf):
                return bytes(buf[addr - base : addr - base + size])
        return None

    def get_module_base(self) -> int:
        return self.base

    def get_process_id(self) -> int:
        return 777

    def is_attached(self) -> bool:
        return True

    def close(self) -> None:
        pass


class TestLotto9ViewsAndActions(unittest.TestCase):
    def test_starbase_view_tabs_side_panel_and_smart_escape(self) -> None:
        win = WindowSnapshot(
            name="starbase_view",
            template_name="starbase_view",
            address=0x100,
            source="starbase_view",
            visible=True,
            enabled=True,
            active=True,
            z_index=20,
            widgets=(
                _w("name", WidgetKind.TEXT, "Stazione Sole", path="starbase_view/name"),
                _w("current_class_name", WidgetKind.TEXT, "Porto Stellare", path="starbase_view/current_class_name"),
                _w("module_capacity", WidgetKind.TEXT, "2/4", path="starbase_view/module_capacity"),
                _w("starbase_tab", WidgetKind.BUTTON, "Base", path="starbase_view/tabs/starbase_tab"),
                _w("shipyard_tab_active", WidgetKind.BUTTON, "Cantiere", path="starbase_view/tabs/shipyard_tab_active"),
                _w("name", WidgetKind.TEXT, "Corvetta", path="starbase_view/entries_list/0/name"),
                _w("cost", WidgetKind.TEXT, "100 Leghe", path="starbase_view/entries_list/0/cost"),
                _w("cancel_button", WidgetKind.BUTTON, "Annulla", path="starbase_view/build_queue_info/0/cancel_button", x=220, y=220),
                _w("title", WidgetKind.TEXT, "Corvetta Classe A", path="starbase_view/build_queue_info/0/title"),
                _w("name", WidgetKind.TEXT, "Cantiere Navale", path="starbase_view/starbase_side_view/0/name"),
                _w("close", WidgetKind.BUTTON, "Chiudi", path="starbase_view/starbase_side_view/close", x=550, y=50),
                _w("upgrade", WidgetKind.BUTTON, "Potenzia", path="starbase_view/upgrade", x=300, y=80),
                _w("close", WidgetKind.BUTTON, "Chiudi", path="starbase_view/close", x=480, y=40),
            ),
        )
        view = build_virtual_view(_snap(win))
        assert view is not None
        self.assertEqual(view.view_id, "starbase_view")
        self.assertIn("Pannello Costruzione Laterale", view.sections)
        self.assertIn("Stazione Sole", format_starbase_summary(view))

        sink = _Sink()
        ex = _Exec()
        ctrl = AccessibilityController(provider=_FakeProvider(_snap(win)), executor=ex, speech=SpeechPipeline(sink=sink))
        ctrl.poll_once()
        # Smart Escape closes side panel first (x=550, y=50), NOT main starbase close!
        self.assertTrue(ctrl.go_back())
        self.assertEqual(ex.clicks[-1], (550, 50))
        # Tab activation uses native VK_V (0x56) for shipyard_tab
        while ctrl.navigation.current_item() and ctrl.navigation.current_item().item_id != "starbase:tab:shipyard":
            ctrl.navigate_next()
        ctrl.activate_current()
        self.assertEqual(ex.keys[-1], 0x56)

    def test_fleet_manager_spin_options_sidebar_open_and_escape(self) -> None:
        maingui = WindowSnapshot(
            name="maingui",
            template_name="maingui",
            address=0x10,
            source="maingui",
            visible=True,
            enabled=True,
            active=True,
            z_index=1,
            widgets=(
                _w("fleet_manager_button", WidgetKind.BUTTON, "Gestione Navale", path="maingui/sidebar/fleet_manager_button", x=-96, y=420, visible=False),
                _w("expansion_planner_button", WidgetKind.BUTTON, "Planner Espansione", path="maingui/sidebar/expansion_planner_button", x=-96, y=380, visible=False),
            ),
        )
        fm_win = WindowSnapshot(
            name="fleet_manager_view",
            template_name="fleet_manager_view",
            address=0x200,
            source="fleet_manager_view",
            visible=True,
            enabled=True,
            active=True,
            z_index=20,
            widgets=(
                _w("naval_capacity_text", WidgetKind.TEXT, "12/20", path="fleet_manager_view/naval_capacity_text"),
                _w("fleet_name", WidgetKind.TEXT, "1a Flotta", path="fleet_manager_view/fleet_orders/fleet_name"),
                _w("template_size", WidgetKind.TEXT, "3/20", path="fleet_manager_view/template_size"),
                _w("offensive_power", WidgetKind.TEXT, "245", path="fleet_manager_view/offensive_power"),
                _w("name", WidgetKind.TEXT, "Corvetta", path="fleet_manager_view/fleet_composition_grid/0/name"),
                _w("ship_count", WidgetKind.TEXT, "3/5", path="fleet_manager_view/fleet_composition_grid/0/ship_count"),
                _w("decrease_button", WidgetKind.BUTTON, "-", path="fleet_manager_view/fleet_composition_grid/0/decrease_button", x=180, y=300),
                _w("increase_button", WidgetKind.BUTTON, "+", path="fleet_manager_view/fleet_composition_grid/0/increase_button", x=240, y=300),
                _w("reinforce_all", WidgetKind.BUTTON, "Rinforza Tutte", path="fleet_manager_view/reinforce_all", x=100, y=400),
                _w("close", WidgetKind.BUTTON, "Chiudi", path="fleet_manager_view/close", x=900, y=40),
            ),
        )
        sink = _Sink()
        ex = _Exec()
        prov = _FakeProvider(_snap(maingui))
        ctrl = AccessibilityController(provider=prov, executor=ex, speech=SpeechPipeline(sink=sink))
        ctrl.poll_once()
        # Alt+V triggers sidebar hover-and-click at y=420
        ctrl.open_fleet_manager_view()
        self.assertEqual(ex.hover_clicks[-1], (10, 200, 124, 420))
        # Alt+P triggers sidebar hover-and-click at y=380
        ctrl.open_expansion_planner_view()
        self.assertEqual(ex.hover_clicks[-1], (10, 200, 124, 380))

        # Now load Fleet Manager and test SPIN_OPTION adjustment
        prov.snap = _snap(fm_win)
        ctrl.poll_once()
        self.assertIn("12/20", format_fleet_manager_summary(ctrl.navigation.current_view))
        while ctrl.navigation.current_item() and ctrl.navigation.current_item().item_id != "fm:comp:0":
            ctrl.navigate_next()
        cur = ctrl.navigation.current_item()
        assert cur is not None
        self.assertEqual(cur.kind, VirtualItemKind.SPIN_OPTION)
        ctrl.adjust_next()
        self.assertEqual(ex.clicks[-1], (240, 300))
        ctrl.adjust_prev()
        self.assertEqual(ex.clicks[-1], (180, 300))
        self.assertTrue(ctrl.go_back())
        self.assertEqual(ex.clicks[-1], (900, 40))

    def test_expansion_planner_and_colonize_dialog(self) -> None:
        exp_win = WindowSnapshot(
            name="expansion_planner_view",
            template_name="expansion_planner_view",
            address=0x300,
            source="expansion_planner_view",
            visible=True,
            enabled=True,
            active=True,
            z_index=20,
            widgets=(
                _w("checked", WidgetKind.CHECKBOX, "", path="expansion_planner_view/filter_is_surveyed/checked", checked=True),
                _w("planet_name", WidgetKind.TEXT, "Alfa Centauri III", path="expansion_planner_view/expansion_target_entry/0/planet_name"),
                _w("planet_class", WidgetKind.TEXT, "Pianeta Continentale", path="expansion_planner_view/expansion_target_entry/0/planet_class"),
                _w("habitability_amount", WidgetKind.TEXT, "80%", path="expansion_planner_view/expansion_target_entry/0/habitability_amount"),
                _w("planet_size_amount", WidgetKind.TEXT, "18", path="expansion_planner_view/expansion_target_entry/0/planet_size_amount"),
                _w("close", WidgetKind.BUTTON, "Chiudi", path="expansion_planner_view/close", x=850, y=60),
            ),
        )
        exp_view = build_virtual_view(_snap(exp_win))
        assert exp_view is not None
        self.assertIn("Alfa Centauri III", format_expansion_planner_summary(exp_view))

        col_win = WindowSnapshot(
            name="colonize_planet_view",
            template_name="colonize_planet_view",
            address=0x310,
            source="colonize_planet_view",
            visible=True,
            enabled=True,
            active=True,
            z_index=40,
            widgets=(
                _w("title", WidgetKind.TEXT, "Alfa Centauri III", path="colonize_planet_view/title"),
                _w("planet_class_name", WidgetKind.TEXT, "Continentale", path="colonize_planet_view/planet_class_name"),
                _w("planet_size_amount", WidgetKind.TEXT, "18", path="colonize_planet_view/planet_size_amount"),
                _w("species_name_text", WidgetKind.TEXT, "Umani", path="colonize_planet_view/expansion_source_list/0/species_name_text"),
                _w("habitability_percentage", WidgetKind.TEXT, "80%", path="colonize_planet_view/expansion_source_list/0/habitability_percentage"),
                _w("colonize_button", WidgetKind.BUTTON, "Colonizza", path="colonize_planet_view/colonize_button", x=400, y=600),
                _w("close", WidgetKind.BUTTON, "Annulla", path="colonize_planet_view/close", x=300, y=600),
            ),
        )
        col_view = build_virtual_view(_snap(col_win))
        assert col_view is not None
        self.assertIn("Alfa Centauri III", format_colonize_summary(col_view))
        self.assertTrue(any(i.item_id == "col:action:confirm" for i in col_view.items))

    def test_combat_views_and_proactive_ram_monitor(self) -> None:
        c_win = WindowSnapshot(
            name="combat_view",
            template_name="combat_view",
            address=0x400,
            source="combat_view",
            visible=True,
            enabled=True,
            active=True,
            z_index=25,
            widgets=(
                _w("name", WidgetKind.TEXT, "1a Flotta", path="combat_view/left/0/name"),
                _w("name", WidgetKind.TEXT, "Predoni", path="combat_view/right/0/name"),
                _w("stat_value", WidgetKind.TEXT, "1200", path="combat_view/left_stats/outgoing_damage_hitpoints/stat_value"),
                _w("emergency_ftl", WidgetKind.BUTTON, "Ritirata FTL", path="combat_view/emergency_ftl", x=100, y=500),
                _w("close", WidgetKind.BUTTON, "Chiudi", path="combat_view/close", x=700, y=40),
            ),
        )
        cv = build_virtual_view(_snap(c_win))
        assert cv is not None
        self.assertIn("1a Flotta", format_combat_summary(cv))
        self.assertTrue(any(i.item_id == "combat:action:retreat" for i in cv.items))

        cs_win = WindowSnapshot(
            name="combat_stats_view",
            template_name="combat_stats_view",
            address=0x410,
            source="combat_stats_view",
            visible=True,
            enabled=True,
            active=True,
            z_index=35,
            widgets=(
                _w("title", WidgetKind.TEXT, "Vittoria", path="combat_stats_view/title"),
                _w("combat_location", WidgetKind.TEXT, "Ksora", path="combat_stats_view/combat_location"),
                _w("ship_count_lost", WidgetKind.TEXT, "1", path="combat_stats_view/0/ship_count_lost"),
                _w("close", WidgetKind.BUTTON, "Chiudi", path="combat_stats_view/close", x=600, y=50),
            ),
        )
        csv = build_virtual_view(_snap(cs_win))
        assert csv is not None
        self.assertIn("Ksora", format_combat_summary(csv))

        # Synthetic CFleet pool test: ONLY player fleets returned, zero enemy leak!
        schema = load_oldgui_schema()
        mem = _SparseMem()
        pe = schema["pe"]
        hdr = bytearray(0x200)
        hdr[0:2] = b"MZ"
        struct.pack_into("<I", hdr, 0x3C, 0x80)
        hdr[0x80:0x84] = b"PE\x00\x00"
        struct.pack_into("<I", hdr, 0x88, parse_int(pe["time_date_stamp"]))
        struct.pack_into("<H", hdr, 0x94, 0xF0)
        struct.pack_into("<H", hdr, 0x98, 0x20B)
        struct.pack_into("<I", hdr, 0xA8, parse_int(pe["entry_point_rva"]))
        struct.pack_into("<I", hdr, 0xD0, parse_int(pe["size_of_image"]))
        mem.mem[mem.base] = hdr

        gs = mem.alloc(0x100)
        g_gs = mem.base + parse_int(schema["galaxy"]["globals_rva"]["g_pGameState"])
        mem.mem[g_gs] = bytearray(8)
        mem.write_u64(g_gs, gs)
        pl = mem.alloc(0x80)
        mem.write_u64(gs + 0x18, pl)
        mem.write_i32(gs + 0x24, 1)
        mem.write_u32(pl + 0x5C, 0)

        def _pool(rva: int, cap: int) -> int:
            pp = mem.alloc(0x40)
            sb = mem.alloc(cap * 0x10)
            mem.write_u64(pp + 0x18, sb)
            mem.write_u32(pp + 0x20, cap)
            ga = mem.base + rva
            mem.mem[ga] = bytearray(8)
            mem.write_u64(ga, pp)
            return sb

        go_sb = _pool(parse_int(schema["galaxy"]["globals_rva"]["galactic_object_pool"]), 8)
        fl_sb = _pool(parse_int(schema["galaxy"]["globals_rva"]["fleet_pool"]), 8)

        sys0 = mem.alloc(0x600)
        mem.write_u32(sys0 + 0x08, 2)
        mem.write_std_str(sys0 + 0x510, "NAME_Sol")
        mem.write_u64(go_sb + 8 + 2 * 0x10, sys0)

        f0 = mem.alloc(0x800)
        mem.write_u32(f0 + 0x30, 10)
        mem.write_std_str(f0 + 0x408, "1a Flotta")
        mem.write_u32(f0 + 0x448, 0)  # player
        mem.write_u32(f0 + 0x5A8, 2)
        mem.write_i32(f0 + 0x7B4, 1)  # IN COMBAT
        mem.write_u64(fl_sb + 8 + 0 * 0x10, f0)

        f_ai = mem.alloc(0x800)
        mem.write_u32(f_ai + 0x30, 11)
        mem.write_std_str(f_ai + 0x408, "SECRET_ENEMY_FLEET")
        mem.write_u32(f_ai + 0x448, 1)  # enemy AI!
        mem.write_u32(f_ai + 0x5A8, 2)
        mem.write_i32(f_ai + 0x7B4, 1)
        mem.write_u64(fl_sb + 8 + 1 * 0x10, f_ai)

        gprov = GalaxyMemoryProvider(
            reader=mem,
            schema=schema,
            localisation=StellarisLocalisationResolver(entries={"NAME_Sol": "Sole"}),
        )
        fsnap = gprov.read_player_fleets_status()
        self.assertEqual(fsnap.status, GalaxyStatus.READY)
        self.assertEqual(len(fsnap.fleets), 1)
        self.assertEqual(fsnap.fleets[0].name, "1a Flotta")
        self.assertEqual(fsnap.fleets[0].system_name, "Sole")
        self.assertTrue(fsnap.fleets[0].in_combat)
        self.assertNotIn("SECRET_ENEMY_FLEET", repr(fsnap))
        self.assertIn("Allarme: 1 combattimento attivo", format_fleet_combat_status(fsnap))

        # Proactive combat alert emits once across repeated polls
        hud = WindowSnapshot("maingui", "maingui", 1, "maingui", True, True, True, 1, ())
        sink = _Sink()
        ctrl = AccessibilityController(
            provider=_FakeProvider(_snap(hud)),
            executor=_Exec(),
            speech=SpeechPipeline(sink=sink),
            galaxy_provider=_FakeFleetMonitor(fsnap),
        )
        for _ in range(25):
            ctrl.poll_once()
        alerts = [m for m in sink.spoken if "Allarme combattimento" in m]
        self.assertEqual(len(alerts), 1)
        ctrl.read_combat_status()
        self.assertIn("1 combattimento attivo", sink.spoken[-1])

    def test_fleet_view_enhancements_and_help_catalog(self) -> None:
        fv_win = WindowSnapshot(
            "fleet_view",
            "fleet_view",
            0x500,
            "fleet_view",
            True,
            True,
            True,
            10,
            (
                _w("fleet_name", WidgetKind.TEXT, "UNS Asimov", path="fleet_view/top/fleet_name"),
                _w("size_limit", WidgetKind.TEXT, "3/20", path="fleet_view/size_limit"),
                _w("open_fleet_manager", WidgetKind.BUTTON, "Gestore", path="fleet_view/open_fleet_manager"),
                _w("investigate", WidgetKind.BUTTON, "Indaga", path="fleet_view/investigate"),
            ),
        )
        fv = build_virtual_view(_snap(fv_win))
        assert fv is not None
        ids = {i.item_id for i in fv.items}
        self.assertIn("fleet:size_limit", ids)
        self.assertIn("fleet:btn:open_fleet_manager", ids)
        self.assertIn("fleet:btn:investigate", ids)

        gdump = repr(build_global_help_view()) + format_global_help_text()
        self.assertIn("Alt V", gdump)
        self.assertIn("Alt P", gdump)
        self.assertIn("Alt C", gdump)
        for vid in (
            "starbase_view",
            "fleet_manager_view",
            "expansion_planner_view",
            "colonize_planet_view",
            "combat_view",
            "combat_stats_view",
        ):
            stub = build_virtual_view(_snap(WindowSnapshot(vid, vid, 9, vid, True, True, True, 5, ())))
            assert stub is not None
            ctx = build_context_help_view(stub)
            self.assertIn("Aiuto Contestuale", ctx.title)

    def test_governance_invariants(self) -> None:
        self.assertRegex(ADDON_VERSION, r"^\d+\.\d+\.\d+$")
        router = _REPO_ROOT / "addon" / "appModules" / "stellaris.py"
        lines = router.read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(len(lines), 250, f"stellaris.py has {len(lines)} lines")

        for py_name in ("starbase_view.py", "fleet_manager_view.py", "expansion_planner_view.py", "combat_view.py"):
            src = (_APPMODULES / "stellaris_core" / "views" / py_name).read_text(encoding="utf-8")
            tree = ast.parse(src)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for a in node.names:
                        self.assertNotIn(a.name.split(".")[0], {"ctypes", "stellaris_platform"})
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotIn(node.module.split(".")[0], {"ctypes", "stellaris_platform"})

        for rel in (
            "addon/appModules/stellaris.py",
            "addon/appModules/stellaris_core/controller.py",
            "addon/appModules/stellaris_core/galaxy_atlas.py",
            "addon/appModules/stellaris_core/help_catalog.py",
            "addon/appModules/stellaris_core/version.py",
            "addon/appModules/stellaris_core/views/builder.py",
            "addon/appModules/stellaris_core/views/combat_view.py",
            "addon/appModules/stellaris_core/views/expansion_planner_view.py",
            "addon/appModules/stellaris_core/views/fleet_manager_view.py",
            "addon/appModules/stellaris_core/views/fleet_view.py",
            "addon/appModules/stellaris_core/views/starbase_view.py",
            "addon/appModules/stellaris_platform/galaxy_reader.py",
            "addon/appModules/stellaris_platform/localisation_loader.py",
            "addon/appModules/stellaris_platform/oldgui_reader.py",
            "addon/appModules/stellaris_platform/oldgui_schema.json",
            "addon/manifest.ini",
            "addon/doc/it/readme.html",
            "addon/doc/en/readme.html",
            "tests/test_lotto8_galaxy_atlas.py",
            "tests/test_lotto9_fleets_shipyards_and_combat.py",
        ):
            raw = (_REPO_ROOT / rel).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM in {rel}")
            self.assertNotIn(b"\n", raw.replace(b"\r\n", b""), f"Non-CRLF in {rel}")


if __name__ == "__main__":
    unittest.main()
