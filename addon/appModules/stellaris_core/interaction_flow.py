"""AST-pure secondary interaction helpers (right-click current control, manual list scroll)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .i18n import tr
from .reason_labels import translate_reason_it
from .speech_priority import SpeechPriority
from .views.models import VirtualItem, VirtualItemKind

if TYPE_CHECKING:
    from .controller import AccessibilityController


def is_point_outside_viewport(ctrl: AccessibilityController, pt) -> bool:
    """Return True when a client coordinate falls outside the active viewport bounds."""
    vp = ctrl._last_snapshot.viewport if ctrl._last_snapshot is not None else None
    if pt is None or vp is None or vp.viewport_width <= 0 or vp.viewport_height <= 0:
        return False
    return bool(pt.x < 0 or pt.y < 0 or pt.x >= vp.viewport_width or pt.y >= vp.viewport_height)


def try_close_offscreen_planet_sidebar(
    ctrl: AccessibilityController,
    item: VirtualItem,
) -> tuple[bool, str] | None:
    """Close an off-viewport non-toggle planet sidebar by toggling decisions_button twice."""
    if item.item_id != "planet:sidebar:close" or not item.enabled or not is_point_outside_viewport(ctrl, item.target_point):
        return None
    snap = ctrl._last_snapshot
    if snap is None:
        return None
    pw = next((w for w in snap.windows if w.visible and (w.name == "planet_view" or w.source == "planet_view")), None)
    if pw is None:
        return None
    dec_btn = next(
        (
            w
            for w in pw.widgets
            if w.name.lower() == "decisions_button"
            and "/planet_summary/" in w.container_path.lower()
            and w.visible
            and w.enabled
            and not w.covered
            and not w.clipped
            and w.rect is not None
            and w.rect.client_center is not None
            and not is_point_outside_viewport(ctrl, w.rect.client_center)
        ),
        None,
    )
    if dec_btn is None or dec_btn.rect is None or dec_btn.rect.client_center is None:
        return None
    pt = dec_btn.rect.client_center
    try:
        return ctrl._executor.click_client(pt.x, pt.y, repeat=2)
    except TypeError:
        return None


def activate_offscreen_close_via_escape(ctrl: AccessibilityController, item: VirtualItem) -> bool:
    """Fallback to native Escape when activating an enabled close/cancel button positioned off-viewport."""
    view = ctrl._nav.current_view
    if (
        view is None
        or not view.escape_closes
        or item.kind != VirtualItemKind.BUTTON
        or not item.enabled
        or not is_point_outside_viewport(ctrl, item.target_point)
    ):
        return False
    is_close = (
        item.item_id == "generic:action:close"
        or item.item_id.endswith((":close", ":cancel"))
        or item.item_id in ("popup:decline", "action:backbutton")
    )
    if not is_close:
        return False
    sb_res = try_close_offscreen_planet_sidebar(ctrl, item)
    ok, reason = sb_res if sb_res is not None else ctrl._executor.send_escape()
    ctrl._telemetry.record_command(
        "activate_offscreen_close_escape",
        view_id=view.view_id,
        item_id=item.item_id,
        item_label=item.label,
        detail=f"pt=({item.target_point.x},{item.target_point.y}) ok={ok} reason={reason}",
    )
    if not ok:
        err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
        ctrl._speech.say(tr(f"Impossibile chiudere: {err_txt}.", f"Cannot close: {err_txt}."), priority=SpeechPriority.USER_ACTION)
        return True
    ctrl._speech.beep(660.0, 20, volume=24)
    if reason == "dispatched_async":
        ctrl._pending_action_kind = "go_back"
        ctrl._pending_item_id = item.item_id
        ctrl._pending_before_val = ""
        return True
    ctrl.poll_once()
    return True


def right_click_current(ctrl: AccessibilityController) -> None:
    """Send a right-click on the currently focused control (dismiss alerts, cancel queues, context menu)."""
    if ctrl._help_mode:
        ctrl._close_help_overlay(announce=False)
    item = ctrl._nav.current_item()
    if item is None:
        ctrl._announce_unavailable()
        return
    if not item.enabled or item.target_point is None:
        ctrl._speech.beep(260.0, 40, volume=26)
        ctrl._speech.say(
            tr(
                f"Clic destro non disponibile per {item.label}.",
                f"Right-click unavailable for {item.label}.",
            ),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    rc_fn = getattr(ctrl._executor, "right_click_client", None)
    if rc_fn is None:
        ctrl._speech.say(
            tr(
                "Clic destro non supportato in questa sessione.",
                "Right-click is not supported in this session.",
            ),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    if item.clipped:
        scroll_fn = getattr(ctrl._executor, "scroll_client", None)
        if item.scroll_container_point is not None and scroll_fn is not None:
            notches = -3 if item.scroll_direction > 0 else 3
            ok_s, reason_s = scroll_fn(
                item.scroll_container_point.x,
                item.scroll_container_point.y,
                notches,
            )
            if ok_s:
                if reason_s != "dispatched_async":
                    ctrl.poll_once()
                ctrl._speech.say(
                    tr(
                        "Voce fuori vista: elenco fatto scorrere. Ripeti clic destro.",
                        "Item off screen: list scrolled. Repeat right-click.",
                    ),
                    priority=SpeechPriority.USER_ACTION,
                    interrupt=True,
                )
                return
        ctrl._speech.beep(260.0, 40, volume=26)
        ctrl._speech.say(
            tr(
                f"{item.label} è fuori dall'area visibile dell'elenco.",
                f"{item.label} is outside the visible list area.",
            ),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    pt = item.target_point
    if ctrl._system_bodies_mode and item.item_id.startswith("sysbody:"):
        ctrl._close_system_bodies_overlay(announce=False)
    ok, reason = rc_fn(pt.x, pt.y)
    ctrl._telemetry.record_command(
        "right_click_current",
        view_id=ctrl._nav.current_view.view_id if ctrl._nav.current_view else "",
        item_id=item.item_id,
        item_label=item.label,
        detail=f"pt=({pt.x},{pt.y}) ok={ok} reason={reason}",
    )
    if not ok:
        err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
        ctrl._speech.say(
            tr(
                f"Clic destro non eseguito: {err_txt}.",
                f"Right-click failed: {err_txt}.",
            ),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    ctrl._speech.beep(660.0, 20, volume=24)
    if reason == "dispatched_async":
        ctrl._pending_action_kind = "right_click"
        ctrl._pending_item_id = item.item_id
        ctrl._pending_before_val = item.value
        return
    ctrl.poll_once()


def scroll_current_list(ctrl: AccessibilityController, direction: int, *, notches: int = 4) -> None:
    """Manually scroll the list/grid owning the focused item (Alt+PageUp / Alt+PageDown)."""
    scroll_fn = getattr(ctrl._executor, "scroll_client", None)
    if scroll_fn is None:
        ctrl._speech.say(
            tr(
                "Scorrimento elenco non supportato in questa sessione.",
                "List scrolling is not supported in this session.",
            ),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    view = ctrl._nav.current_view
    item = ctrl._nav.current_item()
    pt = item.scroll_container_point if (item is not None and item.scroll_container_point is not None) else None
    if pt is None and view is not None:
        cand = next((i for i in view.items if i.scroll_container_point is not None), None)
        pt = cand.scroll_container_point if cand is not None else None
    if pt is None and item is not None and item.target_point is not None:
        pt = item.target_point
    if pt is None:
        ctrl._speech.say(
            tr(
                "Nessun elenco scorrevole disponibile in questa schermata.",
                "No scrollable list available on this screen.",
            ),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    delta = abs(int(notches)) if direction < 0 else -abs(int(notches))
    ok, reason = scroll_fn(pt.x, pt.y, delta)
    ctrl._telemetry.record_command(
        "scroll_list",
        view_id=view.view_id if view else "",
        detail=f"pt=({pt.x},{pt.y}) delta={delta} ok={ok} reason={reason}",
    )
    if not ok:
        err_txt = translate_reason_it(reason) or tr("operazione non riuscita", "operation failed")
        ctrl._speech.say(
            tr(
                f"Scorrimento non eseguito: {err_txt}.",
                f"Scroll failed: {err_txt}.",
            ),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    ctrl._speech.say(
        tr(
            f"Elenco scorso in {'su' if direction < 0 else 'giù'}.",
            f"List scrolled {'up' if direction < 0 else 'down'}.",
        ),
        priority=SpeechPriority.USER_ACTION,
        interrupt=True,
    )
    if reason != "dispatched_async":
        ctrl.poll_once()


def retry_checkbox_poll_if_needed(
    ctrl: AccessibilityController,
    item_id: str,
    before_checked: bool | None,
) -> None:
    """Re-poll once when a CCheckBox returns transient None or unchanged state after click."""
    cur_view = ctrl._nav.current_view
    cur_item = ctrl._nav.current_item()
    target = cur_item if (cur_item is not None and (not item_id or cur_item.item_id == item_id)) else None
    if target is None and cur_view is not None and item_id:
        target = next((i for i in cur_view.items if i.item_id == item_id), None)
    if target is not None and target.kind == VirtualItemKind.CHECKBOX and (
        target.checked is None or (before_checked is not None and target.checked == before_checked)
    ):
        ctrl.poll_once()
