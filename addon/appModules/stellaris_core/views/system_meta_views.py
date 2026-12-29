"""AST-pure semantic NVDA views (Fascia A) for endscreen, tutorials, databank, music player, and system meta screens."""

from __future__ import annotations

from ..i18n import tr
from ..models import ProbeSnapshot, WindowSnapshot
from .empire_mod_views import _build_spec_view
from .models import VirtualView


def build_endscreen_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    win = window if window is not None else snapshot.active_window()
    vid = (win.name or win.source or "endscreen") if win is not None else "endscreen"
    return _build_spec_view(
        snapshot, win,
        view_id=vid,
        title=tr("Fine Partita", "Game Over"),
        stat_specs=(
            ("desc", tr("Esito", "Outcome"), ("game_over_desc",)),
            ("name", tr("Impero", "Empire"), ("name",)),
            ("score", tr("Punteggio", "Score"), ("score",)),
            ("economy", tr("Economia", "Economy"), ("economy",)),
            ("fleet", tr("Potenza flotta", "Fleet power"), ("fleet_power",)),
            ("research", tr("Ricerca", "Research"), ("research",)),
            ("gov", tr("Governo", "Government"), ("goverment_type",)),
            ("ideology", tr("Ideologia", "Ideology"), ("ideology_name",)),
            ("planet", tr("Pianeta", "Planet"), ("planet_name",)),
        ),
        primary_btns=(
            ("observe", tr("Osserva partita", "Observe game"), ("observe",), ""),
            ("resign", tr("Ritirati", "Resign"), ("resign",), ""),
            ("sort_score", tr("Ordina per punteggio", "Sort by score"), ("sort_score",), ""),
            ("sort_name", tr("Ordina per nome", "Sort by name"), ("sort_name",), ""),
            ("sort_economy", tr("Ordina per economia", "Sort by economy"), ("sort_economy",), ""),
            ("sort_fleet", tr("Ordina per flotta", "Sort by fleet power"), ("sort_fleet_power",), ""),
            ("sort_research", tr("Ordina per ricerca", "Sort by research"), ("sort_research",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Fine Partita", "Close Game Over"),
        sec_stats=tr("Risultati Partita", "Game Results"),
        sec_body=tr("Classifica Imperi", "Empire Rankings"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"background", "planetoid_render_target"}),
        prefix="endscreen",
    )


def build_advisor_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="advisor_window",
        title=tr("Consigliere", "Advisor"),
        stat_specs=(
            ("title", tr("Titolo", "Title"), ("title",)),
            ("desc", tr("Descrizione", "Description"), ("description",)),
            ("text", tr("Messaggio", "Message"), ("text",)),
        ),
        primary_btns=(
            ("advisor", tr("Consigliere", "Advisor"), ("advisor_button",), ""),
            ("tts", tr("Leggi con sintesi nativa", "Read with native TTS"), ("tts_button",), ""),
        ),
        close_names=("close_button", "close"),
        close_label=tr("Chiudi Consigliere", "Close Advisor"),
        sec_stats=tr("Messaggio Consigliere", "Advisor Message"),
        sec_body=tr("Dettagli", "Details"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"3d_view"}),
        prefix="advisor",
    )


