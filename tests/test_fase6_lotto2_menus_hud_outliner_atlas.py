"""Tests for Fase 6 Lotto 2 (v1.8.2): menus, settings, loadgame, pause, setup, empire creation, popup, HUD, outliner, gotobox, system bodies, atlas."""

from __future__ import annotations

import pathlib
import sys
import unittest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

from stellaris_core import i18n
from stellaris_core.galaxy_atlas import (
    CelestialBody,
    GalaxySnapshot,
    GalaxyStatus,
    StarSystemNode,
    build_galaxy_atlas_view,
    build_bookmarks_view,
    build_system_detail_view,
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
from stellaris_core.version import ADDON_VERSION
from stellaris_core.views.frontend_view import build_frontend_view
from stellaris_core.views.gotobox_view import build_gotobox_view
from stellaris_core.views.loadgame_view import build_loadgame_view
from stellaris_core.views.models import VirtualItemKind
from stellaris_core.views.pause_menu_view import build_pause_menu_view
from stellaris_core.views.popup_dialog_view import build_popup_dialog_view
from stellaris_core.views.settings_view import build_settings_view
from stellaris_core.views.system_bodies_view import build_system_bodies_view


def _w(name: str, kind: WidgetKind, text: str, path: str, x: int = 100, y: int = 100, enabled: bool = True) -> RawWidgetNode:
    return RawWidgetNode(abs(hash((name, path, x, y, text))) & 0xFFFFFF, name, kind, text, True, enabled, False, None, False, False, 10, GuiRect(x, y, 120, 28, ScreenPoint(x + 60, y + 14)), path)


def _snap(win: WindowSnapshot) -> ProbeSnapshot:
    vp = ViewportInfo(1536, 864, 1.0, 1.0, 1536, 864, 0, 0)
    return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1234, "4.6.2", win.name, 0, vp, (win,), 1.0)


