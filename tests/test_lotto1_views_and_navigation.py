"""Unit tests for virtualized frontend/settings views and safe-loop navigation."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_APP_MODULES = _REPO_ROOT / "addon" / "appModules"
if str(_APP_MODULES) not in sys.path:
    sys.path.insert(0, str(_APP_MODULES))

from fake_oldgui_memory import OldGuiWorldBuilder, build_standard_frontend_world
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
from stellaris_core.navigation import NavigationState
from stellaris_core.views import (
    VirtualItemKind,
    build_frontend_view,
    build_settings_view,
    build_virtual_view,
)
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider


def _snapshot_from_json(path: Path) -> ProbeSnapshot:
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
    for wraw in data.get("windows", []):
        widgets: list[RawWidgetNode] = []
        for item in wraw.get("widgets", []):
            r = item.get("rect")
            rect = None
            if r:
                cc = r.get("client_center")
                rect = GuiRect(
                    x=r["x"],
                    y=r["y"],
                    width=r["width"],
                    height=r["height"],
                    client_center=ScreenPoint(cc["x"], cc["y"]) if cc else None,
                )
            widgets.append(
                RawWidgetNode(
                    address=int(item["address"], 16),
                    name=item["name"],
                    kind=WidgetKind(item["kind"]),
                    text=item["text"],
                    visible=item["visible"],
                    enabled=item["enabled"],
                    transparent=item["transparent"],
                    checked=item["checked"],
                    focused=item["focused"],
                    covered=item["covered"],
                    z_index=item["z_index"],
                    rect=rect,
                    container_path=item["container_path"],
                    paired_text_name=item.get("paired_text_name"),
                )
            )
        windows.append(
            WindowSnapshot(
                name=wraw["name"],
                template_name=wraw["template_name"],
                address=int(wraw["address"], 16),
                source=wraw["source"],
                visible=wraw["visible"],
                enabled=wraw["enabled"],
                active=wraw["active"],
                z_index=wraw["z_index"],
                widgets=tuple(widgets),
            )
        )
    return ProbeSnapshot(
        status=ProviderStatus(data["status"]),
        reason=data["reason"],
        timestamp=data["timestamp"],
        process_id=data["process_id"],
        build_version=data["build_version"],
        active_window_name=data["active_window_name"],
        focused_widget_addr=int(data["focused_widget_addr"], 16),
        viewport=vp,
        windows=tuple(windows),
        read_duration_ms=data["read_duration_ms"],
        stats=data["stats"],
    )


class TestLotto1ViewsAndNavigation(unittest.TestCase):
    def test_frontend_view_filters_decorative_and_hidden_items(self) -> None:
        wb, refs = build_standard_frontend_world(settings_visible=False)
        portrait = wb.make_button(text="", visible=True, raw_x=400.0, raw_y=0.0)
        logo = wb.make_button(text="", visible=True, raw_x=100.0, raw_y=-200.0)
        wb.set_collection(
            refs["frontend"],
            "buttonType",
            [("portrait_room", portrait), ("stellarisita_logo", logo)],
        )
        provider = OldGuiMemoryProvider(wb.mem, schema=wb.schema)
        snap = provider.read_snapshot()
        view = build_frontend_view(snap)

        self.assertEqual(view.view_id, "frontendgui")
        self.assertEqual(len(view.items), 8)  # 9 minus hidden scenarios_container
        self.assertEqual(view.subtitle, "Corona Borealis v4.6.2 (9281)")
        ids = [item.item_id for item in view.items]
        self.assertNotIn("scenarios_container", ids)
        self.assertNotIn("portrait_room", ids)
        self.assertNotIn("stellarisita_logo", ids)
        self.assertIn("settings_container", ids)

    def test_real_captured_snapshots_if_present(self) -> None:
        snap_dir = _REPO_ROOT / "snapshots"
        for fname, expected_count in (
            ("phase2_frontend_en.json", 8),
            ("phase2_frontend_it.json", 8),
        ):
            fpath = snap_dir / fname
            if fpath.is_file():
                snap = _snapshot_from_json(fpath)
                view = build_virtual_view(snap)
                self.assertIsNotNone(view)
                assert view is not None
                self.assertEqual(len(view.items), expected_count, f"Mismatch on {fname}")
                self.assertTrue(all(i.label for i in view.items))

        for fname in ("phase2_settings_en.json", "phase2_settings_it.json"):
            fpath = snap_dir / fname
            if fpath.is_file():
                snap = _snapshot_from_json(fpath)
                view = build_virtual_view(snap)
                self.assertIsNotNone(view)
                assert view is not None
                self.assertEqual(view.view_id, "settings_view")
                tabs = [i for i in view.items if i.kind == VirtualItemKind.TAB]
                self.assertEqual(len(tabs), 5, f"Expected 5 tabs in {fname}")
                actions = [i for i in view.items if i.section == "Azioni"]
                self.assertEqual(len(actions), 3, f"Expected 3 actions in {fname}")
                spinners = [i for i in view.items if i.kind == VirtualItemKind.SPIN_OPTION]
                self.assertGreaterEqual(len(spinners), 7)
                # Borderless Window must leave resolution and refresh rate disabled
                res_item = next(i for i in spinners if i.item_id.endswith(":resolution"))
                self.assertFalse(res_item.enabled)

    def test_settings_view_audio_sliders_and_messages_controls(self) -> None:
        wb = OldGuiWorldBuilder()
        settings = wb.make_container("settings_view", visible=True)
        audio_c = wb.make_container("settings_audio", visible=True)
        lbl = wb.make_instant_text("Volume Musica", transparent=True, visible=True)
        slider = wb.mem.alloc(0x710)
        wb._init_gui_obj(slider, wb.vts["CButton"], visible=True, enabled=True)
        wb.mem.write_f32(slider + 0x520, 86.0)
        wb.set_collection(audio_c, "instantTextBoxType", [("musicvolume_label", lbl)])
        wb.set_collection(audio_c, "scrollbarType", [("musicvolume_slider", slider)])
        wb.set_collection(settings, "containerWindowType", [("settings_audio", audio_c)])
        wb.set_frontend_views({12: settings})

        snap = OldGuiMemoryProvider(wb.mem, schema=wb.schema).read_snapshot()
        view = build_settings_view(snap)
        self.assertEqual(view.subtitle, "Audio")
        self.assertEqual(len(view.items), 1)
        self.assertEqual(view.items[0].kind, VirtualItemKind.SLIDER)
        self.assertEqual(view.items[0].value, "86")

    def test_navigation_safe_loop_sections_and_focus_memory(self) -> None:
        wb_fe, _ = build_standard_frontend_world(settings_visible=False)
        fe_view = build_frontend_view(OldGuiMemoryProvider(wb_fe.mem, schema=wb_fe.schema).read_snapshot())

        wb_set, _ = build_standard_frontend_world(settings_visible=True)
        set_view = build_settings_view(OldGuiMemoryProvider(wb_set.mem, schema=wb_set.schema).read_snapshot())

        nav = NavigationState()
        changed, _ = nav.apply_view(fe_view)
        self.assertTrue(changed)
        # Wrap backward from first item to last item (Safe Loop)
        last_item, wrapped = nav.move(-1)
        self.assertTrue(wrapped)
        self.assertEqual(last_item.item_id, "quit_container")
        # Move back to settings_container
        while nav.current_item().item_id != "settings_container":
            nav.move(-1)

        # Open settings_view, jump section, return to frontendgui -> focus stays on settings_container!
        nav.apply_view(set_view)
        self.assertEqual(nav.current_view.view_id, "settings_view")
        jumped = nav.jump_section(1)
        self.assertIsNotNone(jumped)
        self.assertEqual(jumped.section, "Azioni")

        nav.apply_view(fe_view)
        self.assertEqual(nav.current_item().item_id, "settings_container")


if __name__ == "__main__":
    unittest.main()
