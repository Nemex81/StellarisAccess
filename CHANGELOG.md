# Changelog — StellarisAccess

[Versione italiana](CHANGELOG_ita.md)

All notable changes to **StellarisAccess** are documented in this file.
Verified target: **Stellaris `4.6.2 (9281) Corona Borealis`** (Steam Build `27144646`), NVDA `2023.1+` (tested on `2026.3.3`).

## [2.1.0] — 2027-01-01 (Phase 9: Multiplayer/Co-op Accessibility, Live UI Fixes, Election Polish, and Focus Capital Shortcut)

### Added
- **Multiplayer, Co-op, Server Browser, and Lobby Accessibility (`multiplayer_reader.py`, `multiplayer_views.py`, `multiplayer_lobby_views.py`, `oldgui_schema.json`, `oldgui_reader.py`)**: Z-order fail-closed discovery for `multiplayer_view`, `multiplayer_coop_view`, `matchmaking.gui`, `matchmaking_coop.gui`, host/connect/connecting modals, pre-game lobbies, hotjoin, empire settings/password prompts, and lobby/in-game chat (`16` bilingual IT/EN semantic views). Includes `CListBox` (`0x278CC58`) row deduplication, `filter_*_title` pairing, off-screen widget filtering, password masking in `Ctrl+R`, destructive token warnings (`kick`, `ban`, `abandon`), `Ctrl+F` targeting server search, and `Ctrl+Enter` on safe confirms.
- **Quick "Focus Capital Star System" Shortcut (`atlas_flow.py`, `controller.py`, `stellaris.py`, `numpad_keymap.py`)**: `Alt+Home`, `Alt+Shift+C`, `NVDA+Shift+Home`, and `NVDA+NumpadEnter` (NumLock on, bringing `NUMPAD_GESTURE_MAP` to `67` bindings) safely close active virtual overlays, click `main_bottom/toolbar/home_button` (with active `VK_HOME` fallback), resolve the capital system name best-effort from `GalaxyMemoryProvider`, play an earcon, and speak bilingual confirmation. Explicitly blocks outside active gameplay. Updated General Help (`help_it.py`, `help_en.py`) and gettext (`nvda.po`/`.mo`).

### Fixed
- **Live Z-Order Fallback for `envoy_selection_view` (`oldgui_schema.json`, `oldgui_reader.py`, `empire_mod_views.py`)**: added `CSmoothListBox` (`0x278D748`) traversal when `g_pIngameIdler+0xD20` reports hidden (`vis=0`), keeping envoy rows complete with current assignment, availability, and cooldown.
- **Dedicated `research_completed_view` (`oldgui_reader.py`, `technology_view.py`, `builder.py`, `hud_readout_flow.py`, `quicksave_flow.py`, `shortcut_flow.py`)**: fail-closed Z-order fallback (`tier 3`) when *Research Completed!* pops up behind events, bilingual IT/EN view and `Ctrl+R` summary, and `Ctrl+Enter` bound to `New Research`.
- **Election View Readability (`savegame_election_views.py`, `shortcut_flow.py`)**: aggregated `democratic_election_view` / `election_view` candidate rows showing name, role, support score, vote count, selected state, and traits from `traits_overlapping_box`; stripped duplicated prefixes; added leading candidate readout in `Ctrl+R`; bound `Ctrl+Enter` to `election:action:elect`.

## [2.0.0] — 2026-12-30 (Phase 8 Lot 5: 13 System/Meta Tier A Semantic Views, 100+ Year Live Hardening, and Full Tier B to A Promotion)

