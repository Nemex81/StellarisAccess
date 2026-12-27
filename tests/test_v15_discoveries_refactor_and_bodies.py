"""v1.5.0 tests: discoveries_view, controller.py modularization, and single celestial-body targeting."""

from __future__ import annotations

import ast
import pathlib
import sys
import unittest

_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
_APPMODULES = _REPO_ROOT / "addon" / "appModules"
if str(_APPMODULES) not in sys.path:
    sys.path.insert(0, str(_APPMODULES))

from stellaris_core.controller import AccessibilityController
from stellaris_core.galaxy_atlas import (
    CelestialBody,
    GalaxySnapshot,
    GalaxyStatus,
    StarSystemNode,
)
from stellaris_core.help_catalog import build_context_help_view, format_global_help_text
from stellaris_core.models import (
    BodyDeposit,
    GuiRect,
    ProbeSnapshot,
    ProviderStatus,
    RawWidgetNode,
    ScreenPoint,
    SystemBodyMapIcon,
    ViewportInfo,
    WidgetKind,
    WindowSnapshot,
)
from stellaris_core.speech_pipeline import SpeechPipeline
from stellaris_core.views.builder import build_virtual_view
from stellaris_core.views.discoveries_view import format_discoveries_summary
from stellaris_core.views.models import VirtualItemKind
from stellaris_core.views.system_bodies_view import (
    build_system_bodies_view,
    format_system_bodies_summary,
)


def _node(
    name: str,
    kind: WidgetKind,
    text: str = "",
    *,
    path: str = "",
    x: float = 100.0,
    y: float = 100.0,
    w: float = 40.0,
    h: float = 30.0,
    visible: bool = True,
    enabled: bool = True,
    checked: bool | None = None,
    sprite: str = "",
    addr: int = 0x1000,
) -> RawWidgetNode:
    return RawWidgetNode(
        address=addr,
        name=name,
        kind=kind,
        text=text,
        visible=visible,
        enabled=enabled,
        transparent=False,
        checked=checked,
        focused=False,
        covered=False,
        z_index=10,
        rect=GuiRect(x, y, w, h, ScreenPoint(int(x + w / 2), int(y + h / 2))),
        container_path=path or f"discoveries_view/{name}",
        sprite_name=sprite,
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
        self.rclicks: list[tuple[int, int]] = []
        self.gotobox: list[str] = []
        self.keys: list[int] = []

    def click_client(self, x: int, y: int) -> tuple[bool, str]:
        self.clicks.append((x, y))
        return (True, "ok")

    def right_click_client(self, x: int, y: int) -> tuple[bool, str]:
        self.rclicks.append((x, y))
        return (True, "ok")

    def open_gotobox_and_type(self, text: str) -> tuple[bool, str]:
        self.gotobox.append(text)
        return (True, "ok")

    def send_escape(self) -> tuple[bool, str]:
        return (True, "ok")

    def send_key_vk(self, vk: int) -> tuple[bool, str]:
        self.keys.append(vk)
        return (True, "ok")


class _BodyProvider:
    def __init__(
        self,
        in_sys: bool,
        sys_name: str,
        icons: tuple[SystemBodyMapIcon, ...],
        *,
        with_fleet: bool = True,
    ) -> None:
        self._in_sys = in_sys
        self._sys_name = sys_name
        self._icons = icons
        wins = [WindowSnapshot("maingui", "interface/main.gui", 0x1000, "maingui", True, True, True, 10, ())]
        if with_fleet:
            wins.append(
                WindowSnapshot("fleet_view", "interface/fleet_view.gui", 0x2000, "fleet_view", True, True, False, 20, ())
            )
        vp = ViewportInfo(1280, 720, 1.0, 1.0, 1280, 720, 0, 0)
        self._snap = ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 100, "4.6.2", "maingui", 0, vp, tuple(wins), 1.0)

    def read_snapshot(self) -> ProbeSnapshot:
        return self._snap

    def read_system_map_bodies(self) -> tuple[bool, str, tuple[SystemBodyMapIcon, ...]]:
        return (self._in_sys, self._sys_name, self._icons)


