"""Pure telemetry recorder and diagnostic payload builder for StellarisAccess."""

from __future__ import annotations

from collections import deque
from datetime import datetime
import math
from pathlib import Path
import threading
import time
from typing import Any, Callable, Protocol

from .models import ProbeSnapshot, ProviderStatus, WidgetKind


class TelemetryLogger(Protocol):
    """Platform-independent contract implemented by RuntimeFileLogger."""

    def log_info(self, category: str, message: str) -> None: ...

    def log_warning(self, category: str, message: str) -> None: ...

    def log_error(self, category: str, message: str, *, exc_info: bool = False) -> None: ...

    def log_debug(self, category: str, message: str) -> None: ...

    def is_debug(self) -> bool: ...

    def toggle_level(self) -> Any: ...

    @property
    def level_name(self) -> str: ...

    @property
    def log_file_path(self) -> Path | None: ...


def redact_edit_text(text: str) -> str:
    """Mask typed editbox content before writing logs or diagnostic captures."""
    if not text:
        return ""
    return f"[redatto, {len(text)} caratteri]"


def sanitize_json_value(val: Any) -> Any:
    """Recursively replace non-finite floats with None for strict JSON output."""
    if isinstance(val, float):
        return round(val, 4) if math.isfinite(val) else None
    if isinstance(val, dict):
        return {str(k): sanitize_json_value(v) for k, v in val.items()}
    if isinstance(val, (list, tuple)):
        return [sanitize_json_value(v) for v in val]
    return val


def _redact_snapshot_dict(data: dict[str, Any]) -> dict[str, Any]:
    windows = data.get("windows")
    if isinstance(windows, list):
        for win in windows:
            widgets = win.get("widgets") if isinstance(win, dict) else None
            if not isinstance(widgets, list):
                continue
            for w in widgets:
                if isinstance(w, dict) and w.get("kind") == WidgetKind.EDITBOX.value:
                    raw = str(w.get("text") or "")
                    if raw:
                        w["text"] = redact_edit_text(raw)
    return data


