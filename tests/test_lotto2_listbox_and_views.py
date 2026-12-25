"""Unit tests for CSmoothListBox, Z-order fallback, skip_hidden_subtrees, and Lotto 2 views."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_APP_MODULES = _REPO_ROOT / "addon" / "appModules"
if str(_APP_MODULES) not in sys.path:
    sys.path.insert(0, str(_APP_MODULES))

from fake_oldgui_memory import OldGuiWorldBuilder, build_standard_frontend_world
from stellaris_core.controller import AccessibilityController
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
from stellaris_core.views import (
    VirtualItemKind,
    build_game_setup_view,
    build_loadgame_view,
    build_pause_menu_view,
    build_virtual_view,
)
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider


class _DummyClock:
    def __init__(self) -> None:
        self.t = 10.0

    def __call__(self) -> float:
        self.t += 0.001
        return self.t


class _RecSink:
    def __init__(self) -> None:
        self.msgs: list[str] = []

    def speak(self, text: str, interrupt: bool = True) -> None:
        self.msgs.append(text)

    def cancel(self) -> None:
        pass

    def tone(self, hz: float, duration_ms: int, volume: int = 28) -> None:
        pass


class _RecExec:
    def __init__(self, on_click=None, on_esc=None) -> None:
        self.clicks: list[tuple[int, int]] = []
        self.escs = 0
        self._on_click = on_click
        self._on_esc = on_esc

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        self.clicks.append((x, y))
        if self._on_click:
            self._on_click(x, y)
        return (True, "ok")

    def send_escape(self) -> tuple[bool, str]:
        self.escs += 1
        if self._on_esc:
            self._on_esc()
        return (True, "ok")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        return (True, "ok")


def _make_btn(name: str, text: str, x: int, y: int, enabled: bool = True, path: str = "win/zorder") -> RawWidgetNode:
    return RawWidgetNode(
        address=0x1000 + y,
        name=name,
        kind=WidgetKind.BUTTON,
        text=text,
        visible=True,
        enabled=enabled,
        transparent=False,
        checked=None,
        focused=False,
        covered=False,
        z_index=5,
        rect=GuiRect(float(x - 40), float(y - 15), 80.0, 30.0, ScreenPoint(x, y)),
        container_path=f"{path}/{name}",
    )


def _make_txt(name: str, text: str, x: int, y: int, path: str = "win/zorder") -> RawWidgetNode:
    return RawWidgetNode(
        address=0x2000 + y,
        name=name,
        kind=WidgetKind.TEXT,
        text=text,
        visible=True,
        enabled=True,
        transparent=True,
        checked=None,
        focused=False,
        covered=False,
        z_index=5,
        rect=GuiRect(float(x - 40), float(y - 10), 80.0, 20.0, ScreenPoint(x, y)),
        container_path=f"{path}/{name}",
    )


class TestLotto2ListboxAndViews(unittest.TestCase):
    def test_smooth_listbox_linked_list_and_cycle_guard(self) -> None:
        wb = OldGuiWorldBuilder()
        root = wb.make_container("root", visible=True)
        slb = wb.mem.alloc(0x300)
        wb._init_gui_obj(slb + 0x08, wb.vts["CCheckBox_gui_object"], visible=True, enabled=True)

        row0 = wb.make_container("empire_row", visible=True)
        t0 = wb.make_instant_text("Nazioni Unite della Terra", transparent=True, visible=True)
        wb.set_collection(row0, "instantTextBoxType", [("name", t0)])

        row1 = wb.make_container("empire_row", visible=True)
        t1 = wb.make_instant_text("Commonwealth dell'Umanità", transparent=True, visible=True)
        wb.set_collection(row1, "instantTextBoxType", [("name", t1)])

        # Linked list nodes (0x20 bytes each), with deliberate cycle back to n0!
        n0 = wb.mem.alloc(0x20)
        n1 = wb.mem.alloc(0x20)
        wb.mem.write_u64(n0 + 0x00, row0)
        wb.mem.write_u64(n0 + 0x10, n1)
        wb.mem.write_u64(n1 + 0x00, row1 + 0x38)  # also tests CGuiObject subobject pointer!
        wb.mem.write_u64(n1 + 0x10, n0)  # cycle!
        wb.mem.write_u64(slb + 0x100, n0)
        wb.mem.write_i32(slb + 0x110, 10)

        wb.set_collection(root, "smoothListboxType", [("empires_list", slb)])
        wb.set_frontend_views({4: root})

        snap = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=_DummyClock()).read_snapshot()
        active = snap.active_window()
        self.assertIsNotNone(active)
        assert active is not None
        texts = [w.text for w in active.widgets if "/row_" in w.container_path and w.text]
        self.assertEqual(texts, ["Nazioni Unite della Terra", "Commonwealth dell'Umanità"])

    def test_skip_hidden_subtrees_drops_hidden_window_children(self) -> None:
        wb, _refs = build_standard_frontend_world(settings_visible=False)
        snap_pruned = OldGuiMemoryProvider(
            wb.mem, schema=wb.schema, clock=_DummyClock(), skip_hidden_subtrees=True
        ).read_snapshot()
        settings_win = next(w for w in snap_pruned.windows if w.name == "settings_view")
        self.assertFalse(settings_win.visible)
        self.assertEqual(len(settings_win.widgets), 0)

    def test_zorder_fallback_populates_empty_game_setup_container(self) -> None:
        wb = OldGuiWorldBuilder()
        fe = wb.make_container("frontendgui", visible=False)
        gs = wb.make_container("game_setup", visible=True)  # intentionally empty like main.gui!
        btn_play = wb.make_button(text="Seleziona", raw_x=400.0, raw_y=-300.0, sprite_frames=3)
        btn_back = wb.make_button(text="Torna al Menu", raw_x=-500.0, raw_y=-300.0, sprite_frames=3)
        txt_emp = wb.make_instant_text(text="Nazioni Unite della Terra", transparent=True, visible=True)
        wb.push_zorder(btn_play)
        wb.push_zorder(btn_back)
        wb.push_zorder(txt_emp)
        wb.commit_zorder()
        wb.set_frontend_views({0: fe, 4: gs})

        snap = OldGuiMemoryProvider(
            wb.mem, schema=wb.schema, clock=_DummyClock(), skip_hidden_subtrees=True
        ).read_snapshot()
        self.assertEqual(snap.active_window_name, "game_setup")
        view = build_virtual_view(snap)
        self.assertIsNotNone(view)
        assert view is not None
        self.assertEqual(view.view_id, "game_setup")
        self.assertEqual(view.subtitle, "Selezione Impero")
        labels = [i.label for i in view.items]
        self.assertIn("Seleziona", labels)
        self.assertIn("Torna al Menu", labels)
        self.assertIn("Nazioni Unite della Terra", labels)

    def test_game_setup_galaxy_loadgame_and_pause_views(self) -> None:
        # Galaxy Setup page
        win_gal = WindowSnapshot(
            name="game_setup", template_name="interface/game_setup/main.gui", address=1,
            source="game_setup", visible=True, enabled=True, active=True, z_index=10,
            widgets=(
                _make_btn("b1", "Impostazioni Generali", 720, 87),
                _make_btn("b2", "Gioca", 1119, 684),
                _make_btn("b3", "Indietro", 162, 684),
                _make_txt("t1", "Dettagli Partita", 100, 30),
                _make_txt("t2", "Media (600 Stelle)", 400, 200),
                _make_txt("t3", "Posseduto", 1200, 100),  # filtered
            ),
        )
        snap_gal = ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1, "4.6.2", "game_setup", 0, None, (win_gal,), 1.0)
        v_gal = build_game_setup_view(snap_gal, win_gal)
        self.assertEqual(v_gal.subtitle, "Dettagli Partita e Galassia")
        self.assertNotIn("Posseduto", [i.label for i in v_gal.items])
        self.assertTrue(any(i.kind == VirtualItemKind.TAB for i in v_gal.items))

        # Load Game view (filters stale frontend labels)
        win_lg = WindowSnapshot(
            name="loadgame_view", template_name="interface/loadgame_view.gui", address=2,
            source="loadgame_view", visible=True, enabled=True, active=True, z_index=10,
            widgets=(
                _make_btn("l1", "Carica Ultimo Salvataggio", 486, 142),
                _make_btn("l2", "Carica Selezionato", 1158, 684, enabled=False),
                _make_btn("l3", "Annulla", 122, 684),
                _make_txt("s1", "Versione: Corona Borealis v4.6.2 (9281)", 250, 60),
                _make_txt("s2", "Nuova Partita", 220, 185),
                _make_txt("s3", "baia.sav", 400, 200),
            ),
        )
        snap_lg = ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1, "4.6.2", "loadgame_view", 0, None, (win_lg,), 1.0)
        v_lg = build_loadgame_view(snap_lg, win_lg)
        lg_labels = [i.label for i in v_lg.items]
        self.assertIn("baia.sav", lg_labels)
        self.assertNotIn("Nuova Partita", lg_labels)
        self.assertFalse(next(i for i in v_lg.items if i.label == "Carica Selezionato").enabled)

        # Pause menu view (filters Discord button from Italian mod)
        win_p = WindowSnapshot(
            name="pause_menu", template_name="interface/mainmenu_view.gui", address=3,
            source="pause_menu", visible=True, enabled=True, active=True, z_index=20,
            widgets=(
                _make_btn("resume", "Riprendi", 640, 200),
                _make_btn("save", "Salva Partita", 640, 260),
                _make_btn("stellarisita_discord", "Discord Italia", 900, 600),
            ),
        )
        snap_p = ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1, "4.6.2", "pause_menu", 0, None, (win_p,), 1.0)
        v_p = build_pause_menu_view(snap_p, win_p)
        p_labels = [i.label for i in v_p.items]
        self.assertEqual(p_labels, ["Riprendi", "Salva Partita"])

    def test_controller_go_back_clicks_explicit_back_on_game_setup(self) -> None:
        state = {"win": "game_setup"}

        class _Prov:
            def read_snapshot(self) -> ProbeSnapshot:
                if state["win"] == "game_setup":
                    w = WindowSnapshot(
                        name="game_setup", template_name="interface/game_setup/main.gui",
                        address=4, source="game_setup", visible=True, enabled=True, active=True, z_index=10,
                        widgets=(
                            _make_btn("mod", "Modifica", 317, 685),
                            _make_btn("back", "Torna al Menu", 114, 684),
                        ),
                    )
                    return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1, "4.6.2", "game_setup", 0, None, (w,), 1.0)
                w = WindowSnapshot(
                    name="frontendgui", template_name="interface/frontend.gui",
                    address=1, source="frontendgui", visible=True, enabled=True, active=True, z_index=5,
                    widgets=(_make_btn("button", "Nuova Partita", 220, 185, path="frontendgui/menu/buttons/start_game_container"),),
                )
                return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1, "4.6.2", "frontendgui", 0, None, (w,), 1.0)

        ex = _RecExec(on_click=lambda x, y: state.update(win="frontendgui") if (x, y) == (114, 684) else None)
        ctrl = AccessibilityController(_Prov(), ex, SpeechPipeline(_RecSink(), clock=_DummyClock()), clock=_DummyClock())
        ctrl.poll_once()
        self.assertEqual(ctrl.navigation.current_view.view_id, "game_setup")
        self.assertTrue(ctrl.go_back())
        self.assertEqual(ex.clicks, [(114, 684)])
        self.assertEqual(ex.escs, 0)
        self.assertEqual(ctrl.navigation.current_view.view_id, "frontendgui")


if __name__ == "__main__":
    unittest.main()