class _GalaxyProv:
    def __init__(self, snap: GalaxySnapshot) -> None:
        self._snap = snap

    def read_galaxy_snapshot(self) -> GalaxySnapshot:
        return self._snap


def _sample_galaxy() -> GalaxySnapshot:
    sol = StarSystemNode(
        system_id=12,
        name="Sole",
        x=0.0,
        y=0.0,
        star_class="Classe G",
        intel_level=4,
        owner_country_id=1,
        owner_name="Nazioni Unite",
        transit_status="proprio",
        surveyed_count=4,
        total_bodies=4,
        bodies_hidden_by_intel=False,
        hyperlanes=(),
        bodies=(
            CelestialBody(1, "Sole", "Stella di Classe G", 20, "", False, True, True),
            CelestialBody(2, "Terra", "Pianeta Continentale", 18, "Nazioni Unite", True, False, True),
            CelestialBody(3, "Marte", "Pianeta Sterile", 13, "", False, False, True),
            CelestialBody(4, "Europa", "Pianeta Ghiacciato", 6, "", False, False, True),
        ),
    )
    return GalaxySnapshot(
        status=GalaxyStatus.READY,
        reason="ok",
        campaign_key="test_camp",
        player_country_id=1,
        player_name="Nazioni Unite",
        capital_system_id=12,
        total_galaxy_systems=10,
        systems=(sol,),
    )