### Added
- **4-Level Thematic Numpad (NumLock on only, `numpad_keymap.py`)**: `66` bindings active exclusively with NumLock on (`AppModule.getScript`), leaving the Numpad 100% native to NVDA when NumLock is off, removing `Shift+Numpad` (unstable under Windows `kbdclass`), keeping `Control+Alt+Numpad .` unbound (anti `Ctrl+Alt+Del` safety), and eliminating conflicts with `clipboardEnhancement`. Level 1 navigation/readout/pause (`Numpad 0` pause or activate, `1/3` jump 5 items, `+`/`-` native speed); Level 2 `Control+Alt+Numpad` extended window actions and announcement history (`7/1` first/last, `4/6` 5 steps, `8/2` scroll list, `9/3` tabs, `5` where am I, `0` back, `Enter` right click, `/` context help, `*` Quick Navigator, `-`/`+` announcement history; `.` unbound); Level 3 `Alt+Numpad` screens and HUD readouts; Level 4 `Control+Numpad` (`1..9` jump to bookmark, `0` bookmarks list, `.` quick save) and `NVDA+Numpad` (`1..9` save bookmark, `0` park cursor). General help, settings, and primary confirm remain on main keyboard shortcuts. Updated General Help (`NVDA+H`), Context Help (`Alt+Shift+H`), IT/EN locales, and user docs.
- **Pre-Release Hardening (`announcement_feed.py`, `controller.py`, `message_reader.py`, `localisation_loader.py`, `oldgui_reader.py`, Tier A views)**: eliminated teardown downgrade re-announcements (`OBS-F8-09`) and 1-frame Z-order flicker via recent `item_id` memory (`OrderedDict`, cap `64`); extracted `process_hud_feed_tick` (recording all simultaneous notifications in history and freeing headroom in `controller.py`); extracted `CMessage` formatting into `message_reader.py` (freeing headroom in `localisation_loader.py`); added `_is_idle_tutorial_docked` guard; polished `databank_window` (`OBS-F8-03`), `home_base_view` (`OBS-F8-04`), `credits` (`OBS-F8-05`), and `galaxy_view` (`OBS-F8-01`).
- **Fixes from `100+` Year Live Simulation (`2268` to `2324.01.01`, `message_reader.py`, `localisation_loader.py`, `ingame_hud_view.py`, `market_view.py`, `quicksave_flow.py`)**: raw lowercase key filter (`factions.2000.desc_type`), pre-expansion removal of `$LEFT_CLICK_...$` tokens, and fail-closed suppression of unresolved `[...]` scopes on HUD notifications and alerts (`AN-F8-11`, `AN-F8-12`); stripped `.,` and `..` in `format_alerts_summary` preserving `...` (`OBS-F8-10`); added `"_cap"` suffix to `_RELEVANT_SUFFIXES` for `$spiritualism_cap$` and similar keys (`OBS-F8-11`); added selected resource name to `market_view` buy/sell buttons (`OBS-F8-12`); added single automatic `VK_ESCAPE` retry in `wait_pause` (`AN-F8-13`), single `pause:resume` retry, `8.0 s` timeout after `save_confirmed=True`, and honest `quicksave_partial` readout in `wait_resume` (`OBS-F8-13`).
- **Real HUD Notifications (`message_reader.py`, `oldgui_schema.json`, `localisation_loader.py`, `oldgui_reader.py`)**: eliminated `"New notification: Notification 1."` caused by reading `CButton+0x28` (`CWindow*`) instead of `CMessage*`. Now walks `CButton+0xd8` observer list fail-closed (`[cmsg+0xc00] == parent_win`) reading `CMessageType`, `desc_key`, `$TOKEN$` variables, and `extra_text`, with Tier 2 fallback to `message_icon` sprite and dynamic `common/message_types/*.txt` index (`437` types). Instance-stable IDs (`message_<addr>`) prevent false re-announcements when older notifications expire.
- **Galactic Community HUD Lockout Fix (`oldgui_reader.py`)**: discovered live on `2264.01.01` that `galactic_community_view_offset (0xD08)` points to the persistent unread-proposals button (`galactic_community_button`). Guarded in `_apply_active_and_coverage` so the idle HUD button never masks `maingui`.
- **Debug Console Stability and NVDA MainThread Responsiveness (`action_executor.py`, `overlay_flow.py`, `atlas_flow.py`, `controller.py`, `stellaris.py`)**: async `send_key_vk` waiting for modifier release (`async_mode=True`), explicit `guard_console_open` with periodic `notify_console_nav_passthrough` when the debug console is open, and softer polling backoff on heavy views like `planet_view`.
- **One-Key Quick Save (`Control+S`, `quicksave_flow.py`)**: automatically opens the Pause Menu, clicks `Save Game`, confirms saving (handling overwrite prompts), closes menus, and confirms with a short ascending sound chime (respecting `earcons_enabled` and `earcon_volume`) plus spoken announcement. Fail-closed guards on main menu, Ironman, debug console, and active dialogs/events.
- **Dedicated Bilingual IT/EN System/Meta Module (`system_meta_views.py`)**: promoted `endscreen`, `endscreen_alt`, `advisor_window`, `tutorial_mission_window`, `tutorial_mission_window_docked`, `focus_completed`, `focus_progression`, `databank_window`, `musicplayer`, `bottombar_help_menu`, `startup_info_view`, `additional_content`, and `credits` from Tier B to Tier A.
- **Auto-Updater Thread-Safety Hardening (`update_manager.py`)**: speech announcements and update dialogs are always marshaled onto the `wx` main thread via `wx.CallAfter` with `_is_active()` re-checks.
- **Phase 8 Complete (`v1.9.1` - `v2.0.0`)**: clean startup, version banner, GitHub Releases updater, and semantic promotion of all 60 Tier B views to Tier A.

## [1.9.5] — 2026-12-29 (Phase 8 Lot 4: 11 DLC and Country-Select Tier A Semantic Views)
- Added `dlc_expansion_views.py` promoting `astral_rift_view`, `cosmic_storm_visible_view`, `the_tempest_invocator_relic_view`, `synaptic_lathe_view`, `ship_designer_creatures`, `waystation_view`, `waystation_network_view`, `ideologies_view`, `ideology_editor_view`, `select_new_tenet_view`, and `country_select_view`.

## [1.9.4] — 2026-12-29 (Phase 8 Lot 3: 13 Priority-3 Tier A Semantic Views)
- Added `megastructure_shroud_views.py` and `diplomacy_advanced_views.py` promoting `megastructure_view`, `megastructure_selection`, `the_shroud`, `slave_pool_view`, `ambient_object_view`, `destination_selection`, `federation_creation_view`, `federation_switch_type_view`, `diplomatic_favors_view`, `alliance_view`, `proxy_war_view`, `contract_selection_view`, and `contract_accept_view`.

## [1.9.3] — 2026-12-29 (Phase 8 Lot 2: 15 Priority-2 Tier A Semantic Views)
- Added `empire_mod_views.py` and `fleet_extra_views.py` promoting `manual_resettlement_view`, `sector_edit_view`, `sector_resources_transfer_view`, `species_mod_window`, `species_mod_apply_window`, `government_mod_window`, `category_policies_view`, `envoy_selection_view`, `ship_designer_role_selection`, `ship_view`, `ship_design_view`, `army_view`, `home_base_view`, and `fleet_action_view` (alongside existing `ship_designer_view`).

## [1.9.2] — 2026-12-29 (Phase 8 Lot 1: 9 Priority-1 Tier A Semantic Views)
- Added `anomaly_archaeology_views.py`, `savegame_election_views.py`, and `diplomacy_trade_views.py` promoting `anomaly_view`, `archaeology_view`, `savegame_view`, `election_view`, `democratic_election_view`, `leader_view`, `trade_view`, `diplomacy_incoming_view`, and `diplomacy_voting_view`.

## [1.9.1] — 2026-12-29 (Phase 8 Lot 0: Clean Startup, Version Banner, and GitHub Auto-Updater)
- Added `BootGraceTracker` (`60 s`) suppressing initial `invalid_g_pGui` `READ_ERROR` messages before first `READY` in `update_model.py` and `controller.py`.
- Added startup version banner and optional async fail-silent GitHub Releases checker (`update_model.py`, `update_manager.py`, `settings_model.py`, `nvda_settings.py`, `settings_dialog.py`) targeting `Nemex81/StellarisAccess` with accessible Yes/No/Ignore prompt, HTTPS/manifest/SHA-256 verification, and atomic `AddonBundle` installation.

