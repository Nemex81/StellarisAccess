"""AST-pure Galaxy Atlas and campaign Bookmarks flow helpers extracted from controller.py."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .galaxy_atlas import (
    GalaxySnapshot,
    GalaxyStatus,
    build_bookmarks_view,
    build_galaxy_atlas_view,
    build_system_detail_view,
)
from .i18n import tr
from .models import ProviderStatus
from .reason_labels import translate_reason_it, translate_status_it
from .speech_priority import SpeechPriority
from .views.builder import build_virtual_view
from .views.models import VirtualView

if TYPE_CHECKING:
    from .controller import AccessibilityController

VK_F = 0x46
VK_HOME = 0x24


def reset_atlas_state(ctrl: AccessibilityController) -> None:
    ctrl._atlas_mode = ""
    ctrl._atlas_parent_mode = "overview"
    ctrl._atlas_system_id = None
    ctrl._atlas_return_view = None


def load_bookmarks(
    ctrl: AccessibilityController,
    snap: GalaxySnapshot | None,
) -> dict[int, tuple[int, str]]:
    if ctrl._bookmark_store is None or snap is None or not snap.campaign_key:
        return {}
    try:
        return ctrl._bookmark_store.load_campaign(snap.campaign_key)
    except Exception:
        return {}


def refresh_galaxy_snapshot(
    ctrl: AccessibilityController,
    *,
    force: bool = True,
) -> GalaxySnapshot | None:
    if ctrl._galaxy_provider is None:
        ctrl._speech.say(tr("Atlante Galattico non disponibile in questa sessione.", "Galaxy Atlas unavailable in this session."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return None
    if not force and ctrl._atlas_snapshot is not None and ctrl._atlas_snapshot.status == GalaxyStatus.READY:
        return ctrl._atlas_snapshot
    snap = ctrl._galaxy_provider.read_galaxy_snapshot()
    if snap.status == GalaxyStatus.READY:
        ctrl._atlas_snapshot = snap
        if ctrl._atlas_origin_id is None or ctrl._atlas_origin_id not in snap.system_map():
            ctrl._atlas_origin_id = snap.capital_system_id
        ctrl._telemetry.record_event(
            "atlas",
            f"snapshot ready known={len(snap.systems)} total={snap.total_galaxy_systems} ms={snap.elapsed_ms:.1f}",
        )
        return snap
    msgs = {
        GalaxyStatus.NOT_IN_GAME: tr("L'Atlante Galattico è disponibile solo in partita.", "The Galaxy Atlas is available only in game."),
        GalaxyStatus.SCHEMA_MISMATCH: tr("Versione di Stellaris non compatibile con l'Atlante Galattico.", "Stellaris version is incompatible with the Galaxy Atlas."),
        GalaxyStatus.DETACHED: tr("Processo Stellaris non agganciato.", "Stellaris process not attached."),
    }
    err_txt = translate_reason_it(snap.reason) or translate_status_it(snap.status)
    msg = msgs.get(snap.status, tr(f"Lettura galassia non riuscita: {err_txt}.", f"Galaxy read failed: {err_txt}."))
    ctrl._telemetry.record_event("atlas", f"snapshot failed status={snap.status.value} reason={snap.reason}")
    ctrl._speech.beep(260.0, 40, volume=26)
    ctrl._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)
    return None


def close_atlas_overlay(
    ctrl: AccessibilityController,
    *,
    announce: bool = True,
) -> bool:
    if not ctrl._atlas_mode:
        return False
    fallback = ctrl._atlas_return_view
    reset_atlas_state(ctrl)
    restored: VirtualView | None = None
    if ctrl._last_snapshot is not None and ctrl._last_snapshot.status == ProviderStatus.READY:
        restored = build_virtual_view(ctrl._last_snapshot, prefer_outliner=ctrl._outliner_mode)
    if restored is None:
        restored = fallback
    if restored is not None:
        ctrl._nav.apply_view(restored)
        if announce:
            ctrl._speech.say(tr(f"Atlante chiuso. {ctrl._announce_view_header(restored)}", f"Atlas closed. {ctrl._announce_view_header(restored)}"), priority=SpeechPriority.WINDOW_CHANGE, interrupt=True)
    elif announce:
        ctrl._speech.say(tr("Atlante chiuso.", "Atlas closed."), priority=SpeechPriority.USER_ACTION, interrupt=True)
    return True


def show_atlas_overview(
    ctrl: AccessibilityController,
    snap: GalaxySnapshot,
    *,
    announce: bool = True,
) -> None:
    bm = load_bookmarks(ctrl, snap)
    view = build_galaxy_atlas_view(snap, origin_system_id=ctrl._atlas_origin_id, bookmarks=bm)
    ctrl._atlas_mode = "overview"
    ctrl._atlas_parent_mode = "overview"
    ctrl._atlas_system_id = None
    ctrl._nav.apply_view(view)
    if announce:
        ctrl._speech.say(
            ctrl._announce_view_header(view),
            priority=SpeechPriority.WINDOW_CHANGE,
            interrupt=True,
        )


def show_atlas_system(
    ctrl: AccessibilityController,
    snap: GalaxySnapshot,
    system_id: int,
    *,
    parent_mode: str | None = None,
    announce: bool = True,
) -> bool:
    bm = load_bookmarks(ctrl, snap)
    view = build_system_detail_view(
        snap, system_id, origin_system_id=ctrl._atlas_origin_id, bookmarks=bm
    )
    if view is None:
        ctrl._speech.beep(260.0, 40, volume=26)
        ctrl._speech.say(tr("Sistema non disponibile o nascosto dalla nebbia di guerra.", "System unavailable or hidden by fog of war."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return False
    if parent_mode is not None:
        ctrl._atlas_parent_mode = parent_mode
    elif ctrl._atlas_mode in ("overview", "bookmarks"):
        ctrl._atlas_parent_mode = ctrl._atlas_mode
    ctrl._atlas_mode = "system"
    ctrl._atlas_system_id = system_id
    ctrl._nav.apply_view(view)
    if announce:
        ctrl._speech.say(
            ctrl._announce_view_header(view),
            priority=SpeechPriority.WINDOW_CHANGE,
            interrupt=True,
        )
    return True


def show_atlas_bookmarks(
    ctrl: AccessibilityController,
    snap: GalaxySnapshot,
    *,
    announce: bool = True,
) -> None:
    bm = load_bookmarks(ctrl, snap)
    view = build_bookmarks_view(snap, bm, origin_system_id=ctrl._atlas_origin_id)
    ctrl._atlas_mode = "bookmarks"
    ctrl._atlas_parent_mode = "bookmarks"
    ctrl._atlas_system_id = None
    ctrl._nav.apply_view(view)
    if announce:
        ctrl._speech.say(
            ctrl._announce_view_header(view),
            priority=SpeechPriority.WINDOW_CHANGE,
            interrupt=True,
        )


def toggle_galaxy_atlas(ctrl: AccessibilityController) -> None:
    """Open or close the dynamic fog-of-war-safe Galaxy Atlas (Alt+G)."""
    from .overlay_flow import guard_console_open
    if guard_console_open(ctrl):
        return
    if ctrl._help_mode:
        ctrl._close_help_overlay(announce=False)
    if ctrl._atlas_mode in ("overview", "system"):
        close_atlas_overlay(ctrl, announce=True)
        return
    if not ctrl._atlas_mode:
        ctrl._atlas_return_view = ctrl._nav.current_view
    snap = refresh_galaxy_snapshot(ctrl, force=True)
    if snap is None:
        reset_atlas_state(ctrl)
        return
    ctrl._telemetry.record_command("toggle_galaxy_atlas", detail=f"known={len(snap.systems)}")
    show_atlas_overview(ctrl, snap, announce=True)


def focus_capital_system(ctrl: AccessibilityController) -> None:
    """Center the camera on the empire's capital star system (Alt+Home, Alt+Shift+C, NVDA+Shift+Home, NVDA+NumpadEnter)."""
    from .overlay_flow import close_help_overlay, is_in_game_snapshot

    if ctrl._last_snapshot is None or ctrl._last_snapshot.status != ProviderStatus.READY:
        ctrl.poll_once()
    snap = ctrl._last_snapshot
    if snap is None or not is_in_game_snapshot(snap):
        ctrl._speech.beep(260.0, 40, volume=26)
        ctrl._speech.say(
            tr(
                "Il salto al sistema capitale è disponibile solo in partita.",
                "Jumping to the capital system is available only in game.",
            ),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return

    close_help_overlay(ctrl, announce=False)
    close_atlas_overlay(ctrl, announce=False)
    ctrl._outliner_mode = False
    ctrl._system_bodies_mode = False
    ctrl._system_bodies_return_view = None
    ctrl._empire_menu_mode = False
    ctrl._empire_menu_return_view = None

    home_btn = None
    for win in snap.windows:
        if win.name != "main_bottom":
            continue
        for w in win.widgets:
            if (
                w.visible
                and w.enabled
                and (w.name == "home_button" or w.container_path.endswith("/home_button"))
                and w.rect is not None
                and w.rect.client_center is not None
            ):
                home_btn = w
                break
        if home_btn is not None:
            break

    if home_btn is not None and home_btn.rect is not None and home_btn.rect.client_center is not None:
        pt = home_btn.rect.client_center
        ok, reason = ctrl._executor.click_client(pt.x, pt.y)
        via = "home_button"
    else:
        ok, reason = ctrl._executor.send_key_vk(VK_HOME)
        via = "vk_home"

    cap_name = ""
    gsnap = ctrl._atlas_snapshot
    if (gsnap is None or gsnap.status != GalaxyStatus.READY) and ctrl._galaxy_provider is not None:
        try:
            gsnap = ctrl._galaxy_provider.read_galaxy_snapshot()
        except Exception:
            gsnap = None
    if gsnap is not None and gsnap.status == GalaxyStatus.READY and gsnap.capital_system_id is not None:
        node = gsnap.system_map().get(gsnap.capital_system_id)
        if node is not None and node.name:
            cap_name = node.name.strip()

    ctrl._telemetry.record_command(
        "focus_capital_system",
        detail=f"via={via} cap={cap_name!r} ok={ok} reason={reason}",
    )
    if ok:
        ctrl._speech.beep(680.0, 22, volume=24)
        if reason != "dispatched_async":
            ctrl.poll_once()
        msg = (
            tr(
                f"Sistema capitale in primo piano: {cap_name}.",
                f"Capital system focused: {cap_name}.",
            )
            if cap_name
            else tr(
                "Sistema capitale in primo piano.",
                "Capital system focused.",
            )
        )
        ctrl._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)
    else:
        ctrl._speech.beep(260.0, 40, volume=26)
        err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
        ctrl._speech.say(
            tr(
                f"Impossibile centrare il sistema capitale: {err_txt}.",
                f"Cannot focus capital system: {err_txt}.",
            ),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )


