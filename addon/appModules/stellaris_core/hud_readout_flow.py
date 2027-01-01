"""AST-pure HUD readouts, combat/diplomacy monitors, summaries, map orders, and diagnostics."""

from __future__ import annotations

import json
from pathlib import Path
import time
from typing import TYPE_CHECKING

from .galaxy_atlas import (
    DiplomacyStatusSnapshot,
    FleetStatusSnapshot,
    GalaxyStatus,
    format_atlas_summary,
    format_diplomacy_war_status,
    format_fleet_combat_status,
)
from .i18n import tr
from .models import ProbeSnapshot, ProviderStatus
from .overlay_flow import is_in_game_snapshot
from .reason_labels import translate_reason_it, translate_status_it
from .speech_priority import SpeechPriority
from .version import ADDON_VERSION
from .views.anomaly_archaeology_views import format_anomaly_summary, format_archaeology_summary
from .views.combat_view import format_combat_summary
from .views.diplomacy_trade_views import (
    format_diplomacy_incoming_summary,
    format_diplomacy_voting_summary,
    format_trade_summary,
)
from .views.diplomacy_view import format_diplomacy_summary
from .views.discoveries_view import format_discoveries_summary
from .views.empire_creation_view import format_empire_creation_summary
from .views.empire_mod_views import format_semantic_summary
from .views.event_view import format_event_full_text
from .views.expansion_planner_view import (
    format_colonize_summary,
    format_expansion_planner_summary,
)
from .views.federation_war_view import format_federation_war_summary
from .views.fleet_manager_view import format_fleet_manager_summary
from .views.fleet_view import build_fleet_view, format_fleet_orders_summary
from .views.game_setup_view import format_game_setup_summary
from .views.edicts_policies_view import format_edicts_policies_summary
from .views.government_view import format_government_summary
from .views.ingame_hud_view import (
    format_alerts_summary,
    format_resources_summary,
    format_time_summary,
)
from .views.leaders_traditions_view import format_leaders_traditions_summary
from .views.market_view import format_market_summary, format_monthly_trade_summary
from .views.multiplayer_views import format_multiplayer_summary
from .views.models import VirtualView
from .views.planet_view import format_planet_summary
from .views.popup_dialog_view import format_popup_dialog_summary
from .views.savegame_election_views import (
    format_election_summary,
    format_leader_summary,
    format_savegame_summary,
)
from .views.ship_designer_view import format_ship_designer_summary
from .views.starbase_view import format_starbase_summary
from .views.system_bodies_view import format_system_bodies_summary
from .views.technology_view import format_research_completed_summary, format_technology_summary

if TYPE_CHECKING:
    from .controller import AccessibilityController


def check_proactive_combat_alerts(ctrl: AccessibilityController) -> None:
    fleet_fn = getattr(ctrl._galaxy_provider, "read_player_fleets_status", None)
    if fleet_fn is None:
        return
    try:
        fsnap: FleetStatusSnapshot = fleet_fn()
    except Exception:
        return
    if fsnap.status != GalaxyStatus.READY:
        return
    now_ids = {f.fleet_id for f in fsnap.in_combat_fleets}
    new_combats = [f for f in fsnap.in_combat_fleets if f.fleet_id not in ctrl._active_combat_fleet_ids]
    ctrl._active_combat_fleet_ids = now_ids
    if new_combats:
        f = new_combats[0]
        loc = tr(f" nel sistema {f.system_name}", f" in system {f.system_name}") if f.system_name else ""
        msg = tr(f"Allarme combattimento: {f.name} in battaglia{loc}.", f"Combat alert: {f.name} engaged in battle{loc}.")
        ctrl._telemetry.record_event("combat_alert", msg)
        ctrl._feed_history.record("combat", msg, ctrl._clock())
        if ctrl._feed_verbosity.allows("combat"):
            ctrl._speech.say(
                msg,
                priority=SpeechPriority.CRITICAL,
                interrupt=False,
                dedup_key=f"combat:{f.fleet_id}:{f.system_id}",
            )