## [1.9.0] — 2026-12-29 (Phase 7: Stability, Event/Dialog Fallbacks, and Categorized General Help)
- Added two-level categorized General Help (`NVDA+H` / `Alt+H`), anchored Z-order fallback for the `14` `option_button` event variants, `detached` log flood suppression (`60 s` heartbeat + `READY` recovery log), extended `popup_dialog` scan (`40` to `80` nodes), `tier = 4`/`3` priority alignment, clickable `options_box` buttons, bilingual `situation_log` labels, and `%SEQ%` fleet ordinal fix.

## [1.8.6] — 2026-12-28 (Event Window Stability: Z-Order Anti-Flicker, Console Warning, Accessory Controls)
- Added short retry on empty mid-frame Z-order reads, fail-closed `_last_event_cache` validation, `2.5s` full event signature deduplication, console-open reminder on events, and expanded event accessory button scanning.

## [1.8.5] — 2026-12-28 (Phase 6 Lot 5: Government, Council Agendas, Edicts, Leaders, Traditions, Diplomacy, War, Discoveries, Exploration, Generic Engine)
- Extracted `council_view` secondary panel (`focus_key="council_view:side"`), added `enrich_generic_items_hints` and `/expanded` dropdown priority, added safe bilingual hints across remaining views, updated `docs/manuale_utente/README.md`, and applied live E2E micro-patches (`pause_settings_view_offset` `0xA8`, `Delete:` prefix safeguard, off-screen `planet:sidebar:close` fallback, `building_details_window`, `main_bottom` labels).

## [1.8.4] — 2026-12-28 (Phase 6 Lot 4: Events, Research, Fleets, Fleet Manager, Ship Designer, Starbases, Combat)
- Isolated `focus_key` on `technology_view`, `fleet_manager_view`, and `starbase_view`; `checked` state on `tech:res_tab:*`; Quick Orders ordering and stable IDs in `fleet_view`; isolated ship designer warnings; `announce_value=True` on templates/modules/queues; Ally/Enemy combat prefixes.

## [1.8.3] — 2026-12-28 (Phase 6 Lot 3: Planet 4.6.2 + 9 Side Panels, Market, Monthly Trade, Expansion, Colonization, Resettlement)
- Isolated `focus_key` across all `9` `planet_view` side panels with `/row_\d+` grouping, `announce_value=True` on `market:res:*` and `exp:planet:*`/`col:source:*`, `checked` direction on `monthly_trade:buy`/`sell`, and off-screen close fallback to native `Escape`.

## [1.8.2] — 2026-12-28 (Phase 6 Lot 2: Menus, Setup, Empire Creation, Dialogs, HUD, Outliner, Atlas)
- Added active tab `checked` state in `settings_view`, grouped clickable save rows in `loadgame_view`, separated `focus_key` in `game_setup`/`empire_creation`, `announce_value=True` in `galaxy_atlas.py`, domain hints across core windows, and `_smart_close_map["savegame_view"]`.

## [1.8.1] — 2026-12-28 (Phase 6 Lot 1: Direct Control Shortcuts Engine and Delayed Hints)
- Added AST-pure `shortcut_flow.py` (`Alt+1..9`/`Alt+0`, `Ctrl+Tab`/`Ctrl+Shift+Tab`/`Alt+Shift+1..9`, `Ctrl+Enter`, `Ctrl+F`, `Alt+Left`/`Alt+Right`), reusable one-shot delayed hint timer with Braille coalescing, `VirtualView.focus_key` sub-window memory, and dynamic shortcuts section in `help_catalog.py`.

