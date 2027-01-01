"""AST-pure state machine for one-key Quick Save (Ctrl+S) with audio chime confirmation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .i18n import tr
from .models import ProviderStatus
from .speech_priority import SpeechPriority
from .views.models import VirtualItem, VirtualItemKind, VirtualView

if TYPE_CHECKING:
    from .controller import AccessibilityController

_STEP_TIMEOUT_SEC = 5.0
_SAVE_SETTLE_SEC = 1.6
_PAUSE_RETRY_SEC = 1.6
_RESUME_RETRY_SEC = 1.6
_RESUME_TIMEOUT_SEC = 8.0
_ESCAPE_DEFER_SEC = 0.22
_MIN_ACTION_GAP_SEC = 0.45

_BLOCKED_NON_GAME_VIEWS = frozenset({
    "frontendgui",
    "settings_view",
    "game_setup",
    "loadgame_view",
    "customize_species_view",
    "gamesetup_customization",
    "country_select_view",
    "credits",
    "additional_content",
    "endscreen",
    "endscreen_alt",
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
})

_BLOCKED_MODAL_VIEWS = frozenset({
    "event_window",
    "popup_dialog",
    "popup_view",
    "diplomacy_incoming_view",
    "diplomacy_voting_view",
    "rename_dialog",
    "ingame_mp_lobby",
    "ingame_lobby_window",
    "chat_window",
    "research_completed_view",
})


@dataclass
class QuicksaveState:
    stage: str = ""
    stage_started_at: float = 0.0
    action_sent_at: float = 0.0
    silence_until: float = 0.0
    save_name: str = ""
    opened_pause: bool = False
    opened_save: bool = False
    retried_pause: bool = False
    retried_resume: bool = False
    save_confirmed: bool = False


def is_quicksave_silencing(ctrl: AccessibilityController) -> bool:
    """Return True while Quick Save owns view transitions or right after completion."""
    st = getattr(ctrl, "_qs_state", None)
    if not isinstance(st, QuicksaveState):
        return False
    if st.stage:
        return True
    return float(ctrl._clock()) < st.silence_until


def _get_state(ctrl: AccessibilityController) -> QuicksaveState:
    st = getattr(ctrl, "_qs_state", None)
    if not isinstance(st, QuicksaveState):
        st = QuicksaveState()
        ctrl._qs_state = st
    return st


def _earcon_volume(ctrl: AccessibilityController) -> int:
    settings = getattr(ctrl, "_settings", None)
    raw = int(getattr(settings, "earcon_volume", 25) or 25)
    return max(5, min(40, raw))


def _play_success_chime(ctrl: AccessibilityController) -> None:
    settings = getattr(ctrl, "_settings", None)
    if settings is not None and not bool(getattr(settings, "earcons_enabled", True)):
        return
    vol = _earcon_volume(ctrl)
    ctrl._speech.beep(587.33, 70, volume=vol)
    ctrl._speech.beep(880.0, 95, volume=vol)


def _play_error_beep(ctrl: AccessibilityController) -> None:
    settings = getattr(ctrl, "_settings", None)
    if settings is not None and not bool(getattr(settings, "earcons_enabled", True)):
        return
    vol = _earcon_volume(ctrl)
    ctrl._speech.beep(260.0, 60, volume=vol)


def _fail(ctrl: AccessibilityController, st: QuicksaveState, msg: str, *, detail: str = "") -> None:
    prev_stage = st.stage
    st.stage = ""
    st.silence_until = 0.0
    st.save_name = ""
    st.opened_pause = False
    st.opened_save = False
    st.retried_pause = False
    st.retried_resume = False
    st.save_confirmed = False
    _play_error_beep(ctrl)
    log_msg = f"{msg} [stage={prev_stage}{(' ' + detail) if detail else ''}]" if (prev_stage or detail) else msg
    ctrl._telemetry.record_event("quicksave_failed", log_msg)
    ctrl._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)


def _succeed(ctrl: AccessibilityController, st: QuicksaveState) -> None:
    name = st.save_name.strip()
    st.stage = ""
    st.silence_until = float(ctrl._clock()) + 1.5
    st.save_name = ""
    st.opened_pause = False
    st.opened_save = False
    st.retried_pause = False
    st.retried_resume = False
    st.save_confirmed = False
    _play_success_chime(ctrl)
    msg = (
        tr(f"Salvataggio rapido completato: {name}.", f"Quick save completed: {name}.")
        if name
        else tr("Salvataggio rapido completato.", "Quick save completed.")
    )
    ctrl._telemetry.record_event("quicksave_ok", msg)
    ctrl._feed_history.record("system", msg, ctrl._clock())
    ctrl._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)


def _succeed_resume_pending(ctrl: AccessibilityController, st: QuicksaveState, view: VirtualView | None) -> None:
    name = st.save_name.strip()
    now = float(ctrl._clock())
    st.stage = ""
    st.silence_until = now + 1.0
    st.save_name = ""
    st.opened_pause = False
    st.opened_save = False
    st.retried_pause = False
    st.retried_resume = False
    st.save_confirmed = False
    _play_success_chime(ctrl)
    cur_vid = view.view_id if view is not None else "none"
    msg = (
        tr(
            f"Salvataggio rapido eseguito: {name}, ma il menu di pausa è rimasto aperto.",
            f"Quick save completed: {name}, but the pause menu remained open.",
        )
        if name
        else tr(
            "Salvataggio rapido eseguito, ma il menu di pausa è rimasto aperto.",
            "Quick save completed, but the pause menu remained open.",
        )
    )
    ctrl._telemetry.record_event("quicksave_partial", f"save_ok_resume_timeout view={cur_vid}")
    ctrl._feed_history.record("system", msg, now)
    ctrl._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)


def _find_pause_save_btn(view: VirtualView) -> VirtualItem | None:
    for it in view.items:
        if it.kind != VirtualItemKind.BUTTON:
            continue
        iid = it.item_id.lower()
        lbl = (it.label or "").strip().lower()
        if iid == "pause:save":
            return it
        if ("salva" in lbl or "save" in lbl) and ("esci" not in lbl and "exit" not in lbl and "quit" not in lbl):
            return it
    return None


def _find_pause_resume_btn(view: VirtualView) -> VirtualItem | None:
    for it in view.items:
        if it.kind != VirtualItemKind.BUTTON:
            continue
        iid = it.item_id.lower()
        lbl = (it.label or "").strip().lower()
        if iid == "pause:resume" or lbl in ("riprendi", "resume"):
            return it
    return None


def _find_savegame_save_btn(view: VirtualView) -> VirtualItem | None:
    for it in view.items:
        if it.kind != VirtualItemKind.BUTTON:
            continue
        iid = it.item_id.lower()
        lbl = (it.label or "").strip().lower()
        if "delete" in iid or "elimina" in lbl or "close" in iid or "chiudi" in lbl:
            continue
        if iid.endswith(":save") or lbl in ("salva", "save", "salva partita", "save game"):
            return it
    return None


def _find_savegame_close_btn(view: VirtualView) -> VirtualItem | None:
    for it in view.items:
        if it.kind != VirtualItemKind.BUTTON:
            continue
        if it.item_id in ("savegame_view:action:close", "generic:action:close"):
            return it
    return None


def _find_savegame_name(view: VirtualView) -> str:
    it = next((i for i in view.items if i.item_id == "savegame:edit:filename"), None)
    return (it.value or "").strip() if it is not None else ""


def _click_btn(ctrl: AccessibilityController, btn: VirtualItem) -> bool:
    if not btn.enabled or btn.target_point is None:
        return False
    ok, _reason = ctrl._executor.click_client(btn.target_point.x, btn.target_point.y)
    return bool(ok)


def _send_hw_escape(ctrl: AccessibilityController) -> bool:
    """Send hardware VK_ESCAPE via SendInput so Stellaris always opens pause_menu (never NVDA gesture loop)."""
    ex = ctrl._executor
    vk_fn = getattr(ex, "send_key_vk", None)
    if callable(vk_fn):
        ok, _reason = vk_fn(0x1B)
        return bool(ok)
    ok, _reason = ex.send_escape()
    return bool(ok)


def _enter_stage(st: QuicksaveState, stage: str, now: float) -> None:
    st.stage = stage
    st.stage_started_at = now
    st.action_sent_at = now


def _step_click_pause_save(ctrl: AccessibilityController, st: QuicksaveState, view: VirtualView, now: float) -> None:
    btn = _find_pause_save_btn(view)
    if btn is None or not btn.enabled or btn.target_point is None:
        _fail(
            ctrl,
            st,
            tr(
                "Salvataggio rapido non disponibile in questo momento (partita Ironman o salvataggio bloccato).",
                "Quick save unavailable right now (Ironman game or saving disabled).",
            ),
        )
        return
    if not _click_btn(ctrl, btn):
        _fail(ctrl, st, tr("Salvataggio rapido non riuscito: impossibile aprire Salva Partita.", "Quick save failed: could not open Save Game."))
        return
    st.opened_save = True
    _enter_stage(st, "wait_save_view", now)


def _step_click_save_confirm(ctrl: AccessibilityController, st: QuicksaveState, view: VirtualView, now: float) -> None:
    btn = _find_savegame_save_btn(view)
    if btn is None or not btn.enabled or btn.target_point is None:
        _fail(
            ctrl,
            st,
            tr(
                "Salvataggio rapido non disponibile: pulsante Salva disabilitato.",
                "Quick save unavailable: Save button disabled.",
            ),
        )
        return
    st.save_name = _find_savegame_name(view)
    if not _click_btn(ctrl, btn):
        _fail(ctrl, st, tr("Salvataggio rapido non riuscito: impossibile confermare il salvataggio.", "Quick save failed: could not confirm save."))
        return
    st.save_confirmed = True
    _enter_stage(st, "after_save_click", now)


def trigger_quicksave(ctrl: AccessibilityController) -> None:
    """Start one-key Quick Save (Ctrl+S) from gameplay, pause_menu, or savegame_view."""
    st = _get_state(ctrl)
    now = float(ctrl._clock())
    if st.stage:
        if (now - st.stage_started_at) < _STEP_TIMEOUT_SEC:
            ctrl._speech.say(tr("Salvataggio rapido già in corso.", "Quick save already in progress."), priority=SpeechPriority.USER_ACTION, interrupt=True)
            return
        st.stage = ""

    if getattr(ctrl, "_last_console_open", False):
        _fail(ctrl, st, tr("Chiudi prima la console di debug per salvare.", "Close the debug console before saving."))
        return
    if ctrl._help_mode:
        ctrl._close_help_overlay(announce=False)
    if getattr(ctrl, "_atlas_mode", False):
        ctrl._close_atlas_overlay(announce=False)
    if getattr(ctrl, "_empire_menu_mode", False):
        ctrl._close_empire_menu(announce=False)
    if getattr(ctrl, "_system_bodies_mode", False):
        ctrl._close_system_bodies_overlay(announce=False)

    snap = ctrl._last_snapshot
    if snap is None or snap.status != ProviderStatus.READY:
        snap = ctrl.poll_once()
    if snap is None or snap.status != ProviderStatus.READY:
        ctrl._announce_unavailable()
        return

    view = ctrl._nav.current_view
    if view is None:
        ctrl._announce_unavailable()
        return

    vid = view.view_id
    if vid in _BLOCKED_NON_GAME_VIEWS:
        _fail(ctrl, st, tr("Salvataggio rapido disponibile solo in partita.", "Quick save is only available in game."))
        return
    if vid in _BLOCKED_MODAL_VIEWS:
        _fail(ctrl, st, tr("Chiudi prima la finestra o l'evento attivo per fare un salvataggio rapido.", "Close the active dialog or event before quick saving."))
        return

    st.opened_pause = False
    st.opened_save = False
    st.retried_pause = False
    st.retried_resume = False
    st.save_confirmed = False
    st.save_name = ""

    if vid == "savegame_view":
        ctrl._speech.say(tr("Salvataggio rapido in corso.", "Quick saving."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        _step_click_save_confirm(ctrl, st, view, now)
        return

    if vid == "pause_menu":
        ctrl._speech.say(tr("Salvataggio rapido in corso.", "Quick saving."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        _step_click_pause_save(ctrl, st, view, now)
        return

    st.opened_pause = True
    ctrl._speech.say(tr("Salvataggio rapido in corso.", "Quick saving."), priority=SpeechPriority.USER_ACTION, interrupt=True)
    _enter_stage(st, "pending_open_pause", now)


def _step_after_save(ctrl: AccessibilityController, st: QuicksaveState, view: VirtualView, now: float, *, allow_popup: bool) -> None:
    vid = view.view_id
    if allow_popup and vid == "popup_dialog":
        agree = next((i for i in view.items if i.item_id.startswith("popup:agree") and i.enabled and i.target_point), None)
        if agree is None:
            _fail(ctrl, st, tr("Salvataggio rapido bloccato da una finestra di conferma.", "Quick save blocked by confirmation dialog."), detail=f"view={vid}")
            return
        if not _click_btn(ctrl, agree):
            _fail(ctrl, st, tr("Impossibile confermare la sovrascrittura del salvataggio.", "Could not confirm save overwrite."), detail=f"view={vid}")
            return
        st.save_confirmed = True
        _enter_stage(st, "after_overwrite_click", now)
        return
    if vid == "pause_menu":
        if (now - st.action_sent_at) < _MIN_ACTION_GAP_SEC:
            return
        if st.opened_pause:
            res = _find_pause_resume_btn(view)
            if res is not None and _click_btn(ctrl, res):
                _enter_stage(st, "wait_resume", now)
            else:
                _send_hw_escape(ctrl)
                _enter_stage(st, "wait_resume", now)
        else:
            _succeed(ctrl, st)
        return
    if vid == "maingui":
        _succeed(ctrl, st)
        return
    if vid == "savegame_view" and (now - st.action_sent_at) >= _SAVE_SETTLE_SEC:
        if st.opened_save:
            close_b = _find_savegame_close_btn(view)
            if close_b is not None and _click_btn(ctrl, close_b):
                _enter_stage(st, "wait_close_save", now)
            else:
                _send_hw_escape(ctrl)
                _enter_stage(st, "wait_close_save", now)
        else:
            _succeed(ctrl, st)


def tick_quicksave(ctrl: AccessibilityController, view: VirtualView | None) -> None:
    """Advance the Quick Save state machine on each controller poll snapshot."""
    st = getattr(ctrl, "_qs_state", None)
    if not isinstance(st, QuicksaveState) or not st.stage:
        return
    now = float(ctrl._clock())
    timeout_sec = _RESUME_TIMEOUT_SEC if (st.stage == "wait_resume" and st.save_confirmed) else _STEP_TIMEOUT_SEC
    if (now - st.stage_started_at) > timeout_sec:
        if st.stage == "wait_resume" and st.save_confirmed:
            _succeed_resume_pending(ctrl, st, view)
            return
        cur_vid = view.view_id if view is not None else "none"
        _fail(ctrl, st, tr("Salvataggio rapido interrotto per timeout.", "Quick save timed out."), detail=f"view={cur_vid}")
        return
    if view is None:
        return

    vid = view.view_id
    if st.stage == "pending_open_pause":
        if vid == "pause_menu":
            _step_click_pause_save(ctrl, st, view, now)
            return
        if (now - st.stage_started_at) < _ESCAPE_DEFER_SEC:
            return
        mods_fn = getattr(ctrl._executor, "are_modifiers_down", None)
        if callable(mods_fn):
            try:
                if bool(mods_fn()):
                    return
            except Exception:
                pass
        if not _send_hw_escape(ctrl):
            _fail(ctrl, st, tr("Salvataggio rapido non riuscito: impossibile aprire il menu di pausa.", "Quick save failed: could not open pause menu."), detail=f"view={vid}")
            return
        _enter_stage(st, "wait_pause", now)
        return

    if st.stage == "wait_pause":
        if vid == "pause_menu":
            _step_click_pause_save(ctrl, st, view, now)
        elif vid == "savegame_view":
            _step_click_save_confirm(ctrl, st, view, now)
        elif (
            not st.retried_pause
            and (now - st.action_sent_at) >= _PAUSE_RETRY_SEC
            and vid not in _BLOCKED_MODAL_VIEWS
            and vid not in _BLOCKED_NON_GAME_VIEWS
        ):
            st.retried_pause = True
            st.action_sent_at = now
            _send_hw_escape(ctrl)
        return

    if st.stage == "wait_save_view":
        if vid == "savegame_view":
            _step_click_save_confirm(ctrl, st, view, now)
        return

    if st.stage == "after_save_click":
        _step_after_save(ctrl, st, view, now, allow_popup=True)
        return

    if st.stage == "after_overwrite_click":
        _step_after_save(ctrl, st, view, now, allow_popup=False)
        return

    if st.stage == "wait_close_save":
        if vid == "pause_menu":
            if (now - st.action_sent_at) < _MIN_ACTION_GAP_SEC:
                return
            if st.opened_pause:
                res = _find_pause_resume_btn(view)
                if res is not None and _click_btn(ctrl, res):
                    _enter_stage(st, "wait_resume", now)
                else:
                    _send_hw_escape(ctrl)
                    _enter_stage(st, "wait_resume", now)
            else:
                _succeed(ctrl, st)
        elif vid == "maingui":
            _succeed(ctrl, st)
        return

    if st.stage == "wait_resume":
        if vid != "pause_menu" and vid != "savegame_view":
            _succeed(ctrl, st)
        elif not st.retried_resume and (now - st.action_sent_at) >= _RESUME_RETRY_SEC:
            st.retried_resume = True
            st.action_sent_at = now
            if vid == "pause_menu":
                res = _find_pause_resume_btn(view)
                if res is None or not _click_btn(ctrl, res):
                    _send_hw_escape(ctrl)
            elif vid == "savegame_view":
                _send_hw_escape(ctrl)


__all__ = ["QuicksaveState", "is_quicksave_silencing", "tick_quicksave", "trigger_quicksave"]
