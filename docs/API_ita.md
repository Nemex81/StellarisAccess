# StellarisAccess — API Interna e Contratti (`v2.1.0`)

[English version](API.md)

Questo riferimento documenta i contratti Python interni stabili, i modelli dati immutabili, i punti di estensione per le viste e gli schemi di configurazione e dati esterni di **StellarisAccess `v2.1.0`**.

Nota: StellarisAccess è un addon NVDA locale in sola lettura e **non espone alcuna API HTTP o REST**. Per la struttura generale e i flussi operativi, consulta [docs/ARCHITECTURE_ita.md](ARCHITECTURE_ita.md).

---

## 1. Modelli Dati Immutabili (`stellaris_core`)

### Modelli Memoria e Geometria (`addon/appModules/stellaris_core/models.py`)
- `ProviderStatus(str, Enum)`: stato del ciclo di vita del provider memoria (`READY`, `DETACHED`, `SCHEMA_MISMATCH`, `READ_ERROR`).
- `WidgetKind(str, Enum)`: ruoli canonici dei widget (`CONTAINER`, `BUTTON`, `TEXT`, `CHECKBOX`, `EDITBOX`, `LIST`, `DROPDOWN`, `SPINNER`, `SCROLLBAR`, `ICON`, `UNKNOWN`).
- `ScreenPoint(x: int, y: int)`: coordinata pixel intera in spazio client con `to_dict()`.
- `GuiRect(x, y, width, height, client_center)`: rettangolo in spazio GUI con centro client proiettato; espone `contains_gui_point`, `gui_center` e `to_dict()`.
- `RawWidgetNode`: widget Clausewitz normalizzato (`address`, `name`, `kind`, `text`, `visible`, `enabled`, `transparent`, `checked`, `focused`, `covered`, `z_index`, `rect`, `container_path`, `paired_text_name`, `sprite_name`, `clipped`, `scroll_container_point`, `scroll_direction`, proprietà `actionable`).
- `ViewportInfo`, `WindowSnapshot`, `ProbeSnapshot`, `BodyDeposit`, `SystemBodyMapIcon`: snapshot immutabili passati da `stellaris_platform` a `stellaris_core` (incluso `ProbeSnapshot.console_open`).

### Modelli Vista Virtuale (`addon/appModules/stellaris_core/views/models.py`)
- `VirtualItemKind(str, Enum)`: `BUTTON`, `TAB`, `SPIN_OPTION`, `CHECKBOX`, `EDITBOX`, `SLIDER`, `TEXT`.
- `VirtualItem`: elemento navigabile (`item_id`, `label`, `value`, `kind`, `enabled`, `checked`, `focused`, `section`, `target_point`, `prev_point`, `next_point`, `prev_enabled`, `next_enabled`, `raw_path`, `clipped`, `scroll_container_point`, `scroll_direction`, `announce_value`, `shortcut`, `hint`). `describe(index, total, *, include_position=True)` formatta l'annuncio bilingue IT/EN.
- `VirtualView`: vista ordinata della finestra attiva (`view_id`, `title`, `subtitle`, `sections`, `items`, `escape_closes`, `focus_key`). La proprietà `memory_key` restituisce `focus_key or view_id`; `section_start_indices()` restituisce gli indici di salto per sezione.

### Modelli Voce, Feed, Impostazioni, Salvataggio Rapido e Updater
- `addon/appModules/stellaris_core/speech_priority.py`: `SpeechPriority(IntEnum)` (`CRITICAL=100`, `USER_ACTION=80`, `NAVIGATION=60`, `WINDOW_CHANGE=50`, `STATUS=30`, `AMBIENT=10`) e `SpeechItem`.
- `addon/appModules/stellaris_core/speech_pipeline.py`: protocollo `SpeechSink` e dispatcher a priorità `SpeechPipeline`.
- `addon/appModules/stellaris_core/announcement_feed.py`: `FeedVerbosity`, `AnnouncementEntry`, `AnnouncementHistory`, `FeedDiffTracker` e `process_hud_feed_tick(...)`.
- `addon/appModules/stellaris_core/settings_model.py`: preferenze immutabili `AddonSettings` (`language`, `feed_verbosity`, `announce_position`, `braille_enabled`, `earcons_enabled`, `earcon_volume`, `auto_park_enabled`, `auto_read_window_content`, `announce_control_hints`, `check_updates_on_startup`, `ignored_update_version`, `tooltip_wait_ms`, `poll_interval_ms`, `log_level`), più `coerce_settings`, `normalize_language_code` e `reset_settings`.
- `addon/appModules/stellaris_core/update_model.py`: `ReleaseInfo`, `BootGraceTracker`, `format_startup_banner`, `parse_semver`, `is_newer_version`, `is_allowed_https_url`, `parse_github_release_payload`, `parse_sha256_for_asset` e `validate_addon_manifest_text`.
- `addon/appModules/stellaris_core/quicksave_flow.py`: `QuicksaveState`, `trigger_quicksave`, `tick_quicksave` e `is_quicksave_silencing`.
- `addon/appModules/stellaris_core/navigation.py`: `NavigationState`, `filter_view_items` e `normalize_volatile_label`.
- `addon/appModules/stellaris_core/telemetry.py`: `TelemetryLogger`, `TelemetryRecorder`, `redact_edit_text` e `sanitize_json_value`.
- `addon/appModules/stellaris_platform/message_reader.py`: `HudMessageData`, `load_message_types_index`, `find_cmessage_for_button`, `read_cmessage_data`, `read_sibling_message_icon_sprite`, `read_hud_message_label`, `substitute_message_vars` e `format_hud_message_text`.