## [1.8.0] — 2026-12-28 (Phase 5 Lot 6: 3-Level Contextual Auto-Readout, Ctrl+R, Settings Toggle)
- Added 3-level contextual auto-readout (`window_readout.py`), `normalize_volatile_label()` and `last_change_kind` (`navigation.py`), universal `Ctrl+R` summary via `format_view_summary`, and `auto_read_window_content` setting (`Alt+Shift+S`).

## [1.7.2] — 2026-12-28 (Phase 5 Lots 1–5: Full Blind Playtest Remediation)
- Restored research slots, traditions/ascension, `outliner_options_window`, `game_setup`, `start_screen`, `fleet_view`/`planet_view` `4.6.2`/`market_view`/`council_view`, `outliner_view`/`gotobox`/`system_bodies`, empire views, `starbase_view`, uniform `VirtualItemKind.TAB`, IT/EN text deduplication, single `CCheckBox` retry (`interaction_flow.py`), and stable `hud:bottom:<name>` IDs.

## [1.7.1] — 2026-12-27 (Dedicated Edicts and Policies, Checkbox Fix, Gotobox, Bottom Bar)
- Added `edicts_policies_view.py`, `CCorneredTileSprite` (`0x27925E8`), compiled `\x13name|frame` icon cleaning, fixed `checked_state_value = 1` with sprite frame `0x1A8` fallback and explicit unknown state, fixed `gotobox`/`ambient_object_view` Z-order tier and editbox `Escape` anti-loop, and added `main_bottom` coexistence with `maingui`. (`201/201` tests passing.)

## [1.7.0] — 2026-12-27 (Internal Settings Dialog and Bilingual IT/EN Add-on Output)
- Added debug console open/close detection (`ProbeSnapshot.console_open`), internal `wx.Dialog` Settings (`Alt+Shift+S` / `NVDA+Alt+Shift+S`), full IT/EN add-on engine (`i18n.py`, `locales/*.py`, `nvda.po`/`.mo`, `tools/compile_po.py`), and clean `localisation_loader.py` honoring `dlc_load.json`. (`184/184` tests passing.)

## [1.6.0] — 2026-12-27 (Full Window, Clausewitz Widget, and Italian Localization Coverage)
- Added dynamic Steam/`dlc_load.json` discovery (`Win32MemoryBackend.get_exe_path()`), `reason_labels.py`, extended `text_cleaner.py`/`widget_labels.py`, right click (`Shift+F10`), list scrolling (`Alt+PageUp`/`Alt+PageDown`), fast `SPIN_OPTION` step `5`, `dropDownBoxType.expanded_window`, `CGridBox`, `popup_dialog_view.py`, `14` event variants, `generic_view_builder.py`, `5` dedicated modules, and critical Z-order/clipping/scaling fixes. (`158/158` tests passing.)

## [1.5.2] — 2026-12-26 (Hotfix: Context Orders Escape Dismissal)
- Closed `context_orders` via safe dead-zone left click preserving the selected fleet (`fleet_view`).

## [1.5.1] — 2026-12-26 (Hotfix: Right-Click Orders on Bodies and Map)
- Fixed `send_single_right_click()` with `MOUSEEVENTF_MOVE`, modifier release wait in `right_click_client()`, primary binding `Alt+Shift+Enter`, and fail-operational guard in `issue_map_center_order()`.

## [1.5.0] — 2026-12-26 (Discoveries, Controller Modularization, and System Bodies)
- Added dedicated `discoveries_view.py`, single celestial body targeting (`Alt+B` / `system_bodies`) merged with `GalaxySnapshot`, and extracted `atlas_flow.py`, `overlay_flow.py`, and `hud_readout_flow.py` from `controller.py`.

## [1.4.0] — 2026-12-26 (Scalable Safe Cursor Parking)
- Added manual (`Alt+Shift+P` / `NVDA+Alt+P`) and automatic 2-level cursor parking (off-client/titlebar and in-client dead zone) with `_motion_seq` race guard and edge-scroll prevention.

