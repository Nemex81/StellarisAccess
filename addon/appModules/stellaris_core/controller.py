"""Core accessibility controller coordinating reads, navigation, actions, and speech."""

from __future__ import annotations

from pathlib import Path
import time
from typing import Callable, Protocol

from . import atlas_flow as _atlas_flow
from . import hud_readout_flow as _hud_readout_flow
from . import interaction_flow as _interaction_flow
from . import overlay_flow as _overlay_flow
from . import shortcut_flow as _shortcut_flow; from . import quicksave_flow as _quicksave_flow
from . import window_readout as _window_readout
from .announcement_feed import AnnouncementHistory, FeedDiffTracker, FeedVerbosity
from .galaxy_atlas import GalaxySnapshot
from .help_catalog import format_global_help_text
from .i18n import set_language, tr
from .models import ProbeSnapshot, ProviderStatus
from .navigation import NavigationState
from .reason_labels import translate_reason_it
from .settings_model import AddonSettings, DEFAULT_SETTINGS
from .speech_pipeline import SpeechPipeline
from .speech_priority import SpeechPriority
from .telemetry import TelemetryLogger, TelemetryRecorder
from .version import ADDON_VERSION; from .update_model import BootGraceTracker
from .views.builder import build_virtual_view
from .views.fleet_view import format_fleet_orders_summary
from .views.government_view import EMPIRE_MENU_ENTRIES, get_empire_menu_entries
from .views.ingame_hud_view import (
    build_ingame_hud_view,
    format_alerts_summary,
    format_empire_budget_summary,
    format_resources_summary,
    format_time_summary,
)
from .views.models import VirtualItemKind, VirtualView

VK_B = 0x42
VK_C = 0x43
VK_F = 0x46
VK_F4 = 0x73
VK_O = 0x4F
VK_V = 0x56
VK_X = 0x58
VK_Z = 0x5A
HELP_TEXT_IT = format_global_help_text()

_TAB_HOTKEYS: dict[str, int] = {
    "planet:tab:summary": VK_Z,
    "planet:tab:management": VK_X,
    "planet:tab:population": VK_C,
    "planet:tab:armies": VK_V,
    "planet:tab:corporate": VK_B,
    "market:tab:market": VK_Z,
    "market:tab:slave_market": VK_X,
    "starbase:tab:starbase": VK_Z,
    "starbase:tab:defenses": VK_X,
    "starbase:tab:macro_builder": VK_C,
    "starbase:tab:shipyard": VK_V,
    "fm:tab:fleet_manager": VK_Z,
    "fm:tab:ship_designer": VK_X,
    "fm:tab:creature_designer": VK_C,
    "gov:tab:council": VK_Z,
    "gov:tab:edicts": VK_X,
    "gov:tab:factions": VK_C,
    "gov:tab:ideologies": VK_V,
    "gov:tab:overview": VK_Z,
    "gov:tab:budget": VK_X,
    "gov:tab:demographics": VK_C,
    "gov:tab:advisor": VK_V,
    "gov:tab:log": VK_Z,
    "gov:tab:anomalies": VK_X,
    "gov:tab:focus": VK_C,
    "gov:tab:victories": VK_V,
    "trad:tab:traditions": VK_Z,
    "trad:tab:crisis": VK_C,
    "dip:tab:galaxy": VK_Z,
    "dip:tab:agreements": VK_X,
    "dip:tab:shroud": VK_C,
    "dip:tab:diplomacy": VK_Z,
    "dip:tab:espionage": VK_X,
    "fed:tab:levels": VK_Z,
    "fed:tab:members": VK_X,
    "fed:tab:fleets": VK_C,
    "fed:tab:laws": VK_V,
    "gc:tab:community": VK_Z,
    "gc:tab:senate": VK_X,
    "gc:tab:resolutions": VK_C,
    "discoveries:tab:relics": VK_Z,
    "discoveries:tab:collection": VK_X,
    "discoveries:tab:vivarium": VK_C,
    "discoveries:tab:astral_actions": VK_V,
}


class SnapshotProvider(Protocol):
    def read_snapshot(self) -> ProbeSnapshot: ...


class ActionExecutor(Protocol):
    def click_client(self, x: int, y: int) -> tuple[bool, str]: ...

    def send_escape(self) -> tuple[bool, str]: ...

    def send_key_vk(self, vk: int) -> tuple[bool, str]: ...


class GalaxyProvider(Protocol):
    def read_galaxy_snapshot(self) -> GalaxySnapshot: ...


class BookmarkStore(Protocol):
    def load_campaign(self, campaign_key: str) -> dict[int, tuple[int, str]]: ...

    def set_slot(self, campaign_key: str, slot: int, system_id: int, system_name: str) -> bool: ...

    def remove_slot(self, campaign_key: str, slot: int) -> bool: ...

    def toggle_system(
        self, campaign_key: str, system_id: int, system_name: str
    ) -> tuple[bool, int | None]: ...