def read_combat_status(ctrl: AccessibilityController) -> None:
    """Read active combat window or read-only player fleet combat monitor (Alt+C)."""
    cur = ctrl._nav.current_view
    if cur is not None and cur.view_id in ("combat_view", "combat_stats_view"):
        msg = format_combat_summary(cur)
        ctrl._telemetry.record_command("read_combat_status", view_id=cur.view_id, detail=msg[:160])
        ctrl._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    fleet_fn = getattr(ctrl._galaxy_provider, "read_player_fleets_status", None)
    if fleet_fn is None:
        ctrl._speech.say(
            tr("Monitor combattimenti non disponibile in questa sessione.", "Combat monitor unavailable in this session."),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    fsnap: FleetStatusSnapshot = fleet_fn()
    msg = format_fleet_combat_status(fsnap)
    ctrl._telemetry.record_command("read_combat_status", view_id="fleet_pool", detail=msg[:160])
    ctrl._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)


def read_diplomacy_war_status(ctrl: AccessibilityController) -> None:
    """Read active diplomacy/war window or read-only RAM contacted empires/wars (Alt+W)."""
    cur = ctrl._nav.current_view
    if cur is not None and cur.view_id in (
        "galaxy_view", "diplomacy_view", "first_contact_view",
        "espionage_operation_view", "agreement_negotiation_view",
    ):
        msg = format_diplomacy_summary(cur)
        ctrl._telemetry.record_command("read_diplomacy_war_status", view_id=cur.view_id, detail=msg[:160])
        ctrl._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    if cur is not None and cur.view_id in (
        "federation_view", "galactic_community_view", "waroverview", "war_goals_view", "claims_view",
    ):
        msg = format_federation_war_summary(cur)
        ctrl._telemetry.record_command("read_diplomacy_war_status", view_id=cur.view_id, detail=msg[:160])
        ctrl._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    dip_fn = getattr(ctrl._galaxy_provider, "read_diplomacy_status", None)
    if dip_fn is None:
        ctrl._speech.say(
            tr("Stato diplomazia e guerre non disponibile in questa sessione.", "Diplomacy and war status unavailable in this session."),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    dsnap: DiplomacyStatusSnapshot = dip_fn()
    msg = format_diplomacy_war_status(dsnap)
    ctrl._telemetry.record_command("read_diplomacy_war_status", view_id="relations_ram", detail=msg[:160])
    ctrl._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)


def find_fleet_view(snap: ProbeSnapshot | None) -> VirtualView | None:
    if snap is None or snap.status != ProviderStatus.READY:
        return None
    fv_win = next(
        (w for w in snap.windows if (w.name == "fleet_view" or w.source == "fleet_view") and w.visible),
        None,
    )
    if fv_win is None:
        return None
    return build_fleet_view(snap, fv_win)


def read_fleet_orders(ctrl: AccessibilityController) -> None:
    """Read current status and order queue of the selected fleet or ship."""
    snap = ctrl._last_snapshot
    if snap is None or snap.status != ProviderStatus.READY:
        snap = ctrl.poll_once()
    fv = find_fleet_view(snap)
    if fv is None:
        ctrl._speech.say(
            tr("Nessuna flotta o nave selezionata.", "No fleet or ship selected."),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    msg = format_fleet_orders_summary(fv)
    ctrl._telemetry.record_command("read_fleet_orders", view_id="fleet_view", detail=msg)
    ctrl._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)


