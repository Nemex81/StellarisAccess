"""Virtualized view builder for Stellaris main menu (frontendgui)."""

from __future__ import annotations

from ..i18n import tr
from ..models import ProbeSnapshot, WidgetKind, WindowSnapshot
from .models import VirtualItem, VirtualItemKind, VirtualView

_IGNORED_PREFIXES = ("portrait_", "character_without_room")
_IGNORED_NAMES = ("stellarisita_logo", "version_button")


def _extract_container_id(container_path: str) -> str:
    parts = [p for p in container_path.split("/") if p]
    if len(parts) >= 2:
        return parts[-2]
    return parts[-1] if parts else container_path


def _is_decorative(name: str, container_path: str) -> bool:
    low_name = name.lower()
    low_path = container_path.lower()
    if low_name in _IGNORED_NAMES:
        return True
    if any(low_name.startswith(prefix) for prefix in _IGNORED_PREFIXES):
        return True
    if any(tok in low_path for tok in ("stellarisita_logo", "portrait_")):
        return True
    return False


def build_frontend_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a clean, language-independent menu view for frontendgui."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView(
            view_id="frontendgui",
            title=tr("Menu principale", "Main Menu"),
            subtitle="",
            sections=(),
            items=(),
            escape_closes=False,
        )

    subtitle = ""
    sec_main = tr("Menu Principale", "Main Menu")
    candidates: list[tuple[int, VirtualItem]] = []
    for widget in win.widgets:
        if not widget.visible:
            continue
        if widget.kind == WidgetKind.TEXT and widget.name.lower() == "version" and widget.text:
            subtitle = widget.text
            continue
        if widget.kind != WidgetKind.BUTTON:
            continue
        if _is_decorative(widget.name, widget.container_path):
            continue
        if "/menu/buttons/" not in widget.container_path.lower():
            continue
        label = (widget.text or "").strip()
        if not label:
            continue
        center = widget.rect.client_center if widget.rect is not None else None
        sort_y = center.y if center is not None else 9999
        item_id = _extract_container_id(widget.container_path)
        low_lbl = label.lower()
        hint = ""
        if "continua" in low_lbl or "continue" in low_lbl:
            hint = tr("Riprende l'ultimo salvataggio giocato.", "Resumes the last played save.")
        elif "nuova" in low_lbl or "new game" in low_lbl:
            hint = tr("Apre la selezione impero e configurazione galassia.", "Opens empire selection and galaxy setup.")
        elif "carica" in low_lbl or "load" in low_lbl:
            hint = tr("Apre l'elenco dei salvataggi disponibili.", "Opens the list of available saves.")
        elif "impostazioni" in low_lbl or "settings" in low_lbl:
            hint = tr("Configura grafica, audio, gioco, messaggi e accessibilità.", "Configures graphics, audio, gameplay, messages, and accessibility.")
        elif "esci" in low_lbl or "exit" in low_lbl or "quit" in low_lbl:
            hint = tr("Chiude Stellaris e torna al desktop.", "Closes Stellaris and returns to desktop.")
        candidates.append(
            (
                sort_y,
                VirtualItem(
                    item_id=item_id,
                    label=label,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(widget.enabled and not widget.covered),
                    checked=None,
                    focused=bool(widget.focused),
                    section=sec_main,
                    target_point=center,
                    raw_path=widget.container_path,
                    hint=hint,
                ),
            )
        )

    candidates.sort(key=lambda pair: pair[0])
    items = tuple(item for _, item in candidates)
    sections = (sec_main,) if items else ()
    return VirtualView(
        view_id="frontendgui",
        title=tr("Menu principale", "Main Menu"),
        subtitle=subtitle,
        sections=sections,
        items=items,
        escape_closes=False,
    )
