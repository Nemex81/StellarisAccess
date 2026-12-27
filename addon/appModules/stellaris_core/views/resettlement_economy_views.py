"""AST-pure dedicated NVDA views for resettlement, sectors, synaptic lathe, savegame, and outliner options."""

from __future__ import annotations

from ..i18n import is_english, tr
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


_ECON_META_EN: dict[str, tuple[str, str, str]] = {
    "manual_resettlement_view": ("Manual Resettlement", "Planet Summary", "Selection and Transfer"),
    "slave_pool_view": ("Slave Market", "Summary", "Pops and Filters"),
    "sector_edit_view": ("Sector Management", "Sector Details", "Systems and Options"),
    "sector_resources_transfer_view": ("Sector Resource Transfer", "Resources", "Transfers"),
    "synaptic_lathe_view": ("Synaptic Lathe", "Facility Status", "Districts, Buildings, and Queue"),
    "savegame_view": ("Save Game", "Save Details", "Saving and List"),
    "outliner_options": ("Outliner Options", "Categories", "Visibility and Order"),
}


def build_resettlement_economy_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a structured bilingual (IT/EN) view for economy, resettlement, sector, savegame, and outliner options."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("savegame_view", tr("Gestione", "Management"), "", (), (), escape_closes=True)
    vid = win.name or win.source or "savegame_view"
    meta = _ECON_META_EN if is_english() else _ECON_META
    default_meta = ("Management", "Information", "Controls") if is_english() else ("Gestione", "Informazioni", "Controlli")
    title, sec_info, sec_ctrl = meta.get(vid, meta.get(win.source, default_meta))
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    close_names = {"close", "close_button", "hide", "cancel", "cancel_button"}
    items.extend(
        build_structured_items(
            vis,
            prefix=vid,
            exclude_names=close_names,
            section_edit=tr("Campi di Testo", "Text Fields"),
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
                label=clean_inline(close_btn.text) or tr(f"Chiudi {title}", f"Close {title}"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=bool(close_btn.focused),
                section=tr("Azioni", "Actions"),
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
