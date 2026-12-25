"""Unit tests for the standalone tools/live_probe.py CLI helpers."""

from __future__ import annotations

import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_APP_MODULES = _REPO_ROOT / "addon" / "appModules"
_TOOLS_DIR = _REPO_ROOT / "tools"
for _p in (str(_APP_MODULES), str(_TOOLS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import live_probe
from fake_oldgui_memory import build_standard_frontend_world
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider


class VirtualClock:
    def __init__(self, start: float = 10.0) -> None:
        self.now = start

    def advance(self, delta: float) -> None:
        self.now += delta

    def __call__(self) -> float:
        return self.now


class TestLiveProbePhase1(unittest.TestCase):
    def test_linear_output_has_no_ascii_borders_or_arrows(self) -> None:
        wb, _refs = build_standard_frontend_world(settings_visible=False)
        provider = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=VirtualClock(), include_raw=True)
        snap = provider.read_snapshot()
        text = live_probe.format_snapshot_linear(snap, include_hidden=True, include_raw=True)
        self.assertIn("Finestra attiva: frontendgui", text)
        self.assertIn("Settings", text)
        for forbidden in ("->", "=>", "→", "↔", "┌", "└", "│", "===="):
            self.assertNotIn(forbidden, text)

    def test_watch_emits_only_on_meaningful_state_changes(self) -> None:
        wb, refs = build_standard_frontend_world(settings_visible=False)
        provider = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=VirtualClock())
        buf = io.StringIO()
        vclock = VirtualClock()

        # Tick 1: initial emit.
        live_probe.run_watch_loop(
            provider=provider,
            stream=buf,
            interval_sec=0.25,
            max_ticks=2,
            sleep_fn=vclock.advance,
        )
        out1 = buf.getvalue()
        self.assertEqual(out1.count("Finestra attiva: frontendgui"), 1)

        # Mutate dynamic version text and verify a new emission happens.
        wb.write_cstring(refs["version_txt"] + 0x158, "Corona Borealis v4.6.2 (modified)")
        buf2 = io.StringIO()
        live_probe.run_watch_loop(
            provider=provider,
            stream=buf2,
            interval_sec=0.25,
            max_ticks=1,
            sleep_fn=vclock.advance,
        )
        self.assertIn("modified", buf2.getvalue())

    def test_save_snapshot_json_is_strict(self) -> None:
        wb, _refs = build_standard_frontend_world(settings_visible=False)
        provider = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=VirtualClock(), include_raw=True)
        snap = provider.read_snapshot()
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "snap.json"
            live_probe.save_snapshot_json(snap, out_path, include_raw=True)
            data = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(data["status"], "ready")
            self.assertEqual(data["active_window_name"], "frontendgui")
            self.assertIn("raw_debug", data)

    def test_resolve_and_activate_settings_success_and_rejections(self) -> None:
        wb, refs = build_standard_frontend_world(settings_visible=False)
        provider = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=VirtualClock())
        snap = provider.read_snapshot()

        target, reason = live_probe.resolve_activation_target(snap, "settings")
        self.assertIsNotNone(target)
        self.assertEqual(reason, "ok")

        # Disabled button must be rejected.
        disabled_target, disabled_reason = live_probe.resolve_activation_target(snap, "co-op")
        self.assertIsNone(disabled_target)
        self.assertIn("disabilitato", disabled_reason)

        # Hidden button must be rejected.
        hidden_target, hidden_reason = live_probe.resolve_activation_target(snap, "scenarios")
        self.assertIsNone(hidden_target)
        self.assertIn("nascosto", hidden_reason)

        # Full --activate flow simulating transition to settings_view.
        clicked: list[tuple[int, int, int, int | None]] = []

        def _fake_click(hwnd: int, x: int, y: int, pid: int | None) -> tuple[bool, str]:
            clicked.append((hwnd, x, y, pid))
            # Reveal settings_view after click
            wb.mem.write_u8(refs["settings"] + 0x38 + 0x09, 1)
            wb.push_zorder(refs["settings"] + 0x38)
            wb.commit_zorder()
            return (True, "ok")

        stream = io.StringIO()
        vclock = VirtualClock()
        rc = live_probe.run_activate_command(
            provider=provider,
            target_query="settings",
            stream=stream,
            find_hwnd_fn=lambda _pid: 12345,
            get_rect_fn=lambda _hwnd: (1280, 720),
            click_fn=_fake_click,
            verify_timeout_sec=1.0,
            poll_interval_sec=0.1,
            sleep_fn=vclock.advance,
            clock_fn=vclock,
        )
        self.assertEqual(rc, 0)
        self.assertEqual(len(clicked), 1)
        self.assertIn("Transizione confermata: da frontendgui a settings_view", stream.getvalue())

        # Fail-closed on PE mismatch (new process identity / fresh validation).
        wb.mem.write_u32(wb.base + 0x80 + 0x08, 0x11111111)
        provider_bad = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=VirtualClock())
        stream_err = io.StringIO()
        rc_err = live_probe.run_activate_command(
            provider=provider_bad,
            target_query="settings",
            stream=stream_err,
            find_hwnd_fn=lambda _pid: 12345,
            get_rect_fn=lambda _hwnd: (1280, 720),
            click_fn=_fake_click,
        )
        self.assertEqual(rc_err, 2)
        self.assertIn("schema_mismatch", stream_err.getvalue())


if __name__ == "__main__":
    unittest.main()
