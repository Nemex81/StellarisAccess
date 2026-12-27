"""NVDA AppModule router for StellarisAccess (<= 250 lines)."""
from __future__ import annotations
import sys, time
import api, appModuleHandler, gui, wx
from logHandler import log
from NVDAObjects import NVDAObject
from scriptHandler import script
try: import keyboardHandler as _kb_handler
except Exception: _kb_handler = None
from .stellaris_core.controller import AccessibilityController
from .stellaris_core.speech_pipeline import SpeechPipeline
from .stellaris_core.version import ADDON_VERSION
from .stellaris_platform.action_executor import Win32ActionExecutor
from .stellaris_platform.bookmark_store import JsonBookmarkStore
from .stellaris_platform.galaxy_reader import GalaxyMemoryProvider
from .stellaris_platform.localisation_loader import StellarisLocalisationResolver
from .stellaris_platform.nvda_settings import bootstrap_settings_for_app, finalize_settings_for_app, open_settings_dialog_for_app, shutdown_settings_for_app
from .stellaris_platform.nvda_speech import NvdaSpeechSink
from .stellaris_platform.oldgui_reader import OldGuiMemoryProvider
from .stellaris_platform.quick_navigator_dialog import show_quick_navigator
from .stellaris_platform.runtime_logger import RuntimeFileLogger, resolve_diagnostics_dir
from .stellaris_platform.win32_memory_backend import Win32MemoryBackend

POLL_INTERVAL_MS = 200
DIAG_DIR = resolve_diagnostics_dir()
def _purge_submodules(*, force: bool = False) -> int:
    if not force and "unittest" in sys.modules: return 0
    keys = [k for k in list(sys.modules) if any(p in ("stellaris_core", "stellaris_platform") for p in k.split("."))]
    for key in keys: sys.modules.pop(key, None)
    return len(keys)
class _SilentMouseMoveOverlay(NVDAObject):
    def event_mouseMove(self, x: int = 0, y: int = 0) -> None: return
