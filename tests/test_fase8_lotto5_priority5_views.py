"""Unit tests for Fase 8 Lotto 5 (v2.0.0): 13 system and meta Fascia A views."""

from __future__ import annotations

import pathlib
import sys
import unittest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

from stellaris_core import i18n
from stellaris_core.hud_readout_flow import format_view_summary
from stellaris_core.models import GuiRect, ProbeSnapshot, ProviderStatus, RawWidgetNode, ScreenPoint, ViewportInfo, WidgetKind, WindowSnapshot
from stellaris_core.views.builder import build_virtual_view


def _w(addr: int, name: str, kind: WidgetKind, text: str = "", path: str = "", y: int = 100) -> RawWidgetNode:
    return RawWidgetNode(addr, name, kind, text, True, True, False, None, False, False, 10, GuiRect(100, y, 120, 28, ScreenPoint(160, y + 14)), path or name)


def _snap(name: str, widgets: list[RawWidgetNode]) -> ProbeSnapshot:
    vp = ViewportInfo(1280, 720, 1.0, 1.0, 1280, 720, 0, 0)
    win = WindowSnapshot(name, f"interface/{name}.gui", 0x1000, name, True, True, True, 10, tuple(widgets))
    return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1, "4.6.2", name, 0, vp, (win,), 0.5, {})


