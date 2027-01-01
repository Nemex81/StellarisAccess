# StellarisAccess — Internal API and Contracts (`v2.1.0`)

[Versione italiana](API_ita.md)

This reference documents the stable internal Python contracts, immutable data models, view extension points, and external configuration/data schemas of **StellarisAccess `v2.1.0`**.

Note: StellarisAccess is a local read-only NVDA add-on and exposes **no HTTP or REST API**. For high-level structure and flows, see [docs/ARCHITECTURE.md](ARCHITECTURE.md).

---

## 1. Immutable Data Models (`stellaris_core`)

### Memory and Geometry Models (`addon/appModules/stellaris_core/models.py`)
- `ProviderStatus(str, Enum)`: lifecycle state of the read-only memory provider (`READY`, `DETACHED`, `SCHEMA_MISMATCH`, `READ_ERROR`).
- `WidgetKind(str, Enum)`: canonical widget roles (`CONTAINER`, `BUTTON`, `TEXT`, `CHECKBOX`, `EDITBOX`, `LIST`, `DROPDOWN`, `SPINNER`, `SCROLLBAR`, `ICON`, `UNKNOWN`).
- `ScreenPoint(x: int, y: int)`: client-space integer pixel coordinate with `to_dict()`.
- `GuiRect(x, y, width, height, client_center)`: GUI-space rectangle and projected client center; provides `contains_gui_point`, `gui_center`, and `to_dict()`.
- `RawWidgetNode`: normalized Clausewitz widget (`address`, `name`, `kind`, `text`, `visible`, `enabled`, `transparent`, `checked`, `focused`, `covered`, `z_index`, `rect`, `container_path`, `paired_text_name`, `sprite_name`, `clipped`, `scroll_container_point`, `scroll_direction`, property `actionable`).
- `ViewportInfo`, `WindowSnapshot`, `ProbeSnapshot`, `BodyDeposit`, `SystemBodyMapIcon`: immutable snapshots passed from `stellaris_platform` into `stellaris_core` (includes `ProbeSnapshot.console_open`).

### Virtual View Models (`addon/appModules/stellaris_core/views/models.py`)
- `VirtualItemKind(str, Enum)`: `BUTTON`, `TAB`, `SPIN_OPTION`, `CHECKBOX`, `EDITBOX`, `SLIDER`, `TEXT`.
- `VirtualItem`: navigable element (`item_id`, `label`, `value`, `kind`, `enabled`, `checked`, `focused`, `section`, `target_point`, `prev_point`, `next_point`, `prev_enabled`, `next_enabled`, `raw_path`, `clipped`, `scroll_container_point`, `scroll_direction`, `announce_value`, `shortcut`, `hint`). `describe(index, total, *, include_position=True)` produces localized IT/EN speech text.
- `VirtualView`: ordered screen representation (`view_id`, `title`, `subtitle`, `sections`, `items`, `escape_closes`, `focus_key`). Property `memory_key` returns `focus_key or view_id`; `section_start_indices()` returns section jump targets.

