"""Lotto 8 (v0.7.0) tests: Dynamic Galaxy Atlas, fog-of-war, routing, bodies, bookmarks."""

from __future__ import annotations

import ast
from pathlib import Path
import struct
import sys
import tempfile
import unittest

_REPO_ROOT = Path(__file__).resolve().parents[1]
_APPMODULES = _REPO_ROOT / "addon" / "appModules"
if str(_APPMODULES) not in sys.path:
    sys.path.insert(0, str(_APPMODULES))

from stellaris_core.controller import AccessibilityController
from stellaris_core.galaxy_atlas import (
    CelestialBody,
    GalaxySnapshot,
    GalaxyStatus,
    HyperlaneEdge,
    StarSystemNode,
    build_bookmarks_view,
    build_galaxy_atlas_view,
    build_system_detail_view,
    compass_direction,
    compute_routes,
    format_atlas_summary,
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
    ViewportInfo,
    WidgetKind,
    WindowSnapshot,
)
from stellaris_core.speech_pipeline import SpeechPipeline
from stellaris_core.version import ADDON_VERSION
from stellaris_platform.bookmark_store import JsonBookmarkStore
from stellaris_platform.galaxy_reader import GalaxyMemoryProvider
from stellaris_platform.localisation_loader import StellarisLocalisationResolver
from stellaris_platform.oldgui_structures import load_oldgui_schema, parse_int


class _FakeSpeechSink:
    def __init__(self) -> None:
        self.spoken: list[str] = []
        self.beeps: list[tuple[float, int]] = []

    def speak(self, text: str, interrupt: bool = True) -> None:
        self.spoken.append(text)

    def stop(self) -> None:
        pass

    def tone(self, freq_hz: float, duration_ms: int, volume: int = 28) -> None:
        self.beeps.append((freq_hz, duration_ms))


class _FakeExecutor:
    def __init__(self) -> None:
        self.clicks: list[tuple[int, int]] = []
        self.keys: list[int] = []
        self.escapes: int = 0
        self.gotobox_queries: list[str] = []

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        self.clicks.append((x, y))
        return (True, "ok")

    def send_escape(self) -> tuple[bool, str]:
        self.escapes += 1
        return (True, "ok")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        self.keys.append(vk)
        return (True, "ok")

    def open_gotobox_and_type(self, text: str) -> tuple[bool, str]:
        self.gotobox_queries.append(text)
        return (True, "opened_gotobox_typed")


class _FakeSnapshotProvider:
    def __init__(self, snap: ProbeSnapshot) -> None:
        self.snap = snap

    def read_snapshot(self) -> ProbeSnapshot:
        return self.snap


class _FakeGalaxyProvider:
    def __init__(self, snap: GalaxySnapshot) -> None:
        self.snap = snap
        self.reads = 0

    def read_galaxy_snapshot(self) -> GalaxySnapshot:
        self.reads += 1
        return self.snap


class _SparseMemory:
    """In-memory sparse address space implementing read_bytes for GalaxyMemoryProvider."""

    def __init__(self, module_base: int = 0x140000000, pid: int = 4242) -> None:
        self.base = module_base
        self.pid = pid
        self.mem: dict[int, bytes] = {}
        self._next_addr = 0x200000000

    def alloc(self, size: int) -> int:
        addr = self._next_addr
        aligned = (size + 0xF) & ~0xF
        self._next_addr += max(0x100, aligned)
        self.mem[addr] = bytearray(size)
        return addr

    def write(self, addr: int, data: bytes) -> None:
        for base, buf in self.mem.items():
            if base <= addr and addr + len(data) <= base + len(buf):
                off = addr - base
                buf[off : off + len(data)] = data
                return
        raise AssertionError(f"Write out of allocated range: {hex(addr)} len={len(data)}")

    def write_u32(self, addr: int, val: int) -> None:
        self.write(addr, struct.pack("<I", val & 0xFFFFFFFF))

    def write_i32(self, addr: int, val: int) -> None:
        self.write(addr, struct.pack("<i", val))

    def write_u64(self, addr: int, val: int) -> None:
        self.write(addr, struct.pack("<Q", val & 0xFFFFFFFFFFFFFFFF))

    def write_std_string(self, addr: int, text: str) -> None:
        raw = text.encode("utf-8")
        size = len(raw)
        if size <= 15:
            buf = raw + b"\x00" * (16 - size)
            self.write(addr, buf + struct.pack("<QQ", size, 15))
        else:
            hp = self.alloc(size + 1)
            self.write(hp, raw + b"\x00")
            self.write(addr, struct.pack("<QQQQ", hp, 0, size, max(16, size)))

    def read_bytes(self, address: int, size: int) -> bytes | None:
        for base, buf in self.mem.items():
            if base <= address and address + size <= base + len(buf):
                off = address - base
                return bytes(buf[off : off + size])
        return None

    def get_module_base(self) -> int:
        return self.base

    def get_process_id(self) -> int:
        return self.pid

    def is_attached(self) -> bool:
        return True

    def close(self) -> None:
        pass