def toggle_bookmarks_view(ctrl: AccessibilityController) -> None:
    """Open or close persistent campaign Bookmarks (Alt+Shift+B)."""
    from .overlay_flow import guard_console_open
    if guard_console_open(ctrl):
        return
    if ctrl._help_mode:
        ctrl._close_help_overlay(announce=False)
    if ctrl._atlas_mode == "bookmarks":
        close_atlas_overlay(ctrl, announce=True)
        return
    if not ctrl._atlas_mode:
        ctrl._atlas_return_view = ctrl._nav.current_view
    snap = refresh_galaxy_snapshot(ctrl, force=ctrl._atlas_snapshot is None)
    if snap is None:
        reset_atlas_state(ctrl)
        return
    ctrl._telemetry.record_command("toggle_bookmarks_view", detail=f"known={len(snap.systems)}")
    show_atlas_bookmarks(ctrl, snap, announce=True)


def handle_bookmark_slot(ctrl: AccessibilityController, slot: int, *, save: bool) -> None:
    """Save or jump to a persistent bookmark slot (1..9)."""
    if not (1 <= int(slot) <= 9):
        return
    from .overlay_flow import guard_console_open
    if guard_console_open(ctrl):
        return
    slot_num = int(slot)
    if ctrl._help_mode:
        ctrl._close_help_overlay(announce=False)
    if ctrl._bookmark_store is None:
        ctrl._speech.say(tr("Archivio segnalibri non disponibile.", "Bookmarks store unavailable."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    if save:
        snap = ctrl._atlas_snapshot
        if snap is None or snap.status != GalaxyStatus.READY:
            snap = refresh_galaxy_snapshot(ctrl, force=True)
        if snap is None:
            return
        target_sid: int | None = None
        if ctrl._atlas_mode == "system" and ctrl._atlas_system_id is not None:
            target_sid = ctrl._atlas_system_id
        elif ctrl._atlas_mode == "overview":
            cur = ctrl._nav.current_item()
            if cur is not None and cur.item_id.startswith("atlas:sys:"):
                try:
                    target_sid = int(cur.item_id.rsplit(":", 1)[1])
                except ValueError:
                    target_sid = None
        if target_sid is None:
            ctrl._speech.say(tr(f"Apri l'Atlante con Alt G e seleziona un sistema per salvarlo nello slot {slot_num}.", f"Open the Atlas with Alt G and select a system to save it to slot {slot_num}."), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        node = snap.system_map().get(target_sid)
        if node is None:
            ctrl._speech.say(tr("Sistema non conosciuto: impossibile salvare nei segnalibri.", "Unknown system: cannot save to bookmarks."), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        ok = ctrl._bookmark_store.set_slot(snap.campaign_key, slot_num, node.system_id, node.name)
        ctrl._telemetry.record_command("bookmark_save", detail=f"slot={slot_num} sys={node.system_id} ok={ok}")
        if ok:
            ctrl._speech.beep(720.0, 25, volume=24)
            ctrl._speech.say(tr(f"Segnalibro {slot_num} salvato su {node.name}.", f"Bookmark {slot_num} saved for {node.name}."), priority=SpeechPriority.USER_ACTION, interrupt=True)
            if ctrl._atlas_mode == "system":
                show_atlas_system(ctrl, snap, node.system_id, announce=False)
            elif ctrl._atlas_mode == "overview":
                show_atlas_overview(ctrl, snap, announce=False)
        else:
            ctrl._speech.say(tr(f"Impossibile salvare il segnalibro {slot_num}.", f"Cannot save bookmark {slot_num}."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return

    if not ctrl._atlas_mode:
        ctrl._atlas_return_view = ctrl._nav.current_view
    snap = refresh_galaxy_snapshot(ctrl, force=ctrl._atlas_snapshot is None)
    if snap is None:
        return
    bm = load_bookmarks(ctrl, snap)
    entry = bm.get(slot_num)
    if entry is None:
        ctrl._speech.beep(260.0, 40, volume=26)
        ctrl._speech.say(tr(f"Slot segnalibro {slot_num} vuoto.", f"Bookmark slot {slot_num} is empty."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    sid, _saved_name = entry
    if sid not in snap.system_map():
        snap = refresh_galaxy_snapshot(ctrl, force=True)
        if snap is None:
            return
    ctrl._telemetry.record_command("bookmark_jump", detail=f"slot={slot_num} sys={sid}")
    if not show_atlas_system(ctrl, snap, sid, parent_mode="bookmarks", announce=True):
        reset_atlas_state(ctrl)


def activate_atlas_item(ctrl: AccessibilityController, item_id: str) -> None:
    snap = ctrl._atlas_snapshot
    if snap is None or snap.status != GalaxyStatus.READY:
        snap = refresh_galaxy_snapshot(ctrl, force=True)
    if snap is None:
        return
    if item_id == "atlas:action:close":
        close_atlas_overlay(ctrl, announce=True)
        return
    if item_id == "atlas:action:back" or item_id == "atlas:action:open_atlas":
        show_atlas_overview(ctrl, snap, announce=True)
        return
    if item_id == "atlas:action:refresh":
        fresh = refresh_galaxy_snapshot(ctrl, force=True)
        if fresh is not None:
            show_atlas_overview(ctrl, fresh, announce=True)
        return
    if item_id == "atlas:action:reset_origin":
        ctrl._atlas_origin_id = snap.capital_system_id
        show_atlas_overview(ctrl, snap, announce=True)
        return
    if item_id.startswith("atlas:sys:"):
        try:
            sid = int(item_id.rsplit(":", 1)[1])
        except ValueError:
            return
        show_atlas_system(ctrl, snap, sid, parent_mode="overview", announce=True)
        return
    if item_id.startswith("atlas:hl:unknown:"):
        ctrl._speech.beep(260.0, 40, volume=26)
        ctrl._speech.say(tr("Sistema sconosciuto nascosto dalla nebbia di guerra.", "Unknown system hidden by fog of war."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    if item_id.startswith("atlas:hl:"):
        try:
            sid = int(item_id.rsplit(":", 1)[1])
        except ValueError:
            return
        show_atlas_system(ctrl, snap, sid, announce=True)
        return
    if item_id.startswith("atlas:bm:open:"):
        parts = item_id.split(":")
        if len(parts) == 5:
            try:
                sid = int(parts[4])
            except ValueError:
                return
            show_atlas_system(ctrl, snap, sid, parent_mode=ctrl._atlas_mode or "bookmarks", announce=True)
        return
    if item_id.startswith("atlas:bm:remove:"):
        parts = item_id.split(":")
        if len(parts) == 5 and ctrl._bookmark_store is not None:
            try:
                slot = int(parts[3])
            except ValueError:
                return
            ctrl._bookmark_store.remove_slot(snap.campaign_key, slot)
            ctrl._speech.beep(480.0, 25, volume=24)
            show_atlas_bookmarks(ctrl, snap, announce=False)
            ctrl._speech.say(tr(f"Segnalibro {slot} rimosso.", f"Bookmark {slot} removed."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    if item_id.startswith("atlas:action:set_origin:"):
        try:
            sid = int(item_id.rsplit(":", 1)[1])
        except ValueError:
            return
        node = snap.system_map().get(sid)
        if node is not None:
            ctrl._atlas_origin_id = sid
            show_atlas_system(ctrl, snap, sid, announce=False)
            ctrl._speech.say(tr(f"Origine salti impostata su {node.name}.", f"Jump origin set to {node.name}."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    if item_id.startswith("atlas:action:toggle_bm:"):
        if ctrl._bookmark_store is None:
            ctrl._speech.say(tr("Archivio segnalibri non disponibile.", "Bookmarks store unavailable."), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        try:
            sid = int(item_id.rsplit(":", 1)[1])
        except ValueError:
            return
        node = snap.system_map().get(sid)
        if node is None:
            return
        added, slot = ctrl._bookmark_store.toggle_system(snap.campaign_key, sid, node.name)
        show_atlas_system(ctrl, snap, sid, announce=False)
        if added and slot is not None:
            ctrl._speech.beep(720.0, 25, volume=24)
            ctrl._speech.say(tr(f"{node.name} salvato nello slot segnalibro {slot}.", f"{node.name} saved to bookmark slot {slot}."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        elif not added and slot is not None:
            ctrl._speech.beep(480.0, 25, volume=24)
            ctrl._speech.say(tr(f"Segnalibro {slot} rimosso da {node.name}.", f"Bookmark {slot} removed from {node.name}."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        else:
            ctrl._speech.say(tr("Tutti i 9 slot segnalibro sono occupati.", "All 9 bookmark slots are occupied."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    if item_id.startswith("atlas:body:"):
        parts = item_id.split(":")
        if len(parts) == 4:
            try:
                sid = int(parts[2])
                bidx = int(parts[3])
            except ValueError:
                return
            node = snap.system_map().get(sid)
            if node is None or not (0 <= bidx < len(node.bodies)):
                return
            body = node.bodies[bidx]
            reader_fn = getattr(ctrl._provider, "read_system_map_bodies", None)
            if callable(reader_fn):
                try:
                    in_sys, sys_name, icons = reader_fn()
                except Exception:
                    in_sys, sys_name, icons = (False, "", ())
                if in_sys and sys_name.strip().lower() == node.name.strip().lower():
                    match = next(
                        (
                            ic
                            for ic in icons
                            if ic.name.strip().lower() == body.name.strip().lower()
                            and ic.on_screen
                            and ic.target_point is not None
                        ),
                        None,
                    )
                    if match is not None and match.target_point is not None:
                        close_atlas_overlay(ctrl, announce=False)
                        ok, reason = ctrl._executor.click_client(match.target_point.x, match.target_point.y)
                        ctrl._telemetry.record_command(
                            "atlas_select_body",
                            detail=f"sys={node.name} body={body.name} ok={ok} reason={reason}",
                        )
                        if ok:
                            ctrl._speech.beep(660.0, 20, volume=24)
                            ctrl._speech.say(tr(f"Selezione di {body.name} nel sistema {node.name}.", f"Selecting {body.name} in system {node.name}."), priority=SpeechPriority.USER_ACTION, interrupt=True)
                            if reason != "dispatched_async":
                                ctrl.poll_once()
                        else:
                            err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
                            ctrl._speech.say(tr(f"Impossibile selezionare {body.name}: {err_txt}.", f"Cannot select {body.name}: {err_txt}."), priority=SpeechPriority.USER_ACTION, interrupt=True)
                        return
            close_atlas_overlay(ctrl, announce=False)
            snap_cur = ctrl._last_snapshot
            gotobox_open = bool(
                snap_cur is not None
                and (
                    snap_cur.active_window_name == "gotobox"
                    or any(w.name == "gotobox" and w.visible and w.active for w in snap_cur.windows)
                )
            )
            if gotobox_open:
                ok, reason = True, "already_open"
            else:
                gotobox_fn = getattr(ctrl._executor, "open_gotobox_and_type", None)
                if gotobox_fn is not None:
                    ok, reason = gotobox_fn(node.name)
                else:
                    ok, reason = ctrl._executor.send_key_vk(VK_F)
            ctrl._telemetry.record_command(
                "atlas_body_center_system",
                detail=f"sys={node.name} body={body.name} ok={ok} reason={reason}",
            )
            if ok:
                if reason == "dispatched_async":
                    ctrl._pending_action_kind = "open_gotobox"
                    ctrl._pending_item_id = ""
                    ctrl._pending_before_val = ""
                    ctrl._pending_before_checked = None
                else:
                    ctrl.poll_once()
                ctrl._speech.say(
                    tr(
                        f"Ricerca rapida aperta per {node.name}. Freccia giù sui risultati, Invio per centrare, poi E e Alt B per selezionare {body.name}. Escape per chiudere.",
                        f"Quick search opened for {node.name}. Down arrow for results, Enter to center, then E and Alt B to select {body.name}. Escape to close.",
                    ),
                    priority=SpeechPriority.USER_ACTION,
                    interrupt=True,
                )
            else:
                err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
                ctrl._speech.say(tr(f"Impossibile centrare {node.name}: {err_txt}.", f"Cannot center on {node.name}: {err_txt}."), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
    if item_id.startswith("atlas:action:center:"):
        try:
            sid = int(item_id.rsplit(":", 1)[1])
        except ValueError:
            return
        node = snap.system_map().get(sid)
        if node is None:
            return
        close_atlas_overlay(ctrl, announce=False)
        snap_cur = ctrl._last_snapshot
        gotobox_open = bool(
            snap_cur is not None
            and (
                snap_cur.active_window_name == "gotobox"
                or any(w.name == "gotobox" and w.visible and w.active for w in snap_cur.windows)
            )
        )
        if gotobox_open:
            ok, reason = True, "already_open"
        else:
            gotobox_fn = getattr(ctrl._executor, "open_gotobox_and_type", None)
            if gotobox_fn is not None:
                ok, reason = gotobox_fn(node.name)
            else:
                ok, reason = ctrl._executor.send_key_vk(VK_F)
        ctrl._telemetry.record_command("atlas_center_system", detail=f"sys={sid} name={node.name!r} ok={ok} reason={reason}")
        if ok:
            if reason == "dispatched_async":
                ctrl._pending_action_kind = "open_gotobox"
                ctrl._pending_item_id = ""
                ctrl._pending_before_val = ""
                ctrl._pending_before_checked = None
            else:
                ctrl.poll_once()
            ctrl._speech.say(
                tr(
                    f"Ricerca rapida aperta per {node.name}. Freccia giù sui risultati, Invio per centrare, Escape per chiudere.",
                    f"Quick search opened for {node.name}. Down arrow for results, Enter to center, Escape to close.",
                ),
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
        else:
            err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
            ctrl._speech.say(tr(f"Impossibile aprire ricerca rapida per {node.name}: {err_txt}.", f"Cannot open quick search for {node.name}: {err_txt}."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    ctrl.read_current()
