"""AST-pure 3-level contextual window readout and auto-announcement orchestrator."""

from __future__ import annotations

from typing import TYPE_CHECKING, Callable

from .help_catalog import get_context_short_hints
from .i18n import tr
from .speech_priority import SpeechPriority
from .views.event_view import format_event_announcement, format_event_full_text
from .views.models import VirtualItemKind, VirtualView

if TYPE_CHECKING:
    from .controller import AccessibilityController

LEVEL1_COMPACT_VIEWS: frozenset[str] = frozenset({
    "event_window",
    "popup_dialog",
    "context_orders",
    "gotobox",
    "start_screen",
    "pause_menu",
    "rename_dialog",
})

GOTOBOX_DEBOUNCE_SECONDS: float = 0.6

_INTERACTIVE_KINDS: frozenset[VirtualItemKind] = frozenset({
    VirtualItemKind.BUTTON,
    VirtualItemKind.CHECKBOX,
    VirtualItemKind.TAB,
    VirtualItemKind.SLIDER,
    VirtualItemKind.SPIN_OPTION,
    VirtualItemKind.EDITBOX,
})


def _ensure_period(text: str) -> str:
    clean = " ".join((text or "").split())
    if not clean:
        return ""
    return clean if clean[-1] in ".!?:;" else clean + "."


def _contains_ci(haystack: str, needle: str) -> bool:
    h = (haystack or "").strip().lower()
    n = (needle or "").strip().lower()
    return bool(n) and n in h


def _plural(count: int, it_sing: str, it_plur: str, en_sing: str, en_plur: str) -> str:
    return tr(
        f"{count} {it_sing if count == 1 else it_plur}",
        f"{count} {en_sing if count == 1 else en_plur}",
    )


def _compact_controls_info(view: VirtualView) -> str:
    """Summarize main sections and interactive control count concisely."""
    parts: list[str] = []
    if view.sections:
        unique_secs: list[str] = []
        for s in view.sections:
            st = (s or "").strip()
            if st and st not in unique_secs:
                unique_secs.append(st)
        if len(unique_secs) > 1:
            sec_list = ", ".join(unique_secs[:4])
            parts.append(tr(f"Sezioni: {sec_list}", f"Sections: {sec_list}"))
    interactive = sum(1 for it in view.items if it.kind in _INTERACTIVE_KINDS and it.enabled)
    if interactive > 0:
        parts.append(_plural(interactive, "controllo", "controlli", "control", "controls"))
    elif view.items:
        parts.append(_plural(len(view.items), "voce", "voci", "item", "items"))
    return _ensure_period(". ".join(parts))


def _append_hints(base_parts: list[str], view_id: str, *, include_ctrl_r: bool) -> str:
    hints = get_context_short_hints(view_id, max_entries=3)
    if hints:
        if include_ctrl_r and "ctrl r" not in hints.lower():
            hints = hints.rstrip(".") + tr("; Ctrl R rilegge.", "; Ctrl R rereads.")
        base_parts.append(hints)
    elif include_ctrl_r:
        base_parts.append(tr("Ctrl R rilegge il riepilogo.", "Ctrl R rereads summary."))
    return " ".join(p for p in base_parts if p)


def _fallback_compact_summary(view: VirtualView) -> str:
    parts: list[str] = []
    if view.title:
        parts.append(_ensure_period(view.title))
    if view.subtitle and not _contains_ci(view.title, view.subtitle):
        parts.append(_ensure_period(view.subtitle))
    if view.items:
        labels = [it.label.strip() for it in view.items[:4] if it.label and it.label.strip()]
        if labels:
            parts.append(_ensure_period(tr("Voci: ", "Items: ") + ", ".join(labels)))
    return " ".join(parts)