def _build_valid_pe_headers(mem: _SparseMemory, schema: dict) -> None:
    pe = schema["pe"]
    e_lfanew = 0x80
    hdr = bytearray(0x200)
    hdr[0:2] = b"MZ"
    struct.pack_into("<I", hdr, 0x3C, e_lfanew)
    hdr[e_lfanew : e_lfanew + 4] = b"PE\x00\x00"
    coff = e_lfanew + 4
    struct.pack_into("<H", hdr, coff + 2, 0)  # num sections
    struct.pack_into("<I", hdr, coff + 4, parse_int(pe["time_date_stamp"]))
    struct.pack_into("<H", hdr, coff + 16, 0xF0)  # opt header size
    opt = coff + 20
    struct.pack_into("<H", hdr, opt + 0, 0x20B)  # PE32+
    struct.pack_into("<I", hdr, opt + 16, parse_int(pe["entry_point_rva"]))
    struct.pack_into("<I", hdr, opt + 56, parse_int(pe["size_of_image"]))
    mem.mem[mem.base] = hdr


def _make_pool(mem: _SparseMemory, pool_rva: int, capacity: int) -> tuple[int, int]:
    pool_ptr = mem.alloc(0x40)
    slots_base = mem.alloc(capacity * 0x10)
    mem.write_u64(pool_ptr + 0x18, slots_base)
    mem.write_u32(pool_ptr + 0x20, capacity)
    global_addr = mem.base + pool_rva
    mem.mem[global_addr] = bytearray(8)
    mem.write_u64(global_addr, pool_ptr)
    return (pool_ptr, slots_base)


def _set_pool_slot(mem: _SparseMemory, slots_base: int, obj_id: int, obj_ptr: int) -> None:
    idx = obj_id & 0xFFFFFF
    mem.write_u64(slots_base + 8 + idx * 0x10, obj_ptr)


def _make_hud_snapshot() -> ProbeSnapshot:
    btn = RawWidgetNode(
        address=0x3000,
        name="pause_btn",
        kind=WidgetKind.BUTTON,
        text="In Pausa",
        visible=True,
        enabled=True,
        transparent=False,
        checked=None,
        focused=False,
        covered=False,
        z_index=1,
        rect=GuiRect(x=10, y=10, width=80, height=24),
        container_path="maingui/pause_btn",
    )
    win = WindowSnapshot(
        name="maingui",
        template_name="maingui",
        address=0x2000,
        source="maingui",
        visible=True,
        enabled=True,
        active=True,
        z_index=1,
        widgets=(btn,),
    )
    return ProbeSnapshot(
        status=ProviderStatus.READY,
        reason="",
        timestamp=1.0,
        process_id=4242,
        build_version="4.6.2",
        active_window_name="maingui",
        focused_widget_addr=0,
        viewport=ViewportInfo(
            logical_width=1280,
            logical_height=720,
            scale_x=1.0,
            scale_y=1.0,
            viewport_width=1280,
            viewport_height=720,
            viewport_offset_x=0,
            viewport_offset_y=0,
        ),
        windows=(win,),
        read_duration_ms=1.0,
        stats={"windows_count": 1, "widgets_total": 1, "widgets_visible": 1, "buttons_actionable": 1},
    )


