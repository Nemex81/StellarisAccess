"""AST-pure dedicated NVDA views for extra politics, elections, ideology, species/gov mods, and diplomacy."""

from __future__ import annotations

from ..models import ProbeSnapshot, WidgetKind, WindowSnapshot
from .generic_view_builder import build_structured_items, clean_inline
from .models import VirtualItem, VirtualItemKind, VirtualView

_POL_META: dict[str, tuple[str, str, str]] = {
    "election_view": ("Elezione", "Candidati e Dettagli", "Voto e Selezione"),
    "democratic_election_view": ("Elezione Democratica", "Candidati e Dettagli", "Voto e Supporto"),
    "category_policies_view": ("Politiche", "Descrizione Politica", "Opzioni Disponibili"),
    "ideologies_view": ("Ideologie", "Principi e Azioni", "Gestione Ideologia"),
    "ideology_editor_view": ("Editor Ideologia", "Dettagli", "Nome, Simboli e Colori"),
    "select_new_tenet_view": ("Selezione Nuovo Principio", "Dettagli Principio", "Principi Disponibili"),
    "government_mod_window": ("Riforma Governo", "Riepilogo Impero", "Autorità e Civiche"),
    "species_mod_window": ("Modifica Specie", "Tratti e Punti", "Modelli e Azioni"),
    "species_mod_apply_window": ("Applica Modifica Specie", "Riepilogo", "Pianeti e Conferma"),
    "leader_view": ("Scheda Leader", "Dettagli e Tratti", "Azioni Leader"),
    "envoy_selection_view": ("Selezione Inviati", "Dettagli", "Inviati Disponibili"),
    "diplomatic_favors_view": ("Favori Diplomatici", "Riepilogo", "Imperi e Favori"),
    "alliance_view": ("Alleanza", "Membri e Dettagli", "Azioni Alleanza"),
    "proxy_war_view": ("Guerra per Procura", "Dettagli Operazione", "Bersagli e Conferma"),
    "trade_view": ("Scambio Diplomatico", "Bilancio Scambio", "Offerte e Richieste"),
    "diplomacy_incoming_view": ("Proposta Diplomatica", "Dettagli Proposta", "Risposta e Azioni"),
    "diplomacy_voting_view": ("Votazione Diplomatica", "Dettagli Voto", "Voto"),
    "federation_creation_view": ("Creazione Federazione", "Dettagli", "Tipo, Nome e Conferma"),
    "federation_switch_type_view": ("Cambio Tipo Federazione", "Dettagli", "Tipi e Supporto"),
    "contract_selection_view": ("Selezione Contratto", "Dettagli", "Categorie e Contratti"),
    "contract_accept_view": ("Conferma Contratto", "Dettagli Contratto", "Azioni"),
    "the_shroud": ("Il Sudario", "Patroni e Stato", "Accordi e Inviati"),
}


def build_politics_extra_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a structured Italian view for extra politics, modding, and diplomacy dialogs."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("politics_extra", "Politica e Diplomazia", "", (), (), escape_closes=True)
    vid = win.name or win.source or "politics_extra"
    title, sec_info, sec_ctrl = _POL_META.get(
        vid, _POL_META.get(win.source, ("Politica e Diplomazia", "Dettagli", "Azioni"))
    )
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    close_names = {"close", "close_button", "cancel", "cancel_button", "declinebutton"}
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
