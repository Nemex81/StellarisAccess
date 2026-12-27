"""AST-pure dedicated NVDA views for resettlement, sectors, synaptic lathe, savegame, and outliner options."""

from __future__ import annotations

from ..models import ProbeSnapshot, WidgetKind, WindowSnapshot
from .generic_view_builder import build_structured_items, clean_inline
from .models import VirtualItem, VirtualItemKind, VirtualView

_ECON_META: dict[str, tuple[str, str, str]] = {
    "manual_resettlement_view": ("Reinsediamento Manuale", "Riepilogo Pianeti", "Selezione e Spostamento"),
    "slave_pool_view": ("Mercato Schiavi", "Riepilogo", "Popolazione e Filtri"),
    "sector_edit_view": ("Gestione Settore", "Dettagli Settore", "Sistemi e Opzioni"),
    "sector_resources_transfer_view": ("Trasferimento Risorse Settore", "Risorse", "Trasferimenti"),
    "synaptic_lathe_view": ("Tornio Sinaptico", "Stato Struttura", "Distretti, Edifici e Coda"),
    "savegame_view": ("Salva Partita", "Informazioni Salvataggio", "Salvataggio ed Elenco"),
    "outliner_options": ("Opzioni Outliner", "Categorie", "Visibilità e Ordine"),
}


def build_resettlement_economy_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a structured Italian view for economy, resettlement, sector, savegame, and outliner options."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("savegame_view", "Gestione", "", (), (), escape_closes=True)
    vid = win.name or win.source or "savegame_view"
    title, sec_info, sec_ctrl = _ECON_META.get(
        vid, _ECON_META.get(win.source, ("Gestione", "Informazioni", "Controlli"))
    )
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    close_names = {"close", "close_button", "hide", "cancel", "cancel_button"}
    items.extend(
        build_structured_items(
            vis,
            prefix=vid,
            exclude_names=close_names,
            section_edit="Campi di Testo",
            section_ctrl=sec_ctrl,
            section_rows=sec_ctrl,
            section_text=sec_info,
            assign_generic_close=False,
            max_items=240,
        )
    )

    close_btn = next(
        (w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() in close_names and w.rect and w.rect.client_center),
        None,
    )
    if close_btn is not None:
        items.append(
            VirtualItem(
                item_id=f"{vid}:action:close",
                label=clean_inline(close_btn.text) or f"Chiudi {title}",
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=bool(close_btn.focused),
                section="Azioni",
                target_point=close_btn.rect.client_center,
                raw_path=close_btn.container_path,
            )
        )

    sections: list[str] = []
    for it in items:
        if it.section not in sections:
            sections.append(it.section)
    sub = next((it.label for it in items if it.kind == VirtualItemKind.TEXT and it.label), "")[:80]
    return VirtualView(
        view_id=vid,
        title=title,
        subtitle=sub,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )
