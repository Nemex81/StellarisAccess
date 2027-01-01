"""NVDA AppModule router for StellarisAccess (<= 250 lines)."""
from __future__ import annotations
import sys, time, api, appModuleHandler, gui, wx
from logHandler import log; from NVDAObjects import NVDAObject; from scriptHandler import script
try: import keyboardHandler as _kb_handler
except Exception: _kb_handler = None
try: import addonHandler as _addon_handler; _addon_handler.initTranslation()
except Exception: pass
if "_" not in globals(): _ = lambda s: s
from .stellaris_core.controller import AccessibilityController; from .stellaris_core.overlay_flow import notify_console_nav_passthrough; from .stellaris_core.speech_pipeline import SpeechPipeline; from .stellaris_core.version import ADDON_VERSION
from .stellaris_platform.action_executor import Win32ActionExecutor; from .stellaris_platform.bookmark_store import JsonBookmarkStore; from .stellaris_platform.galaxy_reader import GalaxyMemoryProvider; from .stellaris_platform.localisation_loader import StellarisLocalisationResolver; from .stellaris_platform.numpad_keymap import NUMPAD_GESTURE_MAP, is_numlock_on, is_numpad_gesture
from .stellaris_platform.nvda_settings import bootstrap_settings_for_app, finalize_settings_for_app, open_settings_dialog_for_app, shutdown_settings_for_app; from .stellaris_platform.nvda_speech import NvdaSpeechSink; from .stellaris_platform.oldgui_reader import OldGuiMemoryProvider; from .stellaris_platform.quick_navigator_dialog import show_quick_navigator; from .stellaris_platform.runtime_logger import RuntimeFileLogger, resolve_diagnostics_dir; from .stellaris_platform.win32_memory_backend import Win32MemoryBackend
POLL_INTERVAL_MS, DIAG_DIR = 200, resolve_diagnostics_dir()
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
    def getScript(self, gesture): return None if (is_numpad_gesture(gesture) and not is_numlock_on()) else super().getScript(gesture)
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs); self.bindGestures(NUMPAD_GESTURE_MAP)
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
    def _on_setting_changed(self, key: str, value: object) -> None: (self._settings_mgr.update_field(key, value) if not self._terminated else None)
    def _on_async_action_done(self, ok: bool, reason: str) -> None: (self._controller.on_async_action_done(ok, reason) if (not self._terminated and self._controller is not None) else None)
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
        if elapsed > 120.0: self._fast_streak, new_iv = 0, min(650, max(self._base_poll_interval_ms, int(elapsed * 3.0)))
        elif elapsed < 85.0:
            self._fast_streak += 1
            if self._fast_streak >= 6: new_iv = self._base_poll_interval_ms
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
    def event_appLoseFocus(self) -> None: self._has_app_focus = False; self._controller.cancel_pending_hint(); self._stop_timer()
    def event_mouseMove(self, obj, nextHandler, x: int = 0, y: int = 0) -> None: return
    def terminate(self) -> None:
        self._terminated = True; self._stop_timer(); self._controller.cancel_pending_hint(); self._speech_sink.close(); shutdown_settings_for_app(self)
        if self._timer_window is not None and self._timer is not None:
            try: self._timer_window.Unbind(wx.EVT_TIMER, source=self._timer)
            except Exception: pass
        self._timer = self._timer_window = None; self._executor.close(); self._backend.close()
        self._logger.log_info("lifecycle", f"StellarisAccess terminating for PID {self._pid}"); self._logger.close()
        super().terminate()
        try: _purge_submodules()
        except Exception: pass
    def _handle_or_pass(self, gesture, fn, *, respect_edit: bool = True, nav_ready: bool = False, allow_gotobox_nav: bool = False) -> None:
        if not self._controller.enabled: gesture.send(); return
        self._has_app_focus = True; self._sync_focus(); self._start_timer()
        if nav_ready:
            if not self._controller.ensure_view_ready(): return
        elif self._controller.navigation.current_view is None: self._controller.poll_once()
        if respect_edit and self._controller.is_editing_text(allow_gotobox_nav=allow_gotobox_nav):
            if self._controller._last_console_open: notify_console_nav_passthrough(self._controller)
            gesture.send(); return
        fn()
    def _handle_slot(self, g, *, save: bool) -> None:
        key = str(getattr(g, "mainKeyName", ""))
        if key and key[-1].isdigit() and 1 <= int(key[-1]) <= 9: self._handle_or_pass(g, lambda: self._controller.handle_bookmark_slot(int(key[-1]), save=save), respect_edit=False)
    @script(gesture="kb:upArrow", description=_("Previous item (safe loop)"))
    def script_navPrev(self, g) -> None: self._handle_or_pass(g, self._controller.navigate_prev, nav_ready=True, allow_gotobox_nav=True)
    @script(gesture="kb:downArrow", description=_("Next item (safe loop)"))
    def script_navNext(self, g) -> None: self._handle_or_pass(g, self._controller.navigate_next, nav_ready=True, allow_gotobox_nav=True)
    @script(gestures=["kb:home", "kb:end"], description=_("First or last item on screen"))
    def script_navEdge(self, g) -> None: self._handle_or_pass(g, self._controller.navigate_first if str(getattr(g, "mainKeyName", "")).lower() in ("home", "numlocknumpad7", "numpad7") else self._controller.navigate_last, respect_edit=True, nav_ready=True)
    @script(gesture="kb:leftArrow", description=_("Previous value or item"))
    def script_adjustPrev(self, g) -> None: self._handle_or_pass(g, self._controller.adjust_prev, nav_ready=True)
    @script(gesture="kb:rightArrow", description=_("Next value or item"))
    def script_adjustNext(self, g) -> None: self._handle_or_pass(g, self._controller.adjust_next, nav_ready=True)
    @script(gestures=["kb:pageDown", "kb:shift+leftArrow"], description=_("Fast adjust back or jump 5 items"))
    def script_adjustCoarsePrev(self, g) -> None: self._handle_or_pass(g, self._controller.adjust_coarse_prev, nav_ready=True)
    @script(gestures=["kb:pageUp", "kb:shift+rightArrow"], description=_("Fast adjust forward or jump 5 items"))
    def script_adjustCoarseNext(self, g) -> None: self._handle_or_pass(g, self._controller.adjust_coarse_next, nav_ready=True)
    @script(gesture="kb:tab", description=_("Next section"))
    def script_nextSection(self, g) -> None: self._handle_or_pass(g, self._controller.next_section, nav_ready=True, allow_gotobox_nav=True)
    @script(gesture="kb:shift+tab", description=_("Previous section"))
    def script_prevSection(self, g) -> None: self._handle_or_pass(g, self._controller.prev_section, nav_ready=True, allow_gotobox_nav=True)
    @script(gestures=["kb:enter", "kb:numpadEnter", "kb:space"], description=_("Activate control (Space pauses in game)"))
    def script_activate(self, g) -> None:
        k = str(getattr(g, "mainKeyName", "")).lower()
        if k == "numlocknumpad0" and self._controller.is_editing_text(): g.send(); return
        if k in ("space", "numlocknumpad0") and self._controller.should_passthrough_space(): (g.send() if k == "space" else self._executor.send_key_vk(0x20)); return
        self._handle_or_pass(g, self._controller.activate_current, respect_edit=True)
    @script(gestures=["kb:alt+t", "kb:NVDA+shift+t"], description=_("Read date, pause state, and speed in game"))
    def script_readHudTime(self, g) -> None: self._handle_or_pass(g, self._controller.read_hud_time, respect_edit=False)
    @script(gestures=["kb:alt+r", "kb:NVDA+shift+r"], description=_("Read main resources in game"))
    def script_readHudResources(self, g) -> None: self._handle_or_pass(g, self._controller.read_hud_resources, respect_edit=False)
    @script(gestures=["kb:alt+a", "kb:NVDA+shift+a"], description=_("Read active alerts and notifications"))
    def script_readHudAlerts(self, g) -> None: self._handle_or_pass(g, self._controller.read_hud_alerts, respect_edit=False)
    @script(gestures=["kb:alt+g", "kb:NVDA+shift+g"], description=_("Open or close Dynamic Galaxy Atlas"))
    def script_toggleAtlas(self, g) -> None: self._handle_or_pass(g, self._controller.toggle_galaxy_atlas, respect_edit=False)
    @script(gestures=["kb:alt+shift+b", "kb:NVDA+shift+b"], description=_("Open or close Galactic Bookmarks"))
    def script_toggleBookmarks(self, g) -> None: self._handle_or_pass(g, self._controller.toggle_bookmarks_view, respect_edit=False)
    @script(gestures=["kb:alt+b", "kb:NVDA+alt+b"], description=_("Open or close Celestial Bodies in active system"))
    def script_toggleSystemBodies(self, g) -> None: self._handle_or_pass(g, self._controller.toggle_system_bodies_view, respect_edit=False)
    @script(gestures=["kb:alt+home", "kb:alt+shift+c", "kb:NVDA+shift+home"], description=_("Focus capital star system"))
    def script_focusCapitalSystem(self, g) -> None: self._handle_or_pass(g, self._controller.focus_capital_system, respect_edit=False)
    @script(description=_("Jump to bookmarked system slot"))
    def script_bookmarkJump(self, g) -> None: self._handle_slot(g, save=False)
    @script(description=_("Save system to bookmark slot"))
    def script_bookmarkSave(self, g) -> None: self._handle_slot(g, save=True)
    @script(gestures=["kb:alt+o", "kb:NVDA+shift+o"], description=_("Toggle between HUD and virtualized Outliner"))
    def script_toggleOutliner(self, g) -> None: self._handle_or_pass(g, self._controller.toggle_outliner_mode, respect_edit=False)
    @script(gestures=["kb:alt+k", "kb:NVDA+shift+k"], description=_("Open or close Technology Research"))
    def script_openTechnology(self, g) -> None: self._handle_or_pass(g, self._controller.open_technology_view, respect_edit=False)
    @script(gestures=["kb:alt+m", "kb:NVDA+shift+m"], description=_("Open or close Internal Market"))
    def script_openMarket(self, g) -> None: self._handle_or_pass(g, self._controller.open_market_view, respect_edit=False)
    @script(gestures=["kb:alt+i", "kb:NVDA+shift+i"], description=_("Read Empire Budget"))
    def script_readBudget(self, g) -> None: self._handle_or_pass(g, self._controller.read_empire_budget, respect_edit=False)
    @script(gestures=["kb:alt+f", "kb:NVDA+shift+f"], description=_("Open or close Quick System Search"))
    def script_openGotobox(self, g) -> None: self._handle_or_pass(g, self._controller.open_gotobox, respect_edit=False)
    @script(gestures=["kb:alt+v", "kb:NVDA+shift+v"], description=_("Open or close Fleet Manager"))
    def script_openFleetManager(self, g) -> None: self._handle_or_pass(g, self._controller.open_fleet_manager_view, respect_edit=False)
    @script(gestures=["kb:alt+p", "kb:NVDA+shift+p"], description=_("Open or close Expansion Planner"))
    def script_openExpansionPlanner(self, g) -> None: self._handle_or_pass(g, self._controller.open_expansion_planner_view, respect_edit=False)
    @script(gestures=["kb:alt+c", "kb:NVDA+shift+c"], description=_("Read combat and fleet status"))
    def script_readCombatStatus(self, g) -> None: self._handle_or_pass(g, self._controller.read_combat_status, respect_edit=False)
    @script(gestures=["kb:alt+u", "kb:NVDA+shift+u"], description=_("Open or close Empire and Diplomacy Menu"))
    def script_toggleEmpireMenu(self, g) -> None: self._handle_or_pass(g, self._controller.toggle_empire_menu, respect_edit=False)
    @script(gestures=["kb:alt+j", "kb:NVDA+shift+j"], description=_("Open or close Government and Council"))
    def script_openGovernment(self, g) -> None: self._handle_or_pass(g, self._controller.open_government_view, respect_edit=False)
    @script(gestures=["kb:alt+w", "kb:NVDA+shift+w"], description=_("Read diplomacy and active wars status"))
    def script_readDiplomacyWar(self, g) -> None: self._handle_or_pass(g, self._controller.read_diplomacy_war_status, respect_edit=False)
    @script(gestures=["kb:alt+q", "kb:NVDA+shift+q"], description=_("Read selected fleet status and order queue"))
    def script_readFleetOrders(self, g) -> None: self._handle_or_pass(g, self._controller.read_fleet_orders, respect_edit=False)
    @script(gestures=["kb:alt+shift+enter", "kb:alt+shift+numpadEnter", "kb:control+shift+enter"], description=_("Open Orders Menu on celestial body or map center"))
    def script_mapCenterOrder(self, g) -> None: self._handle_or_pass(g, self._controller.issue_map_center_order, respect_edit=False)
    @script(gestures=["kb:applications", "kb:shift+f10"], description=_("Right-click current control"))
    def script_rightClickCurrent(self, g) -> None: self._handle_or_pass(g, self._controller.right_click_current, respect_edit=False)
    @script(gestures=["kb:alt+pageUp", "kb:alt+pageDown"], description=_("Scroll active list up or down"))
    def script_scrollList(self, g) -> None: self._handle_or_pass(g, lambda: self._controller.scroll_current_list(-1 if str(getattr(g, "mainKeyName", "")).lower() in ("pageup", "numlocknumpad8", "numpad8") else 1), respect_edit=False)
    @script(gesture="kb:escape", description=_("Close help, Outliner, or secondary window with Escape"))
    def script_goBack(self, g) -> None:
        if not self._controller.enabled: g.send(); return
        k = str(getattr(g, "mainKeyName", "")).lower(); self._has_app_focus = True; self._sync_focus(); self._start_timer(); (self._controller.poll_once() if self._controller.navigation.current_view is None else None); ((g.send() if k == "escape" else self._executor.send_key_vk(0x1B)) if not self._controller.go_back() else None)
    @script(gesture="kb:backspace", description=_("Go back in General Help or pass Backspace to game"))
    def script_backspace(self, g) -> None:
        if not self._controller.enabled or not self._controller.help_mode or not self._controller.handle_backspace(): g.send()
    @script(description=_("Repeat current control"))
    def script_readCurrent(self, g) -> None: self._handle_or_pass(g, self._controller.read_current, respect_edit=False)
    @script(gestures=["kb:NVDA+d", "kb:alt+shift+d", "kb:numpadMultiply"], description=_("Read native tooltip of current control"))
    def script_readTooltip(self, g) -> None: self._handle_or_pass(g, self._controller.read_current_tooltip, respect_edit=False)
    @script(gestures=["kb:alt+shift+p", "kb:NVDA+alt+p"], description=_("Park cursor off controls and close tooltips"))
    def script_parkCursor(self, g) -> None: self._handle_or_pass(g, self._controller.park_cursor, respect_edit=False)
    @script(gesture="kb:NVDA+tab", description=_("Where am I: window, section, and current control"))
    def script_whereAmI(self, g) -> None: self._handle_or_pass(g, self._controller.read_where_am_i, respect_edit=False)
    @script(gestures=["kb:numpadDivide", "kb:control+r"], description=_("Active window summary"))
    def script_readSummary(self, g) -> None: self._handle_or_pass(g, self._controller.read_summary, respect_edit=False)
    @script(description=_("Stop speech immediately"))
    def script_silence(self, g) -> None: (g.send() if (str(getattr(g, "mainKeyName", "")).lower() == "numpaddecimal" and self._controller.is_editing_text()) else self._controller.silence())
    @script(gestures=["kb:alt+shift+n", "kb:NVDA+shift+n"], description=_("Open searchable Quick Navigator"))
    def script_quickNavigator(self, g) -> None: self._handle_or_pass(g, lambda: self._open_quick_nav(), respect_edit=False, nav_ready=True)
    def _open_quick_nav(self) -> None:
        self._controller.cancel_pending_hint(); v, parent = self._controller.navigation.current_view, getattr(gui, "mainFrame", None)
        if v is not None and parent is not None: wx.CallAfter(show_quick_navigator, parent, v, self._controller.jump_to_item_index)
    @script(gestures=[f"kb:alt+{i}" for i in range(10)], description=_("Activate direct control shortcut 1 to 10 in active window"))
    def script_directSlot(self, g) -> None:
        k = str(getattr(g, "mainKeyName", "")); (self._handle_or_pass(g, lambda: self._controller.activate_direct_slot(int(k[-1])), nav_ready=True) if k and k[-1].isdigit() else None)
    @script(gestures=["kb:control+tab", "kb:control+shift+tab"] + [f"kb:alt+shift+{i}" for i in range(1, 10)], description=_("Switch tab in active window"))
    def script_switchTab(self, g) -> None:
        k = str(getattr(g, "mainKeyName", "")).lower(); mods = {m.lower() for m in getattr(g, "modifierNames", ())}
        self._handle_or_pass(g, lambda: self._controller.switch_window_tab(delta=1) if k in ("numlocknumpad9", "numpad9") else (self._controller.switch_window_tab(delta=-1) if k in ("numlocknumpad3", "numpad3") else (self._controller.switch_window_tab(tab_number=int(k)) if k.isdigit() else self._controller.switch_window_tab(delta=-1 if "shift" in mods else 1))), nav_ready=True)
    @script(gestures=["kb:control+enter"], description=_("Primary confirm action in active window"))
    def script_primaryConfirm(self, g) -> None: (g.send() if self._controller._last_console_open else self._handle_or_pass(g, self._controller.activate_primary_confirm, respect_edit=False, nav_ready=True))
    @script(gesture="kb:control+f", description=_("Focus search field or open Quick Navigator"))
    def script_inWindowSearch(self, g) -> None: self._handle_or_pass(g, lambda: self._controller.trigger_in_window_search(self._open_quick_nav), nav_ready=True)
    @script(gestures=["kb:alt+leftArrow", "kb:alt+rightArrow"], description=_("Previous or next sibling entity in active window"))
    def script_cycleSibling(self, g) -> None: self._handle_or_pass(g, lambda: self._controller.cycle_sibling_entity(-1 if "left" in str(getattr(g, "mainKeyName", "")).lower() else 1), nav_ready=True)
    @script(gesture="kb:alt+shift+f", description=_("Cycle automatic announcement verbosity profile"))
    def script_cycleVerbosity(self, g) -> None: self._handle_or_pass(g, self._controller.cycle_feed_verbosity, respect_edit=False)
    @script(gestures=["kb:control+alt+pageUp", "kb:control+alt+pageDown", "kb:control+alt+home", "kb:control+alt+end"], description=_("Browse announcement history"))
    def script_historyNav(self, g) -> None: self._handle_or_pass(g, lambda: self._controller.navigate_history({"pageup": "prev", "pagedown": "next", "numpadminus": "prev", "numpadplus": "next", "home": "first", "end": "last"}.get(str(getattr(g, "mainKeyName", "")).lower(), "last")), respect_edit=False)
    @script(gestures=["kb:NVDA+h", "kb:alt+h"], description=_("Open or close StellarisAccess General Help"))
    def script_help(self, g) -> None: self._controller.toggle_global_help()
    @script(gestures=["kb:alt+shift+h", "kb:NVDA+shift+h"], description=_("Open or close Contextual Help"))
    def script_contextHelp(self, g) -> None: self._controller.toggle_context_help()
    @script(gestures=["kb:alt+shift+l", "kb:NVDA+shift+l"], description=_("Toggle runtime diagnostic log Light or Detailed"))
    def script_toggleLogLevel(self, g) -> None: self._controller.toggle_log_level()
    @script(gesture="kb:NVDA+shift+s", description=_("StellarisAccess status and active window"))
    def script_reportStatus(self, g) -> None: self._speech.say(self._controller.get_status_text(), interrupt=True)
    @script(gesture="kb:NVDA+shift+d", description=_("Save JSON diagnostic snapshot"))
    def script_saveDiag(self, g) -> None: self._controller.save_diagnostic_snapshot(DIAG_DIR)
    @script(gestures=["kb:alt+shift+s", "kb:NVDA+alt+shift+s"], description=_("Open StellarisAccess settings dialog"))
    def script_openSettings(self, g) -> None: open_settings_dialog_for_app(self)
    @script(gesture="kb:control+s", description=_("Quick save active game"))
    def script_quickSave(self, g) -> None: self._handle_or_pass(g, self._controller.trigger_quicksave, respect_edit=False)
    @script(gesture="kb:NVDA+shift+e", description=_("Enable or suspend StellarisAccess"))
    def script_toggleAddon(self, g) -> None: self._controller.toggle_enabled()
