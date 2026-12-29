"""NVDA config.conf persistence bridge and runtime settings coordinator for StellarisAccess."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Callable, Mapping

try:
    import config as _nvda_config
except Exception:
    _nvda_config = None

try:
    import languageHandler as _language_handler
except Exception:
    _language_handler = None

try:
    import gui as _nvda_gui
except Exception:
    _nvda_gui = None

try:
    import wx as _wx
except Exception:
    _wx = None

try:
    from ..stellaris_core import i18n as _i18n
    from ..stellaris_core.settings_model import (
        AddonSettings,
        DEFAULT_SETTINGS,
        EARCON_VOLUME_MAX,
        EARCON_VOLUME_MIN,
        TOOLTIP_WAIT_MAX_MS,
        TOOLTIP_WAIT_MIN_MS,
        coerce_settings,
        normalize_language_code,
    )
    from ..stellaris_core.speech_priority import SpeechPriority
except ImportError:
    from stellaris_core import i18n as _i18n
    from stellaris_core.settings_model import (
        AddonSettings,
        DEFAULT_SETTINGS,
        EARCON_VOLUME_MAX,
        EARCON_VOLUME_MIN,
        TOOLTIP_WAIT_MAX_MS,
        TOOLTIP_WAIT_MIN_MS,
        coerce_settings,
        normalize_language_code,
    )
    from stellaris_core.speech_priority import SpeechPriority

from .runtime_logger import resolve_runtime_log_dir
from .settings_dialog import close_settings_dialog, show_settings_dialog
from .update_manager import UpdateManager

CONFIG_SECTION = "stellarisAccess"

CONFIG_SPEC: dict[str, str] = {
    "language": 'string(default="auto")',
    "feed_verbosity": 'string(default="standard")',
    "announce_position": "boolean(default=True)",
    "braille_enabled": "boolean(default=True)",
    "earcons_enabled": "boolean(default=True)",
    "earcon_volume": f"integer(min={EARCON_VOLUME_MIN}, max={EARCON_VOLUME_MAX}, default=25)",
    "auto_park_enabled": "boolean(default=True)",
    "auto_read_window_content": "boolean(default=True)",
    "announce_control_hints": "boolean(default=True)",
    "check_updates_on_startup": "boolean(default=True)",
    "ignored_update_version": 'string(default="")',
    "tooltip_wait_ms": f"integer(min={TOOLTIP_WAIT_MIN_MS}, max={TOOLTIP_WAIT_MAX_MS}, default=550)",
    "poll_interval_ms": "integer(min=150, max=300, default=200)",
    "log_level": 'string(default="light")',
}


def ensure_config_spec(conf_obj=None) -> bool:
    """Lazily and idempotently register config.conf.spec['stellarisAccess']."""
    conf = conf_obj if conf_obj is not None else _nvda_config.conf if _nvda_config is not None else None
    if conf is None:
        return False
    spec = getattr(conf, "spec", None)
    if spec is None or not isinstance(spec, dict):
        return False
    existing = spec.get(CONFIG_SECTION)
    if isinstance(existing, dict):
        for key, rule in CONFIG_SPEC.items():
            existing.setdefault(key, rule)
    else:
        spec[CONFIG_SECTION] = dict(CONFIG_SPEC)
    return True


def _detect_nvda_language() -> str:
    if _language_handler is None:
        return "it"
    getter = getattr(_language_handler, "getLanguage", None)
    if not callable(getter):
        return "it"
    try:
        return normalize_language_code(str(getter() or ""))
    except Exception:
        return "en"


class NvdaSettingsManager:
    """Manages AddonSettings persisted in NVDA config.conf with profile-switch support."""

    def __init__(
        self,
        *,
        conf_obj=None,
        nvda_lang_getter: Callable[[], str] | None = None,
        profile_switch_action=None,
    ) -> None:
        self._explicit_conf = conf_obj
        self._nvda_lang_getter = nvda_lang_getter
        self._explicit_profile_action = profile_switch_action
        self._cached: AddonSettings = DEFAULT_SETTINGS
        self._profile_callback: Callable[[AddonSettings], None] | None = None
        # Keep a strong reference because NVDA extensionPoints.Action stores weakrefs.
        self._profile_handler: Callable[..., None] | None = None
        self._registered_action = None
        self._closed = False
        self._ensure_spec()

    def _get_conf(self):
        if self._explicit_conf is not None:
            return self._explicit_conf
        if _nvda_config is not None:
            return getattr(_nvda_config, "conf", None)
        return None

    def _get_profile_action(self):
        if self._explicit_profile_action is not None:
            return self._explicit_profile_action
        if _nvda_config is not None:
            return getattr(_nvda_config, "post_configProfileSwitch", None)
        return None

    def _ensure_spec(self) -> bool:
        return ensure_config_spec(self._get_conf())

    def resolve_language(self, settings: AddonSettings | None = None) -> str:
        """Resolve 'auto' via NVDA languageHandler or return forced 'it'/'en'."""
        cfg = settings if settings is not None else self._cached
        if cfg.language in ("it", "en"):
            return cfg.language
        if self._nvda_lang_getter is not None:
            try:
                return normalize_language_code(str(self._nvda_lang_getter() or ""))
            except Exception:
                return "en"
        return _detect_nvda_language()

    def load(self) -> AddonSettings:
        """Load and validate AddonSettings from NVDA config.conf (fail-closed to defaults)."""
        conf = self._get_conf()
        if conf is None:
            return self._cached
        self._ensure_spec()
        try:
            raw_section = conf[CONFIG_SECTION]
        except Exception:
            try:
                raw_section = conf.get(CONFIG_SECTION) if hasattr(conf, "get") else None
            except Exception:
                raw_section = None
        if isinstance(raw_section, Mapping):
            try:
                data = {key: raw_section.get(key) for key in CONFIG_SPEC if key in raw_section}
            except Exception:
                data = {}
            self._cached = coerce_settings(data)
        else:
            self._cached = DEFAULT_SETTINGS
        return self._cached

    def save(self, settings: AddonSettings) -> AddonSettings:
        """Persist validated AddonSettings into NVDA config.conf."""
        valid = coerce_settings(settings.to_dict() if isinstance(settings, AddonSettings) else None)
        self._cached = valid
        conf = self._get_conf()
        if conf is None:
            return valid
        self._ensure_spec()
        try:
            section = conf[CONFIG_SECTION]
        except Exception:
            try:
                conf[CONFIG_SECTION] = {}
                section = conf[CONFIG_SECTION]
            except Exception:
                return valid
        try:
            for key, val in valid.to_dict().items():
                section[key] = val
        except Exception:
            pass
        return valid

    def update_field(self, key: str, value: object) -> AddonSettings:
        """Persist a single updated preference while keeping all other fields intact."""
        updated = self._cached.with_field(key, value)
        return self.save(updated)

    def reset_defaults(self) -> AddonSettings:
        """Reset stored preferences back to DEFAULT_SETTINGS."""
        return self.save(DEFAULT_SETTINGS)

    def _on_profile_switch(self, **_kwargs) -> None:
        if self._closed or self._profile_callback is None:
            return
        new_settings = self.load()
        try:
            self._profile_callback(new_settings)
        except Exception:
            pass

    def subscribe_profile_switch(self, callback: Callable[[AddonSettings], None]) -> bool:
        """Subscribe to NVDA post_configProfileSwitch keeping a strong handler reference."""
        self.unsubscribe_profile_switch()
        if self._closed:
            return False
        action = self._get_profile_action()
        register = getattr(action, "register", None)
        if not callable(register):
            return False
        self._profile_callback = callback
        self._profile_handler = self._on_profile_switch
        try:
            register(self._profile_handler)
            self._registered_action = action
            return True
        except Exception:
            self._profile_callback = None
            self._profile_handler = None
            self._registered_action = None
            return False

    def unsubscribe_profile_switch(self) -> None:
        """Unregister profile switch callback cleanly if previously registered."""
        action = self._registered_action
        handler = self._profile_handler
        self._registered_action = None
        self._profile_handler = None
        self._profile_callback = None
        if action is not None and handler is not None:
            unregister = getattr(action, "unregister", None)
            if callable(unregister):
                try:
                    unregister(handler)
                except Exception:
                    pass

    def close(self) -> None:
        """Detach callbacks safely before AppModule submodule purge."""
        self._closed = True
        self.unsubscribe_profile_switch()


def _default_poll_updater(app, interval_ms: int) -> None:
    clamped = max(150, min(300, int(interval_ms)))
    app._base_poll_interval_ms = clamped
    app._timer_interval_ms = clamped
    timer = getattr(app, "_timer", None)
    if timer is not None and timer.IsRunning() and _wx is not None and hasattr(_wx, "CallAfter"):
        _wx.CallAfter(
            lambda: (
                not getattr(app, "_terminated", False)
                and getattr(app, "_timer", None) is not None
                and app._timer.Start(app._timer_interval_ms)
            )
        )


def apply_runtime_settings(
    app,
    settings: AddonSettings,
    *,
    announce_saved: bool = False,
    rebuild_view: bool = True,
) -> AddonSettings:
    """Apply validated settings live to i18n, speech sink, executor, logger, controller, and timer."""
    if getattr(app, "_terminated", False):
        return settings
    mgr = getattr(app, "_settings_mgr", None)
    effective_lang = mgr.resolve_language(settings) if mgr is not None else _detect_nvda_language()
    if settings.language in ("it", "en"):
        effective_lang = settings.language
    prev_lang = _i18n.get_language()
    _i18n.set_language(effective_lang)

    speech_sink = getattr(app, "_speech_sink", None)
    if speech_sink is not None and hasattr(speech_sink, "configure"):
        speech_sink.configure(
            earcons_enabled=settings.earcons_enabled,
            earcon_volume=settings.earcon_volume,
            braille_enabled=settings.braille_enabled,
        )

    executor = getattr(app, "_executor", None)
    if executor is not None and hasattr(executor, "set_auto_park_enabled"):
        executor.set_auto_park_enabled(settings.auto_park_enabled)

    logger = getattr(app, "_logger", None)
    if logger is not None and getattr(logger, "level_name", None) != settings.log_level:
        try:
            logger.set_level(settings.log_level)
        except Exception:
            pass

    controller = getattr(app, "_controller", None)
    if controller is not None and hasattr(controller, "apply_settings"):
        controller.apply_settings(settings, rebuild_view=bool(rebuild_view and prev_lang != effective_lang))
        if not settings.announce_control_hints and hasattr(controller, "cancel_pending_hint"):
            controller.cancel_pending_hint()

    update_poll = getattr(app, "_apply_poll_interval", None)
    if callable(update_poll):
        update_poll(settings.poll_interval_ms)
    else:
        _default_poll_updater(app, settings.poll_interval_ms)

    if announce_saved and controller is not None:
        speech_pipe = getattr(app, "_speech", None)
        if speech_pipe is not None:
            speech_pipe.say(_i18n.t("settings.msg.saved"), priority=SpeechPriority.USER_ACTION, interrupt=True)
    return settings


def open_log_folder_for_app(app) -> bool:
    """Create (if needed) and open the local runtime log folder in File Explorer."""
    if getattr(app, "_terminated", False):
        return False
    log_dir: Path = resolve_runtime_log_dir()
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        os.startfile(str(log_dir))  # type: ignore[attr-defined]
        return True
    except Exception:
        speech_pipe = getattr(app, "_speech", None)
        if speech_pipe is not None:
            speech_pipe.say(
                _i18n.t("settings.msg.open_logs_failed"),
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
        return False


def open_settings_dialog_for_app(app) -> None:
    """Schedule the modal internal Settings dialog on the wx main thread."""
    if getattr(app, "_terminated", False):
        return
    controller = getattr(app, "_controller", None)
    if controller is not None and hasattr(controller, "cancel_pending_hint"):
        controller.cancel_pending_hint()
    parent = getattr(_nvda_gui, "mainFrame", None) if _nvda_gui is not None else None
    if parent is None or _wx is None or not hasattr(_wx, "CallAfter"):
        speech_pipe = getattr(app, "_speech", None)
        if speech_pipe is not None:
            speech_pipe.say(
                _i18n.t("settings.msg.unavailable"),
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
        return

    def _on_save(new_settings: AddonSettings) -> None:
        if getattr(app, "_terminated", False):
            return
        mgr = getattr(app, "_settings_mgr", None)
        saved = mgr.save(new_settings) if mgr is not None else new_settings
        apply_runtime_settings(app, saved, announce_saved=True, rebuild_view=True)

    def _on_open_logs() -> None:
        if getattr(app, "_terminated", False):
            return
        open_log_folder_for_app(app)

    def _launch() -> None:
        if getattr(app, "_terminated", False):
            return
        mgr = getattr(app, "_settings_mgr", None)
        cur = mgr.load() if mgr is not None else DEFAULT_SETTINGS
        show_settings_dialog(parent, cur, _on_save, _on_open_logs)

    _wx.CallAfter(_launch)


def bootstrap_settings_for_app(app) -> AddonSettings:
    """Create NvdaSettingsManager, load initial validated settings, and attach profile hook."""
    mgr = NvdaSettingsManager()
    app._settings_mgr = mgr
    cur = mgr.load()
    app._base_poll_interval_ms = cur.poll_interval_ms
    return cur


def finalize_settings_for_app(app, settings: AddonSettings) -> None:
    """Apply loaded settings live, subscribe to profile switches, and start boot update flow."""
    apply_runtime_settings(app, settings, announce_saved=False, rebuild_view=False)
    mgr = getattr(app, "_settings_mgr", None)
    if mgr is not None:
        mgr.subscribe_profile_switch(lambda s: apply_runtime_settings(app, s, rebuild_view=True))
    try:
        um = UpdateManager(app)
        app._update_mgr = um
        um.start_startup_flow(
            check_updates=bool(settings.check_updates_on_startup),
            ignored_version=settings.ignored_update_version,
        )
    except Exception:
        pass


def shutdown_settings_for_app(app) -> None:
    """Close any open settings/update modals and detach hooks before purge."""
    close_settings_dialog()
    um = getattr(app, "_update_mgr", None)
    if um is not None and hasattr(um, "close"):
        um.close()
    mgr = getattr(app, "_settings_mgr", None)
    if mgr is not None:
        mgr.close()


__all__ = [
    "CONFIG_SECTION",
    "CONFIG_SPEC",
    "NvdaSettingsManager",
    "apply_runtime_settings",
    "bootstrap_settings_for_app",
    "ensure_config_spec",
    "finalize_settings_for_app",
    "open_log_folder_for_app",
    "open_settings_dialog_for_app",
    "shutdown_settings_for_app",
]
