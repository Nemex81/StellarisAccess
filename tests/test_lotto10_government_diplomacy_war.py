"""Lotto 10 (v0.9.0) tests: Empire Launcher, Government, Leaders, Traditions, Diplomacy, Federation, War."""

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
    DiplomacyStatusSnapshot,
    DiplomaticRelationEntry,
    GalaxyStatus,
    format_diplomacy_war_status,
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
from stellaris_core.views.diplomacy_view import format_diplomacy_summary
from stellaris_core.views.federation_war_view import format_federation_war_summary
from stellaris_core.views.government_view import format_government_summary
from stellaris_core.views.leaders_traditions_view import format_leaders_traditions_summary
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
        checked=None,
        focused=False,
        covered=False,
        z_index=10,
        rect=GuiRect(x=float(x), y=float(y), width=80.0, height=24.0, client_center=ScreenPoint(x, y)),
        container_path=path or f"win/{name}",
    )


def _snap(win: WindowSnapshot) -> ProbeSnapshot:
    return ProbeSnapshot(
        status=ProviderStatus.READY,
        reason="",
        timestamp=1.0,
        process_id=999,
        build_version="4.6.2",
        active_window_name=win.name,
        focused_widget_addr=0,
        viewport=ViewportInfo(1280, 720, 1.0, 1.0, 1280, 720, 0, 0),
        windows=(win,),
        read_duration_ms=1.0,
        stats={"windows_count": 1, "widgets_total": len(win.widgets)},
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
        return (True, "ok")


class _FakeProvider:
    def __init__(self, snap: ProbeSnapshot) -> None:
        self.snap = snap

    def read_snapshot(self) -> ProbeSnapshot:
        return self.snap


class _FakeDipMonitor:
    def __init__(self, dsnap: DiplomacyStatusSnapshot) -> None:
        self.dsnap = dsnap

    def read_diplomacy_status(self) -> DiplomacyStatusSnapshot:
        return self.dsnap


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
        raise AssertionError(f"oob {hex(addr)}")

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
        return 999

    def is_attached(self) -> bool:
        return True

    def close(self) -> None:
        pass


class TestLotto10EmpireDiplomacyWar(unittest.TestCase):
    def test_empire_launcher_and_event_preemption(self) -> None:
        hud = WindowSnapshot(
            name="maingui",
            template_name="maingui",
            address=0x10,
            source="maingui",
            visible=True,
            enabled=True,
            active=True,
            z_index=1,
            widgets=(
                _w("government_button", WidgetKind.BUTTON, "Governo", path="maingui/sidebar/government_button", x=-96, y=140, visible=False),
                _w("contacts_button", WidgetKind.BUTTON, "Contatti", path="maingui/sidebar/contacts_button", x=-96, y=460, visible=False),
            ),
        )
        sink = _Sink()
        ex = _Exec()
        prov = _FakeProvider(_snap(hud))
        ctrl = AccessibilityController(provider=prov, executor=ex, speech=SpeechPipeline(sink=sink))
        ctrl.poll_once()

        # Open Alt+U launcher and launch Contacts
        ctrl.toggle_empire_menu()
        self.assertTrue(ctrl._empire_menu_mode)
        self.assertFalse(ctrl.should_passthrough_space())
        while ctrl.navigation.current_item() and ctrl.navigation.current_item().item_id != "empire:open:contacts":
            ctrl.navigate_next()
        ctrl.activate_current()
        self.assertFalse(ctrl._empire_menu_mode)
        self.assertEqual(ex.hover_clicks[-1], (10, 200, 124, 460))

        # Alt+J opens Government directly
        ctrl.open_government_view()
        self.assertEqual(ex.hover_clicks[-1], (10, 200, 124, 140))

        # CRITICAL event preempts Empire Launcher
        ctrl.toggle_empire_menu()
        self.assertTrue(ctrl._empire_menu_mode)
        ev = WindowSnapshot(
            name="event_window",
            template_name="eventwindow",
            address=0x90,
            source="event_window",
            visible=True,
            enabled=True,
            active=True,
            z_index=60,
            widgets=(_w("event_option_button", WidgetKind.BUTTON, "OK"),),
        )
        prov.snap = _snap(ev)
        ctrl.poll_once()
        self.assertFalse(ctrl._empire_menu_mode)
        self.assertEqual(ctrl.navigation.current_view.view_id, "event_window")

    def test_government_council_smart_escape_and_tabs(self) -> None:
        win = WindowSnapshot(
            name="council_view",
            template_name="council_view",
            address=0x100,
            source="council_view",
            visible=True,
            enabled=True,
            active=True,
            z_index=20,
            widgets=(
                _w("tab_council", WidgetKind.BUTTON, "Consiglio"),
                _w("tab_edicts_and_policies", WidgetKind.BUTTON, "Editti e Politiche"),
                _w("government_name", WidgetKind.TEXT, "Democrazia Rappresentativa"),
                _w("close_agenda_button", WidgetKind.BUTTON, "Chiudi Agenda", x=410, y=220),
                _w("close_button", WidgetKind.BUTTON, "Chiudi", x=900, y=40),
            ),
        )
        sink = _Sink()
        ex = _Exec()
        ctrl = AccessibilityController(provider=_FakeProvider(_snap(win)), executor=ex, speech=SpeechPipeline(sink=sink))
        ctrl.poll_once()
        self.assertIn("Democrazia Rappresentativa", format_government_summary(ctrl.navigation.current_view))
        # Smart Escape closes agenda sub-panel first
        self.assertTrue(ctrl.go_back())
        self.assertEqual(ex.clicks[-1], (410, 220))
        # Tab switch to Edicts sends VK_X (0x58)
        while ctrl.navigation.current_item() and ctrl.navigation.current_item().item_id != "gov:tab:edicts":
            ctrl.navigate_next()
        ctrl.activate_current()
        self.assertEqual(ex.keys[-1], 0x58)

    def test_leaders_traditions_diplomacy_federation_and_war_views(self) -> None:
        specs = [
            ("leaders_view", "leaders_header", "Leader", "lt:action:close", format_leaders_traditions_summary),
            ("traditions_view", "header", "Tradizioni", "lt:action:close", format_leaders_traditions_summary),
            ("species_view", "species_header", "Umani", "lt:action:close", format_leaders_traditions_summary),
            ("galaxy_view", "selected_empire_name", "Repubblica", "dip:action:close", format_diplomacy_summary),
            ("diplomacy_view", "empire_name", "Assemblea Chimm", "dip:action:close", format_diplomacy_summary),
            ("first_contact_view", "title_text", "Segnale Omega", "dip:action:close", format_diplomacy_summary),
            ("federation_view", "federation_name", "Lega Galattica", "fw:action:close", format_federation_war_summary),
            ("galactic_community_view", "header", "Senato Galattico", "fw:action:close", format_federation_war_summary),
            ("waroverview", "war_name", "Guerra di Alfa Centauri", "fw:action:close", format_federation_war_summary),
            ("claims_view", "system_name", "Ksora", "fw:action:close", format_federation_war_summary),
        ]
        for vid, tname, tval, close_id, fmt_fn in specs:
            win = WindowSnapshot(
                name=vid,
                template_name=vid,
                address=0x200,
                source=vid,
                visible=True,
                enabled=True,
                active=True,
                z_index=20,
                widgets=(
                    _w(tname, WidgetKind.TEXT, tval),
                    _w("close", WidgetKind.BUTTON, "Chiudi", x=800, y=50),
                ),
            )
            view = build_virtual_view(_snap(win))
            assert view is not None
            self.assertEqual(view.view_id, vid)
            self.assertIn(tval, fmt_fn(view))
            self.assertTrue(any(i.item_id == close_id for i in view.items), f"Missing {close_id} in {vid}")

    def test_ram_diplomacy_status_hides_uncontacted_empires(self) -> None:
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

        cpool = mem.alloc(0x40)
        cslots = mem.alloc(8 * 0x10)
        mem.write_u64(cpool + 0x18, cslots)
        mem.write_u32(cpool + 0x20, 8)
        g_cp = mem.base + parse_int(schema["galaxy"]["globals_rva"]["country_pool"])
        mem.mem[g_cp] = bytearray(8)
        mem.write_u64(g_cp, cpool)

        def _make_country(cid: int, name: str) -> int:
            cp = mem.alloc(0x3200)
            mem.write_u32(cp + 0x20, cid)
            mem.write_std_str(cp + 0x18C0, name)
            mem.write_u64(cslots + 8 + cid * 0x10, cp)
            return cp

        c0 = _make_country(0, "Nazioni Unite della Terra")
        _make_country(1, "Impero Ostile")
        _make_country(2, "Repubblica Chiusa")
        _make_country(3, "SECRET_UNCONTACTED_EMPIRE")

        def _make_rel(flags: int, at_war: int) -> int:
            r = mem.alloc(0x140)
            mem.write_u32(r + 0x120, flags)
            mem.write_i32(r + 0xF4, at_war)
            return r

        rm = c0 + 0x3040
        mem.write_u64(rm + 0x08, c0)
        tids = mem.alloc(12)
        mem.write_u32(tids + 0, 1)
        mem.write_u32(tids + 4, 2)
        mem.write_u32(tids + 8, 3)
        r_ptrs = mem.alloc(24)
        mem.write_u64(r_ptrs + 0, _make_rel(1 << 3, 1))                # contacted + AT WAR
        mem.write_u64(r_ptrs + 8, _make_rel((1 << 3) | (1 << 15), 0))  # contacted + closed borders
        mem.write_u64(r_ptrs + 16, _make_rel(0, 0))                    # NOT contacted!
        mem.write_u64(rm + 0x60, tids)
        mem.write_u64(rm + 0x18, r_ptrs)
        mem.write_i32(rm + 0x6C, 3)

        gprov = GalaxyMemoryProvider(reader=mem, schema=schema, localisation=StellarisLocalisationResolver(entries={}))
        dsnap = gprov.read_diplomacy_status()
        self.assertEqual(dsnap.status, GalaxyStatus.READY)
        self.assertEqual({c.country_id for c in dsnap.contacts}, {1, 2})
        self.assertNotIn("SECRET_UNCONTACTED_EMPIRE", repr(dsnap))
        msg = format_diplomacy_war_status(dsnap)
        self.assertIn("1 guerra attiva contro Impero Ostile", msg)
        self.assertIn("Confini chiusi da: Repubblica Chiusa", msg)

        hud = WindowSnapshot("maingui", "maingui", 1, "maingui", True, True, True, 1, ())
        sink = _Sink()
        ctrl = AccessibilityController(
            provider=_FakeProvider(_snap(hud)),
            executor=_Exec(),
            speech=SpeechPipeline(sink=sink),
            galaxy_provider=_FakeDipMonitor(dsnap),
        )
        ctrl.poll_once()
        ctrl.read_diplomacy_war_status()
        self.assertIn("Impero Ostile", sink.spoken[-1])

    def test_help_and_governance_invariants(self) -> None:
        self.assertRegex(ADDON_VERSION, r"^\d+\.\d+\.\d+$")
        gdump = repr(build_global_help_view()) + format_global_help_text()
        self.assertIn("Alt U", gdump)
        self.assertIn("Alt J", gdump)
        self.assertIn("Alt W", gdump)

        for vid in (
            "council_view", "government_view", "edicts_view", "factions_view",
            "situation_log", "leaders_view", "traditions_view", "species_view",
            "galaxy_view", "diplomacy_view", "first_contact_view",
            "federation_view", "galactic_community_view", "waroverview",
            "war_goals_view", "claims_view",
        ):
            stub = build_virtual_view(_snap(WindowSnapshot(vid, vid, 9, vid, True, True, True, 5, ())))
            assert stub is not None
            self.assertIn("Aiuto Contestuale", build_context_help_view(stub).title)

        router = _REPO_ROOT / "addon" / "appModules" / "stellaris.py"
        lines = router.read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(len(lines), 250, f"stellaris.py has {len(lines)} lines")

        for py_name in ("government_view.py", "leaders_traditions_view.py", "diplomacy_view.py", "federation_war_view.py"):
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
            "addon/appModules/stellaris_core/views/diplomacy_view.py",
            "addon/appModules/stellaris_core/views/federation_war_view.py",
            "addon/appModules/stellaris_core/views/government_view.py",
            "addon/appModules/stellaris_core/views/leaders_traditions_view.py",
            "addon/appModules/stellaris_platform/galaxy_reader.py",
            "addon/appModules/stellaris_platform/oldgui_reader.py",
            "addon/appModules/stellaris_platform/oldgui_schema.json",
            "addon/manifest.ini",
            "addon/doc/it/readme.html",
            "addon/doc/en/readme.html",
            "tests/test_lotto9_fleets_shipyards_and_combat.py",
            "tests/test_lotto10_government_diplomacy_war.py",
        ):
            raw = (_REPO_ROOT / rel).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM in {rel}")
            self.assertNotIn(b"\n", raw.replace(b"\r\n", b""), f"Non-CRLF in {rel}")


if __name__ == "__main__":
    unittest.main()
