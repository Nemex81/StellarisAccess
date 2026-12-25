"""Core accessibility controller coordinating reads, navigation, actions, and speech."""

from __future__ import annotations

import json
from pathlib import Path
import time
from typing import Callable, Protocol

from .models import ProbeSnapshot, ProviderStatus
from .navigation import NavigationState
from .speech_pipeline import SpeechPipeline
from .speech_priority import SpeechPriority
from .version import ADDON_VERSION
from .views.builder import build_virtual_view
from .views.ingame_hud_view import (
    format_alerts_summary,
    format_resources_summary,
    format_time_summary,
)
from .views.models import VirtualItemKind, VirtualView

HELP_TEXT_IT = (
    "Comandi StellarisAccess: "
    "Su e Giù o Numpad 8 e 2 per navigare. "
    "Sinistra e Destra o Numpad 4 e 6 per regolare selettori e cursori. "
    "Pagina Su e Pagina Giù o Shift Sinistra e Shift Destra per regolazione rapida dei cursori o salto di 5 voci. "
    "Tab e Shift Tab o Numpad 7 e 9 per cambiare sezione. "
    "Invio per attivare. Spazio mette in pausa in partita. "
    "Escape per chiudere le finestre. "
    "Alt T tempo e pausa, Alt R risorse, Alt A avvisi e notifiche. "
    "Numpad 5 per rileggere. Numpad diviso per il riepilogo. "
    "Numpad punto per silenzio. "
    "NVDA Shift S per lo stato. NVDA Shift E per sospendere o riattivare. "
    "NVDA Shift D per salvare diagnostica."
)


class SnapshotProvider(Protocol):
    def read_snapshot(self) -> ProbeSnapshot: ...


class ActionExecutor(Protocol):
    def click_client(self, x: int, y: int) -> tuple[bool, str]: ...

    def send_escape(self) -> tuple[bool, str]: ...

    def send_key_vk(self, vk: int) -> tuple[bool, str]: ...