### Speech, Feed, Settings, Quick Save, and Updater Models
- `addon/appModules/stellaris_core/speech_priority.py`: `SpeechPriority(IntEnum)` (`CRITICAL=100`, `USER_ACTION=80`, `NAVIGATION=60`, `WINDOW_CHANGE=50`, `STATUS=30`, `AMBIENT=10`) and `SpeechItem`.
- `addon/appModules/stellaris_core/speech_pipeline.py`: `SpeechSink` protocol and `SpeechPipeline` prioritized speech dispatcher.
- `addon/appModules/stellaris_core/announcement_feed.py`: `FeedVerbosity`, `AnnouncementEntry`, `AnnouncementHistory`, `FeedDiffTracker`, and `process_hud_feed_tick(...)`.
- `addon/appModules/stellaris_core/settings_model.py`: `AddonSettings` immutable preferences (`language`, `feed_verbosity`, `announce_position`, `braille_enabled`, `earcons_enabled`, `earcon_volume`, `auto_park_enabled`, `auto_read_window_content`, `announce_control_hints`, `check_updates_on_startup`, `ignored_update_version`, `tooltip_wait_ms`, `poll_interval_ms`, `log_level`), plus `coerce_settings`, `normalize_language_code`, and `reset_settings`.
- `addon/appModules/stellaris_core/update_model.py`: `ReleaseInfo`, `BootGraceTracker`, `format_startup_banner`, `parse_semver`, `is_newer_version`, `is_allowed_https_url`, `parse_github_release_payload`, `parse_sha256_for_asset`, and `validate_addon_manifest_text`.
- `addon/appModules/stellaris_core/quicksave_flow.py`: `QuicksaveState`, `trigger_quicksave`, `tick_quicksave`, and `is_quicksave_silencing`.
- `addon/appModules/stellaris_core/navigation.py`: `NavigationState`, `filter_view_items`, and `normalize_volatile_label`.
- `addon/appModules/stellaris_core/telemetry.py`: `TelemetryLogger`, `TelemetryRecorder`, `redact_edit_text`, and `sanitize_json_value`.
- `addon/appModules/stellaris_platform/message_reader.py`: `HudMessageData`, `load_message_types_index`, `find_cmessage_for_button`, `read_cmessage_data`, `read_sibling_message_icon_sprite`, `read_hud_message_label`, `substitute_message_vars`, and `format_hud_message_text`.

---

## 2. Core-to-Platform Adapter Contracts (`stellaris_platform`)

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

## 3. `AccessibilityController` Public API (`addon/appModules/stellaris_core/controller.py`)

Public methods grouped by functional domain:

- **Polling and Lifecycle**: `poll_once`, `ensure_view_ready`, `on_async_action_done`, `toggle_enabled`, `get_status_text`, `silence`.
- **Navigation and Editing**: `navigate_next`, `navigate_prev`, `navigate_first`, `navigate_last`, `next_section`, `prev_section`, `jump_to_item_index`, `scroll_current_list`, `adjust_next`, `adjust_prev`, `adjust_coarse_next`, `adjust_coarse_prev`, `activate_current`, `right_click_current`, `go_back`, `handle_backspace`, `is_editing_text`, `should_passthrough_space`.
- **Readouts and History**: `read_current`, `read_where_am_i`, `read_summary`, `read_current_tooltip`, `read_help`, `read_hud_time`, `read_hud_resources`, `read_hud_alerts`, `read_empire_budget`, `read_fleet_orders`, `read_combat_status`, `read_diplomacy_war_status`, `navigate_history`, `cycle_feed_verbosity`, `cancel_pending_hint`.
- **Overlays and Side Panels**: `toggle_global_help`, `toggle_context_help`, `toggle_outliner_mode`, `toggle_galaxy_atlas`, `focus_capital_system`, `toggle_bookmarks_view`, `handle_bookmark_slot`, `toggle_empire_menu`, `toggle_system_bodies_view`, `open_market_view`, `open_fleet_manager_view`, `open_expansion_planner_view`, `open_government_view`, `open_technology_view`, `open_gotobox`, `issue_map_center_order`.
- **Quick Save, Shortcuts, and Cursor**: `trigger_quicksave`, `activate_direct_slot`, `activate_primary_confirm`, `switch_window_tab`, `cycle_sibling_entity`, `trigger_in_window_search`, `park_cursor`, `park_cursor_if_on_edge`.
- **Settings and Diagnostics**: `apply_settings`, `toggle_log_level`, `save_diagnostic_snapshot`.