def _make_event_snapshot() -> ProbeSnapshot:
    opt_btn = RawWidgetNode(
        address=0x4001,
        name="event_option_button",
        kind=WidgetKind.BUTTON,
        text="Prosegui",
        visible=True,
        enabled=True,
        transparent=False,
        checked=None,
        focused=False,
        covered=False,
        z_index=10,
        rect=GuiRect(x=200, y=400, width=200, height=30),
        container_path="eventwindow/option_list/entry/event_option_button",
    )
    win = WindowSnapshot(
        name="event_window",
        template_name="eventwindow",
        address=0x4000,
        source="event_window",
        visible=True,
        enabled=True,
        active=True,
        z_index=50,
        widgets=(opt_btn,),
    )
    return ProbeSnapshot(
        status=ProviderStatus.READY,
        reason="",
        timestamp=2.0,
        process_id=4242,
        build_version="4.6.2",
        active_window_name="event_window",
        focused_widget_addr=0,
        viewport=ViewportInfo(1280, 720, 1.0, 1.0, 1280, 720, 0, 0),
        windows=(win,),
        read_duration_ms=1.0,
        stats={"windows_count": 1, "widgets_total": 1, "widgets_visible": 1, "buttons_actionable": 1},
    )


class TestGalaxyMemoryReaderFogAndBorders(unittest.TestCase):
    def test_fog_of_war_extra_intel_surveyed_and_closed_borders(self) -> None:
        schema = load_oldgui_schema()
        gcfg = schema["galaxy"]
        mem = _SparseMemory()
        _build_valid_pe_headers(mem, schema)

        _, sys_slots = _make_pool(mem, parse_int(gcfg["globals_rva"]["galactic_object_pool"]), 16)
        _, pl_slots = _make_pool(mem, parse_int(gcfg["globals_rva"]["planet_pool"]), 16)
        _, sb_slots = _make_pool(mem, parse_int(gcfg["globals_rva"]["starbase_pool"]), 16)
        _, c_slots = _make_pool(mem, parse_int(gcfg["globals_rva"]["country_pool"]), 16)
        _, ex_slots = _make_pool(mem, parse_int(gcfg["globals_rva"]["extra_intel_pool"]), 16)

        # g_pGameState
        gs_ptr = mem.alloc(0x400)
        gs_global = mem.base + parse_int(gcfg["globals_rva"]["g_pGameState"])
        mem.mem[gs_global] = bytearray(8)
        mem.write_u64(gs_global, gs_ptr)
        players_ptr = mem.alloc(0x80)
        mem.write_u64(gs_ptr + 0x18, players_ptr)
        mem.write_i32(gs_ptr + 0x24, 1)
        mem.write_u32(players_ptr + 0x5C, 0)  # player country id = 0

        # Active systems array: [0 (Sol, intel 4), 1 (Rival, intel 2, closed), 2 (Secret, intel 0), 3 (Extra, intel 0->1)]
        sys_ids_arr = mem.alloc(16)
        for i, sid in enumerate((0, 1, 2, 3)):
            mem.write_u32(sys_ids_arr + i * 4, sid)
        mem.write_u64(gs_ptr + 0x380, sys_ids_arr)
        mem.write_i32(gs_ptr + 0x38C, 4)

        # Country 0 (Player)
        c0 = mem.alloc(0x4000)
        mem.write_u32(c0 + 0x20, 0)
        mem.write_std_string(c0 + 0x18C0, "Nazioni Unite della Terra")
        mem.write_u32(c0 + 0x1960, 0)  # capital = Sol (0)
        intel_ptr = mem.alloc(16)
        mem.write(intel_ptr, bytes([4, 2, 0, 0]))
        mem.write_u64(c0 + 0x60, intel_ptr)
        mem.write_i32(c0 + 0x6C, 4)
        # Surveyed: planet 10
        surv_ptr = mem.alloc(0x20)
        mem.write_i32(surv_ptr + 0x08, 0)
        mem.write_u32(surv_ptr + 0x0C, 10)
        mem.write_u64(c0 + 0x1E18, surv_ptr)
        mem.write_i32(c0 + 0x1E24, 1)
        # Extra intel reveals system 3 ONLY (level 1, bodies hidden)
        ex_obj = mem.alloc(0x40)
        mem.write_u32(ex_obj + 0x28, 3)
        _set_pool_slot(mem, ex_slots, 7, ex_obj)
        ex_ids = mem.alloc(8)
        mem.write_u32(ex_ids, 7)
        mem.write_u64(c0 + 0x3A68, ex_ids)
        mem.write_i32(c0 + 0x3A74, 1)
        _set_pool_slot(mem, c_slots, 0, c0)

        # Country 1 (Rival with closed borders toward player 0)
        c1 = mem.alloc(0x4000)
        mem.write_u32(c1 + 0x20, 1)
        mem.write_std_string(c1 + 0x18C0, "Impero Ostile")
        rm = c1 + 0x3040
        mem.write_u64(rm + 0x08, c1)  # owner self-validation
        rel_obj = mem.alloc(0x140)
        mem.write_u32(rel_obj + 0x120, 1 << 15)  # closed_borders bit = 1
        rel_ptrs = mem.alloc(8)
        mem.write_u64(rel_ptrs, rel_obj)
        target_ids = mem.alloc(4)
        mem.write_u32(target_ids, 0)
        mem.write_u64(rm + 0x18, rel_ptrs)
        mem.write_u64(rm + 0x60, target_ids)
        mem.write_i32(rm + 0x6C, 1)
        _set_pool_slot(mem, c_slots, 1, c1)

        # Starbases
        sb0 = mem.alloc(0x200)
        mem.write_u32(sb0 + 0x18, 0)
        _set_pool_slot(mem, sb_slots, 0, sb0)
        sb1 = mem.alloc(0x200)
        mem.write_u32(sb1 + 0x18, 1)
        _set_pool_slot(mem, sb_slots, 1, sb1)

        # Planet classes & star class
        sc_g = mem.alloc(0x60)
        mem.write_std_string(sc_g + 0x20, "sc_g")
        pc_cont = mem.alloc(0x60)
        mem.write_std_string(pc_cont + 0x20, "pc_continental")
        pc_molten = mem.alloc(0x60)
        mem.write_std_string(pc_molten + 0x20, "pc_molten")

        # Planets: 10 (Earth in Sol), 11 (Secret planet in Secret system 2), 12 (Hidden planet in Extra system 3)
        p10 = mem.alloc(0x200)
        mem.write_u32(p10 + 0x18, 10)
        mem.write_u32(p10 + 0xD0, 0)
        mem.write_std_string(p10 + 0x108, "NAME_Earth")
        mem.write_u64(p10 + 0x148, pc_cont)
        mem.write_i32(p10 + 0x150, 18)
        _set_pool_slot(mem, pl_slots, 10, p10)

        p11 = mem.alloc(0x200)
        mem.write_u32(p11 + 0x18, 11)
        mem.write_u32(p11 + 0xD0, 0xFFFFFFFF)
        mem.write_std_string(p11 + 0x108, "SECRET_WORLD_LEAK")
        mem.write_u64(p11 + 0x148, pc_molten)
        _set_pool_slot(mem, pl_slots, 11, p11)

        p12 = mem.alloc(0x200)
        mem.write_u32(p12 + 0x18, 12)
        mem.write_u32(p12 + 0xD0, 0xFFFFFFFF)
        mem.write_std_string(p12 + 0x108, "INTEL1_HIDDEN_BODY")
        mem.write_u64(p12 + 0x148, pc_molten)
        _set_pool_slot(mem, pl_slots, 12, p12)

        def _make_sys(
            sid: int,
            name: str,
            x: float,
            y: float,
            planet_ids: list[int],
            sb_ids: list[int],
            hls: list[tuple[int, float]],
        ) -> None:
            sptr = mem.alloc(0x700)
            mem.write_u32(sptr + 0x08, sid)
            mem.write_i32(sptr + 0x4D0, int(x * 100000))
            mem.write_i32(sptr + 0x4D8, int(y * 100000))
            mem.write_u64(sptr + 0x4F0, sc_g)
            mem.write_std_string(sptr + 0x510, name)
            if planet_ids:
                parr = mem.alloc(len(planet_ids) * 4)
                for i, pid_v in enumerate(planet_ids):
                    mem.write_u32(parr + i * 4, pid_v)
                mem.write_u64(sptr + 0x558, parr)
                mem.write_i32(sptr + 0x564, len(planet_ids))
            if sb_ids:
                sbarr = mem.alloc(len(sb_ids) * 4)
                for i, sb_v in enumerate(sb_ids):
                    mem.write_u32(sbarr + i * 4, sb_v)
                mem.write_u64(sptr + 0x630, sbarr)
                mem.write_i32(sptr + 0x63C, len(sb_ids))
            if hls:
                hlarr = mem.alloc(len(hls) * 0x20)
                for i, (to_id, dist) in enumerate(hls):
                    mem.write_u32(hlarr + i * 0x20 + 0x08, to_id)
                    mem.write_i32(hlarr + i * 0x20 + 0x10, int(dist * 100000))
                mem.write_u64(sptr + 0x650, hlarr)
                mem.write_i32(sptr + 0x65C, len(hls))
            _set_pool_slot(mem, sys_slots, sid, sptr)

        _make_sys(0, "NAME_Sol", 10.0, 10.0, [10], [0], [(1, 20.0), (2, 15.0)])
        _make_sys(1, "NAME_Rival", 30.0, 10.0, [], [1], [(0, 20.0), (3, 18.0)])
        _make_sys(2, "SECRET_SYSTEM_LEAK", 10.0, -20.0, [11], [], [(0, 15.0)])
        _make_sys(3, "NAME_Extra", 50.0, 10.0, [12], [], [(1, 18.0)])

        loc = StellarisLocalisationResolver(
            entries={
                "NAME_Sol": "Sole",
                "NAME_Earth": "Terra",
                "NAME_Rival": "Bastione Ostile",
                "NAME_Extra": "Avamposto Lontano",
                "pc_continental": "Pianeta Continentale",
                "pc_g_star": "Stella di Classe G",
                "sc_g": "$pc_g_star$",
            }
        )
        provider = GalaxyMemoryProvider(reader=mem, schema=schema, localisation=loc)
        snap = provider.read_galaxy_snapshot()

        self.assertEqual(snap.status, GalaxyStatus.READY)
        self.assertEqual(snap.total_galaxy_systems, 4)
        self.assertEqual({s.system_id for s in snap.systems}, {0, 1, 3})
        self.assertNotIn(2, {s.system_id for s in snap.systems})

        # Verify zero fog-of-war leaks anywhere in overview or detail views
        overview = build_galaxy_atlas_view(snap)
        dump = repr(snap) + repr(overview)
        self.assertNotIn("SECRET_SYSTEM_LEAK", dump)
        self.assertNotIn("SECRET_WORLD_LEAK", dump)
        self.assertNotIn("INTEL1_HIDDEN_BODY", dump)

        smap = snap.system_map()
        sol = smap[0]
        self.assertEqual(sol.name, "Sole")
        self.assertEqual(sol.star_class, "Stella di Classe G")
        self.assertEqual(sol.transit_status, "proprio")
        self.assertEqual(len(sol.bodies), 1)
        self.assertEqual(sol.bodies[0].name, "Terra")
        self.assertEqual(sol.bodies[0].planet_class, "Pianeta Continentale")
        self.assertTrue(sol.bodies[0].is_colony)
        self.assertTrue(sol.bodies[0].surveyed)

        # Hyperlane to secret system 2 is strictly masked
        unk_edges = [e for e in sol.hyperlanes if not e.known]
        self.assertEqual(len(unk_edges), 1)
        self.assertIsNone(unk_edges[0].target_system_id)
        self.assertEqual(unk_edges[0].target_name, "Sistema sconosciuto")
        self.assertEqual(unk_edges[0].direction, "Nord")

        # Rival has closed borders -> blocked!
        rival = smap[1]
        self.assertEqual(rival.transit_status, "chiuso")
        self.assertEqual(rival.owner_name, "Impero Ostile")

        # Extra-intel system 3 has intel=1 -> bodies strictly hidden!
        extra = smap[3]
        self.assertEqual(extra.intel_level, 1)
        self.assertTrue(extra.bodies_hidden_by_intel)
        self.assertEqual(extra.bodies, ())

        # Route checks: rival and extra are blocked by rival's closed borders
        routes = compute_routes(snap, 0)
        self.assertTrue(routes[0].reachable)
        self.assertEqual(routes[0].jumps, 0)
        self.assertFalse(routes[1].reachable)
        self.assertTrue(routes[1].blocked_by_borders)
        self.assertFalse(routes[3].reachable)
        self.assertTrue(routes[3].blocked_by_borders)


