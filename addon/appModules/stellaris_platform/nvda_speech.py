"""NVDA native speech, braille, and volume-capped earcon sink."""

from __future__ import annotations

import time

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

    def _emit_braille(self, msg: str, interrupt: bool) -> None:
        if _nvda_braille is None:
            return
        handler = getattr(_nvda_braille, "handler", None)
        if handler is None or not getattr(handler, "enabled", False):
            return
        if _is_braille_speech_mode():
            return
        now = time.monotonic()
        if (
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

    def speak(self, text: str, interrupt: bool = True) -> None:
        msg = (text or "").strip()
        if not msg:
            return
        self._emit_braille(msg, interrupt=interrupt)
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

    def cancel(self) -> None:
        if _nvda_speech is not None:
            try:
                _nvda_speech.cancelSpeech()
            except Exception:
                pass

    def tone(self, hz: float, duration_ms: int, volume: int = 28) -> None:
        if _nvda_tones is None:
            return
        safe_vol = max(5, min(int(volume), self.MAX_EARCON_VOLUME))
        try:
            _nvda_tones.beep(float(hz), int(duration_ms), left=safe_vol, right=safe_vol)
        except Exception:
            pass