class TestDiscoveriesView(unittest.TestCase):
    def test_tabs_summary_empty_relics_and_clamped_close(self) -> None:
        widgets = (
            _node("tab_relics_active", WidgetKind.BUTTON, "Reliquie", path="discoveries_view/tab_relics_active", x=60, y=640),
            _node("tab_collection", WidgetKind.BUTTON, "Collezione", path="discoveries_view/tab_collection", x=180, y=640),
            _node("relics_found_text", WidgetKind.TEXT, "Reliquie Ritrovate", path="discoveries_view/relics_window/relics_box_wide/relics_topbar/relics_topbar_left/relics_found_text"),
            _node("relics_found_value", WidgetKind.TEXT, "0", path="discoveries_view/relics_window/relics_box_wide/relics_topbar/relics_topbar_left/relics_found_value"),
            _node("no_triumph_text", WidgetKind.TEXT, "Attivazione Tripudio da Reliquia", path="discoveries_view/relics_window/relics_box_wide/relics_topbar/relics_topbar_right/no_triumph_text"),
            _node("tile", WidgetKind.BUTTON, "", path="discoveries_view/relics_window/relics_box_wide/relics_content/relics_grid/row_0/tile", x=380, y=270),
            _node("tile", WidgetKind.BUTTON, "", path="discoveries_view/relics_window/relics_box_wide/relics_content/relics_grid/row_1/tile", x=560, y=270),
            # Stellaris puts "Reliquie" in close.text and center falls at x=1281 (>1279)
            _node("close", WidgetKind.BUTTON, "Reliquie", path="discoveries_view/close", x=1262, y=56, w=38, h=38),
        )
        win = WindowSnapshot("discoveries_view", "interface/discoveries_view.gui", 0x9000, "discoveries_view", True, True, True, 50, widgets)
        vp = ViewportInfo(1280, 720, 1.0, 1.0, 1280, 720, 0, 0)
        snap = ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 100, "4.6.2", "discoveries_view", 0, vp, (win,), 1.0)
        view = build_virtual_view(snap)
        assert view is not None
        self.assertEqual(view.view_id, "discoveries_view")
        self.assertEqual(view.title, "Scoperte e Reliquie")
        tab_ids = [i.item_id for i in view.items if i.section == "Schede"]
        self.assertEqual(tab_ids, ["discoveries:tab:relics", "discoveries:tab:collection"])
        self.assertTrue(any(i.item_id == "discoveries:relic:empty_summary" and "2 slot" in i.value for i in view.items))
        close_item = next(i for i in view.items if i.item_id == "discoveries:action:close")
        self.assertEqual(close_item.label, "Chiudi")
        assert close_item.target_point is not None
        self.assertLess(close_item.target_point.x, 1280)
        summary = format_discoveries_summary(view)
        self.assertIn("Reliquie Ritrovate: 0", summary)
        help_view = build_context_help_view(view)
        self.assertIn("Scoperte e Reliquie", help_view.title)

    def test_artifact_actions_astral_and_vivarium_pairing(self) -> None:
        widgets = (
            _node("relics_found_value", WidgetKind.TEXT, "1", path="discoveries_view/relics_window/relics_box/relics_topbar/relics_topbar_left/relics_found_value"),
            _node("tile", WidgetKind.BUTTON, "", path="discoveries_view/relics_window/relics_box/relics_content/relics_grid/row_0/tile", x=300, y=260),
            _node("relic_portrait", WidgetKind.ICON, "", sprite="GFX_relic_head_of_zarqlan", path="discoveries_view/relics_window/relics_box/relics_content/relics_grid/row_0/relic_portrait"),
            _node("title", WidgetKind.TEXT, "Sonda Arcana", path="discoveries_view/artifacts_window/artifacts_content/artifact_actions_grid/row_0/title"),
            _node("cost", WidgetKind.TEXT, "500", path="discoveries_view/artifacts_window/artifacts_content/artifact_actions_grid/row_0/cost"),
            _node("button", WidgetKind.BUTTON, "", path="discoveries_view/artifacts_window/artifacts_content/artifact_actions_grid/row_0/button", x=400, y=300),
            _node("astral_action_grid_entry_background", WidgetKind.BUTTON, "", path="discoveries_view/astral_actions_window/unlimited_use_actions_grid/row_0/astral_action_grid_entry_background", x=200, y=300),
            _node("astral_actions_cost", WidgetKind.TEXT, "150", path="discoveries_view/astral_actions_window/unlimited_use_actions_grid/row_0/astral_actions_cost"),
            _node("astral_action_unlocked", WidgetKind.ICON, "", sprite="GFX_astral_action_flash_forge", path="discoveries_view/astral_actions_window/unlimited_use_actions_grid/row_0/astral_action_unlocked"),
            _node("critter_name", WidgetKind.TEXT, "Tiyanki Giovane", path="discoveries_view/vivarium_window/vivarium_critters_list/row_0/critter_name"),
            _node("details_button", WidgetKind.BUTTON, "", path="discoveries_view/vivarium_window/vivarium_critters_list/row_0/details_button", x=500, y=400),
            _node("cull_button", WidgetKind.BUTTON, "", path="discoveries_view/vivarium_window/vivarium_critters_list/row_0/cull_button", x=540, y=400),
        )
        win = WindowSnapshot("discoveries_view", "interface/discoveries_view.gui", 0x9000, "discoveries_view", True, True, True, 50, widgets)
        snap = ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 100, "4.6.2", "discoveries_view", 0, None, (win,), 1.0)
        view = build_virtual_view(snap)
        assert view is not None
        relic_it = next(i for i in view.items if i.item_id == "discoveries:relic:0")
        self.assertIn("Reliquia 1", relic_it.label)
        art_it = next(i for i in view.items if i.item_id == "discoveries:artifact:0")
        self.assertEqual(art_it.label, "Sonda Arcana")
        self.assertEqual(art_it.value, "Costo: 500")
        ast_it = next(i for i in view.items if i.item_id == "discoveries:astral:0")
        self.assertIn("Azione astrale 1", ast_it.label)
        self.assertIn("costo 150", ast_it.value)
        det_it = next(i for i in view.items if i.item_id == "discoveries:vivarium:details:0")
        self.assertEqual(det_it.label, "Dettagli Tiyanki Giovane")
        cull_it = next(i for i in view.items if i.item_id == "discoveries:vivarium:cull:0")
        self.assertEqual(cull_it.label, "Elimina Tiyanki Giovane")