def format_window_readout(
    ctrl: AccessibilityController,
    view: VirtualView,
    *,
    force_full: bool = False,
    summary_fn: Callable[[AccessibilityController, VirtualView], str] | None = None,
    console_open: bool | None = None,
) -> str:
    """Format Level 1/2 window readout or full on-demand Ctrl+R summary (bilingual IT/EN)."""
    vid = view.view_id or ""

    # Event windows preserve full narrative / options contract at all times.
    if vid == "event_window":
        is_console = bool(getattr(ctrl, "_last_console_open", False)) if console_open is None else bool(console_open)
        ev_text = format_event_full_text(view) if force_full else format_event_announcement(view)
        ev_hint = tr(
            "Tasti rapidi: Su e Giù; Invio; Ctrl R rilegge.",
            "Shortcuts: Up and Down; Enter; Ctrl R rereads.",
        )
        parts = [_ensure_period(ev_text)]
        if is_console:
            parts.append(
                tr(
                    "Attenzione: console di debug aperta, premi backslash o Escape per chiuderla prima di rispondere all'evento.",
                    "Warning: debug console is open, press backslash or Escape to close it before answering the event.",
                )
            )
        if not _contains_ci(ev_text, "ctrl r"):
            parts.append(ev_hint)
        return " ".join(p for p in parts if p)

    # Active Galaxy Atlas keeps format_atlas_summary intact (incl. system names).
    if vid.startswith("atlas:") and getattr(ctrl, "_atlas_snapshot", None) is not None:
        summary = summary_fn(ctrl, view) if summary_fn is not None else _fallback_compact_summary(view)
        parts = [_ensure_period(summary)]
        return _append_hints(parts, vid, include_ctrl_r=force_full)

    # Main game HUD: full summary on Ctrl+R / Numpad Slash; concise header on passive return.
    if vid == "maingui":
        if force_full and summary_fn is not None:
            summary = summary_fn(ctrl, view)
            parts = [_ensure_period(summary)]
            return _append_hints(parts, vid, include_ctrl_r=False)
        return ctrl._announce_view_header(view)

    summary = summary_fn(ctrl, view) if summary_fn is not None else _fallback_compact_summary(view)
    parts: list[str] = []

    # Always ensure window title is represented BEFORE subtitle and summary.
    if view.title and not _contains_ci(summary, view.title):
        parts.append(_ensure_period(view.title))

    if vid in LEVEL1_COMPACT_VIEWS:
        if summary:
            parts.append(_ensure_period(summary))
        if (
            vid != "gotobox"
            and view.subtitle
            and not _contains_ci(" ".join(parts), view.subtitle)
        ):
            parts.append(_ensure_period(view.subtitle))
        elif vid == "gotobox" and not summary and view.subtitle:
            parts.append(_ensure_period(view.subtitle))
        return _append_hints(parts, vid, include_ctrl_r=True)

    # Level 2: complex management views, overlays, and generic views.
    if summary:
        parts.append(_ensure_period(summary))
    if view.subtitle and not _contains_ci(" ".join(parts), view.subtitle):
        parts.append(_ensure_period(view.subtitle))

    ctrl_info = _compact_controls_info(view)
    if ctrl_info and not _contains_ci(summary, "controllo") and not _contains_ci(summary, "controlli") and not _contains_ci(summary, "control"):
        parts.append(ctrl_info)

    nav = getattr(ctrl, "_nav", None)
    cur_item = nav.current_item() if nav is not None and hasattr(nav, "current_item") else None
    if cur_item is not None and not force_full:
        cur_lbl = (cur_item.label or "").strip()
        cur_val = (cur_item.value or "").strip()
        joined = " ".join(parts)
        already_mentioned = (bool(cur_lbl) and _contains_ci(joined, cur_lbl)) or (
            bool(cur_val) and len(cur_val) >= 3 and _contains_ci(joined, cur_val)
        )
        if cur_lbl and not already_mentioned:
            settings = getattr(ctrl, "_settings", None)
            inc_pos = bool(getattr(settings, "announce_position", True)) if settings is not None else True
            cur_idx = int(getattr(nav, "current_index", 0) or 0)
            desc = cur_item.describe(
                cur_idx + 1,
                len(view.items),
                include_position=inc_pos,
            )
            if len(desc) <= 90:
                parts.append(_ensure_period(desc))

    include_ctrl_r = force_full or bool(get_context_short_hints(vid, max_entries=1))
    return _append_hints(parts, vid, include_ctrl_r=include_ctrl_r)


def announce_view_change(
    ctrl: AccessibilityController,
    view: VirtualView,
    *,
    console_open: bool = False,
) -> None:
    """Announce view open / internal update using the 3-level contextual readout policy."""
    vid = view.view_id or ""

    # Priority event windows always announce CRITICAL even with console open or auto-read off.
    if vid == "event_window":
        ev_desc = next((i.value for i in view.items if i.item_id == "event:desc"), "")
        ev_opts = tuple(i.label for i in view.items if i.item_id.startswith("event:opt:"))
        ev_sig = (view.subtitle, ev_desc, ev_opts)
        now = ctrl._clock()
        last_sig = getattr(ctrl, "_last_event_sig", None)
        last_ts = float(getattr(ctrl, "_last_event_ts", -999.0) or -999.0)
        if last_sig == ev_sig and (now - last_ts) < 2.5:
            return
        ctrl._last_event_sig = ev_sig
        ctrl._last_event_ts = now
        ctrl._telemetry.record_event("event_window", f"opened title={view.subtitle!r}")
        ev_msg = format_window_readout(ctrl, view, force_full=False, console_open=console_open)
        ctrl._feed_history.record("event", ev_msg, now)
        ctrl._speech.say(
            ev_msg,
            priority=SpeechPriority.CRITICAL,
            interrupt=True,
            dedup_key=f"view:event:{view.subtitle}",
        )
        return

    if console_open:
        return

    change_kind = getattr(ctrl._nav, "last_change_kind", "view")
    dedup_key = f"view:{view.memory_key}:{view.title}:{view.subtitle}"

    # Debounce rapid live result updates in gotobox while typing.
    if vid == "gotobox":
        now = ctrl._clock()
        if change_kind in ("view", "subview"):
            ctrl._last_gotobox_readout_ts = now
        elif change_kind in ("subtitle", "title"):
            last_ts = float(getattr(ctrl, "_last_gotobox_readout_ts", 0.0) or 0.0)
            if now - last_ts < GOTOBOX_DEBOUNCE_SECONDS:
                return
            ctrl._last_gotobox_readout_ts = now

    auto_read = bool(getattr(ctrl._settings, "auto_read_window_content", True))
    if not auto_read or change_kind in ("subtitle", "title"):
        # Level 3 concise update (or compact header when auto-read is disabled).
        ctrl._speech.say(
            ctrl._announce_view_header(view),
            priority=SpeechPriority.WINDOW_CHANGE,
            interrupt=True,
            dedup_key=dedup_key,
        )
        return

    from .hud_readout_flow import format_view_summary

    msg = format_window_readout(ctrl, view, force_full=False, summary_fn=format_view_summary)
    ctrl._speech.say(
        msg,
        priority=SpeechPriority.WINDOW_CHANGE,
        interrupt=True,
        dedup_key=dedup_key,
    )


__all__ = [
    "GOTOBOX_DEBOUNCE_SECONDS",
    "LEVEL1_COMPACT_VIEWS",
    "announce_view_change",
    "format_window_readout",
]
