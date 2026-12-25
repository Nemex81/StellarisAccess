"""NVDA AppModule router for StellarisAccess (<= 250 lines)."""

from __future__ import annotations

from pathlib import Path
import sys
import time

import api
import appModuleHandler
import gui
from logHandler import log
from NVDAObjects import NVDAObject
from scriptHandler import script
import wx

try:
    import keyboardHandler as _kb_handler
except Exception:
    _kb_handler = None

from .stellaris_core.controller import AccessibilityController
from .stellaris_core.speech_pipeline import SpeechPipeline
from .stellaris_core.version import ADDON_VERSION
from .stellaris_platform.action_executor import Win32ActionExecutor
from .stellaris_platform.nvda_speech import NvdaSpeechSink
from .stellaris_platform.oldgui_reader import OldGuiMemoryProvider
from .stellaris_platform.win32_memory_backend import Win32MemoryBackend

POLL_INTERVAL_MS = 200
SNAPSHOT_DIR = Path(__file__).resolve().parents[1] / "snapshots"


def _purge_submodules(*, force: bool = False) -> int:
    if not force and "unittest" in sys.modules:
        return 0
    keys = [k for k in list(sys.modules) if any(p in ("stellaris_core", "stellaris_platform") for p in k.split("."))]
    for key in keys:
        sys.modules.pop(key, None)
    return len(keys)


class _SilentMouseMoveOverlay(NVDAObject):
    """Suppress noisy displayModel mouseMove hooks on the Clausewitz canvas."""

    def event_mouseMove(self, x: int = 0, y: int = 0) -> None:
        return


