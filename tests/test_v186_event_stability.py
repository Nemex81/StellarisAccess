"""Regression tests for v1.8.6 event_window anti-flicker, console warning, and Z-order retry."""

from __future__ import annotations

import pathlib
import struct
import sys
import unittest
from unittest.mock import patch

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

from stellaris_core import i18n
from stellaris_core.models import (
    GuiRect,
    RawWidgetNode,
    ScreenPoint,
    WidgetKind,
    WindowSnapshot,
)
from stellaris_core.views.models import VirtualItem, VirtualItemKind, VirtualView
from stellaris_core.window_readout import announce_view_change, format_window_readout
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider, load_oldgui_schema, parse_int


def _event_view(title: str = "Fazione Fondata", desc: str = "Una nuova fazione.", opt: str = "OK") -> VirtualView:
    return VirtualView(
        view_id="event_window",
        title="Evento",
        subtitle=title,
        sections=("Testo Evento", "Opzioni"),
        items=(
            VirtualItem("event:title", "Titolo", title, VirtualItemKind.TEXT, True, None, False, "Testo Evento", None),
            VirtualItem("event:desc", "Descrizione", desc, VirtualItemKind.TEXT, True, None, False, "Testo Evento", None),
            VirtualItem("event:opt:0", opt, "", VirtualItemKind.BUTTON, True, None, False, "Opzioni", ScreenPoint(768, 604)),
        ),
        escape_closes=False,
    )


class _DummySpeech:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def say(self, text: str, **_kw) -> None:
        self.calls.append(text)


class _DummyTelemetry:
    def __init__(self) -> None:
        self.events: list[tuple[str, str]] = []

    def record_event(self, kind: str, detail: str) -> None:
        self.events.append((kind, detail))


class _DummyHistory:
    def __init__(self) -> None:
        self.records: list[tuple[str, str, float]] = []

    def record(self, kind: str, msg: str, ts: float) -> None:
        self.records.append((kind, msg, ts))


class _DummyCtrl:
    def __init__(self) -> None:
        self.now = 100.0
        self._last_console_open = False
        self._speech = _DummySpeech()
        self._telemetry = _DummyTelemetry()
        self._feed_history = _DummyHistory()
        self._settings = None
        self._nav = None

    def _clock(self) -> float:
        return self.now


class _FakeMemReader:
    def __init__(self) -> None:
        self.u64_map: dict[int, int] = {}
        self.u8_map: dict[int, int] = {}

    def read_bytes(self, addr: int, size: int) -> bytes | None:
        if size == 8 and addr in self.u64_map:
            return struct.pack("<Q", self.u64_map[addr])
        if size == 1 and addr in self.u8_map:
            return struct.pack("<B", self.u8_map[addr])
        return None


