"""Virtualized NVDA-first view builder for Stellaris EventWindow popups (eventwindow.gui)."""

from __future__ import annotations

import re

from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .models import VirtualItem, VirtualItemKind, VirtualView

_WS_RE = re.compile(r"\s+")
_INLINE_ICON_PREFIX_RE = re.compile(
    r"\b(?:colony|building|district|zone|housing|job|stability|crime|pop)\s+(?=[A-ZÀ-ÖØ-Ý])"
)


def _clean(value: str) -> str:
    txt = (value or "").replace("\xa0", " ").strip()
    txt = _INLINE_ICON_PREFIX_RE.sub("", txt)
    return _WS_RE.sub(" ", txt)


def _find_text(widgets: list[RawWidgetNode], names: tuple[str, ...]) -> str:
    low_set = {n.lower() for n in names}
    for w in widgets:
        if w.kind == WidgetKind.TEXT and w.name.lower() in low_set:
            txt = _clean(w.text)
            if txt:
                return txt
    return ""


def build_event_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a high-priority linear NVDA view for an active EventWindow."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("event_window", "Evento", "", (), (), escape_closes=False)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    title_txt = _find_text(vis, ("title", "heading", "event_window_heading", "name"))
    chain_txt = _find_text(vis, ("event_chain", "situation_title", "empire_name", "leader_name"))
    desc_txt = _find_text(vis, ("description", "alien_message", "message", "text"))

    if title_txt:
        items.append(
            VirtualItem(
                item_id="event:title",
                label="Titolo",
                value=title_txt,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Testo Evento",
                target_point=None,
            )
        )
    if chain_txt:
        items.append(
            VirtualItem(
                item_id="event:chain",
                label="Catena",
                value=chain_txt,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Testo Evento",
                target_point=None,
            )
        )
    if desc_txt:
        items.append(
            VirtualItem(
                item_id="event:desc",
                label="Descrizione",
                value=desc_txt,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Testo Evento",
                target_point=None,
            )
        )

    opt_nodes = [
        w
        for w in vis
        if w.kind == WidgetKind.BUTTON
        and (
            "event_option_button" in w.name.lower()
            or w.name.lower() in ("option_button", "hire_leader_button", "dismiss_leader_button", "confirm_button", "accept", "agree", "decline")
            or "/options/" in w.container_path.lower()
            or "/option_list/" in w.container_path.lower()
            or "/options_box/" in w.container_path.lower()
        )
    ]
    for idx, opt in enumerate(opt_nodes):
        nl = opt.name.lower()
        fb_lbl = {
            "hire_leader_button": "Ingaggia leader",
            "dismiss_leader_button": "Congeda leader",
            "confirm_button": "Conferma",
            "accept": "Accetta",
            "agree": "Accetta",
            "decline": "Rifiuta",
        }.get(nl, f"Opzione {idx + 1}")
        label = _clean(opt.text) or fb_lbl
        items.append(
            VirtualItem(
                item_id=f"event:opt:{idx}",
                label=label,
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(opt.enabled),
                checked=None,
                focused=bool(opt.focused),
                section="Opzioni",
                target_point=opt.rect.client_center if opt.rect is not None else None,
                raw_path=opt.container_path,
            )
        )

    has_enabled_close = False
    for btn_name, label in (
        ("focus_button", "Centra sull'evento"),
        ("tts_button", "Lettura vocale nativa"),
        ("speech_replay_button", "Riascolta dialogo"),
        ("message_settings_button", "Impostazioni messaggio"),
        ("event_chain_goto_button", "Vai alla catena eventi"),
        ("situation_goto_button", "Vai alla situazione"),
        ("cancel_button", "Annulla"),
        ("close", "Chiudi evento"),
        ("close_button", "Chiudi evento"),
    ):
        btn = next((w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() == btn_name), None)
        if btn is not None and btn.rect is not None and btn.rect.client_center is not None:
            if btn_name in ("close", "close_button", "cancel_button") and btn.enabled:
                has_enabled_close = True
            items.append(
                VirtualItem(
                    item_id=f"event:action:{btn_name}",
                    label=label,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(btn.enabled),
                    checked=None,
                    focused=bool(btn.focused),
                    section="Azioni",
                    target_point=btn.rect.client_center,
                    raw_path=btn.container_path,
                )
            )
    for w in vis:
        if w.kind == WidgetKind.CHECKBOX and w.name.lower() == "speech_mute_checkbox":
            items.append(
                VirtualItem(
                    item_id="event:chk:speech_mute",
                    label="Silenzia voce dialogo",
                    value="",
                    kind=VirtualItemKind.CHECKBOX,
                    enabled=bool(w.enabled),
                    checked=w.checked,
                    focused=bool(w.focused),
                    section="Azioni",
                    target_point=w.rect.client_center if w.rect is not None else None,
                    raw_path=w.container_path,
                )
            )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    return VirtualView(
        view_id="event_window",
        title="Evento",
        subtitle=title_txt,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=has_enabled_close,
    )


def format_event_announcement(view: VirtualView) -> str:
    """Format high-priority Italian announcement when a new event appears."""
    title = view.subtitle or next((i.value for i in view.items if i.item_id == "event:title"), "")
    desc = next((i.value for i in view.items if i.item_id == "event:desc"), "")
    opts = [i for i in view.items if i.item_id.startswith("event:opt:")]
    parts: list[str] = ["Nuovo evento."]
    if title:
        parts.append(f"{title}.")
    if desc:
        short_desc = desc if len(desc) <= 220 else desc[:217].rsplit(" ", 1)[0] + "..."
        parts.append(short_desc)
    if opts:
        parts.append(f"{len(opts)} opzioni disponibili. Prima opzione: {opts[0].label}.")
    return " ".join(parts)


def format_event_full_text(view: VirtualView) -> str:
    """Format full on-demand reading of event text and all options (Numpad /)."""
    parts: list[str] = []
    for item in view.items:
        if item.item_id in ("event:title", "event:chain", "event:desc") and item.value:
            parts.append(f"{item.label}: {item.value}.")
    opts = [i for i in view.items if i.item_id.startswith("event:opt:")]
    if opts:
        opt_txts = ", ".join(
            f"{idx + 1}: {o.label}" + (" (disabilitata)" if not o.enabled else "")
            for idx, o in enumerate(opts)
        )
        parts.append(f"Opzioni: {opt_txts}.")
    return " ".join(parts) if parts else "Contenuto evento non disponibile."