## [1.3.0] — 2026-12-26 (Lot 12C: Native Tooltip / Smart Hover Reading)
- Added `OldGuiMemoryProvider.read_active_tooltip()`, async `hover_client()`, and `read_current_tooltip()` (`NVDA+D`, `Alt+Shift+D`, `Numpad *`).

## [1.2.0] — 2026-12-26 (Lot 12B: Unregistered Windows and List Scrolling)
- Mapped 31 additional `CInGameIdler` offsets, added `dynamic_overlay` detection alongside `maingui`, `CSmoothListBox (+0x278)` clipping guards, and automatic wheel scrolling (`scroll_client`).

## [1.1.0] — 2026-12-26 (Lot 12A: Advanced Offline Accessibility)
- Returned `F1` to native Stellaris, upgraded generic view builder, added `widget_labels.py`, `10` contextual help entries, `announcement_feed.py` (`100`-entry history and verbosity modes), `Home`/`End`, `NVDA+Tab`, and searchable Quick Navigator (`Alt+Shift+N`).

## [1.0.3] — 2026-12-26 (Verified Playable Beta)
- Resolved Italian labels for `alerticon_banner` and `message_icon_button`, shared single `StellarisLocalisationResolver` instance (`110/110` tests passing).

## [1.0.2] — 2026-12-26
- Rewrote `game_setup_view.py` with geometric row pairing, adjustable selectors, labeled checkboxes, `9` galaxy shape buttons, and `format_game_setup_summary`.

## [1.0.1] — 2026-12-26
- Added universal confirmation dialog support (`popup_dialog_view.py` and `_read_popup_dialog_window()`).

## [1.0.0] — 2026-12-26
- Added `empire_creation_view.py`, DLC/Mod/Checksum matrix (`dlc_compat.py`), `oldgui_reader.py`/`galaxy_reader.py` latency optimizations, and bilingual HTML guides.

## [0.9.0] — Lot 10
- Empire and Diplomacy Quick Menu (`Alt+U`), Government and Council (`Alt+J`), Leaders, Traditions, Species, Contacts, Diplomacy, Espionage, Federation, Galactic Community, War, and read-only RAM monitor (`Alt+W`).

## [0.8.0] — Lot 9
- Starbases, Fleet Manager (`Alt+V`), Expansion Planner (`Alt+P`), enhanced Fleet view, Combat UI, and player-only fleet monitor (`Alt+C`).

## [0.7.0] — Lot 8
- Dynamic Galaxy Atlas (`Alt+G`) with strict fog of war, traversable hyperlanes, closed borders, BFS distances, procedural names, and persistent bookmarks.

## [0.6.0] — Lot 7
- Planet view (`CGridBox`), Empire Budget (`Alt+I`), Internal Market, and Automatic Monthly Trades (`Alt+M`).

## [0.5.0] — Lot 6
- High-priority Event windows (`CRITICAL`) and Scientific Research (`Alt+K`).

## [0.4.5] — Lot 5
- Centralized 2-level telemetry and logging (`Alt+Shift+L`, JSON export `NVDA+Shift+D`) and spatial spike (`Alt+F` gotobox, orders menu, `Alt+Q`).

## [0.4.0] — Lot 4
- Virtualized Outliner (`Alt+O`), General Help (`NVDA+H`/`Alt+H`), and Context Help (`Alt+Shift+H`).

## [0.3.0] — Lot 3
- In-game HUD (`g_pIngameIdler`, `maingui`): time (`Alt+T`), resources (`Alt+R`), alerts and notifications (`Alt+A`).

## [0.2.0] — Lot 2
- `CSmoothListBox` row decoding, Z-order fallback, New Game (`game_setup`), Load Game (`loadgame_view`), and Pause Menu (`pause_menu`).

## [0.1.0] — Lot 0 and Lot 1
- NVDA `AppModule` architecture (`stellaris.py`, `stellaris_core`, `stellaris_platform`), speech pipeline, `frontendgui` and `settings_view`, adjustable sliders, and 4K DPI support.
