"""AST-pure semantic NVDA views (Fascia A) for megastructures, Shroud, slave market, ambient objects, and destinations."""

from __future__ import annotations

from ..i18n import tr
from ..models import ProbeSnapshot, WindowSnapshot
from .empire_mod_views import _build_spec_view
from .models import VirtualView


def build_megastructure_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="megastructure_view",
        title=tr("Megastruttura", "Megastructure"),
        stat_specs=(
            ("name", tr("Nome", "Name"), ("name", "title")),
            ("subtitle", tr("Stato", "Status"), ("subtitle", "upgrade_remaining")),
            ("cost", tr("Costo", "Cost"), ("cost",)),
            ("time", tr("Tempo", "Time"), ("time",)),
            ("prod", tr("Produzione", "Production"), ("production_amount",)),
            ("upkeep", tr("Mantenimento", "Upkeep"), ("upkeep_amount",)),
            ("effects", tr("Effetti", "Effects"), ("effects_desc", "desc")),
        ),
        primary_btns=(
            ("complete", tr("Completa / Potenzia", "Complete / Upgrade"), ("complete",), ""),
            ("dismantle", tr("Smantella megastruttura", "Dismantle megastructure"), ("dismantle",), ""),
            ("abort", tr("Annulla smantellamento", "Abort dismantle"), ("abort_dismantle",), ""),
            ("focus", tr("Centra sulla megastruttura", "Focus megastructure"), ("focus",), ""),
            ("catalog", tr("Apri catalogo", "Open catalog"), ("open_catalog",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Megastruttura", "Close Megastructure"),
        sec_stats=tr("Stato e Produzione", "Status and Production"),
        sec_body=tr("Moduli e Code", "Modules and Queues"),
        sec_act=tr("Azioni Megastruttura", "Megastructure Actions"),
        exclude_extra=frozenset({"box", "flag", "modules_label"}),
        prefix="mega",
    )


def build_megastructure_selection_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="megastructure_selection",
        title=tr("Selezione Megastruttura", "Megastructure Selection"),
        stat_specs=(
            ("title", tr("Selezione", "Selection"), ("title",)),
            ("name", tr("Megastruttura", "Megastructure"), ("name",)),
            ("cost", tr("Costo", "Cost"), ("cost",)),
            ("details", tr("Dettagli", "Details"), ("details",)),
        ),
        primary_btns=(),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Selezione", "Close Selection"),
        sec_stats=tr("Costi e Dettagli", "Costs and Details"),
        sec_body=tr("Megastrutture Disponibili", "Available Megastructures"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"render_target"}),
        prefix="mega_sel",
    )


def build_the_shroud_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="the_shroud",
        title=tr("Il Sudario", "The Shroud"),
        stat_specs=(
            ("name", tr("Stato Sudario", "Shroud Status"), ("name",)),
            ("attunement", tr("Sintonia", "Attunement"), ("attunement", "deed_attunement")),
            ("envoys", tr("Inviati assegnati", "Assigned envoys"), ("envoys",)),
            ("cost", tr("Costo accordo", "Accord cost"), ("accord_cost",)),
        ),
        primary_btns=(
            ("assign_envoy", tr("Assegna inviato", "Assign envoy"), ("assign_envoy_button",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Sudario", "Close Shroud"),
        sec_stats=tr("Sintonia e Stato", "Attunement and Status"),
        sec_body=tr("Accordi e Scelte", "Accords and Choices"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"icon"}),
        prefix="shroud",
    )


def build_slave_pool_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="slave_pool_view",
        title=tr("Mercato Schiavi", "Slave Market"),
        stat_specs=(
            ("title", tr("Mercato", "Market"), ("title",)),
            ("selected", tr("Specie selezionata", "Selected species"), ("selected_species", "species")),
            ("price", tr("Prezzo stimato", "Estimated price"), ("estimated_price", "cost_summary")),
        ),
        primary_btns=(
            ("sell", tr("Metti sul mercato", "Put on market"), ("put_on_market",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Mercato Schiavi", "Close Slave Market"),
        sec_stats=tr("Riepilogo e Prezzi", "Summary and Prices"),
        sec_body=tr("Popolazione e Filtri", "Population and Filters"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"background", "pop_background"}),
        prefix="slave_pool",
    )


def build_ambient_object_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="ambient_object_view",
        title=tr("Oggetto Spaziale", "Space Object"),
        stat_specs=(
            ("name", tr("Oggetto", "Object"), ("name",)),
            ("desc", tr("Descrizione", "Description"), ("desc",)),
        ),
        primary_btns=(
            ("focus", tr("Centra sull'oggetto", "Focus object"), ("focus",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Oggetto Spaziale", "Close Space Object"),
        sec_stats=tr("Dettagli Oggetto", "Object Details"),
        sec_body=tr("Informazioni", "Information"),
        sec_act=tr("Azioni", "Actions"),
        prefix="ambient",
    )


def build_destination_selection_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="destination_selection",
        title=tr("Selezione Destinazione", "Destination Selection"),
        stat_specs=(("title", tr("Selezione", "Selection"), ("title",)),),
        primary_btns=(),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi", "Close"),
        sec_stats=tr("Informazioni", "Information"),
        sec_body=tr("Destinazioni Disponibili", "Available Destinations"),
        sec_act=tr("Azioni", "Actions"),
        prefix="dest_sel",
    )


__all__ = [
    "build_ambient_object_view",
    "build_destination_selection_view",
    "build_megastructure_selection_view",
    "build_megastructure_view",
    "build_slave_pool_view",
    "build_the_shroud_view",
]