class TestModularizationAndPurity(unittest.TestCase):
    def test_controller_slim_and_core_ast_pure(self) -> None:
        core_dir = _REPO_ROOT / "addon" / "appModules" / "stellaris_core"
        ctrl_lines = (core_dir / "controller.py").read_text(encoding="utf-8").splitlines()
        self.assertLess(len(ctrl_lines), 1500, f"controller.py grew to {len(ctrl_lines)} lines")
        for mod in ("atlas_flow.py", "overlay_flow.py", "hud_readout_flow.py"):
            self.assertTrue((core_dir / mod).is_file(), f"Missing extracted module {mod}")

        forbidden = {"ctypes", "wx", "api", "gui", "appModuleHandler", "scriptHandler", "logHandler", "win32api"}
        for py_file in core_dir.rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for n in ast.walk(tree):
                if isinstance(n, ast.Import):
                    for alias in n.names:
                        self.assertNotIn(alias.name.split(".")[0], forbidden, f"{py_file}: {alias.name}")
                elif isinstance(n, ast.ImportFrom) and n.module:
                    self.assertNotIn(n.module.split(".")[0], forbidden, f"{py_file}: {n.module}")

    def test_router_budget_and_unique_gestures_with_alt_b(self) -> None:
        router = _REPO_ROOT / "addon" / "appModules" / "stellaris.py"
        text = router.read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertLessEqual(len(lines), 250, f"stellaris.py has {len(lines)} lines")

        gestures: list[str] = []
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                for dec in node.decorator_list:
                    if isinstance(dec, ast.Call):
                        for kw in dec.keywords:
                            if kw.arg == "gesture" and isinstance(kw.value, ast.Constant):
                                gestures.append(str(kw.value.value).lower())
                            elif kw.arg == "gestures" and isinstance(kw.value, ast.List):
                                for elt in kw.value.elts:
                                    if isinstance(elt, ast.Constant):
                                        gestures.append(str(elt.value).lower())
        self.assertIn("kb:alt+b", gestures)
        self.assertIn("kb:nvda+alt+b", gestures)
        self.assertIn("kb:alt+shift+enter", gestures)
        self.assertIn("kb:alt+shift+numpadenter", gestures)
        self.assertEqual(len(gestures), len(set(gestures)), f"Duplicate gestures: {gestures}")
        self.assertIn("Alt B", format_global_help_text())
        self.assertIn("Alt Shift Invio", format_global_help_text())


