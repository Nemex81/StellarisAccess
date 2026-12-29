"""Unit tests for Fase 8 Lotto 8: CMessage HUD notifications, message_types index, and anti-spam IDs."""

from __future__ import annotations

import pathlib
import struct
import sys
import tempfile
import unittest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

from stellaris_core import i18n
from stellaris_core.announcement_feed import FeedDiffTracker
from stellaris_core.views.models import VirtualItem, VirtualItemKind, VirtualView
from stellaris_platform.localisation_loader import StellarisLocalisationResolver
from stellaris_platform.message_reader import (
    find_cmessage_for_button,
    load_message_types_index,
    read_cmessage_data,
    read_hud_message_label,
    read_sibling_message_icon_sprite,
)
from stellaris_core.models import GuiRect, RawWidgetNode, ScreenPoint, WidgetKind, WindowSnapshot
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider
from stellaris_platform.oldgui_structures import load_oldgui_schema


class _FakeMem:
    """Minimal byte-addressable read-only memory fixture for CButton/CMessage tests."""

    def __init__(self) -> None:
        self._mem: dict[int, bytearray] = {}

    def put_bytes(self, addr: int, raw: bytes) -> None:
        buf = bytearray(raw)
        for i, b in enumerate(buf):
            self._mem[addr + i] = bytearray([b])

    def put_u32(self, addr: int, val: int) -> None:
        self.put_bytes(addr, struct.pack("<I", val & 0xFFFFFFFF))

    def put_u64(self, addr: int, val: int) -> None:
        self.put_bytes(addr, struct.pack("<Q", val & 0xFFFFFFFFFFFFFFFF))

    def put_std_string(self, addr: int, text: str, *, heap_addr: int | None = None) -> None:
        enc = text.encode("utf-8")
        if len(enc) < 16 and heap_addr is None:
            padded = enc + b"\x00" * (16 - len(enc))
            self.put_bytes(addr, padded)
            self.put_u64(addr + 16, len(enc))
            self.put_u64(addr + 24, 15)
        else:
            hp = heap_addr if heap_addr is not None else addr + 0x400
            self.put_bytes(hp, enc + b"\x00")
            self.put_u64(addr, hp)
            self.put_u64(addr + 16, len(enc))
            self.put_u64(addr + 24, max(16, len(enc)))

    def read_bytes(self, addr: int, size: int) -> bytes | None:
        out = bytearray(size)
        for i in range(size):
            b = self._mem.get(addr + i)
            out[i] = b[0] if b is not None else 0
        return bytes(out)


