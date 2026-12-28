"""Deduplicating speech pipeline decoupled from NVDA APIs."""

from __future__ import annotations

from collections import deque
import time
from typing import Callable, Protocol

from .speech_priority import SpeechItem, SpeechPriority


class SpeechSink(Protocol):
    """Minimal speech and earcon sink implemented by the platform layer."""

    def speak(self, text: str, interrupt: bool = True) -> None: ...

    def cancel(self) -> None: ...

    def tone(self, hz: float, duration_ms: int, volume: int = 28) -> None: ...


class SpeechPipeline:
    """Prioritizes, deduplicates, and records announcements before emission."""

    def __init__(
        self,
        sink: SpeechSink,
        clock: Callable[[], float] = time.monotonic,
        dedup_window_sec: float = 0.6,
        history_size: int = 20,
    ) -> None:
        self._sink = sink
        self._clock = clock
        self._dedup_window_sec = max(0.0, float(dedup_window_sec))
        self._last_key: str = ""
        self._last_ts: float = -1e9
        self._history: deque[SpeechItem] = deque(maxlen=max(1, int(history_size)))

    @property
    def history(self) -> tuple[SpeechItem, ...]:
        return tuple(self._history)

    def say(
        self,
        text: str,
        priority: SpeechPriority = SpeechPriority.NAVIGATION,
        interrupt: bool = True,
        dedup_key: str = "",
    ) -> bool:
        if interrupt:
            self.cancel_delayed()
        msg = (text or "").strip()
        if not msg:
            return False
        now = float(self._clock())
        key = dedup_key if dedup_key else f"{priority.name}:{msg}"
        is_forced_user_event = (
            priority in (SpeechPriority.CRITICAL, SpeechPriority.USER_ACTION)
            and not dedup_key
        )
        if (
            not is_forced_user_event
            and key == self._last_key
            and (now - self._last_ts) < self._dedup_window_sec
        ):
            return False

        self._last_key = key
        self._last_ts = now
        item = SpeechItem(
            text=msg,
            priority=priority,
            interrupt=bool(interrupt),
            dedup_key=key,
            timestamp=now,
        )
        self._history.append(item)
        self._sink.speak(msg, interrupt=bool(interrupt))
        return True

    def schedule_delayed(self, delay_ms: int, callback: Callable[[], None]) -> None:
        fn = getattr(self._sink, "schedule_delayed", None)
        if callable(fn):
            fn(int(delay_ms), callback)

    def cancel_delayed(self) -> None:
        fn = getattr(self._sink, "cancel_delayed", None)
        if callable(fn):
            fn()

    def say_delayed_hint(self, text: str) -> bool:
        """Speak a non-interrupting control hint without polluting dedup or history."""
        msg = (text or "").strip()
        if not msg:
            return False
        try:
            self._sink.speak(msg, interrupt=False, coalesce_braille=True)
        except TypeError:
            self._sink.speak(msg, interrupt=False)
        return True

    def silence(self) -> None:
        self.cancel_delayed()
        self._sink.cancel()

    def beep(self, hz: float, duration_ms: int, volume: int = 28) -> None:
        self._sink.tone(hz, duration_ms, volume=volume)
