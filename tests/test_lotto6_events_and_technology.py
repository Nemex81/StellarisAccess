"""Unit tests for Lotto 6 (v0.5.0): Events (eventwindow.gui) and Technology View."""

from __future__ import annotations

import ast
import json
from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
APP_MODULES = REPO_ROOT / "addon" / "appModules"
if str(APP_MODULES) not in sys.path:
    sys.path.insert(0, str(APP_MODULES))

from stellaris_core.controller import AccessibilityController, VK_F4
from stellaris_core.help_catalog import build_context_help_view, format_global_help_text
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
from stellaris_core.speech_priority import SpeechPriority
from stellaris_core.version import ADDON_VERSION
from stellaris_core.views.event_view import (
    build_event_view,
    format_event_announcement,
    format_event_full_text,
)
from stellaris_core.views.technology_view import build_technology_view, format_technology_summary


def _load_snapshot(path: Path) -> ProbeSnapshot:
    data = json.loads(path.read_text(encoding="utf-8"))
    vp_raw = data.get("viewport")
    vp = (
        ViewportInfo(
            logical_width=vp_raw["logical_width"],
            logical_height=vp_raw["logical_height"],
            scale_x=vp_raw["scale_x"],
            scale_y=vp_raw["scale_y"],
            viewport_width=vp_raw["viewport_width"],
            viewport_height=vp_raw["viewport_height"],
            viewport_offset_x=vp_raw["viewport_offset_x"],
            viewport_offset_y=vp_raw["viewport_offset_y"],
        )
        if vp_raw
        else None
    )
    windows: list[WindowSnapshot] = []
    for w in data["windows"]:
        nodes: list[RawWidgetNode] = []
        for n in w["widgets"]:
            r_raw = n.get("rect")
            rect = None
            if r_raw:
                cc_raw = r_raw.get("client_center")
                cc = ScreenPoint(cc_raw["x"], cc_raw["y"]) if cc_raw else None
                rect = GuiRect(
                    x=float(r_raw["x"]),
                    y=float(r_raw["y"]),
                    width=float(r_raw["width"]),
                    height=float(r_raw["height"]),
                    client_center=cc,
                )
            nodes.append(
                RawWidgetNode(
                    address=int(n["address"], 16),
                    name=n["name"],
                    kind=WidgetKind(n["kind"]),
                    text=n["text"],
                    visible=bool(n["visible"]),
                    enabled=bool(n["enabled"]),
                    transparent=bool(n["transparent"]),
                    checked=n["checked"],
                    focused=bool(n["focused"]),
                    covered=bool(n["covered"]),
                    z_index=int(n["z_index"]),
                    rect=rect,
                    container_path=n["container_path"],
                    paired_text_name=n.get("paired_text_name"),
                )
            )
        windows.append(
            WindowSnapshot(
                name=w["name"],
                template_name=w["template_name"],
                address=int(w["address"], 16),
                source=w["source"],
                visible=bool(w["visible"]),
                enabled=bool(w["enabled"]),
                active=bool(w["active"]),
                z_index=int(w["z_index"]),
                widgets=tuple(nodes),
            )
        )
    return ProbeSnapshot(
        status=ProviderStatus(data["status"]),
        reason=data["reason"],
        timestamp=float(data["timestamp"]),
        process_id=int(data["process_id"]),
        build_version=data["build_version"],
        active_window_name=data["active_window_name"],
        focused_widget_addr=int(data["focused_widget_addr"], 16),
        viewport=vp,
        windows=tuple(windows),
        read_duration_ms=float(data["read_duration_ms"]),
        stats=dict(data.get("stats", {})),
    )


class _RecordingSink:
    def __init__(self) -> None:
        self.spoken: list[str] = []

    def speak(self, text: str, interrupt: bool = True) -> None:
        self.spoken.append(text)

    def cancel(self) -> None:
        pass

    def tone(self, _hz: float, _dur: int, volume: int = 50) -> None:
        pass


class _Provider:
    def __init__(self, snap: ProbeSnapshot) -> None:
        self.snap = snap

    def read_snapshot(self) -> ProbeSnapshot:
        return self.snap


class _Executor:
    def __init__(self) -> None:
        self.clicks: list[tuple[int, int]] = []
        self.keys: list[int] = []
        self.escapes: int = 0

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        self.clicks.append((x, y))
        return (True, "ok")

    def send_escape(self) -> tuple[bool, str]:
        self.escapes += 1
        return (True, "ok")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        self.keys.append(vk)
        return (True, "ok")


