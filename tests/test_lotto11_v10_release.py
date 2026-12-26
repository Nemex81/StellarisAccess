"""Lotto 11 (v1.0.0) tests: Custom Empire Creation, DLC matrix, reader optimizations, manuals, governance."""

from __future__ import annotations

import ast
import pathlib
import struct
import sys
import unittest

_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
_APPMODULES = _REPO_ROOT / "addon" / "appModules"
if str(_APPMODULES) not in sys.path:
    sys.path.insert(0, str(_APPMODULES))

from stellaris_core.controller import AccessibilityController
from stellaris_core.dlc_compat import (
    CHECKSUM_GUARANTEE_IT,
    DLC_COMPATIBILITY_MATRIX,
    MOD_COMPATIBILITY_MATRIX,
    SUPPORTED_GAME_VERSION,
    format_compatibility_summary,
)
from stellaris_core.help_catalog import build_context_help_view
from stellaris_core.models import (
    GuiRect,
    ProbeSnapshot,
    ProviderStatus,
    RawWidgetNode,
    ScreenPoint,
    WidgetKind,
    WindowSnapshot,
)
from stellaris_core.speech_pipeline import SpeechPipeline
from stellaris_core.version import ADDON_VERSION
from stellaris_core.views.builder import build_virtual_view
from stellaris_core.views.empire_creation_view import (
    build_empire_creation_view,
    format_empire_creation_summary,
    is_empire_creation_window,
)
from stellaris_core.views.popup_dialog_view import (
    build_popup_dialog_view,
    format_popup_dialog_summary,
)
from stellaris_platform.galaxy_reader import GalaxyMemoryProvider
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider
from stellaris_platform.oldgui_structures import load_oldgui_schema, parse_int


def _w(
    name: str,
    kind: WidgetKind,
    text: str = "",
    *,
    x: int = 100,
    y: int = 100,
    enabled: bool = True,
    checked: bool | None = None,
    cpath: str = "",
) -> RawWidgetNode:
    return RawWidgetNode(
        address=0x10000 + x + y,
        name=name,
        kind=kind,
        text=text,
        visible=True,
        enabled=enabled,
        transparent=False,
        checked=checked,
        focused=False,
        covered=False,
        z_index=10,
        rect=GuiRect(x=float(x), y=float(y), width=100.0, height=30.0, client_center=ScreenPoint(x=x, y=y)),
        container_path=cpath or f"customize_species_view/{name}",
    )


def _snap(win: WindowSnapshot) -> ProbeSnapshot:
    return ProbeSnapshot(
        status=ProviderStatus.READY,
        reason="ok",
        timestamp=1.0,
        process_id=1234,
        build_version="4.6.2",
        active_window_name=win.name,
        focused_widget_addr=0,
        viewport=None,
        windows=(win,),
        read_duration_ms=1.0,
    )


class _Sink:
    def __init__(self) -> None:
        self.spoken: list[str] = []

    def speak(self, text: str, interrupt: bool = False) -> None:
        self.spoken.append(text)

    def cancel(self) -> None:
        pass

    def tone(self, hz: float, duration_ms: int, volume: int = 24) -> None:
        pass


class _Exec:
    def __init__(self) -> None:
        self.clicks: list[tuple[int, int]] = []
        self.escapes = 0

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        self.clicks.append((x, y))
        return (True, "ok")

    def send_escape(self) -> tuple[bool, str]:
        self.escapes += 1
        return (True, "ok")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        return (True, "ok")


class _FakeProvider:
    def __init__(self, snap: ProbeSnapshot) -> None:
        self.snap = snap

    def read_snapshot(self) -> ProbeSnapshot:
        return self.snap


class _SparseMemReader:
    """Minimal byte-addressed in-memory reader counting read_bytes calls."""

    def __init__(self, base: int = 0x140000000) -> None:
        self.base = base
        self.mem: dict[int, int] = {}
        self.read_calls = 0

    def is_attached(self) -> bool:
        return True

    def get_process_id(self) -> int:
        return 4242

    def get_module_base(self) -> int:
        return self.base

    def write(self, addr: int, data: bytes) -> None:
        for i, b in enumerate(data):
            self.mem[addr + i] = b

    def write_u64(self, addr: int, val: int) -> None:
        self.write(addr, struct.pack("<Q", val))

    def write_u32(self, addr: int, val: int) -> None:
        self.write(addr, struct.pack("<I", val))

    def write_i32(self, addr: int, val: int) -> None:
        self.write(addr, struct.pack("<i", val))

    def write_u16(self, addr: int, val: int) -> None:
        self.write(addr, struct.pack("<H", val))

    def read_bytes(self, addr: int, size: int) -> bytes | None:
        self.read_calls += 1
        out = bytearray(size)
        for i in range(size):
            if (addr + i) not in self.mem:
                return None
            out[i] = self.mem[addr + i]
        return bytes(out)


