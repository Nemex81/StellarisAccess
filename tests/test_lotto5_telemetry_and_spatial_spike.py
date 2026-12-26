"""Unit tests for v0.4.5: dual-level telemetry logger and Lotto 5 spatial spike."""

from __future__ import annotations

import ast
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
APP_MODULES = REPO_ROOT / "addon" / "appModules"
if str(APP_MODULES) not in sys.path:
    sys.path.insert(0, str(APP_MODULES))

from stellaris_core.controller import AccessibilityController, VK_F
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
from stellaris_core.telemetry import TelemetryRecorder, redact_edit_text, sanitize_json_value
from stellaris_core.version import ADDON_VERSION
from stellaris_core.views.builder import build_virtual_view
from stellaris_core.views.fleet_view import build_fleet_view, format_fleet_orders_summary
from stellaris_core.views.gotobox_view import build_gotobox_view
from stellaris_platform import win32_memory_backend as wmb
from stellaris_platform.runtime_logger import RuntimeFileLogger, RuntimeLogLevel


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


class _Sink:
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
        self.rclicks: list[tuple[int, int]] = []
        self.keys: list[int] = []
        self.escapes: int = 0

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        self.clicks.append((x, y))
        return (True, "ok")

    def right_click_client(self, x: int, y: int) -> tuple[bool, str]:
        self.rclicks.append((x, y))
        return (True, "ok")

    def send_escape(self) -> tuple[bool, str]:
        self.escapes += 1
        return (True, "ok")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        self.keys.append(vk)
        return (True, "ok")


