"""AST-pure semantic NVDA views (Fascia A) for federation creation/switch, favors, alliances, proxy wars, and contracts."""

from __future__ import annotations

from ..i18n import tr
from ..models import ProbeSnapshot, WindowSnapshot
from .empire_mod_views import _build_spec_view
from .models import VirtualView


def build_federation_creation_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="federation_creation_view",
        title=tr("Creazione Federazione", "Create Federation"),
        stat_specs=(
            ("title", tr("Titolo", "Title"), ("ui_title", "title")),
            ("type", tr("Tipo federazione", "Federation type"), ("federation_type_name", "federation_type")),
            ("opinion", tr("Opinione / Accettazione", "Opinion / Acceptance"), ("opinion",)),
            ("favors", tr("Favori usati", "Favors used"), ("favors_amount",)),
            ("desc", tr("Descrizione", "Description"), ("federation_desc", "desc")),
        ),
        primary_btns=(
            ("dec_favors", tr("Riduci favori", "Decrease favors"), ("decrease_favors",), ""),
            ("inc_favors", tr("Aumenta favori", "Increase favors"), ("increase_favors",), ""),
            ("confirm", tr("Crea federazione", "Create federation"), ("confirm_button", "accept"), ""),
        ),
        close_names=("cancel_button", "cancel", "close", "close_button"),
        close_label=tr("Annulla", "Cancel"),
        sec_stats=tr("Dettagli Federazione", "Federation Details"),
        sec_body=tr("Tipi di Federazione", "Federation Types"),
        sec_act=tr("Conferma e Azioni", "Confirm and Actions"),
        prefix="fed_create",
    )


def build_federation_switch_type_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="federation_switch_type_view",
        title=tr("Cambio Tipo Federazione", "Change Federation Type"),
        stat_specs=(
            ("title", tr("Titolo", "Title"), ("ui_title",)),
            ("type", tr("Tipo proposto", "Proposed type"), ("federation_type_name", "federation_type")),
            ("voting", tr("Sistema voto", "Voting type"), ("voting_type",)),
            ("support", tr("Supporto", "Support"), ("support",)),
            ("desc", tr("Descrizione", "Description"), ("federation_desc", "desc")),
        ),
        primary_btns=(
            ("confirm", tr("Proponi cambio", "Propose change"), ("confirm_button", "accept"), ""),
        ),
        close_names=("cancel_button", "cancel", "close", "close_button"),
        close_label=tr("Annulla", "Cancel"),
        sec_stats=tr("Proposta e Supporto", "Proposal and Support"),
        sec_body=tr("Tipi e Membri", "Types and Members"),
        sec_act=tr("Conferma e Azioni", "Confirm and Actions"),
        exclude_extra=frozenset({"flag"}),
        prefix="fed_switch",
    )


