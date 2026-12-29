"""Unit tests for Fase 8 Lotto 1 (v1.9.2): 9 Priority-1 Fascia A views."""

from __future__ import annotations

import pathlib
import sys
import unittest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

from stellaris_core import i18n
from stellaris_core.hud_readout_flow import format_view_summary as _fmt_vs

def format_view_summary(view):
    return _fmt_vs(None, view)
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
from stellaris_core.views.builder import build_virtual_view
from stellaris_core.views.models import VirtualItemKind


def _w(addr: int, name: str, kind: WidgetKind, text: str = "", path: str = "", enabled: bool = True, checked: bool | None = None, y: int = 100) -> RawWidgetNode:
    return RawWidgetNode(addr, name, kind, text, True, enabled, False, checked, False, False, 10, GuiRect(100, y, 120, 28, ScreenPoint(160, y + 14)), path or name)


def _snap(name: str, widgets: list[RawWidgetNode]) -> ProbeSnapshot:
    vp = ViewportInfo(1280, 720, 1.0, 1.0, 1280, 720, 0, 0)
    win = WindowSnapshot(name, f"interface/{name}.gui", 0x1000, name, True, True, True, 10, tuple(widgets))
    return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1, "4.6.2", name, 0, vp, (win,), 0.5, {})


class TestFase8Lotto1Priority1Views(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_anomaly_view_it_en_and_summary(self) -> None:
        snap = _snap("anomaly_view", [
            _w(1, "title", WidgetKind.TEXT, "Segnale Subspaziale", y=10),
            _w(2, "level", WidgetKind.TEXT, "3", y=30),
            _w(3, "level_duration", WidgetKind.TEXT, "120 giorni", y=50),
            _w(4, "no_leader", WidgetKind.TEXT, "Nessuno scienziato", y=70),
            _w(5, "desc", WidgetKind.TEXT, "Rilevato un eco anomalo.", y=90),
            _w(6, "large_assign_leader_button", WidgetKind.BUTTON, "", y=120),
            _w(7, "research", WidgetKind.BUTTON, "Ricerca", y=150),
            _w(8, "close", WidgetKind.BUTTON, "", y=180),
        ])
        v = build_virtual_view(snap)
        self.assertEqual(v.view_id, "anomaly_view")
        self.assertEqual(v.sections[0], "Stato Anomalia")
        s = format_view_summary(v)
        self.assertIn("Segnale Subspaziale", s)
        self.assertIn("120 giorni", s)
        i18n.set_language("en")
        v_en = build_virtual_view(snap)
        self.assertEqual(v_en.title, "Anomaly")

    def test_archaeology_view_promotes_options_box_and_summary(self) -> None:
        snap = _snap("archaeology_view", [
            _w(1, "site_name", WidgetKind.TEXT, "Rovine di Zroni", y=10),
            _w(2, "chapter_subtitle", WidgetKind.TEXT, "Capitolo 1", y=30),
            _w(3, "difficulty_type_value", WidgetKind.TEXT, "2", y=50),
            _w(4, "clues_value", WidgetKind.TEXT, "1/4", y=70),
            _w(5, "roll_chance_text", WidgetKind.TEXT, "45%", y=90),
            _w(6, "text", WidgetKind.TEXT, "Prosegui lo scavo", path="archaeology_view/options_box/row_0/text", y=160),
            _w(7, "close", WidgetKind.BUTTON, "", y=200),
        ])
        v = build_virtual_view(snap)
        self.assertEqual(v.view_id, "archaeology_view")
        self.assertTrue(any(i.kind == VirtualItemKind.BUTTON and "Prosegui" in i.label for i in v.items))
        self.assertIn("Rovine di Zroni", format_view_summary(v))

    def test_savegame_view_edit_cloud_save_and_delete_guard(self) -> None:
        snap = _snap("savegame_view", [
            _w(1, "filename", WidgetKind.EDITBOX, "salvataggio_1", y=10),
            _w(2, "cloud_save", WidgetKind.CHECKBOX, "Cloud", checked=False, y=40),
            _w(3, "save", WidgetKind.BUTTON, "Salva", y=70),
            _w(4, "name", WidgetKind.TEXT, "autosave_2211", path="savegame_view/list/row_0/name", y=110),
            _w(5, "delete", WidgetKind.BUTTON, "", path="savegame_view/list/row_0/delete", y=110),
            _w(6, "hide", WidgetKind.BUTTON, "Chiudi", y=200),
        ])
        v = build_virtual_view(snap)
        self.assertEqual(v.view_id, "savegame_view")
        self.assertTrue(any(i.item_id == "savegame:edit:filename" for i in v.items))
        self.assertTrue(any(i.item_id == "savegame:chk:cloud_save" for i in v.items))
        self.assertTrue(any("elimina" in i.label.lower() for i in v.items if "delete" in i.item_id))
        self.assertIn("irreversibili", format_view_summary(v))

    def test_election_and_leader_views(self) -> None:
        es = _snap("democratic_election_view", [
            _w(1, "title", WidgetKind.TEXT, "Elezione Presidenziale", y=10),
            _w(2, "next_election", WidgetKind.TEXT, "2220.01.01", y=30),
            _w(3, "election_cost", WidgetKind.TEXT, "50 Influenza", y=50),
            _w(4, "elect", WidgetKind.BUTTON, "Supporta", y=120),
            _w(5, "close", WidgetKind.BUTTON, "", y=160),
        ])
        ev = build_virtual_view(es)
        self.assertEqual(ev.title, "Elezione Democratica")
        self.assertIn("2220.01.01", format_view_summary(ev))

        ls = _snap("leader_view", [
            _w(1, "ruler_name", WidgetKind.TEXT, "Elena Rossi", y=10),
            _w(2, "ruler_title", WidgetKind.TEXT, "Scienziata", y=30),
            _w(3, "ruler_species", WidgetKind.TEXT, "Umani", y=50),
            _w(4, "ok", WidgetKind.BUTTON, "OK", y=100),
        ])
        lv = build_virtual_view(ls)
        self.assertEqual(lv.view_id, "leader_view")
        self.assertIn("Elena Rossi", format_view_summary(lv))

    def test_trade_incoming_and_voting_views(self) -> None:
        ts = _snap("trade_view", [
            _w(1, "offer_tab_active", WidgetKind.BUTTON, "Offerta", y=10),
            _w(2, "demand_tab", WidgetKind.BUTTON, "Richiesta", y=10),
            _w(3, "actor_name", WidgetKind.TEXT, "Terra", y=40),
            _w(4, "recipient_name", WidgetKind.TEXT, "Alpha", y=40),
            _w(5, "trade_willingness_value", WidgetKind.TEXT, "+12", y=60),
            _w(6, "confirm_button", WidgetKind.BUTTON, "Conferma", y=140),
        ])
        tv = build_virtual_view(ts)
        self.assertTrue(any(i.kind == VirtualItemKind.TAB and i.checked is True for i in tv.items))
        self.assertIn("+12", format_view_summary(tv))

        ins = _snap("diplomacy_incoming_view", [
            _w(1, "action_title", WidgetKind.TEXT, "Patto di Ricerca", y=10),
            _w(2, "empire_name", WidgetKind.TEXT, "Impero Vael", y=30),
            _w(3, "alien_message", WidgetKind.TEXT, "Accettate la nostra proposta?", y=60),
            _w(4, "confirm_button", WidgetKind.BUTTON, "Accetta", y=120),
            _w(5, "cancel_button", WidgetKind.BUTTON, "Rifiuta", y=150),
        ])
        inv = build_virtual_view(ins)
        self.assertIn("Impero Vael", format_view_summary(inv))
        self.assertTrue(any(i.item_id == "dipinc:action:accept" for i in inv.items))

        vs = _snap("diplomacy_voting_view", [
            _w(1, "title", WidgetKind.TEXT, "Dichiarazione di Guerra", y=10),
            _w(2, "timeout", WidgetKind.TEXT, "15 giorni", y=30),
            _w(3, "vote_yes", WidgetKind.BUTTON, "Sì", y=100),
            _w(4, "vote_no", WidgetKind.BUTTON, "No", y=130),
        ])
        vv = build_virtual_view(vs)
        self.assertIn("15 giorni", format_view_summary(vv))


if __name__ == "__main__":
    unittest.main()
