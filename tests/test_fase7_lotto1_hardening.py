"""Unit tests for Fase 7 Lotto 1: telemetry anti-flood, event option_button fallback, popup tail, rename priority."""

from __future__ import annotations

import pathlib
import struct
import sys
import unittest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

from stellaris_core.models import (
    GuiRect,
    ProviderStatus,
    RawWidgetNode,
    ScreenPoint,
    WidgetKind,
    WindowSnapshot,
)
from stellaris_core.telemetry import TelemetryRecorder
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider, load_oldgui_schema, parse_int


class _RecordingLogger:
    def __init__(self) -> None:
        self.infos: list[tuple[str, str]] = []
        self.warnings: list[tuple[str, str]] = []
        self.errors: list[tuple[str, str]] = []
        self.debugs: list[tuple[str, str]] = []

    @property
    def level_name(self) -> str:
        return "light"

    @property
    def log_file_path(self):
        return None

    def is_debug(self) -> bool:
        return False

    def toggle_level(self) -> str:
        return "light"

    def log_info(self, category: str, message: str) -> None:
        self.infos.append((category, message))

    def log_warning(self, category: str, message: str) -> None:
        self.warnings.append((category, message))

    def log_error(self, category: str, message: str, *, exc_info: bool = False) -> None:
        self.errors.append((category, message))

    def log_debug(self, category: str, message: str) -> None:
        self.debugs.append((category, message))


class _FakeStdStringReader:
    def __init__(self, vt_map: dict[int, int], type_names: dict[int, str], texts: dict[int, str] | None = None) -> None:
        self.vt_map = vt_map
        self.type_names = type_names
        self.texts = texts or {}
        self._heap: dict[int, bytes] = {}
        self._next_heap = 0x50000000

    def _pack_std_string(self, value: str) -> bytes:
        raw = value.encode("utf-8")
        if len(raw) <= 15:
            return raw.ljust(16, b"\x00") + struct.pack("<QQ", len(raw), 15)
        hp = self._next_heap
        self._next_heap += 0x100
        self._heap[hp] = raw + b"\x00"
        return struct.pack("<QQQQ", hp, 0, len(raw), len(raw))

    def read_bytes(self, addr: int, size: int) -> bytes | None:
        for hp, data in self._heap.items():
            if hp <= addr < hp + len(data) and (addr - hp + size) <= len(data):
                off = addr - hp
                return data[off : off + size]
        if size == 8:
            if addr in self.vt_map:
                return struct.pack("<Q", self.vt_map[addr])
            if (addr - 0x38) in self.type_names:
                return struct.pack("<Q", addr - 0x38 + 0x100000)
        if size == 1:
            return b"\x01"
        if size == 32:
            owner = addr - 0x48 - 0x100000
            if owner in self.type_names:
                return self._pack_std_string(self.type_names[owner])
        return None


def _make_node(addr: int, name: str, kind: WidgetKind, text: str = "", z: int = 10, path: str = "event_window") -> RawWidgetNode:
    return RawWidgetNode(
        address=addr,
        name=name,
        kind=kind,
        text=text,
        visible=True,
        enabled=True,
        transparent=False,
        checked=None,
        focused=False,
        covered=False,
        z_index=z,
        rect=GuiRect(100, 100, 120, 30, ScreenPoint(160, 115)),
        container_path=path,
    )