class TestHudMessageReader(unittest.TestCase):
    def setUp(self) -> None:
        i18n.set_language("it")
        self.schema = load_oldgui_schema()
        self.cfg = self.schema["widgets"]["hud_message"]

    def tearDown(self) -> None:
        i18n.set_language("it")

    def _build_fixture(
        self,
        *,
        observer_index: int = 0,
        wrong_owner_win: bool = False,
        cycle: bool = False,
        corrupt_count: bool = False,
    ) -> tuple[_FakeMem, int, int, int, int]:
        mem = _FakeMem()
        btn = 0x200000
        win = 0x300000
        cmsg = 0x400000
        mtype = 0x500000
        obs0 = 0x600000
        obs1 = 0x600100
        obs2 = 0x600200
        vars_arr = 0x700000

        # CButton parent window
        mem.put_u64(btn + 0x28, win)
        # Observer list
        nodes = [obs0, obs1, obs2]
        mem.put_u64(btn + 0xE8, nodes[0])
        mem.put_u32(btn + 0xF8, 0xFFFFFFFF if corrupt_count else len(nodes))
        for idx, n in enumerate(nodes):
            is_target = idx == observer_index
            delegate = (cmsg + 0xC08) if is_target else (0x800000 + idx * 0x100)
            mem.put_u64(n + 0x00, delegate)
            if cycle and idx == 1:
                mem.put_u64(n + 0x10, obs0)
            else:
                mem.put_u64(n + 0x10, nodes[idx + 1] if idx + 1 < len(nodes) else 0)

        # CMessage ownership pointer + CMessageType
        mem.put_u64(cmsg + 0xC00, 0x999999 if wrong_owner_win else win)
        mem.put_u64(cmsg + 0x18, mtype)
        mem.put_std_string(mtype + 0xF8, "CONSTRUCTION_MESSAGE_TYPE_TITLE", heap_addr=0x510000)
        mem.put_std_string(mtype + 0x80, "CONSTRUCTION_MESSAGE_TYPE", heap_addr=0x510100)
        mem.put_std_string(mtype + 0x20, "CONSTRUCTION_MESSAGE_TYPE", heap_addr=0x510200)
        mem.put_std_string(mtype + 0xC0, "GFX_message_other_construction", heap_addr=0x510300)

        # desc_key + extra_text + vars1 (one normal order, one reversed order)
        mem.put_std_string(cmsg + 0x30, "MESSAGE_CONSTRUCTION_DESC", heap_addr=0x410000)
        mem.put_std_string(cmsg + 0xA30, "§G+10% efficienza§!", heap_addr=0x410200)
        mem.put_u64(cmsg + 0x58, vars_arr)
        mem.put_u32(cmsg + 0x64, 2)
        mem.put_std_string(vars_arr + 0x18, "PLANET", heap_addr=0x710000)
        mem.put_std_string(vars_arr + 0x48, "Terra", heap_addr=0x710100)
        # Reversed order: value in A, token name in B
        mem.put_std_string(vars_arr + 0x68 + 0x18, "Sistema Sol", heap_addr=0x710200)
        mem.put_std_string(vars_arr + 0x68 + 0x48, "SYSTEM", heap_addr=0x710300)
        return mem, btn, win, cmsg, mtype

    def test_find_cmessage_happy_and_non_zero_observer(self) -> None:
        mem, btn, win, cmsg, _ = self._build_fixture(observer_index=0)
        self.assertEqual(find_cmessage_for_button(mem, btn, win, self.cfg), cmsg)
        mem2, btn2, win2, cmsg2, _ = self._build_fixture(observer_index=2)
        self.assertEqual(find_cmessage_for_button(mem2, btn2, win2, self.cfg), cmsg2)
        # Real 4.6.2 layout: CButton+0x28 holds cmsg+0x08 (embedded base) while cmsg+0xc00 holds CWindow*
        mem3, btn3, win3, cmsg3, _ = self._build_fixture(observer_index=0)
        mem3.put_u64(btn3 + 0x28, cmsg3 + 0x08)
        mem3.put_u64(cmsg3 + 0xC00, win3)
        self.assertEqual(find_cmessage_for_button(mem3, btn3, cmsg3 + 0x08, self.cfg), cmsg3)

    def test_find_cmessage_fail_closed_cases(self) -> None:
        mem, btn, win, _, _ = self._build_fixture(wrong_owner_win=True)
        self.assertIsNone(find_cmessage_for_button(mem, btn, win, self.cfg))
        mem_c, btn_c, win_c, _, _ = self._build_fixture(observer_index=2, cycle=True)
        self.assertIsNone(find_cmessage_for_button(mem_c, btn_c, win_c, self.cfg))
        mem_b, btn_b, win_b, _, _ = self._build_fixture(observer_index=2, corrupt_count=True)
        self.assertEqual(find_cmessage_for_button(mem_b, btn_b, win_b, self.cfg), 0x400000)
        self.assertIsNone(find_cmessage_for_button(mem, 0, win, self.cfg))
        self.assertIsNone(find_cmessage_for_button(mem, btn, 0, self.cfg))

    def test_read_cmessage_and_format_with_vars_and_sanitization(self) -> None:
        mem, btn, win, cmsg, _ = self._build_fixture()
        data = read_cmessage_data(mem, cmsg, self.cfg, max_len=256)
        self.assertIn("CONSTRUCTION_MESSAGE_TYPE_TITLE", data.title_keys)
        self.assertEqual(data.desc_key, "MESSAGE_CONSTRUCTION_DESC")
        self.assertEqual(data.icon_sprite, "GFX_message_other_construction")

        loc = StellarisLocalisationResolver(
            entries={
                "CONSTRUCTION_MESSAGE_TYPE_TITLE": "§YCostruzione completata§!",
                "MESSAGE_CONSTRUCTION_DESC": "£building£ Completata su $PLANET$ nel $SYSTEM$.",
            }
        )
        label = read_hud_message_label(mem, btn, [btn], 0, self.schema, loc, 1)
        self.assertIn("Costruzione completata", label)
        self.assertIn("Terra", label)
        self.assertIn("Sistema Sol", label)
        self.assertIn("+10% efficienza", label)
        self.assertNotIn("§", label)
        self.assertNotIn("£", label)
        self.assertNotIn("$PLANET$", label)
        self.assertNotIn("$SYSTEM$", label)

    def test_format_truncates_long_description_cleanly(self) -> None:
        long_desc = "Parola " * 60
        loc = StellarisLocalisationResolver(
            entries={
                "T_KEY": "Titolo",
                "D_KEY": long_desc,
            }
        )
        out = loc.format_hud_message(title_keys=("T_KEY",), desc_key="D_KEY")
        self.assertTrue(out.startswith("Titolo: "))
        self.assertTrue(out.endswith("..."))
        self.assertLessEqual(len(out), len("Titolo: ") + 185)

    def test_tier2_sibling_message_icon_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            mt_dir = root / "common" / "message_types"
            loc_dir = root / "localisation"
            mt_dir.mkdir(parents=True)
            loc_dir.mkdir(parents=True)
            (mt_dir / "00_message_types.txt").write_text(
                'message_type = {\n'
                '  key = "STARBASE_CONSTRUCTION_MESSAGE_TYPE"\n'
                '  icon = "GFX_message_other_construction_spaceport"\n'
                '  name = "MESSAGE_STARBASE_BUILT_TITLE"\n'
                '}\n',
                encoding="utf-8",
            )
            (loc_dir / "msgs_l_english.yml").write_text(
                'l_english:\n'
                ' MESSAGE_STARBASE_BUILT_TITLE:0 "Base Stellare completata"\n',
                encoding="utf-8",
            )

            mem, btn, win, _, _ = self._build_fixture(wrong_owner_win=True)
            # Sibling message_icon node right after button in Z-order
            icon_owner = 0x210000
            icon_tp = 0x220000
            gfx = 0x230000
            sp = 0x240000
            type_ptr_off = int(self.schema["cgui_object"]["type_ptr"], 16)
            mem.put_u64(icon_owner + 0x28, win)
            mem.put_u64(icon_owner + type_ptr_off, icon_tp)
            mem.put_std_string(icon_tp + 0x48, "message_icon")
            mem.put_u64(icon_owner + 0x188, gfx)
            sp_off = int(self.schema["cgraphics_object"]["sprite_type_ptr"], 16)
            mem.put_u64(gfx + sp_off, sp)
            mem.put_std_string(sp + 0x18, "GFX_message_other_construction_spaceport", heap_addr=0x250000)

            sprite = read_sibling_message_icon_sprite(mem, [btn, icon_owner], 0, win, self.schema)
            self.assertEqual(sprite, "GFX_message_other_construction_spaceport")

            loc = StellarisLocalisationResolver(search_dirs=[loc_dir])
            label = read_hud_message_label(mem, btn, [btn, icon_owner], 0, self.schema, loc, 3)
            self.assertEqual(label, "Base Stellare completata")

    def test_real_message_types_index_if_game_installed(self) -> None:
        mt_file = pathlib.Path(r"e:\SteamLibrary\steamapps\common\Stellaris\common\message_types\00_message_types.txt")
        if not mt_file.is_file():
            self.skipTest("Stellaris install not present")
        type_titles, icon_titles = load_message_types_index(
            [mt_file.parent.parent.parent / "localisation"]
        )
        self.assertGreaterEqual(len(type_titles), 400)
        self.assertEqual(type_titles["CONSTRUCTION_MESSAGE_TYPE"], "MESSAGE_CONSTRUCTION_MESSAGE_TYPE_TITLE")
        self.assertEqual(
            type_titles["MESSAGE_FLEET_ORDER_CATAPULT_WINDUP_COMPLETE"],
            "MESSAGE_FLEET_ORDER_CATAPULT_WINDUP_COMPLETE_TITLE",
        )
        self.assertIn("GFX_message_other_construction", icon_titles)

    def test_feed_diff_tracker_stable_with_address_based_ids(self) -> None:
        tracker = FeedDiffTracker()
        it_a = VirtualItem("hud:msg:message_2000a0", "Costruzione completata", "", VirtualItemKind.BUTTON, True, None, False, "Avvisi", None)
        it_b = VirtualItem("hud:msg:message_2000b0", "Ricerca completata", "", VirtualItemKind.BUTTON, True, None, False, "Avvisi", None)
        v1 = VirtualView("maingui", "HUD", "", ("Avvisi",), (it_a, it_b), False)
        self.assertEqual(tracker.diff(v1), ([], []))
        # Older notification expires; second keeps its exact address-based ID -> zero false re-announcement
        v2 = VirtualView("maingui", "HUD", "", ("Avvisi",), (it_b,), False)
        new_alerts, new_msgs = tracker.diff(v2)
        self.assertEqual(new_alerts, [])
        self.assertEqual(new_msgs, [])

    def test_idle_galactic_community_button_window_does_not_mask_maingui(self) -> None:
        provider = OldGuiMemoryProvider(reader=_FakeMem(), localisation=StellarisLocalisationResolver(entries={}))
        rect = GuiRect(10, 10, 40, 40, ScreenPoint(30, 30))
        btn_only = RawWidgetNode(1, "galactic_community_button", WidgetKind.BUTTON, "20", True, True, False, None, False, False, 5, rect, "gc/btn")
        btn_close = RawWidgetNode(2, "close", WidgetKind.BUTTON, "Chiudi", True, True, False, None, False, False, 5, rect, "gc/close")
        main_txt = RawWidgetNode(3, "time", WidgetKind.TEXT, "2264.01.01", True, True, False, None, False, False, 1, rect, "maingui/time")
        main_win = WindowSnapshot("maingui", "interface/main.gui", 0x100000, "maingui", True, True, False, 1, (main_txt,))
        gc_stub = WindowSnapshot("galactic_community_view", "interface/galactic_community_view.gui", 0x200000, "galactic_community_view", True, True, False, 5, (btn_only,))

        active_name, _updated = provider._apply_active_and_coverage([main_win, gc_stub])
        self.assertEqual(active_name, "maingui")

        # Real open Galactic Community window (with close / multiple buttons) must become active
        gc_real = WindowSnapshot("galactic_community_view", "interface/galactic_community_view.gui", 0x200000, "galactic_community_view", True, True, False, 5, (btn_only, btn_close))
        active_name2, _updated2 = provider._apply_active_and_coverage([main_win, gc_real])
        self.assertEqual(active_name2, "galactic_community_view")

    def test_format_handles_color_suffix_vars_brackets_and_trailing_period(self) -> None:
        loc = StellarisLocalisationResolver(
            entries={
                "MESSAGE_LEADER_DEATH_TITLE": "Leader Morto",
                "MESSAGE_LEADER_LOST_DESC": "$CLASS|Y$ $LEADER|Y$ ha servito l'impero per 67 Anni Morto all'età di $AGE$.",
                "MESSAGE_EMBASSY_TITLE": "Stabilire un'Ambasciata",
                "ACTION_EMBASSY_PROPOSAL_FAILED_RECIPIENT": "La proposta da §H[Actor.GetName]§! è scaduta.",
            }
        )
        out1 = loc.format_hud_message(
            title_keys=("MESSAGE_LEADER_DEATH_TITLE",),
            desc_key="MESSAGE_LEADER_LOST_DESC",
            var_pairs=(("CLASS", "Ministro di Stato"), ("LEADER", "Peng He"), ("AGE", "95")),
        )
        self.assertEqual(out1, "Leader Morto: Ministro di Stato Peng He ha servito l'impero per 67 Anni Morto all'età di 95")
        self.assertFalse(out1.endswith("."))

        out2 = loc.format_hud_message(
            title_keys=("MESSAGE_EMBASSY_TITLE",),
            desc_key="ACTION_EMBASSY_PROPOSAL_FAILED_RECIPIENT",
            var_pairs=(("[Actor.GetName]", "Imperium Sirgogg"),),
        )
        self.assertEqual(out2, "Stabilire un'Ambasciata: La proposta da Imperium Sirgogg è scaduta")


if __name__ == "__main__":
    unittest.main()