class TestFase8Lotto5Priority5Views(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_all_13_priority5_views_it_en_and_summary(self) -> None:
        cases = [
            ("endscreen", "Fine Partita", [_w(1, "score", WidgetKind.TEXT, "4200"), _w(2, "observe", WidgetKind.BUTTON, "Osserva"), _w(3, "close", WidgetKind.BUTTON)], "4200"),
            ("endscreen_alt", "Fine Partita", [_w(1, "name", WidgetKind.TEXT, "Nazioni Unite"), _w(2, "close", WidgetKind.BUTTON)], "Nazioni Unite"),
            ("advisor_window", "Consigliere", [_w(1, "title", WidgetKind.TEXT, "Benvenuto"), _w(2, "close_button", WidgetKind.BUTTON)], "Benvenuto"),
            ("tutorial_mission_window", "Missione Tutorial", [_w(1, "header", WidgetKind.TEXT, "Esplorazione"), _w(2, "close", WidgetKind.BUTTON)], "Esplorazione"),
            ("tutorial_mission_window_docked", "Missione Tutorial", [_w(1, "instructions", WidgetKind.TEXT, "Apri la mappa"), _w(2, "hide", WidgetKind.BUTTON, "Nascondi")], "Apri la mappa"),
            ("focus_completed", "Focus Completato", [_w(1, "name", WidgetKind.TEXT, "Espansione"), _w(2, "close", WidgetKind.BUTTON)], "Espansione"),
            ("focus_progression", "Progressione Focus", [_w(1, "reward", WidgetKind.TEXT, "+100 Unità"), _w(2, "close", WidgetKind.BUTTON)], "+100 Unità"),
            ("databank_window", "Banca Dati", [_w(1, "concept_name", WidgetKind.TEXT, "Iperlinea"), _w(2, "close", WidgetKind.BUTTON)], "Iperlinea"),
            ("musicplayer", "Lettore Musicale", [_w(1, "track_name", WidgetKind.TEXT, "Creation and Beyond"), _w(2, "play_button", WidgetKind.BUTTON, "Play"), _w(3, "close_button", WidgetKind.BUTTON)], "Creation and Beyond"),
            ("bottombar_help_menu", "Menu Aiuto", [_w(1, "help_menu_title_text", WidgetKind.TEXT, "Aiuto"), _w(2, "wiki_button", WidgetKind.BUTTON, "Wiki"), _w(3, "close", WidgetKind.BUTTON)], "Aiuto"),
            ("startup_info_view", "Informazioni Iniziali", [_w(1, "header", WidgetKind.TEXT, "Avvio"), _w(2, "close", WidgetKind.BUTTON)], "Avvio"),
            ("additional_content", "Contenuti Aggiuntivi", [_w(1, "category", WidgetKind.TEXT, "Espansioni"), _w(2, "close", WidgetKind.BUTTON)], "Espansioni"),
            ("credits", "Crediti", [_w(1, "load_label", WidgetKind.TEXT, "Team Stellaris"), _w(2, "close", WidgetKind.BUTTON)], "Team Stellaris"),
        ]
        for vid, expected_title_it, widgets, expected in cases:
            i18n.set_language("it")
            v = build_virtual_view(_snap(vid, widgets))
            self.assertIsNotNone(v, vid)
            self.assertEqual(v.view_id, vid)
            self.assertEqual(v.title, expected_title_it, vid)
            self.assertIn(expected, format_view_summary(None, v))
            self.assertTrue(any(i.item_id.endswith(":action:close") for i in v.items), vid)
            i18n.set_language("en")
            v_en = build_virtual_view(_snap(vid, widgets))
            self.assertTrue(v_en.title, vid)

    def test_live_audit_summary_and_grammar_fixes(self) -> None:
        from stellaris_core.views.empire_mod_views import format_semantic_summary
        from stellaris_core.views.leaders_traditions_view import format_leaders_traditions_summary
        from stellaris_core.views.models import VirtualItem, VirtualItemKind, VirtualView

        # 1. databank_window: skip title duplicate, dedup label prefix, no double periods, singular button
        i18n.set_language("it")
        db_snap = _snap("databank_window", [
            _w(1, "header", WidgetKind.TEXT, "Banca Dati"),
            _w(2, "description", WidgetKind.TEXT, "Selezionare una voce dall'elenco."),
            _w(3, "results_count_text", WidgetKind.TEXT, "Risultati (176)"),
            _w(4, "clear_filter", WidgetKind.BUTTON, "Cancella filtro"),
            _w(5, "close", WidgetKind.BUTTON),
        ])
        db_view = build_virtual_view(db_snap)
        db_sum = format_semantic_summary(db_view)
        self.assertNotIn("Intestazione: Banca Dati", db_sum)
        self.assertNotIn("Risultati: Risultati", db_sum)
        self.assertNotIn("..", db_sum)
        self.assertIn("Risultati (176)", db_sum)
        self.assertIn("1 comando disponibile.", db_sum)

        i18n.set_language("en")
        db_sum_en = format_semantic_summary(build_virtual_view(db_snap))
        self.assertIn("1 control available.", db_sum_en)

        # 2. savegame_view: singular "1 controllo salvataggio"
        i18n.set_language("it")
        sg_snap = _snap("savegame_view", [
            _w(1, "filename_editbox", WidgetKind.EDITBOX, "2220.01.01"),
            _w(2, "save", WidgetKind.BUTTON, "Salva"),
            _w(3, "hide", WidgetKind.BUTTON, "Chiudi"),
        ])
        sg_view = build_virtual_view(sg_snap)
        self.assertEqual(sg_view.subtitle, "1 controllo salvataggio")
        i18n.set_language("en")
        self.assertEqual(build_virtual_view(sg_snap).subtitle, "1 save control")

        # 3. species_view: drop title duplicate and trailing empty "Diritti:"
        i18n.set_language("it")
        sp_view = VirtualView(
            "species_view",
            "Specie",
            "Specie",
            ("Specie e Diritti",),
            (
                VirtualItem("lt:txt:1", "Specie", "", VirtualItemKind.TEXT, True, None, False, "Specie e Diritti", None),
                VirtualItem("lt:txt:2", "Umanoide", "", VirtualItemKind.TEXT, True, None, False, "Specie e Diritti", None),
                VirtualItem("lt:txt:3", "Diritti:", "", VirtualItemKind.TEXT, True, None, False, "Specie e Diritti", None),
                VirtualItem("lt:btn:1", "Modifica", "", VirtualItemKind.BUTTON, True, None, False, "Azioni", None),
            ),
        )
        sp_sum = format_leaders_traditions_summary(sp_view)
        self.assertEqual(sp_sum, "Specie. Umanoide. 1 comando disponibile.")


if __name__ == "__main__":
    unittest.main()