- `addon/appModules/stellaris_core/views/multiplayer_views.py`: `build_multiplayer_browser_view`, `build_mp_host_window_view`, `build_mp_connect_window_view`, `build_mp_connecting_view`, `format_multiplayer_summary` (with password masking).
- `addon/appModules/stellaris_core/views/multiplayer_lobby_views.py`: `build_mp_game_setup_view`, `build_coop_sp_gamesetup_view`, `build_hotjoin_country_selection_view`, `build_mp_country_settings_view`, `build_mp_country_password_view`, `build_ingame_mp_lobby_view`, `build_mp_chat_view`.

Flow helper modules called internally by the controller: `overlay_flow.py`, `atlas_flow.py`, `hud_readout_flow.py`, `interaction_flow.py`, `shortcut_flow.py`, `quicksave_flow.py`, `window_readout.py`.

---

## 4. View Extension Contract (`addon/appModules/stellaris_core/views/builder.py`)

To promote or add a dedicated semantic view:

1. Create a builder function `build_<name>_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView` inside an AST-pure module under `addon/appModules/stellaris_core/views/`.
2. Assign stable `item_id` values formatted as `<view>:<kind>:<key>` (never positional integers for volatile feeds like notifications).
3. Use `VirtualItemKind.TAB` with `checked=bool` for tabs, `announce_value=True` when a button's `value` carries essential live data, `clip_kwargs(...)` from `generic_view_builder.py` for scrollable list items, and dedicated `focus_key` strings for multi-panel screens.
4. Keep `hint` concise and bilingual via `i18n.tr(...)`; never mask destructive actions (`delete`, `disband`, `surrender`).
5. Register the window mapping inside `addon/appModules/stellaris_core/views/builder.py` (`build_virtual_view`) and summary routing in `hud_readout_flow.format_view_summary`.
6. Reuse `build_structured_items` and `enrich_generic_items_hints` from `generic_view_builder.py` and `format_semantic_summary` from `empire_mod_views.py` where appropriate.
7. Add unit tests covering IT/EN output, empty/disabled states, clipping, and focus key stability.

---

## 5. External Data and Configuration Contracts

- **`addon/appModules/stellaris_platform/oldgui_schema.json`**: versioned binary schema for `stellaris.exe` (`game_version`, `game_checksum`, `steam_build_id`, `exe_sha256`, `pe`, `globals_rva`, `vtables_rva`, `clausewitz`, `cgui`, `cgui_graphics`, `cgraphics_object`, `csprite_type`, `cgui_object`, `ccontainer_window`, `widgets`, including `widgets.hud_message`).
- **NVDA Configuration (`config.conf["stellarisAccess"]`)**: mirrors all fields of `AddonSettings`; numeric ranges enforced by `coerce_settings` (`earcon_volume` `5..40` step `5`, `tooltip_wait_ms` `350..1000` step `50`, `poll_interval_ms` in `(150, 200, 300)`).
- **GitHub Releases Auto-Updater Contract**:
  - Endpoint: `https://api.github.com/repos/Nemex81/StellarisAccess/releases/latest`.
  - Allowed asset/redirect hosts (`ALLOWED_DOWNLOAD_HOSTS`): `github.com`, `objects.githubusercontent.com`, `release-assets.githubusercontent.com`.
  - Required assets: `stellaris-<version>.nvda-addon` (zip with `manifest.ini` in root matching `name = stellaris` and `version = <version>`) and optional `stellaris-<version>.nvda-addon.sha256` (`<64-hex>  <asset_name>`).
  - Maximum download size: `25 MiB` (`MAX_ADDON_DOWNLOAD_BYTES`).
- **Bookmarks (`bookmarks.json`)**: per-campaign dictionary mapping slots `1..9` to saved galaxy system identifiers and names, managed atomically by `JsonBookmarkStore`.
- **Logs and Diagnostic Snapshots**: rotating logs (`LIGHT`/`DEBUG`) under `%LOCALAPPDATA%\StellarisAccess\logs` and redacted JSON snapshots under `%LOCALAPPDATA%\StellarisAccess\diagnostics`.
