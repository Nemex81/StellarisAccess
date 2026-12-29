"""Accessible modal wx.Dialog for StellarisAccess settings (lazy wx/gui imports only)."""

from __future__ import annotations

from typing import Callable

try:
    from ..stellaris_core import i18n as _i18n
    from ..stellaris_core.settings_model import (
        AddonSettings,
        DEFAULT_SETTINGS,
        EARCON_VOLUME_MAX,
        EARCON_VOLUME_MIN,
        POLL_INTERVAL_CHOICES,
        SUPPORTED_LANGUAGES,
        SUPPORTED_LOG_LEVELS,
        SUPPORTED_VERBOSITIES,
        TOOLTIP_WAIT_MAX_MS,
        TOOLTIP_WAIT_MIN_MS,
        coerce_settings,
    )
except ImportError:
    from stellaris_core import i18n as _i18n
    from stellaris_core.settings_model import (
        AddonSettings,
        DEFAULT_SETTINGS,
        EARCON_VOLUME_MAX,
        EARCON_VOLUME_MIN,
        POLL_INTERVAL_CHOICES,
        SUPPORTED_LANGUAGES,
        SUPPORTED_LOG_LEVELS,
        SUPPORTED_VERBOSITIES,
        TOOLTIP_WAIT_MAX_MS,
        TOOLTIP_WAIT_MIN_MS,
        coerce_settings,
    )

_active_dialog = None


def _announce_dialog_message(msg: str) -> None:
    """Announce transient dialog feedback through NVDA ui/speech safely."""
    try:
        import ui as _nvda_ui

        _nvda_ui.message(msg)
        return
    except Exception:
        pass
    try:
        import speech as _nvda_speech

        _nvda_speech.speakMessage(msg)
    except Exception:
        pass


def close_settings_dialog() -> None:
    """Close an open modal settings dialog safely during AppModule terminate."""
    global _active_dialog
    dlg = _active_dialog
    _active_dialog = None
    if dlg is None:
        return
    try:
        import wx

        if hasattr(dlg, "IsModal") and dlg.IsModal():
            dlg.EndModal(wx.ID_CANCEL)
        elif hasattr(dlg, "Close"):
            dlg.Close()
    except Exception:
        pass


def collect_settings_from_values(raw: dict[str, object]) -> AddonSettings:
    """Validate raw control values into a fail-closed AddonSettings instance."""
    return coerce_settings(raw)


def _index_of(choices: tuple, value, fallback: int = 0) -> int:
    try:
        return choices.index(value)
    except ValueError:
        return fallback


