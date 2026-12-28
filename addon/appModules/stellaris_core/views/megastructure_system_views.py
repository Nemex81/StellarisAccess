"""AST-pure dedicated NVDA views for megastructures, waystations, databank, endscreen, music, and system UI."""

from __future__ import annotations

from ..i18n import is_english, tr
from ..models import ProbeSnapshot, WidgetKind, WindowSnapshot
from .generic_view_builder import build_structured_items, clean_inline, enrich_generic_items_hints
from .models import VirtualItem, VirtualItemKind, VirtualView

_SYS_META: dict[str, tuple[str, str, str]] = {
    "megastructure_view": ("Megastruttura", "Stato e Moduli", "Azioni e Cantiere"),
    "megastructure_selection": ("Selezione Megastruttura", "Costi e Dettagli", "Megastrutture Disponibili"),
    "waystation_view": ("Stazione di Transito", "Stato Stazione", "Moduli e Azioni"),
    "waystation_network_view": ("Rete Stazioni di Transito", "Riepilogo Rete", "Stazioni"),
    "destination_selection": ("Selezione Destinazione", "Informazioni", "Destinazioni"),
    "databank_window": ("Banca Dati", "Voci e Concetti", "Ricerca e Filtri"),
    "endscreen": ("Fine Partita", "Classifica e Riepilogo", "Azioni Finali"),
    "endscreen_alt": ("Fine Partita", "Classifica e Riepilogo", "Azioni Finali"),
    "musicplayer": ("Lettore Musicale", "Brano", "Controlli e Brani"),
    "advisor_window": ("Consigliere", "Suggerimento", "Azioni Consigliere"),
    "tutorial_mission_window": ("Missione Tutorial", "Istruzioni", "Argomenti e Azioni"),
    "tutorial_mission_window_docked": ("Missione Tutorial", "Istruzioni", "Azioni"),
    "additional_content": ("Contenuti Aggiuntivi", "Dettagli Contenuti", "Filtri e Selezione"),
    "credits": ("Crediti", "Riconoscimenti", "Azioni"),
    "startup_info_view": ("Informazioni Iniziali", "Messaggio", "Azioni"),
    "focus_completed": ("Focus Completato", "Ricompensa", "Azioni"),
    "focus_progression": ("Progressione Focus", "Stato Percorso", "Tappe e Azioni"),
    "bottombar_help_menu": ("Menu Aiuto", "Voci Aiuto", "Azioni"),
}


_SYS_META_EN: dict[str, tuple[str, str, str]] = {
    "megastructure_view": ("Megastructure", "Status and Modules", "Actions and Shipyard"),
    "megastructure_selection": ("Megastructure Selection", "Costs and Details", "Available Megastructures"),
    "waystation_view": ("Waystation", "Station Status", "Modules and Actions"),
    "waystation_network_view": ("Waystation Network", "Network Summary", "Stations"),
    "destination_selection": ("Destination Selection", "Information", "Destinations"),
    "databank_window": ("Databank", "Entries and Concepts", "Search and Filters"),
    "endscreen": ("End Screen", "Ranking and Summary", "Final Actions"),
    "endscreen_alt": ("End Screen", "Ranking and Summary", "Final Actions"),
    "musicplayer": ("Music Player", "Track", "Controls and Tracks"),
    "advisor_window": ("Advisor", "Tip", "Advisor Actions"),
    "tutorial_mission_window": ("Tutorial Mission", "Instructions", "Topics and Actions"),
    "tutorial_mission_window_docked": ("Tutorial Mission", "Instructions", "Actions"),
    "additional_content": ("Additional Content", "Content Details", "Filters and Selection"),
    "credits": ("Credits", "Acknowledgments", "Actions"),
    "startup_info_view": ("Startup Information", "Message", "Actions"),
    "focus_completed": ("Focus Completed", "Reward", "Actions"),
    "focus_progression": ("Focus Progression", "Path Status", "Milestones and Actions"),
    "bottombar_help_menu": ("Help Menu", "Help Entries", "Actions"),
}


def build_megastructure_system_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a structured bilingual (IT/EN) view for megastructures, databank, endscreen, music, and system UI."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("system_view", tr("Finestra di Sistema", "System Window"), "", (), (), escape_closes=True)
    vid = win.name or win.source or "system_view"
    meta = _SYS_META_EN if is_english() else _SYS_META
    default_meta = ("System Window", "Information", "Controls") if is_english() else ("Finestra di Sistema", "Informazioni", "Controlli")
    title, sec_info, sec_ctrl = meta.get(vid, meta.get(win.source, default_meta))
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    close_names = {"close", "close_button", "cancel", "cancel_button", "back", "back_button"}
    items.extend(
        build_structured_items(
            vis,
            prefix=vid,
            exclude_names=close_names,
            section_edit=tr("Ricerca e Testo", "Search and Text"),
            section_ctrl=sec_ctrl,
            section_rows=sec_ctrl,
            section_text=sec_info,
            assign_generic_close=False,
            max_items=240,
            info_first=(vid in ("advisor_window", "tutorial_mission_window", "tutorial_mission_window_docked", "startup_info_view", "focus_completed", "credits")),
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
                clipped=bool(close_btn.clipped),
            )
        )

    items = enrich_generic_items_hints(items)
    dd_sec_lbl = tr("Opzioni Menu a Tendina", "Dropdown Options")
    fk = f"{vid}:dropdown" if any(i.section == dd_sec_lbl for i in items) else ""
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
        focus_key=fk,
    )
