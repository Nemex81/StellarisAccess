"""Lotto 12B (v1.2.0) tests: 30 new CInGameIdler views, dynamic overlays, clipping guard & auto-scroll."""

from __future__ import annotations

import pathlib
import sys
import unittest

_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
_APPMODULES = _REPO_ROOT / "addon" / "appModules"
if str(_APPMODULES) not in sys.path:
    sys.path.insert(0, str(_APPMODULES))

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
from stellaris_core.version import ADDON_VERSION
from stellaris_core.views.builder import build_virtual_view
from stellaris_core.views.outliner_view import build_outliner_view
from stellaris_platform.oldgui_structures import load_oldgui_schema


def _w(
    name: str,
    kind: WidgetKind,
    text: str = "",
    *,
    x: int = 100,
    y: int = 100,
    clipped: bool = False,
    scroll_pt: ScreenPoint | None = None,
    scroll_dir: int = 0,
    cpath: str = "",
) -> RawWidgetNode:
    return RawWidgetNode(
        address=0x30000 + x + y,
        name=name,
        kind=kind,
        text=text,
        visible=True,
        enabled=True,
        transparent=False,
        checked=None,
        focused=False,
        covered=False,
        z_index=20,
        rect=GuiRect(x=float(x), y=float(y), width=80.0, height=24.0, client_center=ScreenPoint(x=x, y=y)),
        container_path=cpath or f"win/{name}",
        clipped=clipped,
        scroll_container_point=scroll_pt,
        scroll_direction=scroll_dir,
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


class _ScrollExec:
    def __init__(self) -> None:
        self.clicks: list[tuple[int, int]] = []
        self.scrolls: list[tuple[int, int, int]] = []

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        self.clicks.append((x, y))
        return (True, "ok")

    def scroll_client(self, x: int, y: int, delta_notches: int) -> tuple[bool, str]:
        self.scrolls.append((x, y, delta_notches))
        return (True, "ok")

    def send_escape(self) -> tuple[bool, str]:
        return (True, "ok")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        return (True, "ok")


class _FakeProvider:
    def __init__(self, snap: ProbeSnapshot) -> None:
        self.snap = snap

    def read_snapshot(self) -> ProbeSnapshot:
        return self.snap


class TestLotto12BWindowsAndScroll(unittest.TestCase):
    def test_schema_contains_new_ingame_offsets_and_listbox_gfx(self) -> None:
        schema = load_oldgui_schema()
        ig = schema["ingame"]
        for key in (
            "discoveries_view_offset",
            "anomaly_view_offset",
            "archaeology_view_offset",
            "leader_view_offset",
            "ship_view_offset",
            "megastructure_view_offset",
            "manual_resettlement_view_offset",
            "category_policies_view_offset",
            "sector_edit_view_offset",
            "astral_rift_view_offset",
            "advisor_window_offset",
            "tutorial_mission_window_offset",
        ):
            self.assertIn(key, ig, f"Missing {key}")
        self.assertEqual(schema["widgets"]["smooth_listbox"]["graphics_node"], "0x278")
        self.assertEqual(schema["tooltip"]["type_file"], "interface/core.gui")

    def test_discoveries_and_dynamic_overlay_titles(self) -> None:
        disc = WindowSnapshot(
            name="discoveries_view",
            template_name="interface/discoveries_view.gui",
            address=0x9000,
            source="discoveries_view",
            visible=True,
            enabled=True,
            active=True,
            z_index=300,
            widgets=(
                _w("close_button", WidgetKind.BUTTON, "", x=800, y=100),
                _w("title", WidgetKind.TEXT, "Reliquie", x=200, y=100),
            ),
        )
        view = build_virtual_view(_snap(disc))
        assert view is not None
        self.assertEqual(view.title, "Scoperte e Reliquie")
        self.assertIn("Chiudi", [i.label for i in view.items])

        dyn = WindowSnapshot(
            name="interface/custom_popup.gui",
            template_name="interface/custom_popup.gui",
            address=0x9100,
            source="dynamic_overlay",
            visible=True,
            enabled=True,
            active=True,
            z_index=320,
            widgets=(_w("ok", WidgetKind.BUTTON, "OK", x=640, y=400),),
        )
        dview = build_virtual_view(_snap(dyn))
        assert dview is not None
        self.assertEqual(dview.title, "Finestra di Gioco")

    def test_clipped_item_auto_scrolls_and_never_misclicks(self) -> None:
        sp = ScreenPoint(1150, 350)
        win = WindowSnapshot(
            name="outliner",
            template_name="interface/outliner.gui",
            address=0x9200,
            source="outliner",
            visible=True,
            enabled=True,
            active=True,
            z_index=200,
            widgets=(
                _w("title", WidgetKind.TEXT, "Flotte", x=1100, y=250, cpath="outliner/tab_0/list/row_0/title"),
                _w("amount", WidgetKind.TEXT, "1", x=1200, y=250, cpath="outliner/tab_0/list/row_0/amount"),
                _w(
                    "background",
                    WidgetKind.BUTTON,
                    "Flotta Beta",
                    x=1100,
                    y=610,
                    clipped=True,
                    scroll_pt=sp,
                    scroll_dir=1,
                    cpath="outliner/tab_0/list/row_0/list/row_0/background",
                ),
                _w(
                    "name",
                    WidgetKind.TEXT,
                    "Flotta Beta",
                    x=1100,
                    y=610,
                    clipped=True,
                    scroll_pt=sp,
                    scroll_dir=1,
                    cpath="outliner/tab_0/list/row_0/list/row_0/name",
                ),
            ),
        )
        view = build_outliner_view(_snap(win))
        item = next(i for i in view.items if "Flotta Beta" in i.label)
        self.assertTrue(item.clipped)
        self.assertIn("fuori vista", item.describe(2, 2))

        sink = _Sink()
        ex = _ScrollExec()
        ctrl = AccessibilityController(provider=_FakeProvider(_snap(win)), executor=ex, speech=SpeechPipeline(sink=sink))
        ctrl.poll_once()
        # Move to Flotta Beta
        ctrl.navigate_next()
        ctrl.activate_current()
        # MUST NOT click directly; MUST scroll downward (-3)
        self.assertEqual(ex.clicks, [])
        self.assertEqual(ex.scrolls, [(1150, 350, -3)])
        self.assertTrue(any("fuori vista" in s.lower() for s in sink.spoken))

    def test_version_and_crlf_lotto12b(self) -> None:
        self.assertRegex(ADDON_VERSION, r"^\d+\.\d+\.\d+$")
        for rel in (
            "addon/appModules/stellaris_core/models.py",
            "addon/appModules/stellaris_core/views/models.py",
            "addon/appModules/stellaris_core/views/builder.py",
            "addon/appModules/stellaris_core/views/outliner_view.py",
            "addon/appModules/stellaris_core/controller.py",
            "addon/appModules/stellaris_core/version.py",
            "addon/appModules/stellaris_platform/win32_memory_backend.py",
            "addon/appModules/stellaris_platform/action_executor.py",
            "addon/appModules/stellaris_platform/oldgui_reader.py",
            "addon/appModules/stellaris_platform/oldgui_schema.json",
            "addon/manifest.ini",
            "tests/test_lotto12b_windows_and_scroll.py",
        ):
            raw = (_REPO_ROOT / rel).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM in {rel}")
            self.assertNotIn(b"\n", raw.replace(b"\r\n", b""), f"Non-CRLF in {rel}")


if __name__ == "__main__":
    unittest.main()
