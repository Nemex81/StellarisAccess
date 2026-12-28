"""AST-pure dedicated NVDA views for extra politics, elections, ideology, species/gov mods, and diplomacy."""

from __future__ import annotations

from ..i18n import is_english, tr
from ..models import ProbeSnapshot, WidgetKind, WindowSnapshot
from .generic_view_builder import build_structured_items, clean_inline, enrich_generic_items_hints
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


_POL_META_EN: dict[str, tuple[str, str, str]] = {
    "election_view": ("Election", "Candidates and Details", "Vote and Selection"),
    "democratic_election_view": ("Democratic Election", "Candidates and Details", "Vote and Support"),
    "category_policies_view": ("Policies", "Policy Description", "Available Options"),
    "ideologies_view": ("Ideologies", "Tenets and Actions", "Ideology Management"),
    "ideology_editor_view": ("Ideology Editor", "Details", "Name, Symbols, and Colors"),
    "select_new_tenet_view": ("Select New Tenet", "Tenet Details", "Available Tenets"),
    "government_mod_window": ("Reform Government", "Empire Summary", "Authority and Civics"),
    "species_mod_window": ("Modify Species", "Traits and Points", "Templates and Actions"),
    "species_mod_apply_window": ("Apply Species Modification", "Summary", "Planets and Confirm"),
    "leader_view": ("Leader View", "Details and Traits", "Leader Actions"),
    "envoy_selection_view": ("Envoy Selection", "Details", "Available Envoys"),
    "diplomatic_favors_view": ("Diplomatic Favors", "Summary", "Empires and Favors"),
    "alliance_view": ("Alliance", "Members and Details", "Alliance Actions"),
    "proxy_war_view": ("Proxy War", "Operation Details", "Targets and Confirm"),
    "trade_view": ("Diplomatic Trade", "Trade Balance", "Offers and Requests"),
    "diplomacy_incoming_view": ("Diplomatic Offer", "Offer Details", "Response and Actions"),
    "diplomacy_voting_view": ("Diplomatic Vote", "Vote Details", "Vote"),
    "federation_creation_view": ("Create Federation", "Details", "Type, Name, and Confirm"),
    "federation_switch_type_view": ("Switch Federation Type", "Details", "Types and Support"),
    "contract_selection_view": ("Contract Selection", "Details", "Categories and Contracts"),
    "contract_accept_view": ("Confirm Contract", "Contract Details", "Actions"),
    "the_shroud": ("The Shroud", "Patrons and Status", "Covenants and Envoys"),
}


def build_politics_extra_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a structured bilingual (IT/EN) view for extra politics, modding, and diplomacy dialogs."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("politics_extra", tr("Politica e Diplomazia", "Politics and Diplomacy"), "", (), (), escape_closes=True)
    vid = win.name or win.source or "politics_extra"
    meta = _POL_META_EN if is_english() else _POL_META
    default_meta = ("Politics and Diplomacy", "Details", "Actions") if is_english() else ("Politica e Diplomazia", "Dettagli", "Azioni")
    title, sec_info, sec_ctrl = meta.get(vid, meta.get(win.source, default_meta))
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    close_names = {"close", "close_button", "cancel", "cancel_button", "declinebutton"}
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
            info_first=(vid in ("diplomacy_incoming_view", "contract_accept_view")),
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
