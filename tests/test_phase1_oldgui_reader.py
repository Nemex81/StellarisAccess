"""End-to-end unit tests for OldGuiMemoryProvider over synthetic memory."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_APP_MODULES = _REPO_ROOT / "addon" / "appModules"
if str(_APP_MODULES) not in sys.path:
    sys.path.insert(0, str(_APP_MODULES))

from fake_oldgui_memory import OldGuiWorldBuilder, build_standard_frontend_world
from stellaris_core.models import ProviderStatus, WidgetKind
from stellaris_core.text_cleaner import clean_stellaris_text
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider


class FakeClock:
    def __init__(self, start: float = 100.0) -> None:
        self.now = start

    def __call__(self) -> float:
        self.now += 0.001
        return self.now


class TestOldGuiReaderPhase1(unittest.TestCase):
    def test_frontend_pairs_labels_and_detects_states(self) -> None:
        wb, _refs = build_standard_frontend_world(settings_visible=False)
        provider = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=FakeClock())
        snap = provider.read_snapshot()

        self.assertEqual(snap.status, ProviderStatus.READY)
        self.assertEqual(snap.active_window_name, "frontendgui")
        active = snap.active_window()
        self.assertIsNotNone(active)
        assert active is not None

        buttons_by_path = {
            w.container_path: w for w in active.widgets if w.kind == WidgetKind.BUTTON
        }
        self.assertEqual(len(buttons_by_path), 9)

        settings_btn = buttons_by_path["frontendgui/menu/buttons/settings_container/button"]
        self.assertEqual(settings_btn.text, "Settings")
        self.assertEqual(settings_btn.paired_text_name, "text")
        self.assertTrue(settings_btn.visible)
        self.assertTrue(settings_btn.enabled)
        self.assertFalse(settings_btn.covered)
        self.assertTrue(settings_btn.actionable)
        self.assertIsNotNone(settings_btn.rect)
        assert settings_btn.rect is not None
        self.assertIsNotNone(settings_btn.rect.client_center)

        coop_btn = buttons_by_path["frontendgui/menu/buttons/coop_container/button"]
        self.assertFalse(coop_btn.enabled)
        self.assertFalse(coop_btn.actionable)

        scenarios_btn = buttons_by_path["frontendgui/menu/buttons/scenarios_container/button"]
        self.assertFalse(scenarios_btn.visible)
        self.assertFalse(scenarios_btn.actionable)

        version_nodes = [w for w in active.widgets if w.name == "version"]
        self.assertEqual(len(version_nodes), 1)
        self.assertEqual(version_nodes[0].text, "Corona Borealis v4.6.2 (9281)")

    def test_settings_view_becomes_active_and_covers_frontend(self) -> None:
        wb, _refs = build_standard_frontend_world(settings_visible=True)
        provider = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=FakeClock())
        snap = provider.read_snapshot()

        self.assertEqual(snap.status, ProviderStatus.READY)
        self.assertEqual(snap.active_window_name, "settings_view")

        frontend_win = next(w for w in snap.windows if w.name == "frontendgui")
        self.assertFalse(frontend_win.active)
        self.assertTrue(all(item.covered for item in frontend_win.widgets))

        settings_win = next(w for w in snap.windows if w.name == "settings_view")
        self.assertTrue(settings_win.active)
        by_name = {w.name: w for w in settings_win.widgets}

        self.assertTrue(by_name["BackButton"].enabled)
        self.assertTrue(by_name["BackButton"].actionable)
        self.assertFalse(by_name["ApplyButton"].enabled)
        self.assertFalse(by_name["ApplyButton"].actionable)
        self.assertEqual(by_name["auto_unpause_value"].kind, WidgetKind.CHECKBOX)
        self.assertTrue(by_name["auto_unpause_value"].checked)
        self.assertEqual(by_name["search_box"].kind, WidgetKind.EDITBOX)
        self.assertEqual(by_name["search_box"].text, "Search...")

    def test_fail_closed_detached_and_pe_mismatch(self) -> None:
        wb, _refs = build_standard_frontend_world()
        wb.mem.set_attached(False)
        provider = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=FakeClock())
        snap = provider.read_snapshot()
        self.assertEqual(snap.status, ProviderStatus.DETACHED)

        wb.mem.set_attached(True)
        wb.mem.write_u32(wb.base + 0x80 + 0x08, 0xDEADBEEF)
        snap2 = provider.read_snapshot()
        self.assertEqual(snap2.status, ProviderStatus.SCHEMA_MISMATCH)
        self.assertIn("timestamp_mismatch", snap2.reason)

    def test_invalid_owner_gui_and_vtable_outside_rdata_are_rejected(self) -> None:
        wb = OldGuiWorldBuilder()
        bad_owner = wb.make_container("bad_owner", visible=True)
        wb.mem.write_u64(bad_owner + 0xB10, 0x222200000)

        bad_vtable = wb.make_container("bad_vt", visible=True)
        wb.mem.write_u64(bad_vtable + 0x00, 0x10000)

        wb.set_frontend_views({0: bad_owner, 12: bad_vtable})
        provider = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=FakeClock())
        snap = provider.read_snapshot()
        self.assertEqual(snap.status, ProviderStatus.READY)
        self.assertEqual(len(snap.windows), 0)

    def test_container_cycle_and_depth_guard(self) -> None:
        wb = OldGuiWorldBuilder()
        root = wb.make_container("root", visible=True)
        wb.set_collection(root, "containerWindowType", [("self", root)])
        wb.set_frontend_views({0: root})
        provider = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=FakeClock())
        snap = provider.read_snapshot()
        self.assertEqual(snap.status, ProviderStatus.READY)
        self.assertEqual(len(snap.windows), 1)

    def test_long_heap_string_and_instant_textbox_alt_text(self) -> None:
        wb = OldGuiWorldBuilder()
        root = wb.make_container("root", visible=True)
        long_text = "Questo è un testo dinamico molto lungo per testare l'allocazione su heap."
        txt = wb.make_instant_text(text="short", transparent=False, alt_text=long_text)
        wb.set_collection(root, "instantTextBoxType", [("dynamic_long", txt)])
        wb.set_frontend_views({0: root})

        provider = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=FakeClock())
        snap = provider.read_snapshot()
        self.assertEqual(snap.active_window().widgets[0].text, long_text)

    def test_coordinate_projection_with_scale(self) -> None:
        wb, _refs = build_standard_frontend_world(settings_visible=False, scale=1.25)
        provider = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=FakeClock())
        snap = provider.read_snapshot()
        settings_btn = next(
            w
            for w in snap.active_window().widgets
            if w.container_path.endswith("settings_container/button")
        )
        assert settings_btn.rect is not None and settings_btn.rect.client_center is not None
        # GUI top_left_x = -100 + 640 = 540, width = 200 -> center_x = 640; * 1.25 = 800
        self.assertEqual(settings_btn.rect.client_center.x, 800)

    def test_text_cleaner_colors_and_resource_icons(self) -> None:
        raw = "§YCosto:§! 100 £energy£ e 50 £alloys£ (§#FFAA00bonus§! £custom_token£)"
        cleaned = clean_stellaris_text(raw)
        self.assertEqual(
            cleaned,
            "Costo: 100 Crediti energetici e 50 Leghe (bonus custom token)",
        )

    def test_csprite_type_size_and_non_transparent_pairing(self) -> None:
        wb = OldGuiWorldBuilder()
        root = wb.make_container("frontendgui", visible=True)
        settings_c = wb.make_container("settings_container", visible=True)
        btn = wb.make_button(
            text="",
            raw_x=-590.0,
            raw_y=-100.0,
            size_w=340,
            size_h=50,
            sprite_frames=3,
            sprite_scale=1.0,
        )
        txt = wb.make_instant_text(text="Settings", transparent=False, visible=True)
        wb.set_collection(settings_c, "buttonType", [("button", btn)])
        wb.set_collection(settings_c, "instantTextBoxType", [("text", txt)])
        wb.set_collection(root, "containerWindowType", [("settings_container", settings_c)])
        wb.set_frontend_views({0: root})

        provider = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=FakeClock())
        snap = provider.read_snapshot()
        active = snap.active_window()
        self.assertIsNotNone(active)
        assert active is not None
        found = next(w for w in active.widgets if w.kind == WidgetKind.BUTTON)
        self.assertEqual(found.text, "Settings")
        self.assertEqual(found.paired_text_name, "text")
        self.assertIsNotNone(found.rect)
        assert found.rect is not None and found.rect.client_center is not None
        self.assertEqual((found.rect.width, found.rect.height), (340.0, 50.0))
        self.assertEqual((found.rect.client_center.x, found.rect.client_center.y), (220, 435))

    def test_spinner_exposes_prev_next_buttons_and_editbox_utf32_sso_heap(self) -> None:
        wb = OldGuiWorldBuilder()
        root = wb.make_container("settings_view", visible=True)
        sp, _prev_b, _next_b = wb.make_spinner(visible=True)
        edit_sso = wb.make_editbox("abc", visible=True)
        edit_heap = wb.make_editbox("abcdef", visible=True)
        wb.set_collection(root, "spinnerType", [("display_mode_spinner", sp)])
        wb.set_collection(root, "editBoxType", [("sso_box", edit_sso), ("heap_box", edit_heap)])
        wb.set_frontend_views({12: root})

        provider = OldGuiMemoryProvider(wb.mem, schema=wb.schema, clock=FakeClock())
        snap = provider.read_snapshot()
        by_name = {w.name: w for w in snap.active_window().widgets}
        self.assertEqual(by_name["sso_box"].text, "abc")
        self.assertEqual(by_name["heap_box"].text, "abcdef")
        self.assertIn("display_mode_spinner_prev", by_name)
        self.assertIn("display_mode_spinner_next", by_name)
        self.assertTrue(by_name["display_mode_spinner_prev"].actionable)
        self.assertTrue(by_name["display_mode_spinner_next"].actionable)


if __name__ == "__main__":
    unittest.main()