def _make_event_snapshot(base: ProbeSnapshot) -> ProbeSnapshot:
    ev_win = WindowSnapshot(
        name="event_window",
        template_name="interface/eventwindow.gui",
        address=0xDEAD0000,
        source="event_window",
        visible=True,
        enabled=True,
        active=True,
        z_index=600,
        widgets=(
            RawWidgetNode(0xDEAD0010, "Title", WidgetKind.TEXT, "Segnale Misterioso", True, True, False, None, False, False, 601, GuiRect(400, 100, 300, 30, ScreenPoint(550, 115)), "event_window/Title"),
            RawWidgetNode(0xDEAD0020, "event_chain", WidgetKind.TEXT, "Anomalia su Proxima", True, True, False, None, False, False, 601, GuiRect(400, 140, 300, 20, ScreenPoint(550, 150)), "event_window/event_chain"),
            RawWidgetNode(0xDEAD0030, "description", WidgetKind.TEXT, "I sensori hanno rilevato un impulso proveniente dalla luna ghiacciata.", True, True, False, None, False, False, 602, GuiRect(400, 180, 420, 90, ScreenPoint(610, 225)), "event_window/description_frame/description"),
            RawWidgetNode(0xDEAD0040, "event_option_button_0", WidgetKind.BUTTON, "Indaghiamo subito", True, True, False, None, False, False, 603, GuiRect(420, 320, 400, 32, ScreenPoint(620, 336)), "event_window/options/event_option_button_0"),
            RawWidgetNode(0xDEAD0050, "event_option_button_1", WidgetKind.BUTTON, "Richiede scienziato livello 3", True, False, False, None, False, False, 603, GuiRect(420, 360, 400, 32, ScreenPoint(620, 376)), "event_window/options/event_option_button_1"),
        ),
    )
    deact = tuple(
        WindowSnapshot(w.name, w.template_name, w.address, w.source, w.visible, w.enabled, False, w.z_index, w.widgets)
        for w in base.windows
    )
    return ProbeSnapshot(
        base.status, base.reason, base.timestamp + 1.0, base.process_id,
        base.build_version, "event_window", 0, base.viewport,
        deact + (ev_win,), base.read_duration_ms, base.stats,
    )