class AppModule(appModuleHandler.AppModule):
    """Read-only native NVDA accessibility layer for Stellaris (pdx_oldgui)."""

    scriptCategory = "StellarisAccess"

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._pid = int(getattr(self, "processID", 0) or 0)
        self._fg_hwnd = 0
        self._has_app_focus = False
        self._sync_focus()
        self._backend = Win32MemoryBackend(process_name="stellaris.exe", pid=self._pid)
        self._provider = OldGuiMemoryProvider(reader=self._backend, include_raw=False, skip_hidden_subtrees=True)
        self._speech = SpeechPipeline(sink=NvdaSpeechSink())
        self._executor = Win32ActionExecutor(
            pid_getter=lambda: self._backend.get_process_id() or self._pid,
            hwnd_getter=lambda: self._fg_hwnd,
            nvda_key_sender=(
                (lambda key: _kb_handler.KeyboardInputGesture.fromName(key).send())
                if _kb_handler is not None
                else None
            ),
        )
        self._controller = AccessibilityController(
            provider=self._provider, executor=self._executor, speech=self._speech,
            on_log=lambda msg: log.info(f"StellarisAccess: {msg}"),
        )
        self._timer: wx.Timer | None = None
        self._timer_interval_ms = POLL_INTERVAL_MS
        self._fast_streak = 0
        self._init_timer()
        if self._has_app_focus:
            wx.CallAfter(self._safe_poll)
        log.info(f"StellarisAccess {ADDON_VERSION} loaded for PID {self._pid}")

    def _sync_focus(self) -> bool:
        try:
            fg = api.getForegroundObject()
            if fg is not None and int(getattr(fg, "processID", 0) or 0) == self._pid:
                self._fg_hwnd = int(getattr(fg, "windowHandle", 0) or self._fg_hwnd or 0)
                self._has_app_focus = True
                return True
        except Exception:
            pass
        return self._has_app_focus

    def _init_timer(self) -> None:
        try:
            parent = getattr(gui, "mainFrame", None)
            if parent is not None:
                self._timer = wx.Timer(parent)
                parent.Bind(wx.EVT_TIMER, lambda _evt: self._safe_poll(), self._timer)
                if self._has_app_focus:
                    self._start_timer()
        except Exception:
            log.warning("StellarisAccess: failed to initialize poll timer", exc_info=True)

    def _start_timer(self, *, reset: bool = False) -> None:
        if reset:
            self._timer_interval_ms = POLL_INTERVAL_MS
            self._fast_streak = 0
        if self._timer is not None and not self._timer.IsRunning():
            self._timer.Start(self._timer_interval_ms)

    def _stop_timer(self) -> None:
        if self._timer is not None and self._timer.IsRunning():
            self._timer.Stop()

    def _safe_poll(self) -> None:
        if not self._has_app_focus or not self._controller.enabled:
            return
        t0 = time.perf_counter()
        try:
            self._controller.poll_once()
        except Exception:
            log.error("StellarisAccess: poll error", exc_info=True)
            return
        elapsed = (time.perf_counter() - t0) * 1000.0
        new_iv = self._timer_interval_ms
        if elapsed > 150.0:
            self._fast_streak = 0
            new_iv = min(500, max(POLL_INTERVAL_MS, int(elapsed * 2.5)))
        elif elapsed < 90.0:
            self._fast_streak += 1
            if self._fast_streak >= 5:
                new_iv = POLL_INTERVAL_MS
        else:
            self._fast_streak = 0
        if self._timer is not None and new_iv != self._timer_interval_ms:
            self._timer_interval_ms = new_iv
            if self._timer.IsRunning():
                self._timer.Start(new_iv)

    def chooseNVDAObjectOverlayClasses(self, obj, clsList) -> None:
        clsList.insert(0, _SilentMouseMoveOverlay)

    def event_appGainFocus(self) -> None:
        self._has_app_focus = True
        self._sync_focus()
        self._start_timer(reset=True)
        wx.CallAfter(self._safe_poll)

    def event_gainFocus(self, obj, nextHandler) -> None:
        if not self._has_app_focus:
            self._has_app_focus = True
            self._fg_hwnd = int(getattr(obj, "windowHandle", 0) or self._fg_hwnd or 0)
            self._start_timer(reset=True)
        nextHandler()

    def event_appLoseFocus(self) -> None:
        self._has_app_focus = False
        self._stop_timer()

    def terminate(self) -> None:
        self._stop_timer()
        self._backend.close()
        super().terminate()

    def _handle_or_pass(self, gesture, fn, *, respect_edit: bool = True) -> None:
        if not self._controller.enabled:
            gesture.send()
            return
        if not self._has_app_focus and not self._sync_focus():
            gesture.send()
            return
        self._start_timer()
        if self._controller.navigation.current_view is None:
            self._controller.poll_once()
        if respect_edit and self._controller.is_editing_text():
            gesture.send()
            return
        fn()

    @script(description="Elemento precedente (ciclo sicuro)")
    def script_navPrev(self, gesture) -> None: self._handle_or_pass(gesture, self._controller.navigate_prev)
    @script(description="Elemento successivo (ciclo sicuro)")
    def script_navNext(self, gesture) -> None: self._handle_or_pass(gesture, self._controller.navigate_next)
    @script(description="Valore precedente sullo spinner o elemento precedente")
    def script_adjustPrev(self, gesture) -> None: self._handle_or_pass(gesture, self._controller.adjust_prev)
    @script(description="Valore successivo sullo spinner o elemento successivo")
    def script_adjustNext(self, gesture) -> None: self._handle_or_pass(gesture, self._controller.adjust_next)
    @script(description="Sezione successiva")
    def script_nextSection(self, gesture) -> None: self._handle_or_pass(gesture, self._controller.next_section)
    @script(description="Sezione precedente")
    def script_prevSection(self, gesture) -> None: self._handle_or_pass(gesture, self._controller.prev_section)
    @script(description="Attiva il controllo corrente")
    def script_activate(self, gesture) -> None: self._handle_or_pass(gesture, self._controller.activate_current, respect_edit=True)
    @script(description="Chiude la finestra secondaria con Escape")
    def script_goBack(self, gesture) -> None:
        if not self._controller.enabled or (not self._has_app_focus and not self._sync_focus()) or not self._controller.go_back():
            gesture.send()
    @script(description="Rilegge il controllo corrente")
    def script_readCurrent(self, gesture) -> None: self._handle_or_pass(gesture, self._controller.read_current, respect_edit=False)
    @script(description="Riepilogo finestra attiva")
    def script_readSummary(self, gesture) -> None: self._handle_or_pass(gesture, self._controller.read_summary, respect_edit=False)
    @script(description="Silenzio vocale immediato")
    def script_silence(self, gesture) -> None: self._controller.silence()
    @script(description="Aiuto comandi StellarisAccess")
    def script_help(self, gesture) -> None: self._controller.read_help()
    @script(description="Salva snapshot diagnostico JSON")
    def script_saveDiag(self, gesture) -> None: self._controller.save_diagnostic_snapshot(SNAPSHOT_DIR)
    @script(description="Attiva o sospende StellarisAccess")
    def script_toggleAddon(self, gesture) -> None: self._controller.toggle_enabled()

    __gestures = {
        "kb:upArrow": "navPrev", "kb:numpad8": "navPrev",
        "kb:downArrow": "navNext", "kb:numpad2": "navNext",
        "kb:leftArrow": "adjustPrev", "kb:numpad4": "adjustPrev",
        "kb:rightArrow": "adjustNext", "kb:numpad6": "adjustNext",
        "kb:tab": "nextSection", "kb:numpad9": "nextSection",
        "kb:shift+tab": "prevSection", "kb:numpad7": "prevSection",
        "kb:enter": "activate", "kb:numpadEnter": "activate", "kb:space": "activate",
        "kb:escape": "goBack", "kb:numpad5": "readCurrent", "kb:numpadDivide": "readSummary",
        "kb:numpadDelete": "silence", "kb:numpadDecimal": "silence",
        "kb:NVDA+h": "help", "kb:f1": "help",
        "kb:NVDA+shift+d": "saveDiag", "kb:NVDA+shift+s": "toggleAddon",
    }