class TestFase7Lotto1Hardening(unittest.TestCase):
    def test_telemetry_suppresses_detached_warning_flood_and_recovers(self) -> None:
        now = [100.0]
        logger = _RecordingLogger()
        rec = TelemetryRecorder(logger=logger, clock_fn=lambda: now[0], non_ready_heartbeat_sec=60.0)

        for _ in range(100):
            rec.record_poll(0.1, ProviderStatus.DETACHED, "", 0)
            now[0] += 0.2

        self.assertEqual(len(logger.warnings), 1)
        self.assertIn("status=detached", logger.warnings[0][1])
        self.assertEqual(rec._polls_total, 100)

        # Advance past heartbeat interval -> emits exactly one heartbeat with suppressed count.
        now[0] += 60.0
        rec.record_poll(0.1, ProviderStatus.DETACHED, "", 0)
        self.assertEqual(len(logger.warnings), 2)
        self.assertIn("suppressed=99", logger.warnings[1][1])

        # Status change (DETACHED -> READ_ERROR) emits immediately.
        rec.record_poll(0.2, ProviderStatus.READ_ERROR, "", 0)
        self.assertEqual(len(logger.warnings), 3)
        self.assertIn("status=read_error", logger.warnings[2][1])

        # Recovery back to READY logs one INFO record and resets suppression state.
        rec.record_poll(12.0, ProviderStatus.READY, "maingui", 20)
        self.assertEqual(len(logger.infos), 1)
        self.assertIn("recovered_to_ready previous=read_error", logger.infos[0][1])

        # Next DETACHED transition logs again immediately.
        rec.record_poll(0.1, ProviderStatus.DETACHED, "", 0)
        self.assertEqual(len(logger.warnings), 4)

    def test_event_window_alt_fallback_enclave_with_anchor(self) -> None:
        schema = load_oldgui_schema()
        base = 0x140000000
        vt_btn = base + parse_int(schema["vtables_rva"]["CButton"])
        vt_txt = base + parse_int(schema["vtables_rva"]["CInstantTextBox"])

        a_alien = 0x20001000
        a_opt1 = 0x20002000
        a_confirm = 0x20003000
        vt_map = {a_alien: vt_txt, a_opt1: vt_btn, a_confirm: vt_btn}
        names = {a_alien: "alien_message", a_opt1: "option_button", a_confirm: "confirm_button"}
        reader = _FakeStdStringReader(vt_map, names)
        prov = OldGuiMemoryProvider(reader=reader, schema=schema, skip_hidden_subtrees=True)

        # Force empty CGui root_objects_array so fallback Z-order path runs.
        def fake_read_entry(widget_ptr, widget_name, kind, **_kw):
            txt = "Benvenuti all'Enclave Curatore." if widget_ptr == a_alien else ("Chiediamo aiuto" if widget_ptr == a_opt1 else "Conferma")
            return _make_node(widget_ptr, widget_name, kind, text=txt, z=50)

        prov._read_widget_entry = fake_read_entry  # type: ignore[method-assign]
        res = prov._read_event_window(
            gui_ptr=0x30000000,
            module_base=base,
            viewport=None,
            focused_addr=0,
            zmap={a_alien: 48, a_opt1: 49, a_confirm: 50},
            ordered_z_owners=[a_alien, a_opt1, a_confirm],
            raw_nodes=None,
            owner_vtables=vt_map,
            pid=1234,
        )
        self.assertIsNotNone(res)
        self.assertEqual(res.name, "event_window")
        w_names = {w.name for w in res.widgets}
        self.assertIn("option_button", w_names)
        self.assertIn("alien_message", w_names)
        self.assertIn("confirm_button", w_names)

    def test_event_window_alt_fallback_leader_recruitment(self) -> None:
        schema = load_oldgui_schema()
        base = 0x140000000
        vt_btn = base + parse_int(schema["vtables_rva"]["CButton"])

        a_hire = 0x20010000
        a_dismiss = 0x20011000
        vt_map = {a_hire: vt_btn, a_dismiss: vt_btn}
        names = {a_hire: "hire_leader_button", a_dismiss: "dismiss_leader_button"}
        reader = _FakeStdStringReader(vt_map, names)
        prov = OldGuiMemoryProvider(reader=reader, schema=schema, skip_hidden_subtrees=True)
        prov._read_widget_entry = lambda widget_ptr, widget_name, kind, **_kw: _make_node(widget_ptr, widget_name, kind, text=widget_name, z=60)  # type: ignore[method-assign]

        res = prov._read_event_window(
            gui_ptr=0x30000000,
            module_base=base,
            viewport=None,
            focused_addr=0,
            zmap={a_hire: 60, a_dismiss: 61},
            ordered_z_owners=[a_hire, a_dismiss],
            raw_nodes=None,
            owner_vtables=vt_map,
            pid=1234,
        )
        self.assertIsNotNone(res)
        self.assertEqual({w.name for w in res.widgets}, {"hire_leader_button", "dismiss_leader_button"})

    def test_event_window_alt_fallback_rejects_unanchored_option_button(self) -> None:
        schema = load_oldgui_schema()
        base = 0x140000000
        vt_btn = base + parse_int(schema["vtables_rva"]["CButton"])

        a_opt = 0x20020000
        vt_map = {a_opt: vt_btn}
        names = {a_opt: "option_button"}
        reader = _FakeStdStringReader(vt_map, names)
        prov = OldGuiMemoryProvider(reader=reader, schema=schema, skip_hidden_subtrees=True)
        prov._read_widget_entry = lambda widget_ptr, widget_name, kind, **_kw: _make_node(widget_ptr, widget_name, kind, text="Generico", z=10)  # type: ignore[method-assign]

        res = prov._read_event_window(
            gui_ptr=0x30000000,
            module_base=base,
            viewport=None,
            focused_addr=0,
            zmap={a_opt: 10},
            ordered_z_owners=[a_opt],
            raw_nodes=None,
            owner_vtables=vt_map,
            pid=1234,
        )
        self.assertIsNone(res)

    def test_popup_dialog_scans_extended_tail_beyond_40(self) -> None:
        schema = load_oldgui_schema()
        base = 0x140000000
        vt_btn = base + parse_int(schema["vtables_rva"]["CButton"])

        # Place popup AgreeButton at index 10 of 70 (beyond last 40, inside last 80).
        owners = [0x21000000 + i * 0x100 for i in range(70)]
        target = owners[10]
        vt_map = {o: vt_btn for o in owners}
        names = {o: "dummy_btn" for o in owners}
        names[target] = "AgreeButton"
        reader = _FakeStdStringReader(vt_map, names)
        prov = OldGuiMemoryProvider(reader=reader, schema=schema, skip_hidden_subtrees=True)
        prov._read_widget_entry = lambda widget_ptr, widget_name, kind, **_kw: _make_node(widget_ptr, widget_name, kind, text="Accetta", z=70, path=f"popup_dialog/{widget_name}")  # type: ignore[method-assign]

        res = prov._read_popup_dialog_window(
            ordered_z_owners=owners,
            gui_ptr=0x30000000,
            module_base=base,
            viewport=None,
            focused_addr=0,
            zmap={o: idx for idx, o in enumerate(owners)},
            owner_vtables=vt_map,
        )
        self.assertIsNotNone(res)
        self.assertEqual(res.name, "popup_dialog")
        self.assertTrue(any(w.name == "AgreeButton" for w in res.widgets))

    def test_rename_dialog_dynamic_overlay_gets_tier3_priority(self) -> None:
        schema = load_oldgui_schema()
        prov = OldGuiMemoryProvider(reader=_FakeStdStringReader({}, {}), schema=schema, skip_hidden_subtrees=True)
        planet = WindowSnapshot("planet_view", "interface/planet_view.gui", 0x1000, "planet_view", True, True, False, 50, ())
        rename = WindowSnapshot("rename_dialog", "interface/rename_dialog.gui", 0x2000, "dynamic_overlay", True, True, False, 40, ())

        active_name, updated = prov._apply_active_and_coverage([planet, rename])
        self.assertEqual(active_name, "rename_dialog")
        by_name = {w.name: w for w in updated}
        self.assertTrue(by_name["rename_dialog"].active)
        self.assertFalse(by_name["planet_view"].active)


if __name__ == "__main__":
    unittest.main()