class AccessibilityController:
    """Platform-independent orchestrator for StellarisAccess v0.1."""

    def __init__(
        self,
        provider: SnapshotProvider,
        executor: ActionExecutor,
        speech: SpeechPipeline,
        clock: Callable[[], float] = time.monotonic,
        on_log: Callable[[str], None] | None = None,
    ) -> None:
        self._provider = provider
        self._executor = executor
        self._speech = speech
        self._clock = clock
        self._on_log = on_log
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

    def _log(self, msg: str) -> None:
        if self._on_log is not None:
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

        if snap.status != ProviderStatus.READY:
            err_key = f"{snap.status.value}:{snap.reason}"
            if err_key != self._last_error_key:
                self._last_error_key = err_key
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
        view = build_virtual_view(snap)
        if view is None:
            self._nav.clear()
            return snap

        view_changed, _item_changed = self._nav.apply_view(view)
        if view_changed:
            if view.view_id == "maingui":
                self._last_hud_speed = self._extract_speed_label(view)
                self._last_hud_msg_ids = {
                    i.item_id for i in view.items if i.item_id.startswith("hud:msg:")
                }
            self._speech.say(
                self._announce_view_header(view),
                priority=SpeechPriority.WINDOW_CHANGE,
                interrupt=True,
                dedup_key=f"view:{view.view_id}:{view.subtitle}",
            )
        elif view.view_id == "maingui":
            speed_now = self._extract_speed_label(view)
            if speed_now and self._last_hud_speed and speed_now != self._last_hud_speed:
                self._last_hud_speed = speed_now
                self._speech.say(
                    speed_now,
                    priority=SpeechPriority.STATUS,
                    interrupt=False,
                    dedup_key=f"hud_speed:{speed_now}",
                )
            elif speed_now:
                self._last_hud_speed = speed_now
            msg_items = [i for i in view.items if i.item_id.startswith("hud:msg:")]
            msg_ids_now = {i.item_id for i in msg_items}
            new_msgs = [i for i in msg_items if i.item_id not in self._last_hud_msg_ids]
            self._last_hud_msg_ids = msg_ids_now
            if new_msgs:
                self._speech.say(
                    f"Nuova notifica: {new_msgs[0].label}.",
                    priority=SpeechPriority.STATUS,
                    interrupt=False,
                    dedup_key=f"hud_msg:{new_msgs[0].item_id}:{new_msgs[0].label}",
                )
        return snap

    @staticmethod
    def _extract_speed_label(view: VirtualView) -> str:
        if "," in view.subtitle:
            return view.subtitle.split(",", 1)[1].strip()
        return view.subtitle.strip()

    def should_passthrough_space(self) -> bool:
        """Let Space natively pause/unpause Stellaris when on the main in-game HUD."""
        view = self._nav.current_view
        return bool(view is not None and view.view_id == "maingui")

    def read_hud_time(self) -> None:
        view = self._nav.current_view
        if view is None or view.view_id != "maingui":
            self._speech.say("Non sei nell'HUD di partita.", priority=SpeechPriority.USER_ACTION)
            return
        self._speech.say(format_time_summary(view), priority=SpeechPriority.USER_ACTION, interrupt=True)

    def read_hud_resources(self) -> None:
        view = self._nav.current_view
        if view is None or view.view_id != "maingui":
            self._speech.say("Non sei nell'HUD di partita.", priority=SpeechPriority.USER_ACTION)
            return
        self._speech.say(format_resources_summary(view), priority=SpeechPriority.USER_ACTION, interrupt=True)

    def read_hud_alerts(self) -> None:
        view = self._nav.current_view
        if view is None or view.view_id != "maingui":
            self._speech.say("Non sei nell'HUD di partita.", priority=SpeechPriority.USER_ACTION)
            return
        self._speech.say(format_alerts_summary(view), priority=SpeechPriority.USER_ACTION, interrupt=True)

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

    def get_status_text(self) -> str:
        """Return a concise Italian diagnostic summary for NVDA+Shift+S."""
        state = "attivo" if self._enabled else "sospeso"
        snap = self._last_snapshot
        if snap is None:
            return f"StellarisAccess {ADDON_VERSION}, {state}. Nessuna lettura ancora eseguita."
        status_txt = f"{snap.status.value} ({snap.reason})" if snap.reason else snap.status.value
        view = self._nav.current_view
        if view is not None:
            return (
                f"StellarisAccess {ADDON_VERSION}, {state}, PID {snap.process_id}. "
                f"Lettore: {status_txt}. Finestra: {view.title}, {len(view.items)} voci."
            )
        return (
            f"StellarisAccess {ADDON_VERSION}, {state}, PID {snap.process_id}. "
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
            self._emit_post_action_feedback(kind, item_id, before_val)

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
        self._announce_current_item(SpeechPriority.NAVIGATION)

    def navigate_prev(self) -> None:
        item, wrapped = self._nav.move(-1)
        if item is None:
            self._announce_unavailable()
            return
        if wrapped:
            self._speech.beep(420.0, 25, volume=24)
        self._announce_current_item(SpeechPriority.NAVIGATION)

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
        item = self._nav.current_item()
        if item is None:
            self._announce_unavailable()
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
        if item.target_point is None:
            self._log(f"activate skip no_target: item={item.item_id} label={item.label!r}")
            self._speech.say(
                f"Coordinate non disponibili per {item.label}.",
                priority=SpeechPriority.USER_ACTION,
            )
            return
        ok, reason = self._executor.click_client(item.target_point.x, item.target_point.y)
        self._log(
            f"activate item={item.item_id} kind={item.kind.value} "
            f"pt=({item.target_point.x},{item.target_point.y}) ok={ok} reason={reason}"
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
        self.poll_once()
        self._emit_post_action_feedback("activate", item.item_id, item.value)

    def go_back(self) -> bool:
        view = self._nav.current_view
        if view is None or not view.escape_closes:
            return False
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

    def read_summary(self) -> None:
        view = self._nav.current_view
        if view is None:
            self._speech.say("Nessuna finestra attiva.", priority=SpeechPriority.USER_ACTION)
            return
        if view.view_id == "maingui":
            msg = f"{format_time_summary(view)} {format_resources_summary(view)} {format_alerts_summary(view)}"
            self._speech.say(msg, priority=SpeechPriority.USER_ACTION, interrupt=True)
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
        with out_path.open("w", encoding="utf-8", newline="\r\n") as handle:
            json.dump(snap.to_dict(include_raw=True), handle, indent=2, ensure_ascii=False, allow_nan=False)
            handle.write("\n")
        self._speech.say(
            f"Snapshot diagnostico salvato in {out_path.name}.",
            priority=SpeechPriority.USER_ACTION,
        )
        return out_path
