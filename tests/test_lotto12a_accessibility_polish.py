"""Lotto 12A (v1.1.0) tests: F1 native, widget labels, generic view, 10 hints, feed/history/verbosity, quick nav."""

from __future__ import annotations

import ast
import pathlib
import sys
import unittest

_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
_APPMODULES = _REPO_ROOT / "addon" / "appModules"
if str(_APPMODULES) not in sys.path:
    sys.path.insert(0, str(_APPMODULES))

from stellaris_core.announcement_feed import (
    AnnouncementHistory,
    FeedDiffTracker,
    FeedVerbosity,
)
from stellaris_core.controller import AccessibilityController
from stellaris_core.help_catalog import (
    _CONTEXT_HINTS,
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
    WidgetKind,
    WindowSnapshot,
)
from stellaris_core.navigation import filter_view_items
from stellaris_core.speech_pipeline import SpeechPipeline
from stellaris_core.version import ADDON_VERSION
from stellaris_core.views.builder import build_virtual_view
from stellaris_core.views.models import VirtualItem, VirtualItemKind, VirtualView
from stellaris_core.widget_labels import is_decorative_widget, resolve_widget_label


def _w(
    name: str,
    kind: WidgetKind,
    text: str = "",
    *,
    x: int = 100,
    y: int = 100,
    enabled: bool = True,
    checked: bool | None = None,
    focused: bool = False,
    sprite_name: str = "",
    cpath: str = "",
) -> RawWidgetNode:
    return RawWidgetNode(
        address=0x20000 + x + y,
        name=name,
        kind=kind,
        text=text,
        visible=True,
        enabled=enabled,
        transparent=False,
        checked=checked,
        focused=focused,
        covered=False,
        z_index=10,
        rect=GuiRect(x=float(x), y=float(y), width=80.0, height=24.0, client_center=ScreenPoint(x=x, y=y)),
        container_path=cpath or f"win/{name}",
        sprite_name=sprite_name,
    )