class _DummyLoc:
    def resolve(self, key: str) -> str:
        return key

    def resolve_template(self, key: str, variables: dict[str, str] | None = None) -> str:
        return key


def _write_valid_pe(mem: _SparseMemReader, schema: dict) -> None:
    pe = schema["pe"]
    b = mem.base
    mem.write(b, b"\x00" * 0x200)
    mem.write(b, b"MZ")
    mem.write_u32(b + 0x3C, 0x80)
    mem.write(b + 0x80, b"PE\x00\x00")
    mem.write_u16(b + 0x80 + 4, 0x8664)
    mem.write_u32(b + 0x80 + 8, parse_int(pe["time_date_stamp"]))
    mem.write_u16(b + 0x80 + 24, 0x20B)
    mem.write_u32(b + 0x80 + 24 + 16, parse_int(pe["entry_point_rva"]))
    mem.write_u32(b + 0x80 + 24 + 56, parse_int(pe["size_of_image"]))


def _write_std_string_sso(mem: _SparseMemReader, addr: int, text: str) -> None:
    raw = text.encode("utf-8")
    buf = raw + b"\x00" * (16 - len(raw))
    mem.write(addr, buf)
    mem.write_u64(addr + 0x10, len(raw))
    mem.write_u64(addr + 0x18, 15)