class TelemetryRecorder:
    """Thread-safe ring buffer recording recent commands, events, and poll stats."""

    def __init__(
        self,
        logger: TelemetryLogger | None = None,
        *,
        max_events: int = 80,
        max_commands: int = 40,
        slow_poll_threshold_ms: float = 150.0,
        now_fn: Callable[[], datetime] | None = None,
        clock_fn: Callable[[], float] | None = None,
        non_ready_heartbeat_sec: float = 60.0,
    ) -> None:
        self._logger = logger
        self._lock = threading.RLock()
        self._events: deque[dict[str, Any]] = deque(maxlen=max(1, int(max_events)))
        self._commands: deque[dict[str, Any]] = deque(maxlen=max(1, int(max_commands)))
        self._slow_ms = float(slow_poll_threshold_ms)
        self._now_fn = now_fn or (lambda: datetime.now().astimezone())
        self._clock_fn = clock_fn or time.monotonic
        self._non_ready_heartbeat_sec = max(1.0, float(non_ready_heartbeat_sec))
        self._polls_total = 0
        self._slow_polls_total = 0
        self._actions_total = 0
        self._errors_total = 0
        self._last_poll_ms = 0.0
        self._max_poll_ms = 0.0
        self._last_non_ready_status: ProviderStatus | None = None
        self._last_non_ready_log_ts: float = 0.0
        self._suppressed_non_ready_polls: int = 0

    @property
    def logger(self) -> TelemetryLogger | None:
        return self._logger

    @property
    def level_name(self) -> str:
        if self._logger is None:
            return "disattivo"
        return str(getattr(self._logger, "level_name", "light"))

    def is_debug(self) -> bool:
        return bool(self._logger is not None and self._logger.is_debug())

    def toggle_level(self) -> str | None:
        if self._logger is None:
            return None
        new_level = self._logger.toggle_level()
        val = str(getattr(new_level, "value", new_level)).lower()
        return val

    def _timestamp(self) -> str:
        return self._now_fn().isoformat(timespec="milliseconds")

    def record_event(
        self,
        category: str,
        message: str,
        *,
        level: str = "info",
        debug_only: bool = False,
    ) -> None:
        lvl = (level or "info").lower()
        entry = {
            "ts": self._timestamp(),
            "level": lvl,
            "category": category,
            "message": message,
        }
        with self._lock:
            if not debug_only or self.is_debug():
                self._events.append(entry)
            if lvl == "error":
                self._errors_total += 1
        if self._logger is None:
            return
        if debug_only:
            self._logger.log_debug(category, message)
        elif lvl == "error":
            self._logger.log_error(category, message)
        elif lvl == "warning":
            self._logger.log_warning(category, message)
        else:
            self._logger.log_info(category, message)

    def record_command(
        self,
        action: str,
        *,
        view_id: str = "",
        item_id: str = "",
        item_label: str = "",
        detail: str = "",
        debug_only: bool = False,
    ) -> None:
        safe_detail = detail
        entry = {
            "ts": self._timestamp(),
            "action": action,
            "view_id": view_id,
            "item_id": item_id,
            "item_label": item_label,
            "detail": safe_detail,
        }
        with self._lock:
            self._actions_total += 1
            if not debug_only or self.is_debug():
                self._commands.append(entry)
        if self._logger is None:
            return
        summary = f"action={action} view={view_id or 'none'} item={item_id or 'none'}"
        if item_label:
            summary += f" label={item_label!r}"
        if safe_detail:
            summary += f" detail={safe_detail}"
        if debug_only:
            self._logger.log_debug("command", summary)
        else:
            self._logger.log_info("command", summary)

    def record_poll(
        self,
        duration_ms: float,
        status: ProviderStatus,
        active_window: str,
        widgets_count: int,
    ) -> None:
        dur = max(0.0, float(duration_ms)) if math.isfinite(duration_ms) else 0.0
        is_slow = dur > self._slow_ms
        now_mono = float(self._clock_fn())
        log_non_ready = False
        suppressed_before_log = 0
        recovered_prev: ProviderStatus | None = None
        recovered_suppressed = 0
        with self._lock:
            self._polls_total += 1
            self._last_poll_ms = dur
            if dur > self._max_poll_ms:
                self._max_poll_ms = dur
            if is_slow:
                self._slow_polls_total += 1
            if status != ProviderStatus.READY:
                state_changed = status != self._last_non_ready_status
                heartbeat_due = (now_mono - self._last_non_ready_log_ts) >= self._non_ready_heartbeat_sec
                if state_changed or heartbeat_due:
                    suppressed_before_log = self._suppressed_non_ready_polls
                    self._last_non_ready_status = status
                    self._last_non_ready_log_ts = now_mono
                    self._suppressed_non_ready_polls = 0
                    log_non_ready = True
                else:
                    self._suppressed_non_ready_polls += 1
            elif self._last_non_ready_status is not None:
                recovered_prev = self._last_non_ready_status
                recovered_suppressed = self._suppressed_non_ready_polls
                self._last_non_ready_status = None
                self._last_non_ready_log_ts = 0.0
                self._suppressed_non_ready_polls = 0
        if self._logger is None:
            return
        if recovered_prev is not None:
            self._logger.log_info(
                "poll",
                f"recovered_to_ready previous={recovered_prev.value} suppressed={recovered_suppressed}",
            )
        msg = (
            f"status={status.value} active={active_window or 'none'} "
            f"widgets={widgets_count} dur_ms={dur:.2f}"
        )
        if status != ProviderStatus.READY:
            if log_non_ready:
                if suppressed_before_log > 0:
                    msg += f" suppressed={suppressed_before_log}"
                self._logger.log_warning("poll", msg)
        elif is_slow:
            self._logger.log_warning("poll_slow", msg)
        else:
            self._logger.log_debug("poll", msg)

    def build_diagnostic_payload(
        self,
        snapshot: ProbeSnapshot | None,
        *,
        addon_version: str,
        controller_state: dict[str, Any],
        include_raw: bool = False,
    ) -> dict[str, Any]:
        """Build a strict-JSON, editbox-redacted diagnostic payload."""
        with self._lock:
            stats = {
                "polls_total": self._polls_total,
                "slow_polls_total": self._slow_polls_total,
                "actions_total": self._actions_total,
                "errors_total": self._errors_total,
                "last_poll_ms": round(self._last_poll_ms, 2),
                "max_poll_ms": round(self._max_poll_ms, 2),
            }
            recent_cmds = list(self._commands)
            recent_evts = list(self._events)

        log_path = (
            str(self._logger.log_file_path)
            if (self._logger is not None and self._logger.log_file_path is not None)
            else ""
        )
        snap_dict = (
            _redact_snapshot_dict(snapshot.to_dict(include_raw=include_raw))
            if snapshot is not None
            else None
        )
        payload: dict[str, Any] = {
            "session": {
                "captured_at": self._timestamp(),
                "addon_version": addon_version,
                "log_level": self.level_name,
                "log_file": log_path,
                "controller_state": controller_state,
            },
            "telemetry_stats": stats,
            "recent_commands": recent_cmds,
            "recent_events": recent_evts,
            "snapshot": snap_dict,
        }
        return sanitize_json_value(payload)