def _snap(win: WindowSnapshot) -> ProbeSnapshot:
    return ProbeSnapshot(
        status=ProviderStatus.READY,
        reason="ok",
        timestamp=1.0,
        process_id=100,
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


class TestLotto12AAccessibilityPolish(unittest.TestCase):
    def test_f1_returned_to_native_and_new_shortcuts_in_router(self) -> None:
        router_src = (_APPMODULES / "stellaris.py").read_text(encoding="utf-8")
        self.assertNotIn('"kb:f1"', router_src)
        self.assertIn('gestures=["kb:NVDA+h", "kb:alt+h"]', router_src)
        self.assertIn('gestures=["kb:home", "kb:end"]', router_src)
        self.assertIn('gesture="kb:NVDA+tab"', router_src)
        self.assertIn('gestures=["kb:alt+shift+n", "kb:NVDA+shift+n"]', router_src)
        self.assertIn('gesture="kb:alt+shift+f"', router_src)
        self.assertIn('control+alt+pageUp', router_src)
        help_txt = format_global_help_text()
        self.assertNotIn("F1 o Alt H", help_txt)
        self.assertIn("NVDA H o Alt H", help_txt)
        self.assertIn("Alt Shift N", help_txt)
        self.assertIn("Alt Shift F", help_txt)
        self.assertIn("NVDA Tab", help_txt)

    def test_widget_labels_cascade_and_decorative_filter(self) -> None:
        self.assertTrue(is_decorative_widget(_w("background", WidgetKind.BUTTON, "")))
        self.assertTrue(is_decorative_widget(_w("stellarisita_logo", WidgetKind.BUTTON, "X")))
        self.assertFalse(is_decorative_widget(_w("background", WidgetKind.EDITBOX, "")))

        self.assertEqual(resolve_widget_label(_w("btn_1", WidgetKind.BUTTON, "|1 £energy£ Salva")), "Salva")
        self.assertEqual(resolve_widget_label(_w("btn_1", WidgetKind.BUTTON, ""), sibling_text="Apri"), "Apri")
        self.assertEqual(resolve_widget_label(_w("close_button", WidgetKind.BUTTON, "")), "Chiudi")
        self.assertEqual(
            resolve_widget_label(_w("btn_2", WidgetKind.BUTTON, "", sprite_name="GFX_button_zoom_fleet")),
            "Centra flotta",
        )
        # Generic sprite MUST be ignored -> final fallback "Pulsante N"
        self.assertEqual(
            resolve_widget_label(_w("btn_9", WidgetKind.BUTTON, "", sprite_name="GFX_standard_button_142"), fallback_index=4),
            "Pulsante 4",
        )

    def test_enhanced_generic_view_savegame_and_icon_buttons(self) -> None:
        win = WindowSnapshot(
            name="savegame_view",
            template_name="interface/savegame_view.gui",
            address=0x7000,
            source="savegame_view",
            visible=True,
            enabled=True,
            active=True,
            z_index=30,
            widgets=(
                _w("background", WidgetKind.BUTTON, "", x=640, y=360),
                _w("save_name", WidgetKind.EDITBOX, "Impero_2200", x=400, y=200),
                _w("cloud", WidgetKind.CHECKBOX, "", x=400, y=250, checked=False),
                _w("btn_save", WidgetKind.BUTTON, "Salva", x=500, y=300),
                _w("btn_icon", WidgetKind.BUTTON, "", x=560, y=300, sprite_name="GFX_button_refresh"),
                _w("close_button", WidgetKind.BUTTON, "", x=800, y=100),
                _w("info", WidgetKind.TEXT, "Spazio libero su disco OK", x=400, y=350),
            ),
        )
        view = build_virtual_view(_snap(win))
        assert view is not None
        self.assertEqual(view.view_id, "savegame_view")
        self.assertEqual(view.sections, ("Campi di Testo", "Salvataggio ed Elenco", "Informazioni Salvataggio", "Azioni"))
        labels = [i.label for i in view.items]
        self.assertIn("Nome Salvataggio", labels)
        self.assertIn("Salvataggio Cloud", labels)
        self.assertIn("Aggiorna", labels)
        self.assertIn("Chiudi Salva Partita", labels)
        self.assertIn("savegame_view:action:close", [i.item_id for i in view.items])
        self.assertNotIn("background", labels)

        # Smart Escape clicks close_button
        sink = _Sink()
        ex = _Exec()
        ctrl = AccessibilityController(provider=_FakeProvider(_snap(win)), executor=ex, speech=SpeechPipeline(sink=sink))
        ctrl.poll_once()
        self.assertTrue(ctrl.go_back())
        self.assertEqual(ex.clicks[-1], (800, 100))

    def test_all_10_missing_context_hints_added(self) -> None:
        required = (
            "leader_pool_view",
            "assign_trait_view",
            "assign_leader_view",
            "select_leader_view",
            "ascension_perks_view",
            "espionage_operation_view",
            "agreement_negotiation_view",
            "empire_view",
            "savegame_view",
            "ship_designer_view",
        )
        for vid in required:
            self.assertIn(vid, _CONTEXT_HINTS, f"Missing context hint for {vid}")
            stub = build_virtual_view(_snap(WindowSnapshot(vid, vid, 1, vid, True, True, True, 1, ())))
            assert stub is not None
            ctx = build_context_help_view(stub)
            self.assertIn("Aiuto Contestuale", ctx.title)
            self.assertNotEqual(ctx.title, "Aiuto Contestuale: Generico")
        gview = build_global_help_view()
        self.assertGreaterEqual(len(gview.items), 25)

    def test_announcement_history_verbosity_and_diff_tracker(self) -> None:
        hist = AnnouncementHistory(max_entries=100)
        self.assertIsNone(hist.navigate("last"))
        for i in range(105):
            hist.record("alert", f"Avviso {i}", timestamp=float(i))
        self.assertEqual(len(hist), 100)
        # Consecutive duplicate ignored
        hist.record("alert", "Avviso 104", timestamp=200.0)
        self.assertEqual(len(hist), 100)
        txt, pos, total = hist.navigate("last")  # type: ignore[misc]
        self.assertEqual((pos, total), (100, 100))
        self.assertIn("Avviso 104", txt)
        txt_prev, pos_prev, _ = hist.navigate("prev")  # type: ignore[misc]
        self.assertEqual(pos_prev, 99)
        self.assertIn("Avviso 103", txt_prev)
        txt_first, pos_first, _ = hist.navigate("first")  # type: ignore[misc]
        self.assertEqual(pos_first, 1)
        self.assertIn("Avviso 5", txt_first)

        v = FeedVerbosity.STANDARD
        self.assertTrue(v.allows("speed") and v.allows("message") and v.allows("alert") and v.allows("combat") and v.allows("event"))
        v = v.next_profile()
        self.assertEqual(v, FeedVerbosity.ESSENTIAL)
        self.assertFalse(v.allows("speed"))
        self.assertFalse(v.allows("message"))
        self.assertTrue(v.allows("alert") and v.allows("combat") and v.allows("event"))
        v = v.next_profile()
        self.assertEqual(v, FeedVerbosity.SILENT)
        self.assertFalse(v.allows("alert") or v.allows("combat"))
        self.assertTrue(v.allows("event"))
        self.assertEqual(v.next_profile(), FeedVerbosity.STANDARD)

        # FeedDiffTracker detects changed label at SAME item_id and new alert!
        def _hud(alert_labels: list[str], msg_labels: list[str]) -> VirtualView:
            items = [
                VirtualItem(f"hud:alert:alert_{i}", lbl, "", VirtualItemKind.BUTTON, True, None, False, "Avvisi", None)
                for i, lbl in enumerate(alert_labels)
            ] + [
                VirtualItem(f"hud:msg:message_{i}", lbl, "", VirtualItemKind.BUTTON, True, None, False, "Avvisi", None)
                for i, lbl in enumerate(msg_labels)
            ]
            return VirtualView("maingui", "HUD", "2200.01.01, In Pausa", ("Avvisi",), tuple(items), False)

        tracker = FeedDiffTracker()
        tracker.seed(_hud(["Ricerca Fisica"], ["Focus imperiale"]))
        self.assertEqual(tracker.diff(_hud(["Ricerca Fisica"], ["Focus imperiale"])), ([], []))
        new_a, new_m = tracker.diff(_hud(["Ricerca Fisica", "Nave inattiva"], ["Nuovo evento diplo"]))
        self.assertEqual([i.label for i in new_a], ["Nave inattiva"])
        self.assertEqual([i.label for i in new_m], ["Nuovo evento diplo"])

    def test_home_end_where_am_i_quick_nav_and_controller_feed(self) -> None:
        win = WindowSnapshot(
            name="maingui",
            template_name="interface/main.gui",
            address=0x8000,
            source="maingui",
            visible=True,
            enabled=True,
            active=True,
            z_index=10,
            widgets=(
                _w("alert_0", WidgetKind.BUTTON, "Ricerca Fisica", cpath="maingui/alerts/alert_0"),
                _w("message_0", WidgetKind.BUTTON, "Focus Iniziale", cpath="maingui/messages/message_0"),
            ),
        )
        sink = _Sink()
        prov = _FakeProvider(_snap(win))
        ctrl = AccessibilityController(provider=prov, executor=_Exec(), speech=SpeechPipeline(sink=sink))
        ctrl.poll_once()

        # Home / End / NVDA+Tab / Quick Nav filter & jump
        ctrl.navigate_last()
        self.assertEqual(ctrl.navigation.current_index, len(ctrl.navigation.current_view.items) - 1)
        ctrl.navigate_first()
        self.assertEqual(ctrl.navigation.current_index, 0)
        ctrl.read_where_am_i()
        self.assertIn("HUD Partita", sink.spoken[-1])
        self.assertIn("sezione", sink.spoken[-1])

        matches = filter_view_items(ctrl.navigation.current_view, "fisica")
        self.assertEqual(len(matches), 1)
        ctrl.jump_to_item_index(matches[0][0])
        self.assertIn("Ricerca Fisica", sink.spoken[-1])

        # New alert arrives -> spoken in STANDARD and stored in history
        win2 = WindowSnapshot(
            name="maingui",
            template_name="interface/main.gui",
            address=0x8000,
            source="maingui",
            visible=True,
            enabled=True,
            active=True,
            z_index=10,
            widgets=(
                _w("alert_0", WidgetKind.BUTTON, "Ricerca Fisica", cpath="maingui/alerts/alert_0"),
                _w("alert_1", WidgetKind.BUTTON, "Nave Scientifica inattiva", cpath="maingui/alerts/alert_1"),
                _w("message_0", WidgetKind.BUTTON, "Nuova tecnologia", cpath="maingui/messages/message_0"),
            ),
        )
        prov.snap = _snap(win2)
        ctrl.poll_once()
        self.assertTrue(any("Nave Scientifica inattiva" in s for s in sink.spoken))
        self.assertTrue(any("Nuova tecnologia" in s for s in sink.spoken))
        self.assertGreaterEqual(len(ctrl.feed_history), 2)
        ctrl.navigate_history("last")
        self.assertIn("annuncio", sink.spoken[-1])

        # Verbosity toggle
        self.assertEqual(ctrl.cycle_feed_verbosity(), FeedVerbosity.ESSENTIAL)
        self.assertIn("Essenziale", sink.spoken[-1])

    def test_v11_governance_invariants(self) -> None:
        self.assertRegex(ADDON_VERSION, r"^\d+\.\d+\.\d+$")
        manifest = (_REPO_ROOT / "addon" / "manifest.ini").read_text(encoding="utf-8")
        self.assertIn(f"version = {ADDON_VERSION}", manifest)

        router = _REPO_ROOT / "addon" / "appModules" / "stellaris.py"
        lines = router.read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(len(lines), 250, f"stellaris.py has {len(lines)} lines")

        # AST purity across ALL modules in stellaris_core/
        for py_file in (_APPMODULES / "stellaris_core").rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for a in node.names:
                        self.assertNotIn(a.name.split(".")[0], {"ctypes", "stellaris_platform", "wx", "api"}, str(py_file))
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotIn(node.module.split(".")[0], {"ctypes", "stellaris_platform", "wx", "api"}, str(py_file))

        # Zero WriteProcessMemory in addon/
        for py_file in (_REPO_ROOT / "addon").rglob("*.py"):
            self.assertNotIn("WriteProcessMemory", py_file.read_text(encoding="utf-8"), str(py_file))

        # UTF-8 without BOM & CRLF on all Lotto 12A files
        for rel in (
            "addon/appModules/stellaris.py",
            "addon/appModules/stellaris_core/models.py",
            "addon/appModules/stellaris_core/widget_labels.py",
            "addon/appModules/stellaris_core/announcement_feed.py",
            "addon/appModules/stellaris_core/navigation.py",
            "addon/appModules/stellaris_core/views/builder.py",
            "addon/appModules/stellaris_core/help_catalog.py",
            "addon/appModules/stellaris_core/controller.py",
            "addon/appModules/stellaris_core/version.py",
            "addon/appModules/stellaris_platform/oldgui_reader.py",
            "addon/appModules/stellaris_platform/quick_navigator_dialog.py",
            "addon/manifest.ini",
            "CHANGELOG.md",
            "README.md",
            "addon/doc/it/readme.html",
            "addon/doc/en/readme.html",
            "docs/manuale_utente/README.md",
            "tests/test_lotto12a_accessibility_polish.py",
        ):
            raw = (_REPO_ROOT / rel).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM in {rel}")
            self.assertNotIn(b"\n", raw.replace(b"\r\n", b""), f"Non-CRLF in {rel}")


if __name__ == "__main__":
    unittest.main()