def issue_map_center_order(ctrl: AccessibilityController) -> None:
    """Right-click selected celestial body (in system_bodies) or viewport center."""
    if ctrl._help_mode:
        ctrl._close_help_overlay(announce=False)
    snap = ctrl._last_snapshot
    if snap is None or snap.status != ProviderStatus.READY:
        snap = ctrl.poll_once()
    if snap is None or snap.status != ProviderStatus.READY or snap.viewport is None:
        ctrl._announce_unavailable()
        return
    if not is_in_game_snapshot(snap):
        ctrl._speech.say(
            tr("Gli ordini su mappa sono disponibili solo in partita.", "Map orders are available only in game."),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    if find_fleet_view(snap) is None:
        ctrl._speech.beep(260.0, 40, volume=26)
        ctrl._speech.say(
            tr(
                "Nessuna flotta o nave selezionata. Selezionane prima una dall'Outliner con Alt O per dare ordini.",
                "No fleet or ship selected. Select one from the Outliner with Alt O first to issue orders.",
            ),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    rc_fn = getattr(ctrl._executor, "right_click_client", None)
    if ctrl._system_bodies_mode:
        cur_item = ctrl._nav.current_item()
        if (
            cur_item is not None
            and cur_item.item_id.startswith(("sysbody:body:", "sysbody:anomaly:", "sysbody:arch:", "sysbody:project:"))
            and cur_item.enabled
            and cur_item.target_point is not None
        ):
            if rc_fn is None:
                ctrl._speech.say(tr("Clic destro non supportato da questo esecutore.", "Right-click is not supported by this executor."), priority=SpeechPriority.USER_ACTION, interrupt=True)
                return
            pt = cur_item.target_point
            lbl = cur_item.label
            ctrl._close_system_bodies_overlay(announce=False)
            ok, reason = rc_fn(pt.x, pt.y)
            ctrl._telemetry.record_command("sysbody_order", item_id=cur_item.item_id, item_label=lbl, detail=f"pt=({pt.x},{pt.y}) ok={ok} reason={reason}")
            if not ok:
                err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
                ctrl._speech.say(tr(f"Ordine su {lbl} non inviato: {err_txt}.", f"Order on {lbl} not sent: {err_txt}."), priority=SpeechPriority.USER_ACTION, interrupt=True)
                return
            ctrl._speech.beep(660.0, 20, volume=24)
            if reason == "dispatched_async":
                ctrl._pending_action_kind = "map_order"
                ctrl._pending_item_id = ""
                ctrl._pending_before_val = ""
                return
            ctrl.poll_once()
            if ctrl._nav.current_view is not None and ctrl._nav.current_view.view_id != "context_orders":
                fv = find_fleet_view(ctrl._last_snapshot)
                if fv is not None:
                    ctrl._speech.say(format_fleet_orders_summary(fv), priority=SpeechPriority.USER_ACTION, interrupt=True)
                    return
                ctrl._speech.say(tr(f"Menu ordini su {lbl}.", f"Orders menu on {lbl}."), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        ctrl._speech.beep(260.0, 40, volume=26)
        ctrl._speech.say(
            tr(
                "Voce non azionabile dalla vista corpi celesti. Seleziona un corpo inquadrato prima di dare ordini.",
                "Item is not actionable in the celestial bodies view. Select a visible body before issuing orders.",
            ),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    vp_w = int(snap.viewport.viewport_width)
    vp_h = int(snap.viewport.viewport_height)
    if vp_w <= 0 or vp_h <= 0:
        ctrl._announce_unavailable()
        return
    if rc_fn is None:
        ctrl._speech.say(
            tr("Clic destro non supportato da questo esecutore.", "Right-click is not supported by this executor."),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    cx, cy = vp_w // 2, vp_h // 2
    ok, reason = rc_fn(cx, cy)
    ctrl._telemetry.record_command(
        "map_center_order",
        view_id=ctrl._nav.current_view.view_id if ctrl._nav.current_view else "",
        detail=f"pt=({cx},{cy}) ok={ok} reason={reason}",
    )
    if not ok:
        err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
        ctrl._speech.say(
            tr(f"Ordine non inviato: {err_txt}.", f"Order not sent: {err_txt}."),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    if reason == "dispatched_async":
        ctrl._pending_action_kind = "map_order"
        ctrl._pending_item_id = ""
        ctrl._pending_before_val = ""
        return
    ctrl.poll_once()
    if ctrl._nav.current_view is not None and ctrl._nav.current_view.view_id != "context_orders":
        fv = find_fleet_view(ctrl._last_snapshot)
        if fv is not None:
            ctrl._speech.say(format_fleet_orders_summary(fv), priority=SpeechPriority.USER_ACTION)


def get_status_text(ctrl: AccessibilityController) -> str:
    """Return a concise bilingual (IT/EN) diagnostic summary for NVDA+Shift+S."""
    state = tr("attivo", "enabled") if ctrl._enabled else tr("sospeso", "suspended")
    log_lbl = (
        "debug"
        if ctrl._telemetry.is_debug()
        else (tr("leggero", "light") if ctrl._telemetry.logger is not None else tr("disattivo", "disabled"))
    )
    snap = ctrl._last_snapshot
    if snap is None:
        return tr(
            f"StellarisAccess {ADDON_VERSION}, {state}, log {log_lbl}. Nessuna lettura ancora eseguita.",
            f"StellarisAccess {ADDON_VERSION}, {state}, log {log_lbl}. No snapshot read yet.",
        )
    st_it = translate_status_it(snap.status)
    rs_it = translate_reason_it(snap.reason)
    status_txt = f"{st_it} ({rs_it})" if rs_it else st_it
    view = ctrl._nav.current_view
    if view is not None:
        return tr(
            f"StellarisAccess {ADDON_VERSION}, {state}, PID {snap.process_id}, log {log_lbl}, "
            f"annunci {ctrl._feed_verbosity.label}. Lettore: {status_txt}. Finestra: {view.title}, {len(view.items)} voci.",
            f"StellarisAccess {ADDON_VERSION}, {state}, PID {snap.process_id}, log {log_lbl}, "
            f"announcements {ctrl._feed_verbosity.label}. Reader: {status_txt}. Window: {view.title}, {len(view.items)} items.",
        )
    return tr(
        f"StellarisAccess {ADDON_VERSION}, {state}, PID {snap.process_id}, log {log_lbl}, "
        f"annunci {ctrl._feed_verbosity.label}. Lettore: {status_txt}. Nessuna vista attiva.",
        f"StellarisAccess {ADDON_VERSION}, {state}, PID {snap.process_id}, log {log_lbl}, "
        f"announcements {ctrl._feed_verbosity.label}. Reader: {status_txt}. No active view.",
    )


def _cnt(n: int, it_s: str, it_p: str, en_s: str, en_p: str) -> str:
    return tr(f"{n} {it_s if n == 1 else it_p}", f"{n} {en_s if n == 1 else en_p}")


def _format_concise_list_view(view: VirtualView, *, max_items: int = 4) -> str:
    """Concise summary for menus, overlays, and dialog boxes."""
    parts: list[str] = []
    if view.title:
        parts.append(view.title)
    if view.subtitle and view.subtitle.lower() not in (view.title or "").lower():
        parts.append(view.subtitle)
    labels: list[str] = []
    for it in view.items:
        lbl = (it.label or "").strip()
        if not lbl:
            continue
        if it.value and it.value.strip() and it.value.strip().lower() not in lbl.lower() and len(it.value.strip()) <= 45:
            labels.append(f"{lbl}: {it.value.strip()}")
        else:
            labels.append(lbl)
        if len(labels) >= max_items:
            break
    if labels:
        parts.append(tr("Voci: ", "Items: ") + ", ".join(labels))
    if len(view.items) > max_items:
        parts.append(tr(f"{len(view.items)} voci totali", f"{len(view.items)} total items"))
    return ". ".join(parts) + ("." if parts else "")


def _format_outliner_summary(view: VirtualView) -> str:
    cats = [s for s in view.sections if s]
    if cats:
        items_txt = _cnt(len(view.items), "voce", "voci", "item", "items")
        secs_txt = _cnt(len(cats), "sezione", "sezioni", "section", "sections")
        return tr(
            f"{view.title}. {items_txt} in {secs_txt}: {', '.join(cats[:5])}.",
            f"{view.title}. {items_txt} in {secs_txt}: {', '.join(cats[:5])}.",
        )
    return _format_concise_list_view(view)


def _format_gotobox_summary(view: VirtualView) -> str:
    res_count = sum(1 for it in view.items if it.item_id.startswith("gotobox:row:"))
    if res_count > 0:
        first_rows = [it.label.strip() for it in view.items if it.item_id.startswith("gotobox:row:") and it.label.strip()][:3]
        sample = f" ({', '.join(first_rows)})" if first_rows else ""
        res_txt = _cnt(res_count, "risultato", "risultati", "result", "results")
        return f"{view.title}. {res_txt}{sample}."
    return _format_concise_list_view(view, max_items=3)


def _format_settings_summary(view: VirtualView) -> str:
    tabs = [it.label.strip() for it in view.items if it.kind.value == "tab" and it.label.strip()]
    tab_txt = (tr("Schede: ", "Tabs: ") + ", ".join(tabs[:5]) + ". ") if tabs else ""
    ctrl_txt = _cnt(len(view.items), "controllo", "controlli", "control", "controls")
    return f"{view.title}. {tab_txt}{ctrl_txt}."


def _format_help_summary(view: VirtualView) -> str:
    if view.subtitle:
        return f"{view.title}. {view.subtitle}."
    secs_txt = _cnt(len(view.sections), "sezione", "sezioni", "section", "sections")
    items_txt = _cnt(len(view.items), "voce", "voci", "item", "items")
    return tr(
        f"{view.title}. {secs_txt}, {items_txt}. Escape chiude.",
        f"{view.title}. {secs_txt}, {items_txt}. Escape closes.",
    )


def _format_generic_structured_summary(view: VirtualView) -> str:
    parts: list[str] = []
    if view.title:
        parts.append(view.title)
    if view.subtitle and view.subtitle.lower() not in (view.title or "").lower():
        parts.append(view.subtitle)
    info_bits: list[str] = []
    interactive = 0
    for it in view.items:
        if it.kind.value in ("button", "checkbox", "tab", "slider", "spin_option", "editbox") and it.enabled:
            interactive += 1
        elif it.kind.value == "text" and len(info_bits) < 3:
            txt = f"{it.label}: {it.value}" if (it.label and it.value and it.value not in it.label) else (it.label or it.value)
            txt = " ".join(txt.split())
            if txt and len(txt) <= 80:
                info_bits.append(txt)
    if info_bits:
        parts.append("; ".join(info_bits))
    if interactive:
        ctrl_txt = _cnt(interactive, "controllo disponibile", "controlli disponibili", "control available", "controls available")
        parts.append(ctrl_txt)
    elif view.items and not info_bits:
        parts.append(_cnt(len(view.items), "voce", "voci", "item", "items"))
    return ". ".join(parts) + ("." if parts else "")


def format_view_summary(ctrl: AccessibilityController, view: VirtualView) -> str:
    """Return a concise structured summary for any active VirtualView."""
    atlas_snap = getattr(ctrl, "_atlas_snapshot", None)
    if view.view_id.startswith("atlas:") and atlas_snap is not None:
        return format_atlas_summary(
            atlas_snap,
            view,
            system_id=getattr(ctrl, "_atlas_system_id", None),
            origin_system_id=getattr(ctrl, "_atlas_origin_id", None),
        )
    if view.view_id == "maingui":
        return f"{format_time_summary(view)} {format_resources_summary(view)} {format_alerts_summary(view)}"
    simple_formatters = {
        "event_window": format_event_full_text,
        "technology_view": format_technology_summary,
        "planet_view": format_planet_summary,
        "fleet_view": format_fleet_orders_summary,
        "market_view": format_market_summary,
        "monthly_trade_view": format_monthly_trade_summary,
        "starbase_view": format_starbase_summary,
        "fleet_manager_view": format_fleet_manager_summary,
        "ship_designer_view": format_ship_designer_summary,
        "expansion_planner_view": format_expansion_planner_summary,
        "colonize_planet_view": format_colonize_summary,
        "combat_view": format_combat_summary,
        "combat_stats_view": format_combat_summary,
        "council_view": format_government_summary,
        "government_view": format_government_summary,
        "edicts_view": format_edicts_policies_summary,
        "factions_view": format_government_summary,
        "situation_log": format_government_summary,
        "empire_view": format_government_summary,
        "leaders_view": format_leaders_traditions_summary,
        "leader_pool_view": format_leaders_traditions_summary,
        "assign_trait_view": format_leaders_traditions_summary,
        "select_leader_view": format_leaders_traditions_summary,
        "assign_leader_view": format_leaders_traditions_summary,
        "traditions_view": format_leaders_traditions_summary,
        "ascension_perks_view": format_leaders_traditions_summary,
        "species_view": format_leaders_traditions_summary,
        "galaxy_view": format_diplomacy_summary,
        "diplomacy_view": format_diplomacy_summary,
        "first_contact_view": format_diplomacy_summary,
        "espionage_operation_view": format_diplomacy_summary,
        "agreement_negotiation_view": format_diplomacy_summary,
        "popup_dialog": format_popup_dialog_summary,
        "empire_creation": format_empire_creation_summary,
        "game_setup": format_game_setup_summary,
        "discoveries_view": format_discoveries_summary,
        "system_bodies": format_system_bodies_summary,
        "federation_view": format_federation_war_summary,
        "galactic_community_view": format_federation_war_summary,
        "waroverview": format_federation_war_summary,
        "war_goals_view": format_federation_war_summary,
        "claims_view": format_federation_war_summary,
        "outliner": _format_outliner_summary,
        "gotobox": _format_gotobox_summary,
        "settings_view": _format_settings_summary,
        "frontendgui": lambda v: _format_concise_list_view(v, max_items=5),
        "loadgame_view": lambda v: _format_concise_list_view(v, max_items=4),
        "pause_menu": lambda v: _format_concise_list_view(v, max_items=6),
        "start_screen": lambda v: _format_concise_list_view(v, max_items=5),
        "context_orders": lambda v: _format_concise_list_view(v, max_items=6),
        "empire:menu": lambda v: _format_concise_list_view(v, max_items=6),
        "help:global": _format_help_summary,
        "help:context": _format_help_summary,
        "rename_dialog": lambda v: _format_concise_list_view(v, max_items=4),
        "anomaly_view": format_anomaly_summary,
        "archaeology_view": format_archaeology_summary,
        "savegame_view": format_savegame_summary,
        "election_view": format_election_summary,
        "democratic_election_view": format_election_summary,
        "leader_view": format_leader_summary,
        "trade_view": format_trade_summary,
        "diplomacy_incoming_view": format_diplomacy_incoming_summary,
        "diplomacy_voting_view": format_diplomacy_voting_summary,
        "manual_resettlement_view": format_semantic_summary,
        "sector_edit_view": format_semantic_summary,
        "sector_resources_transfer_view": format_semantic_summary,
        "species_mod_window": format_semantic_summary,
        "species_mod_apply_window": format_semantic_summary,
        "government_mod_window": format_semantic_summary,
        "category_policies_view": format_semantic_summary,
        "envoy_selection_view": format_semantic_summary,
        "ship_designer_role_selection": format_semantic_summary,
        "ship_view": format_semantic_summary,
        "ship_design_view": format_semantic_summary,
        "army_view": format_semantic_summary,
        "home_base_view": format_semantic_summary,
        "fleet_action_view": format_semantic_summary,
        "megastructure_view": format_semantic_summary,
        "megastructure_selection": format_semantic_summary,
        "the_shroud": format_semantic_summary,
        "slave_pool_view": format_semantic_summary,
        "ambient_object_view": format_semantic_summary,
        "destination_selection": format_semantic_summary,
        "federation_creation_view": format_semantic_summary,
        "federation_switch_type_view": format_semantic_summary,
        "diplomatic_favors_view": format_semantic_summary,
        "alliance_view": format_semantic_summary,
        "proxy_war_view": format_semantic_summary,
        "contract_selection_view": format_semantic_summary,
        "contract_accept_view": format_semantic_summary,
        "astral_rift_view": format_semantic_summary,
        "cosmic_storm_visible_view": format_semantic_summary,
        "the_tempest_invocator_relic_view": format_semantic_summary,
        "synaptic_lathe_view": format_semantic_summary,
        "ship_designer_creatures": format_semantic_summary,
        "waystation_view": format_semantic_summary,
        "waystation_network_view": format_semantic_summary,
        "ideologies_view": format_semantic_summary,
        "ideology_editor_view": format_semantic_summary,
        "select_new_tenet_view": format_semantic_summary,
        "country_select_view": format_semantic_summary,
        "endscreen": format_semantic_summary,
        "endscreen_alt": format_semantic_summary,
        "advisor_window": format_semantic_summary,
        "tutorial_mission_window": format_semantic_summary,
        "tutorial_mission_window_docked": format_semantic_summary,
        "focus_completed": format_semantic_summary,
        "focus_progression": format_semantic_summary,
        "databank_window": format_semantic_summary,
        "musicplayer": format_semantic_summary,
        "bottombar_help_menu": format_semantic_summary,
        "startup_info_view": format_semantic_summary,
        "additional_content": format_semantic_summary,
        "credits": format_semantic_summary,
        "multiplayer_view": format_multiplayer_summary,
        "multiplayer_coop_view": format_multiplayer_summary,
        "mp_host_window": format_multiplayer_summary,
        "mp_connect_window": format_multiplayer_summary,
        "mp_connecting_window": format_multiplayer_summary,
        "mp_game_setup": format_multiplayer_summary,
        "mp_game_setup_coop": format_multiplayer_summary,
        "coop_sp_gamesetup": format_multiplayer_summary,
        "hotjoin_view": format_multiplayer_summary,
        "hotjoin_country_selection_view": format_multiplayer_summary,
        "mp_country_settings_view": format_multiplayer_summary,
        "mp_country_password_view": format_multiplayer_summary,
        "ingame_mp_lobby": format_multiplayer_summary,
        "ingame_lobby_window": format_multiplayer_summary,
        "matchmaking_chat_window": format_multiplayer_summary,
        "chat_window": format_multiplayer_summary,
        "research_completed_view": format_research_completed_summary,
    }
    fmt = simple_formatters.get(view.view_id)
    if fmt is not None:
        return fmt(view)
    return _format_generic_structured_summary(view)


def read_summary(ctrl: AccessibilityController) -> None:
    view = ctrl._nav.current_view
    if view is None:
        ctrl._speech.say(tr("Nessuna finestra attiva.", "No active window."), priority=SpeechPriority.USER_ACTION)
        return
    from .window_readout import format_window_readout

    msg = format_window_readout(ctrl, view, force_full=True, summary_fn=format_view_summary)
    ctrl._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)


def save_diagnostic_snapshot(ctrl: AccessibilityController, output_dir: Path) -> Path | None:
    snap = ctrl._last_snapshot if ctrl._last_snapshot is not None else ctrl._provider.read_snapshot()
    if snap is None:
        return None
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / f"diag_stellaris_{int(time.time())}.json"
    payload = ctrl._telemetry.build_diagnostic_payload(
        snap,
        addon_version=ADDON_VERSION,
        controller_state={
            "enabled": ctrl._enabled,
            "outliner_mode": ctrl._outliner_mode,
            "help_mode": ctrl._help_mode,
            "atlas_mode": ctrl._atlas_mode,
            "atlas_known_systems": len(ctrl._atlas_snapshot.systems) if ctrl._atlas_snapshot else 0,
            "atlas_bookmarks_count": len(ctrl._load_bookmarks(ctrl._atlas_snapshot)),
            "feed_verbosity": ctrl._feed_verbosity.value,
            "feed_history_count": len(ctrl._feed_history),
            "active_virtual_view": ctrl._nav.current_view.view_id if ctrl._nav.current_view else "",
            "current_index": ctrl._nav.current_index,
        },
        include_raw=ctrl._telemetry.is_debug(),
    )
    with out_path.open("w", encoding="utf-8", newline="\r\n") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")
    ctrl._telemetry.record_command("save_diagnostic_snapshot", detail=out_path.name)
    ctrl._speech.say(
        tr(
            f"Segnalazione diagnostica salvata in {out_path.name}.",
            f"Diagnostic snapshot saved to {out_path.name}.",
        ),
        priority=SpeechPriority.USER_ACTION,
    )
    return out_path