class TestLotto5TelemetryAndSpatialSpike(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.fv_snap = _load_snapshot(REPO_ROOT / "snapshots" / "lotto5_fleet_view_it.json")
        cls.gb_snap = _load_snapshot(REPO_ROOT / "snapshots" / "lotto5_gotobox_it.json")

    def test_runtime_logger_dual_level_persistence_and_filtering(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            log_dir = Path(td) / "logs"
            logger = RuntimeFileLogger(log_dir=log_dir, default_level=RuntimeLogLevel.LIGHT)
            try:
                self.assertEqual(logger.level, RuntimeLogLevel.LIGHT)
                self.assertFalse(logger.is_debug())
                logger.log_info("init", "started light")
                logger.log_debug("nav", "should be filtered")
                logger.flush()
                content = logger.log_file_path.read_text(encoding="utf-8")
                self.assertIn("started light", content)
                self.assertNotIn("should be filtered", content)

                # Hot toggle to DEBUG persists across restarts.
                self.assertEqual(logger.toggle_level(), RuntimeLogLevel.DEBUG)
                self.assertTrue(logger.is_debug())
                logger.log_debug("nav", "visible in debug")
                logger.flush()
                content2 = logger.log_file_path.read_text(encoding="utf-8")
                self.assertIn("visible in debug", content2)
                cfg = json.loads(logger.config_file_path.read_text(encoding="utf-8"))
                self.assertEqual(cfg["level"], "debug")
            finally:
                logger.close()

            reloaded = RuntimeFileLogger(log_dir=log_dir, default_level=RuntimeLogLevel.LIGHT)
            try:
                self.assertEqual(reloaded.level, RuntimeLogLevel.DEBUG)
                self.assertEqual(reloaded.toggle_level(), RuntimeLogLevel.LIGHT)
                self.assertFalse(reloaded.is_debug())
            finally:
                reloaded.close()

    def test_telemetry_redaction_and_strict_diagnostic_payload(self) -> None:
        rec = TelemetryRecorder()
        self.assertEqual(redact_edit_text("secret"), "[redatto, 6 caratteri]")
        sanitized = sanitize_json_value({"a": float("nan"), "b": float("inf"), "c": [1.23456]})
        self.assertIsNone(sanitized["a"])
        self.assertIsNone(sanitized["b"])
        self.assertEqual(sanitized["c"][0], 1.2346)

        rec.record_poll(12.5, ProviderStatus.READY, "gotobox", 13)
        rec.record_command("open_gotobox", view_id="fleet_view", detail="ok=True")
        rec.record_event("spike", "selected Alfa Centauri")
        payload = rec.build_diagnostic_payload(
            self.gb_snap,
            addon_version=ADDON_VERSION,
            controller_state={"enabled": True},
            include_raw=False,
        )
        # Ensure strict JSON serialization works and editbox text was redacted.
        encoded = json.dumps(payload, allow_nan=False)
        self.assertIn("[redatto, 1 caratteri]", encoded)
        self.assertEqual(payload["telemetry_stats"]["polls_total"], 1)
        self.assertEqual(len(payload["recent_commands"]), 1)

    def test_real_fleet_view_and_gotobox_snapshots(self) -> None:
        fv = build_fleet_view(self.fv_snap)
        self.assertEqual(fv.view_id, "fleet_view")
        self.assertEqual(fv.title, "Scheda Flotta")
        summary = format_fleet_orders_summary(fv)
        self.assertIn("UNS Asimov", summary)
        self.assertIn("Nave Scientifica", summary)
        self.assertIn("Ispeziona Proxima Centauri", summary)
        self.assertFalse(any("ship_stats_" in i.value or "\xa0" in i.value for i in fv.items))

        gb = build_gotobox_view(self.gb_snap)
        self.assertEqual(gb.view_id, "gotobox")
        self.assertEqual(gb.title, "Ricerca Rapida Sistemi")
        labels = [i.label for i in gb.items]
        for sys_name in ("Sole", "Alfa Centauri", "Ksora", "Mewash"):
            self.assertIn(sys_name, labels)
        alpha = next(i for i in gb.items if i.item_id == "gotobox:row:alfa_centauri")
        self.assertEqual(alpha.target_point, ScreenPoint(795, 249))
        # gotobox has higher modal tier than fleet_view
        self.assertEqual(self.gb_snap.active_window_name, "gotobox")
        self.assertEqual(build_virtual_view(self.gb_snap).view_id, "gotobox")

    def test_spatial_spike_controller_flow_and_log_toggle(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            log_dir = Path(td) / "logs"
            diag_dir = Path(td) / "diag"
            logger = RuntimeFileLogger(log_dir=log_dir, default_level=RuntimeLogLevel.LIGHT)
            try:
                sink = _Sink()
                prov = _Provider(self.fv_snap)
                ex = _Executor()
                ctrl = AccessibilityController(
                    provider=prov,
                    executor=ex,
                    speech=SpeechPipeline(sink=sink),
                    logger=logger,
                )
                ctrl.poll_once()
                self.assertEqual(ctrl.navigation.current_view.view_id, "fleet_view")

                # Alt+Q reads fleet orders even from another view
                sink.spoken.clear()
                ctrl.read_fleet_orders()
                self.assertTrue(any("Ispeziona Proxima Centauri" in s for s in sink.spoken))

                # Alt+F opens gotobox
                ctrl.open_gotobox()
                self.assertIn(VK_F, ex.keys)

                # Switch snapshot to gotobox and confirm contextual help
                prov.snap = self.gb_snap
                ctrl.poll_once()
                self.assertEqual(ctrl.navigation.current_view.view_id, "gotobox")
                ctx = build_context_help_view(ctrl.navigation.current_view)
                self.assertIn("Ricerca Rapida Sistemi", ctx.title)

                # Close gotobox, trigger Ctrl+Shift+Enter right-click center order
                prov.snap = self.fv_snap
                ctrl.poll_once()
                ctrl.issue_map_center_order()
                self.assertEqual(ex.rclicks, [(640, 360)])

                # Toggle log level via controller and save diagnostic payload
                self.assertEqual(ctrl.toggle_log_level(), "debug")
                self.assertIn("log debug", ctrl.get_status_text())
                out = ctrl.save_diagnostic_snapshot(diag_dir)
                self.assertIsNotNone(out)
                saved = json.loads(out.read_text(encoding="utf-8"))
                self.assertEqual(saved["session"]["log_level"], "debug")
                self.assertRegex(saved["session"]["addon_version"], r"^\d+\.\d+\.\d+$")
                self.assertIn("Alt F", format_global_help_text())
                self.assertIn("Alt Shift L", format_global_help_text())
                logger.flush()
            finally:
                logger.close()

    def test_send_single_right_click_scales_4k_dpi(self) -> None:
        calls: list[tuple[str, tuple[object, ...]]] = []

        class _FakeU32:
            def IsWindow(self, _h): return True
            def IsWindowVisible(self, _h): return True
            def GetWindowThreadProcessId(self, _h, p_pid):
                p_pid._obj.value = 1234
                return 1
            def GetForegroundWindow(self): return 99
            def IsIconic(self, _h): return False
            def SetCursorPos(self, x, y):
                calls.append(("cursor", (x, y)))
                return True
            def PostMessageW(self, _h, msg, _w, _l):
                calls.append(("post", (msg,)))
                return True

        with (
            mock.patch.object(wmb, "_U32", _FakeU32()),
            mock.patch.object(wmb, "get_client_rect_size", return_value=(3840, 2160)),
            mock.patch.object(wmb, "get_client_origin_screen", return_value=(0, 0)),
            mock.patch.object(wmb, "_focus_window_strict", return_value=True),
            mock.patch.object(wmb, "_to_virtual_abs", return_value=(32768, 32768, 0xC000)),
            mock.patch.object(wmb, "_send_mouse_input", return_value=1),
        ):
            ok, reason = wmb.send_single_right_click(
                99, 640, 360, expected_pid=1234, source_viewport=(1280, 720),
                hover_delay_s=0.0, hold_delay_s=0.0, post_delay_s=0.0,
            )
        self.assertTrue(ok, reason)
        self.assertIn(("cursor", (1920, 1080)), calls)
        self.assertIn("client(1920,1080)", reason)

    def test_v045_governance_invariants(self) -> None:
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
            "addon/appModules/stellaris_core/telemetry.py",
            "addon/appModules/stellaris_core/version.py",
            "addon/appModules/stellaris_core/views/builder.py",
            "addon/appModules/stellaris_core/views/fleet_view.py",
            "addon/appModules/stellaris_core/views/gotobox_view.py",
            "addon/appModules/stellaris_platform/action_executor.py",
            "addon/appModules/stellaris_platform/oldgui_reader.py",
            "addon/appModules/stellaris_platform/oldgui_schema.json",
            "addon/appModules/stellaris_platform/runtime_logger.py",
            "addon/appModules/stellaris_platform/win32_memory_backend.py",
            "addon/manifest.ini",
            "addon/doc/it/readme.html",
            "addon/doc/en/readme.html",
        ):
            raw = (REPO_ROOT / rel).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM in {rel}")
            self.assertNotIn(b"\n", raw.replace(b"\r\n", b""), f"Bare LF in {rel}")


if __name__ == "__main__":
    unittest.main()
