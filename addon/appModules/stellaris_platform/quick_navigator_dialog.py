"""Accessible wx.Dialog Quick Navigator for searchable jumps across the active virtual view."""

from __future__ import annotations

from typing import Callable

try:
    import wx
except Exception:  # pragma: no cover - unavailable outside NVDA runtime
    wx = None  # type: ignore[assignment]

try:
    from ..stellaris_core.i18n import tr
    from ..stellaris_core.navigation import filter_view_items
    from ..stellaris_core.views.models import VirtualView
except ImportError:
    from stellaris_core.i18n import tr
    from stellaris_core.navigation import filter_view_items
    from stellaris_core.views.models import VirtualView

_active_dialog = None


def _format_entry(idx: int, total: int, item) -> str:
    sec = f"[{item.section}] " if item.section else ""
    val = f": {item.value}" if item.value else ""
    return f"{sec}{item.label}{val} ({idx + 1}/{total})"


def show_quick_navigator(
    parent,
    view: VirtualView,
    on_select: Callable[[int], None],
) -> bool:
    """Open (or focus) the searchable Quick Navigator modal dialog for the active view."""
    global _active_dialog
    if wx is None or parent is None or not view.items:
        return False
    if _active_dialog is not None:
        try:
            if _active_dialog:
                _active_dialog.Raise()
                _active_dialog.SetFocus()
                return True
        except Exception:
            _active_dialog = None

    dlg = wx.Dialog(
        parent,
        title=f"{tr('Navigatore Rapido', 'Quick Navigator')} — {view.title}",
        style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        size=(540, 420),
    )
    _active_dialog = dlg
    matches: list[tuple[int, object]] = list(enumerate(view.items))
    total = len(view.items)

    sizer = wx.BoxSizer(wx.VERTICAL)
    lbl = wx.StaticText(
        dlg,
        label=tr(
            "Cerca voce, valore o sezione (Invio per saltare, Escape per chiudere):",
            "Search item, value, or section (Enter to jump, Escape to close):",
        ),
    )
    search_ctrl = wx.TextCtrl(dlg, style=wx.TE_PROCESS_ENTER)
    listbox = wx.ListBox(dlg, style=wx.LB_SINGLE)
    sizer.Add(lbl, 0, wx.ALL, 8)
    sizer.Add(search_ctrl, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
    sizer.Add(listbox, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

    btn_sizer = wx.BoxSizer(wx.HORIZONTAL)
    ok_btn = wx.Button(dlg, wx.ID_OK, label=tr("Vai alla voce", "Jump to item"))
    cancel_btn = wx.Button(dlg, wx.ID_CANCEL, label=tr("Chiudi", "Close"))
    btn_sizer.Add(ok_btn, 0, wx.RIGHT, 8)
    btn_sizer.Add(cancel_btn, 0)
    sizer.Add(btn_sizer, 0, wx.ALIGN_RIGHT | wx.ALL, 8)
    dlg.SetSizer(sizer)

    def _populate(query: str) -> None:
        nonlocal matches
        matches = filter_view_items(view, query)
        listbox.Clear()
        if matches:
            listbox.AppendItems([_format_entry(idx, total, it) for idx, it in matches])
            listbox.SetSelection(0)
        ok_btn.Enable(bool(matches))

    def _accept() -> None:
        sel = listbox.GetSelection()
        if 0 <= sel < len(matches):
            orig_idx = matches[sel][0]
            dlg.EndModal(wx.ID_OK)
            wx.CallAfter(on_select, orig_idx)
        else:
            dlg.EndModal(wx.ID_CANCEL)

    def _on_text(_evt) -> None:
        _populate(search_ctrl.GetValue())

    def _on_search_key(evt) -> None:
        code = evt.GetKeyCode()
        if code == wx.WXK_DOWN and matches:
            cur = listbox.GetSelection()
            listbox.SetSelection(min(len(matches) - 1, cur + 1))
            listbox.SetFocus()
            return
        if code == wx.WXK_UP and matches:
            cur = listbox.GetSelection()
            listbox.SetSelection(max(0, cur - 1))
            listbox.SetFocus()
            return
        if code == wx.WXK_ESCAPE:
            dlg.EndModal(wx.ID_CANCEL)
            return
        evt.Skip()

    def _on_list_key(evt) -> None:
        code = evt.GetKeyCode()
        if code in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            _accept()
            return
        if code == wx.WXK_ESCAPE:
            dlg.EndModal(wx.ID_CANCEL)
            return
        evt.Skip()

    search_ctrl.Bind(wx.EVT_TEXT, _on_text)
    search_ctrl.Bind(wx.EVT_TEXT_ENTER, lambda _e: _accept())
    search_ctrl.Bind(wx.EVT_KEY_DOWN, _on_search_key)
    listbox.Bind(wx.EVT_LISTBOX_DCLICK, lambda _e: _accept())
    listbox.Bind(wx.EVT_KEY_DOWN, _on_list_key)
    ok_btn.Bind(wx.EVT_BUTTON, lambda _e: _accept())
    cancel_btn.Bind(wx.EVT_BUTTON, lambda _e: dlg.EndModal(wx.ID_CANCEL))

    _populate("")
    search_ctrl.SetFocus()
    try:
        dlg.CentreOnScreen()
        dlg.ShowModal()
    finally:
        _active_dialog = None
        dlg.Destroy()
    return True
