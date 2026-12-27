"""Comprehensive bilingual IT/EN contract and end-to-end tests for StellarisAccess v1.7.0."""

from __future__ import annotations

import ast
import gettext
import json
from pathlib import Path
import re
import string
import sys
import tempfile
import unittest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_ADDON_DIR = _REPO_ROOT / "addon"
_APP_MODULES = _ADDON_DIR / "appModules"
if str(_APP_MODULES) not in sys.path:
    sys.path.insert(0, str(_APP_MODULES))
if str(_REPO_ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "tools"))

import compile_po  # noqa: E402
from stellaris_core.announcement_feed import AnnouncementHistory, FeedVerbosity  # noqa: E402
from stellaris_core.controller import AccessibilityController  # noqa: E402
from stellaris_core.dlc_compat import format_compatibility_summary  # noqa: E402
from stellaris_core.help_catalog import (  # noqa: E402
    build_context_help_view,
    build_global_help_categories,
    build_global_help_view,
    format_context_help_text,
    format_global_help_text,
)
from stellaris_core.i18n import (  # noqa: E402
    CATALOG_EN,
    CATALOG_IT,
    get_language,
    t,
    tr,
    use_language,
)
from stellaris_core.locales.help_en import CONTEXT_HINTS_EN, GLOBAL_CATEGORIES_EN  # noqa: E402
from stellaris_core.locales.help_it import CONTEXT_HINTS_IT, GLOBAL_CATEGORIES_IT  # noqa: E402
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
from stellaris_core.reason_labels import (  # noqa: E402
    translate_reason,
    translate_status,
)
from stellaris_core.settings_model import AddonSettings  # noqa: E402
from stellaris_core.views import (  # noqa: E402
    build_virtual_view,
    combat_view,
    diplomacy_view,
    discoveries_view,
    empire_creation_view,
    event_view,
    expansion_planner_view,
    exploration_views,
    federation_war_view,
    fleet_manager_view,
    fleet_view,
    game_setup_view,
    gotobox_view,
    government_view,
    ingame_hud_view,
    leaders_traditions_view,
    loadgame_view,
    market_view,
    megastructure_system_views,
    outliner_view,
    pause_menu_view,
    planet_view,
    politics_extra_views,
    popup_dialog_view,
    resettlement_economy_views,
    settings_view,
    ship_designer_view,
    starbase_view,
    system_bodies_view,
    technology_view,
)
from stellaris_core.views.models import VirtualItem, VirtualItemKind  # noqa: E402
from stellaris_core.widget_labels import resolve_widget_label  # noqa: E402
from stellaris_platform.localisation_loader import (  # noqa: E402
    StellarisLocalisationResolver,
    discover_stellaris_localisation_dirs,
)


def _placeholders(template: str) -> set[str]:
    fields: set[str] = set()
    formatter = string.Formatter()
    for _lit, field_name, _spec, _conv in formatter.parse(template):
        if field_name:
            fields.add(field_name.split(".")[0].split("[")[0])
    return fields


def _make_win(
    name: str,
    widgets: tuple[RawWidgetNode, ...] = (),
    source: str = "",
) -> ProbeSnapshot:
    win = WindowSnapshot(
        name=name,
        template_name=f"{name}.gui",
        address=0x1000,
        source=source or name,
        visible=True,
        enabled=True,
        active=True,
        z_index=1,
        widgets=widgets,
    )
    return ProbeSnapshot(
        status=ProviderStatus.READY,
        reason="ok",
        timestamp=1.0,
        process_id=1234,
        build_version="4.6.2",
        active_window_name=name,
        focused_widget_addr=0,
        viewport=ViewportInfo(
            logical_width=1280,
            logical_height=720,
            scale_x=1.0,
            scale_y=1.0,
            viewport_width=1280,
            viewport_height=720,
            viewport_offset_x=0,
            viewport_offset_y=0,
        ),
        windows=(win,),
        read_duration_ms=1.0,
    )