class TestSystemBodiesTargeting(unittest.TestCase):
    def _sample_icons(self) -> tuple[SystemBodyMapIcon, ...]:
        return (
            SystemBodyMapIcon(
                name="Terra",
                target_point=ScreenPoint(699, 464),
                on_screen=True,
                is_capital=True,
            ),
            SystemBodyMapIcon(
                name="Marte",
                target_point=ScreenPoint(976, 426),
                on_screen=True,
                deposits=(BodyDeposit("GFX_resource_minerals", "Minerali", "3", False),),
                anomaly_point=ScreenPoint(990, 440),
            ),
            SystemBodyMapIcon(
                name="Sole",
                target_point=ScreenPoint(668, 302),
                on_screen=True,
                deposits=(BodyDeposit("GFX_resource_energy", "Energia", "5", True),),
            ),
            SystemBodyMapIcon(
                name="Europa",
                target_point=None,
                on_screen=False,
            ),
        )

    def test_view_merges_galaxy_metadata_and_sections(self) -> None:
        gal = _sample_galaxy()
        view = build_system_bodies_view("Sole", self._sample_icons(), system_node=gal.systems[0])
        self.assertEqual(view.view_id, "system_bodies")
        terra = next(i for i in view.items if i.label == "Terra")
        self.assertEqual(terra.section, "Corpi con Opportunità")
        self.assertIn("Pianeta Continentale", terra.value)
        marte = next(i for i in view.items if i.label == "Marte")
        self.assertEqual(marte.section, "Corpi con Opportunità")
        self.assertIn("+3 Minerali (non sfruttato)", marte.value)
        self.assertTrue(any(i.item_id.startswith("sysbody:anomaly:") for i in view.items))
        sole = next(i for i in view.items if i.label == "Sole")
        self.assertEqual(sole.section, "Altri Corpi Inquadrati")
        europa = next(i for i in view.items if i.label == "Europa")
        self.assertEqual(europa.section, "Corpi Fuori Vista")
        self.assertFalse(europa.enabled)
        self.assertIn("3 corpi inquadrati", format_system_bodies_summary(view))

    def test_galaxy_view_reports_fail_operational_hint(self) -> None:
        sink = _Sink()
        ex = _Exec()
        ctrl = AccessibilityController(
            provider=_BodyProvider(False, "", ()),
            executor=ex,
            speech=SpeechPipeline(sink=sink),
        )
        ctrl.poll_once()
        ctrl.toggle_system_bodies_view()
        self.assertIn("Premi E per entrare nella vista sistema", sink.spoken[-1])

    def test_escape_closes_context_orders_via_safe_outside_click(self) -> None:
        class _CtxProvider:
            def __init__(self, btn_x: float, btn_y: float) -> None:
                btn = _node(
                    "order_btn",
                    WidgetKind.BUTTON,
                    "Entra nell'Orbita",
                    path="context_orders/order_btn",
                    x=btn_x,
                    y=btn_y,
                    w=120.0,
                    h=28.0,
                )
                win = WindowSnapshot("context_orders", "interface/context_orders.gui", 0x3000, "context_orders", True, True, True, 50, (btn,))
                vp = ViewportInfo(1280, 720, 1.0, 1.0, 1280, 720, 0, 0)
                self._snap = ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 100, "4.6.2", "context_orders", 0, vp, (win,), 1.0)

            def read_snapshot(self) -> ProbeSnapshot:
                return self._snap

        # Normal case: clicks (282, 648)
        ex1 = _Exec()
        ctrl1 = AccessibilityController(provider=_CtxProvider(699, 464), executor=ex1, speech=SpeechPipeline(sink=_Sink()))
        ctrl1.poll_once()
        self.assertTrue(ctrl1.go_back())
        self.assertEqual(ex1.clicks, [(282, 648)])

        # Collision case: an order sits near (282, 648) -> shifts to (922, 648)
        ex2 = _Exec()
        ctrl2 = AccessibilityController(provider=_CtxProvider(240, 635), executor=ex2, speech=SpeechPipeline(sink=_Sink()))
        ctrl2.poll_once()
        self.assertTrue(ctrl2.go_back())
        self.assertEqual(ex2.clicks, [(922, 648)])

    def test_order_without_selected_fleet_announces_guidance(self) -> None:
        sink = _Sink()
        ex = _Exec()
        ctrl = AccessibilityController(
            provider=_BodyProvider(True, "Sole", self._sample_icons(), with_fleet=False),
            executor=ex,
            speech=SpeechPipeline(sink=sink),
        )
        ctrl.poll_once()
        ctrl.toggle_system_bodies_view()
        while ctrl.navigation.current_item() and ctrl.navigation.current_item().label != "Marte":
            ctrl.navigate_next()
        ctrl.issue_map_center_order()
        self.assertEqual(ex.rclicks, [])
        self.assertIn("Nessuna flotta o nave selezionata", sink.spoken[-1])

    def test_send_single_right_click_emits_mouse_move_before_buttons(self) -> None:
        from unittest import mock
        from stellaris_platform import win32_memory_backend as wmb

        flags_seen: list[int] = []

        def _capture(_ax, _ay, _abs, flag):
            flags_seen.append(flag)
            return 1

        with mock.patch.object(wmb._U32, "IsWindow", return_value=True), \
             mock.patch.object(wmb._U32, "IsWindowVisible", return_value=True), \
             mock.patch.object(wmb, "get_client_rect_size", return_value=(1280, 720)), \
             mock.patch.object(wmb, "_focus_window_strict", return_value=True), \
             mock.patch.object(wmb, "get_client_origin_screen", return_value=(0, 0)), \
             mock.patch.object(wmb._U32, "SetCursorPos", return_value=True), \
             mock.patch.object(wmb._U32, "PostMessageW", return_value=True), \
             mock.patch.object(wmb, "_send_mouse_input", side_effect=_capture), \
             mock.patch.object(wmb.time, "sleep"):
            ok, _ = wmb.send_single_right_click(42, 699, 464)
            self.assertTrue(ok)
        self.assertEqual(
            flags_seen,
            [wmb.MOUSEEVENTF_MOVE, wmb.MOUSEEVENTF_RIGHTDOWN, wmb.MOUSEEVENTF_RIGHTUP],
        )

    def test_select_and_right_click_single_body_and_atlas_body_jump(self) -> None:
        sink = _Sink()
        ex = _Exec()
        gal = _sample_galaxy()
        ctrl = AccessibilityController(
            provider=_BodyProvider(True, "Sole", self._sample_icons()),
            executor=ex,
            speech=SpeechPipeline(sink=sink),
            galaxy_provider=_GalaxyProv(gal),
        )
        ctrl.poll_once()
        ctrl.toggle_system_bodies_view()
        # Move to Marte and issue right-click order
        while ctrl.navigation.current_item() and ctrl.navigation.current_item().label != "Marte":
            ctrl.navigate_next()
        ctrl.issue_map_center_order()
        self.assertEqual(ex.rclicks, [(976, 426)])

        # Re-open, select Terra with Enter
        ctrl.toggle_system_bodies_view()
        while ctrl.navigation.current_item() and ctrl.navigation.current_item().label != "Terra":
            ctrl.navigate_next()
        ctrl.activate_current()
        self.assertEqual(ex.clicks, [(699, 464)])

        # From Atlas system detail: clicking Terra selects directly when in Sole system view
        ex.clicks.clear()
        ctrl.toggle_galaxy_atlas()
        while ctrl.navigation.current_item() and not ctrl.navigation.current_item().item_id.startswith("atlas:sys:"):
            ctrl.navigate_next()
        ctrl.activate_current()  # open Sole system detail
        while ctrl.navigation.current_item() and ctrl.navigation.current_item().label != "Terra":
            ctrl.navigate_next()
        ctrl.activate_current()
        self.assertEqual(ex.clicks, [(699, 464)])

        # When in a different system (or galaxy view), Atlas body falls back to gotobox
        ctrl_gal = AccessibilityController(
            provider=_BodyProvider(False, "", ()),
            executor=ex,
            speech=SpeechPipeline(sink=sink),
            galaxy_provider=_GalaxyProv(gal),
        )
        ctrl_gal.poll_once()
        ctrl_gal.toggle_galaxy_atlas()
        while ctrl_gal.navigation.current_item() and not ctrl_gal.navigation.current_item().item_id.startswith("atlas:sys:"):
            ctrl_gal.navigate_next()
        ctrl_gal.activate_current()
        while ctrl_gal.navigation.current_item() and ctrl_gal.navigation.current_item().label != "Terra":
            ctrl_gal.navigate_next()
        ctrl_gal.activate_current()
        self.assertEqual(ex.gotobox, ["Sole"])


if __name__ == "__main__":
    unittest.main()
