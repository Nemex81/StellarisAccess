"""AST-pure semantic NVDA views (Fascia A) for DLC expansion screens and country_select_view."""

from __future__ import annotations

from ..i18n import tr
from ..models import ProbeSnapshot, WindowSnapshot
from .empire_mod_views import _build_spec_view
from .models import VirtualView


def build_astral_rift_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="astral_rift_view",
        title=tr("Fenditura Astrale", "Astral Rift"),
        stat_specs=(
            ("site", tr("Fenditura", "Rift"), ("header", "site_name")),
            ("stage", tr("Fase", "Stage"), ("chapter_subtitle", "difficulty_type_value")),
            ("clues", tr("Indizi", "Clues"), ("clues_value",)),
            ("bonus", tr("Bonus leader", "Leader bonus"), ("leader_bonus_value",)),
            ("diff", tr("Difficoltà", "Difficulty"), ("difficulty_index",)),
        ),
        primary_btns=(
            ("next_stage", tr("Fase successiva", "Next stage"), ("next_stage_button", "stage_button"), ""),
            ("goto", tr("Vai alla fenditura", "Go to rift"), ("goto_site_button",), ""),
            ("tts", tr("Leggi con sintesi nativa", "Read with native TTS"), ("tts_button",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Fenditura Astrale", "Close Astral Rift"),
        sec_stats=tr("Stato Fenditura", "Rift Status"),
        sec_body=tr("Storia e Opzioni", "Story and Options"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"clues_text", "difficulty_type_text", "leader_bonus_text"}),
        prefix="astral_rift",
    )


def build_cosmic_storm_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="cosmic_storm_visible_view",
        title=tr("Tempesta Cosmica", "Cosmic Storm"),
        stat_specs=(
            ("title", tr("Tempesta", "Storm"), ("Title", "title")),
            ("desc", tr("Descrizione", "Description"), ("Desc", "desc")),
        ),
        primary_btns=(
            ("focus", tr("Centra sulla tempesta", "Focus storm"), ("focus",), ""),
            ("confirm", tr("Conferma", "Confirm"), ("confirm",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Tempesta Cosmica", "Close Cosmic Storm"),
        sec_stats=tr("Dettagli Tempesta", "Storm Details"),
        sec_body=tr("Informazioni", "Information"),
        sec_act=tr("Azioni", "Actions"),
        prefix="cosmic_storm",
    )


def build_tempest_relic_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="the_tempest_invocator_relic_view",
        title=tr("Invocatore della Tempesta", "Tempest Invocator"),
        stat_specs=(
            ("header", tr("Reliquia", "Relic"), ("header_text",)),
            ("body", tr("Effetto", "Effect"), ("body_text",)),
        ),
        primary_btns=(),
        close_names=("close_button", "close"),
        close_label=tr("Chiudi", "Close"),
        sec_stats=tr("Stato Reliquia", "Relic Status"),
        sec_body=tr("Azioni Reliquia", "Relic Actions"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"flag"}),
        prefix="tempest_relic",
    )


def build_synaptic_lathe_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="synaptic_lathe_view",
        title=tr("Tornio Sinaptico", "Synaptic Lathe"),
        stat_specs=(
            ("crisis", tr("Livello crisi", "Crisis level"), ("crisis_level",)),
            ("colony", tr("Tipo colonia", "Colony type"), ("colony_type_text",)),
            ("sprawl", tr("Dimensione impero", "Empire sprawl"), ("empire_sprawl",)),
            ("hab", tr("Abitabilità", "Habitability"), ("habitability",)),
            ("amenities", tr("Servizi", "Amenities"), ("amenities_usage",)),
        ),
        primary_btns=(
            ("crisis", tr("Apri pannello crisi", "Open crisis panel"), ("go_to_crisis",), ""),
            ("next_planet", tr("Pianeta successivo", "Next planet"), ("next_planet",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Tornio Sinaptico", "Close Synaptic Lathe"),
        sec_stats=tr("Stato Tornio", "Lathe Status"),
        sec_body=tr("Distretti, Edifici e Risorse", "Districts, Buildings, and Resources"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"background", "flag"}),
        prefix="synaptic",
    )


def build_ship_designer_creatures_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="ship_designer_creatures",
        title=tr("Progettista Creature", "Creature Designer"),
        stat_specs=(
            ("name", tr("Creatura", "Creature"), ("design_name", "name")),
            ("stage", tr("Fase", "Stage"), ("bioship_stage",)),
            ("stats", tr("Statistiche", "Stats"), ("stats",)),
        ),
        primary_btns=(
            ("save", tr("Salva progetto", "Save design"), ("save_and_close",), ""),
            ("delete", tr("Elimina progetto", "Delete design"), ("delete",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Progettista Creature", "Close Creature Designer"),
        sec_stats=tr("Specifiche e Fasi", "Specs and Stages"),
        sec_body=tr("Mutazioni e Slot", "Mutations and Slots"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"3d_view", "3d_view_creature_designer", "render_target", "border_mask"}),
        prefix="creatures",
    )


def build_waystation_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="waystation_view",
        title=tr("Stazione di Transito", "Waystation"),
        stat_specs=(
            ("name", tr("Nome", "Name"), ("name",)),
            ("class", tr("Classe", "Class"), ("current_class_name",)),
            ("colonies", tr("Colonie", "Colonies"), ("colonies_count",)),
            ("cloaking", tr("Occultamento", "Cloaking"), ("cloaking_status",)),
            ("modifiers", tr("Modificatori", "Modifiers"), ("modifiers_text",)),
        ),
        primary_btns=(
            ("upgrade", tr("Potenzia stazione", "Upgrade station"), ("upgrade",), ""),
            ("retrofit", tr("Riconverti", "Retrofit"), ("retrofit",), ""),
            ("dismantle", tr("Smantella stazione", "Dismantle station"), ("dismantle",), ""),
            ("goto", tr("Centra sulla stazione", "Focus station"), ("goto",), ""),
            ("rename", tr("Rinomina stazione", "Rename station"), ("starbase_rename_button",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Stazione di Transito", "Close Waystation"),
        sec_stats=tr("Stato Stazione", "Station Status"),
        sec_body=tr("Moduli e Code", "Modules and Queues"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"flag", "modules_label", "stats_label", "stockpile_label"}),
        prefix="waystation",
    )


def build_waystation_network_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="waystation_network_view",
        title=tr("Rete Stazioni di Transito", "Waystation Network"),
        stat_specs=(
            ("name", tr("Rete", "Network"), ("name",)),
            ("stations", tr("Stazioni", "Stations"), ("stations_count",)),
            ("colonies", tr("Colonie", "Colonies"), ("colonies_count",)),
            ("stockpile", tr("Scorte", "Stockpile"), ("stockpile_status",)),
            ("modifiers", tr("Modificatori", "Modifiers"), ("modifiers_text",)),
        ),
        primary_btns=(
            ("open_line", tr("Apri linea", "Open line"), ("open_wayline_button",), ""),
            ("rename", tr("Rinomina rete", "Rename network"), ("rename_button",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Rete", "Close Network"),
        sec_stats=tr("Riepilogo Rete", "Network Summary"),
        sec_body=tr("Stazioni", "Stations"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"background", "owner_flag", "system_owner_flag", "modifiers_info_label"}),
        prefix="waynet",
    )


def build_ideologies_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="ideologies_view",
        title=tr("Ideologie", "Ideologies"),
        stat_specs=(
            ("header", tr("Ideologia", "Ideology"), ("header",)),
            ("leader", tr("Delegato", "Delegate"), ("leader_name", "no_leader")),
        ),
        primary_btns=(
            ("assign", tr("Assegna delegato", "Assign delegate"), ("assign_button",), ""),
            ("edit_name", tr("Personalizza nome", "Customize name"), ("customize_ideology_button_name",), ""),
            ("edit_flag", tr("Personalizza simbolo", "Customize emblem"), ("customize_ideology_button_flag",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Ideologie", "Close Ideologies"),
        sec_stats=tr("Principi e Delegati", "Tenets and Delegates"),
        sec_body=tr("Gestione Ideologia", "Ideology Management"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"delegates_container_background", "empire_flag_button"}),
        prefix="ideologies",
    )


def build_ideology_editor_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="ideology_editor_view",
        title=tr("Editor Ideologia", "Ideology Editor"),
        stat_specs=(("cat", tr("Categoria", "Category"), ("selected_category_name",)),),
        primary_btns=(
            ("random", tr("Nome casuale", "Randomize name"), ("randomize_name",), ""),
            ("validate", tr("Conferma ideologia", "Validate ideology"), ("validate_button",), ""),
        ),
        close_names=("close", "close_button", "cancel"),
        close_label=tr("Chiudi Editor", "Close Editor"),
        sec_stats=tr("Nome e Categoria", "Name and Category"),
        sec_body=tr("Simboli e Colori", "Symbols and Colors"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"bg1", "flag", "lbl1"}),
        prefix="ideo_edit",
    )


def build_select_new_tenet_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="select_new_tenet_view",
        title=tr("Selezione Nuovo Principio", "Select New Tenet"),
        stat_specs=(
            ("header", tr("Selezione", "Selection"), ("header",)),
            ("name", tr("Principio", "Tenet"), ("tenet_name",)),
            ("desc", tr("Descrizione", "Description"), ("tenet_desc",)),
        ),
        primary_btns=(
            ("confirm", tr("Conferma principio", "Confirm tenet"), ("confirm_button",), ""),
            ("reroll", tr("Rigenera scelte", "Reroll choices"), ("reroll_button",), ""),
        ),
        close_names=("close_button", "close"),
        close_label=tr("Chiudi", "Close"),
        sec_stats=tr("Dettagli Principio", "Tenet Details"),
        sec_body=tr("Principi Disponibili", "Available Tenets"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"priority_tenet_source_icon"}),
        prefix="tenet_sel",
    )


def build_country_select_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="country_select_view",
        title=tr("Selezione Impero", "Empire Selection"),
        stat_specs=(
            ("title", tr("Selezione", "Selection"), ("country_select_title",)),
            ("name", tr("Impero", "Empire"), ("country_name",)),
            ("gov", tr("Governo", "Government"), ("government",)),
            ("colonies", tr("Colonie", "Colonies"), ("colonies",)),
            ("fleet", tr("Potenza flotta", "Fleet power"), ("fleet_power",)),
            ("alliance", tr("Alleanza", "Alliance"), ("alliance",)),
        ),
        primary_btns=(),
        close_names=("quit", "close", "close_button"),
        close_label=tr("Esci", "Quit"),
        sec_stats=tr("Dettagli Impero", "Empire Details"),
        sec_body=tr("Imperi e Risorse", "Empires and Resources"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"background"}),
        prefix="country_sel",
    )


__all__ = [
    "build_astral_rift_view",
    "build_cosmic_storm_view",
    "build_country_select_view",
    "build_ideologies_view",
    "build_ideology_editor_view",
    "build_select_new_tenet_view",
    "build_ship_designer_creatures_view",
    "build_synaptic_lathe_view",
    "build_tempest_relic_view",
    "build_waystation_network_view",
    "build_waystation_view",
]
