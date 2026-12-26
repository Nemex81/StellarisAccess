"""Virtualized view builder for Stellaris modal confirmation dialogs (popup_dialog)."""

from __future__ import annotations

import re

from ..models import ProbeSnapshot, WidgetKind, WindowSnapshot
from .models import VirtualItem, VirtualItemKind, VirtualView

_INLINE_TOKEN_RE = re.compile(r"(?:£[A-Za-z0-9_]+£|\|\d+\s+)")

_DECLINE_NAMES: frozenset[str] = frozenset({"declinebutton", "nobutton", "cancelbutton"})
_AGREE_NAMES: frozenset[str] = frozenset({"agreebutton", "yesbutton", "confirmbutton"})


def _clean_text(raw: str) -> str:
    return re.sub(r"\s+", " ", _INLINE_TOKEN_RE.sub("", raw)).strip()


def build_popup_dialog_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a linear NVDA view over a modal confirmation popup."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView(
            view_id="popup_dialog",
            title="Finestra di Conferma",
            subtitle="",
            sections=(),
            items=(),
            escape_closes=True,
        )

    title = "Finestra di Conferma"
    desc_parts: list[str] = []
    decline_btns: list[VirtualItem] = []
    agree_btns: list[VirtualItem] = []
    other_btns: list[VirtualItem] = []

    for idx, w in enumerate(win.widgets):
        if not w.visible or w.covered:
            continue
        wname_low = w.name.strip().lower()
        cleaned = _clean_text(w.text)
        if w.kind == WidgetKind.TEXT:
            if not cleaned:
                continue
            if wname_low == "title":
                title = cleaned
            elif cleaned not in desc_parts:
                desc_parts.append(cleaned)
        elif w.kind == WidgetKind.BUTTON:
            if not cleaned:
                if wname_low in _DECLINE_NAMES:
                    cleaned = "Annulla"
                elif wname_low in _AGREE_NAMES:
                    cleaned = "Conferma"
                else:
                    continue
            tp = w.rect.client_center if w.rect is not None else None
            if wname_low in _DECLINE_NAMES:
                decline_btns.append(
                    VirtualItem(
                        item_id="popup:decline",
                        label=cleaned,
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=w.enabled,
                        checked=None,
                        focused=w.focused,
                        section="Azioni",
                        target_point=tp,
                        raw_path=w.container_path,
                    )
                )
            elif wname_low in _AGREE_NAMES:
                agree_btns.append(
                    VirtualItem(
                        item_id="popup:agree",
                        label=cleaned,
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=w.enabled,
                        checked=None,
                        focused=w.focused,
                        section="Azioni",
                        target_point=tp,
                        raw_path=w.container_path,
                    )
                )
            else:
                other_btns.append(
                    VirtualItem(
                        item_id=f"popup:btn:{wname_low or idx}:{idx}",
                        label=cleaned,
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=w.enabled,
                        checked=None,
                        focused=w.focused,
                        section="Azioni",
                        target_point=tp,
                        raw_path=w.container_path,
                    )
                )

    description = " ".join(desc_parts)
    items: list[VirtualItem] = []
    if description:
        items.append(
            VirtualItem(
                item_id="popup:description",
                label=description,
                value="",
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Messaggio",
                target_point=None,
                raw_path="popup_dialog/description",
            )
        )
    # Place Decline/Cancel first so Enter never triggers destructive confirmation by accident.
    items.extend(decline_btns)
    items.extend(agree_btns)
    items.extend(other_btns)

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)

    return VirtualView(
        view_id="popup_dialog",
        title=title,
        subtitle=description,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def format_popup_dialog_summary(view: VirtualView) -> str:
    """Return a concise linear Italian summary of the modal confirmation popup."""
    parts = [f"{view.title}."]
    if view.subtitle:
        parts.append(view.subtitle)
    btns = [i.label for i in view.items if i.kind == VirtualItemKind.BUTTON and i.label]
    if btns:
        parts.append("Opzioni: " + ", ".join(btns) + ".")
    return " ".join(parts)