def build_tutorial_mission_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="tutorial_mission_window",
        title=tr("Missione Tutorial", "Tutorial Mission"),
        stat_specs=(
            ("title", tr("Missione", "Mission"), ("title",)),
            ("header", tr("Argomento", "Topic"), ("header",)),
            ("desc", tr("Descrizione", "Description"), ("desc",)),
            ("instructions", tr("Istruzioni", "Instructions"), ("instructions",)),
            ("text", tr("Testo", "Text"), ("text",)),
        ),
        primary_btns=(
            ("toggle_topic", tr("Cambia argomento", "Toggle topic"), ("toggle_topic",), ""),
            ("action", tr("Azione missione", "Mission action"), ("button",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Missione Tutorial", "Close Tutorial Mission"),
        sec_stats=tr("Dettagli Missione", "Mission Details"),
        sec_body=tr("Passi Tutorial", "Tutorial Steps"),
        sec_act=tr("Azioni", "Actions"),
        prefix="tut_mission",
    )


def build_tutorial_docked_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="tutorial_mission_window_docked",
        title=tr("Missione Tutorial", "Tutorial Mission"),
        stat_specs=(
            ("title", tr("Missione", "Mission"), ("title",)),
            ("instructions", tr("Istruzioni", "Instructions"), ("instructions",)),
        ),
        primary_btns=(
            ("open_view", tr("Apri missione tutorial", "Open tutorial mission"), ("open_tutorial_mission_view",), ""),
            ("completed", tr("Segna completata", "Mark completed"), ("completed",), ""),
            ("show", tr("Mostra", "Show"), ("show",), ""),
            ("hide", tr("Nascondi", "Hide"), ("hide",), ""),
        ),
        close_names=("close", "hide"),
        close_label=tr("Nascondi Missione Tutorial", "Hide Tutorial Mission"),
        sec_stats=tr("Obiettivo Attuale", "Current Objective"),
        sec_body=tr("Dettagli", "Details"),
        sec_act=tr("Azioni", "Actions"),
        prefix="tut_docked",
    )


def build_focus_completed_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="focus_completed",
        title=tr("Focus Completato", "Focus Completed"),
        stat_specs=(
            ("title", tr("Titolo", "Title"), ("title",)),
            ("name", tr("Focus", "Focus"), ("name",)),
        ),
        primary_btns=(
            ("confirm", tr("Conferma", "Confirm"), ("button",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi", "Close"),
        sec_stats=tr("Obiettivo Completato", "Completed Objective"),
        sec_body=tr("Ricompense", "Rewards"),
        sec_act=tr("Azioni", "Actions"),
        prefix="focus_done",
    )


def build_focus_progression_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="focus_progression",
        title=tr("Progressione Focus", "Focus Progression"),
        stat_specs=(
            ("title", tr("Titolo", "Title"), ("title",)),
            ("type", tr("Categoria", "Category"), ("type",)),
            ("reward", tr("Ricompensa", "Reward"), ("reward",)),
        ),
        primary_btns=(),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi", "Close"),
        sec_stats=tr("Stato Progressione", "Progression Status"),
        sec_body=tr("Dettagli", "Details"),
        sec_act=tr("Azioni", "Actions"),
        prefix="focus_prog",
    )


def build_databank_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="databank_window",
        title=tr("Banca Dati", "Databank"),
        stat_specs=(
            ("header", tr("Intestazione", "Header"), ("header",)),
            ("concept", tr("Concetto", "Concept"), ("concept_name",)),
            ("category", tr("Categoria", "Category"), ("concept_category",)),
            ("desc", tr("Descrizione", "Description"), ("description",)),
            ("count", tr("Risultati", "Results"), ("results_count_text",)),
            ("selected", tr("Selezione", "Selected"), ("selected",)),
        ),
        primary_btns=(
            ("sort_name", tr("Ordina per nome", "Sort by name"), ("name_sort_button",), ""),
            ("sort_category", tr("Ordina per categoria", "Sort by category"), ("category_sort_button",), ""),
            ("clear_filter", tr("Cancella filtro", "Clear filter"), ("clear_filter",), ""),
            ("tts", tr("Leggi con sintesi nativa", "Read with native TTS"), ("tts_button",), ""),
            ("wiki", tr("Apri Wiki", "Open Wiki"), ("wiki",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Banca Dati", "Close Databank"),
        sec_stats=tr("Voce Selezionata", "Selected Entry"),
        sec_body=tr("Elenco Concetti e Ricerca", "Concepts List and Search"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"bg"}),
        prefix="databank",
        edit_labels={"filter_edit": tr("Cerca nella Banca Dati", "Search Databank")},
    )


def build_musicplayer_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="musicplayer",
        title=tr("Lettore Musicale", "Music Player"),
        stat_specs=(
            ("track", tr("Brano", "Track"), ("track_name",)),
            ("label", tr("Etichetta", "Label"), ("track_label",)),
            ("elapsed", tr("Trascorso", "Elapsed"), ("track_elapsed",)),
            ("duration", tr("Durata", "Duration"), ("track_duration",)),
            ("length", tr("Lunghezza", "Length"), ("track_length",)),
        ),
        primary_btns=(
            ("play", tr("Riproduci o Pausa", "Play or Pause"), ("play_button",), ""),
            ("prev", tr("Brano precedente", "Previous track"), ("prev_button",), ""),
            ("next", tr("Brano successivo", "Next track"), ("next_button",), ""),
            ("shuffle", tr("Riproduzione casuale", "Shuffle"), ("shuffle_button",), ""),
        ),
        close_names=("close_button", "close"),
        close_label=tr("Chiudi Lettore Musicale", "Close Music Player"),
        sec_stats=tr("In Riproduzione", "Now Playing"),
        sec_body=tr("Elenco Brani", "Track List"),
        sec_act=tr("Controlli Lettore", "Player Controls"),
        exclude_extra=frozenset({
            "scrollbar_sliderbutton",
            "scrollbar_trackbutton",
            "scrollbar_downbutton",
            "scrollbar_upbutton",
        }),
        prefix="music",
    )


def build_bottombar_help_menu_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="bottombar_help_menu",
        title=tr("Menu Aiuto", "Help Menu"),
        stat_specs=(
            ("title", tr("Aiuto", "Help"), ("help_menu_title_text",)),
        ),
        primary_btns=(
            ("get_started", tr("Guida rapida", "Get Started"), ("get_started_button",), ""),
            ("hud_tutorial", tr("Tutorial HUD", "HUD Tutorial"), ("hud_tutorial_button",), ""),
            ("wiki", tr("Apri Wiki", "Open Wiki"), ("wiki_button",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Menu Aiuto", "Close Help Menu"),
        sec_stats=tr("Informazioni", "Information"),
        sec_body=tr("Risorse di Aiuto", "Help Resources"),
        sec_act=tr("Azioni", "Actions"),
        prefix="help_menu",
    )


def build_startup_info_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="startup_info_view",
        title=tr("Informazioni Iniziali", "Startup Information"),
        stat_specs=(
            ("header", tr("Intestazione", "Header"), ("header",)),
            ("text", tr("Messaggio", "Message"), ("text",)),
            ("forum_link", tr("Forum", "Forum"), ("forum_link_text",)),
        ),
        primary_btns=(
            ("forum", tr("Apri Forum", "Open Forum"), ("forum",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi", "Close"),
        sec_stats=tr("Messaggio Iniziale", "Startup Message"),
        sec_body=tr("Opzioni", "Options"),
        sec_act=tr("Azioni", "Actions"),
        prefix="startup_info",
    )


def build_additional_content_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="additional_content",
        title=tr("Contenuti Aggiuntivi", "Additional Content"),
        stat_specs=(
            ("category", tr("Categoria", "Category"), ("category",)),
            ("plans", tr("Piani", "Plans"), ("plans_title",)),
            ("included", tr("Contenuti inclusi", "Included content"), ("included_content_title",)),
            ("desc", tr("Descrizione", "Description"), ("description",)),
            ("price", tr("Prezzo", "Price"), ("price",)),
            ("discount", tr("Sconto", "Discount"), ("discount",)),
            ("base_price", tr("Prezzo base", "Base price"), ("base_price",)),
            ("error", tr("Errore", "Error"), ("error_text",)),
        ),
        primary_btns=(
            ("store", tr("Vai al negozio", "Go to store"), ("go_to_store_button",), ""),
            ("close_shot", tr("Chiudi schermata ingrandita", "Close enlarged screenshot"), ("close_focused_screenshot",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Contenuti Aggiuntivi", "Close Additional Content"),
        sec_stats=tr("Dettagli DLC", "DLC Details"),
        sec_body=tr("Catalogo e Filtri", "Catalog and Filters"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({
            "3d_view",
            "debug_resize",
            "dlc_underlay",
            "fake_get_button",
            "main_screenshot_hover_button",
        }),
        prefix="dlc_store",
    )


def build_credits_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="credits",
        title=tr("Crediti", "Credits"),
        stat_specs=(
            ("load", tr("Stato", "Status"), ("load_label",)),
            ("text", tr("Crediti", "Credits"), ("text",)),
        ),
        primary_btns=(),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Crediti", "Close Credits"),
        sec_stats=tr("Riconoscimenti", "Acknowledgements"),
        sec_body=tr("Dettagli", "Details"),
        sec_act=tr("Azioni", "Actions"),
        prefix="credits",
    )


__all__ = [
    "build_additional_content_view",
    "build_advisor_view",
    "build_bottombar_help_menu_view",
    "build_credits_view",
    "build_databank_view",
    "build_endscreen_view",
    "build_focus_completed_view",
    "build_focus_progression_view",
    "build_musicplayer_view",
    "build_startup_info_view",
    "build_tutorial_docked_view",
    "build_tutorial_mission_view",
]
