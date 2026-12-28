"""NVDA native speech, braille, and volume-capped earcon sink."""

from __future__ import annotations

import time
from typing import Callable

try:
    import speech as _nvda_speech
except Exception:
    _nvda_speech = None

try:
    import braille as _nvda_braille
except Exception:
    _nvda_braille = None

try:
    import config as _nvda_config
except Exception:
    _nvda_config = None

try:
    import gui as _nvda_gui
except Exception:
    _nvda_gui = None

try:
    import wx as _nvda_wx
except Exception:
    _nvda_wx = None

try:
    import ui as _nvda_ui
except Exception:
    _nvda_ui = None

try:
    import tones as _nvda_tones
except Exception:
    _nvda_tones = None


def _is_braille_speech_mode() -> bool:
    if _nvda_config is None or _nvda_braille is None:
        return False
    try:
        mode = _nvda_config.conf.get("braille", {}).get("mode")
        braille_mode_cls = getattr(_nvda_braille, "BrailleMode", None)
        if braille_mode_cls is not None and mode is not None:
            speech_mode = getattr(braille_mode_cls, "SPEECH_OUTPUT", None)
            if speech_mode is not None and mode == speech_mode:
                return True
            if str(mode).lower().endswith("speech_output"):
                return True
    except Exception:
        return False
    return False


class NvdaSpeechSink:
    """SpeechSink adapter over NVDA speech/braille/ui/tones with volume capped <= 40."""

    MAX_EARCON_VOLUME = 40
    BRAILLE_COALESCE_SEC = 0.25

    def __init__(self) -> None:
        self._last_braille_ts: float = 0.0
        self._last_braille_text: str = ""
        self._earcons_enabled: bool = True
        self._earcon_volume: int = 25
        self._braille_enabled: bool = True
        self._hint_timer = None
        self._hint_timer_window = None
        self._pending_hint_cb: Callable[[], None] | None = None
        self._hint_gen: int = 0
        self._closed: bool = False

    def configure(
        self,
        *,
        earcons_enabled: bool | None = None,
        earcon_volume: int | None = None,
        braille_enabled: bool | None = None,
    ) -> None:
        """Update live earcon and braille output settings safely."""
        if earcons_enabled is not None:
            self._earcons_enabled = bool(earcons_enabled)
        if earcon_volume is not None:
            self._earcon_volume = max(5, min(self.MAX_EARCON_VOLUME, int(earcon_volume)))
        if braille_enabled is not None:
            self._braille_enabled = bool(braille_enabled)

    def _emit_braille(self, msg: str, interrupt: bool, *, coalesce_braille: bool = False) -> None:
        if not self._braille_enabled:
            return
        if _nvda_braille is None:
            return
        handler = getattr(_nvda_braille, "handler", None)
        if handler is None or not getattr(handler, "enabled", False):
            return
        if _is_braille_speech_mode():
            return
        now = time.monotonic()
        if coalesce_braille and self._last_braille_text:
            if msg == self._last_braille_text or self._last_braille_text.endswith(msg):
                out_txt = self._last_braille_text
            else:
                out_txt = f"{self._last_braille_text}, {msg}"
        elif (
            interrupt
            or not self._last_braille_text
            or (now - self._last_braille_ts) > self.BRAILLE_COALESCE_SEC
        ):
            out_txt = msg
        elif msg == self._last_braille_text or msg in self._last_braille_text.split(", "):
            out_txt = self._last_braille_text
        else:
            out_txt = f"{self._last_braille_text}, {msg}"
        self._last_braille_text = out_txt
        self._last_braille_ts = now
        try:
            handler.message(out_txt)
        except Exception:
            pass

    def speak(self, text: str, interrupt: bool = True, *, coalesce_braille: bool = False) -> None:
        msg = (text or "").strip()
        if not msg:
            return
        self._emit_braille(msg, interrupt=interrupt, coalesce_braille=coalesce_braille)
        if _nvda_speech is not None:
            try:
                if interrupt:
                    _nvda_speech.cancelSpeech()
                _nvda_speech.speakMessage(msg)
                return
            except Exception:
                pass
        if _nvda_ui is not None:
            try:
                _nvda_ui.message(msg)
            except Exception:
                pass

    def _ensure_hint_timer(self) -> bool:
        if self._closed or _nvda_wx is None or _nvda_gui is None:
            return False
        if self._hint_timer is not None:
            return True
        parent = getattr(_nvda_gui, "mainFrame", None)
        if parent is None:
            return False
        try:
            timer = _nvda_wx.Timer(parent)
            parent.Bind(_nvda_wx.EVT_TIMER, self._on_hint_timer, timer)
            self._hint_timer_window = parent
            self._hint_timer = timer
            return True
        except Exception:
            return False

    def _on_hint_timer(self, _evt) -> None:
        if self._closed:
            return
        cb = self._pending_hint_cb
        self._pending_hint_cb = None
        if callable(cb):
            try:
                cb()
            except Exception:
                pass

    def schedule_delayed(self, delay_ms: int, callback: Callable[[], None]) -> None:
        """Schedule a single reusable one-shot wx.Timer callback on the NVDA main thread."""
        if self._closed or not callable(callback):
            return
        if _nvda_wx is None or not hasattr(_nvda_wx, "IsMainThread"):
            return
        delay = max(50, int(delay_ms))
        self._hint_gen += 1
        gen = self._hint_gen

        def _arm() -> None:
            if self._closed or gen != self._hint_gen:
                return
            self._pending_hint_cb = callback
            if self._ensure_hint_timer() and self._hint_timer is not None:
                try:
                    self._hint_timer.Start(delay, _nvda_wx.TIMER_ONE_SHOT)
                except Exception:
                    self._pending_hint_cb = None

        if _nvda_wx.IsMainThread():
            _arm()
        else:
            _nvda_wx.CallAfter(_arm)

    def cancel_delayed(self) -> None:
        """Cancel any pending delayed hint timer immediately."""
        self._hint_gen += 1
        self._pending_hint_cb = None
        timer = self._hint_timer
        if timer is None:
            return

        def _stop() -> None:
            try:
                if timer.IsRunning():
                    timer.Stop()
            except Exception:
                pass

        if _nvda_wx is not None and hasattr(_nvda_wx, "IsMainThread") and not _nvda_wx.IsMainThread():
            _nvda_wx.CallAfter(_stop)
        else:
            _stop()

    def close(self) -> None:
        """Stop and unbind the reusable hint timer cleanly before AppModule termination."""
        self._closed = True
        self._hint_gen += 1
        self._pending_hint_cb = None
        win = self._hint_timer_window
        timer = self._hint_timer
        self._hint_timer_window = None
        self._hint_timer = None
        if timer is not None:
            try:
                if timer.IsRunning():
                    timer.Stop()
            except Exception:
                pass
            if win is not None and _nvda_wx is not None:
                try:
                    win.Unbind(_nvda_wx.EVT_TIMER, source=timer)
                except Exception:
                    pass

    def cancel(self) -> None:
        if _nvda_speech is not None:
            try:
                _nvda_speech.cancelSpeech()
            except Exception:
                pass

    def tone(self, hz: float, duration_ms: int, volume: int = 28) -> None:
        if not self._earcons_enabled or _nvda_tones is None:
            return
        scaled = round(int(volume) * self._earcon_volume / 25.0)
        safe_vol = max(5, min(self.MAX_EARCON_VOLUME, int(scaled)))
        try:
            _nvda_tones.beep(float(hz), int(duration_ms), left=safe_vol, right=safe_vol)
        except Exception:
            pass