class TestAtlasRoutingViewsAndController(unittest.TestCase):
    def _sample_snapshot(self) -> GalaxySnapshot:
        nodes = (
            StarSystemNode(
                system_id=10,
                name="Sole",
                x=0.0,
                y=0.0,
                star_class="Stella di Classe G",
                intel_level=4,
                owner_country_id=0,
                owner_name="Nazioni Unite della Terra",
                transit_status="proprio",
                surveyed_count=1,
                total_bodies=1,
                bodies_hidden_by_intel=False,
                hyperlanes=(
                    HyperlaneEdge(20, "Bloccato", True, "chiuso", "Est", 10.0),
                    HyperlaneEdge(30, "Aperto Sud", True, "aperto", "Sud", 10.0),
                    HyperlaneEdge(None, "Sistema sconosciuto", False, "sconosciuto", "Nord", 12.0),
                ),
                bodies=(
                    CelestialBody(1, "Terra", "Pianeta Continentale", 18, "Nazioni Unite della Terra", True, False, True),
                ),
            ),
            StarSystemNode(
                system_id=20,
                name="Bloccato",
                x=10.0,
                y=0.0,
                star_class="Stella M",
                intel_level=3,
                owner_country_id=2,
                owner_name="Xenofobi",
                transit_status="chiuso",
                surveyed_count=0,
                total_bodies=0,
                bodies_hidden_by_intel=False,
                hyperlanes=(
                    HyperlaneEdge(10, "Sole", True, "proprio", "Ovest", 10.0),
                    HyperlaneEdge(40, "Meta", True, "aperto", "Sud", 10.0),
                ),
                bodies=(),
            ),
            StarSystemNode(
                system_id=30,
                name="Aperto Sud",
                x=0.0,
                y=10.0,
                star_class="Stella K",
                intel_level=3,
                owner_country_id=None,
                owner_name="",
                transit_status="aperto",
                surveyed_count=0,
                total_bodies=0,
                bodies_hidden_by_intel=False,
                hyperlanes=(
                    HyperlaneEdge(10, "Sole", True, "proprio", "Nord", 10.0),
                    HyperlaneEdge(40, "Meta", True, "aperto", "Est", 10.0),
                ),
                bodies=(),
            ),
            StarSystemNode(
                system_id=40,
                name="Meta",
                x=10.0,
                y=10.0,
                star_class="Stella F",
                intel_level=2,
                owner_country_id=None,
                owner_name="",
                transit_status="aperto",
                surveyed_count=0,
                total_bodies=0,
                bodies_hidden_by_intel=False,
                hyperlanes=(
                    HyperlaneEdge(20, "Bloccato", True, "chiuso", "Nord", 10.0),
                    HyperlaneEdge(30, "Aperto Sud", True, "aperto", "Ovest", 10.0),
                ),
                bodies=(),
            ),
        )
        return GalaxySnapshot(
            status=GalaxyStatus.READY,
            reason="",
            campaign_key="camp_alpha",
            player_country_id=0,
            player_name="Nazioni Unite della Terra",
            capital_system_id=10,
            total_galaxy_systems=100,
            systems=nodes,
        )

    def test_bfs_detours_around_closed_borders(self) -> None:
        snap = self._sample_snapshot()
        routes = compute_routes(snap, 10)
        self.assertTrue(routes[40].reachable)
        self.assertEqual(routes[40].jumps, 2)
        self.assertEqual(routes[40].path_ids, (10, 30, 40))
        self.assertFalse(routes[20].reachable)
        self.assertTrue(routes[20].blocked_by_borders)
        self.assertEqual(compass_direction(0.0, -10.0), "Nord")
        self.assertEqual(compass_direction(10.0, 0.0), "Est")

    def test_controller_atlas_navigation_bookmarks_escape_and_event_preemption(self) -> None:
        snap = self._sample_snapshot()
        with tempfile.TemporaryDirectory() as tmp:
            store = JsonBookmarkStore(Path(tmp) / "bookmarks.json")
            sink = _FakeSpeechSink()
            speech = SpeechPipeline(sink=sink)
            executor = _FakeExecutor()
            provider = _FakeSnapshotProvider(_make_hud_snapshot())
            gprov = _FakeGalaxyProvider(snap)
            ctrl = AccessibilityController(
                provider=provider,
                executor=executor,
                speech=speech,
                galaxy_provider=gprov,
                bookmark_store=store,
            )
            ctrl.poll_once()
            # Open Atlas
            ctrl.toggle_galaxy_atlas()
            self.assertEqual(ctrl.atlas_mode, "overview")
            self.assertFalse(ctrl.should_passthrough_space())
            # Navigate to Sole (atlas:sys:10) and open detail
            while ctrl.navigation.current_item() and ctrl.navigation.current_item().item_id != "atlas:sys:10":
                ctrl.navigate_next()
            ctrl.activate_current()
            self.assertEqual(ctrl.atlas_mode, "system")
            self.assertIn("Sole", ctrl.navigation.current_view.title)
            # Numpad / summary
            ctrl.read_summary()
            self.assertIn("Sistema Sole", sink.spoken[-1])
            # Unknown hyperlane refused with explicit fog message
            while ctrl.navigation.current_item() and not ctrl.navigation.current_item().item_id.startswith("atlas:hl:unknown:"):
                ctrl.navigate_next()
            ctrl.activate_current()
            self.assertIn("nebbia di guerra", sink.spoken[-1].lower())
            # Save bookmark slot 2 via shortcut
            ctrl.handle_bookmark_slot(2, save=True)
            self.assertEqual(store.load_campaign("camp_alpha"), {2: (10, "Sole")})
            # Campaign isolation
            self.assertEqual(store.load_campaign("camp_other"), {})
            # Traverse known hyperlane to Aperto Sud (30)
            while ctrl.navigation.current_item() and ctrl.navigation.current_item().item_id != "atlas:hl:30":
                ctrl.navigate_next()
            ctrl.activate_current()
            self.assertIn("Aperto Sud", ctrl.navigation.current_view.title)
            # Set origin to 30
            while ctrl.navigation.current_item() and ctrl.navigation.current_item().item_id != "atlas:action:set_origin:30":
                ctrl.navigate_next()
            ctrl.activate_current()
            self.assertIn("Origine salti impostata su Aperto Sud", sink.spoken[-1])
            # Center via gotobox
            while ctrl.navigation.current_item() and ctrl.navigation.current_item().item_id != "atlas:action:center:30":
                ctrl.navigate_next()
            ctrl.activate_current()
            self.assertEqual(ctrl.atlas_mode, "")
            self.assertEqual(executor.gotobox_queries, ["Aperto Sud"])
            # Jump directly back to bookmark slot 2
            ctrl.handle_bookmark_slot(2, save=False)
            self.assertEqual(ctrl.atlas_mode, "system")
            self.assertIn("Sole", ctrl.navigation.current_view.title)
            # Empty slot notice
            ctrl.handle_bookmark_slot(9, save=False)
            self.assertIn("vuoto", sink.spoken[-1].lower())
            # Escape returns to bookmarks parent, second Escape closes Atlas
            self.assertTrue(ctrl.go_back())
            self.assertEqual(ctrl.atlas_mode, "bookmarks")
            self.assertTrue(ctrl.go_back())
            self.assertEqual(ctrl.atlas_mode, "")
            # CRITICAL event preempts Atlas overlay immediately
            ctrl.toggle_galaxy_atlas()
            self.assertEqual(ctrl.atlas_mode, "overview")
            provider.snap = _make_event_snapshot()
            ctrl.poll_once()
            self.assertEqual(ctrl.atlas_mode, "")
            self.assertEqual(ctrl.navigation.current_view.view_id, "event_window")

    def test_bookmarks_filter_unknown_systems_fail_closed(self) -> None:
        snap = self._sample_snapshot()
        view = build_bookmarks_view(snap, {1: (10, "Sole"), 2: (999, "SECRET_GHOST")})
        dump = repr(view)
        self.assertIn("Sole", dump)
        self.assertNotIn("SECRET_GHOST", dump)

    def test_localisation_expansion_and_cleanup(self) -> None:
        loc = StellarisLocalisationResolver(
            entries={"pc_g_star": "§YStella di Classe G§!", "sc_g": "$pc_g_star$"}
        )
        self.assertEqual(loc.resolve("sc_g"), "Stella di Classe G")
        self.assertEqual(loc.resolve("NAME_New_Earth"), "New Earth")
        self.assertEqual(loc.resolve("pc_relic_world"), "Mondo reliquia")

    def test_procedural_loc_string_recursive_decoding(self) -> None:
        schema = load_oldgui_schema()
        mem = _SparseMemory()
        loc = StellarisLocalisationResolver(
            entries={
                "NAME_Alpha_Centauri": "Alfa Centauri",
                "PLANET_NAME_FORMAT": "<PARENT> <NUMERAL>",
                "SUBPLANET_NAME_FORMAT": "<PARENT><NUMERAL>",
                "STAR_NAME_1_OF_1": "<NAME>",
            }
        )
        prov = GalaxyMemoryProvider(reader=mem, schema=schema, localisation=loc)
        gcfg = schema["galaxy"]

        def _make_loc(key: str, vars_list: list[tuple[str, int]] | None = None) -> int:
            addr = mem.alloc(0x60)
            mem.write_std_string(addr + 0x18, key)
            if vars_list:
                varr = mem.alloc(len(vars_list) * 0x40)
                for idx, (vn, sub_ptr) in enumerate(vars_list):
                    mem.write_std_string(varr + idx * 0x40 + 0x18, vn)
                    mem.write_u64(varr + idx * 0x40 + 0x38, sub_ptr)
                mem.write_u64(addr + 0x48, varr)
                mem.write_i32(addr + 0x54, len(vars_list))
            return addr

        parent_star = _make_loc("NAME_Alpha_Centauri")
        num_i = _make_loc("I")
        num_a = _make_loc("a")
        planet_i = _make_loc("PLANET_NAME_FORMAT", [("PARENT", parent_star), ("NUMERAL", num_i)])
        moon_ia = _make_loc("SUBPLANET_NAME_FORMAT", [("PARENT", planet_i), ("NUMERAL", num_a)])
        ksora = _make_loc("STAR_NAME_1_OF_1", [("NAME", _make_loc("Ksora"))])

        self.assertEqual(prov._read_loc_string(planet_i, gcfg), "Alfa Centauri I")
        self.assertEqual(prov._read_loc_string(moon_ia, gcfg), "Alfa Centauri Ia")
        self.assertEqual(prov._read_loc_string(ksora, gcfg), "Ksora")

    def test_help_catalog_includes_atlas_and_bookmarks(self) -> None:
        ghelp = build_global_help_view()
        gdump = repr(ghelp) + format_global_help_text()
        self.assertIn("Alt G", gdump)
        self.assertIn("Alt Shift B", gdump)
        self.assertIn("Control Numpad", gdump)
        snap = self._sample_snapshot()
        ov = build_galaxy_atlas_view(snap)
        dt = build_system_detail_view(snap, 10)
        bm = build_bookmarks_view(snap, {})
        self.assertIn("Atlante", build_context_help_view(ov).title)
        self.assertIn("Dettaglio Sistema", build_context_help_view(dt).title)
        self.assertIn("Segnalibri", build_context_help_view(bm).title)
        self.assertIn("Atlante Galattico", format_atlas_summary(snap, ov))

    def test_governance_invariants(self) -> None:
        self.assertRegex(ADDON_VERSION, r"^\d+\.\d+\.\d+$")
        router = _REPO_ROOT / "addon" / "appModules" / "stellaris.py"
        router_lines = router.read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(len(router_lines), 250, f"stellaris.py has {len(router_lines)} lines (>250)")

        # AST purity of galaxy_atlas.py (no Win32/ctypes/platform imports)
        atlas_src = (_APPMODULES / "stellaris_core" / "galaxy_atlas.py").read_text(encoding="utf-8")
        tree = ast.parse(atlas_src)
        forbidden = {"ctypes", "winreg", "subprocess", "stellaris_platform"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertNotIn(alias.name.split(".")[0], forbidden)
            elif isinstance(node, ast.ImportFrom) and node.module:
                self.assertNotIn(node.module.split(".")[0], forbidden)

        # Zero WriteProcessMemory in addon/
        for py_file in (_REPO_ROOT / "addon").rglob("*.py"):
            content = py_file.read_text(encoding="utf-8")
            self.assertNotIn("WriteProcessMemory", content, str(py_file))

        # UTF-8 without BOM and CRLF for all Lotto 8 files
        checked = [
            "addon/appModules/stellaris.py",
            "addon/appModules/stellaris_core/controller.py",
            "addon/appModules/stellaris_core/galaxy_atlas.py",
            "addon/appModules/stellaris_core/help_catalog.py",
            "addon/appModules/stellaris_core/version.py",
            "addon/appModules/stellaris_platform/action_executor.py",
            "addon/appModules/stellaris_platform/bookmark_store.py",
            "addon/appModules/stellaris_platform/galaxy_reader.py",
            "addon/appModules/stellaris_platform/localisation_loader.py",
            "addon/appModules/stellaris_platform/oldgui_schema.json",
            "addon/manifest.ini",
            "addon/doc/it/readme.html",
            "addon/doc/en/readme.html",
            "tests/test_lotto8_galaxy_atlas.py",
        ]
        for rel in checked:
            raw = (_REPO_ROOT / rel).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM found in {rel}")
            self.assertNotIn(b"\n", raw.replace(b"\r\n", b""), f"Non-CRLF LF found in {rel}")


if __name__ == "__main__":
    unittest.main()
