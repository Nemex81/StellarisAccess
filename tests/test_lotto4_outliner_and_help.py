"""Unit tests for Lotto 4 (v0.4.0): virtualized Outliner, General/Contextual Help, and invariants."""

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

from stellaris_core.controller import AccessibilityController
from stellaris_core.help_catalog import (
    build_context_help_view,
    build_global_help_categories,
    build_global_help_view,
    format_context_help_text,
    format_global_help_text,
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
from stellaris_core.speech_pipeline import SpeechPipeline
from stellaris_core.version import ADDON_VERSION
from stellaris_core.views.builder import build_virtual_view
from stellaris_core.views.models import VirtualItem, VirtualItemKind, VirtualView
from stellaris_core.views.outliner_view import build_outliner_view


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
        self.beeps: list[tuple[float, int]] = []

    def speak(self, text: str, interrupt: bool = True) -> None:
        self.spoken.append(text)

    def cancel(self) -> None:
        pass

    def beep(self, hz: float, length_ms: int, volume: int = 50) -> None:
        self.beeps.append((hz, length_ms))

    def tone(self, hz: float, length_ms: int, volume: int = 50) -> None:
        self.beeps.append((hz, length_ms))


class _FakeProvider:
    def __init__(self, snap: ProbeSnapshot) -> None:
        self.snap = snap

    def read_snapshot(self) -> ProbeSnapshot:
        return self.snap


class _FakeExecutor:
    def __init__(self) -> None:
        self.clicks: list[tuple[int, int]] = []
        self.escapes: int = 0
        self.keys: list[int] = []

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        self.clicks.append((x, y))
        return (True, "ok")

    def send_escape(self) -> tuple[bool, str]:
        self.escapes += 1
        return (True, "ok")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        self.keys.append(vk)
        return (True, "ok")


def _with_overlay(base: ProbeSnapshot, name: str, text: str) -> ProbeSnapshot:
    overlay = WindowSnapshot(
        name=name,
        template_name=f"interface/{name}.gui",
        address=0x900000,
        source=name,
        visible=True,
        enabled=True,
        active=True,
        z_index=500,
        widgets=(
            RawWidgetNode(
                address=0x900010,
                name="header",
                kind=WidgetKind.TEXT,
                text=text,
                visible=True,
                enabled=True,
                transparent=False,
                checked=None,
                focused=False,
                covered=False,
                z_index=501,
                rect=GuiRect(10, 10, 120, 20, ScreenPoint(70, 20)),
                container_path=f"{name}/header",
            ),
        ),
    )
    deactivated = tuple(
        WindowSnapshot(
            name=w.name,
            template_name=w.template_name,
            address=w.address,
            source=w.source,
            visible=w.visible,
            enabled=w.enabled,
            active=False,
            z_index=w.z_index,
            widgets=w.widgets,
        )
        for w in base.windows
    )
    return ProbeSnapshot(
        status=base.status,
        reason=base.reason,
        timestamp=base.timestamp + 1.0,
        process_id=base.process_id,
        build_version=base.build_version,
        active_window_name=name,
        focused_widget_addr=0,
        viewport=base.viewport,
        windows=deactivated + (overlay,),
        read_duration_ms=base.read_duration_ms,
        stats=base.stats,
    )


class TestLotto4OutlinerAndHelp(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.snap_path = REPO_ROOT / "snapshots" / "lotto4_outliner_it.json"
        cls.snap = _load_snapshot(cls.snap_path)

    def _make_controller(self, snap: ProbeSnapshot | None = None):
        sink = _RecordingSink()
        provider = _FakeProvider(snap if snap is not None else self.snap)
        executor = _FakeExecutor()
        ctrl = AccessibilityController(
            provider=provider,
            executor=executor,
            speech=SpeechPipeline(sink=sink),
        )
        return ctrl, provider, executor, sink

    def test_text_describe_includes_value(self) -> None:
        item = VirtualItem(
            item_id="hud:res:energy",
            label="Crediti Energetici",
            value="283 +83",
            kind=VirtualItemKind.TEXT,
            enabled=True,
            checked=None,
            focused=False,
            section="Risorse",
            target_point=None,
        )
        self.assertEqual(item.describe(1, 5), "Crediti Energetici: 283 +83, 1 di 5")

    def test_real_snapshot_outliner_view(self) -> None:
        view = build_outliner_view(self.snap)
        self.assertEqual(view.view_id, "outliner")
        self.assertTrue(view.escape_closes)
        self.assertIn("Schede Outliner", view.sections)
        self.assertIn("Settori", view.sections)
        self.assertIn("Flotte Militari", view.sections)
        self.assertIn("Navi di Servizio", view.sections)
        self.assertIn("Cantieri Navali", view.sections)
        self.assertIn("Azioni Outliner", view.sections)

        labels = [i.label for i in view.items]
        # Planet prefix sector_capital cleaned, military_power cleaned, NBSP normalized.
        self.assertTrue(any("Terra, Capitale Imperiale, sistema Sole" == l for l in labels), labels)
        self.assertTrue(any("1ª Flotta, potenza 177, navi 15/50 (15), sistema Sole" == l for l in labels), labels)
        self.assertTrue(any("UNS Asimov, Nave Scientifica, sistema Sole" == l for l in labels), labels)
        self.assertTrue(any("Stazione Sole, Cantiere Navale, potenza 669, sistema Sole" == l for l in labels), labels)
        self.assertFalse(any("sector_capital" in l or "military_power" in l or "\xa0" in l for l in labels))

        # Category header without background rect still gets clickable fallback from title text!
        cat_fleet = next(i for i in view.items if i.item_id == "outliner:cat:flotte_militari")
        self.assertTrue(cat_fleet.enabled)
        self.assertIsNotNone(cat_fleet.target_point)

        # Duplicate names check inside helper via synthetic snapshot
        self.assertEqual(
            next(i for i in view.items if i.item_id == "outliner:item:navi_di_servizio:uns_asimov").target_point,
            ScreenPoint(1152, 518),
        )

    def test_zero_focus_drop_on_reorder_and_stat_change(self) -> None:
        ctrl, provider, _ex, _sink = self._make_controller()
        ctrl.poll_once()
        ctrl.toggle_outliner_mode()
        self.assertEqual(ctrl.navigation.current_view.view_id, "outliner")

        # Move to UNS Asimov
        idx_asimov = next(
            idx for idx, it in enumerate(ctrl.navigation.current_view.items)
            if "uns_asimov" in it.item_id
        )
        ctrl.navigation._current_index = idx_asimov
        ctrl.navigation._remember_current()
        orig_id = ctrl.navigation.current_item().item_id

        # Mutate snapshot: swap UNS Asimov (row_1 -> row_0) and change location Sole -> Alfa Centauri
        new_wins = []
        for w in self.snap.windows:
            if w.name != "outliner":
                new_wins.append(w)
                continue
            new_nodes = []
            for n in w.widgets:
                path = n.container_path
                txt = n.text
                if "/row_2/list/row_1/" in path:
                    path = path.replace("/row_2/list/row_1/", "/row_2/list/row_0/")
                    if n.name == "location":
                        txt = "Alfa Centauri"
                elif "/row_2/list/row_0/" in path:
                    path = path.replace("/row_2/list/row_0/", "/row_2/list/row_1/")
                new_nodes.append(
                    RawWidgetNode(
                        address=n.address, name=n.name, kind=n.kind, text=txt,
                        visible=n.visible, enabled=n.enabled, transparent=n.transparent,
                        checked=n.checked, focused=n.focused, covered=n.covered,
                        z_index=n.z_index, rect=n.rect, container_path=path,
                        paired_text_name=n.paired_text_name,
                    )
                )
            new_wins.append(
                WindowSnapshot(w.name, w.template_name, w.address, w.source, w.visible, w.enabled, w.active, w.z_index, tuple(new_nodes))
            )
        provider.snap = ProbeSnapshot(
            self.snap.status, self.snap.reason, self.snap.timestamp + 2.0,
            self.snap.process_id, self.snap.build_version, self.snap.active_window_name,
            self.snap.focused_widget_addr, self.snap.viewport, tuple(new_wins),
            self.snap.read_duration_ms, self.snap.stats,
        )
        ctrl.poll_once()
        cur = ctrl.navigation.current_item()
        self.assertIsNotNone(cur)
        self.assertEqual(cur.item_id, orig_id)
        self.assertIn("Alfa Centauri", cur.label)

    def test_outliner_open_subview_return_same_row_and_escape_to_hud(self) -> None:
        ctrl, provider, ex, sink = self._make_controller()
        ctrl.poll_once()
        ctrl.toggle_outliner_mode()
        self.assertTrue(ctrl.outliner_mode)
        self.assertTrue(ctrl.should_passthrough_space())

        # HUD shortcuts work inside Outliner
        sink.spoken.clear()
        ctrl.read_hud_time()
        self.assertTrue(any("Tempo:" in s for s in sink.spoken))
        sink.spoken.clear()
        ctrl.read_hud_resources()
        self.assertTrue(any("Risorse:" in s for s in sink.spoken))

        # Focus Terra and simulate opening planet_view
        idx_terra = next(
            idx for idx, it in enumerate(ctrl.navigation.current_view.items)
            if it.item_id == "outliner:item:settori:terra"
        )
        ctrl.navigation._current_index = idx_terra
        ctrl.navigation._remember_current()
        ctrl.activate_current()
        self.assertIn((1150, 318), ex.clicks)

        provider.snap = _with_overlay(self.snap, "planet_view", "Terra")
        ctrl.poll_once()
        self.assertEqual(ctrl.navigation.current_view.view_id, "planet_view")
        self.assertEqual(ctrl.navigation.current_view.title, "Scheda Pianeta")
        self.assertTrue(ctrl.outliner_mode)

        # Close planet_view -> back to exact same Outliner row
        provider.snap = self.snap
        ctrl.poll_once()
        self.assertEqual(ctrl.navigation.current_view.view_id, "outliner")
        self.assertEqual(ctrl.navigation.current_item().item_id, "outliner:item:settori:terra")

        # Escape on Outliner exits to maingui WITHOUT sending Escape to Stellaris!
        ex.escapes = 0
        self.assertTrue(ctrl.go_back())
        self.assertEqual(ex.escapes, 0)
        self.assertFalse(ctrl.outliner_mode)
        self.assertEqual(ctrl.navigation.current_view.view_id, "maingui")

    def test_collapsed_outliner_fallback_sends_toggle(self) -> None:
        collapsed_ol = WindowSnapshot(
            name="outliner",
            template_name="interface/outliner.gui",
            address=0x555,
            source="outliner",
            visible=True,
            enabled=True,
            active=False,
            z_index=10,
            widgets=(
                RawWidgetNode(
                    address=0x556,
                    name="tabbed_outliner_toggle",
                    kind=WidgetKind.BUTTON,
                    text="",
                    visible=True,
                    enabled=True,
                    transparent=False,
                    checked=None,
                    focused=False,
                    covered=False,
                    z_index=10,
                    rect=GuiRect(1236, 160, 32, 32, ScreenPoint(1252, 176)),
                    container_path="outliner/controller/outliner_toggle_window/tabbed_outliner_toggle",
                ),
            ),
        )
        base_wins = tuple(w for w in self.snap.windows if w.name != "outliner") + (collapsed_ol,)
        snap = ProbeSnapshot(
            self.snap.status, self.snap.reason, self.snap.timestamp, self.snap.process_id,
            self.snap.build_version, self.snap.active_window_name, 0, self.snap.viewport,
            base_wins, 1.0, {},
        )
        ctrl, _provider, ex, sink = self._make_controller(snap)
        ctrl.poll_once()
        ctrl.toggle_outliner_mode()
        self.assertEqual(ex.clicks, [(1252, 176)])
        self.assertTrue(any("Apertura Outliner" in s for s in sink.spoken))

    def test_general_and_contextual_help_overlays(self) -> None:
        cats = build_global_help_categories()
        self.assertGreaterEqual(len(cats), 4)
        gview = build_global_help_view()
        self.assertEqual(gview.view_id, "help:global")
        self.assertIn("Alt O", format_global_help_text())

        ctrl, _provider, ex, sink = self._make_controller()
        ctrl.poll_once()
        ctrl.toggle_outliner_mode()
        orig_id = ctrl.navigation.current_item().item_id

        # Open global help -> opens categories -> navigate -> enter category -> does NOT click game
        ctrl.toggle_global_help()
        self.assertEqual(ctrl.help_mode, "global")
        self.assertEqual(ctrl.navigation.current_view.view_id, "help:global")
        self.assertEqual(ctrl.navigation.current_view.focus_key, "help:global:categories")
        ctrl.navigate_next()
        ctrl.activate_current()
        self.assertEqual(ctrl.navigation.current_view.focus_key, "help:global:cat:controls")
        self.assertEqual(ex.clicks, [])
        # Background poll does NOT dismiss help overlay
        ctrl.poll_once()
        self.assertEqual(ctrl.navigation.current_view.view_id, "help:global")
        # First Escape returns to categories; second Escape closes help and restores Outliner + exact row
        self.assertTrue(ctrl.go_back())
        self.assertEqual(ctrl.navigation.current_view.focus_key, "help:global:categories")
        self.assertEqual(ctrl.navigation.current_item().item_id, "help:cat:controls")
        self.assertTrue(ctrl.go_back())
        self.assertEqual(ctrl.help_mode, "")
        self.assertEqual(ctrl.navigation.current_view.view_id, "outliner")
        self.assertEqual(ctrl.navigation.current_item().item_id, orig_id)

        # Contextual help for Outliner
        ctrl.toggle_context_help()
        self.assertEqual(ctrl.help_mode, "context")
        self.assertIn("Outliner", ctrl.navigation.current_view.title)
        ctrl.toggle_context_help()
        self.assertEqual(ctrl.help_mode, "")
        self.assertEqual(ctrl.navigation.current_view.view_id, "outliner")

        # Dynamic hints on settings view containing sliders/spinners/editbox
        settings_mock = VirtualView(
            view_id="settings_view",
            title="Impostazioni",
            subtitle="Audio",
            sections=("Controlli",),
            items=(
                VirtualItem("s1", "Volume", "0.8", VirtualItemKind.SLIDER, True, None, False, "Controlli", ScreenPoint(1, 1)),
                VirtualItem("s2", "Lingua", "Italiano", VirtualItemKind.SPIN_OPTION, True, None, False, "Controlli", ScreenPoint(1, 1)),
                VirtualItem("s3", "Cerca", "", VirtualItemKind.EDITBOX, True, None, False, "Controlli", ScreenPoint(1, 1)),
            ),
            escape_closes=True,
        )
        cview = build_context_help_view(settings_mock)
        ctx_text = " ".join(f"{i.label} {i.value}" for i in cview.items)
        self.assertIn("Cursori presenti", ctx_text)
        self.assertIn("Selettori presenti", ctx_text)
        self.assertIn("Campi di testo presenti", ctx_text)
        self.assertIn("Impostazioni", format_context_help_text(settings_mock))

        # Generic planet_view contextual help
        pview = build_virtual_view(_with_overlay(self.snap, "planet_view", "Terra"))
        self.assertIn("Scheda Pianeta", build_context_help_view(pview).title)
        self.assertTrue(len(sink.spoken) > 0)

    def test_version_and_governance_invariants(self) -> None:
        self.assertRegex(ADDON_VERSION, r"^\d+\.\d+\.\d+$")
        router = APP_MODULES / "stellaris.py"
        lines = router.read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(len(lines), 250, f"stellaris.py has {len(lines)} lines (>250)")

        forbidden_imports = {"ctypes", "wx", "api", "gui", "NVDAObjects", "appModuleHandler", "scriptHandler", "win32api", "win32gui"}
        for py in (APP_MODULES / "stellaris_core").rglob("*.py"):
            tree = ast.parse(py.read_text(encoding="utf-8"), filename=str(py))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotIn(alias.name.split(".")[0], forbidden_imports, str(py))
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotIn(node.module.split(".")[0], forbidden_imports, str(py))

        for py in (APP_MODULES).rglob("*.py"):
            src = py.read_text(encoding="utf-8")
            self.assertNotIn("WriteProcessMemory", src, str(py))

        # Verify UTF-8 without BOM and CRLF on all new/modified files
        for rel in (
            "addon/appModules/stellaris.py",
            "addon/appModules/stellaris_core/controller.py",
            "addon/appModules/stellaris_core/help_catalog.py",
            "addon/appModules/stellaris_core/version.py",
            "addon/appModules/stellaris_core/views/builder.py",
            "addon/appModules/stellaris_core/views/models.py",
            "addon/appModules/stellaris_core/views/outliner_view.py",
            "addon/appModules/stellaris_platform/oldgui_reader.py",
            "addon/appModules/stellaris_platform/oldgui_schema.json",
            "addon/manifest.ini",
            "addon/doc/it/readme.html",
            "addon/doc/en/readme.html",
        ):
            raw = (REPO_ROOT / rel).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM found in {rel}")
            self.assertNotIn(b"\n", raw.replace(b"\r\n", b""), f"Bare LF found in {rel}")


if __name__ == "__main__":
    unittest.main()