def _node(
    name: str,
    kind: WidgetKind = WidgetKind.BUTTON,
    text: str = "",
    path: str = "",
    x: int = 100,
    y: int = 100,
    w: int = 120,
    h: int = 32,
    enabled: bool = True,
    checked: bool = False,
) -> RawWidgetNode:
    return RawWidgetNode(
        address=abs(hash((name, path, x, y))) & 0xFFFFFF,
        name=name,
        kind=kind,
        text=text,
        visible=True,
        enabled=enabled,
        transparent=False,
        checked=checked,
        focused=False,
        covered=False,
        z_index=1,
        rect=GuiRect(
            x=float(x),
            y=float(y),
            width=float(w),
            height=float(h),
            client_center=ScreenPoint(x=x + w // 2, y=y + h // 2),
        ),
        container_path=path or f"win/{name}",
    )


class _DummyProvider:
    def __init__(self, snapshot: ProbeSnapshot) -> None:
        self._snapshot = snapshot

    def read_snapshot(self) -> ProbeSnapshot:
        return self._snapshot


class _DummySpeaker:
    def __init__(self) -> None:
        self.spoken: list[str] = []

    def say(self, text: str, **kwargs: object) -> None:
        self.spoken.append(text)

    def speak(self, text: str, interrupt: bool = True) -> None:
        self.spoken.append(text)

    def beep(self, *_args: object, **_kwargs: object) -> None:
        pass

    def cancel(self) -> None:
        pass

    def silence(self) -> None:
        pass

    def earcon(self, _name: str) -> None:
        pass

    def play_earcon(self, _name: str) -> None:
        pass

    def configure(self, **_kwargs: object) -> None:
        pass


class _DummyExecutor:
    def __init__(self, *, fail_reason: str = "") -> None:
        self.fail_reason = fail_reason

    def set_auto_park_enabled(self, _enabled: bool) -> None:
        pass

    def park_cursor(self, **_kwargs: object) -> bool:
        return True

    def park_if_on_edge(self, **_kwargs: object) -> bool:
        return False

    def click_client(self, _x: int, _y: int, **_kwargs: object) -> tuple[bool, str]:
        if self.fail_reason:
            return (False, self.fail_reason)
        return (True, "ok")

    def send_escape(self) -> tuple[bool, str]:
        if self.fail_reason:
            return (False, self.fail_reason)
        return (True, "ok")


class TestV17I18nBilingual(unittest.TestCase):
    def test_catalog_key_and_placeholder_parity(self) -> None:
        it_keys = set(CATALOG_IT.keys())
        en_keys = set(CATALOG_EN.keys())
        self.assertEqual(it_keys, en_keys, f"Key mismatch: IT-EN={it_keys - en_keys}, EN-IT={en_keys - it_keys}")
        self.assertGreater(len(it_keys), 70)
        for key in sorted(it_keys):
            it_val = CATALOG_IT[key]
            en_val = CATALOG_EN[key]
            self.assertTrue(it_val.strip(), f"Empty IT value for {key}")
            self.assertTrue(en_val.strip(), f"Empty EN value for {key}")
            self.assertEqual(
                _placeholders(it_val),
                _placeholders(en_val),
                f"Placeholder mismatch for {key}: IT={it_val!r} EN={en_val!r}",
            )

    def test_locales_files_under_line_budget(self) -> None:
        locales_dir = _APP_MODULES / "stellaris_core" / "locales"
        files = sorted(locales_dir.glob("*.py"))
        self.assertGreaterEqual(len(files), 7)
        for path in files:
            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertLess(len(lines), 800, f"Locale file exceeds 800 lines: {path} ({len(lines)})")

    def test_ast_tr_calls_non_empty_and_consistent_placeholders(self) -> None:
        checked = 0
        for path in sorted((_APP_MODULES).rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                if isinstance(node.func, ast.Name) and node.func.id == "tr":
                    if len(node.args) < 2:
                        continue
                    checked += 1
                    a0, a1 = node.args[0], node.args[1]
                    if isinstance(a0, ast.Constant) and isinstance(a0.value, str):
                        self.assertTrue(a0.value.strip(), f"Empty IT tr() in {path}:{node.lineno}")
                    if isinstance(a1, ast.Constant) and isinstance(a1.value, str):
                        self.assertTrue(a1.value.strip(), f"Empty EN tr() in {path}:{node.lineno}")
                    if (
                        isinstance(a0, ast.Constant)
                        and isinstance(a0.value, str)
                        and isinstance(a1, ast.Constant)
                        and isinstance(a1.value, str)
                    ):
                        # Ignore format braces only when kwargs are passed; check named/positional parity.
                        self.assertEqual(
                            _placeholders(a0.value),
                            _placeholders(a1.value),
                            f"tr() placeholder mismatch in {path}:{node.lineno}: {a0.value!r} vs {a1.value!r}",
                        )
        self.assertGreater(checked, 100)

    def test_help_catalog_bilingual_parity_and_settings_shortcut(self) -> None:
        self.assertEqual(
            [k for k, _, _ in GLOBAL_CATEGORIES_IT],
            [k for k, _, _ in GLOBAL_CATEGORIES_EN],
        )
        for cat_it, cat_en in zip(GLOBAL_CATEGORIES_IT, GLOBAL_CATEGORIES_EN):
            self.assertEqual(len(cat_it[2]), len(cat_en[2]), f"Entry count mismatch in category {cat_it[0]}")
        self.assertEqual(set(CONTEXT_HINTS_IT.keys()), set(CONTEXT_HINTS_EN.keys()))

        with use_language("it"):
            it_summary = format_global_help_text()
            self.assertIn("Alt Shift S", it_summary)
            it_view = build_global_help_view()
            self.assertIn("Aiuto Generale", it_view.title)
            self.assertIn("Impostazioni", it_summary)

        with use_language("en"):
            en_summary = format_global_help_text()
            self.assertIn("Alt Shift S", en_summary)
            self.assertIn("StellarisAccess commands:", en_summary)
            en_cats = build_global_help_categories()
            self.assertEqual(len(en_cats), len(GLOBAL_CATEGORIES_IT))
            en_view = build_global_help_view()
            self.assertIn("General Help", en_view.title)
            ctx_en = format_context_help_text(en_view)
            self.assertIn("Context Help:", ctx_en)

    def test_core_helpers_english_mode(self) -> None:
        item = VirtualItem(
            item_id="x",
            label="Play",
            value="",
            kind=VirtualItemKind.BUTTON,
            enabled=False,
            checked=None,
            focused=False,
            section="Actions",
            target_point=None,
        )
        with use_language("en"):
            desc = item.describe(1, 3)
            self.assertIn("button", desc.lower())
            self.assertIn("disabled", desc.lower())
            self.assertIn("1 of 3", desc)
            self.assertEqual(translate_status(ProviderStatus.DETACHED), "detached")
            self.assertIn("outside", translate_reason("clipped").lower())
            self.assertEqual(FeedVerbosity.ESSENTIAL.label, "Essential")
            hist = AnnouncementHistory()
            hist.record("info", "Hello", 1.0)
            self.assertEqual(len(hist), 1)
            lbl = resolve_widget_label(_node("close_button", WidgetKind.BUTTON, "", "win/close_button"))
            self.assertTrue(lbl.strip())
            self.assertIn("PROCESS_VM_READ", format_compatibility_summary())

    def test_views_english_mode_smoke_and_summaries(self) -> None:
        with use_language("en"):
            # Empty/fallback views
            self.assertEqual(discoveries_view.build_discoveries_view(_make_win("discoveries_view")).title, "Discoveries and Relics")
            self.assertEqual(fleet_view.build_fleet_view(_make_win("fleet_view")).title, "Fleet View")
            self.assertEqual(fleet_manager_view.build_fleet_manager_view(_make_win("fleet_manager_view")).title, "Fleet Manager")
            self.assertEqual(starbase_view.build_starbase_view(_make_win("starbase_view")).title, "Starbase and Shipyard")
            self.assertEqual(expansion_planner_view.build_expansion_planner_view(_make_win("expansion_planner_view")).title, "Expansion Planner")
            self.assertEqual(expansion_planner_view.build_colonize_planet_view(_make_win("colonize_planet_view")).title, "Colonize Planet")
            self.assertEqual(technology_view.build_technology_view(_make_win("technology_view")).title, "Scientific Research")
            self.assertEqual(market_view.build_market_view(_make_win("market_view")).title, "Market")
            self.assertEqual(market_view.build_monthly_trade_view(_make_win("monthly_trade_view")).title, "Automatic Monthly Trade")
            self.assertEqual(planet_view.build_planet_view(_make_win("planet_view")).title, "Planet View")
            self.assertEqual(outliner_view.build_outliner_view(_make_win("maingui")).subtitle, "Unavailable")
            self.assertEqual(ingame_hud_view.build_ingame_hud_view(_make_win("maingui")).title, "Game HUD")
            self.assertEqual(settings_view.build_settings_view(_make_win("settings_view")).title, "Settings")
            self.assertEqual(game_setup_view.build_game_setup_view(_make_win("game_setup")).title, "New Game")
            self.assertEqual(empire_creation_view.build_empire_creation_view(_make_win("empire_creation")).title, "Custom Empire")
            self.assertEqual(pause_menu_view.build_pause_menu_view(_make_win("pause_menu")).title, "Pause Menu")
            self.assertEqual(loadgame_view.build_loadgame_view(_make_win("loadgame_view")).title, "Load Game")
            self.assertEqual(gotobox_view.build_gotobox_view(_make_win("gotobox")).title, "Quick System Search")
            self.assertEqual(popup_dialog_view.build_popup_dialog_view(_make_win("popup_dialog")).title, "Confirmation Dialog")
            self.assertEqual(combat_view.build_combat_view(_make_win("combat_view")).title, "Space Combat")
            self.assertEqual(event_view.build_event_view(_make_win("event_window")).title, "Event")
            self.assertEqual(system_bodies_view.build_system_bodies_view("Sol", ()).title, "Celestial Bodies in Sol")
            self.assertTrue(government_view.get_empire_menu_entries())
            self.assertIn("diplomacy", diplomacy_view.build_diplomacy_view(_make_win("diplomacy_view")).view_id)
            self.assertIn("federation", federation_war_view.build_federation_view(_make_win("federation_view")).view_id)
            self.assertIn("leaders", leaders_traditions_view.build_leaders_view(_make_win("leaders_view")).view_id)
            self.assertEqual(exploration_views.build_exploration_view(_make_win("anomaly_view")).title, "Anomaly")
            self.assertEqual(ship_designer_view.build_ship_subview(_make_win("ship_designer_view")).title, "Ship Designer")
            self.assertEqual(resettlement_economy_views.build_resettlement_economy_view(_make_win("manual_resettlement_view")).title, "Manual Resettlement")
            self.assertEqual(politics_extra_views.build_politics_extra_view(_make_win("category_policies_view")).title, "Policies")
            self.assertEqual(megastructure_system_views.build_megastructure_system_view(_make_win("megastructure_view")).title, "Megastructure")

            # Populated views verifying EN summaries and dynamic titles
            tech_snap = _make_win(
                "technology_view",
                (
                    _node("area_name", WidgetKind.TEXT, "Physics", "technology_view/area_0/area_name"),
                    _node("name", WidgetKind.TEXT, "Laser II", "technology_view/area_0/research/name"),
                    _node("progress_value", WidgetKind.TEXT, "50%", "technology_view/area_0/research/progress_value"),
                    _node("researched", WidgetKind.BUTTON, "", "technology_view/researched"),
                ),
            )
            tv = technology_view.build_technology_view(tech_snap)
            ts = technology_view.format_technology_summary(tv)
            self.assertIn("Scientific Research:", ts)
            self.assertNotIn("Ricerca Scientifica", ts)

            mkt_snap = _make_win(
                "market_view",
                (
                    _node("resource_amount", WidgetKind.TEXT, "energy|1 500", "market_view/resources_grid/row_0/resource_amount"),
                    _node("tile", WidgetKind.BUTTON, "", "market_view/resources_grid/row_0/tile", checked=True),
                    _node("unit_price_buy", WidgetKind.TEXT, "1.30", "market_view/unit_price_buy"),
                    _node("close", WidgetKind.BUTTON, "", "market_view/close"),
                ),
            )
            mv = market_view.build_market_view(mkt_snap)
            self.assertIn("Energy Credits", mv.subtitle)
            self.assertIn("Active monthly trades:", market_view.format_market_summary(mv))
            self.assertEqual(build_virtual_view(_make_win("discoveries_view")).title, "Discoveries and Relics")

            disc_snap = _make_win(
                "discoveries_view",
                (
                    _node("tab_relics_active", WidgetKind.BUTTON, "", "discoveries_view/tab_relics_active"),
                    _node("relics_found_value", WidgetKind.TEXT, "1", "discoveries_view/relics_found_value"),
                    _node("close", WidgetKind.BUTTON, "Relics", "discoveries_view/close"),
                ),
            )
            dv = discoveries_view.build_discoveries_view(disc_snap)
            self.assertTrue(any(i.item_id == "discoveries:action:close" and i.label == "Close" for i in dv.items))
            self.assertIn("tab Relics", discoveries_view.format_discoveries_summary(dv))

            hud_snap = _make_win(
                "maingui",
                (
                    _node("amount", WidgetKind.TEXT, "+20 (-5)", "maingui/tb_energy_group/amount"),
                    _node("amount", WidgetKind.TEXT, "-3", "maingui/tb_alloys_group/amount"),
                ),
            )
            hv = ingame_hud_view.build_ingame_hud_view(hud_snap)
            self.assertIn("Resources:", ingame_hud_view.format_resources_summary(hv))
            self.assertIn("Warning deficits:", ingame_hud_view.format_empire_budget_summary(hv))

    def test_text_cleaner_english_mode(self) -> None:
        from stellaris_core.text_cleaner import clean_stellaris_text

        with use_language("en"):
            cleaned = clean_stellaris_text("£energy£ +10 £unity£ +5")
            self.assertIn("Energy credits", cleaned)
            self.assertIn("Unity", cleaned)
            self.assertNotIn("Crediti", cleaned)

    def test_galaxy_atlas_english_mode(self) -> None:
        from stellaris_core.galaxy_atlas import (
            CelestialBody,
            GalaxySnapshot,
            GalaxyStatus,
            HyperlaneEdge,
            StarSystemNode,
            build_bookmarks_view,
            build_galaxy_atlas_view,
            build_system_detail_view,
            format_atlas_summary,
        )

        sys_a = StarSystemNode(
            system_id=1,
            name="Sol",
            x=0.0,
            y=0.0,
            star_class="Class G",
            intel_level=3,
            owner_country_id=1,
            owner_name="UNE",
            transit_status="owned",
            surveyed_count=1,
            total_bodies=1,
            bodies_hidden_by_intel=False,
            hyperlanes=(HyperlaneEdge(target_system_id=2, target_name="Alpha", known=True, transit_status="chiuso", direction="north", length=10.0),),
            bodies=(CelestialBody(planet_id=10, name="Earth", planet_class="Continental", size=18, owner_name="UNE", is_colony=True, is_star=False, surveyed=True),),
        )
        sys_b = StarSystemNode(
            system_id=2,
            name="Alpha",
            x=10.0,
            y=0.0,
            star_class="Class K",
            intel_level=2,
            owner_country_id=2,
            owner_name="Rivals",
            transit_status="chiuso",
            surveyed_count=0,
            total_bodies=1,
            bodies_hidden_by_intel=True,
            hyperlanes=(),
            bodies=(),
        )
        gsnap = GalaxySnapshot(
            status=GalaxyStatus.READY,
            reason="ok",
            campaign_key="test",
            player_country_id=1,
            player_name="UNE",
            capital_system_id=1,
            total_galaxy_systems=10,
            systems=(sys_a, sys_b),
        )
        with use_language("en"):
            ov = build_galaxy_atlas_view(gsnap, origin_system_id=1, bookmarks={})
            self.assertIn("Galaxy Atlas", ov.title)
            self.assertIn("known", format_atlas_summary(gsnap, ov, origin_system_id=1).lower())
            dv = build_system_detail_view(gsnap, 1, origin_system_id=1, bookmarks={})
            self.assertIsNotNone(dv)
            self.assertIn("Sol", dv.title)
            joined_detail = " ".join(f"{i.label} {i.value}" for i in dv.items).lower()
            self.assertIn("closed", joined_detail)
            self.assertNotIn("chiuso", joined_detail)
            bv = build_bookmarks_view(gsnap, {}, origin_system_id=1)
            self.assertIn("Bookmarks", bv.title)

    def test_oldgui_reader_resource_sprites_english_mode(self) -> None:
        from stellaris_platform.oldgui_reader import OldGuiMemoryProvider

        dummy_provider = object.__new__(OldGuiMemoryProvider)
        with use_language("en"):
            self.assertEqual(dummy_provider._humanize_resource_sprite("GFX_resource_energy")[1], "Energy")
            self.assertEqual(dummy_provider._humanize_resource_sprite("GFX_unknown_xyz")[1], "Resource")

    def test_quick_nav_and_hud_status_english_mode(self) -> None:
        from stellaris_core.hud_readout_flow import get_status_text
        from stellaris_platform.quick_navigator_dialog import _format_entry

        with use_language("en"):
            item = VirtualItem(
                item_id="i1",
                label="Play",
                value="Ready",
                kind=VirtualItemKind.BUTTON,
                enabled=True,
                checked=None,
                focused=False,
                section="Actions",
                target_point=None,
            )
            self.assertEqual(_format_entry(0, 2, item), "[Actions] Play: Ready (1/2)")
            snap = _make_win(
                "frontendgui",
                (_node("settings", WidgetKind.BUTTON, "Settings", "frontendgui/menu/buttons/settings_container/settings"),),
            )
            ctrl = AccessibilityController(
                provider=_DummyProvider(snap),
                executor=_DummyExecutor(),
                speech=_DummySpeaker(),
            )
            ctrl.poll_once()
            st = get_status_text(ctrl)
            self.assertIn("StellarisAccess", st)
            self.assertIn("enabled", st.lower())
            self.assertIn("window: main menu", st.lower())

    def test_settings_catalog_keys_present_it_en(self) -> None:
        required_keys = (
            "settings.title",
            "settings.language",
            "settings.feed_verbosity",
            "settings.announce_position",
            "settings.braille_enabled",
            "settings.earcons_enabled",
            "settings.earcon_volume",
            "settings.auto_park_enabled",
            "settings.tooltip_wait_ms",
            "settings.poll_interval_ms",
            "settings.log_level",
            "settings.btn.reset",
            "settings.btn.open_logs",
            "settings.msg.saved",
        )
        for key in required_keys:
            self.assertNotEqual(t(key, lang="it"), key)
            self.assertNotEqual(t(key, lang="en"), key)
            self.assertTrue(t(key, lang="it").strip())
            self.assertTrue(t(key, lang="en").strip())

    def test_apply_runtime_settings_auto_it_en_hot_switch(self) -> None:
        from stellaris_platform.nvda_settings import NvdaSettingsManager, apply_runtime_settings

        snap = _make_win(
            "frontendgui",
            (_node("settings", WidgetKind.BUTTON, "Settings", "frontendgui/menu/buttons/settings_container/settings"),),
        )
        ctrl = AccessibilityController(
            provider=_DummyProvider(snap),
            executor=_DummyExecutor(),
            speech=_DummySpeaker(),
        )
        ctrl.poll_once()
        fake_conf: dict[str, dict[str, object]] = {}
        mgr = NvdaSettingsManager(conf_obj=fake_conf, nvda_lang_getter=lambda: "en_US")

        class _FakeApp:
            def __init__(self) -> None:
                self._terminated = False
                self._settings_mgr = mgr
                self._speech_sink = _DummySpeaker()
                self._executor = _DummyExecutor()
                self._logger = None
                self._controller = ctrl
                self._speech = _DummySpeaker()
                self.poll_ms = 200

            def _apply_poll_interval(self, ms: int) -> None:
                self.poll_ms = ms

        app = _FakeApp()
        with use_language("it"):
            apply_runtime_settings(app, AddonSettings(language="auto"), rebuild_view=True)
            self.assertEqual(get_language(), "en")
            self.assertEqual(ctrl._nav.current_view.title, "Main Menu")
            apply_runtime_settings(app, AddonSettings(language="it"), rebuild_view=True)
            self.assertEqual(get_language(), "it")
            self.assertEqual(ctrl._nav.current_view.title, "Menu principale")
            apply_runtime_settings(app, AddonSettings(language="en"), rebuild_view=True)
            self.assertEqual(get_language(), "en")
            self.assertEqual(ctrl._nav.current_view.title, "Main Menu")

    def test_controller_error_paths_english_mode(self) -> None:
        from stellaris_core.views.models import VirtualView

        snap_det = ProbeSnapshot(
            status=ProviderStatus.DETACHED,
            reason="process_not_attached",
            timestamp=1.0,
            process_id=0,
            build_version="4.6.2",
            active_window_name="",
            focused_widget_addr=0,
            viewport=None,
            windows=(),
            read_duration_ms=0.0,
        )
        speaker = _DummySpeaker()
        exec_fail = _DummyExecutor(fail_reason="target_window_not_foreground")
        ctrl = AccessibilityController(provider=_DummyProvider(snap_det), executor=exec_fail, speech=speaker)
        with use_language("en"):
            ctrl._last_snapshot = snap_det
            ctrl._announce_unavailable()
            self.assertIn("not attached", speaker.spoken[-1].lower())

            ctrl._last_snapshot = ProbeSnapshot(
                status=ProviderStatus.SCHEMA_MISMATCH,
                reason="timestamp_mismatch",
                timestamp=1.0,
                process_id=1,
                build_version="4.6.2",
                active_window_name="",
                focused_widget_addr=0,
                viewport=None,
                windows=(),
                read_duration_ms=0.0,
            )
            ctrl._announce_unavailable()
            self.assertIn("incompatible", speaker.spoken[-1].lower())

            hud_snap = _make_win(
                "maingui",
                (_node("time", WidgetKind.TEXT, "2200.01.01", "maingui/time_window/time"),),
            )
            ctrl_gov = AccessibilityController(provider=_DummyProvider(hud_snap), executor=exec_fail, speech=speaker)
            ctrl_gov.poll_once()
            ctrl_gov.open_government_view()
            self.assertIn("Government and Council", speaker.spoken[-1])

            ctrl._nav.apply_view(
                VirtualView(
                    view_id="pause_menu",
                    title="Pause Menu",
                    subtitle="",
                    sections=("Actions",),
                    items=(
                        VirtualItem(
                            item_id="pause:back",
                            label="Resume",
                            value="",
                            kind=VirtualItemKind.BUTTON,
                            enabled=True,
                            checked=None,
                            focused=False,
                            section="Actions",
                            target_point=ScreenPoint(x=10, y=10),
                        ),
                    ),
                    escape_closes=True,
                )
            )
            ctrl.go_back()
            self.assertIn("Cannot go back", speaker.spoken[-1])
            self.assertNotIn("Impossibile", speaker.spoken[-1])

            ctrl._nav.apply_view(
                VirtualView(
                    view_id="settings_view",
                    title="Settings",
                    subtitle="",
                    sections=("Options",),
                    items=(
                        VirtualItem(
                            item_id="s:vol",
                            label="Volume",
                            value="50",
                            kind=VirtualItemKind.SPIN_OPTION,
                            enabled=True,
                            checked=None,
                            focused=False,
                            section="Options",
                            target_point=None,
                            prev_point=ScreenPoint(x=5, y=5),
                            next_point=ScreenPoint(x=15, y=5),
                            prev_enabled=True,
                            next_enabled=True,
                        ),
                    ),
                    escape_closes=True,
                )
            )
            ctrl._adjust_adjustable(1)
            self.assertIn("Action not performed", speaker.spoken[-1])
            self.assertNotIn("Azione non eseguita", speaker.spoken[-1])

    def test_hot_switch_it_en_it_rebuilds_view(self) -> None:
        snap = _make_win(
            "frontendgui",
            (_node("settings", WidgetKind.BUTTON, "Settings", "frontendgui/menu/buttons/settings_container/settings"),),
        )
        speaker = _DummySpeaker()
        ctrl = AccessibilityController(
            provider=_DummyProvider(snap),
            executor=_DummyExecutor(),
            speech=speaker,
        )
        with use_language("it"):
            ctrl.poll_once()
            self.assertEqual(get_language(), "it")
            ctrl.apply_settings(AddonSettings(language="en"), rebuild_view=True)
            self.assertEqual(get_language(), "en")
            self.assertEqual(ctrl._nav.current_view.title, "Main Menu")
            ctrl.apply_settings(AddonSettings(language="it"), rebuild_view=True)
            self.assertEqual(get_language(), "it")
            self.assertEqual(ctrl._nav.current_view.title, "Menu principale")

    def test_gettext_po_compiles_and_covers_all_router_scripts(self) -> None:
        po_path = _ADDON_DIR / "locale" / "it" / "LC_MESSAGES" / "nvda.po"
        self.assertTrue(po_path.is_file())
        with tempfile.TemporaryDirectory() as tmp:
            mo_path = Path(tmp) / "nvda.mo"
            mo_out = compile_po.compile_po_file(po_path, mo_path)
            self.assertEqual(mo_out, mo_path)
            self.assertTrue(mo_out.is_file())
            with mo_path.open("rb") as fh:
                trans = gettext.GNUTranslations(fh)

        router_path = _APP_MODULES / "stellaris.py"
        tree = ast.parse(router_path.read_text(encoding="utf-8"), filename=str(router_path))
        script_descs: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_":
                if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                    script_descs.append(node.args[0].value)
        self.assertGreater(len(script_descs), 20)
        for msg in script_descs:
            translated = trans.gettext(msg)
            self.assertTrue(translated.strip())
            self.assertNotEqual(translated, msg, f"Missing IT gettext translation for @script description: {msg!r}")

    def test_localisation_loader_respects_dlc_load_and_language_priority(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            game_dir = root / "game"
            loc_en = game_dir / "localisation" / "english"
            loc_it = game_dir / "localisation" / "italian"
            loc_en.mkdir(parents=True)
            loc_it.mkdir(parents=True)
            (loc_en / "test_l_english.yml").write_text(
                'l_english:\n sc_test_star:0 "Hello English"\n pc_only_en:0 "English Only"\n',
                encoding="utf-8-sig",
            )
            (loc_it / "test_l_italian.yml").write_text(
                'l_italian:\n sc_test_star:0 "Ciao Italiano"\n',
                encoding="utf-8-sig",
            )

            user_dir = root / "user"
            user_dir.mkdir(parents=True)
            (user_dir / "settings.txt").write_text('language="l_italian"\n', encoding="utf-8")
            (user_dir / "dlc_load.json").write_text(json.dumps({"enabled_mods": []}), encoding="utf-8")

            # Fake unenabled Italian mod 2611194666 in workshop folder must NOT be auto-loaded
            fake_mod = root / "steamapps" / "workshop" / "content" / "281990" / "2611194666" / "localisation" / "english"
            fake_mod.mkdir(parents=True)
            (fake_mod / "override_l_english.yml").write_text(
                'l_english:\n sc_test_star:0 "FORCED MOD MUST NOT LOAD"\n',
                encoding="utf-8-sig",
            )

            dirs = discover_stellaris_localisation_dirs(
                exe_path=str(game_dir / "stellaris.exe"),
                user_dirs=[user_dir],
                steam_roots=[root],
            )
            self.assertFalse(any("2611194666" in str(d) for d in dirs), f"Unenabled mod loaded: {dirs}")
            resolver = StellarisLocalisationResolver(search_dirs=dirs, user_dirs=[user_dir])
            self.assertEqual(resolver.resolve("sc_test_star"), "Ciao Italiano")
            self.assertEqual(resolver.resolve("pc_only_en"), "English Only")

            # When settings.txt specifies l_english, _l_english.yml MUST beat any _l_italian.yml in the same folder.
            mixed_dir = root / "mixed"
            mixed_dir.mkdir(parents=True)
            (mixed_dir / "a_l_italian.yml").write_text(
                'l_italian:\n sc_test_star:0 "Italiano Non Richiesto"\n',
                encoding="utf-8-sig",
            )
            (mixed_dir / "b_l_english.yml").write_text(
                'l_english:\n sc_test_star:0 "Genuine English"\n',
                encoding="utf-8-sig",
            )
            en_user_dir = root / "user_en"
            en_user_dir.mkdir(parents=True)
            (en_user_dir / "settings.txt").write_text('language="l_english"\n', encoding="utf-8")
            (en_user_dir / "dlc_load.json").write_text(json.dumps({"enabled_mods": []}), encoding="utf-8")
            en_resolver = StellarisLocalisationResolver(search_dirs=(mixed_dir,), user_dirs=[en_user_dir])
            self.assertEqual(en_resolver.resolve("sc_test_star"), "Genuine English")

            with use_language("en"):
                self.assertEqual(resolver.resolve_alert("no_research"), "No active research")
                self.assertEqual(tr("Ciao", "Hello"), "Hello")

    def test_console_open_close_announcements_and_edit_guard_it_en(self) -> None:
        from dataclasses import replace

        base = _make_win(
            "maingui",
            (_node("time", WidgetKind.TEXT, "2200.01.01", "maingui/time_window/time"),),
        )
        open_snap = replace(base, console_open=True)
        closed_snap = replace(base, console_open=False)

        provider = _DummyProvider(open_snap)
        speaker = _DummySpeaker()
        executor = _DummyExecutor()
        ctrl = AccessibilityController(provider=provider, executor=executor, speech=speaker)

        with use_language("it"):
            # Already open on first poll -> announce immediately.
            ctrl.poll_once()
            self.assertTrue(any("Console di debug aperta" in s for s in speaker.spoken))
            self.assertTrue(ctrl.is_editing_text())
            self.assertFalse(ctrl.go_back())

            # Steady open state -> no repeated announcement.
            count_before = len(speaker.spoken)
            ctrl.poll_once()
            self.assertEqual(len(speaker.spoken), count_before)

            # Transition to closed -> announce closed and release edit guard.
            provider._snapshot = closed_snap
            ctrl.poll_once()
            self.assertTrue(any("Console di debug chiusa" in s for s in speaker.spoken))
            self.assertFalse(ctrl.is_editing_text())

        # English mode transition check.
        provider2 = _DummyProvider(closed_snap)
        speaker2 = _DummySpeaker()
        ctrl2 = AccessibilityController(provider=provider2, executor=executor, speech=speaker2)
        with use_language("en"):
            ctrl2.poll_once()
            provider2._snapshot = open_snap
            ctrl2.poll_once()
            self.assertTrue(any("Debug console opened" in s for s in speaker2.spoken))
            self.assertTrue(ctrl2.is_editing_text())
            self.assertFalse(ctrl2.go_back())
            provider2._snapshot = closed_snap
            ctrl2.poll_once()
            self.assertTrue(any("Debug console closed" in s for s in speaker2.spoken))
            self.assertFalse(ctrl2.is_editing_text())

    def test_oldgui_reader_is_console_focused_and_caches(self) -> None:
        import struct
        from stellaris_platform.oldgui_reader import OldGuiMemoryProvider

        class _FakeReader:
            def __init__(self, mem: dict[int, bytes]) -> None:
                self._mem = mem
                self.reads = 0

            def read_bytes(self, addr: int, size: int) -> bytes | None:
                self.reads += 1
                out = bytearray()
                for i in range(size):
                    chunk = self._mem.get(addr + i)
                    if chunk is None:
                        return None
                    out.extend(chunk)
                return bytes(out)

        def _put_bytes(mem: dict[int, bytes], addr: int, data: bytes) -> None:
            for i, b in enumerate(data):
                mem[addr + i] = bytes([b])

        heap_next = [0x600000]

        def _std_str(mem: dict[int, bytes], text: str) -> bytes:
            raw = text.encode("ascii")
            buf = bytearray(32)
            if len(raw) <= 15:
                buf[: len(raw)] = raw
                struct.pack_into("<Q", buf, 0x18, 15)
            else:
                hp = heap_next[0]
                heap_next[0] += len(raw) + 16
                _put_bytes(mem, hp, raw + b"\x00")
                struct.pack_into("<Q", buf, 0x00, hp)
                struct.pack_into("<Q", buf, 0x18, len(raw) + 1)
            struct.pack_into("<Q", buf, 0x10, len(raw))
            return bytes(buf)

        mem: dict[int, bytes] = {}
        con_obj, con_tp = 0x100000, 0x200000
        btn_obj, btn_tp = 0x300000, 0x400000
        _put_bytes(mem, con_obj + 0x38, struct.pack("<Q", con_tp))
        _put_bytes(mem, con_tp + 0x48, _std_str(mem, "console_edit"))
        _put_bytes(mem, con_tp + 0x78, _std_str(mem, "interface/console.gui"))
        _put_bytes(mem, btn_obj + 0x38, struct.pack("<Q", btn_tp))
        _put_bytes(mem, btn_tp + 0x48, _std_str(mem, "play_btn"))
        _put_bytes(mem, btn_tp + 0x78, _std_str(mem, "interface/main.gui"))

        reader = _FakeReader(mem)
        schema = {
            "cgui_object": {"type_ptr": "0x38"},
            "tooltip": {"type_file_offset": "0x78"},
            "clausewitz": {
                "std_string_buf": "0x00",
                "std_string_size": "0x10",
                "std_string_cap": "0x18",
                "std_string_sso_max": 15,
            },
        }
        prov = OldGuiMemoryProvider(reader=reader, schema=schema)
        self.assertFalse(prov._is_console_focused(0))
        self.assertTrue(prov._is_console_focused(con_obj))
        reads_after_first = reader.reads
        # Cached hit: only reads type_ptr (1 read), skips reading type_name/type_file strings.
        self.assertTrue(prov._is_console_focused(con_obj))
        self.assertEqual(reader.reads, reads_after_first + 1)
        self.assertFalse(prov._is_console_focused(btn_obj))

    def test_probe_snapshot_to_dict_includes_console_open(self) -> None:
        from dataclasses import replace

        snap = replace(_make_win("maingui"), console_open=True)
        self.assertTrue(snap.to_dict()["console_open"])
        self.assertFalse(_make_win("maingui").to_dict()["console_open"])


if __name__ == "__main__":
    unittest.main()