def build_diplomatic_favors_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="diplomatic_favors_view",
        title=tr("Favori Diplomatici", "Diplomatic Favors"),
        stat_specs=(
            ("header", tr("Favori", "Favors"), ("diplomatic_favors_header",)),
            ("summary", tr("Riepilogo", "Summary"), ("call_in_favors_summary",)),
            ("buff", tr("Bonus peso diplomatico", "Diplomatic weight bonus"), ("diplo_weight_buff",)),
            ("total", tr("Potenza totale", "Total power"), ("total_power",)),
        ),
        primary_btns=(
            ("call_in", tr("Riscuoti favori", "Call in favors"), ("call_in_favors",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Favori", "Close Favors"),
        sec_stats=tr("Riepilogo Favori", "Favors Summary"),
        sec_body=tr("Imperi e Favori", "Empires and Favors"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"flag"}),
        prefix="favors",
    )


def build_alliance_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="alliance_view",
        title=tr("Alleanza", "Alliance"),
        stat_specs=(
            ("name", tr("Nome alleanza", "Alliance name"), ("name", "header")),
            ("date", tr("Data fondazione", "Founded"), ("alliance_date",)),
            ("planets", tr("Pianeti", "Planets"), ("planets_amount",)),
            ("ships", tr("Navi", "Ships"), ("ship_amount",)),
            ("armies", tr("Armate", "Armies"), ("armies_amount",)),
            ("opinion", tr("Opinione", "Opinion"), ("their_opinion",)),
        ),
        primary_btns=(
            ("rename", tr("Rinomina alleanza", "Rename alliance"), ("alliance_rename_button",), ""),
            ("federation", tr("Forma federazione", "Form federation"), ("federation_button", "vote_federation_button"), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Alleanza", "Close Alliance"),
        sec_stats=tr("Statistiche Alleanza", "Alliance Stats"),
        sec_body=tr("Membri", "Members"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"background", "flag"}),
        prefix="alliance",
    )


def build_proxy_war_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="proxy_war_view",
        title=tr("Guerra per Procura", "Proxy War"),
        stat_specs=(
            ("title", tr("Operazione", "Operation"), ("title", "header")),
            ("ally", tr("Alleato", "Ally"), ("ally_name",)),
            ("goal", tr("Obiettivo di guerra", "War goal"), ("war_goal_text",)),
            ("instr", tr("Istruzioni", "Instructions"), ("instructions", "ally_description")),
        ),
        primary_btns=(
            ("confirm", tr("Avvia guerra per procura", "Start proxy war"), ("confirm",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Guerra per Procura", "Close Proxy War"),
        sec_stats=tr("Riepilogo e Obiettivo", "Summary and Goal"),
        sec_body=tr("Opzioni e Bersagli", "Options and Targets"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"ally_flag", "war_goal_header"}),
        prefix="proxy_war",
    )


def build_contract_selection_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="contract_selection_view",
        title=tr("Selezione Contratto", "Contract Selection"),
        stat_specs=(
            ("title", tr("Contratti", "Contracts"), ("contract_selection_title",)),
            ("name", tr("Contratto", "Contract"), ("contract_name",)),
            ("cost", tr("Costo", "Cost"), ("contract_cost",)),
            ("desc", tr("Descrizione", "Description"), ("contract_desc",)),
        ),
        primary_btns=(
            ("accept", tr("Accetta contratto", "Accept contract"), ("accept",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Contratti", "Close Contracts"),
        sec_stats=tr("Dettagli Contratto", "Contract Details"),
        sec_body=tr("Categorie e Contratti", "Categories and Contracts"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"empire_flag", "contractors_title"}),
        prefix="contract_sel",
    )


def build_contract_accept_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="contract_accept_view",
        title=tr("Conferma Contratto", "Accept Contract"),
        stat_specs=(
            ("title", tr("Contratto", "Contract"), ("contract_title", "header_title")),
            ("issuer", tr("Committente", "Issuer"), ("contract_issuer",)),
            ("location", tr("Posizione", "Location"), ("contract_location",)),
            ("reward", tr("Ricompensa", "Reward"), ("contract_reward",)),
            ("limit", tr("Scadenza", "Time limit"), ("contract_time_limit",)),
            ("desc", tr("Descrizione", "Description"), ("contract_desc",)),
        ),
        primary_btns=(
            ("accept", tr("Accetta contratto", "Accept contract"), ("accept",), ""),
            ("focus", tr("Centra sulla posizione", "Focus location"), ("focus_button",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi", "Close"),
        sec_stats=tr("Termini Contratto", "Contract Terms"),
        sec_body=tr("Dettagli", "Details"),
        sec_act=tr("Decisione", "Decision"),
        exclude_extra=frozenset({"flag_button", "contract_location_title", "contract_reward_title"}),
        prefix="contract_acc",
    )


__all__ = [
    "build_alliance_view",
    "build_contract_accept_view",
    "build_contract_selection_view",
    "build_diplomatic_favors_view",
    "build_federation_creation_view",
    "build_federation_switch_type_view",
    "build_proxy_war_view",
]
