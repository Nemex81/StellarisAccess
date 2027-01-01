"""AST-pure Help, Outliner, Empire Quick Launcher, and sidebar panel flow helpers."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .help_catalog import (
    build_context_help_view,
    build_global_help_categories_view,
    build_global_help_category_view,
)
from .i18n import tr
from .models import ProbeSnapshot, ProviderStatus
from .reason_labels import translate_reason_it
from .speech_priority import SpeechPriority
from .views.builder import build_virtual_view
from .views.government_view import build_empire_launcher_view
from .views.models import VirtualView
from .views.outliner_view import build_outliner_view
from .views.system_bodies_view import build_system_bodies_view

if TYPE_CHECKING:
    from .controller import AccessibilityController

VK_F = 0x46
VK_F4 = 0x73
VK_O = 0x4F


def close_help_overlay(ctrl: AccessibilityController, *, announce: bool = True) -> bool:
    if not ctrl._help_mode:
        return False
    ctrl._help_mode = ""
    ctrl._help_category_key = ""
    fallback = ctrl._help_return_view
    ctrl._help_return_view = None
    restored: VirtualView | None = None
    if (
        fallback is not None
        and fallback.view_id not in ("help:global", "help:context")
        and (ctrl._empire_menu_mode or ctrl._atlas_mode or ctrl._system_bodies_mode)
    ):
        restored = fallback
    elif ctrl._last_snapshot is not None and ctrl._last_snapshot.status == ProviderStatus.READY:
        restored = build_virtual_view(ctrl._last_snapshot, prefer_outliner=ctrl._outliner_mode)
    if restored is None:
        restored = fallback
    if restored is not None:
        ctrl._nav.apply_view(restored)
        if announce:
            ctrl._speech.say(tr(f"Aiuto chiuso. {ctrl._announce_view_header(restored)}", f"Help closed. {ctrl._announce_view_header(restored)}"), priority=SpeechPriority.USER_ACTION, interrupt=True)
    elif announce:
        ctrl._speech.say(tr("Aiuto chiuso.", "Help closed."), priority=SpeechPriority.USER_ACTION, interrupt=True)
    return True


def open_help_overlay(ctrl: AccessibilityController, mode: str) -> None:
    if ctrl._help_mode == mode:
        close_help_overlay(ctrl, announce=True)
        return
    if not ctrl._help_mode:
        ctrl._help_return_view = ctrl._nav.current_view
    ctrl._help_category_key = ""
    context_target = ctrl._help_return_view if ctrl._help_return_view is not None else ctrl._nav.current_view
    help_view = build_global_help_categories_view() if mode == "global" else build_context_help_view(context_target)
    ctrl._help_mode = mode
    ctrl._nav.apply_view(help_view)
    ctrl._speech.say(
        ctrl._announce_view_header(help_view),
        priority=SpeechPriority.USER_ACTION,
        interrupt=True,
    )


def enter_help_category_by_key(ctrl: AccessibilityController, cat_key: str) -> bool:
    """Directly open a General Help category by key (e.g. after live language switch)."""
    if ctrl._help_mode != "global" or not cat_key:
        return False
    cat_view = build_global_help_category_view(cat_key)
    if cat_view is None:
        return False
    ctrl._help_category_key = cat_key
    ctrl._nav.apply_view(cat_view)
    return True


def enter_help_category(ctrl: AccessibilityController, *, from_right_arrow: bool = False) -> bool:
    """Open the focused General Help category, or report no submenu when already inside one."""
    if ctrl._help_mode != "global":
        return False
    cur_item = ctrl._nav.current_item()
    cur_view = ctrl._nav.current_view
    if ctrl._help_category_key:
        if from_right_arrow:
            if cur_item is not None and cur_view is not None:
                desc = cur_item.describe(
                    ctrl._nav.current_index + 1,
                    len(cur_view.items),
                    include_position=ctrl._settings.announce_position,
                )
                ctrl._speech.say(
                    tr(f"Nessun sottomenù disponibile. {desc}", f"No submenu available. {desc}"),
                    priority=SpeechPriority.USER_ACTION,
                    interrupt=True,
                )
            else:
                ctrl._speech.say(
                    tr("Nessun sottomenù disponibile.", "No submenu available."),
                    priority=SpeechPriority.USER_ACTION,
                    interrupt=True,
                )
        else:
            ctrl.read_current()
        return True
    if cur_item is None or not cur_item.item_id.startswith("help:cat:"):
        return False
    cat_key = cur_item.item_id.split("help:cat:", 1)[1]
    cat_view = build_global_help_category_view(cat_key)
    if cat_view is None:
        return False
    ctrl._help_category_key = cat_key
    ctrl._nav.apply_view(cat_view)
    ctrl._nav.jump_to_index(0)
    ctrl._speech.beep(660.0, 20, volume=24)
    ctrl._speech.say(
        ctrl._announce_view_header(cat_view),
        priority=SpeechPriority.USER_ACTION,
        interrupt=True,
    )
    return True


def exit_help_category(ctrl: AccessibilityController, *, from_left_arrow: bool = False) -> bool:
    """Return from a General Help category to the category list, or close when requested."""
    if ctrl._help_mode != "global":
        return False
    prev_key = ctrl._help_category_key
    if prev_key:
        ctrl._help_category_key = ""
        cats_view = build_global_help_categories_view()
        ctrl._nav.apply_view(cats_view)
        target_id = f"help:cat:{prev_key}"
        for idx, it in enumerate(cats_view.items):
            if it.item_id == target_id:
                ctrl._nav.jump_to_index(idx)
                break
        cur_item = ctrl._nav.current_item()
        desc = (
            cur_item.describe(
                ctrl._nav.current_index + 1,
                len(cats_view.items),
                include_position=ctrl._settings.announce_position,
            )
            if cur_item is not None
            else ""
        )
        ctrl._speech.beep(480.0, 20, volume=24)
        ctrl._speech.say(
            tr(f"Elenco categorie. {desc}", f"Category list. {desc}").strip(),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return True
    if from_left_arrow:
        ctrl._speech.say(
            tr(
                "Sei già nell'elenco categorie. Premi Escape o Backspace per chiudere.",
                "Already in the category list. Press Escape or Backspace to close.",
            ),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return True
    return close_help_overlay(ctrl, announce=True)


def handle_help_back(ctrl: AccessibilityController) -> bool:
    """Unified Back/Escape/Backspace handler while any help overlay is active."""
    if ctrl._help_mode == "global":
        return exit_help_category(ctrl, from_left_arrow=False)
    if ctrl._help_mode:
        return close_help_overlay(ctrl, announce=True)
    return False


def guard_console_open(ctrl: AccessibilityController, *, interrupt: bool = True) -> bool:
    """Block overlay/panel launchers cleanly when Stellaris debug console is open."""
    if not bool(getattr(ctrl, "_last_console_open", False)):
        return False
    ctrl._outliner_mode = False
    if getattr(ctrl, "_atlas_mode", None):
        ctrl._reset_atlas_state()
    if getattr(ctrl, "_empire_menu_mode", False):
        ctrl._empire_menu_mode = False
        ctrl._empire_menu_return_view = None
    if getattr(ctrl, "_system_bodies_mode", False):
        ctrl._system_bodies_mode = False
        ctrl._system_bodies_return_view = None
        ctrl._system_bodies_system_name = ""
    ctrl._speech.beep(260.0, 40, volume=24)
    ctrl._speech.say(
        tr(
            "Console di debug aperta. Premi backslash o Escape per chiuderla.",
            "Debug console is open. Press backslash or Escape to close it.",
        ),
        priority=SpeechPriority.USER_ACTION,
        interrupt=interrupt,
        dedup_key="console:blocked",
    )
    return True


def notify_console_nav_passthrough(ctrl: AccessibilityController) -> None:
    """Remind the player periodically (4s cooldown) when navigation keys pass to an open debug console."""
    if not bool(getattr(ctrl, "_last_console_open", False)):
        return
    now = float(ctrl._clock())
    last_ts = float(getattr(ctrl, "_last_console_nag_ts", -1e9))
    if (now - last_ts) < 4.0:
        return
    ctrl._last_console_nag_ts = now
    ctrl._speech.say(
        tr(
            "Console di debug aperta. Premi backslash o Escape per chiuderla.",
            "Debug console is open. Press backslash or Escape to close it.",
        ),
        priority=SpeechPriority.STATUS,
        interrupt=False,
        dedup_key="console:nag",
    )


def toggle_outliner_mode(ctrl: AccessibilityController) -> None:
    """Switch between main in-game HUD and virtualized Outliner view."""
    if guard_console_open(ctrl):
        return
    if ctrl._help_mode:
        close_help_overlay(ctrl, announce=False)
    snap = ctrl._last_snapshot
    if snap is None or snap.status != ProviderStatus.READY:
        snap = ctrl.poll_once()
    if snap is None or snap.status != ProviderStatus.READY:
        ctrl._announce_unavailable()
        return
    has_ingame = any(w.name in ("maingui", "outliner") or w.source in ("maingui", "outliner") for w in snap.windows)
    if not has_ingame:
        ctrl._speech.say(tr("L'Outliner è disponibile solo in partita.", "The Outliner is available only in game."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    if ctrl._outliner_mode and ctrl._nav.current_view is not None and ctrl._nav.current_view.view_id == "outliner":
        ctrl._outliner_mode = False
        hud_view = build_virtual_view(snap, prefer_outliner=False)
        if hud_view is not None:
            ctrl._nav.apply_view(hud_view)
            ctrl._speech.say(
                ctrl._announce_view_header(hud_view),
                priority=SpeechPriority.WINDOW_CHANGE,
                interrupt=True,
            )
        else:
            ctrl._speech.say(tr("Ritorno all'HUD di partita.", "Returning to game HUD."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return

    from .shortcut_flow import enrich_view_shortcuts_and_hints

    ol_view = enrich_view_shortcuts_and_hints(build_outliner_view(snap))
    has_categories = any(i.item_id.startswith("outliner:cat:") for i in ol_view.items)
    if has_categories:
        ctrl._outliner_mode = True
        ctrl._nav.apply_view(ol_view)
        from .window_readout import announce_view_change

        announce_view_change(ctrl, ol_view, console_open=bool(getattr(ctrl, "_last_console_open", False)))
        return

    open_btn = next((i for i in ol_view.items if i.item_id == "outliner:action:open" and i.target_point), None)
    ctrl._outliner_mode = True
    if open_btn is not None and open_btn.target_point is not None:
        ok, reason = ctrl._executor.click_client(open_btn.target_point.x, open_btn.target_point.y)
    else:
        ok, reason = ctrl._executor.send_key_vk(VK_O)
    if not ok:
        ctrl._outliner_mode = False
        ctrl._speech.say(tr("Outliner non visibile. Premi O in partita per aprirlo.", "Outliner not visible. Press O in game to open it."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    ctrl._speech.say(tr("Apertura Outliner.", "Opening Outliner."), priority=SpeechPriority.USER_ACTION, interrupt=True)
    if reason != "dispatched_async":
        ctrl.poll_once()


_FRONTEND_ONLY_SOURCES = frozenset(
    {
        "frontendgui",
        "game_setup",
        "settings_view",
        "credits",
        "additional_content",
        "customize_species_view",
        "gamesetup_customization",
        "multiplayer_view",
        "multiplayer_coop_view",
        "mp_host_window",
        "mp_connect_window",
        "mp_connecting_window",
        "coop_sp_gamesetup",
        "mp_game_setup",
        "mp_game_setup_coop",
        "hotjoin_view",
        "hotjoin_country_selection_view",
        "mp_country_settings_view",
        "mp_country_password_view",
        "matchmaking_chat_window",
    }
)

FRONTEND_RESET_VIEWS = _FRONTEND_ONLY_SOURCES | frozenset({"loadgame_view"})


def is_in_game_snapshot(snap: ProbeSnapshot | None) -> bool:
    """Return True when the snapshot represents an active in-game session (any non-frontend window)."""
    if snap is None or snap.status != ProviderStatus.READY:
        return False
    for w in snap.windows:
        if w.name in ("maingui", "outliner") or w.source in ("maingui", "outliner"):
            return True
    for w in snap.windows:
        if w.visible and w.source not in _FRONTEND_ONLY_SOURCES and not w.source.startswith("frontend_view_"):
            if w.name != "loadgame_view" and w.source != "loadgame_view":
                return True
    return False


def open_sidebar_panel(
    ctrl: AccessibilityController,
    *,
    toggle_view_ids: tuple[str, ...],
    sidebar_path: str,
    fallback_y: int,
    label_it: str,
    cmd_name: str,
) -> None:
    """Open or toggle an in-game left-sidebar panel via viewport-scaled hover-and-click."""
    if guard_console_open(ctrl):
        return
    if ctrl._help_mode:
        close_help_overlay(ctrl, announce=False)
    snap = ctrl._last_snapshot
    if snap is None or snap.status != ProviderStatus.READY:
        snap = ctrl.poll_once()
    if snap is None or snap.status != ProviderStatus.READY:
        ctrl._announce_unavailable()
        return
    cur = ctrl._nav.current_view
    if cur is not None and cur.view_id in toggle_view_ids:
        ctrl.go_back()
        return
    if not is_in_game_snapshot(snap):
        ctrl._speech.say(tr(f"{label_it} è disponibile solo in partita.", f"{label_it} is available only in game."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    vp = snap.viewport
    vp_w = int(vp.viewport_width) if vp is not None and vp.viewport_width > 0 else 1280
    vp_h = int(vp.viewport_height) if vp is not None and vp.viewport_height > 0 else 720
    # Left sidebar in pdx_oldgui scales with gui_scale (scale_x/scale_y), NOT viewport aspect ratio.
    sx = float(vp.scale_x) if vp is not None and vp.scale_x > 0 else 1.0
    sy = float(vp.scale_y) if vp is not None and vp.scale_y > 0 else 1.0
    scaled_fb_y = max(24, min(vp_h - 24, int(round(fallback_y * sy))))
    mg_win = next((w for w in snap.windows if w.name == "maingui" or w.source == "maingui"), None)
    sb_btn = next(
        (w for w in mg_win.widgets if w.container_path == sidebar_path),
        None,
    ) if mg_win is not None else None
    if sb_btn is not None and sb_btn.rect is not None and sb_btn.rect.client_center is not None:
        bx, by = int(sb_btn.rect.client_center.x), int(sb_btn.rect.client_center.y)
    else:
        bx, by = -int(round(96 * sx)), scaled_fb_y
    if bx >= 0 and bx < vp_w and by >= 0 and by < vp_h:
        ok, reason = ctrl._executor.click_client(bx, by)
    else:
        hover_fn = getattr(ctrl._executor, "hover_and_click_client", None)
        hover_x = max(4, min(vp_w - 4, int(round(10 * sx))))
        hover_y = max(24, min(vp_h - 24, int(round(200 * sy))))
        # Sidebar expands ~220 scaled px; use real button offset when cached.
        target_x = bx + int(round(220 * sx)) if (bx < 0 and bx + int(round(220 * sx)) > hover_x) else int(round(124 * sx))
        target_x = max(hover_x + 8, min(vp_w - 8, target_x))
        target_y = max(24, min(vp_h - 24, by if 0 <= by < vp_h else scaled_fb_y))
        if hover_fn is not None:
            ok, reason = hover_fn(hover_x, hover_y, target_x, target_y)
        else:
            ok, reason = ctrl._executor.click_client(target_x, target_y)
    ctrl._telemetry.record_command(
        cmd_name,
        view_id=cur.view_id if cur else "",
        detail=f"btn=({bx},{by}) vp=({vp_w},{vp_h}) ok={ok} reason={reason}",
    )
    if not ok:
        err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
        ctrl._speech.say(tr(f"Impossibile aprire {label_it}: {err_txt}.", f"Cannot open {label_it}: {err_txt}."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    if reason != "dispatched_async":
        ctrl.poll_once()


def close_empire_menu(ctrl: AccessibilityController, *, announce: bool = True) -> bool:
    if not ctrl._empire_menu_mode:
        return False
    ctrl._empire_menu_mode = False
    fallback = ctrl._empire_menu_return_view
    ctrl._empire_menu_return_view = None
    restored: VirtualView | None = None
    if ctrl._last_snapshot is not None and ctrl._last_snapshot.status == ProviderStatus.READY:
        restored = build_virtual_view(ctrl._last_snapshot, prefer_outliner=ctrl._outliner_mode)
    if restored is None:
        restored = fallback
    if restored is not None:
        ctrl._nav.apply_view(restored)
        if announce:
            ctrl._speech.say(tr(f"Menu Impero chiuso. {ctrl._announce_view_header(restored)}", f"Empire menu closed. {ctrl._announce_view_header(restored)}"), priority=SpeechPriority.WINDOW_CHANGE, interrupt=True)
    elif announce:
        ctrl._speech.say(tr("Menu Impero chiuso.", "Empire menu closed."), priority=SpeechPriority.USER_ACTION, interrupt=True)
    return True


def toggle_empire_menu(ctrl: AccessibilityController) -> None:
    """Open or close the Empire & Diplomacy quick launcher overlay (Alt+U)."""
    if guard_console_open(ctrl):
        return
    if ctrl._help_mode:
        close_help_overlay(ctrl, announce=False)
    if ctrl._atlas_mode:
        ctrl._close_atlas_overlay(announce=False)
    if ctrl._empire_menu_mode:
        close_empire_menu(ctrl, announce=True)
        return
    ctrl._empire_menu_return_view = ctrl._nav.current_view
    view = build_empire_launcher_view()
    ctrl._empire_menu_mode = True
    ctrl._nav.apply_view(view)
    ctrl._telemetry.record_command("toggle_empire_menu", detail="open")
    from .window_readout import announce_view_change

    announce_view_change(ctrl, view, console_open=bool(getattr(ctrl, "_last_console_open", False)))


def open_technology_view(ctrl: AccessibilityController) -> None:
    """Open or toggle Stellaris Technology View (shortcut F4)."""
    if guard_console_open(ctrl):
        return
    if ctrl._help_mode:
        close_help_overlay(ctrl, announce=False)
    snap = ctrl._last_snapshot
    if snap is None or snap.status != ProviderStatus.READY:
        snap = ctrl.poll_once()
    if snap is None or snap.status != ProviderStatus.READY:
        ctrl._announce_unavailable()
        return
    if not is_in_game_snapshot(snap):
        ctrl._speech.say(tr("La finestra Ricerca Scientifica è disponibile solo in partita.", "Technology View is available only in game."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    ok, reason = ctrl._executor.send_key_vk(VK_F4)
    ctrl._telemetry.record_command(
        "open_technology_view",
        view_id=ctrl._nav.current_view.view_id if ctrl._nav.current_view else "",
        detail=f"ok={ok} reason={reason}",
    )
    if not ok:
        err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
        ctrl._speech.say(tr(f"Impossibile aprire la Ricerca Scientifica: {err_txt}.", f"Cannot open Technology View: {err_txt}."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    if reason != "dispatched_async":
        ctrl.poll_once()


def open_gotobox(ctrl: AccessibilityController) -> None:
    """Open or toggle Stellaris quick solar system search (gotobox, shortcut F)."""
    if guard_console_open(ctrl):
        return
    if ctrl._help_mode:
        close_help_overlay(ctrl, announce=False)
    snap = ctrl._last_snapshot
    if snap is None or snap.status != ProviderStatus.READY:
        snap = ctrl.poll_once()
    if snap is None or snap.status != ProviderStatus.READY:
        ctrl._announce_unavailable()
        return
    if not is_in_game_snapshot(snap):
        ctrl._speech.say(tr("La ricerca rapida sistemi è disponibile solo in partita.", "Quick system search is available only in game."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    ok, reason = ctrl._executor.send_key_vk(VK_F)
    ctrl._telemetry.record_command(
        "open_gotobox",
        view_id=ctrl._nav.current_view.view_id if ctrl._nav.current_view else "",
        detail=f"ok={ok} reason={reason}",
    )
    if not ok:
        err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
        ctrl._speech.say(tr(f"Impossibile aprire la ricerca rapida: {err_txt}.", f"Cannot open quick system search: {err_txt}."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    if reason != "dispatched_async":
        ctrl.poll_once()


def close_system_bodies_overlay(ctrl: AccessibilityController, *, announce: bool = True) -> bool:
    if not ctrl._system_bodies_mode:
        return False
    ctrl._system_bodies_mode = False
    fallback = ctrl._system_bodies_return_view
    ctrl._system_bodies_return_view = None
    ctrl._system_bodies_system_name = ""
    restored: VirtualView | None = None
    if ctrl._last_snapshot is not None and ctrl._last_snapshot.status == ProviderStatus.READY:
        restored = build_virtual_view(ctrl._last_snapshot, prefer_outliner=ctrl._outliner_mode)
    if restored is None:
        restored = fallback
    if restored is not None:
        ctrl._nav.apply_view(restored)
        if announce:
            ctrl._speech.say(tr(f"Corpi Celesti chiusi. {ctrl._announce_view_header(restored)}", f"Celestial bodies closed. {ctrl._announce_view_header(restored)}"), priority=SpeechPriority.WINDOW_CHANGE, interrupt=True)
    elif announce:
        ctrl._speech.say(tr("Corpi Celesti chiusi.", "Celestial bodies closed."), priority=SpeechPriority.USER_ACTION, interrupt=True)
    return True


def _find_matching_system_node(ctrl: AccessibilityController, system_name: str):
    if not system_name:
        return None
    snap = ctrl._atlas_snapshot
    if snap is None or getattr(snap.status, "value", "") != "ready":
        if ctrl._galaxy_provider is not None:
            try:
                cand = ctrl._galaxy_provider.read_galaxy_snapshot()
                if getattr(cand.status, "value", "") == "ready":
                    ctrl._atlas_snapshot = cand
                    snap = cand
            except Exception:
                snap = None
    if snap is None:
        return None
    target = system_name.strip().lower()
    return next((s for s in snap.systems if s.name.strip().lower() == target), None)


def open_system_bodies_view(ctrl: AccessibilityController, *, announce: bool = True) -> bool:
    reader_fn = getattr(ctrl._provider, "read_system_map_bodies", None)
    if not callable(reader_fn):
        ctrl._speech.say(tr("Lettura corpi celesti del sistema non disponibile in questa sessione.", "System celestial bodies reader unavailable in this session."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return False
    try:
        in_sys, sys_name, icons = reader_fn()
    except Exception:
        in_sys, sys_name, icons = (False, "", ())
    if not in_sys:
        ctrl._speech.beep(260.0, 40, volume=26)
        ctrl._speech.say(tr("Vista sistema non attiva. Premi E per entrare nella vista sistema, oppure apri l'Atlante con Alt G.", "System view is not active. Press E to enter system view, or open the Atlas with Alt G."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return False
    if not ctrl._system_bodies_mode:
        ctrl._system_bodies_return_view = ctrl._nav.current_view
    sys_node = _find_matching_system_node(ctrl, sys_name)
    view = build_system_bodies_view(sys_name, icons, system_node=sys_node)
    ctrl._system_bodies_mode = True
    ctrl._system_bodies_system_name = sys_name or (sys_node.name if sys_node is not None else "")
    ctrl._nav.apply_view(view)
    ctrl._telemetry.record_command(
        "open_system_bodies",
        detail=f"sys={ctrl._system_bodies_system_name!r} icons={len(icons)}",
    )
    if announce:
        ctrl._speech.say(
            ctrl._announce_view_header(view),
            priority=SpeechPriority.WINDOW_CHANGE,
            interrupt=True,
        )
    return True


def toggle_system_bodies_view(ctrl: AccessibilityController) -> None:
    """Open or close live single celestial-body targeting view (Alt+B / NVDA+Alt+B)."""
    if guard_console_open(ctrl):
        return
    if ctrl._help_mode:
        close_help_overlay(ctrl, announce=False)
    if ctrl._empire_menu_mode:
        close_empire_menu(ctrl, announce=False)
    if ctrl._atlas_mode:
        ctrl._close_atlas_overlay(announce=False)
    if ctrl._system_bodies_mode:
        close_system_bodies_overlay(ctrl, announce=True)
        return
    open_system_bodies_view(ctrl, announce=True)


def activate_system_bodies_item(ctrl: AccessibilityController, item_id: str) -> None:
    item = ctrl._nav.current_item()
    if item_id == "sysbody:action:close":
        close_system_bodies_overlay(ctrl, announce=True)
        return
    if item_id == "sysbody:action:refresh":
        open_system_bodies_view(ctrl, announce=True)
        return
    if item_id == "sysbody:action:open_atlas":
        sys_name = ctrl._system_bodies_system_name
        sys_node = _find_matching_system_node(ctrl, sys_name)
        close_system_bodies_overlay(ctrl, announce=False)
        if sys_node is not None and ctrl._atlas_snapshot is not None:
            ctrl._atlas_return_view = ctrl._nav.current_view
            ctrl._show_atlas_system(ctrl._atlas_snapshot, sys_node.system_id, parent_mode="overview", announce=True)
        else:
            ctrl.toggle_galaxy_atlas()
        return
    if item is None or not item.enabled or item.target_point is None:
        ctrl._speech.beep(260.0, 40, volume=26)
        ctrl._speech.say(tr("Corpo fuori dall'area visibile o coperto dall'HUD. Sposta la camera e premi Aggiorna elenco corpi.", "Body outside visible area or covered by HUD. Move camera and press Refresh body list."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    label = item.label
    pt = item.target_point
    close_system_bodies_overlay(ctrl, announce=False)
    ok, reason = ctrl._executor.click_client(pt.x, pt.y)
    ctrl._telemetry.record_command(
        "sysbody_select",
        item_id=item_id,
        item_label=label,
        detail=f"pt=({pt.x},{pt.y}) ok={ok} reason={reason}",
    )
    if not ok:
        err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
        ctrl._speech.say(tr(f"Selezione di {label} non riuscita: {err_txt}.", f"Failed to select {label}: {err_txt}."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    ctrl._speech.beep(660.0, 20, volume=24)
    ctrl._speech.say(tr(f"Selezione di {label}.", f"Selecting {label}."), priority=SpeechPriority.USER_ACTION, interrupt=True)
    if reason != "dispatched_async":
        ctrl.poll_once()


def handle_gotobox_row_async_done(ctrl: AccessibilityController, item_id: str, before_val: str) -> bool:
    """Close gotobox deterministically after an async click on gotobox:row:* leaves it open."""
    cur_view = ctrl._nav.current_view
    if cur_view is None or cur_view.view_id != "gotobox" or not item_id.startswith("gotobox:row:"):
        return False
    close_item = next((i for i in cur_view.items if i.item_id == "gotobox:close" and i.enabled and i.target_point is not None), None)
    if close_item is None or close_item.target_point is None:
        return False
    ok_c, reason_c = ctrl._executor.click_client(close_item.target_point.x, close_item.target_point.y)
    if not ok_c:
        return False
    if reason_c == "dispatched_async":
        ctrl._pending_action_kind = "go_back"
        ctrl._pending_item_id = close_item.item_id
        ctrl._pending_before_val = ""
        ctrl._pending_before_checked = None
    else:
        ctrl.poll_once()
    row_item = next((i for i in cur_view.items if i.item_id == item_id), None)
    label = (
        row_item.label
        if (row_item is not None and row_item.label.strip())
        else (before_val or item_id.split(":", 2)[-1].split("#", 1)[0].replace("_", " ")).strip()
    )
    ctrl._speech.say(tr(f"Mappa centrata su {label}.", f"Map centered on {label}."), priority=SpeechPriority.USER_ACTION, interrupt=True)
    return True
