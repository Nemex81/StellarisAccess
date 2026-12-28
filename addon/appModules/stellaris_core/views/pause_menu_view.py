"""Virtualized view builder for Stellaris in-game pause menu (mainmenu_view.gui)."""

from __future__ import annotations

from ..i18n import tr
from ..models import ProbeSnapshot, WidgetKind, WindowSnapshot
from .models import VirtualItem, VirtualItemKind, VirtualView

_IGNORED_TOKENS = ("discord", "stellarisita_", "portrait_", "background")


def _is_decorative(name: str, path: str, label: str) -> bool:
    hay = f"{name} {path} {label}".lower()
    return any(tok in hay for tok in _IGNORED_TOKENS)


def build_pause_menu_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a linear NVDA view over the in-game pause menu."""
    win = window if window is not None else snapshot.active_window()
    sec_pause = tr("Menu di Pausa", "Pause Menu")
    if win is None:
        return VirtualView(
            view_id="pause_menu",
            title=sec_pause,
            subtitle="",
            sections=(),
            items=(),
            escape_closes=True,
        )

    candidates: list[tuple[int, VirtualItem]] = []
    for idx, w in enumerate(win.widgets):
        if not w.visible or w.covered or w.kind != WidgetKind.BUTTON:
            continue
        label = (w.text or "").strip()
        if not label or _is_decorative(w.name, w.container_path, label):
            continue
        sort_y = w.rect.client_center.y if (w.rect is not None and w.rect.client_center is not None) else 9999
        low_l = label.lower()
        hint = ""
        if ("salva" in low_l or "save" in low_l) and ("esci" in low_l or "exit" in low_l or "quit" in low_l):
            hint = tr("Salva la partita corrente e chiude Stellaris.", "Saves the current game and exits Stellaris.")
        elif "riprendi" in low_l or "resume" in low_l:
            hint = tr("Torna alla partita (anche Escape).", "Returns to game (also Escape).")
        elif "salva" in low_l or "save" in low_l:
            hint = tr("Apre il salvataggio della partita corrente.", "Opens save game dialog.")
        elif "carica" in low_l or "load" in low_l:
            hint = tr("Apre l'elenco dei salvataggi.", "Opens load game list.")
        elif "impostazioni" in low_l or "settings" in low_l:
            hint = tr("Apre le impostazioni di Stellaris.", "Opens Stellaris settings.")
        elif "menu" in low_l or "arrenditi" in low_l or "resign" in low_l:
            hint = tr("Termina la sessione e torna al menu principale.", "Ends session and returns to main menu.")
        elif "esci" in low_l or "exit" in low_l or "quit" in low_l:
            hint = tr("Chiude Stellaris tornando al desktop.", "Exits Stellaris to desktop.")
        candidates.append(
            (
                sort_y,
                VirtualItem(
                    item_id=f"pause:{w.name.lower() or idx}",
                    label=label,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=w.enabled,
                    checked=None,
                    focused=w.focused,
                    section=sec_pause,
                    target_point=w.rect.client_center if w.rect is not None else None,
                    raw_path=w.container_path,
                    hint=hint,
                ),
            )
        )

    candidates.sort(key=lambda pair: pair[0])
    items = tuple(item for _, item in candidates)
    sections = (sec_pause,) if items else ()
    return VirtualView(
        view_id="pause_menu",
        title=sec_pause,
        subtitle="",
        sections=sections,
        items=items,
        escape_closes=True,
    )