class TestFase6Lotto2Views(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_version_is_semver(self) -> None:
        self.assertRegex(ADDON_VERSION, r"^\d+\.\d+\.\d+$")

    def test_frontend_pause_popup_gotobox_hints(self) -> None:
        i18n.set_language("it")
        fe = WindowSnapshot("frontendgui", "interface/frontend.gui", 0x1, "frontendgui", True, True, True, 1, (_w("btn", WidgetKind.BUTTON, "Nuova Partita", "frontendgui/menu/buttons/new_game/btn", y=200), _w("btn", WidgetKind.BUTTON, "Esci", "frontendgui/menu/buttons/exit/btn", y=300)))
        fv = build_frontend_view(_snap(fe), fe)
        self.assertTrue(all(i.hint for i in fv.items))

        pm = WindowSnapshot("pause_menu", "interface/mainmenu.gui", 0x2, "pause_menu", True, True, True, 50, (_w("resume", WidgetKind.BUTTON, "Riprendi", "pause_menu/resume", y=100), _w("save", WidgetKind.BUTTON, "Salva Partita", "pause_menu/save", y=150)))
        pv = build_pause_menu_view(_snap(pm), pm)
        self.assertTrue(all(i.hint for i in pv.items))

        pp = WindowSnapshot("popup_dialog", "interface/popup.gui", 0x3, "popup_dialog", True, True, True, 90, (_w("description", WidgetKind.TEXT, "Sicuro?", "popup_dialog/description"), _w("declinebutton", WidgetKind.BUTTON, "Annulla", "popup_dialog/declinebutton"), _w("agreebutton", WidgetKind.BUTTON, "Conferma", "popup_dialog/agreebutton")))
        ppv = build_popup_dialog_view(_snap(pp), pp)
        self.assertTrue(all(i.hint for i in ppv.items))

        gb = WindowSnapshot("gotobox", "interface/gotobox.gui", 0x4, "gotobox", True, True, True, 80, (_w("edit", WidgetKind.EDITBOX, "", "gotobox/edit"), _w("button", WidgetKind.BUTTON, "Sole", "gotobox/list/row_0/button")))
        gbv = build_gotobox_view(_snap(gb), gb)
        self.assertTrue(all(i.hint for i in gbv.items if i.item_id in ("gotobox:edit", "gotobox:row:sole")))

    def test_settings_tab_checked_state(self) -> None:
        i18n.set_language("it")
        sw = WindowSnapshot(
            "settings_view", "interface/settings.gui", 0x10, "settings_view", True, True, True, 50,
            (
                _w("video_button", WidgetKind.BUTTON, "Grafica", "settings_view/video_button", x=100, y=50),
                _w("audio_button", WidgetKind.BUTTON, "Audio", "settings_view/audio_button", x=250, y=50),
                _w("master_label", WidgetKind.TEXT, "Volume Master", "settings_view/settings_audio/master_label", x=100, y=150),
                _w("applybutton", WidgetKind.BUTTON, "Applica", "settings_view/applybutton", x=400, y=700),
            ),
        )
        sv = build_settings_view(_snap(sw), sw)
        tabs = {i.item_id: i for i in sv.items if i.kind == VirtualItemKind.TAB}
        self.assertFalse(tabs["tab:video_button"].checked)
        self.assertTrue(tabs["tab:audio_button"].checked)
        self.assertNotIn("Alt Shift 1..5", tabs["tab:video_button"].hint)
        self.assertIn("Ctrl Invio", next(i for i in sv.items if i.item_id == "action:applybutton").hint)

    def test_loadgame_groups_save_rows_as_buttons(self) -> None:
        i18n.set_language("it")
        no_rect = RawWidgetNode(999, "orphan", WidgetKind.TEXT, "Nota senza rect", True, True, False, None, False, False, 10, None, "loadgame_view/detail/orphan")
        lw = WindowSnapshot(
            "loadgame_view", "interface/loadgame.gui", 0x20, "loadgame_view", True, True, True, 50,
            (
                _w("load", WidgetKind.BUTTON, "Carica", "loadgame_view/load", x=800, y=600),
                _w("date", WidgetKind.TEXT, "2205.07.01", "loadgame_view/list/row_0/date", x=300, y=198),
                _w("name", WidgetKind.TEXT, "Nazioni Unite", "loadgame_view/list/row_0/name", x=100, y=200),
                _w("side_info", WidgetKind.TEXT, "Dettaglio destro", "loadgame_view/right/info", x=900, y=200),
                _w("name2", WidgetKind.TEXT, "Repubblica", "loadgame_view/list/row_1/name", x=100, y=220),
                no_rect,
            ),
        )
        lv = build_loadgame_view(_snap(lw), lw)
        rows = [i for i in lv.items if i.item_id.startswith("load_row:")]
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0].kind, VirtualItemKind.BUTTON)
        self.assertEqual(rows[0].label, "Nazioni Unite")
        self.assertEqual(rows[0].target_point, ScreenPoint(160, 214))
        self.assertTrue(rows[0].announce_value)
        self.assertIn("2205.07.01", rows[0].describe(1, 3))
        self.assertTrue(all("Dettaglio destro" not in r.describe(1, 3) for r in rows if r.label == "Nazioni Unite"))
        self.assertTrue(any(r.label == "Repubblica" for r in rows))
        txts = [i for i in lv.items if i.item_id.startswith("load_txt:")]
        self.assertEqual(len(txts), 1)
        self.assertEqual(txts[0].kind, VirtualItemKind.TEXT)
        self.assertFalse(txts[0].enabled)

    def test_atlas_and_system_bodies_announce_value_and_hints(self) -> None:
        i18n.set_language("it")
        gsnap = GalaxySnapshot(
            GalaxyStatus.READY, "ok", "camp1", 1, "NUT", 1, 10,
            (StarSystemNode(1, "Sole", 0.0, 0.0, "G", 3, 1, "NUT", "owned", 1, 1, False, (), (CelestialBody(10, "Terra", "Continentale", 18, "NUT", True, False, True),)),),
        )
        ov = build_galaxy_atlas_view(gsnap)
        sys_it = next(i for i in ov.items if i.item_id == "atlas:sys:1")
        self.assertTrue(sys_it.announce_value)
        self.assertIn("Ctrl Invio", sys_it.hint)
        act_it = next(i for i in ov.items if i.item_id == "atlas:action:refresh")
        self.assertEqual(act_it.value, "")
        self.assertTrue(bool(act_it.hint))

        dv = build_system_detail_view(gsnap, 1)
        body_it = next(i for i in dv.items if i.item_id == "atlas:body:1:0")
        self.assertTrue(body_it.announce_value)

        bm = build_bookmarks_view(gsnap, {1: (1, "Sole")})
        bm_it = next(i for i in bm.items if i.item_id == "atlas:bm:open:1:1")
        self.assertTrue(bm_it.announce_value)
        bm_rm = next(i for i in bm.items if i.item_id == "atlas:bm:remove:1:1")
        self.assertEqual(bm_rm.value, "")
        self.assertTrue(bool(bm_rm.hint))
        bm_open = next(i for i in bm.items if i.item_id == "atlas:action:open_atlas")
        self.assertEqual(bm_open.value, "")
        self.assertTrue(bool(bm_open.hint))

        ov_bm = build_galaxy_atlas_view(gsnap, bookmarks={1: (1, "Sole")})
        ov_bm_it = next(i for i in ov_bm.items if i.item_id == "atlas:bm:open:1:1")
        self.assertTrue(ov_bm_it.announce_value)
        self.assertTrue(bool(ov_bm_it.hint))

        sb = build_system_bodies_view("Sole", ())
        ref_it = next(i for i in sb.items if i.item_id == "sysbody:action:refresh")
        self.assertEqual(ref_it.value, "")
        self.assertTrue(bool(ref_it.hint))


if __name__ == "__main__":
    unittest.main()