class TestLotto11V10Release(unittest.TestCase):
    def test_empire_creation_categories_view_and_smart_escape(self) -> None:
        win = WindowSnapshot(
            name="customize_species_view",
            template_name="customize_species.gui",
            address=0x5000,
            source="customize_species_view",
            visible=True,
            enabled=True,
            active=True,
            z_index=20,
            widgets=(
                _w("species_portrait", WidgetKind.BUTTON, "", x=100, y=100),
                _w("species_traits", WidgetKind.BUTTON, "Tratti", x=100, y=140),
                _w("empire_origin", WidgetKind.BUTTON, "Origine", x=100, y=180),
                _w("empire_ethics_and_government", WidgetKind.BUTTON, "Governo ed Etiche", x=100, y=220),
                _w("save", WidgetKind.BUTTON, "Salva", x=800, y=700),
                _w("back", WidgetKind.BUTTON, "Indietro", x=100, y=700),
                _w("points_left", WidgetKind.TEXT, "Punti tratto rimanenti: 2", x=400, y=100),
                _w("icon_junk", WidgetKind.TEXT, "|1 100", x=400, y=130),
            ),
        )
        self.assertTrue(is_empire_creation_window(win))
        view = build_virtual_view(_snap(win))
        assert view is not None
        self.assertEqual(view.view_id, "empire_creation")
        self.assertEqual(view.subtitle, "Menu Categorie Impero")
        labels = [i.label for i in view.items]
        self.assertIn("Aspetto Specie", labels)
        self.assertIn("Governo ed Etiche", labels)
        self.assertIn("Punti tratto rimanenti: 2", labels)
        self.assertIn("100", labels)
        self.assertNotIn("|1 100", labels)
        self.assertIn("ec:action:save", [i.item_id for i in view.items])
        self.assertIn("ec:action:back", [i.item_id for i in view.items])

        summary = format_empire_creation_summary(view)
        self.assertIn("Punti tratto rimanenti: 2", summary)

        sink = _Sink()
        ex = _Exec()
        ctrl = AccessibilityController(provider=_FakeProvider(_snap(win)), executor=ex, speech=SpeechPipeline(sink=sink))
        ctrl.poll_once()
        self.assertTrue(ctrl.go_back())
        self.assertEqual(ex.clicks[-1], (100, 700))
        ctx_help = build_context_help_view(view)
        self.assertIn("Creazione Impero", ctx_help.title)

    def test_empire_creation_editor_and_gamesetup_routing(self) -> None:
        editor_win = WindowSnapshot(
            name="game_setup",
            template_name="game_setup",
            address=0x6000,
            source="game_setup",
            visible=True,
            enabled=True,
            active=True,
            z_index=25,
            widgets=(
                _w("species_name", WidgetKind.EDITBOX, "Umani", x=200, y=100),
                _w("species_plural", WidgetKind.EDITBOX, "Umani", x=200, y=140),
                _w("randomize_species_name", WidgetKind.BUTTON, "", x=350, y=100),
                _w("apply_and_close", WidgetKind.BUTTON, "Applica e Chiudi", x=500, y=500),
                _w("back", WidgetKind.BUTTON, "Indietro", x=100, y=500),
                _w("hint", WidgetKind.TEXT, "Inserisci nome della specie", x=200, y=60),
            ),
        )
        self.assertTrue(is_empire_creation_window(editor_win))
        view = build_virtual_view(_snap(editor_win))
        assert view is not None
        self.assertEqual(view.view_id, "empire_creation")
        self.assertEqual(view.subtitle, "Editor Singola Sezione")
        self.assertIn("Campi di Testo", view.sections)
        self.assertIn("ec:action:apply", [i.item_id for i in view.items])
        self.assertIn("Nome Specie: Umani", format_empire_creation_summary(view))

        # Standard Empire Selection page MUST stay on game_setup_view.
        normal_setup = WindowSnapshot(
            name="game_setup",
            template_name="game_setup",
            address=0x6100,
            source="game_setup",
            visible=True,
            enabled=True,
            active=True,
            z_index=20,
            widgets=(
                _w("play_btn", WidgetKind.BUTTON, "Gioca", x=800, y=700),
                _w("general_tab", WidgetKind.BUTTON, "Impostazioni generali", x=200, y=100),
                _w("title", WidgetKind.TEXT, "Dettagli Partita", x=400, y=50),
            ),
        )
        self.assertFalse(is_empire_creation_window(normal_setup))
        normal_view = build_virtual_view(_snap(normal_setup))
        assert normal_view is not None
        self.assertEqual(normal_view.view_id, "game_setup")

    def test_dlc_compatibility_matrix_and_checksum_guarantee(self) -> None:
        ids = {e.dlc_id for e in DLC_COMPATIBILITY_MATRIX}
        self.assertIn("base_4_6_2", ids)
        self.assertIn("dlc014_utopia", ids)
        self.assertIn("dlc016_synthetic_dawn", ids)
        self.assertIn("dlc013_horizon_signal", ids)
        self.assertIn("dlc002_arachnoid", ids)
        self.assertIn("federations", ids)
        self.assertIn("nemesis", ids)
        self.assertIn("overlord", ids)
        self.assertIn("galactic_paragons", ids)
        self.assertIn("PROCESS_VM_READ", CHECKSUM_GUARANTEE_IT)
        self.assertIn("checksum_manifest.txt", CHECKSUM_GUARANTEE_IT)
        self.assertIn("Multiplayer", CHECKSUM_GUARANTEE_IT)
        mod_map = {m.workshop_id: m.status for m in MOD_COMPATIBILITY_MATRIX}
        self.assertEqual(mod_map["2611194666"], "verified_recommended")
        self.assertEqual(mod_map["2184749828"], "not_needed_obsolete")
        summary = format_compatibility_summary()
        self.assertIn(SUPPORTED_GAME_VERSION, summary)

    def test_oldgui_single_read_flags_and_sidebar_cache(self) -> None:
        schema = load_oldgui_schema()
        mem = _SparseMemReader()
        _write_valid_pe(mem, schema)
        gui_ptr = 0x20000000
        obj_ptr = 0x20001000
        rdata_vt = mem.base + parse_int(schema["pe"]["rdata_rva"]) + 0x100
        mem.write(obj_ptr, b"\x00" * 0x50)
        mem.write_u64(obj_ptr, rdata_vt)
        mem.write(obj_ptr + 0x08, b"\x00")
        mem.write(obj_ptr + 0x09, b"\x01")
        mem.write(obj_ptr + 0x12, b"\x00")
        mem.write(obj_ptr + 0x15, b"\x01")
        mem.write_u64(obj_ptr + 0x40, gui_ptr)

        prov = OldGuiMemoryProvider(reader=mem, schema=schema, skip_hidden_subtrees=True)
        flags = prov._read_gui_object_flags(obj_ptr, gui_ptr, mem.base)
        self.assertEqual(flags, (False, True, False, True))
        self.assertEqual(mem.read_calls, 1)

        # Fail-closed when owner gui does not match
        mem.write_u64(obj_ptr + 0x40, gui_ptr + 0x10)
        self.assertIsNone(prov._read_gui_object_flags(obj_ptr, gui_ptr, mem.base))

        # Sidebar cache invalidated cleanly on _invalidate_cache()
        fake_btn = _w("government_button", WidgetKind.BUTTON, "Governo")
        prov._sidebar_cache = ((4242, mem.base, 0x30000000), (fake_btn,))
        prov._invalidate_cache()
        self.assertIsNone(prov._sidebar_cache)

    def test_galaxy_reader_bulk_fleet_pool_and_pool_cache(self) -> None:
        schema = load_oldgui_schema()
        gcfg = schema["galaxy"]
        mem = _SparseMemReader()
        _write_valid_pe(mem, schema)
        b = mem.base
        grva = gcfg["globals_rva"]
        pcfg = gcfg["pool"]
        stride = parse_int(pcfg["slot_stride"])
        obj_off = parse_int(pcfg["slot_obj_ptr"])

        gs_ptr = 0x30000000
        players_ptr = 0x30001000
        fleet_pool = 0x30002000
        slots_base = 0x30003000
        fleet_obj = 0x30004000
        capacity = 64

        mem.write_u64(b + parse_int(grva["g_pGameState"]), gs_ptr)
        mem.write_u64(gs_ptr + parse_int(gcfg["gamestate"]["players_ptr"]), players_ptr)
        mem.write_i32(gs_ptr + parse_int(gcfg["gamestate"]["players_count"]), 1)
        mem.write_u32(players_ptr + parse_int(gcfg["gamestate"]["player_country_id"]), 7)

        mem.write_u64(b + parse_int(grva["fleet_pool"]), fleet_pool)
        mem.write_u64(fleet_pool + parse_int(pcfg["slots_ptr"]), slots_base)
        mem.write_u32(fleet_pool + parse_int(pcfg["capacity"]), capacity)
        mem.write(slots_base, b"\x00" * (capacity * stride))
        mem.write_u64(slots_base + obj_off + 3 * stride, fleet_obj)

        fcfg = gcfg["fleet"]
        mem.write_u32(fleet_obj + parse_int(fcfg["owner_country_id"]), 7)
        mem.write_u32(fleet_obj + parse_int(fcfg["id"]), 3)
        mem.write_u32(fleet_obj + parse_int(fcfg["current_system_id"]), 0xFFFFFFFF)
        mem.write_i32(fleet_obj + parse_int(fcfg["in_combat"]), 1)
        loc_base = fleet_obj + parse_int(fcfg["loc_string_base"])
        lcfg = gcfg["loc_string"]
        _write_std_string_sso(mem, loc_base + parse_int(lcfg["key_std_string"]), "Prima Flotta")
        mem.write_u64(loc_base + parse_int(lcfg["vars_ptr"]), 0)
        mem.write_i32(loc_base + parse_int(lcfg["vars_count"]), 0)

        gp = GalaxyMemoryProvider(reader=mem, schema=schema, localisation=_DummyLoc())
        res = gp.read_player_fleets_status()
        self.assertEqual(len(res.fleets), 1)
        self.assertEqual(res.fleets[0].name, "Prima Flotta")
        self.assertTrue(res.fleets[0].in_combat)
        # Bulk read MUST perform dramatically fewer reads than capacity (64 slots)
        self.assertLess(mem.read_calls, 30)

        # Verify per-call pool_cache avoids re-reading pool pointer/slots/capacity
        pool_cache: dict[int, tuple[int, int]] = {}
        before = mem.read_calls
        _ = gp._pool_lookup(b, parse_int(grva["fleet_pool"]), 3, gcfg, pool_cache)
        mid = mem.read_calls
        _ = gp._pool_lookup(b, parse_int(grva["fleet_pool"]), 3, gcfg, pool_cache)
        after = mem.read_calls
        self.assertEqual(mid - before, 4)
        self.assertEqual(after - mid, 1)

    def test_popup_dialog_view_and_escape_decline(self) -> None:
        win = WindowSnapshot(
            name="popup_dialog",
            template_name="popup_dialog_zorder",
            address=0x9000,
            source="popup_dialog",
            visible=True,
            enabled=True,
            active=True,
            z_index=307,
            widgets=(
                _w("DeclineButton", WidgetKind.BUTTON, "Annulla", x=550, y=420, cpath="popup_dialog/DeclineButton"),
                _w("AgreeButton", WidgetKind.BUTTON, "Torna al Menu", x=730, y=420, cpath="popup_dialog/AgreeButton"),
                _w("title", WidgetKind.TEXT, "Torna al Menu Principale", x=640, y=280, cpath="popup_dialog/title"),
                _w("description", WidgetKind.TEXT, "Vuoi arrenderti e tornare al menu principale?", x=640, y=340, cpath="popup_dialog/description"),
            ),
        )
        view = build_virtual_view(_snap(win))
        assert view is not None
        self.assertEqual(view.view_id, "popup_dialog")
        self.assertEqual(view.title, "Torna al Menu Principale")
        self.assertEqual([i.item_id for i in view.items], ["popup:description", "popup:decline", "popup:agree"])
        summary = format_popup_dialog_summary(view)
        self.assertIn("Torna al Menu Principale", summary)
        self.assertIn("Vuoi arrenderti e tornare al menu principale?", summary)
        self.assertIn("Annulla", summary)
        self.assertIn("Torna al Menu", summary)

        sink = _Sink()
        ex = _Exec()
        ctrl = AccessibilityController(provider=_FakeProvider(_snap(win)), executor=ex, speech=SpeechPipeline(sink=sink))
        ctrl.poll_once()
        self.assertTrue(ctrl.go_back())
        self.assertEqual(ex.clicks[-1], (550, 420))
        ctx_help = build_context_help_view(view)
        self.assertIn("Finestra di Conferma", ctx_help.title)

    def test_v10_manuals_version_and_governance(self) -> None:
        self.assertRegex(ADDON_VERSION, r"^1\.\d+\.\d+$")
        manifest = (_REPO_ROOT / "addon" / "manifest.ini").read_text(encoding="utf-8")
        self.assertIn(f"version = {ADDON_VERSION}", manifest)

        it_doc = (_REPO_ROOT / "addon" / "doc" / "it" / "readme.html").read_text(encoding="utf-8")
        en_doc = (_REPO_ROOT / "addon" / "doc" / "en" / "readme.html").read_text(encoding="utf-8")
        readme = (_REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("1.0.0", it_doc)
        self.assertIn("Creazione Impero", it_doc)
        self.assertIn("checksum", it_doc.lower())
        self.assertIn("1.0.0", en_doc)
        self.assertIn("Custom Empire", en_doc)
        self.assertIn("checksum", en_doc.lower())
        self.assertIn("1.0.0", readme)

        router = _REPO_ROOT / "addon" / "appModules" / "stellaris.py"
        self.assertLessEqual(len(router.read_text(encoding="utf-8").splitlines()), 250)

        # Zero WriteProcessMemory anywhere in addon/
        for py_file in (_REPO_ROOT / "addon").rglob("*.py"):
            txt = py_file.read_text(encoding="utf-8")
            self.assertNotIn("WriteProcessMemory", txt, f"WriteProcessMemory found in {py_file}")

        # AST-Purity across ALL modules in stellaris_core/
        for py_file in (_APPMODULES / "stellaris_core").rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for a in node.names:
                        self.assertNotIn(a.name.split(".")[0], {"ctypes", "stellaris_platform", "wx", "api"}, str(py_file))
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotIn(node.module.split(".")[0], {"ctypes", "stellaris_platform", "wx", "api"}, str(py_file))

        # UTF-8 without BOM & CRLF on all Lotto 11 files
        for rel in (
            "addon/appModules/stellaris_core/views/empire_creation_view.py",
            "addon/appModules/stellaris_core/views/popup_dialog_view.py",
            "addon/appModules/stellaris_core/dlc_compat.py",
            "addon/appModules/stellaris_core/views/builder.py",
            "addon/appModules/stellaris_core/controller.py",
            "addon/appModules/stellaris_core/help_catalog.py",
            "addon/appModules/stellaris_core/version.py",
            "addon/appModules/stellaris_platform/oldgui_reader.py",
            "addon/appModules/stellaris_platform/galaxy_reader.py",
            "addon/manifest.ini",
            "addon/doc/it/readme.html",
            "addon/doc/en/readme.html",
            "README.md",
            "tests/test_lotto11_v10_release.py",
        ):
            raw = (_REPO_ROOT / rel).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM in {rel}")
            self.assertNotIn(b"\n", raw.replace(b"\r\n", b""), f"Non-CRLF in {rel}")


if __name__ == "__main__":
    unittest.main()