class AccessibilityController:
    """Platform-independent orchestrator for StellarisAccess."""

    def __init__(
        self,
        provider: SnapshotProvider,
        executor: ActionExecutor,
        speech: SpeechPipeline,
        clock: Callable[[], float] = time.monotonic,
        on_log: Callable[[str], None] | None = None,
        logger: TelemetryLogger | None = None,
        galaxy_provider: GalaxyProvider | None = None,
        bookmark_store: BookmarkStore | None = None,
        settings: AddonSettings | None = None,
        on_setting_changed: Callable[[str, object], None] | None = None,
    ) -> None:
        self._provider = provider
        self._executor = executor
        self._speech = speech
        self._clock = clock
        self._on_log = on_log
        self._telemetry = TelemetryRecorder(logger=logger)
        self._galaxy_provider = galaxy_provider
        self._bookmark_store = bookmark_store
        self._settings: AddonSettings = settings if isinstance(settings, AddonSettings) else DEFAULT_SETTINGS
        self._on_setting_changed = on_setting_changed
        self._nav = NavigationState()
        self._enabled = True
        self._last_snapshot: ProbeSnapshot | None = None
        self._last_error_key: str = ""
        self._last_poll_ms: float = 0.0
        self._pending_action_kind: str = ""
        self._pending_item_id: str = ""
        self._pending_before_val: str = ""
        self._pending_before_checked: bool | None = None
        self._last_hud_speed: str = ""
        self._last_hud_msg_ids: set[str] = set()
        self._feed_verbosity: FeedVerbosity = self._parse_verbosity(self._settings.feed_verbosity)
        self._feed_history: AnnouncementHistory = AnnouncementHistory(max_entries=100)
        self._feed_tracker: FeedDiffTracker = FeedDiffTracker()
        self._outliner_mode: bool = False
        self._help_mode: str = ""
        self._help_category_key: str = ""
        self._help_return_view: VirtualView | None = None
        self._atlas_mode: str = ""
        self._atlas_parent_mode: str = "overview"
        self._atlas_system_id: int | None = None
        self._atlas_origin_id: int | None = None
        self._atlas_snapshot: GalaxySnapshot | None = None
        self._atlas_return_view: VirtualView | None = None
        self._combat_poll_counter: int = 0
        self._active_combat_fleet_ids: set[int] = set()
        self._empire_menu_mode: bool = False
        self._empire_menu_return_view: VirtualView | None = None
        self._system_bodies_mode: bool = False
        self._system_bodies_return_view: VirtualView | None = None
        self._system_bodies_system_name: str = ""
        self._last_console_open: bool = False
        self._last_exit_edit_key: tuple[str, str] | None = None
        self._last_gotobox_readout_ts: float = 0.0
        self._hint_token: int = 0; self._boot_grace = BootGraceTracker()

    @staticmethod
    def _parse_verbosity(value: str) -> FeedVerbosity:
        try:
            return FeedVerbosity(str(value or "standard").strip().lower())
        except ValueError:
            return FeedVerbosity.STANDARD

    @property
    def settings(self) -> AddonSettings:
        return self._settings

    def apply_settings(self, settings: AddonSettings, *, rebuild_view: bool = False) -> None:
        """Apply updated AddonSettings live without dropping focus."""
        if not isinstance(settings, AddonSettings):
            return
        self._settings = settings
        self._feed_verbosity = self._parse_verbosity(settings.feed_verbosity)
        if settings.language in ("it", "en"):
            set_language(settings.language)
        if rebuild_view and self._last_snapshot is not None and self._last_snapshot.status == ProviderStatus.READY:
            if not self._help_mode and not self._atlas_mode and not self._empire_menu_mode and not self._system_bodies_mode:
                view = build_virtual_view(self._last_snapshot, prefer_outliner=self._outliner_mode)
                if view is not None:
                    self._nav.apply_view(view)
            elif self._help_mode:
                prev_mode, prev_cat, saved_return = self._help_mode, self._help_category_key, self._help_return_view
                self._help_mode = ""; self._help_category_key = ""
                if saved_return is not None and saved_return.view_id not in ("help:global", "help:context"): self._nav.apply_view(saved_return)
                self.toggle_global_help() if prev_mode == "global" else self.toggle_context_help()
                if prev_mode == "global" and prev_cat: _overlay_flow.enter_help_category_by_key(self, prev_cat)
            elif self._empire_menu_mode:
                self._empire_menu_mode = False
                self.toggle_empire_menu()

    @property
    def feed_verbosity(self) -> FeedVerbosity:
        return self._feed_verbosity

    @property
    def feed_history(self) -> AnnouncementHistory:
        return self._feed_history

    @property
    def atlas_mode(self) -> str:
        return self._atlas_mode

    @property
    def telemetry(self) -> TelemetryRecorder:
        return self._telemetry

    @property
    def help_mode(self) -> str:
        return self._help_mode

    @property
    def outliner_mode(self) -> bool:
        return self._outliner_mode

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def last_snapshot(self) -> ProbeSnapshot | None:
        return self._last_snapshot

    @property
    def last_poll_ms(self) -> float:
        return self._last_poll_ms

    @property
    def navigation(self) -> NavigationState:
        return self._nav

    def _log(self, msg: str, *, level: str = "info", debug_only: bool = False) -> None:
        self._telemetry.record_event("controller", msg, level=level, debug_only=debug_only)
        if self._on_log is not None and not debug_only:
            self._on_log(msg)

    def _announce_view_header(self, view: VirtualView) -> str:
        header = view.title
        if view.subtitle:
            header = f"{header}, {view.subtitle}"
        item = self._nav.current_item()
        if item is None:
            return f"{header}. {tr('Nessun controllo disponibile.', 'No controls available.')}"
        desc = item.describe(self._nav.current_index + 1, len(view.items), include_position=self._settings.announce_position)
        return f"{header}. {desc}"

    def _announce_current_item(self, priority: SpeechPriority = SpeechPriority.NAVIGATION) -> bool:
        view = self._nav.current_view
        item = self._nav.current_item()
        if view is None or item is None:
            _shortcut_flow.cancel_pending_hint(self)
            return self._speech.say(tr("Nessun controllo attivo disponibile.", "No active control available."), priority=priority, dedup_key="no_item")
        ok = self._speech.say(item.describe(self._nav.current_index + 1, len(view.items), include_position=self._settings.announce_position), priority=priority)
        if ok: _shortcut_flow.schedule_current_item_hint(self)
        return ok

    def poll_once(self) -> ProbeSnapshot:
        t0 = self._clock()
        snap = self._provider.read_snapshot()
        self._last_snapshot = snap
        self._last_poll_ms = max(0.0, (self._clock() - t0) * 1000.0)
        self._telemetry.record_poll(
            self._last_poll_ms,
            snap.status,
            snap.active_window_name,
            int(snap.stats.get("widgets_total", 0)) if snap.stats else 0,
        )

        if snap.status != ProviderStatus.READY:
            _shortcut_flow.cancel_pending_hint(self)
            err_key = f"{snap.status.value}:{snap.reason}"
            if err_key != self._last_error_key:
                self._last_error_key = err_key
                self._outliner_mode = False
                self._help_mode = ""; self._help_category_key = ""
                self._help_return_view = None
                self._reset_atlas_state()
                self._nav.clear()
                if snap.status == ProviderStatus.SCHEMA_MISMATCH:
                    self._speech.say(tr("Versione di Stellaris non compatibile con lo schema attuale. Comandi nativi preservati.", "Stellaris version is incompatible with the current schema. Native controls preserved."), priority=SpeechPriority.CRITICAL, dedup_key=err_key)
                elif snap.status == ProviderStatus.READ_ERROR:
                    if self._boot_grace.should_suppress_read_error(snap.status, snap.reason, self._clock()): self._last_error_key = ""
                    else: self._speech.say(tr("Lettura memoria Stellaris non disponibile. Comandi nativi preservati.", "Stellaris memory read unavailable. Native controls preserved."), priority=SpeechPriority.STATUS, dedup_key=err_key)
                self._log(f"Provider non pronto: {err_key}")
            return snap

        self._boot_grace.mark_ready()
        if self._last_error_key:
            self._log(f"Provider pronto: active={snap.active_window_name or 'none'}")
        self._last_error_key = ""
        console_now = bool(getattr(snap, "console_open", False))
        if console_now != self._last_console_open:
            self._last_console_open = console_now
            if console_now:
                _shortcut_flow.cancel_pending_hint(self); self._outliner_mode = False; self._reset_atlas_state(); self._empire_menu_mode = False; self._system_bodies_mode = False
                c_msg = tr(
                    "Console di debug aperta. Premi backslash o Escape per chiuderla.",
                    "Debug console opened. Press backslash or Escape to close it.",
                )
                self._telemetry.record_event("console_open", c_msg)
                self._feed_history.record("console", c_msg, self._clock())
                self._speech.say(c_msg, priority=SpeechPriority.CRITICAL, interrupt=True, dedup_key="console:open")
            else:
                c_msg = tr("Console di debug chiusa.", "Debug console closed.")
                self._telemetry.record_event("console_close", c_msg)
                self._feed_history.record("console", c_msg, self._clock())
                self._speech.say(c_msg, priority=SpeechPriority.STATUS, interrupt=True, dedup_key="console:close")
        active = snap.active_window()
        if active is not None and active.name in ("frontendgui", "settings_view", "game_setup", "loadgame_view"):
            self._outliner_mode = False
            self._reset_atlas_state()
            self._empire_menu_mode = False
            self._empire_menu_return_view = None
            self._system_bodies_mode = False
            self._system_bodies_return_view = None
            self._system_bodies_system_name = ""

        if self._help_mode:
            return snap

        view = build_virtual_view(snap, prefer_outliner=self._outliner_mode)
        if self._atlas_mode:
            if view is not None and view.view_id == "event_window":
                self._reset_atlas_state()
            else:
                return snap
        if self._empire_menu_mode:
            if view is not None and view.view_id == "event_window":
                self._empire_menu_mode = False
                self._empire_menu_return_view = None
            else:
                return snap
        if self._system_bodies_mode:
            if view is not None and view.view_id == "event_window":
                self._system_bodies_mode = False
                self._system_bodies_return_view = None
                self._system_bodies_system_name = ""
            else:
                return snap
        if view is None:
            _shortcut_flow.cancel_pending_hint(self)
            self._nav.clear()
            return snap

        view_changed, _item_changed = self._nav.apply_view(view)
        if getattr(self, "_qs_state", None) is not None and self._qs_state.stage: _quicksave_flow.tick_quicksave(self, view)
        if not self.is_editing_text() or view_changed:
            self._last_exit_edit_key = None
        if view_changed:
            _shortcut_flow.cancel_pending_hint(self)
            if self._settings.auto_park_enabled and self._nav.last_change_kind == "view":
                self._safe_park_cursor(force=False)
            if view.view_id == "maingui":
                self._last_hud_speed = self._extract_speed_label(view)
                self._last_hud_msg_ids = {
                    i.item_id for i in view.items if i.item_id.startswith("hud:msg:")
                }
                self._feed_tracker.seed(view)
            if not _quicksave_flow.is_quicksave_silencing(self): _window_readout.announce_view_change(self, view, console_open=console_now)
        elif view.view_id in ("maingui", "outliner"):
            hud_view = self._resolve_hud_view()
            if hud_view is not None:
                speed_now = self._extract_speed_label(hud_view)
                if speed_now and self._last_hud_speed and speed_now != self._last_hud_speed:
                    self._last_hud_speed = speed_now
                    self._feed_history.record("speed", speed_now, self._clock())
                    if self._feed_verbosity.allows("speed"):
                        self._speech.say(
                            speed_now,
                            priority=SpeechPriority.STATUS,
                            interrupt=False,
                            dedup_key=f"hud_speed:{speed_now}",
                        )
                elif speed_now:
                    self._last_hud_speed = speed_now
                new_alerts, new_msgs = self._feed_tracker.diff(hud_view)
                self._last_hud_msg_ids = {
                    i.item_id for i in hud_view.items if i.item_id.startswith("hud:msg:")
                }
                if new_alerts:
                    alert_msg = tr(f"Nuovo avviso: {new_alerts[0].label}.", f"New alert: {new_alerts[0].label}.")
                    self._feed_history.record("alert", alert_msg, self._clock())
                    if self._feed_verbosity.allows("alert"):
                        self._speech.say(
                            alert_msg,
                            priority=SpeechPriority.STATUS,
                            interrupt=False,
                            dedup_key=f"hud_alert:{new_alerts[0].item_id}:{new_alerts[0].label}",
                        )
                if new_msgs:
                    msg_txt = tr(f"Nuova notifica: {new_msgs[0].label}.", f"New notification: {new_msgs[0].label}.")
                    self._feed_history.record("message", msg_txt, self._clock())
                    if self._feed_verbosity.allows("message"):
                        self._speech.say(
                            msg_txt,
                            priority=SpeechPriority.STATUS,
                            interrupt=False,
                            dedup_key=f"hud_msg:{new_msgs[0].item_id}:{new_msgs[0].label}",
                        )
        # Proactive read-only player combat alert every 10 in-game polls
        if active is not None and active.name not in ("frontendgui", "settings_view", "game_setup", "loadgame_view"):
            self._combat_poll_counter += 1
            if self._combat_poll_counter >= 10:
                self._combat_poll_counter = 0
                self._check_proactive_combat_alerts()
        return snap

    def _check_proactive_combat_alerts(self) -> None:
        _hud_readout_flow.check_proactive_combat_alerts(self)

    def _resolve_hud_view(self) -> VirtualView | None:
        view = self._nav.current_view
        if view is not None and view.view_id == "maingui":
            return view
        snap = self._last_snapshot
        if snap is not None and snap.status == ProviderStatus.READY:
            main_win = next(
                (w for w in snap.windows if w.name == "maingui" or w.source == "maingui"),
                None,
            )
            if main_win is not None:
                return build_ingame_hud_view(snap, main_win)
        return None

    def _close_help_overlay(self, *, announce: bool = True) -> bool:
        return _overlay_flow.close_help_overlay(self, announce=announce)

    def _open_help_overlay(self, mode: str) -> None:
        _overlay_flow.open_help_overlay(self, mode)

    def toggle_global_help(self) -> None:
        """Toggle the categorized General Help overlay."""
        self._open_help_overlay("global")

    def toggle_context_help(self) -> None:
        """Toggle the dynamic Contextual Help overlay for the active screen."""
        self._open_help_overlay("context")

    def toggle_outliner_mode(self) -> None:
        """Switch between main in-game HUD and virtualized Outliner view."""
        _overlay_flow.toggle_outliner_mode(self)

    @staticmethod
    def _extract_speed_label(view: VirtualView) -> str:
        if "," in view.subtitle:
            return view.subtitle.split(",", 1)[1].strip()
        return view.subtitle.strip()

    def _reset_atlas_state(self) -> None:
        _atlas_flow.reset_atlas_state(self)

    def _load_bookmarks(self, snap: GalaxySnapshot | None) -> dict[int, tuple[int, str]]:
        return _atlas_flow.load_bookmarks(self, snap)

    def _refresh_galaxy_snapshot(self, *, force: bool = True) -> GalaxySnapshot | None:
        return _atlas_flow.refresh_galaxy_snapshot(self, force=force)

    def _close_atlas_overlay(self, *, announce: bool = True) -> bool:
        return _atlas_flow.close_atlas_overlay(self, announce=announce)

    def _show_atlas_overview(self, snap: GalaxySnapshot, *, announce: bool = True) -> None:
        _atlas_flow.show_atlas_overview(self, snap, announce=announce)

    def _show_atlas_system(
        self,
        snap: GalaxySnapshot,
        system_id: int,
        *,
        parent_mode: str | None = None,
        announce: bool = True,
    ) -> bool:
        return _atlas_flow.show_atlas_system(self, snap, system_id, parent_mode=parent_mode, announce=announce)

    def _show_atlas_bookmarks(self, snap: GalaxySnapshot, *, announce: bool = True) -> None:
        _atlas_flow.show_atlas_bookmarks(self, snap, announce=announce)

    def toggle_galaxy_atlas(self) -> None:
        """Open or close the dynamic fog-of-war-safe Galaxy Atlas (Alt+G)."""
        _atlas_flow.toggle_galaxy_atlas(self)

    def toggle_bookmarks_view(self) -> None:
        """Open or close persistent campaign Bookmarks (Alt+Shift+B)."""
        _atlas_flow.toggle_bookmarks_view(self)

    def handle_bookmark_slot(self, slot: int, *, save: bool) -> None:
        """Save or jump to a persistent bookmark slot (1..9)."""
        _atlas_flow.handle_bookmark_slot(self, slot, save=save)

    def _activate_atlas_item(self, item_id: str) -> None:
        _atlas_flow.activate_atlas_item(self, item_id)

    def should_passthrough_space(self) -> bool:
        """Let Space natively pause/unpause Stellaris when on the main HUD or Outliner."""
        if self._help_mode or self._atlas_mode or self._empire_menu_mode or self._system_bodies_mode:
            return False
        view = self._nav.current_view
        return bool(view is not None and view.view_id in ("maingui", "outliner"))

    def read_hud_time(self) -> None:
        hud = self._resolve_hud_view()
        if hud is None:
            self._speech.say(tr("Non sei nell'HUD di partita.", "You are not on the in-game HUD."), priority=SpeechPriority.USER_ACTION)
            return
        self._speech.say(format_time_summary(hud), priority=SpeechPriority.USER_ACTION, interrupt=True)

    def read_hud_resources(self) -> None:
        hud = self._resolve_hud_view()
        if hud is None:
            self._speech.say(tr("Non sei nell'HUD di partita.", "You are not on the in-game HUD."), priority=SpeechPriority.USER_ACTION)
            return
        self._speech.say(format_resources_summary(hud), priority=SpeechPriority.USER_ACTION, interrupt=True)

    def read_hud_alerts(self) -> None:
        hud = self._resolve_hud_view()
        if hud is None:
            self._speech.say(tr("Non sei nell'HUD di partita.", "You are not on the in-game HUD."), priority=SpeechPriority.USER_ACTION)
            return
        self._speech.say(format_alerts_summary(hud), priority=SpeechPriority.USER_ACTION, interrupt=True)

    def read_empire_budget(self) -> None:
        """Read structured empire budget with upfront deficit flags (Alt+I)."""
        hud = self._resolve_hud_view()
        if hud is None:
            self._speech.say(tr("Non sei nell'HUD di partita.", "You are not on the in-game HUD."), priority=SpeechPriority.USER_ACTION)
            return
        msg = format_empire_budget_summary(hud)
        self._telemetry.record_command("read_empire_budget", view_id="maingui", detail=msg[:160])
        self._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)

    def _open_sidebar_panel(
        self,
        *,
        toggle_view_ids: tuple[str, ...],
        sidebar_path: str,
        fallback_y: int,
        label_it: str,
        cmd_name: str,
    ) -> None:
        """Open or toggle an in-game left-sidebar panel via hover-and-click."""
        _overlay_flow.open_sidebar_panel(
            self,
            toggle_view_ids=toggle_view_ids,
            sidebar_path=sidebar_path,
            fallback_y=fallback_y,
            label_it=label_it,
            cmd_name=cmd_name,
        )

    def open_market_view(self) -> None:
        """Open or toggle Stellaris Internal Market via left sidebar (Alt+M)."""
        self._open_sidebar_panel(
            toggle_view_ids=("market_view", "monthly_trade_view"),
            sidebar_path="maingui/sidebar/market_button",
            fallback_y=580,
            label_it=tr("Il Mercato Interno", "The Internal Market"),
            cmd_name="open_market_view",
        )

    def open_fleet_manager_view(self) -> None:
        """Open or toggle Stellaris Fleet Manager via left sidebar (Alt+V)."""
        self._open_sidebar_panel(
            toggle_view_ids=("fleet_manager_view",),
            sidebar_path="maingui/sidebar/fleet_manager_button",
            fallback_y=420,
            label_it=tr("Il Gestore Flotte", "The Fleet Manager"),
            cmd_name="open_fleet_manager_view",
        )

    def open_expansion_planner_view(self) -> None:
        """Open or toggle Stellaris Expansion Planner via left sidebar (Alt+P)."""
        self._open_sidebar_panel(
            toggle_view_ids=("expansion_planner_view",),
            sidebar_path="maingui/sidebar/expansion_planner_button",
            fallback_y=380,
            label_it=tr("Il Pianificatore Espansione", "The Expansion Planner"),
            cmd_name="open_expansion_planner_view",
        )

    def read_combat_status(self) -> None:
        """Read active combat window or read-only player fleet combat monitor (Alt+C)."""
        _hud_readout_flow.read_combat_status(self)

    def _close_empire_menu(self, *, announce: bool = True) -> bool:
        return _overlay_flow.close_empire_menu(self, announce=announce)

    def toggle_empire_menu(self) -> None:
        """Open or close the Empire & Diplomacy quick launcher overlay (Alt+U)."""
        _overlay_flow.toggle_empire_menu(self)

    def _close_system_bodies_overlay(self, *, announce: bool = True) -> bool:
        return _overlay_flow.close_system_bodies_overlay(self, announce=announce)

    def toggle_system_bodies_view(self) -> None:
        """Open or close live single celestial-body targeting view (Alt+B / NVDA+Alt+B)."""
        _overlay_flow.toggle_system_bodies_view(self)

    def open_government_view(self) -> None:
        """Open or toggle Government & Council via left sidebar (Alt+J)."""
        self._open_sidebar_panel(
            toggle_view_ids=("council_view", "government_view", "edicts_view", "factions_view"),
            sidebar_path="maingui/sidebar/government_button",
            fallback_y=140,
            label_it=tr("Governo e Consiglio", "Government and Council"),
            cmd_name="open_government_view",
        )

    def read_diplomacy_war_status(self) -> None:
        """Read active diplomacy/war window or read-only RAM contacted empires/wars (Alt+W)."""
        _hud_readout_flow.read_diplomacy_war_status(self)

    def _announce_unavailable(self) -> None:
        snap = self._last_snapshot
        if snap is not None and snap.status == ProviderStatus.SCHEMA_MISMATCH:
            msg = tr(
                "Versione di Stellaris non compatibile con lo schema attuale. Comandi nativi preservati.",
                "Stellaris version incompatible with current schema. Native controls preserved.",
            )
        elif snap is not None and snap.status == ProviderStatus.DETACHED:
            msg = tr("Processo Stellaris non agganciato.", "Stellaris process not attached.")
        elif snap is not None and snap.status == ProviderStatus.READ_ERROR:
            msg = tr(
                "Stellaris in caricamento o interfaccia non ancora pronta.",
                "Stellaris is loading or interface is not ready yet.",
            )
        else:
            msg = tr(
                "Nessun controllo disponibile nella schermata attuale.",
                "No controls available on the current screen.",
            )
        self._speech.beep(260.0, 40, volume=26)
        self._speech.say(msg, priority=SpeechPriority.USER_ACTION)

    def ensure_view_ready(self) -> bool:
        """Return True if a view is already ready; otherwise poll and announce state."""
        if self._nav.current_view is not None:
            return True
        self.poll_once()
        if self._nav.current_view is not None:
            return False
        self._announce_unavailable()
        return False

    def toggle_log_level(self) -> str | None:
        """Toggle centralized runtime logger between LIGHT and DEBUG levels."""
        new_level = self._telemetry.toggle_level()
        if new_level is None:
            self._speech.say(tr("Logger runtime non configurato in questa sessione.", "Runtime logger not configured in this session."), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return None
        label = tr("Debug completo", "Full debug") if new_level == "debug" else tr("Leggero standard", "Standard light")
        self._settings = self._settings.with_field("log_level", new_level)
        if self._on_setting_changed is not None:
            self._on_setting_changed("log_level", new_level)
        self._speech.say(tr(f"Log runtime: {label}.", f"Runtime log: {label}."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        self._telemetry.record_command("toggle_log_level", detail=new_level)
        return new_level

    def open_technology_view(self) -> None:
        """Open or toggle Stellaris Technology View (shortcut F4)."""
        _overlay_flow.open_technology_view(self)

    def open_gotobox(self) -> None:
        """Open or toggle Stellaris quick solar system search (gotobox, shortcut F)."""
        _overlay_flow.open_gotobox(self)

    def _find_fleet_view(self, snap: ProbeSnapshot | None) -> VirtualView | None:
        return _hud_readout_flow.find_fleet_view(snap)

    def read_fleet_orders(self) -> None:
        """Read current status and order queue of the selected fleet or ship."""
        _hud_readout_flow.read_fleet_orders(self)

    def issue_map_center_order(self) -> None:
        """Right-click viewport center to open the Orders menu or issue an order."""
        _hud_readout_flow.issue_map_center_order(self)

    def get_status_text(self) -> str:
        """Return a concise Italian diagnostic summary for NVDA+Shift+S."""
        return _hud_readout_flow.get_status_text(self)

    def _emit_post_action_feedback(
        self,
        kind: str,
        item_id: str,
        before_val: str,
        *,
        before_checked: bool | None = None,
    ) -> None:
        view = self._nav.current_view
        if view is None:
            return
        updated = self._nav.current_item()
        if item_id and (updated is None or updated.item_id != item_id):
            updated = next((i for i in view.items if i.item_id == item_id), None)
        if updated is None:
            return
        if kind == "spinner":
            if updated.value and updated.value != before_val:
                self._speech.say(f"{updated.label}: {updated.value}", priority=SpeechPriority.USER_ACTION)
            else:
                self._speech.say(f"{updated.label}: {updated.value or tr('invariato', 'unchanged')}", priority=SpeechPriority.USER_ACTION)
        elif kind == "activate" and updated.kind == VirtualItemKind.CHECKBOX:
            if updated.checked is None:
                state = tr("stato non disponibile", "state unavailable")
            else:
                state = tr("selezionata", "checked") if updated.checked else tr("non selezionata", "unchecked")
            if before_checked is not None and updated.checked is not None and updated.checked == before_checked:
                self._speech.say(
                    tr(f"{updated.label}, {state}, invariata.", f"{updated.label}, {state}, unchanged."),
                    priority=SpeechPriority.USER_ACTION,
                    interrupt=True,
                )
            else:
                self._speech.say(f"{updated.label}, {state}.", priority=SpeechPriority.USER_ACTION, interrupt=True)

    def on_async_action_done(self, ok: bool, reason: str) -> None:
        """Handle completion callback from an asynchronous C-06 Win32 action."""
        kind = self._pending_action_kind
        item_id = self._pending_item_id
        before_val = self._pending_before_val
        before_checked = self._pending_before_checked
        before_view_id = self._nav.current_view.view_id if self._nav.current_view is not None else ""
        self._pending_action_kind = ""
        self._pending_item_id = ""
        self._pending_before_val = ""
        self._pending_before_checked = None
        self._log(f"async_done kind={kind or 'unknown'} ok={ok} reason={reason}")
        if not ok:
            err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
            self._speech.say(tr(f"Azione non eseguita: {err_txt}.", f"Action failed: {err_txt}."), priority=SpeechPriority.USER_ACTION)
            return
        self.poll_once()
        after_view_id = self._nav.current_view.view_id if self._nav.current_view is not None else ""
        if after_view_id == before_view_id:
            if kind == "map_order" and after_view_id != "context_orders":
                fv = self._find_fleet_view(self._last_snapshot)
                if fv is not None:
                    self._speech.say(format_fleet_orders_summary(fv), priority=SpeechPriority.USER_ACTION)
                    return
            if kind == "activate":
                _interaction_flow.retry_checkbox_poll_if_needed(self, item_id, before_checked)
            if kind == "activate" and item_id.startswith("gotobox:row:") and _overlay_flow.handle_gotobox_row_async_done(self, item_id, before_val):
                return
            self._emit_post_action_feedback(kind, item_id, before_val, before_checked=before_checked)
        elif before_view_id == "context_orders" and kind != "go_back":
            fv = self._find_fleet_view(self._last_snapshot)
            if fv is not None:
                self._speech.say(format_fleet_orders_summary(fv), priority=SpeechPriority.USER_ACTION)

    def is_editing_text(self, *, allow_gotobox_nav: bool = False) -> bool:
        if self._last_console_open:
            return True
        if allow_gotobox_nav:
            view = self._nav.current_view
            if view is not None and view.view_id == "gotobox":
                return False
        item = self._nav.current_item()
        return bool(item is not None and item.kind == VirtualItemKind.EDITBOX and item.focused)

    def toggle_enabled(self) -> bool:
        self._enabled = not self._enabled
        msg = tr("StellarisAccess attivo.", "StellarisAccess enabled.") if self._enabled else tr("StellarisAccess sospeso.", "StellarisAccess suspended.")
        self._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)
        return self._enabled

    def navigate_next(self) -> None:
        item, wrapped = self._nav.move(1)
        if item is None:
            self._announce_unavailable()
            return
        if wrapped:
            self._speech.beep(520.0, 25, volume=24)
        self._telemetry.record_command(
            "navigate_next",
            view_id=self._nav.current_view.view_id if self._nav.current_view else "",
            item_id=item.item_id,
            item_label=item.label,
            debug_only=True,
        )
        self._announce_current_item(SpeechPriority.NAVIGATION)

    def navigate_prev(self) -> None:
        item, wrapped = self._nav.move(-1)
        if item is None:
            self._announce_unavailable()
            return
        if wrapped:
            self._speech.beep(420.0, 25, volume=24)
        self._telemetry.record_command(
            "navigate_prev",
            view_id=self._nav.current_view.view_id if self._nav.current_view else "",
            item_id=item.item_id,
            item_label=item.label,
            debug_only=True,
        )
        self._announce_current_item(SpeechPriority.NAVIGATION)

    def navigate_first(self) -> None:
        item = self._nav.move_to_edge(first=True)
        if item is None:
            self._announce_unavailable()
            return
        self._speech.beep(520.0, 25, volume=24)
        self._telemetry.record_command("navigate_first", item_id=item.item_id, item_label=item.label, debug_only=True)
        self._announce_current_item(SpeechPriority.NAVIGATION)

    def navigate_last(self) -> None:
        item = self._nav.move_to_edge(first=False)
        if item is None:
            self._announce_unavailable()
            return
        self._speech.beep(420.0, 25, volume=24)
        self._telemetry.record_command("navigate_last", item_id=item.item_id, item_label=item.label, debug_only=True)
        self._announce_current_item(SpeechPriority.NAVIGATION)

    def jump_to_item_index(self, index: int) -> None:
        item = self._nav.jump_to_index(index)
        view = self._nav.current_view
        if view is None or item is None:
            self._announce_unavailable()
            return
        self._telemetry.record_command("quick_nav_jump", view_id=view.view_id, item_id=item.item_id, item_label=item.label)
        self._speech.say(
            f"{item.section}. {item.describe(self._nav.current_index + 1, len(view.items), include_position=self._settings.announce_position)}" if item.section else item.describe(self._nav.current_index + 1, len(view.items), include_position=self._settings.announce_position),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        _shortcut_flow.schedule_current_item_hint(self)

    def read_where_am_i(self) -> None:
        view = self._nav.current_view
        if view is None:
            self._announce_unavailable()
            return
        item = self._nav.current_item()
        if item is None:
            self._speech.say(self._announce_view_header(view), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        sec_part = tr(f", sezione {item.section}", f", section {item.section}") if item.section else ""
        sc_part = tr(f", tasto rapido {item.shortcut}", f", shortcut {item.shortcut}") if item.shortcut else ""
        msg = f"{view.title}{sec_part}: {item.describe(self._nav.current_index + 1, len(view.items), include_position=self._settings.announce_position)}{sc_part}"
        self._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)

    def cycle_feed_verbosity(self) -> FeedVerbosity:
        self._feed_verbosity = self._feed_verbosity.next_profile()
        self._settings = self._settings.with_field("feed_verbosity", self._feed_verbosity.value)
        if self._on_setting_changed is not None:
            self._on_setting_changed("feed_verbosity", self._feed_verbosity.value)
        self._telemetry.record_command("cycle_feed_verbosity", detail=self._feed_verbosity.value)
        self._speech.say(tr(f"Profilo annunci automatici: {self._feed_verbosity.label}.", f"Automatic announcements profile: {self._feed_verbosity.label}."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return self._feed_verbosity

    def navigate_history(self, action: str) -> None:
        res = self._feed_history.navigate(action)
        if res is None:
            self._speech.say(tr("Cronologia annunci vuota.", "Announcement history is empty."), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        text, _pos, _total = res
        self._speech.say(text, priority=SpeechPriority.USER_ACTION, interrupt=True)

    def next_section(self) -> None:
        item = self._nav.jump_section(1)
        view = self._nav.current_view
        if view is None or item is None:
            self._announce_unavailable()
            return
        self._speech.say(f"{item.section}. {item.describe(self._nav.current_index + 1, len(view.items), include_position=self._settings.announce_position)}", priority=SpeechPriority.NAVIGATION)
        _shortcut_flow.schedule_current_item_hint(self)

    def prev_section(self) -> None:
        item = self._nav.jump_section(-1)
        view = self._nav.current_view
        if view is None or item is None:
            self._announce_unavailable()
            return
        self._speech.say(f"{item.section}. {item.describe(self._nav.current_index + 1, len(view.items), include_position=self._settings.announce_position)}", priority=SpeechPriority.NAVIGATION)
        _shortcut_flow.schedule_current_item_hint(self)

    def _adjust_adjustable(self, direction: int, *, steps: int = 1) -> None:
        _shortcut_flow.cancel_pending_hint(self)
        item = self._nav.current_item()
        if item is None:
            self._announce_unavailable()
            return
        pt = item.prev_point if direction < 0 else item.next_point
        allowed = item.prev_enabled if direction < 0 else item.next_enabled
        if not item.enabled or not allowed or pt is None:
            self._speech.beep(260.0, 40, volume=26)
            self._speech.say(tr("Limite raggiunto o opzione disabilitata.", "Limit reached or option disabled."), priority=SpeechPriority.USER_ACTION)
            return
        before_val = item.value
        clicks = max(1, min(15, int(steps)))
        if clicks > 1:
            try:
                ok, reason = self._executor.click_client(pt.x, pt.y, repeat=clicks)
            except TypeError:
                ok, reason = self._executor.click_client(pt.x, pt.y)
        else:
            ok, reason = self._executor.click_client(pt.x, pt.y)
        if not ok:
            err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
            self._speech.say(
                tr(f"Azione non eseguita: {err_txt}.", f"Action not performed: {err_txt}."),
                priority=SpeechPriority.USER_ACTION,
            )
            return
        if reason == "dispatched_async":
            self._pending_action_kind = "spinner"
            self._pending_item_id = item.item_id
            self._pending_before_val = before_val
            return
        self.poll_once()
        self._emit_post_action_feedback("spinner", item.item_id, before_val)

    def adjust_prev(self) -> None:
        if self._help_mode == "global": _overlay_flow.exit_help_category(self, from_left_arrow=True); return
        item = self._nav.current_item()
        if item is None:
            self._announce_unavailable()
            return
        if item.kind in (VirtualItemKind.SPIN_OPTION, VirtualItemKind.SLIDER):
            self._adjust_adjustable(-1, steps=1)
            return
        self.navigate_prev()

    def adjust_next(self) -> None:
        if self._help_mode == "global": _overlay_flow.enter_help_category(self, from_right_arrow=True); return
        item = self._nav.current_item()
        if item is None:
            self._announce_unavailable()
            return
        if item.kind in (VirtualItemKind.SPIN_OPTION, VirtualItemKind.SLIDER):
            self._adjust_adjustable(1, steps=1)
            return
        self.navigate_next()

    def adjust_coarse_prev(self) -> None:
        item = self._nav.current_item()
        if item is None:
            self._announce_unavailable()
            return
        if item.kind == VirtualItemKind.SLIDER:
            self._adjust_adjustable(-1, steps=5)
            return
        if item.kind == VirtualItemKind.SPIN_OPTION:
            self._adjust_adjustable(-1, steps=5)
            return
        moved, wrapped = self._nav.move(-5)
        if moved is not None:
            if wrapped:
                self._speech.beep(420.0, 25, volume=24)
            self._announce_current_item(SpeechPriority.NAVIGATION)

    def adjust_coarse_next(self) -> None:
        item = self._nav.current_item()
        if item is None:
            self._announce_unavailable()
            return
        if item.kind == VirtualItemKind.SLIDER:
            self._adjust_adjustable(1, steps=5)
            return
        if item.kind == VirtualItemKind.SPIN_OPTION:
            self._adjust_adjustable(1, steps=5)
            return
        moved, wrapped = self._nav.move(5)
        if moved is not None:
            if wrapped:
                self._speech.beep(520.0, 25, volume=24)
            self._announce_current_item(SpeechPriority.NAVIGATION)

    def activate_current(self) -> None:
        _shortcut_flow.cancel_pending_hint(self)
        if self._help_mode == "global": _overlay_flow.enter_help_category(self, from_right_arrow=False); return
        if self._help_mode: self.read_current(); return
        item = self._nav.current_item()
        if item is None:
            self._announce_unavailable()
            return
        if self._empire_menu_mode and item.item_id.startswith("empire:"):
            if item.item_id == "empire:close":
                self._close_empire_menu(announce=True)
                return
            key = item.item_id.rsplit(":", 1)[1]
            entry = next((e for e in get_empire_menu_entries() if e[0] == key), None)
            if entry is not None:
                _k, label, _desc, sb_path, fy = entry
                self._close_empire_menu(announce=False)
                self._open_sidebar_panel(
                    toggle_view_ids=(),
                    sidebar_path=sb_path,
                    fallback_y=fy,
                    label_it=label,
                    cmd_name=f"empire_open_{key}",
                )
            return
        if self._system_bodies_mode and item.item_id.startswith("sysbody:"):
            _overlay_flow.activate_system_bodies_item(self, item.item_id)
            return
        if self._atlas_mode and item.item_id.startswith("atlas:"):
            if not item.enabled:
                self._speech.beep(260.0, 40, volume=26)
                if item.item_id.startswith("atlas:hl:unknown:"):
                    self._speech.say(tr("Sistema sconosciuto nascosto dalla nebbia di guerra.", "Unknown system hidden by fog of war."), priority=SpeechPriority.USER_ACTION)
                else:
                    self._speech.say(tr(f"{item.label}, disabilitato.", f"{item.label}, disabled."), priority=SpeechPriority.USER_ACTION)
                return
            self._activate_atlas_item(item.item_id)
            return
        if not item.enabled:
            self._speech.beep(260.0, 40, volume=26)
            self._speech.say(tr(f"{item.label}, disabilitato.", f"{item.label}, disabled."), priority=SpeechPriority.USER_ACTION)
            return
        if item.kind in (VirtualItemKind.SPIN_OPTION, VirtualItemKind.SLIDER):
            self._adjust_adjustable(1, steps=1)
            return
        if item.item_id in _TAB_HOTKEYS:
            vk = _TAB_HOTKEYS[item.item_id]
            ok, reason = self._executor.send_key_vk(vk)
            self._telemetry.record_command(
                "activate_tab_hotkey",
                view_id=self._nav.current_view.view_id if self._nav.current_view else "",
                item_id=item.item_id,
                item_label=item.label,
                detail=f"vk=0x{vk:X} ok={ok} reason={reason}",
            )
            if not ok:
                err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
                self._speech.say(tr(f"Cambio scheda non riuscito: {err_txt}.", f"Tab switch failed: {err_txt}."), priority=SpeechPriority.USER_ACTION)
                return
            self._speech.beep(660.0, 20, volume=24)
            if reason != "dispatched_async":
                self.poll_once()
            return
        if item.target_point is None:
            if item.kind == VirtualItemKind.TEXT:
                self._announce_current_item(SpeechPriority.USER_ACTION)
                return
            self._log(f"activate skip no_target: item={item.item_id} label={item.label!r}")
            self._speech.say(tr(f"Coordinate non disponibili per {item.label}.", f"Coordinates unavailable for {item.label}."), priority=SpeechPriority.USER_ACTION)
            return
        if _interaction_flow.activate_offscreen_close_via_escape(self, item):
            return
        if item.clipped:
            scroll_fn = getattr(self._executor, "scroll_client", None)
            if item.scroll_container_point is not None and scroll_fn is not None:
                notches = -3 if item.scroll_direction > 0 else 3
                ok_s, reason_s = scroll_fn(item.scroll_container_point.x, item.scroll_container_point.y, notches)
                self._telemetry.record_command(
                    "auto_scroll_clipped",
                    view_id=self._nav.current_view.view_id if self._nav.current_view else "",
                    item_id=item.item_id,
                    detail=f"notches={notches} ok={ok_s} reason={reason_s}",
                )
                if ok_s:
                    if reason_s != "dispatched_async":
                        self.poll_once()
                    self._speech.say(tr("Voce fuori vista: elenco fatto scorrere. Premi di nuovo Invio per attivare.", "Item off screen: list scrolled. Press Enter again to activate."), priority=SpeechPriority.USER_ACTION, interrupt=True)
                    return
            self._speech.beep(260.0, 40, volume=26)
            self._speech.say(tr(f"{item.label} è fuori dall'area visibile dell'elenco. Scorri prima l'elenco.", f"{item.label} is outside the visible list area. Scroll the list first."), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        ok, reason = self._executor.click_client(item.target_point.x, item.target_point.y)
        self._telemetry.record_command(
            "activate",
            view_id=self._nav.current_view.view_id if self._nav.current_view else "",
            item_id=item.item_id,
            item_label=item.label,
            detail=f"kind={item.kind.value} pt=({item.target_point.x},{item.target_point.y}) ok={ok} reason={reason}",
        )
        if not ok:
            err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
            self._speech.say(tr(f"Attivazione rifiutata: {err_txt}.", f"Activation rejected: {err_txt}."), priority=SpeechPriority.USER_ACTION)
            return
        self._speech.beep(660.0, 20, volume=24)
        if reason == "dispatched_async":
            self._pending_action_kind = "activate"
            self._pending_item_id = item.item_id
            self._pending_before_val = item.value
            self._pending_before_checked = item.checked
            return
        prev_view_id = self._nav.current_view.view_id if self._nav.current_view else ""
        self.poll_once()
        if prev_view_id == "context_orders":
            fv = self._find_fleet_view(self._last_snapshot)
            if fv is not None:
                self._speech.say(format_fleet_orders_summary(fv), priority=SpeechPriority.USER_ACTION)
                return
        _interaction_flow.retry_checkbox_poll_if_needed(self, item.item_id, item.checked)
        self._emit_post_action_feedback("activate", item.item_id, item.value, before_checked=item.checked)

    def right_click_current(self) -> None:
        _shortcut_flow.cancel_pending_hint(self); _interaction_flow.right_click_current(self)

    def scroll_current_list(self, direction: int, *, notches: int = 4) -> None:
        _shortcut_flow.cancel_pending_hint(self); _interaction_flow.scroll_current_list(self, direction, notches=notches)

    def handle_backspace(self) -> bool:
        return (_shortcut_flow.cancel_pending_hint(self) or True) and _overlay_flow.handle_help_back(self) if self._help_mode else False

    def go_back(self) -> bool:
        _shortcut_flow.cancel_pending_hint(self)
        if self._help_mode:
            return _overlay_flow.handle_help_back(self)
        if self._empire_menu_mode:
            return self._close_empire_menu(announce=True)
        if self._system_bodies_mode:
            return self._close_system_bodies_overlay(announce=True)
        if self._atlas_mode:
            if self._atlas_mode == "system" and self._atlas_snapshot is not None:
                if self._atlas_parent_mode == "bookmarks":
                    self._show_atlas_bookmarks(self._atlas_snapshot, announce=True)
                else:
                    self._show_atlas_overview(self._atlas_snapshot, announce=True)
                return True
            return self._close_atlas_overlay(announce=True)
        view = self._nav.current_view
        if view is None or not view.escape_closes:
            return False
        if view.view_id == "outliner":
            self._outliner_mode = False
            restored = (
                build_virtual_view(self._last_snapshot, prefer_outliner=False)
                if self._last_snapshot is not None and self._last_snapshot.status == ProviderStatus.READY
                else None
            )
            if restored is not None:
                self._nav.apply_view(restored)
                self._speech.say(tr(f"Chiuso Outliner. {self._announce_view_header(restored)}", f"Outliner closed. {self._announce_view_header(restored)}"), priority=SpeechPriority.WINDOW_CHANGE, interrupt=True)
            else:
                self._speech.say(tr("Chiuso Outliner.", "Outliner closed."), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return True
        if view.view_id == "context_orders":
            vp = self._last_snapshot.viewport if self._last_snapshot is not None else None
            vp_w = int(vp.viewport_width or vp.logical_width) if vp is not None else 1280
            vp_h = int(vp.viewport_height or vp.logical_height) if vp is not None else 720
            if vp_w <= 0:
                vp_w = 1280
            if vp_h <= 0:
                vp_h = 720
            cx = max(72, min(vp_w - 32, int(round(vp_w * 0.22))))
            cy = max(64, min(vp_h - 36, int(round(vp_h * 0.90))))
            if any(
                it.target_point is not None
                and abs(it.target_point.x - cx) < 80
                and abs(it.target_point.y - cy) < 80
                for it in view.items
            ):
                cx = max(72, min(vp_w - 32, int(round(vp_w * 0.72))))
            ok, reason = self._executor.click_client(cx, cy)
            self._telemetry.record_command(
                "go_back",
                view_id="context_orders",
                detail=f"dismiss_pt=({cx},{cy}) ok={ok} reason={reason}",
            )
            if not ok:
                err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
                self._speech.say(tr(f"Impossibile chiudere Menu Ordini: {err_txt}.", f"Cannot close Orders Menu: {err_txt}."), priority=SpeechPriority.USER_ACTION)
                return True
            if reason == "dispatched_async":
                self._pending_action_kind = "go_back"
                self._pending_item_id = ""
                self._pending_before_val = ""
                return True
            self.poll_once()
            return True
        _smart_close_map: dict[str, tuple[str, ...]] = {
            "starbase_view": ("starbase:side:close", "starbase:action:close"),
            "fleet_view": ("fleet:btn:close",),
            "fleet_manager_view": ("fm:side:close", "fm:action:close"),
            "expansion_planner_view": ("exp:action:close",),
            "colonize_planet_view": ("col:action:close",),
            "combat_view": ("combat:action:close",),
            "combat_stats_view": ("combat_stats:action:close",),
            "council_view": ("gov:side:close", "gov:action:close"),
            "government_view": ("gov:action:close",),
            "edicts_view": ("gov:action:close",),
            "factions_view": ("gov:action:close",),
            "situation_log": ("gov:action:close",),
            "empire_view": ("gov:action:close",),
            "leaders_view": ("lt:action:close",),
            "leader_pool_view": ("lt:action:close",),
            "assign_trait_view": ("lt:action:close",),
            "select_leader_view": ("lt:action:close",),
            "assign_leader_view": ("lt:action:close",),
            "traditions_view": ("lt:action:close",),
            "ascension_perks_view": ("lt:action:close",),
            "species_view": ("lt:action:close",),
            "galaxy_view": ("dip:action:close",),
            "diplomacy_view": ("dip:action:close",),
            "first_contact_view": ("dip:action:close",),
            "espionage_operation_view": ("dip:action:close",),
            "agreement_negotiation_view": ("dip:action:close",),
            "federation_view": ("fw:action:close",),
            "galactic_community_view": ("fw:action:close",),
            "waroverview": ("fw:action:close",),
            "war_goals_view": ("fw:action:close",),
            "claims_view": ("fw:action:close",),
            "empire_creation": ("ec:action:back",),
            "popup_dialog": ("popup:decline",),
            "savegame_view": ("savegame_view:action:close", "generic:action:close"),
            "ship_designer_view": ("ship_designer_view:action:close",),
            "ship_designer_creatures": ("ship_designer_creatures:action:close",),
            "gotobox": ("gotobox:close",),
            "discoveries_view": ("discoveries:action:close",),
        }
        if self._last_console_open:
            return False
        if self.is_editing_text():
            if view.view_id == "gotobox":
                self._last_exit_edit_key = None
            else:
                cur_item = self._nav.current_item()
                edit_key = (view.view_id, cur_item.item_id if cur_item is not None else "")
                if self._last_exit_edit_key == edit_key:
                    self._last_exit_edit_key = None
                else:
                    self._last_exit_edit_key = edit_key
                    vp = self._last_snapshot.viewport if self._last_snapshot is not None else None
                    vp_w = int(vp.viewport_width) if vp is not None and vp.viewport_width > 0 else 1280
                    vp_h = int(vp.viewport_height) if vp is not None and vp.viewport_height > 0 else 720
                    bx, by = max(8, min(vp_w - 8, 8)), max(8, min(vp_h - 8, vp_h - 8))
                    self._executor.click_client(bx, by)
                    self._speech.say(tr("Fine modifica testo.", "Exited text editing."), priority=SpeechPriority.USER_ACTION, interrupt=True)
                    self._telemetry.record_command("exit_editbox", view_id=view.view_id)
                    return True
        else:
            self._last_exit_edit_key = None
        def _click_close(target_item, err_prefix: str) -> bool:
            if _interaction_flow.is_point_outside_viewport(self, target_item.target_point):
                sb_res = _interaction_flow.try_close_offscreen_planet_sidebar(self, target_item)
                ok, reason = sb_res if sb_res is not None else self._executor.send_escape()
            else:
                ok, reason = self._executor.click_client(target_item.target_point.x, target_item.target_point.y)
            self._telemetry.record_command("go_back", view_id=view.view_id, item_id=target_item.item_id, detail=f"ok={ok} reason={reason}")
            if not ok:
                err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
                self._speech.say(f"{err_prefix}: {err_txt}.", priority=SpeechPriority.USER_ACTION)
                return True
            if reason == "dispatched_async":
                self._pending_action_kind, self._pending_item_id, self._pending_before_val = "go_back", target_item.item_id, ""
                return True
            self.poll_once()
            return True
        if view.view_id in _smart_close_map:
            for target_id in _smart_close_map[view.view_id]:
                cbtn = next((i for i in view.items if i.item_id == target_id and i.enabled and i.target_point is not None), None)
                if cbtn is not None:
                    return _click_close(cbtn, tr(f"Impossibile chiudere {view.title}", f"Cannot close {view.title}"))
        gen_close = next(
            (i for i in view.items if (i.item_id == "generic:action:close" or i.item_id.endswith((":action:close", ":side:close"))) and i.enabled and i.target_point is not None),
            None,
        )
        if gen_close is not None and view.view_id not in ("monthly_trade_view", "market_view", "planet_view", "technology_view", "start_screen"):
            return _click_close(gen_close, tr(f"Impossibile chiudere {view.title}", f"Cannot close {view.title}"))
        _special_close = {
            "monthly_trade_view": (("monthly_trade:cancel",), tr("Impossibile annullare scambio mensile", "Cannot cancel monthly trade")),
            "market_view": (("market:close",), tr("Impossibile chiudere il mercato", "Cannot close the market")),
            "planet_view": (("planet:sidebar:close", "planet:action:close"), tr("Impossibile chiudere la schermata pianeta", "Cannot close planet view")),
            "technology_view": (("tech:select:close", "tech:researched:close", "tech:action:close"), tr("Impossibile chiudere il pannello tecnologia", "Cannot close technology panel")),
            "start_screen": (("start_screen:close",), tr("Impossibile chiudere schermata iniziale", "Cannot close start screen")),
        }
        if view.view_id in _special_close:
            ids, err_lbl = _special_close[view.view_id]
            for tid in ids:
                cbtn = next((i for i in view.items if i.item_id == tid and i.enabled and i.target_point is not None), None)
                if cbtn is not None:
                    return _click_close(cbtn, err_lbl)
        before_id = view.view_id
        # Prefer explicit action:backbutton first, then Riprendi/Resume, then safe Back/Cancel (never Apply/Save/Resign).
        back_item = next(
            (
                i
                for i in view.items
                if i.kind == VirtualItemKind.BUTTON
                and i.enabled
                and i.target_point is not None
                and i.item_id == "action:backbutton"
            ),
            None,
        )
        if back_item is None:
            back_item = next(
                (
                    i
                    for i in view.items
                    if i.kind == VirtualItemKind.BUTTON
                    and i.enabled
                    and i.target_point is not None
                    and any(k in i.label.lower() for k in ("riprendi", "resume"))
                ),
                None,
            )
        if back_item is None:
            back_keywords = ("torna al menu", "indietro", "annulla", "back", "cancel")
            back_item = next(
                (
                    i
                    for i in view.items
                    if i.kind == VirtualItemKind.BUTTON
                    and i.enabled
                    and i.target_point is not None
                    and i.item_id not in ("action:applybutton", "pause:resign")
                    and (
                        i.label.strip().lower() in ("chiudi", "close")
                        or any(k in i.label.lower() for k in back_keywords)
                    )
                ),
                None,
            )
        if back_item is not None and back_item.target_point is not None:
            ok, reason = self._executor.send_escape() if _interaction_flow.is_point_outside_viewport(self, back_item.target_point) else self._executor.click_client(back_item.target_point.x, back_item.target_point.y)
            self._log(
                f"go_back click view={before_id} item={back_item.item_id} "
                f"pt=({back_item.target_point.x},{back_item.target_point.y}) ok={ok} reason={reason}"
            )
            if not ok:
                err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
                self._speech.say(
                    tr(f"Impossibile tornare indietro: {err_txt}.", f"Cannot go back: {err_txt}."),
                    priority=SpeechPriority.USER_ACTION,
                )
                return True
            if reason == "dispatched_async":
                self._pending_action_kind = "go_back"
                self._pending_item_id = back_item.item_id
                self._pending_before_val = ""
                return True
            self.poll_once()
            return True
        ok, reason = self._executor.send_escape()
        self._log(f"go_back escape view={before_id} ok={ok} reason={reason}")
        if not ok:
            err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
            self._speech.say(
                tr(f"Impossibile inviare Escape: {err_txt}.", f"Cannot send Escape: {err_txt}."),
                priority=SpeechPriority.USER_ACTION,
            )
            return True
        if reason == "dispatched_async":
            self._pending_action_kind = "go_back"
            self._pending_item_id = ""
            self._pending_before_val = ""
            return True
        self.poll_once()
        return True

    def read_current(self) -> None:
        self._announce_current_item(SpeechPriority.USER_ACTION)

    def _safe_park_cursor(
        self,
        *,
        force: bool = False,
        avoid_pt: tuple[int, int] | None = None,
    ) -> bool:
        park_fn = getattr(self._executor, "park_cursor", None)
        if not callable(park_fn):
            return False
        try:
            res = park_fn(force=force, avoid_pt=avoid_pt)
            if isinstance(res, tuple):
                return bool(res[0])
            return bool(res)
        except Exception:
            return False

    def park_cursor(self) -> bool:
        """Manually move mouse cursor off controls/edge-scroll bands and dismiss tooltips."""
        _shortcut_flow.cancel_pending_hint(self)
        ok = self._safe_park_cursor(force=True)
        self._telemetry.record_command(
            "park_cursor",
            view_id=self._nav.current_view.view_id if self._nav.current_view else "",
            detail=f"ok={ok}",
        )
        if ok:
            self._speech.beep(660.0, 20, volume=24)
            self._speech.say(tr("Cursore spostato fuori area.", "Cursor parked off controls."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        else:
            self._speech.beep(260.0, 40, volume=26)
            self._speech.say(tr("Spostamento cursore non disponibile.", "Cursor parking unavailable."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return ok

    def park_cursor_if_on_edge(self) -> bool:
        """Silently park cursor if it sits inside the client edge-scroll band."""
        if not self._settings.auto_park_enabled:
            return False
        fn = getattr(self._executor, "park_if_on_edge", None)
        if not callable(fn):
            return False
        try:
            res = fn()
            ok = bool(res[0]) if isinstance(res, tuple) else bool(res)
            if ok:
                self._log("park_cursor_if_on_edge: parked")
            return ok
        except Exception:
            return False

    def read_current_tooltip(self) -> None:
        """Read native Stellaris tooltip via Smart Hover (NVDA+D / Alt+Shift+D / Numpad *)."""
        _shortcut_flow.cancel_pending_hint(self)
        tt_reader = getattr(self._provider, "read_active_tooltip", None)
        if tt_reader is None:
            self._speech.say(tr("Lettura tooltip non disponibile in questa sessione.", "Tooltip reading unavailable in this session."), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        item = self._nav.current_item()
        avoid = (item.target_point.x, item.target_point.y) if (item is not None and item.target_point is not None) else None

        def _speak_tooltip() -> None:
            try:
                text = (tt_reader() or "").strip()
            except Exception:
                text = ""
            if self._settings.auto_park_enabled:
                self._safe_park_cursor(force=True, avoid_pt=avoid)
            if text:
                self._feed_history.record("tooltip", text, self._clock())
                self._telemetry.record_command("read_tooltip", item_id=item.item_id if item else "", detail=f"len={len(text)}")
                self._speech.say(text, priority=SpeechPriority.USER_ACTION, interrupt=True)
            else:
                self._speech.say(tr("Nessun tooltip disponibile per questo controllo.", "No tooltip available for this control."), priority=SpeechPriority.USER_ACTION, interrupt=True)

        if item is None or item.target_point is None:
            _speak_tooltip()
            return
        if item.clipped:
            scroll_fn = getattr(self._executor, "scroll_client", None)
            if item.scroll_container_point is not None and scroll_fn is not None:
                notches = -3 if item.scroll_direction > 0 else 3
                ok_s, reason_s = scroll_fn(item.scroll_container_point.x, item.scroll_container_point.y, notches)
                if ok_s:
                    if reason_s != "dispatched_async":
                        self.poll_once()
                    self._speech.say(tr("Controllo fuori vista: elenco fatto scorrere. Ripeti il comando per leggere il suggerimento.", "Control off screen: list scrolled. Repeat the command to read the tooltip."), priority=SpeechPriority.USER_ACTION, interrupt=True)
                    return
            self._speech.beep(260.0, 40, volume=26)
            self._speech.say(tr("Controllo fuori dall'area visibile dell'elenco. Scorri prima l'elenco.", "Control is outside the visible list area. Scroll the list first."), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        hover_fn = getattr(self._executor, "hover_client", None)
        if hover_fn is None:
            _speak_tooltip()
            return
        ok, reason = hover_fn(
            item.target_point.x,
            item.target_point.y,
            wait_s=self._settings.tooltip_wait_ms / 1000.0,
            on_ready=lambda h_ok, _r: _speak_tooltip() if h_ok else self._speech.say(tr("Impossibile leggere il tooltip: finestra Stellaris non in primo piano.", "Cannot read tooltip: Stellaris window is not in the foreground."), priority=SpeechPriority.USER_ACTION, interrupt=True),
        )
        if not ok:
            err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
            self._speech.say(tr(f"Impossibile leggere il suggerimento: {err_txt}.", f"Cannot read tooltip: {err_txt}."), priority=SpeechPriority.USER_ACTION, interrupt=True)

    def read_summary(self) -> None:
        _hud_readout_flow.read_summary(self)

    def silence(self) -> None:
        self._speech.silence()

    def read_help(self) -> None:
        self._speech.say(format_global_help_text(), priority=SpeechPriority.USER_ACTION, interrupt=True)

    def save_diagnostic_snapshot(self, output_dir: Path) -> Path | None:
        return _hud_readout_flow.save_diagnostic_snapshot(self, output_dir)
    def activate_direct_slot(self, slot: int) -> None: _shortcut_flow.activate_direct_slot(self, slot)
    def switch_window_tab(self, *, delta: int | None = None, tab_number: int | None = None) -> None: _shortcut_flow.switch_window_tab(self, delta=delta, tab_number=tab_number)
    def activate_primary_confirm(self) -> None: _shortcut_flow.activate_primary_confirm(self)
    def trigger_in_window_search(self, open_quick_nav_cb: Callable[[], None] | None = None) -> None: _shortcut_flow.trigger_in_window_search(self, open_quick_nav_cb)
    def cycle_sibling_entity(self, direction: int) -> None: _shortcut_flow.cycle_sibling_entity(self, direction)
    def cancel_pending_hint(self) -> None: _shortcut_flow.cancel_pending_hint(self)
    def trigger_quicksave(self) -> None: _quicksave_flow.trigger_quicksave(self)