---

## 2. Contratti tra Core e Adattatore Platform (`stellaris_platform`)

- `OldGuiMemoryProvider` (`addon/appModules/stellaris_platform/oldgui_reader.py`): `read_snapshot()`, `read_active_tooltip()`, `read_system_map_bodies()`, `last_viewport_size()`.
- `multiplayer_reader` (`addon/appModules/stellaris_platform/multiplayer_reader.py`): `enrich_multiplayer_windows()`, `is_mp_window_source()`.
- `GalaxyMemoryProvider` (`addon/appModules/stellaris_platform/galaxy_reader.py`): `read_galaxy_snapshot()`, `read_player_fleets_status()`, `read_diplomacy_status()`.
- `Win32ActionExecutor` (`addon/appModules/stellaris_platform/action_executor.py`): `click_client()`, `hover_and_click_client()`, `hover_client()`, `right_click_client()`, `scroll_client()`, `send_escape()`, `send_key_vk()`, `are_modifiers_down()`, `open_gotobox_and_type()`, `park_cursor()`, `park_if_on_edge()`, `is_cursor_on_client_edge()`, `compute_inclient_park_point()`, `compute_offscreen_park_screen_point()`, `set_auto_park_enabled()`, `close()`.
- `NvdaSpeechSink` (`addon/appModules/stellaris_platform/nvda_speech.py`): `speak()`, `tone()`, `cancel()`, `configure()`, `schedule_delayed()`, `cancel_delayed()`, `close()`.
- `JsonBookmarkStore` (`addon/appModules/stellaris_platform/bookmark_store.py`): `load_campaign()`, `set_slot()`, `remove_slot()`, `toggle_system()`, `find_slot_for_system()`.
- `StellarisLocalisationResolver` (`addon/appModules/stellaris_platform/localisation_loader.py`): `resolve()`, `resolve_alert()`, `resolve_message_key()`, `resolve_message_sprite()`, `resolve_template()`, `format_hud_message()`.
- `UpdateManager` (`addon/appModules/stellaris_platform/update_manager.py`): `start_startup_flow()`, `close()`.
- `RuntimeFileLogger` (`addon/appModules/stellaris_platform/runtime_logger.py`): `log_debug()`, `log_info()`, `log_warning()`, `log_error()`, `is_debug()`, `set_level()`, `toggle_level()`, `flush()`, `close()`.
- `numpad_keymap` (`addon/appModules/stellaris_platform/numpad_keymap.py`): `is_numlock_on()`, `is_numpad_gesture()`.
- `nvda_settings` (`addon/appModules/stellaris_platform/nvda_settings.py`): `ensure_config_spec()`, `bootstrap_settings_for_app()`, `apply_runtime_settings()`, `open_settings_dialog_for_app()`, `close_settings_dialog()`, `open_log_folder_for_app()`, `finalize_settings_for_app()`, `shutdown_settings_for_app()`.

---

## 3. API Pubblica di `AccessibilityController` (`addon/appModules/stellaris_core/controller.py`)

Metodi pubblici raggruppati per dominio funzionale:

- **Polling e Ciclo di Vita**: `poll_once`, `ensure_view_ready`, `on_async_action_done`, `toggle_enabled`, `get_status_text`, `silence`.
- **Navigazione e Modifica**: `navigate_next`, `navigate_prev`, `navigate_first`, `navigate_last`, `next_section`, `prev_section`, `jump_to_item_index`, `scroll_current_list`, `adjust_next`, `adjust_prev`, `adjust_coarse_next`, `adjust_coarse_prev`, `activate_current`, `right_click_current`, `go_back`, `handle_backspace`, `is_editing_text`, `should_passthrough_space`.
- **Letture e Cronologia**: `read_current`, `read_where_am_i`, `read_summary`, `read_current_tooltip`, `read_help`, `read_hud_time`, `read_hud_resources`, `read_hud_alerts`, `read_empire_budget`, `read_fleet_orders`, `read_combat_status`, `read_diplomacy_war_status`, `navigate_history`, `cycle_feed_verbosity`, `cancel_pending_hint`.
- **Overlay e Pannelli Laterali**: `toggle_global_help`, `toggle_context_help`, `toggle_outliner_mode`, `toggle_galaxy_atlas`, `focus_capital_system`, `toggle_bookmarks_view`, `handle_bookmark_slot`, `toggle_empire_menu`, `toggle_system_bodies_view`, `open_market_view`, `open_fleet_manager_view`, `open_expansion_planner_view`, `open_government_view`, `open_technology_view`, `open_gotobox`, `issue_map_center_order`.
- **Salvataggio Rapido, Scorciatoie e Cursore**: `trigger_quicksave`, `activate_direct_slot`, `activate_primary_confirm`, `switch_window_tab`, `cycle_sibling_entity`, `trigger_in_window_search`, `park_cursor`, `park_cursor_if_on_edge`.
- **Impostazioni e Diagnostica**: `apply_settings`, `toggle_log_level`, `save_diagnostic_snapshot`.

