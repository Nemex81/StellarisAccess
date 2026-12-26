"""Core accessibility controller coordinating reads, navigation, actions, and speech."""

from __future__ import annotations

import json
from pathlib import Path
import time
from typing import Callable, Protocol

from .announcement_feed import AnnouncementHistory, FeedDiffTracker, FeedVerbosity
from .galaxy_atlas import (
    DiplomacyStatusSnapshot,
    FleetStatusSnapshot,
    GalaxySnapshot,
    GalaxyStatus,
    build_bookmarks_view,
    build_galaxy_atlas_view,
    build_system_detail_view,
    format_atlas_summary,
    format_diplomacy_war_status,
    format_fleet_combat_status,
)
from .help_catalog import (
    build_context_help_view,
    build_global_help_view,
    format_global_help_text,
)
from .models import ProbeSnapshot, ProviderStatus
from .navigation import NavigationState
from .speech_pipeline import SpeechPipeline
from .speech_priority import SpeechPriority
from .telemetry import TelemetryLogger, TelemetryRecorder
from .version import ADDON_VERSION
from .views.builder import build_virtual_view
from .views.combat_view import format_combat_summary
from .views.empire_creation_view import format_empire_creation_summary
from .views.game_setup_view import format_game_setup_summary
from .views.diplomacy_view import format_diplomacy_summary
from .views.event_view import format_event_announcement, format_event_full_text
from .views.expansion_planner_view import (
    format_colonize_summary,
    format_expansion_planner_summary,
)
from .views.federation_war_view import format_federation_war_summary
from .views.fleet_manager_view import format_fleet_manager_summary
from .views.fleet_view import build_fleet_view, format_fleet_orders_summary
from .views.government_view import (
    EMPIRE_MENU_ENTRIES,
    build_empire_launcher_view,
    format_government_summary,
)
from .views.ingame_hud_view import (
    build_ingame_hud_view,
    format_alerts_summary,
    format_empire_budget_summary,
    format_resources_summary,
    format_time_summary,
)
from .views.leaders_traditions_view import format_leaders_traditions_summary
from .views.discoveries_view import format_discoveries_summary
from .views.market_view import format_market_summary, format_monthly_trade_summary
from .views.models import VirtualItemKind, VirtualView
from .views.outliner_view import build_outliner_view
from .views.planet_view import format_planet_summary
from .views.popup_dialog_view import format_popup_dialog_summary
from .views.starbase_view import format_starbase_summary
from .views.technology_view import format_technology_summary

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
    ) -> None:
        self._provider = provider
        self._executor = executor
        self._speech = speech
        self._clock = clock
        self._on_log = on_log
        self._telemetry = TelemetryRecorder(logger=logger)
        self._galaxy_provider = galaxy_provider
        self._bookmark_store = bookmark_store
        self._nav = NavigationState()
        self._enabled = True
        self._last_snapshot: ProbeSnapshot | None = None
        self._last_error_key: str = ""
        self._last_poll_ms: float = 0.0
        self._pending_action_kind: str = ""
        self._pending_item_id: str = ""
        self._pending_before_val: str = ""
        self._last_hud_speed: str = ""
        self._last_hud_msg_ids: set[str] = set()
        self._feed_verbosity: FeedVerbosity = FeedVerbosity.STANDARD
        self._feed_history: AnnouncementHistory = AnnouncementHistory(max_entries=100)
        self._feed_tracker: FeedDiffTracker = FeedDiffTracker()
        self._outliner_mode: bool = False
        self._help_mode: str = ""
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
            return f"{header}. Nessun controllo disponibile."
        desc = item.describe(self._nav.current_index + 1, len(view.items))
        return f"{header}. {desc}"

    def _announce_current_item(self, priority: SpeechPriority = SpeechPriority.NAVIGATION) -> bool:
        view = self._nav.current_view
        item = self._nav.current_item()
        if view is None or item is None:
            return self._speech.say(
                "Nessun controllo attivo disponibile.",
                priority=priority,
                dedup_key="no_item",
            )
        return self._speech.say(
            item.describe(self._nav.current_index + 1, len(view.items)),
            priority=priority,
        )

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
            err_key = f"{snap.status.value}:{snap.reason}"
            if err_key != self._last_error_key:
                self._last_error_key = err_key
                self._outliner_mode = False
                self._help_mode = ""
                self._help_return_view = None
                self._reset_atlas_state()
                self._nav.clear()
                if snap.status == ProviderStatus.SCHEMA_MISMATCH:
                    self._speech.say(
                        "Versione di Stellaris non compatibile con lo schema attuale. Comandi nativi preservati.",
                        priority=SpeechPriority.CRITICAL,
                        dedup_key=err_key,
                    )
                elif snap.status == ProviderStatus.READ_ERROR:
                    self._speech.say(
                        "Lettura memoria Stellaris non disponibile. Comandi nativi preservati.",
                        priority=SpeechPriority.STATUS,
                        dedup_key=err_key,
                    )
                self._log(f"Provider non pronto: {err_key}")
            return snap

        if self._last_error_key:
            self._log(f"Provider pronto: active={snap.active_window_name or 'none'}")
        self._last_error_key = ""
        active = snap.active_window()
        if active is not None and active.name in ("frontendgui", "settings_view", "game_setup", "loadgame_view"):
            self._outliner_mode = False
            self._reset_atlas_state()
            self._empire_menu_mode = False
            self._empire_menu_return_view = None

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
        if view is None:
            self._nav.clear()
            return snap

        view_changed, _item_changed = self._nav.apply_view(view)
        if view_changed:
            self._safe_park_cursor(force=False)
            if view.view_id == "maingui":
                self._last_hud_speed = self._extract_speed_label(view)
                self._last_hud_msg_ids = {
                    i.item_id for i in view.items if i.item_id.startswith("hud:msg:")
                }
                self._feed_tracker.seed(view)
            if view.view_id == "event_window":
                self._telemetry.record_event("event_window", f"opened title={view.subtitle!r}")
                ev_msg = format_event_announcement(view)
                self._feed_history.record("event", ev_msg, self._clock())
                self._speech.say(
                    ev_msg,
                    priority=SpeechPriority.CRITICAL,
                    interrupt=True,
                    dedup_key=f"view:event:{view.subtitle}",
                )
            else:
                self._speech.say(
                    self._announce_view_header(view),
                    priority=SpeechPriority.WINDOW_CHANGE,
                    interrupt=True,
                    dedup_key=f"view:{view.view_id}:{view.subtitle}",
                )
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
                    alert_msg = f"Nuovo avviso: {new_alerts[0].label}."
                    self._feed_history.record("alert", alert_msg, self._clock())
                    if self._feed_verbosity.allows("alert"):
                        self._speech.say(
                            alert_msg,
                            priority=SpeechPriority.STATUS,
                            interrupt=False,
                            dedup_key=f"hud_alert:{new_alerts[0].item_id}:{new_alerts[0].label}",
                        )
                if new_msgs:
                    msg_txt = f"Nuova notifica: {new_msgs[0].label}."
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
        fleet_fn = getattr(self._galaxy_provider, "read_player_fleets_status", None)
        if fleet_fn is None:
            return
        try:
            fsnap: FleetStatusSnapshot = fleet_fn()
        except Exception:
            return
        if fsnap.status != GalaxyStatus.READY:
            return
        now_ids = {f.fleet_id for f in fsnap.in_combat_fleets}
        new_combats = [f for f in fsnap.in_combat_fleets if f.fleet_id not in self._active_combat_fleet_ids]
        self._active_combat_fleet_ids = now_ids
        if new_combats:
            f = new_combats[0]
            loc = f" nel sistema {f.system_name}" if f.system_name else ""
            msg = f"Allarme combattimento: {f.name} in battaglia{loc}."
            self._telemetry.record_event("combat_alert", msg)
            self._feed_history.record("combat", msg, self._clock())
            if self._feed_verbosity.allows("combat"):
                self._speech.say(
                    msg,
                    priority=SpeechPriority.CRITICAL,
                    interrupt=False,
                    dedup_key=f"combat:{f.fleet_id}:{f.system_id}",
                )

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
        if not self._help_mode:
            return False
        self._help_mode = ""
        fallback = self._help_return_view
        self._help_return_view = None
        restored: VirtualView | None = None
        if self._last_snapshot is not None and self._last_snapshot.status == ProviderStatus.READY:
            restored = build_virtual_view(self._last_snapshot, prefer_outliner=self._outliner_mode)
        if restored is None:
            restored = fallback
        if restored is not None:
            self._nav.apply_view(restored)
            if announce:
                self._speech.say(
                    f"Aiuto chiuso. {self._announce_view_header(restored)}",
                    priority=SpeechPriority.USER_ACTION,
                    interrupt=True,
                )
        elif announce:
            self._speech.say("Aiuto chiuso.", priority=SpeechPriority.USER_ACTION, interrupt=True)
        return True

    def _open_help_overlay(self, mode: str) -> None:
        if self._help_mode == mode:
            self._close_help_overlay(announce=True)
            return
        if not self._help_mode:
            self._help_return_view = self._nav.current_view
        context_target = self._help_return_view if self._help_return_view is not None else self._nav.current_view
        help_view = build_global_help_view() if mode == "global" else build_context_help_view(context_target)
        self._help_mode = mode
        self._nav.apply_view(help_view)
        self._speech.say(
            self._announce_view_header(help_view),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )

    def toggle_global_help(self) -> None:
        """Toggle the categorized General Help overlay."""
        self._open_help_overlay("global")

    def toggle_context_help(self) -> None:
        """Toggle the dynamic Contextual Help overlay for the active screen."""
        self._open_help_overlay("context")

    def toggle_outliner_mode(self) -> None:
        """Switch between main in-game HUD and virtualized Outliner view."""
        if self._help_mode:
            self._close_help_overlay(announce=False)
        snap = self._last_snapshot
        if snap is None or snap.status != ProviderStatus.READY:
            snap = self.poll_once()
        if snap is None or snap.status != ProviderStatus.READY:
            self._announce_unavailable()
            return
        has_ingame = any(w.name in ("maingui", "outliner") or w.source in ("maingui", "outliner") for w in snap.windows)
        if not has_ingame:
            self._speech.say("L'Outliner è disponibile solo in partita.", priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if self._outliner_mode and self._nav.current_view is not None and self._nav.current_view.view_id == "outliner":
            self._outliner_mode = False
            hud_view = build_virtual_view(snap, prefer_outliner=False)
            if hud_view is not None:
                self._nav.apply_view(hud_view)
                self._speech.say(
                    self._announce_view_header(hud_view),
                    priority=SpeechPriority.WINDOW_CHANGE,
                    interrupt=True,
                )
            else:
                self._speech.say("Ritorno all'HUD di partita.", priority=SpeechPriority.USER_ACTION, interrupt=True)
            return

        ol_view = build_outliner_view(snap)
        has_categories = any(i.item_id.startswith("outliner:cat:") for i in ol_view.items)
        if has_categories:
            self._outliner_mode = True
            self._nav.apply_view(ol_view)
            self._speech.say(
                self._announce_view_header(ol_view),
                priority=SpeechPriority.WINDOW_CHANGE,
                interrupt=True,
            )
            return

        # Outliner collapsed/closed in-game: trigger open via toggle button or VK_O.
        open_btn = next((i for i in ol_view.items if i.item_id == "outliner:action:open" and i.target_point), None)
        self._outliner_mode = True
        if open_btn is not None and open_btn.target_point is not None:
            ok, reason = self._executor.click_client(open_btn.target_point.x, open_btn.target_point.y)
        else:
            ok, reason = self._executor.send_key_vk(VK_O)
        if not ok:
            self._outliner_mode = False
            self._speech.say(
                "Outliner non visibile. Premi O in partita per aprirlo.",
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
            return
        self._speech.say("Apertura Outliner.", priority=SpeechPriority.USER_ACTION, interrupt=True)
        if reason != "dispatched_async":
            self.poll_once()

    @staticmethod
    def _extract_speed_label(view: VirtualView) -> str:
        if "," in view.subtitle:
            return view.subtitle.split(",", 1)[1].strip()
        return view.subtitle.strip()

    def _reset_atlas_state(self) -> None:
        self._atlas_mode = ""
        self._atlas_parent_mode = "overview"
        self._atlas_system_id = None
        self._atlas_return_view = None

    def _load_bookmarks(self, snap: GalaxySnapshot | None) -> dict[int, tuple[int, str]]:
        if self._bookmark_store is None or snap is None or not snap.campaign_key:
            return {}
        try:
            return self._bookmark_store.load_campaign(snap.campaign_key)
        except Exception:
            return {}

    def _refresh_galaxy_snapshot(self, *, force: bool = True) -> GalaxySnapshot | None:
        if self._galaxy_provider is None:
            self._speech.say(
                "Atlante Galattico non disponibile in questa sessione.",
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
            return None
        if not force and self._atlas_snapshot is not None and self._atlas_snapshot.status == GalaxyStatus.READY:
            return self._atlas_snapshot
        snap = self._galaxy_provider.read_galaxy_snapshot()
        if snap.status == GalaxyStatus.READY:
            self._atlas_snapshot = snap
            if self._atlas_origin_id is None or self._atlas_origin_id not in snap.system_map():
                self._atlas_origin_id = snap.capital_system_id
            self._telemetry.record_event(
                "atlas",
                f"snapshot ready known={len(snap.systems)} total={snap.total_galaxy_systems} ms={snap.elapsed_ms:.1f}",
            )
            return snap
        msgs = {
            GalaxyStatus.NOT_IN_GAME: "L'Atlante Galattico è disponibile solo in partita.",
            GalaxyStatus.SCHEMA_MISMATCH: "Versione di Stellaris non compatibile con l'Atlante Galattico.",
            GalaxyStatus.DETACHED: "Processo Stellaris non agganciato.",
        }
        msg = msgs.get(snap.status, f"Lettura galassia non riuscita: {snap.reason or snap.status.value}.")
        self._telemetry.record_event("atlas", f"snapshot failed status={snap.status.value} reason={snap.reason}")
        self._speech.beep(260.0, 40, volume=26)
        self._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)
        return None

    def _close_atlas_overlay(self, *, announce: bool = True) -> bool:
        if not self._atlas_mode:
            return False
        fallback = self._atlas_return_view
        self._reset_atlas_state()
        restored: VirtualView | None = None
        if self._last_snapshot is not None and self._last_snapshot.status == ProviderStatus.READY:
            restored = build_virtual_view(self._last_snapshot, prefer_outliner=self._outliner_mode)
        if restored is None:
            restored = fallback
        if restored is not None:
            self._nav.apply_view(restored)
            if announce:
                self._speech.say(
                    f"Atlante chiuso. {self._announce_view_header(restored)}",
                    priority=SpeechPriority.WINDOW_CHANGE,
                    interrupt=True,
                )
        elif announce:
            self._speech.say("Atlante chiuso.", priority=SpeechPriority.USER_ACTION, interrupt=True)
        return True

    def _show_atlas_overview(self, snap: GalaxySnapshot, *, announce: bool = True) -> None:
        bm = self._load_bookmarks(snap)
        view = build_galaxy_atlas_view(snap, origin_system_id=self._atlas_origin_id, bookmarks=bm)
        self._atlas_mode = "overview"
        self._atlas_parent_mode = "overview"
        self._atlas_system_id = None
        self._nav.apply_view(view)
        if announce:
            self._speech.say(
                self._announce_view_header(view),
                priority=SpeechPriority.WINDOW_CHANGE,
                interrupt=True,
            )

    def _show_atlas_system(
        self,
        snap: GalaxySnapshot,
        system_id: int,
        *,
        parent_mode: str | None = None,
        announce: bool = True,
    ) -> bool:
        bm = self._load_bookmarks(snap)
        view = build_system_detail_view(
            snap, system_id, origin_system_id=self._atlas_origin_id, bookmarks=bm
        )
        if view is None:
            self._speech.beep(260.0, 40, volume=26)
            self._speech.say(
                "Sistema non disponibile o nascosto dalla nebbia di guerra.",
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
            return False
        if parent_mode is not None:
            self._atlas_parent_mode = parent_mode
        elif self._atlas_mode in ("overview", "bookmarks"):
            self._atlas_parent_mode = self._atlas_mode
        self._atlas_mode = "system"
        self._atlas_system_id = system_id
        self._nav.apply_view(view)
        if announce:
            self._speech.say(
                self._announce_view_header(view),
                priority=SpeechPriority.WINDOW_CHANGE,
                interrupt=True,
            )
        return True

    def _show_atlas_bookmarks(self, snap: GalaxySnapshot, *, announce: bool = True) -> None:
        bm = self._load_bookmarks(snap)
        view = build_bookmarks_view(snap, bm, origin_system_id=self._atlas_origin_id)
        self._atlas_mode = "bookmarks"
        self._atlas_parent_mode = "bookmarks"
        self._atlas_system_id = None
        self._nav.apply_view(view)
        if announce:
            self._speech.say(
                self._announce_view_header(view),
                priority=SpeechPriority.WINDOW_CHANGE,
                interrupt=True,
            )

    def toggle_galaxy_atlas(self) -> None:
        """Open or close the dynamic fog-of-war-safe Galaxy Atlas (Alt+G)."""
        if self._help_mode:
            self._close_help_overlay(announce=False)
        if self._atlas_mode in ("overview", "system"):
            self._close_atlas_overlay(announce=True)
            return
        if not self._atlas_mode:
            self._atlas_return_view = self._nav.current_view
        snap = self._refresh_galaxy_snapshot(force=True)
        if snap is None:
            self._reset_atlas_state()
            return
        self._telemetry.record_command("toggle_galaxy_atlas", detail=f"known={len(snap.systems)}")
        self._show_atlas_overview(snap, announce=True)

    def toggle_bookmarks_view(self) -> None:
        """Open or close persistent campaign Bookmarks (Alt+Shift+B)."""
        if self._help_mode:
            self._close_help_overlay(announce=False)
        if self._atlas_mode == "bookmarks":
            self._close_atlas_overlay(announce=True)
            return
        if not self._atlas_mode:
            self._atlas_return_view = self._nav.current_view
        snap = self._refresh_galaxy_snapshot(force=self._atlas_snapshot is None)
        if snap is None:
            self._reset_atlas_state()
            return
        self._telemetry.record_command("toggle_bookmarks_view", detail=f"known={len(snap.systems)}")
        self._show_atlas_bookmarks(snap, announce=True)

    def handle_bookmark_slot(self, slot: int, *, save: bool) -> None:
        """Save or jump to a persistent bookmark slot (1..9)."""
        if not (1 <= int(slot) <= 9):
            return
        slot_num = int(slot)
        if self._help_mode:
            self._close_help_overlay(announce=False)
        if self._bookmark_store is None:
            self._speech.say("Archivio segnalibri non disponibile.", priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if save:
            snap = self._atlas_snapshot
            if snap is None or snap.status != GalaxyStatus.READY:
                snap = self._refresh_galaxy_snapshot(force=True)
            if snap is None:
                return
            target_sid: int | None = None
            if self._atlas_mode == "system" and self._atlas_system_id is not None:
                target_sid = self._atlas_system_id
            elif self._atlas_mode == "overview":
                cur = self._nav.current_item()
                if cur is not None and cur.item_id.startswith("atlas:sys:"):
                    try:
                        target_sid = int(cur.item_id.rsplit(":", 1)[1])
                    except ValueError:
                        target_sid = None
            if target_sid is None:
                self._speech.say(
                    f"Apri l'Atlante con Alt G e seleziona un sistema per salvarlo nello slot {slot_num}.",
                    priority=SpeechPriority.USER_ACTION,
                    interrupt=True,
                )
                return
            node = snap.system_map().get(target_sid)
            if node is None:
                self._speech.say(
                    "Sistema non conosciuto: impossibile salvare nei segnalibri.",
                    priority=SpeechPriority.USER_ACTION,
                    interrupt=True,
                )
                return
            ok = self._bookmark_store.set_slot(snap.campaign_key, slot_num, node.system_id, node.name)
            self._telemetry.record_command("bookmark_save", detail=f"slot={slot_num} sys={node.system_id} ok={ok}")
            if ok:
                self._speech.beep(720.0, 25, volume=24)
                self._speech.say(
                    f"Segnalibro {slot_num} salvato su {node.name}.",
                    priority=SpeechPriority.USER_ACTION,
                    interrupt=True,
                )
                if self._atlas_mode == "system":
                    self._show_atlas_system(snap, node.system_id, announce=False)
                elif self._atlas_mode == "overview":
                    self._show_atlas_overview(snap, announce=False)
            else:
                self._speech.say(
                    f"Impossibile salvare il segnalibro {slot_num}.",
                    priority=SpeechPriority.USER_ACTION,
                    interrupt=True,
                )
            return

        # Jump to saved bookmark slot
        if not self._atlas_mode:
            self._atlas_return_view = self._nav.current_view
        snap = self._refresh_galaxy_snapshot(force=self._atlas_snapshot is None)
        if snap is None:
            return
        bm = self._load_bookmarks(snap)
        entry = bm.get(slot_num)
        if entry is None:
            self._speech.beep(260.0, 40, volume=26)
            self._speech.say(f"Slot segnalibro {slot_num} vuoto.", priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        sid, _saved_name = entry
        if sid not in snap.system_map():
            snap = self._refresh_galaxy_snapshot(force=True)
            if snap is None:
                return
        self._telemetry.record_command("bookmark_jump", detail=f"slot={slot_num} sys={sid}")
        if not self._show_atlas_system(snap, sid, parent_mode="bookmarks", announce=True):
            self._reset_atlas_state()

    def _activate_atlas_item(self, item_id: str) -> None:
        snap = self._atlas_snapshot
        if snap is None or snap.status != GalaxyStatus.READY:
            snap = self._refresh_galaxy_snapshot(force=True)
        if snap is None:
            return
        if item_id == "atlas:action:close":
            self._close_atlas_overlay(announce=True)
            return
        if item_id == "atlas:action:back" or item_id == "atlas:action:open_atlas":
            self._show_atlas_overview(snap, announce=True)
            return
        if item_id == "atlas:action:refresh":
            fresh = self._refresh_galaxy_snapshot(force=True)
            if fresh is not None:
                self._show_atlas_overview(fresh, announce=True)
            return
        if item_id == "atlas:action:reset_origin":
            self._atlas_origin_id = snap.capital_system_id
            self._show_atlas_overview(snap, announce=True)
            return
        if item_id.startswith("atlas:sys:"):
            try:
                sid = int(item_id.rsplit(":", 1)[1])
            except ValueError:
                return
            self._show_atlas_system(snap, sid, parent_mode="overview", announce=True)
            return
        if item_id.startswith("atlas:hl:unknown:"):
            self._speech.beep(260.0, 40, volume=26)
            self._speech.say(
                "Sistema sconosciuto nascosto dalla nebbia di guerra.",
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
            return
        if item_id.startswith("atlas:hl:"):
            try:
                sid = int(item_id.rsplit(":", 1)[1])
            except ValueError:
                return
            self._show_atlas_system(snap, sid, announce=True)
            return
        if item_id.startswith("atlas:bm:open:"):
            parts = item_id.split(":")
            if len(parts) == 5:
                try:
                    sid = int(parts[4])
                except ValueError:
                    return
                self._show_atlas_system(snap, sid, parent_mode=self._atlas_mode or "bookmarks", announce=True)
            return
        if item_id.startswith("atlas:bm:remove:"):
            parts = item_id.split(":")
            if len(parts) == 5 and self._bookmark_store is not None:
                try:
                    slot = int(parts[3])
                except ValueError:
                    return
                self._bookmark_store.remove_slot(snap.campaign_key, slot)
                self._speech.beep(480.0, 25, volume=24)
                self._show_atlas_bookmarks(snap, announce=False)
                self._speech.say(f"Segnalibro {slot} rimosso.", priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if item_id.startswith("atlas:action:set_origin:"):
            try:
                sid = int(item_id.rsplit(":", 1)[1])
            except ValueError:
                return
            node = snap.system_map().get(sid)
            if node is not None:
                self._atlas_origin_id = sid
                self._show_atlas_system(snap, sid, announce=False)
                self._speech.say(
                    f"Origine salti impostata su {node.name}.",
                    priority=SpeechPriority.USER_ACTION,
                    interrupt=True,
                )
            return
        if item_id.startswith("atlas:action:toggle_bm:"):
            if self._bookmark_store is None:
                self._speech.say("Archivio segnalibri non disponibile.", priority=SpeechPriority.USER_ACTION, interrupt=True)
                return
            try:
                sid = int(item_id.rsplit(":", 1)[1])
            except ValueError:
                return
            node = snap.system_map().get(sid)
            if node is None:
                return
            added, slot = self._bookmark_store.toggle_system(snap.campaign_key, sid, node.name)
            self._show_atlas_system(snap, sid, announce=False)
            if added and slot is not None:
                self._speech.beep(720.0, 25, volume=24)
                self._speech.say(f"{node.name} salvato nello slot segnalibro {slot}.", priority=SpeechPriority.USER_ACTION, interrupt=True)
            elif not added and slot is not None:
                self._speech.beep(480.0, 25, volume=24)
                self._speech.say(f"Segnalibro {slot} rimosso da {node.name}.", priority=SpeechPriority.USER_ACTION, interrupt=True)
            else:
                self._speech.say("Tutti i 9 slot segnalibro sono occupati.", priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if item_id.startswith("atlas:action:center:"):
            try:
                sid = int(item_id.rsplit(":", 1)[1])
            except ValueError:
                return
            node = snap.system_map().get(sid)
            if node is None:
                return
            self._close_atlas_overlay(announce=False)
            gotobox_fn = getattr(self._executor, "open_gotobox_and_type", None)
            if gotobox_fn is not None:
                ok, reason = gotobox_fn(node.name)
            else:
                ok, reason = self._executor.send_key_vk(VK_F)
            self._telemetry.record_command("atlas_center_system", detail=f"sys={sid} name={node.name!r} ok={ok} reason={reason}")
            if ok:
                self._speech.say(
                    f"Ricerca rapida aperta per {node.name}.",
                    priority=SpeechPriority.USER_ACTION,
                    interrupt=True,
                )
            else:
                self._speech.say(
                    f"Impossibile aprire ricerca rapida per {node.name}: {reason}.",
                    priority=SpeechPriority.USER_ACTION,
                    interrupt=True,
                )
            return
        self.read_current()

    def should_passthrough_space(self) -> bool:
        """Let Space natively pause/unpause Stellaris when on the main HUD or Outliner."""
        if self._help_mode or self._atlas_mode or self._empire_menu_mode:
            return False
        view = self._nav.current_view
        return bool(view is not None and view.view_id in ("maingui", "outliner"))

    def read_hud_time(self) -> None:
        hud = self._resolve_hud_view()
        if hud is None:
            self._speech.say("Non sei nell'HUD di partita.", priority=SpeechPriority.USER_ACTION)
            return
        self._speech.say(format_time_summary(hud), priority=SpeechPriority.USER_ACTION, interrupt=True)

    def read_hud_resources(self) -> None:
        hud = self._resolve_hud_view()
        if hud is None:
            self._speech.say("Non sei nell'HUD di partita.", priority=SpeechPriority.USER_ACTION)
            return
        self._speech.say(format_resources_summary(hud), priority=SpeechPriority.USER_ACTION, interrupt=True)

    def read_hud_alerts(self) -> None:
        hud = self._resolve_hud_view()
        if hud is None:
            self._speech.say("Non sei nell'HUD di partita.", priority=SpeechPriority.USER_ACTION)
            return
        self._speech.say(format_alerts_summary(hud), priority=SpeechPriority.USER_ACTION, interrupt=True)

    def read_empire_budget(self) -> None:
        """Read structured empire budget with upfront deficit flags (Alt+I)."""
        hud = self._resolve_hud_view()
        if hud is None:
            self._speech.say("Non sei nell'HUD di partita.", priority=SpeechPriority.USER_ACTION)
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
        if self._help_mode:
            self._close_help_overlay(announce=False)
        snap = self._last_snapshot
        if snap is None or snap.status != ProviderStatus.READY:
            snap = self.poll_once()
        if snap is None or snap.status != ProviderStatus.READY:
            self._announce_unavailable()
            return
        cur = self._nav.current_view
        if cur is not None and cur.view_id in toggle_view_ids:
            self.go_back()
            return
        in_game_wins = (
            "maingui", "outliner", "planet_view", "fleet_view", "starbase_view",
            "technology_view", "market_view", "monthly_trade_view",
            "fleet_manager_view", "expansion_planner_view", "colonize_planet_view",
            "combat_view", "combat_stats_view",
            "council_view", "government_view", "edicts_view", "factions_view", "situation_log", "empire_view",
            "leaders_view", "leader_pool_view", "traditions_view", "ascension_perks_view", "species_view",
            "galaxy_view", "diplomacy_view", "first_contact_view", "espionage_operation_view", "agreement_negotiation_view",
            "federation_view", "galactic_community_view", "waroverview", "war_goals_view", "claims_view",
        )
        in_game = any(w.name in in_game_wins or w.source in in_game_wins for w in snap.windows)
        if not in_game:
            self._speech.say(
                f"{label_it} è disponibile solo in partita.",
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
            return
        mg_win = next((w for w in snap.windows if w.name == "maingui" or w.source == "maingui"), None)
        sb_btn = next(
            (w for w in mg_win.widgets if w.container_path == sidebar_path),
            None,
        ) if mg_win is not None else None
        if sb_btn is not None and sb_btn.rect is not None and sb_btn.rect.client_center is not None:
            bx, by = int(sb_btn.rect.client_center.x), int(sb_btn.rect.client_center.y)
        else:
            bx, by = -96, fallback_y
        if bx >= 0:
            ok, reason = self._executor.click_client(bx, by)
        else:
            hover_fn = getattr(self._executor, "hover_and_click_client", None)
            target_x = bx + 220 if bx + 220 > 10 else 124
            if hover_fn is not None:
                ok, reason = hover_fn(10, 200, target_x, by)
            else:
                ok, reason = self._executor.click_client(target_x, by)
        self._telemetry.record_command(
            cmd_name,
            view_id=cur.view_id if cur else "",
            detail=f"btn=({bx},{by}) ok={ok} reason={reason}",
        )
        if not ok:
            self._speech.say(
                f"Impossibile aprire {label_it}: {reason}.",
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
            return
        if reason != "dispatched_async":
            self.poll_once()

    def open_market_view(self) -> None:
        """Open or toggle Stellaris Internal Market via left sidebar (Alt+M)."""
        self._open_sidebar_panel(
            toggle_view_ids=("market_view", "monthly_trade_view"),
            sidebar_path="maingui/sidebar/market_button",
            fallback_y=580,
            label_it="Il Mercato Interno",
            cmd_name="open_market_view",
        )

    def open_fleet_manager_view(self) -> None:
        """Open or toggle Stellaris Fleet Manager via left sidebar (Alt+V)."""
        self._open_sidebar_panel(
            toggle_view_ids=("fleet_manager_view",),
            sidebar_path="maingui/sidebar/fleet_manager_button",
            fallback_y=420,
            label_it="Il Gestore Flotte",
            cmd_name="open_fleet_manager_view",
        )

    def open_expansion_planner_view(self) -> None:
        """Open or toggle Stellaris Expansion Planner via left sidebar (Alt+P)."""
        self._open_sidebar_panel(
            toggle_view_ids=("expansion_planner_view",),
            sidebar_path="maingui/sidebar/expansion_planner_button",
            fallback_y=380,
            label_it="Il Pianificatore Espansione",
            cmd_name="open_expansion_planner_view",
        )

    def read_combat_status(self) -> None:
        """Read active combat window or read-only player fleet combat monitor (Alt+C)."""
        cur = self._nav.current_view
        if cur is not None and cur.view_id in ("combat_view", "combat_stats_view"):
            msg = format_combat_summary(cur)
            self._telemetry.record_command("read_combat_status", view_id=cur.view_id, detail=msg[:160])
            self._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        fleet_fn = getattr(self._galaxy_provider, "read_player_fleets_status", None)
        if fleet_fn is None:
            self._speech.say(
                "Monitor combattimenti non disponibile in questa sessione.",
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
            return
        fsnap: FleetStatusSnapshot = fleet_fn()
        msg = format_fleet_combat_status(fsnap)
        self._telemetry.record_command("read_combat_status", view_id="fleet_pool", detail=msg[:160])
        self._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)

    def _close_empire_menu(self, *, announce: bool = True) -> bool:
        if not self._empire_menu_mode:
            return False
        self._empire_menu_mode = False
        fallback = self._empire_menu_return_view
        self._empire_menu_return_view = None
        restored: VirtualView | None = None
        if self._last_snapshot is not None and self._last_snapshot.status == ProviderStatus.READY:
            restored = build_virtual_view(self._last_snapshot, prefer_outliner=self._outliner_mode)
        if restored is None:
            restored = fallback
        if restored is not None:
            self._nav.apply_view(restored)
            if announce:
                self._speech.say(
                    f"Menu Impero chiuso. {self._announce_view_header(restored)}",
                    priority=SpeechPriority.WINDOW_CHANGE,
                    interrupt=True,
                )
        elif announce:
            self._speech.say("Menu Impero chiuso.", priority=SpeechPriority.USER_ACTION, interrupt=True)
        return True

    def toggle_empire_menu(self) -> None:
        """Open or close the Empire & Diplomacy quick launcher overlay (Alt+U)."""
        if self._help_mode:
            self._close_help_overlay(announce=False)
        if self._atlas_mode:
            self._close_atlas_overlay(announce=False)
        if self._empire_menu_mode:
            self._close_empire_menu(announce=True)
            return
        self._empire_menu_return_view = self._nav.current_view
        view = build_empire_launcher_view()
        self._empire_menu_mode = True
        self._nav.apply_view(view)
        self._telemetry.record_command("toggle_empire_menu", detail="open")
        self._speech.say(
            self._announce_view_header(view),
            priority=SpeechPriority.WINDOW_CHANGE,
            interrupt=True,
        )

    def open_government_view(self) -> None:
        """Open or toggle Government & Council via left sidebar (Alt+J)."""
        self._open_sidebar_panel(
            toggle_view_ids=("council_view", "government_view", "edicts_view", "factions_view"),
            sidebar_path="maingui/sidebar/government_button",
            fallback_y=140,
            label_it="Governo e Consiglio",
            cmd_name="open_government_view",
        )

    def read_diplomacy_war_status(self) -> None:
        """Read active diplomacy/war window or read-only RAM contacted empires/wars (Alt+W)."""
        cur = self._nav.current_view
        if cur is not None and cur.view_id in (
            "galaxy_view", "diplomacy_view", "first_contact_view",
            "espionage_operation_view", "agreement_negotiation_view",
        ):
            msg = format_diplomacy_summary(cur)
            self._telemetry.record_command("read_diplomacy_war_status", view_id=cur.view_id, detail=msg[:160])
            self._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if cur is not None and cur.view_id in (
            "federation_view", "galactic_community_view", "waroverview", "war_goals_view", "claims_view",
        ):
            msg = format_federation_war_summary(cur)
            self._telemetry.record_command("read_diplomacy_war_status", view_id=cur.view_id, detail=msg[:160])
            self._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        dip_fn = getattr(self._galaxy_provider, "read_diplomacy_status", None)
        if dip_fn is None:
            self._speech.say(
                "Stato diplomazia e guerre non disponibile in questa sessione.",
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
            return
        dsnap: DiplomacyStatusSnapshot = dip_fn()
        msg = format_diplomacy_war_status(dsnap)
        self._telemetry.record_command("read_diplomacy_war_status", view_id="relations_ram", detail=msg[:160])
        self._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)

    def _announce_unavailable(self) -> None:
        snap = self._last_snapshot
        if snap is not None and snap.status == ProviderStatus.SCHEMA_MISMATCH:
            msg = "Versione di Stellaris non compatibile con lo schema attuale. Comandi nativi preservati."
        elif snap is not None and snap.status == ProviderStatus.DETACHED:
            msg = "Processo Stellaris non agganciato."
        elif snap is not None and snap.status == ProviderStatus.READ_ERROR:
            msg = "Stellaris in caricamento o interfaccia non ancora pronta."
        else:
            msg = "Nessun controllo disponibile nella schermata attuale."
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
            self._speech.say(
                "Logger runtime non configurato in questa sessione.",
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
            return None
        label = "Debug completo" if new_level == "debug" else "Leggero standard"
        self._speech.say(
            f"Log runtime: {label}.",
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        self._telemetry.record_command("toggle_log_level", detail=new_level)
        return new_level

    def open_technology_view(self) -> None:
        """Open or toggle Stellaris Technology View (shortcut F4)."""
        if self._help_mode:
            self._close_help_overlay(announce=False)
        snap = self._last_snapshot
        if snap is None or snap.status != ProviderStatus.READY:
            snap = self.poll_once()
        if snap is None or snap.status != ProviderStatus.READY:
            self._announce_unavailable()
            return
        in_game = any(
            w.name in ("maingui", "outliner", "technology_view", "fleet_view", "planet_view")
            or w.source in ("maingui", "outliner", "technology_view", "fleet_view", "planet_view")
            for w in snap.windows
        )
        if not in_game:
            self._speech.say(
                "La finestra Ricerca Scientifica è disponibile solo in partita.",
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
            return
        ok, reason = self._executor.send_key_vk(VK_F4)
        self._telemetry.record_command(
            "open_technology_view",
            view_id=self._nav.current_view.view_id if self._nav.current_view else "",
            detail=f"ok={ok} reason={reason}",
        )
        if not ok:
            self._speech.say(
                f"Impossibile aprire la Ricerca Scientifica: {reason}.",
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
            return
        if reason != "dispatched_async":
            self.poll_once()

    def open_gotobox(self) -> None:
        """Open or toggle Stellaris quick solar system search (gotobox, shortcut F)."""
        if self._help_mode:
            self._close_help_overlay(announce=False)
        snap = self._last_snapshot
        if snap is None or snap.status != ProviderStatus.READY:
            snap = self.poll_once()
        if snap is None or snap.status != ProviderStatus.READY:
            self._announce_unavailable()
            return
        in_game = any(
            w.name in ("maingui", "outliner", "fleet_view", "gotobox")
            or w.source in ("maingui", "outliner", "fleet_view", "gotobox")
            for w in snap.windows
        )
        if not in_game:
            self._speech.say(
                "La ricerca rapida sistemi è disponibile solo in partita.",
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
            return
        ok, reason = self._executor.send_key_vk(VK_F)
        self._telemetry.record_command(
            "open_gotobox",
            view_id=self._nav.current_view.view_id if self._nav.current_view else "",
            detail=f"ok={ok} reason={reason}",
        )
        if not ok:
            self._speech.say(
                f"Impossibile aprire la ricerca rapida: {reason}.",
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
            return
        if reason != "dispatched_async":
            self.poll_once()

    def _find_fleet_view(self, snap: ProbeSnapshot | None) -> VirtualView | None:
        if snap is None or snap.status != ProviderStatus.READY:
            return None
        fv_win = next(
            (w for w in snap.windows if (w.name == "fleet_view" or w.source == "fleet_view") and w.visible),
            None,
        )
        if fv_win is None:
            return None
        return build_fleet_view(snap, fv_win)

    def read_fleet_orders(self) -> None:
        """Read current status and order queue of the selected fleet or ship."""
        snap = self._last_snapshot
        if snap is None or snap.status != ProviderStatus.READY:
            snap = self.poll_once()
        fv = self._find_fleet_view(snap)
        if fv is None:
            self._speech.say(
                "Nessuna flotta o nave selezionata.",
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
            return
        msg = format_fleet_orders_summary(fv)
        self._telemetry.record_command("read_fleet_orders", view_id="fleet_view", detail=msg)
        self._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)

    def issue_map_center_order(self) -> None:
        """Right-click viewport center to open the Orders menu or issue an order."""
        if self._help_mode:
            self._close_help_overlay(announce=False)
        snap = self._last_snapshot
        if snap is None or snap.status != ProviderStatus.READY:
            snap = self.poll_once()
        if snap is None or snap.status != ProviderStatus.READY or snap.viewport is None:
            self._announce_unavailable()
            return
        in_game = any(
            w.name in ("maingui", "outliner", "fleet_view")
            or w.source in ("maingui", "outliner", "fleet_view")
            for w in snap.windows
        )
        if not in_game:
            self._speech.say(
                "Gli ordini su mappa sono disponibili solo in partita.",
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
            return
        vp_w = int(snap.viewport.viewport_width)
        vp_h = int(snap.viewport.viewport_height)
        if vp_w <= 0 or vp_h <= 0:
            self._announce_unavailable()
            return
        rc_fn = getattr(self._executor, "right_click_client", None)
        if rc_fn is None:
            self._speech.say(
                "Clic destro non supportato da questo esecutore.",
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
            return
        cx, cy = vp_w // 2, vp_h // 2
        ok, reason = rc_fn(cx, cy)
        self._telemetry.record_command(
            "map_center_order",
            view_id=self._nav.current_view.view_id if self._nav.current_view else "",
            detail=f"pt=({cx},{cy}) ok={ok} reason={reason}",
        )
        if not ok:
            self._speech.say(
                f"Ordine non inviato: {reason}.",
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
            return
        if reason == "dispatched_async":
            self._pending_action_kind = "map_order"
            self._pending_item_id = ""
            self._pending_before_val = ""
            return
        self.poll_once()
        if self._nav.current_view is not None and self._nav.current_view.view_id != "context_orders":
            fv = self._find_fleet_view(self._last_snapshot)
            if fv is not None:
                self._speech.say(format_fleet_orders_summary(fv), priority=SpeechPriority.USER_ACTION)

    def get_status_text(self) -> str:
        """Return a concise Italian diagnostic summary for NVDA+Shift+S."""
        state = "attivo" if self._enabled else "sospeso"
        log_lbl = "debug" if self._telemetry.is_debug() else ("leggero" if self._telemetry.logger is not None else "disattivo")
        snap = self._last_snapshot
        if snap is None:
            return f"StellarisAccess {ADDON_VERSION}, {state}, log {log_lbl}. Nessuna lettura ancora eseguita."
        status_txt = f"{snap.status.value} ({snap.reason})" if snap.reason else snap.status.value
        view = self._nav.current_view
        if view is not None:
            return (
                f"StellarisAccess {ADDON_VERSION}, {state}, PID {snap.process_id}, log {log_lbl}, "
                f"annunci {self._feed_verbosity.label_it}. "
                f"Lettore: {status_txt}. Finestra: {view.title}, {len(view.items)} voci."
            )
        return (
            f"StellarisAccess {ADDON_VERSION}, {state}, PID {snap.process_id}, log {log_lbl}, "
            f"annunci {self._feed_verbosity.label_it}. "
            f"Lettore: {status_txt}. Nessuna vista attiva."
        )

    def _emit_post_action_feedback(self, kind: str, item_id: str, before_val: str) -> None:
        view = self._nav.current_view
        if view is None:
            return
        updated = self._nav.current_item()
        if updated is None or (item_id and updated.item_id != item_id):
            return
        if kind == "spinner":
            if updated.value and updated.value != before_val:
                self._speech.say(f"{updated.label}: {updated.value}", priority=SpeechPriority.USER_ACTION)
            else:
                self._speech.say(f"{updated.label}: {updated.value or 'invariato'}", priority=SpeechPriority.USER_ACTION)
        elif kind == "activate" and updated.kind == VirtualItemKind.CHECKBOX:
            state = "selezionata" if updated.checked else "non selezionata"
            self._speech.say(f"{updated.label}, {state}.", priority=SpeechPriority.USER_ACTION)

    def on_async_action_done(self, ok: bool, reason: str) -> None:
        """Handle completion callback from an asynchronous C-06 Win32 action."""
        kind = self._pending_action_kind
        item_id = self._pending_item_id
        before_val = self._pending_before_val
        before_view_id = self._nav.current_view.view_id if self._nav.current_view is not None else ""
        self._pending_action_kind = ""
        self._pending_item_id = ""
        self._pending_before_val = ""
        self._log(f"async_done kind={kind or 'unknown'} ok={ok} reason={reason}")
        if not ok:
            self._speech.say(f"Azione non eseguita: {reason}.", priority=SpeechPriority.USER_ACTION)
            return
        self.poll_once()
        after_view_id = self._nav.current_view.view_id if self._nav.current_view is not None else ""
        if after_view_id == before_view_id:
            if kind == "map_order" and after_view_id != "context_orders":
                fv = self._find_fleet_view(self._last_snapshot)
                if fv is not None:
                    self._speech.say(format_fleet_orders_summary(fv), priority=SpeechPriority.USER_ACTION)
                    return
            self._emit_post_action_feedback(kind, item_id, before_val)
        elif before_view_id == "context_orders":
            fv = self._find_fleet_view(self._last_snapshot)
            if fv is not None:
                self._speech.say(format_fleet_orders_summary(fv), priority=SpeechPriority.USER_ACTION)

    def is_editing_text(self) -> bool:
        item = self._nav.current_item()
        return bool(item is not None and item.kind == VirtualItemKind.EDITBOX and item.focused)

    def toggle_enabled(self) -> bool:
        self._enabled = not self._enabled
        msg = "StellarisAccess attivo." if self._enabled else "StellarisAccess sospeso."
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
            f"{item.section}. {item.describe(self._nav.current_index + 1, len(view.items))}" if item.section else item.describe(self._nav.current_index + 1, len(view.items)),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )

    def read_where_am_i(self) -> None:
        view = self._nav.current_view
        if view is None:
            self._announce_unavailable()
            return
        item = self._nav.current_item()
        if item is None:
            self._speech.say(self._announce_view_header(view), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        sec_part = f", sezione {item.section}" if item.section else ""
        msg = f"{view.title}{sec_part}: {item.describe(self._nav.current_index + 1, len(view.items))}"
        self._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)

    def cycle_feed_verbosity(self) -> FeedVerbosity:
        self._feed_verbosity = self._feed_verbosity.next_profile()
        self._telemetry.record_command("cycle_feed_verbosity", detail=self._feed_verbosity.value)
        self._speech.say(
            f"Profilo annunci automatici: {self._feed_verbosity.label_it}.",
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return self._feed_verbosity

    def navigate_history(self, action: str) -> None:
        res = self._feed_history.navigate(action)
        if res is None:
            self._speech.say("Cronologia annunci vuota.", priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        text, _pos, _total = res
        self._speech.say(text, priority=SpeechPriority.USER_ACTION, interrupt=True)

    def next_section(self) -> None:
        item = self._nav.jump_section(1)
        view = self._nav.current_view
        if view is None or item is None:
            self._announce_unavailable()
            return
        self._speech.say(
            f"{item.section}. {item.describe(self._nav.current_index + 1, len(view.items))}",
            priority=SpeechPriority.NAVIGATION,
        )

    def prev_section(self) -> None:
        item = self._nav.jump_section(-1)
        view = self._nav.current_view
        if view is None or item is None:
            self._announce_unavailable()
            return
        self._speech.say(
            f"{item.section}. {item.describe(self._nav.current_index + 1, len(view.items))}",
            priority=SpeechPriority.NAVIGATION,
        )

    def _adjust_adjustable(self, direction: int, *, steps: int = 1) -> None:
        item = self._nav.current_item()
        if item is None:
            self._announce_unavailable()
            return
        pt = item.prev_point if direction < 0 else item.next_point
        allowed = item.prev_enabled if direction < 0 else item.next_enabled
        if not item.enabled or not allowed or pt is None:
            self._speech.beep(260.0, 40, volume=26)
            self._speech.say(
                "Limite raggiunto o opzione disabilitata.",
                priority=SpeechPriority.USER_ACTION,
            )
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
            self._speech.say(
                f"Azione non eseguita: {reason}.",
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
        item = self._nav.current_item()
        if item is None:
            self._announce_unavailable()
            return
        if item.kind in (VirtualItemKind.SPIN_OPTION, VirtualItemKind.SLIDER):
            self._adjust_adjustable(-1, steps=1)
            return
        self.navigate_prev()

    def adjust_next(self) -> None:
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
            self._adjust_adjustable(-1, steps=1)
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
            self._adjust_adjustable(1, steps=1)
            return
        moved, wrapped = self._nav.move(5)
        if moved is not None:
            if wrapped:
                self._speech.beep(520.0, 25, volume=24)
            self._announce_current_item(SpeechPriority.NAVIGATION)

    def activate_current(self) -> None:
        if self._help_mode:
            self.read_current()
            return
        item = self._nav.current_item()
        if item is None:
            self._announce_unavailable()
            return
        if self._empire_menu_mode and item.item_id.startswith("empire:"):
            if item.item_id == "empire:close":
                self._close_empire_menu(announce=True)
                return
            key = item.item_id.rsplit(":", 1)[1]
            entry = next((e for e in EMPIRE_MENU_ENTRIES if e[0] == key), None)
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
        if self._atlas_mode and item.item_id.startswith("atlas:"):
            if not item.enabled:
                self._speech.beep(260.0, 40, volume=26)
                if item.item_id.startswith("atlas:hl:unknown:"):
                    self._speech.say(
                        "Sistema sconosciuto nascosto dalla nebbia di guerra.",
                        priority=SpeechPriority.USER_ACTION,
                    )
                else:
                    self._speech.say(
                        f"{item.label}, disabilitato.",
                        priority=SpeechPriority.USER_ACTION,
                    )
                return
            self._activate_atlas_item(item.item_id)
            return
        if not item.enabled:
            self._speech.beep(260.0, 40, volume=26)
            self._speech.say(
                f"{item.label}, disabilitato.",
                priority=SpeechPriority.USER_ACTION,
            )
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
                self._speech.say(
                    f"Cambio scheda non riuscito: {reason}.",
                    priority=SpeechPriority.USER_ACTION,
                )
                return
            self._speech.beep(660.0, 20, volume=24)
            if reason != "dispatched_async":
                self.poll_once()
            return
        if item.target_point is None:
            self._log(f"activate skip no_target: item={item.item_id} label={item.label!r}")
            self._speech.say(
                f"Coordinate non disponibili per {item.label}.",
                priority=SpeechPriority.USER_ACTION,
            )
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
                    self._speech.say(
                        "Voce fuori vista: elenco fatto scorrere. Premi di nuovo Invio per attivare.",
                        priority=SpeechPriority.USER_ACTION,
                        interrupt=True,
                    )
                    return
            self._speech.beep(260.0, 40, volume=26)
            self._speech.say(
                f"{item.label} è fuori dall'area visibile dell'elenco. Scorri prima l'elenco.",
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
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
            self._speech.say(
                f"Attivazione rifiutata: {reason}.",
                priority=SpeechPriority.USER_ACTION,
            )
            return
        self._speech.beep(660.0, 20, volume=24)
        if reason == "dispatched_async":
            self._pending_action_kind = "activate"
            self._pending_item_id = item.item_id
            self._pending_before_val = item.value
            return
        prev_view_id = self._nav.current_view.view_id if self._nav.current_view else ""
        self.poll_once()
        if prev_view_id == "context_orders":
            fv = self._find_fleet_view(self._last_snapshot)
            if fv is not None:
                self._speech.say(format_fleet_orders_summary(fv), priority=SpeechPriority.USER_ACTION)
                return
        self._emit_post_action_feedback("activate", item.item_id, item.value)

    def go_back(self) -> bool:
        if self._help_mode:
            return self._close_help_overlay(announce=True)
        if self._empire_menu_mode:
            return self._close_empire_menu(announce=True)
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
                self._speech.say(
                    f"Chiuso Outliner. {self._announce_view_header(restored)}",
                    priority=SpeechPriority.WINDOW_CHANGE,
                    interrupt=True,
                )
            else:
                self._speech.say("Chiuso Outliner.", priority=SpeechPriority.USER_ACTION, interrupt=True)
            return True
        _smart_close_map: dict[str, tuple[str, ...]] = {
            "starbase_view": ("starbase:side:close", "starbase:action:close"),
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
            "savegame_view": ("generic:action:close",),
            "ship_designer_view": ("generic:action:close",),
            "discoveries_view": ("discoveries:action:close",),
        }
        if view.view_id in _smart_close_map:
            for target_id in _smart_close_map[view.view_id]:
                cbtn = next((i for i in view.items if i.item_id == target_id and i.enabled and i.target_point is not None), None)
                if cbtn is not None and cbtn.target_point is not None:
                    ok, reason = self._executor.click_client(cbtn.target_point.x, cbtn.target_point.y)
                    self._telemetry.record_command("go_back", view_id=view.view_id, item_id=cbtn.item_id, detail=f"ok={ok} reason={reason}")
                    if not ok:
                        self._speech.say(f"Impossibile chiudere {view.title}: {reason}.", priority=SpeechPriority.USER_ACTION)
                        return True
                    if reason == "dispatched_async":
                        self._pending_action_kind = "go_back"
                        self._pending_item_id = cbtn.item_id
                        self._pending_before_val = ""
                        return True
                    self.poll_once()
                    return True
        if view.view_id == "monthly_trade_view":
            btn = next((i for i in view.items if i.item_id == "monthly_trade:cancel" and i.enabled and i.target_point is not None), None)
            if btn is not None and btn.target_point is not None:
                ok, reason = self._executor.click_client(btn.target_point.x, btn.target_point.y)
                self._telemetry.record_command("go_back", view_id="monthly_trade_view", item_id=btn.item_id, detail=f"ok={ok} reason={reason}")
                if not ok:
                    self._speech.say(f"Impossibile annullare scambio mensile: {reason}.", priority=SpeechPriority.USER_ACTION)
                    return True
                if reason == "dispatched_async":
                    self._pending_action_kind = "go_back"
                    self._pending_item_id = btn.item_id
                    self._pending_before_val = ""
                    return True
                self.poll_once()
                return True
        if view.view_id == "market_view":
            btn = next((i for i in view.items if i.item_id == "market:close" and i.enabled and i.target_point is not None), None)
            if btn is not None and btn.target_point is not None:
                ok, reason = self._executor.click_client(btn.target_point.x, btn.target_point.y)
                self._telemetry.record_command("go_back", view_id="market_view", item_id=btn.item_id, detail=f"ok={ok} reason={reason}")
                if not ok:
                    self._speech.say(f"Impossibile chiudere il mercato: {reason}.", priority=SpeechPriority.USER_ACTION)
                    return True
                if reason == "dispatched_async":
                    self._pending_action_kind = "go_back"
                    self._pending_item_id = btn.item_id
                    self._pending_before_val = ""
                    return True
                self.poll_once()
                return True
        if view.view_id == "planet_view":
            p_close = next((i for i in view.items if i.item_id == "planet:sidebar:close" and i.enabled and i.target_point is not None), None)
            if p_close is None:
                p_close = next((i for i in view.items if i.item_id == "planet:action:close" and i.enabled and i.target_point is not None), None)
            if p_close is not None and p_close.target_point is not None:
                ok, reason = self._executor.click_client(p_close.target_point.x, p_close.target_point.y)
                self._telemetry.record_command("go_back", view_id="planet_view", item_id=p_close.item_id, detail=f"ok={ok} reason={reason}")
                if not ok:
                    self._speech.say(f"Impossibile chiudere la schermata pianeta: {reason}.", priority=SpeechPriority.USER_ACTION)
                    return True
                if reason == "dispatched_async":
                    self._pending_action_kind = "go_back"
                    self._pending_item_id = p_close.item_id
                    self._pending_before_val = ""
                    return True
                self.poll_once()
                return True
        if view.view_id == "technology_view":
            sub_close = next(
                (
                    i
                    for i in view.items
                    if i.item_id in ("tech:select:close", "tech:researched:close")
                    and i.enabled
                    and i.target_point is not None
                ),
                None,
            )
            if sub_close is None:
                sub_close = next(
                    (
                        i
                        for i in view.items
                        if i.item_id == "tech:action:close"
                        and i.enabled
                        and i.target_point is not None
                    ),
                    None,
                )
            if sub_close is not None and sub_close.target_point is not None:
                ok, reason = self._executor.click_client(sub_close.target_point.x, sub_close.target_point.y)
                self._telemetry.record_command("go_back", view_id="technology_view", item_id=sub_close.item_id, detail=f"ok={ok} reason={reason}")
                if not ok:
                    self._speech.say(f"Impossibile chiudere il pannello tecnologia: {reason}.", priority=SpeechPriority.USER_ACTION)
                    return True
                if reason == "dispatched_async":
                    self._pending_action_kind = "go_back"
                    self._pending_item_id = sub_close.item_id
                    self._pending_before_val = ""
                    return True
                self.poll_once()
                return True
        before_id = view.view_id
        if view.view_id == "start_screen":
            btn = next((i for i in view.items if i.item_id == "start_screen:close" and i.enabled and i.target_point), None)
            if btn is not None and btn.target_point is not None:
                ok, reason = self._executor.click_client(btn.target_point.x, btn.target_point.y)
                self._log(f"go_back start_screen close ok={ok} reason={reason}")
                if not ok:
                    self._speech.say(f"Impossibile chiudere schermata iniziale: {reason}.", priority=SpeechPriority.USER_ACTION)
                    return True
                if reason == "dispatched_async":
                    self._pending_action_kind = "go_back"
                    self._pending_item_id = btn.item_id
                    self._pending_before_val = ""
                    return True
                self.poll_once()
                return True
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
            ok, reason = self._executor.click_client(back_item.target_point.x, back_item.target_point.y)
            self._log(
                f"go_back click view={before_id} item={back_item.item_id} "
                f"pt=({back_item.target_point.x},{back_item.target_point.y}) ok={ok} reason={reason}"
            )
            if not ok:
                self._speech.say(f"Impossibile tornare indietro: {reason}.", priority=SpeechPriority.USER_ACTION)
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
            self._speech.say(
                f"Impossibile inviare Escape: {reason}.",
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
        ok = self._safe_park_cursor(force=True)
        self._telemetry.record_command(
            "park_cursor",
            view_id=self._nav.current_view.view_id if self._nav.current_view else "",
            detail=f"ok={ok}",
        )
        if ok:
            self._speech.beep(660.0, 20, volume=24)
            self._speech.say("Cursore spostato fuori area.", priority=SpeechPriority.USER_ACTION, interrupt=True)
        else:
            self._speech.beep(260.0, 40, volume=26)
            self._speech.say("Spostamento cursore non disponibile.", priority=SpeechPriority.USER_ACTION, interrupt=True)
        return ok

    def park_cursor_if_on_edge(self) -> bool:
        """Silently park cursor if it sits inside the client edge-scroll band."""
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
        tt_reader = getattr(self._provider, "read_active_tooltip", None)
        if tt_reader is None:
            self._speech.say("Lettura tooltip non disponibile in questa sessione.", priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        item = self._nav.current_item()
        avoid = (item.target_point.x, item.target_point.y) if (item is not None and item.target_point is not None) else None

        def _speak_tooltip() -> None:
            try:
                text = (tt_reader() or "").strip()
            except Exception:
                text = ""
            self._safe_park_cursor(force=True, avoid_pt=avoid)
            if text:
                self._feed_history.record("tooltip", text, self._clock())
                self._telemetry.record_command("read_tooltip", item_id=item.item_id if item else "", detail=f"len={len(text)}")
                self._speech.say(text, priority=SpeechPriority.USER_ACTION, interrupt=True)
            else:
                self._speech.say("Nessun tooltip disponibile per questo controllo.", priority=SpeechPriority.USER_ACTION, interrupt=True)

        if item is None or item.target_point is None:
            _speak_tooltip()
            return
        if item.clipped:
            self._speech.beep(260.0, 40, volume=26)
            self._speech.say("Controllo fuori dall'area visibile dell'elenco. Scorri prima l'elenco.", priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        hover_fn = getattr(self._executor, "hover_client", None)
        if hover_fn is None:
            _speak_tooltip()
            return
        ok, reason = hover_fn(
            item.target_point.x,
            item.target_point.y,
            wait_s=0.55,
            on_ready=lambda h_ok, _r: _speak_tooltip() if h_ok else self._speech.say(
                "Impossibile leggere il tooltip: finestra Stellaris non in primo piano.",
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            ),
        )
        if not ok:
            self._speech.say(f"Impossibile leggere il tooltip: {reason}.", priority=SpeechPriority.USER_ACTION, interrupt=True)

    def read_summary(self) -> None:
        view = self._nav.current_view
        if view is None:
            self._speech.say("Nessuna finestra attiva.", priority=SpeechPriority.USER_ACTION)
            return
        if view.view_id.startswith("atlas:") and self._atlas_snapshot is not None:
            self._speech.say(
                format_atlas_summary(
                    self._atlas_snapshot,
                    view,
                    system_id=self._atlas_system_id,
                    origin_system_id=self._atlas_origin_id,
                ),
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
            return
        if view.view_id == "maingui":
            msg = f"{format_time_summary(view)} {format_resources_summary(view)} {format_alerts_summary(view)}"
            self._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if view.view_id == "event_window":
            self._speech.say(format_event_full_text(view), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if view.view_id == "technology_view":
            self._speech.say(format_technology_summary(view), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if view.view_id == "planet_view":
            self._speech.say(format_planet_summary(view), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if view.view_id == "market_view":
            self._speech.say(format_market_summary(view), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if view.view_id == "monthly_trade_view":
            self._speech.say(format_monthly_trade_summary(view), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if view.view_id == "starbase_view":
            self._speech.say(format_starbase_summary(view), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if view.view_id == "fleet_manager_view":
            self._speech.say(format_fleet_manager_summary(view), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if view.view_id == "expansion_planner_view":
            self._speech.say(format_expansion_planner_summary(view), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if view.view_id == "colonize_planet_view":
            self._speech.say(format_colonize_summary(view), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if view.view_id in ("combat_view", "combat_stats_view"):
            self._speech.say(format_combat_summary(view), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if view.view_id in ("council_view", "government_view", "edicts_view", "factions_view", "situation_log", "empire_view"):
            self._speech.say(format_government_summary(view), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if view.view_id in (
            "leaders_view", "leader_pool_view", "assign_trait_view", "select_leader_view",
            "assign_leader_view", "traditions_view", "ascension_perks_view", "species_view",
        ):
            self._speech.say(format_leaders_traditions_summary(view), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if view.view_id in (
            "galaxy_view", "diplomacy_view", "first_contact_view",
            "espionage_operation_view", "agreement_negotiation_view",
        ):
            self._speech.say(format_diplomacy_summary(view), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if view.view_id == "popup_dialog":
            self._speech.say(format_popup_dialog_summary(view), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if view.view_id == "empire_creation":
            self._speech.say(format_empire_creation_summary(view), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if view.view_id == "game_setup":
            self._speech.say(format_game_setup_summary(view), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if view.view_id == "discoveries_view":
            self._speech.say(format_discoveries_summary(view), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        if view.view_id in (
            "federation_view", "galactic_community_view", "waroverview", "war_goals_view", "claims_view",
        ):
            self._speech.say(format_federation_war_summary(view), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        self._speech.say(
            self._announce_view_header(view),
            priority=SpeechPriority.USER_ACTION,
        )

    def silence(self) -> None:
        self._speech.silence()

    def read_help(self) -> None:
        self._speech.say(HELP_TEXT_IT, priority=SpeechPriority.USER_ACTION, interrupt=True)

    def save_diagnostic_snapshot(self, output_dir: Path) -> Path | None:
        snap = self._last_snapshot if self._last_snapshot is not None else self._provider.read_snapshot()
        if snap is None:
            return None
        output_dir.mkdir(parents=True, exist_ok=True)
        out_path = output_dir / f"diag_stellaris_{int(time.time())}.json"
        payload = self._telemetry.build_diagnostic_payload(
            snap,
            addon_version=ADDON_VERSION,
            controller_state={
                "enabled": self._enabled,
                "outliner_mode": self._outliner_mode,
                "help_mode": self._help_mode,
                "atlas_mode": self._atlas_mode,
                "atlas_known_systems": len(self._atlas_snapshot.systems) if self._atlas_snapshot else 0,
                "atlas_bookmarks_count": len(self._load_bookmarks(self._atlas_snapshot)),
                "feed_verbosity": self._feed_verbosity.value,
                "feed_history_count": len(self._feed_history),
                "active_virtual_view": self._nav.current_view.view_id if self._nav.current_view else "",
                "current_index": self._nav.current_index,
            },
            include_raw=self._telemetry.is_debug(),
        )
        with out_path.open("w", encoding="utf-8", newline="\r\n") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False, allow_nan=False)
            handle.write("\n")
        self._telemetry.record_command("save_diagnostic_snapshot", detail=out_path.name)
        self._speech.say(
            f"Segnalazione diagnostica salvata in {out_path.name}.",
            priority=SpeechPriority.USER_ACTION,
        )
        return out_path