def show_settings_dialog(
    parent,
    current_settings: AddonSettings,
    on_save: Callable[[AddonSettings], None],
    on_open_logs: Callable[[], None],
) -> bool:
    """Open (or focus) the internal modal Settings dialog without any GlobalPlugin."""
    global _active_dialog
    try:
        import wx
    except Exception:
        return False
    if parent is None or not hasattr(wx, "Dialog"):
        return False

    if _active_dialog is not None:
        try:
            _active_dialog.Raise()
            _active_dialog.SetFocus()
            return True
        except Exception:
            _active_dialog = None

    gui_helper = None
    try:
        from gui import guiHelper as _gh

        gui_helper = _gh
    except Exception:
        gui_helper = None

    t = _i18n.t
    lang_labels = [t(f"settings.language.{k}") for k in SUPPORTED_LANGUAGES]
    verb_labels = [t(f"settings.feed_verbosity.{k}") for k in SUPPORTED_VERBOSITIES]
    poll_labels = [t(f"settings.poll_interval_ms.{k}") for k in POLL_INTERVAL_CHOICES]
    log_labels = [t(f"settings.log_level.{k}") for k in SUPPORTED_LOG_LEVELS]

    dlg = wx.Dialog(
        parent,
        title=t("settings.title"),
        style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        size=(520, 540),
    )
    _active_dialog = dlg

    main_sizer = wx.BoxSizer(wx.VERTICAL)
    intro = wx.StaticText(dlg, label=t("settings.intro"))
    main_sizer.Add(intro, 0, wx.ALL | wx.EXPAND, 10)

    if gui_helper is not None and hasattr(gui_helper, "BoxSizerHelper"):
        helper = gui_helper.BoxSizerHelper(dlg, orientation=wx.VERTICAL)
        lang_choice = helper.addLabeledControl(t("settings.language"), wx.Choice, choices=lang_labels)
        verb_choice = helper.addLabeledControl(t("settings.feed_verbosity"), wx.Choice, choices=verb_labels)
        pos_chk = helper.addItem(wx.CheckBox(dlg, label=t("settings.announce_position")))
        braille_chk = helper.addItem(wx.CheckBox(dlg, label=t("settings.braille_enabled")))
        earcon_chk = helper.addItem(wx.CheckBox(dlg, label=t("settings.earcons_enabled")))
        vol_spin = helper.addLabeledControl(
            t("settings.earcon_volume"),
            wx.SpinCtrl,
            min=EARCON_VOLUME_MIN,
            max=EARCON_VOLUME_MAX,
            initial=current_settings.earcon_volume,
        )
        park_chk = helper.addItem(wx.CheckBox(dlg, label=t("settings.auto_park_enabled")))
        auto_read_chk = helper.addItem(wx.CheckBox(dlg, label=t("settings.auto_read_window_content")))
        hints_chk = helper.addItem(wx.CheckBox(dlg, label=t("settings.announce_control_hints")))
        updates_chk = helper.addItem(wx.CheckBox(dlg, label=t("settings.check_updates_on_startup")))
        tt_spin = helper.addLabeledControl(
            t("settings.tooltip_wait_ms"),
            wx.SpinCtrl,
            min=TOOLTIP_WAIT_MIN_MS,
            max=TOOLTIP_WAIT_MAX_MS,
            initial=current_settings.tooltip_wait_ms,
        )
        poll_choice = helper.addLabeledControl(t("settings.poll_interval_ms"), wx.Choice, choices=poll_labels)
        log_choice = helper.addLabeledControl(t("settings.log_level"), wx.Choice, choices=log_labels)
        main_sizer.Add(helper.sizer, 1, wx.LEFT | wx.RIGHT | wx.EXPAND, 10)
    else:
        form = wx.FlexGridSizer(cols=2, vgap=6, hgap=10)
        form.AddGrowableCol(1, 1)
        form.Add(wx.StaticText(dlg, label=t("settings.language")), 0, wx.ALIGN_CENTER_VERTICAL)
        lang_choice = wx.Choice(dlg, choices=lang_labels)
        form.Add(lang_choice, 1, wx.EXPAND)
        form.Add(wx.StaticText(dlg, label=t("settings.feed_verbosity")), 0, wx.ALIGN_CENTER_VERTICAL)
        verb_choice = wx.Choice(dlg, choices=verb_labels)
        form.Add(verb_choice, 1, wx.EXPAND)
        main_sizer.Add(form, 0, wx.LEFT | wx.RIGHT | wx.EXPAND, 10)

        pos_chk = wx.CheckBox(dlg, label=t("settings.announce_position"))
        braille_chk = wx.CheckBox(dlg, label=t("settings.braille_enabled"))
        earcon_chk = wx.CheckBox(dlg, label=t("settings.earcons_enabled"))
        for chk in (pos_chk, braille_chk, earcon_chk):
            main_sizer.Add(chk, 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)

        vol_row = wx.BoxSizer(wx.HORIZONTAL)
        vol_row.Add(wx.StaticText(dlg, label=t("settings.earcon_volume")), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        vol_spin = wx.SpinCtrl(dlg, min=EARCON_VOLUME_MIN, max=EARCON_VOLUME_MAX, initial=current_settings.earcon_volume)
        vol_row.Add(vol_spin, 0)
        main_sizer.Add(vol_row, 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)

        park_chk = wx.CheckBox(dlg, label=t("settings.auto_park_enabled"))
        auto_read_chk = wx.CheckBox(dlg, label=t("settings.auto_read_window_content"))
        hints_chk = wx.CheckBox(dlg, label=t("settings.announce_control_hints"))
        updates_chk = wx.CheckBox(dlg, label=t("settings.check_updates_on_startup"))
        main_sizer.Add(park_chk, 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)
        main_sizer.Add(auto_read_chk, 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)
        main_sizer.Add(hints_chk, 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)
        main_sizer.Add(updates_chk, 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)

        form2 = wx.FlexGridSizer(cols=2, vgap=6, hgap=10)
        form2.AddGrowableCol(1, 1)
        form2.Add(wx.StaticText(dlg, label=t("settings.tooltip_wait_ms")), 0, wx.ALIGN_CENTER_VERTICAL)
        tt_spin = wx.SpinCtrl(dlg, min=TOOLTIP_WAIT_MIN_MS, max=TOOLTIP_WAIT_MAX_MS, initial=current_settings.tooltip_wait_ms)
        form2.Add(tt_spin, 0)
        form2.Add(wx.StaticText(dlg, label=t("settings.poll_interval_ms")), 0, wx.ALIGN_CENTER_VERTICAL)
        poll_choice = wx.Choice(dlg, choices=poll_labels)
        form2.Add(poll_choice, 1, wx.EXPAND)
        form2.Add(wx.StaticText(dlg, label=t("settings.log_level")), 0, wx.ALIGN_CENTER_VERTICAL)
        log_choice = wx.Choice(dlg, choices=log_labels)
        form2.Add(log_choice, 1, wx.EXPAND)
        main_sizer.Add(form2, 0, wx.LEFT | wx.RIGHT | wx.TOP | wx.EXPAND, 10)

    def _populate_controls(cfg: AddonSettings) -> None:
        lang_choice.SetSelection(_index_of(SUPPORTED_LANGUAGES, cfg.language))
        verb_choice.SetSelection(_index_of(SUPPORTED_VERBOSITIES, cfg.feed_verbosity))
        pos_chk.SetValue(bool(cfg.announce_position))
        braille_chk.SetValue(bool(cfg.braille_enabled))
        earcon_chk.SetValue(bool(cfg.earcons_enabled))
        vol_spin.SetValue(int(cfg.earcon_volume))
        vol_spin.Enable(bool(cfg.earcons_enabled))
        park_chk.SetValue(bool(cfg.auto_park_enabled))
        auto_read_chk.SetValue(bool(cfg.auto_read_window_content))
        hints_chk.SetValue(bool(cfg.announce_control_hints))
        updates_chk.SetValue(bool(cfg.check_updates_on_startup))
        tt_spin.SetValue(int(cfg.tooltip_wait_ms))
        poll_choice.SetSelection(_index_of(POLL_INTERVAL_CHOICES, cfg.poll_interval_ms, 1))
        log_choice.SetSelection(_index_of(SUPPORTED_LOG_LEVELS, cfg.log_level))

    def _read_controls() -> AddonSettings:
        l_idx = lang_choice.GetSelection()
        v_idx = verb_choice.GetSelection()
        p_idx = poll_choice.GetSelection()
        g_idx = log_choice.GetSelection()
        return collect_settings_from_values(
            {
                "language": SUPPORTED_LANGUAGES[l_idx] if 0 <= l_idx < len(SUPPORTED_LANGUAGES) else DEFAULT_SETTINGS.language,
                "feed_verbosity": SUPPORTED_VERBOSITIES[v_idx] if 0 <= v_idx < len(SUPPORTED_VERBOSITIES) else DEFAULT_SETTINGS.feed_verbosity,
                "announce_position": bool(pos_chk.GetValue()),
                "braille_enabled": bool(braille_chk.GetValue()),
                "earcons_enabled": bool(earcon_chk.GetValue()),
                "earcon_volume": int(vol_spin.GetValue()),
                "auto_park_enabled": bool(park_chk.GetValue()),
                "auto_read_window_content": bool(auto_read_chk.GetValue()),
                "announce_control_hints": bool(hints_chk.GetValue()),
                "check_updates_on_startup": bool(updates_chk.GetValue()),
                "ignored_update_version": "" if reset_flag[0] else current_settings.ignored_update_version,
                "tooltip_wait_ms": int(tt_spin.GetValue()),
                "poll_interval_ms": POLL_INTERVAL_CHOICES[p_idx] if 0 <= p_idx < len(POLL_INTERVAL_CHOICES) else DEFAULT_SETTINGS.poll_interval_ms,
                "log_level": SUPPORTED_LOG_LEVELS[g_idx] if 0 <= g_idx < len(SUPPORTED_LOG_LEVELS) else DEFAULT_SETTINGS.log_level,
            }
        )

    def _on_earcon_toggle(_evt) -> None:
        vol_spin.Enable(bool(earcon_chk.GetValue()))

    reset_flag = [False]

    def _on_reset(_evt) -> None:
        # Transactional reset: updates controls only; persisted only when user clicks OK.
        reset_flag[0] = True
        _populate_controls(DEFAULT_SETTINGS)
        _announce_dialog_message(t("settings.msg.reset_done"))

    def _on_open_logs_btn(_evt) -> None:
        try:
            on_open_logs()
        except Exception:
            _announce_dialog_message(t("settings.msg.open_logs_failed"))

    def _on_ok(_evt) -> None:
        selected = _read_controls()
        dlg.EndModal(wx.ID_OK)
        wx.CallAfter(on_save, selected)

    def _on_escape(evt) -> None:
        if evt.GetKeyCode() == wx.WXK_ESCAPE:
            dlg.EndModal(wx.ID_CANCEL)
            return
        evt.Skip()

    btn_row = wx.BoxSizer(wx.HORIZONTAL)
    reset_btn = wx.Button(dlg, label=t("settings.btn.reset"))
    logs_btn = wx.Button(dlg, label=t("settings.btn.open_logs"))
    ok_btn = wx.Button(dlg, wx.ID_OK, label=t("settings.btn.ok"))
    cancel_btn = wx.Button(dlg, wx.ID_CANCEL, label=t("settings.btn.cancel"))
    ok_btn.SetDefault()
    btn_row.Add(reset_btn, 0, wx.RIGHT, 8)
    btn_row.Add(logs_btn, 0, wx.RIGHT, 16)
    btn_row.AddStretchSpacer(1)
    btn_row.Add(ok_btn, 0, wx.RIGHT, 8)
    btn_row.Add(cancel_btn, 0)
    main_sizer.Add(btn_row, 0, wx.ALL | wx.EXPAND, 10)

    dlg.SetSizer(main_sizer)
    main_sizer.Fit(dlg)
    dlg.SetMinSize((480, 450))

    earcon_chk.Bind(wx.EVT_CHECKBOX, _on_earcon_toggle)
    reset_btn.Bind(wx.EVT_BUTTON, _on_reset)
    logs_btn.Bind(wx.EVT_BUTTON, _on_open_logs_btn)
    ok_btn.Bind(wx.EVT_BUTTON, _on_ok)
    cancel_btn.Bind(wx.EVT_BUTTON, lambda _e: dlg.EndModal(wx.ID_CANCEL))
    dlg.Bind(wx.EVT_CHAR_HOOK, _on_escape)

    _populate_controls(current_settings)
    lang_choice.SetFocus()
    try:
        dlg.CentreOnScreen()
        dlg.ShowModal()
    finally:
        if _active_dialog is dlg:
            _active_dialog = None
        dlg.Destroy()
    return True


__all__ = [
    "close_settings_dialog",
    "collect_settings_from_values",
    "show_settings_dialog",
]
