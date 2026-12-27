"""Tests for CCheckBox state decoding, checkbox-button promotion, feedback, and main_bottom coexistence."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_APP_MODULES = _REPO_ROOT / "addon" / "appModules"
if str(_APP_MODULES) not in sys.path:
    sys.path.insert(0, str(_APP_MODULES))
if str(_REPO_ROOT / "tests") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "tests"))

from fake_oldgui_memory import OldGuiWorldBuilder  # noqa: E402
from stellaris_core.controller import AccessibilityController  # noqa: E402
from stellaris_core.i18n import use_language  # noqa: E402
from stellaris_core.models import (  # noqa: E402
    GuiRect,
    ProbeSnapshot,
    ProviderStatus,
    RawWidgetNode,
    ScreenPoint,
    ViewportInfo,
    WidgetKind,
    WindowSnapshot,
)
from stellaris_core.speech_pipeline import SpeechPipeline  # noqa: E402
from stellaris_core.views.generic_view_builder import build_structured_items  # noqa: E402
from stellaris_core.views.ingame_hud_view import build_ingame_hud_view  # noqa: E402
from stellaris_core.views.models import VirtualItem, VirtualItemKind  # noqa: E402
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider, load_oldgui_schema  # noqa: E402


class _FakeSink:
    def __init__(self) -> None:
        self.spoken: list[str] = []

    def speak(self, text: str, *, interrupt: bool = False) -> None:
        self.spoken.append(text)

    def cancel(self) -> None:
        pass

    def tone(self, hz: float, duration_ms: int, volume: int = 50) -> None:
        pass


class _FakeExecutor:
    def __init__(self, *, async_mode: bool = False) -> None:
        self.async_mode = async_mode
        self.clicks: list[tuple[int, int]] = []

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        self.clicks.append((int(x), int(y)))
        return True, ("dispatched_async" if self.async_mode else "clicked")

    def right_click_client(self, x: int, y: int) -> tuple[bool, str]:
        return True, "right_clicked"

    def move_client(self, x: int, y: int) -> tuple[bool, str]:
        return True, "moved"

    def scroll_client(self, x: int, y: int, direction: int, notches: int = 4) -> tuple[bool, str]:
        return True, "scrolled"

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        return True, "sent"

    def send_escape(self) -> tuple[bool, str]:
        return True, "escape_sent"


class _SeqProvider:
    def __init__(self, snapshots: list[ProbeSnapshot]) -> None:
        self._snapshots = list(snapshots)
        self._idx = 0

    def read_snapshot(self) -> ProbeSnapshot:
        snap = self._snapshots[min(self._idx, len(self._snapshots) - 1)]
        if self._idx < len(self._snapshots) - 1:
            self._idx += 1
        return snap


def _rect(x: float, y: float, w: float, h: float) -> GuiRect:
    return GuiRect(x, y, w, h, ScreenPoint(int(round(x + w / 2.0)), int(round(y + h / 2.0))))


def _make_checkbox_snap(
    checked: bool | None,
    *,
    shift_list: bool = False,
    label: str = "Esplorati",
) -> ProbeSnapshot:
    nodes: list[RawWidgetNode] = []
    if shift_list:
        nodes.append(
            RawWidgetNode(
                address=0x3000,
                name="extra_btn",
                kind=WidgetKind.BUTTON,
                text="Extra",
                visible=True,
                enabled=True,
                transparent=False,
                checked=None,
                focused=False,
                covered=False,
                z_index=10,
                rect=_rect(100.0, 100.0, 80.0, 24.0),
                container_path="custom_view/extra_btn",
            )
        )
    nodes.append(
        RawWidgetNode(
            address=0x3001,
            name="filter_chk",
            kind=WidgetKind.CHECKBOX,
            text=label,
            visible=True,
            enabled=True,
            transparent=False,
            checked=checked,
            focused=False,
            covered=False,
            z_index=11,
            rect=_rect(100.0, 140.0, 24.0, 24.0),
            container_path="custom_view/filter_chk",
        )
    )
    win = WindowSnapshot(
        name="custom_view",
        template_name="interface/custom_view.gui",
        address=0x2000,
        source="custom_view",
        visible=True,
        enabled=True,
        active=True,
        z_index=100,
        widgets=tuple(nodes),
    )
    return ProbeSnapshot(
        status=ProviderStatus.READY,
        reason="ok",
        timestamp=1.0,
        process_id=1234,
        build_version="4.6.2",
        active_window_name="custom_view",
        focused_widget_addr=0,
        viewport=ViewportInfo(1536, 864, 1.0, 1.0, 1536, 864, 0, 0),
        windows=(win,),
        read_duration_ms=1.0,
        stats={"windows_count": 1, "widgets_total": len(nodes)},
    )


class TestCheckboxStateAndMainBottom(unittest.TestCase):
    def test_checkbox_memory_decoding_0_1_and_sprite_fallback(self) -> None:
        builder = OldGuiWorldBuilder()
        schema = load_oldgui_schema()
        prov = OldGuiMemoryProvider(reader=builder.mem, schema=schema)
        vp = ViewportInfo(1536, 864, 1.0, 1.0, 1536, 864, 0, 0)

        chk_off = builder.make_checkbox("Off", checked=False)
        chk_on = builder.make_checkbox("On", checked=True)
        chk_third_on = builder.make_checkbox("ThirdOn", checked=False)
        builder.mem.write_i32(chk_third_on + 0x118, 2)
        gn_on = int.from_bytes(builder.mem.read_bytes(chk_third_on + 0x128, 8), "little")
        builder.mem.write_u16(gn_on + 0x1A8, 2)

        chk_third_unk = builder.make_checkbox("ThirdUnk", checked=False)
        builder.mem.write_i32(chk_third_unk + 0x118, 2)
        gn_unk = int.from_bytes(builder.mem.read_bytes(chk_third_unk + 0x128, 8), "little")
        builder.mem.write_u16(gn_unk + 0x1A8, 3)

        def _read(addr: int, name: str):
            return prov._read_widget_entry(
                widget_ptr=addr,
                widget_name=name,
                kind=WidgetKind.CHECKBOX,
                gui_ptr=builder.gui_ptr,
                module_base=builder.base,
                viewport=vp,
                ancestor_visible=True,
                focused_addr=0,
                zmap={},
                container_path=f"w/{name}",
            )

        self.assertIs(_read(chk_off, "off").checked, False)
        self.assertIs(_read(chk_on, "on").checked, True)
        self.assertIs(_read(chk_third_on, "third_on").checked, True)
        self.assertIsNone(_read(chk_third_unk, "third_unk").checked)

    def test_checkbox_button_sprite_promotes_to_checkbox(self) -> None:
        btn_on = RawWidgetNode(
            address=0x5001,
            name="randomize",
            kind=WidgetKind.BUTTON,
            text="Casuale",
            visible=True,
            enabled=True,
            transparent=False,
            checked=True,
            focused=False,
            covered=False,
            z_index=10,
            rect=_rect(100.0, 100.0, 20.0, 20.0),
            container_path="empire_view/randomize",
            sprite_name="GFX_checkbox_20_20_01",
        )
        items = build_structured_items([btn_on], prefix="emp")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].kind, VirtualItemKind.CHECKBOX)
        self.assertIs(items[0].checked, True)

    def test_virtual_item_describe_unknown_checkbox_state_it_and_en(self) -> None:
        item = VirtualItem(
            item_id="c1",
            label="Opzione",
            value="",
            kind=VirtualItemKind.CHECKBOX,
            enabled=True,
            checked=None,
            focused=False,
            section="S",
            target_point=ScreenPoint(10, 10),
        )
        with use_language("it"):
            self.assertIn("stato non disponibile", item.describe(1, 2))
            self.assertNotIn("non selezionata", item.describe(1, 2))
        with use_language("en"):
            self.assertIn("state unavailable", item.describe(1, 2))
            self.assertNotIn("unchecked", item.describe(1, 2))

    def test_checkbox_feedback_sync_async_repoll_unchanged_and_shifted(self) -> None:
        with use_language("it"):
            # Sync False -> True
            sink = _FakeSink()
            ctrl = AccessibilityController(
                provider=_SeqProvider([_make_checkbox_snap(False), _make_checkbox_snap(True)]),
                executor=_FakeExecutor(async_mode=False),
                speech=SpeechPipeline(sink=sink),
            )
            ctrl.poll_once()
            ctrl.activate_current()
            self.assertTrue(any("Esplorati, selezionata." in m for m in sink.spoken))

            # Async True -> False with 1 delayed poll
            sink2 = _FakeSink()
            ctrl2 = AccessibilityController(
                provider=_SeqProvider([_make_checkbox_snap(True), _make_checkbox_snap(True), _make_checkbox_snap(False)]),
                executor=_FakeExecutor(async_mode=True),
                speech=SpeechPipeline(sink=sink2),
            )
            ctrl2.poll_once()
            ctrl2.activate_current()
            ctrl2.on_async_action_done(True, "clicked")
            self.assertTrue(any("Esplorati, non selezionata." in m for m in sink2.spoken))

            # Unchanged False -> False
            sink3 = _FakeSink()
            ctrl3 = AccessibilityController(
                provider=_SeqProvider([_make_checkbox_snap(False), _make_checkbox_snap(False), _make_checkbox_snap(False)]),
                executor=_FakeExecutor(async_mode=True),
                speech=SpeechPipeline(sink=sink3),
            )
            ctrl3.poll_once()
            ctrl3.activate_current()
            ctrl3.on_async_action_done(True, "clicked")
            self.assertTrue(any("invariata" in m for m in sink3.spoken))

            # List shifted after toggle (stable item_id in expansion_planner_view): still finds item by item_id
            exp_win_before = WindowSnapshot(
                name="expansion_planner_view",
                template_name="interface/expansion_planner_view.gui",
                address=0x2100,
                source="expansion_planner_view",
                visible=True,
                enabled=True,
                active=True,
                z_index=100,
                widgets=(
                    RawWidgetNode(0x3101, "checked", WidgetKind.CHECKBOX, "Esplorati", True, True, False, False, False, False, 10, _rect(100, 100, 24, 24), "expansion_planner_view/filter_is_surveyed/checked"),
                ),
            )
            exp_win_after = WindowSnapshot(
                name="expansion_planner_view",
                template_name="interface/expansion_planner_view.gui",
                address=0x2100,
                source="expansion_planner_view",
                visible=True,
                enabled=True,
                active=True,
                z_index=100,
                widgets=(
                    RawWidgetNode(0x3102, "checked", WidgetKind.CHECKBOX, "Colonizzabili", True, True, False, False, False, False, 10, _rect(100, 70, 24, 24), "expansion_planner_view/filter_is_colonizable/checked"),
                    RawWidgetNode(0x3101, "checked", WidgetKind.CHECKBOX, "Esplorati", True, True, False, True, False, False, 10, _rect(100, 100, 24, 24), "expansion_planner_view/filter_is_surveyed/checked"),
                ),
            )
            vp_e = ViewportInfo(1536, 864, 1.0, 1.0, 1536, 864, 0, 0)
            exp_snap_0 = ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1234, "4.6.2", "expansion_planner_view", 0, vp_e, (exp_win_before,), 1.0, {})
            exp_snap_1 = ProbeSnapshot(ProviderStatus.READY, "ok", 2.0, 1234, "4.6.2", "expansion_planner_view", 0, vp_e, (exp_win_after,), 1.0, {})
            sink4 = _FakeSink()
            ctrl4 = AccessibilityController(
                provider=_SeqProvider([exp_snap_0, exp_snap_1]),
                executor=_FakeExecutor(async_mode=False),
                speech=SpeechPipeline(sink=sink4),
            )
            ctrl4.poll_once()
            ctrl4.activate_current()
            self.assertTrue(any("selezionata." in m for m in sink4.spoken))

        with use_language("en"):
            sink_en = _FakeSink()
            ctrl_en = AccessibilityController(
                provider=_SeqProvider([_make_checkbox_snap(False), _make_checkbox_snap(False), _make_checkbox_snap(False)]),
                executor=_FakeExecutor(async_mode=True),
                speech=SpeechPipeline(sink=sink_en),
            )
            ctrl_en.poll_once()
            ctrl_en.activate_current()
            ctrl_en.on_async_action_done(True, "clicked")
            self.assertTrue(any("unchanged" in m for m in sink_en.spoken))

    def test_main_bottom_coexists_with_maingui_and_covered_by_panel(self) -> None:
        prov = OldGuiMemoryProvider(reader=None, schema=load_oldgui_schema())  # type: ignore[arg-type]
        home_btn = RawWidgetNode(
            address=0x6001,
            name="home_button",
            kind=WidgetKind.BUTTON,
            text="",
            visible=True,
            enabled=True,
            transparent=False,
            checked=None,
            focused=False,
            covered=False,
            z_index=44,
            rect=_rect(1194.0, 819.0, 84.0, 53.0),
            container_path="main_bottom/toolbar/home_button",
            sprite_name="GFX_button_home",
        )
        maingui = WindowSnapshot("maingui", "interface/main.gui", 0x100, "maingui", True, True, False, 238, ())
        main_bottom = WindowSnapshot("main_bottom", "interface/main_bottom.gui", 0x200, "main_bottom", True, True, False, 87, (home_btn,))
        planet = WindowSnapshot("planet_view", "interface/planet_view.gui", 0x300, "planet_view", True, True, False, 438, ())

        active, wins = prov._apply_active_and_coverage([maingui, main_bottom])
        self.assertEqual(active, "maingui")
        mb_after = next(w for w in wins if w.name == "main_bottom")
        self.assertFalse(mb_after.widgets[0].covered)

        snap = ProbeSnapshot(
            status=ProviderStatus.READY,
            reason="ok",
            timestamp=1.0,
            process_id=1234,
            build_version="4.6.2",
            active_window_name="maingui",
            focused_widget_addr=0,
            viewport=ViewportInfo(1536, 864, 1.0, 1.0, 1536, 864, 0, 0),
            windows=wins,
            read_duration_ms=1.0,
            stats={},
        )
        hud = build_ingame_hud_view(snap)
        hb_item = next(i for i in hud.items if "home_button" in i.item_id)
        self.assertTrue(hb_item.enabled)

        active2, wins2 = prov._apply_active_and_coverage([maingui, main_bottom, planet])
        self.assertEqual(active2, "planet_view")
        mb_after2 = next(w for w in wins2 if w.name == "main_bottom")
        self.assertTrue(mb_after2.widgets[0].covered)


if __name__ == "__main__":
    unittest.main()