- `addon/appModules/stellaris_core/views/multiplayer_views.py`: `build_multiplayer_browser_view`, `build_mp_host_window_view`, `build_mp_connect_window_view`, `build_mp_connecting_view`, `format_multiplayer_summary` (con mascheramento password).
- `addon/appModules/stellaris_core/views/multiplayer_lobby_views.py`: `build_mp_game_setup_view`, `build_coop_sp_gamesetup_view`, `build_hotjoin_country_selection_view`, `build_mp_country_settings_view`, `build_mp_country_password_view`, `build_ingame_mp_lobby_view`, `build_mp_chat_view`.

Moduli di flusso interni richiamati dal controller: `overlay_flow.py`, `atlas_flow.py`, `hud_readout_flow.py`, `interaction_flow.py`, `shortcut_flow.py`, `quicksave_flow.py`, `window_readout.py`.

---

## 4. Contratto di Estensione per Nuove Viste (`addon/appModules/stellaris_core/views/builder.py`)

Per promuovere o aggiungere una vista semantica dedicata:

1. Creare una funzione `build_<nome>_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None)` che restituisce una `VirtualView` dentro un modulo AST-pure sotto `addon/appModules/stellaris_core/views/`.
2. Assegnare `item_id` stabili nel formato `<vista>:<tipo>:<chiave>` (mai interi posizionali per feed volatili come le notifiche).
3. Usare `VirtualItemKind.TAB` con `checked=bool` per le schede, `announce_value=True` quando `value` porta un dato primario dinamico, `clip_kwargs(...)` di `generic_view_builder.py` per elenchi scorrevoli e stringhe `focus_key` distinte per schermate multi-pannello.
4. Mantenere `hint` concisi e bilingue con `i18n.tr(...)`, senza mascherare azioni distruttive (`delete`, `disband`, `surrender`).
5. Registrare la mappatura in `addon/appModules/stellaris_core/views/builder.py` (`build_virtual_view`) e il riepilogo in `hud_readout_flow.format_view_summary`.
6. Riutilizzare `build_structured_items` ed `enrich_generic_items_hints` di `generic_view_builder.py` e `format_semantic_summary` di `empire_mod_views.py` quando opportuno.
7. Aggiungere test unitari per output IT/EN, stati vuoti o disabilitati, clipping e stabilità di `focus_key`.

---

## 5. Contratti Dati e Configurazione Esterna

- **`addon/appModules/stellaris_platform/oldgui_schema.json`**: schema binario versionato per `stellaris.exe` (`game_version`, `game_checksum`, `steam_build_id`, `exe_sha256`, `pe`, `globals_rva`, `vtables_rva`, `clausewitz`, `cgui`, `cgui_graphics`, `cgraphics_object`, `csprite_type`, `cgui_object`, `ccontainer_window`, `widgets`, incluso `widgets.hud_message`).
- **Configurazione NVDA (`config.conf["stellarisAccess"]`)**: rispecchia tutti i campi di `AddonSettings`; intervalli numerici garantiti da `coerce_settings` (`earcon_volume` `5..40` passo `5`, `tooltip_wait_ms` `350..1000` passo `50`, `poll_interval_ms` in `(150, 200, 300)`).
- **Contratto Auto-Updater GitHub Releases**:
  - Endpoint: `https://api.github.com/repos/Nemex81/StellarisAccess/releases/latest`.
  - Host consentiti per download e redirect (`ALLOWED_DOWNLOAD_HOSTS`): `github.com`, `objects.githubusercontent.com`, `release-assets.githubusercontent.com`.
  - Asset richiesti: `stellaris-<versione>.nvda-addon` (archivio zip con `manifest.ini` in radice e `name = stellaris`, `version = <versione>`) e file opzionale `stellaris-<versione>.nvda-addon.sha256` (`<64-hex>  <nome_asset>`).
  - Limite massimo download: `25 MiB` (`MAX_ADDON_DOWNLOAD_BYTES`).
- **Segnalibri (`bookmarks.json`)**: dizionario per campagna che associa gli slot `1..9` agli identificativi e nomi dei sistemi salvati, gestito da `JsonBookmarkStore`.
- **Log e Snapshot Diagnostici**: log rotanti (`LIGHT`/`DEBUG`) in `%LOCALAPPDATA%\StellarisAccess\logs` e snapshot JSON sanitizzati in `%LOCALAPPDATA%\StellarisAccess\diagnostics`.