class TestV186EventStability(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_event_readout_includes_console_warning_it_and_en(self) -> None:
        ctrl = _DummyCtrl()
        ev = _event_view()

        i18n.set_language("it")
        msg_no_console = format_window_readout(ctrl, ev, console_open=False)
        self.assertNotIn("console di debug aperta", msg_no_console.lower())
        msg_console_it = format_window_readout(ctrl, ev, console_open=True)
        self.assertIn("console di debug aperta", msg_console_it.lower())
        self.assertIn("backslash o escape", msg_console_it.lower())

        i18n.set_language("en")
        msg_console_en = format_window_readout(ctrl, ev, console_open=True)
        self.assertIn("debug console is open", msg_console_en.lower())
        self.assertIn("backslash or escape", msg_console_en.lower())

    def test_announce_view_change_deduplicates_event_flicker_within_window(self) -> None:
        i18n.set_language("it")
        ctrl = _DummyCtrl()
        ev1 = _event_view("Fazione Fondata", "Testo A", "OK")
        ev2 = _event_view("Nuovo Contatto", "Testo B", "Saluta")

        announce_view_change(ctrl, ev1, console_open=False)
        self.assertEqual(len(ctrl._speech.calls), 1)

        # Same event reappearing after a flicker within 2.5s -> suppressed
        ctrl.now = 101.2
        announce_view_change(ctrl, ev1, console_open=False)
        self.assertEqual(len(ctrl._speech.calls), 1)
        self.assertEqual(len(ctrl._telemetry.events), 1)

        # Different event within 2.5s -> announced immediately
        ctrl.now = 101.4
        announce_view_change(ctrl, ev2, console_open=False)
        self.assertEqual(len(ctrl._speech.calls), 2)
        self.assertIn("Nuovo Contatto", ctrl._speech.calls[-1])

        # Same event again after >= 2.5s -> announced
        ctrl.now = 104.5
        announce_view_change(ctrl, ev2, console_open=False)
        self.assertEqual(len(ctrl._speech.calls), 3)

    def test_event_window_cached_pointer_fallback_is_fail_closed(self) -> None:
        schema = load_oldgui_schema()
        reader = _FakeMemReader()
        prov = OldGuiMemoryProvider(reader=reader, schema=schema)
        mod_base = 0x140000000
        vt_btn = mod_base + parse_int(schema["vtables_rva"]["CButton"])
        vis_off = parse_int(schema["cgui_object"]["visible"])
        opt_addr = 0x200001000

        btn_node = RawWidgetNode(
            address=opt_addr,
            name="event_option_button_0",
            kind=WidgetKind.BUTTON,
            text="OK",
            visible=True,
            enabled=True,
            transparent=False,
            checked=None,
            focused=False,
            covered=False,
            z_index=300,
            rect=GuiRect(700, 580, 120, 32, ScreenPoint(760, 596)),
            container_path="event_window/options",
        )
        cached_snap = WindowSnapshot(
            name="event_window",
            template_name="interface/eventwindow.gui",
            address=opt_addr,
            source="event_window",
            visible=True,
            enabled=True,
            active=False,
            z_index=300,
            widgets=(btn_node,),
        )
        prov._last_event_cache = (8504, (opt_addr,), cached_snap)
        reader.u64_map[opt_addr] = vt_btn
        reader.u8_map[opt_addr + vis_off] = 1

        with patch("stellaris_platform.oldgui_reader.read_carray_ptrs", return_value=[]):
            res_alive = prov._read_event_window(
                gui_ptr=0x100000,
                module_base=mod_base,
                viewport=None,
                focused_addr=0,
                zmap={},
                ordered_z_owners=[],
                raw_nodes=None,
                pid=8504,
            )
        self.assertIsNotNone(res_alive)
        self.assertEqual(res_alive.name, "event_window")

        # As soon as the button becomes hidden (visible == 0), cache is cleared and None returned
        reader.u8_map[opt_addr + vis_off] = 0
        with patch("stellaris_platform.oldgui_reader.read_carray_ptrs", return_value=[]):
            res_closed = prov._read_event_window(
                gui_ptr=0x100000,
                module_base=mod_base,
                viewport=None,
                focused_addr=0,
                zmap={},
                ordered_z_owners=[],
                raw_nodes=None,
                pid=8504,
            )
        self.assertIsNone(res_closed)
        self.assertIsNone(prov._last_event_cache)

    def test_zorder_read_retries_on_empty_first_frame(self) -> None:
        schema = load_oldgui_schema()
        reader = _FakeMemReader()
        prov = OldGuiMemoryProvider(reader=reader, schema=schema)
        mod_base = 0x140000000
        owner = 0x200002000
        node_ptr = 0x200003000
        owner_off = parse_int(schema["cgraphics_object"]["owner_gui_object"])
        rdata_rva = parse_int(schema["pe"]["rdata_rva"])
        vt_in_rdata = mod_base + rdata_rva + 0x100
        reader.u64_map[node_ptr + owner_off] = owner
        reader.u64_map[owner] = vt_in_rdata

        # Empty primary + secondary on attempt 0, populated primary on attempt 1
        seq = [[], [], [node_ptr], []]
        with patch("stellaris_platform.oldgui_reader.read_carray_ptrs", side_effect=seq) as m_read, patch(
            "stellaris_platform.oldgui_reader.time.sleep"
        ):
            zmap, owners, _vts = prov._read_zorder_map_with_vtables(0x100000, mod_base)
        self.assertEqual(owners, [owner])
        self.assertEqual(zmap[owner], 0)
        self.assertEqual(m_read.call_count, 4)


if __name__ == "__main__":
    unittest.main()