class TestLotto6EventsAndTechnology(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tv_snap = _load_snapshot(REPO_ROOT / "snapshots" / "lotto6_technology_view_it.json")
        cls.sel_snap = _load_snapshot(REPO_ROOT / "snapshots" / "lotto6_technology_select_it.json")

    def test_real_technology_overview_snapshot(self) -> None:
        view = build_technology_view(self.tv_snap)
        self.assertEqual(view.view_id, "technology_view")
        self.assertEqual(view.title, "Ricerca Scientifica")
        self.assertIn("Fisica", view.sections)
        self.assertIn("Sociologia", view.sections)
        self.assertIn("Ingegneria", view.sections)
        self.assertIn("Azioni Tecnologia", view.sections)

        fisica_active = next(i for i in view.items if i.item_id == "tech:active:fisica")
        self.assertEqual(fisica_active.label, "Modulazione dei Campi")
        self.assertIn("0/1100", fisica_active.value)
        self.assertIn("85 mesi rimanenti", fisica_active.value)

        unlocks = next(i for i in view.items if i.item_id == "tech:unlocks:fisica")
        self.assertNotIn("job_technician", unlocks.value)
        self.assertNotIn("\xa0", unlocks.value)
        self.assertIn("Tecnici: +5%", unlocks.value)

        summary = format_technology_summary(view)
        self.assertIn("Fisica: Modulazione dei Campi", summary)
        self.assertIn("Sociologia: nessuna ricerca attiva", summary)
        self.assertIn("Ingegneria: nessuna ricerca attiva", summary)

        # Escape on overview clicks tech:action:close instead of raw Escape
        sink = _RecordingSink()
        prov = _Provider(self.tv_snap)
        ex = _Executor()
        ctrl = AccessibilityController(prov, ex, SpeechPipeline(sink=sink))
        ctrl.poll_once()
        self.assertEqual(ctrl.navigation.current_view.title, "Ricerca Scientifica")
        self.assertTrue(ctrl.go_back())
        self.assertEqual(ex.escapes, 0)
        self.assertEqual(len(ex.clicks), 1)
        close_item = next(i for i in view.items if i.item_id == "tech:action:close")
        self.assertEqual(ex.clicks[0], (close_item.target_point.x, close_item.target_point.y))

    def test_real_technology_select_snapshot_and_escape_closes_subpanel_first(self) -> None:
        view = build_technology_view(self.sel_snap)
        self.assertEqual(view.title, "Scegli Tecnologia")
        self.assertIn("Sociologia", view.subtitle)
        labels = [i.label for i in view.items]
        self.assertTrue(any("Supporto alle Flotte, costo 1375" in l for l in labels), labels)
        self.assertTrue(any("Mappatura Genetica, costo 1100" in l for l in labels), labels)
        self.assertTrue(any("Unificazione Sociale, costo 1100" in l for l in labels), labels)
        # Ensure inline icon tokens are stripped cleanly
        self.assertFalse(any(" unity " in l.lower() or "job_" in l.lower() for l in labels))

        sink = _RecordingSink()
        prov = _Provider(self.sel_snap)
        ex = _Executor()
        ctrl = AccessibilityController(prov, ex, SpeechPipeline(sink=sink))
        ctrl.poll_once()
        self.assertEqual(ctrl.navigation.current_view.title, "Scegli Tecnologia")
        # Escape clicks select_window/close instead of sending raw Escape to close all tech view
        self.assertTrue(ctrl.go_back())
        self.assertEqual(ex.escapes, 0)
        self.assertEqual(len(ex.clicks), 1)

        # Open tech via Alt+K helper
        ctrl.open_technology_view()
        self.assertIn(VK_F4, ex.keys)

    def test_event_view_critical_priority_disabled_option_and_full_text(self) -> None:
        ev_snap = _make_event_snapshot(self.tv_snap)
        ev_view = build_event_view(ev_snap)
        self.assertEqual(ev_view.view_id, "event_window")
        self.assertFalse(ev_view.escape_closes)
        ann = format_event_announcement(ev_view)
        self.assertIn("Nuovo evento", ann)
        self.assertIn("Segnale Misterioso", ann)
        self.assertIn("2 opzioni disponibili", ann)
        full = format_event_full_text(ev_view)
        self.assertIn("impulso proveniente dalla luna ghiacciata", full)
        self.assertIn("(disabilitata)", full)

        # Verify controller emits CRITICAL speech priority on event arrival
        recorded_priorities: list[SpeechPriority] = []
        sink = _RecordingSink()
        sp = SpeechPipeline(sink=sink)
        orig_say = sp.say

        def _spy_say(text, priority=SpeechPriority.NAVIGATION, interrupt=True, dedup_key=""):
            recorded_priorities.append(priority)
            return orig_say(text, priority=priority, interrupt=interrupt, dedup_key=dedup_key)

        sp.say = _spy_say  # type: ignore[method-assign]
        prov = _Provider(self.tv_snap)
        ex = _Executor()
        ctrl = AccessibilityController(prov, ex, sp)
        ctrl.poll_once()
        prov.snap = ev_snap
        ctrl.poll_once()
        self.assertIn(SpeechPriority.CRITICAL, recorded_priorities)
        self.assertEqual(ctrl.navigation.current_view.view_id, "event_window")

        # Numpad / reads full event text
        sink.spoken.clear()
        ctrl.read_summary()
        self.assertTrue(any("Opzioni:" in s for s in sink.spoken))

        # Contextual help entries
        self.assertIn("Evento", build_context_help_view(ev_view).title)
        self.assertIn("Ricerca Scientifica", build_context_help_view(build_technology_view(self.tv_snap)).title)
        self.assertIn("Alt K", format_global_help_text())

    def test_v050_governance_invariants(self) -> None:
        self.assertRegex(ADDON_VERSION, r"^\d+\.\d+\.\d+$")
        router = APP_MODULES / "stellaris.py"
        lines = router.read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(len(lines), 250, f"stellaris.py has {len(lines)} lines (>250)")

        forbidden = {"ctypes", "wx", "api", "gui", "NVDAObjects", "appModuleHandler", "scriptHandler", "win32api", "win32gui"}
        for py in (APP_MODULES / "stellaris_core").rglob("*.py"):
            tree = ast.parse(py.read_text(encoding="utf-8"), filename=str(py))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotIn(alias.name.split(".")[0], forbidden, str(py))
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotIn(node.module.split(".")[0], forbidden, str(py))

        for py in APP_MODULES.rglob("*.py"):
            self.assertNotIn("WriteProcessMemory", py.read_text(encoding="utf-8"), str(py))

        for rel in (
            "addon/appModules/stellaris.py",
            "addon/appModules/stellaris_core/controller.py",
            "addon/appModules/stellaris_core/help_catalog.py",
            "addon/appModules/stellaris_core/version.py",
            "addon/appModules/stellaris_core/views/builder.py",
            "addon/appModules/stellaris_core/views/event_view.py",
            "addon/appModules/stellaris_core/views/technology_view.py",
            "addon/appModules/stellaris_platform/oldgui_reader.py",
            "addon/appModules/stellaris_platform/oldgui_schema.json",
            "addon/manifest.ini",
            "addon/doc/it/readme.html",
            "addon/doc/en/readme.html",
        ):
            raw = (REPO_ROOT / rel).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM in {rel}")
            self.assertNotIn(b"\n", raw.replace(b"\r\n", b""), f"Bare LF in {rel}")


if __name__ == "__main__":
    unittest.main()