class AppModule(appModuleHandler.AppModule):
    """Read-only native NVDA accessibility layer for Stellaris (pdx_oldgui)."""
    scriptCategory = "StellarisAccess"
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._pid, self._fg_hwnd, self._has_app_focus, self._terminated = int(getattr(self, "processID", 0) or 0), 0, False, False
        self._sync_focus(); cur_settings = bootstrap_settings_for_app(self)
        self._logger = RuntimeFileLogger(default_level=cur_settings.log_level, use_config_file=False)
        self._backend = Win32MemoryBackend(process_name="stellaris.exe", pid=self._pid)
        self._loc = StellarisLocalisationResolver(exe_path_getter=self._backend.get_exe_path)
        self._provider = OldGuiMemoryProvider(reader=self._backend, include_raw=False, skip_hidden_subtrees=True, localisation=self._loc)
        self._speech_sink = NvdaSpeechSink(); self._speech = SpeechPipeline(sink=self._speech_sink)
        self._executor = Win32ActionExecutor(pid_getter=lambda: self._backend.get_process_id() or self._pid, hwnd_getter=lambda: self._fg_hwnd, viewport_getter=self._provider.last_viewport_size, nvda_key_sender=(lambda key: _kb_handler.KeyboardInputGesture.fromName(key).send()) if _kb_handler else None, async_mode=True, notify_fn=lambda fn, call_args: wx.CallAfter(fn, *call_args), on_action_done=self._on_async_action_done)
        self._galaxy_provider = GalaxyMemoryProvider(reader=self._backend, localisation=self._loc); self._bookmark_store = JsonBookmarkStore()
        self._controller = AccessibilityController(provider=self._provider, executor=self._executor, speech=self._speech, on_log=lambda msg: log.info(f"StellarisAccess: {msg}"), logger=self._logger, galaxy_provider=self._galaxy_provider, bookmark_store=self._bookmark_store, settings=cur_settings, on_setting_changed=self._on_setting_changed)
        self._timer, self._timer_window, self._timer_interval_ms, self._fast_streak = None, None, self._base_poll_interval_ms, 0
        finalize_settings_for_app(self, cur_settings); self._init_timer()
        if self._has_app_focus: wx.CallAfter(self._safe_poll)
        self._logger.log_info("lifecycle", f"StellarisAccess {ADDON_VERSION} loaded for PID {self._pid} level={self._logger.level_name}")
        log.info(f"StellarisAccess {ADDON_VERSION} loaded for PID {self._pid}")
    def _on_setting_changed(self, key: str, value: object) -> None:
        if not self._terminated: self._settings_mgr.update_field(key, value)
    def _on_async_action_done(self, ok: bool, reason: str) -> None:
        if not self._terminated and self._controller is not None: self._controller.on_async_action_done(ok, reason)
    def _sync_focus(self) -> bool:
        try:
            fg = api.getForegroundObject()
            if fg is not None and int(getattr(fg, "processID", 0) or 0) == self._pid: self._fg_hwnd, self._has_app_focus = int(getattr(fg, "windowHandle", 0) or self._fg_hwnd or 0), True; return True
        except Exception: pass
        return self._has_app_focus
    def _init_timer(self) -> None:
        if self._terminated or self._timer is not None: return
        if not wx.IsMainThread(): wx.CallAfter(self._init_timer); return
        try:
            parent = getattr(gui, "mainFrame", None)
            if parent is not None:
                self._timer_window, self._timer = parent, wx.Timer(parent)
                parent.Bind(wx.EVT_TIMER, self._on_timer, self._timer)
                if self._has_app_focus: self._start_timer()
        except Exception: log.warning("StellarisAccess: failed to initialize poll timer", exc_info=True)
    def _on_timer(self, _evt) -> None: self._safe_poll()
    def _start_timer(self, *, reset: bool = False) -> None:
        if self._terminated: return
        if not wx.IsMainThread(): wx.CallAfter(self._start_timer, reset=reset); return
        if self._timer is None: self._init_timer()
        if reset: self._timer_interval_ms, self._fast_streak = self._base_poll_interval_ms, 0
        if self._timer is not None and not self._timer.IsRunning(): self._timer.Start(self._timer_interval_ms)
    def _stop_timer(self) -> None:
        if not wx.IsMainThread(): wx.CallAfter(self._stop_timer); return
        if self._timer is not None and self._timer.IsRunning(): self._timer.Stop()
    def _safe_poll(self) -> None:
        if self._terminated or not self._has_app_focus or not self._controller.enabled: return
        t0 = time.perf_counter()
        try: self._controller.poll_once()
        except Exception:
            self._logger.log_error("poll", "poll error", exc_info=True); log.error("StellarisAccess: poll error", exc_info=True); return
        elapsed, new_iv = (time.perf_counter() - t0) * 1000.0, self._timer_interval_ms
        if elapsed > 150.0: self._fast_streak, new_iv = 0, min(500, max(self._base_poll_interval_ms, int(elapsed * 2.5)))
        elif elapsed < 90.0:
            self._fast_streak += 1
            if self._fast_streak >= 5: new_iv = self._base_poll_interval_ms
        else: self._fast_streak = 0
        if self._timer is not None and new_iv != self._timer_interval_ms:
            self._timer_interval_ms = new_iv
            if self._timer.IsRunning(): self._timer.Start(new_iv)
    def chooseNVDAObjectOverlayClasses(self, obj, clsList) -> None: clsList.insert(0, _SilentMouseMoveOverlay)
    def event_appGainFocus(self) -> None:
        self._has_app_focus = True; self._sync_focus(); self._start_timer(reset=True); wx.CallAfter(self._safe_poll); wx.CallAfter(self._controller.park_cursor_if_on_edge)
    def event_foreground(self, obj, nextHandler) -> None:
        self._has_app_focus = True; fg_hwnd = int(getattr(obj, "windowHandle", 0) or 0)
        if fg_hwnd > 0: self._fg_hwnd = fg_hwnd
        if self._controller.enabled: self._start_timer(reset=True); wx.CallAfter(self._safe_poll); wx.CallAfter(self._controller.park_cursor_if_on_edge)
        nextHandler()
    def event_gainFocus(self, obj, nextHandler) -> None:
        if not self._has_app_focus: self._has_app_focus, self._fg_hwnd = True, int(getattr(obj, "windowHandle", 0) or self._fg_hwnd or 0); self._start_timer(reset=True)
        nextHandler()
    def event_appLoseFocus(self) -> None: self._has_app_focus = False; self._stop_timer()
    def event_mouseMove(self, obj, nextHandler, x: int = 0, y: int = 0) -> None: return
    def terminate(self) -> None:
        self._terminated = True; self._stop_timer(); shutdown_settings_for_app(self)
        if self._timer_window is not None and self._timer is not None:
            try: self._timer_window.Unbind(wx.EVT_TIMER, source=self._timer)
            except Exception: pass
        self._timer = self._timer_window = None; self._executor.close(); self._backend.close()
        self._logger.log_info("lifecycle", f"StellarisAccess terminating for PID {self._pid}"); self._logger.close()
        super().terminate()
        try: _purge_submodules()
        except Exception: pass
    def _handle_or_pass(self, gesture, fn, *, respect_edit: bool = True, nav_ready: bool = False) -> None:
        if not self._controller.enabled: gesture.send(); return
        self._has_app_focus = True; self._sync_focus(); self._start_timer()
        if nav_ready:
            if not self._controller.ensure_view_ready(): return
        elif self._controller.navigation.current_view is None: self._controller.poll_once()
        if respect_edit and self._controller.is_editing_text(): gesture.send(); return
        fn()
    def _handle_slot(self, g, *, save: bool) -> None:
        key = str(getattr(g, "mainKeyName", ""))
        if key and key[-1].isdigit() and 1 <= int(key[-1]) <= 9: self._handle_or_pass(g, lambda: self._controller.handle_bookmark_slot(int(key[-1]), save=save), respect_edit=False)
    @script(gestures=["kb:upArrow", "kb:numpad8"], description="Elemento precedente (ciclo sicuro)")
    def script_navPrev(self, g) -> None: self._handle_or_pass(g, self._controller.navigate_prev, nav_ready=True)
    @script(gestures=["kb:downArrow", "kb:numpad2"], description="Elemento successivo (ciclo sicuro)")
    def script_navNext(self, g) -> None: self._handle_or_pass(g, self._controller.navigate_next, nav_ready=True)
    @script(gestures=["kb:home", "kb:end"], description="Prima o ultima voce della schermata")
    def script_navEdge(self, g) -> None:
        fn = self._controller.navigate_first if str(getattr(g, "mainKeyName", "")).lower() == "home" else self._controller.navigate_last
        self._handle_or_pass(g, fn, respect_edit=True, nav_ready=True)
    @script(gestures=["kb:leftArrow", "kb:numpad4"], description="Valore precedente o elemento precedente")
    def script_adjustPrev(self, g) -> None: self._handle_or_pass(g, self._controller.adjust_prev, nav_ready=True)
    @script(gestures=["kb:rightArrow", "kb:numpad6"], description="Valore successivo o elemento successivo")
    def script_adjustNext(self, g) -> None: self._handle_or_pass(g, self._controller.adjust_next, nav_ready=True)
    @script(gestures=["kb:pageDown", "kb:shift+leftArrow"], description="Regolazione rapida indietro o salto di 5 voci")
    def script_adjustCoarsePrev(self, g) -> None: self._handle_or_pass(g, self._controller.adjust_coarse_prev, nav_ready=True)
    @script(gestures=["kb:pageUp", "kb:shift+rightArrow"], description="Regolazione rapida avanti o salto di 5 voci")
    def script_adjustCoarseNext(self, g) -> None: self._handle_or_pass(g, self._controller.adjust_coarse_next, nav_ready=True)
    @script(gestures=["kb:tab", "kb:numpad9"], description="Sezione successiva")
    def script_nextSection(self, g) -> None: self._handle_or_pass(g, self._controller.next_section, nav_ready=True)
    @script(gestures=["kb:shift+tab", "kb:numpad7"], description="Sezione precedente")
    def script_prevSection(self, g) -> None: self._handle_or_pass(g, self._controller.prev_section, nav_ready=True)
    @script(gestures=["kb:enter", "kb:numpadEnter", "kb:space"], description="Attiva controllo (Spazio pausa in partita)")
    def script_activate(self, g) -> None:
        if str(getattr(g, "mainKeyName", "")).lower() == "space" and self._controller.should_passthrough_space(): g.send(); return
        self._handle_or_pass(g, self._controller.activate_current, respect_edit=True)
    @script(gestures=["kb:alt+t", "kb:NVDA+shift+t"], description="Legge data, pausa e velocità in partita")
    def script_readHudTime(self, g) -> None: self._handle_or_pass(g, self._controller.read_hud_time, respect_edit=False)
    @script(gestures=["kb:alt+r", "kb:NVDA+shift+r"], description="Legge risorse principali in partita")
    def script_readHudResources(self, g) -> None: self._handle_or_pass(g, self._controller.read_hud_resources, respect_edit=False)
    @script(gestures=["kb:alt+a", "kb:NVDA+shift+a"], description="Legge avvisi e notifiche attive")
    def script_readHudAlerts(self, g) -> None: self._handle_or_pass(g, self._controller.read_hud_alerts, respect_edit=False)
    @script(gestures=["kb:alt+g", "kb:NVDA+shift+g"], description="Apre o chiude Atlante Galattico Dinamico")
    def script_toggleAtlas(self, g) -> None: self._handle_or_pass(g, self._controller.toggle_galaxy_atlas, respect_edit=False)
    @script(gestures=["kb:alt+shift+b", "kb:NVDA+shift+b"], description="Apre o chiude Segnalibri Galattici")
    def script_toggleBookmarks(self, g) -> None: self._handle_or_pass(g, self._controller.toggle_bookmarks_view, respect_edit=False)
    @script(gestures=["kb:alt+b", "kb:NVDA+alt+b"], description="Apre o chiude Corpi Celesti nel sistema attivo")
    def script_toggleSystemBodies(self, g) -> None: self._handle_or_pass(g, self._controller.toggle_system_bodies_view, respect_edit=False)
    @script(gestures=[f"kb:control+numpad{i}" for i in range(1, 10)], description="Apre sistema dello slot segnalibro")
    def script_bookmarkJump(self, g) -> None: self._handle_slot(g, save=False)
    @script(gestures=[f"kb:control+shift+numpad{i}" for i in range(1, 10)], description="Salva sistema nello slot segnalibro")
    def script_bookmarkSave(self, g) -> None: self._handle_slot(g, save=True)
    @script(gestures=["kb:alt+o", "kb:NVDA+shift+o"], description="Passa tra HUD e Outliner virtualizzato")
    def script_toggleOutliner(self, g) -> None: self._handle_or_pass(g, self._controller.toggle_outliner_mode, respect_edit=False)
    @script(gestures=["kb:alt+k", "kb:NVDA+shift+k"], description="Apre o chiude Ricerca Scientifica")
    def script_openTechnology(self, g) -> None: self._handle_or_pass(g, self._controller.open_technology_view, respect_edit=False)
    @script(gestures=["kb:alt+m", "kb:NVDA+shift+m"], description="Apre o chiude Mercato Interno")
    def script_openMarket(self, g) -> None: self._handle_or_pass(g, self._controller.open_market_view, respect_edit=False)
    @script(gestures=["kb:alt+i", "kb:NVDA+shift+i"], description="Legge Bilancio Imperiale")
    def script_readBudget(self, g) -> None: self._handle_or_pass(g, self._controller.read_empire_budget, respect_edit=False)
    @script(gestures=["kb:alt+f", "kb:NVDA+shift+f"], description="Apre o chiude Ricerca Rapida Sistemi")
    def script_openGotobox(self, g) -> None: self._handle_or_pass(g, self._controller.open_gotobox, respect_edit=False)
    @script(gestures=["kb:alt+v", "kb:NVDA+shift+v"], description="Apre o chiude Gestore Flotte")
    def script_openFleetManager(self, g) -> None: self._handle_or_pass(g, self._controller.open_fleet_manager_view, respect_edit=False)
    @script(gestures=["kb:alt+p", "kb:NVDA+shift+p"], description="Apre o chiude Pianificatore Espansione")
    def script_openExpansionPlanner(self, g) -> None: self._handle_or_pass(g, self._controller.open_expansion_planner_view, respect_edit=False)
    @script(gestures=["kb:alt+c", "kb:NVDA+shift+c"], description="Legge stato combattimenti e flotte")
    def script_readCombatStatus(self, g) -> None: self._handle_or_pass(g, self._controller.read_combat_status, respect_edit=False)
    @script(gestures=["kb:alt+u", "kb:NVDA+shift+u"], description="Apre o chiude Menu Impero e Diplomazia")
    def script_toggleEmpireMenu(self, g) -> None: self._handle_or_pass(g, self._controller.toggle_empire_menu, respect_edit=False)
    @script(gestures=["kb:alt+j", "kb:NVDA+shift+j"], description="Apre o chiude Governo e Consiglio")
    def script_openGovernment(self, g) -> None: self._handle_or_pass(g, self._controller.open_government_view, respect_edit=False)
    @script(gestures=["kb:alt+w", "kb:NVDA+shift+w"], description="Legge stato diplomazia e guerre attive")
    def script_readDiplomacyWar(self, g) -> None: self._handle_or_pass(g, self._controller.read_diplomacy_war_status, respect_edit=False)
    @script(gestures=["kb:alt+q", "kb:NVDA+shift+q"], description="Legge stato e coda ordini flotta selezionata")
    def script_readFleetOrders(self, g) -> None: self._handle_or_pass(g, self._controller.read_fleet_orders, respect_edit=False)
    @script(gestures=["kb:alt+shift+enter", "kb:alt+shift+numpadEnter", "kb:control+shift+enter", "kb:control+shift+numpadEnter"], description="Apre Menu Ordini su corpo celeste o centro mappa")
    def script_mapCenterOrder(self, g) -> None: self._handle_or_pass(g, self._controller.issue_map_center_order, respect_edit=False)
    @script(gestures=["kb:applications", "kb:shift+f10"], description="Clic destro sul controllo corrente")
    def script_rightClickCurrent(self, g) -> None: self._handle_or_pass(g, self._controller.right_click_current, respect_edit=False)
    @script(gestures=["kb:alt+pageUp", "kb:alt+pageDown"], description="Scorre elenco attivo in alto o in basso")
    def script_scrollList(self, g) -> None: self._handle_or_pass(g, lambda: self._controller.scroll_current_list(-1 if str(getattr(g, "mainKeyName", "")).lower() == "pageup" else 1), respect_edit=False)
    @script(gesture="kb:escape", description="Chiude aiuto, Outliner o finestra secondaria con Escape")
    def script_goBack(self, g) -> None:
        if not self._controller.enabled: g.send(); return
        self._has_app_focus = True; self._sync_focus(); self._start_timer()
        if self._controller.navigation.current_view is None: self._controller.poll_once()
        if not self._controller.go_back(): g.send()
    @script(gesture="kb:numpad5", description="Rilegge il controllo corrente")
    def script_readCurrent(self, g) -> None: self._handle_or_pass(g, self._controller.read_current, respect_edit=False)
    @script(gestures=["kb:NVDA+d", "kb:alt+shift+d", "kb:numpadMultiply"], description="Legge il suggerimento nativo (tooltip) del controllo corrente")
    def script_readTooltip(self, g) -> None: self._handle_or_pass(g, self._controller.read_current_tooltip, respect_edit=False)
    @script(gestures=["kb:alt+shift+p", "kb:NVDA+alt+p"], description="Sposta il cursore fuori area e chiude i tooltip")
    def script_parkCursor(self, g) -> None: self._handle_or_pass(g, self._controller.park_cursor, respect_edit=False)
    @script(gesture="kb:NVDA+tab", description="Dove sono: finestra, sezione e controllo corrente")
    def script_whereAmI(self, g) -> None: self._handle_or_pass(g, self._controller.read_where_am_i, respect_edit=False)
    @script(gesture="kb:numpadDivide", description="Riepilogo finestra attiva")
    def script_readSummary(self, g) -> None: self._handle_or_pass(g, self._controller.read_summary, respect_edit=False)
    @script(gestures=["kb:numpadDelete", "kb:numpadDecimal"], description="Silenzio vocale immediato")
    def script_silence(self, g) -> None: self._controller.silence()
    @script(gestures=["kb:alt+shift+n", "kb:NVDA+shift+n"], description="Apre Navigatore Rapido ricercabile")
    def script_quickNavigator(self, g) -> None: self._handle_or_pass(g, lambda: self._open_quick_nav(), respect_edit=False, nav_ready=True)
    def _open_quick_nav(self) -> None:
        v, parent = self._controller.navigation.current_view, getattr(gui, "mainFrame", None)
        if v is not None and parent is not None: wx.CallAfter(show_quick_navigator, parent, v, self._controller.jump_to_item_index)
    @script(gesture="kb:alt+shift+f", description="Alterna profilo verbosità annunci automatici")
    def script_cycleVerbosity(self, g) -> None: self._handle_or_pass(g, self._controller.cycle_feed_verbosity, respect_edit=False)
    @script(gestures=["kb:control+alt+pageUp", "kb:control+alt+pageDown", "kb:control+alt+home", "kb:control+alt+end"], description="Scorre cronologia annunci")
    def script_historyNav(self, g) -> None: self._handle_or_pass(g, lambda: self._controller.navigate_history({"pageup": "prev", "pagedown": "next", "home": "first", "end": "last"}.get(str(getattr(g, "mainKeyName", "")).lower(), "last")), respect_edit=False)
    @script(gestures=["kb:NVDA+h", "kb:alt+h"], description="Apre o chiude Aiuto Generale StellarisAccess")
    def script_help(self, g) -> None: self._controller.toggle_global_help()
    @script(gestures=["kb:alt+shift+h", "kb:NVDA+shift+h"], description="Apre o chiude Aiuto Contestuale")
    def script_contextHelp(self, g) -> None: self._controller.toggle_context_help()
    @script(gestures=["kb:alt+shift+l", "kb:NVDA+shift+l"], description="Alterna registro diagnostico Leggero o Dettagliato")
    def script_toggleLogLevel(self, g) -> None: self._controller.toggle_log_level()
    @script(gesture="kb:NVDA+shift+s", description="Stato StellarisAccess e finestra attiva")
    def script_reportStatus(self, g) -> None: self._speech.say(self._controller.get_status_text(), interrupt=True)
    @script(gesture="kb:NVDA+shift+d", description="Salva segnalazione diagnostica JSON")
    def script_saveDiag(self, g) -> None: self._controller.save_diagnostic_snapshot(DIAG_DIR)
    @script(gestures=["kb:alt+shift+s", "kb:NVDA+alt+shift+s"], description="Apre finestra impostazioni StellarisAccess")
    def script_openSettings(self, g) -> None: open_settings_dialog_for_app(self)
    @script(gesture="kb:NVDA+shift+e", description="Attiva o sospende StellarisAccess")
    def script_toggleAddon(self, g) -> None: self._controller.toggle_enabled()
