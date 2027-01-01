# StellarisAccess v2.1.0 (Phase 9: Multiplayer/Co-op, Live UI Fixes, Election Polish, and Capital Shortcut)

[Versione italiana](README_ita.md)

Native NVDA add-on, **Zero Mouse**, **Zero OCR**, and **100% external read-only** (`PROCESS_VM_READ`) to make *Stellaris* (`4.6.2 (9281) Corona Borealis`, Steam Build `27144646`) accessible via speech, full keyboard, and Numpad.

## What's New in v2.1.0
- **Multiplayer, Co-op, Server Browser, and Lobby (`multiplayer_reader.py`, `multiplayer_views.py`, `multiplayer_lobby_views.py`)**: `16` bilingual IT/EN semantic views covering standard Multiplayer and Co-op server browsers, Host/Direct Join/Connecting modals, pre-game lobbies, hotjoin, empire settings/password prompts, and lobby/in-game chat, with password masking in `Ctrl+R`, destructive action warnings, `Ctrl+F` search focus, and `Ctrl+Enter` safe confirms.
- **Focus Capital Star System Shortcut**: `Alt+Home`, `Alt+Shift+C`, `NVDA+Shift+Home`, and `NVDA+NumpadEnter` (NumLock on, `67` total Numpad bindings) close active virtual overlays and center the camera on your empire's capital system (`main_bottom/toolbar/home_button` with `VK_HOME` fallback) with earcon and spoken system name.
- **Live UI Fixes**: Z-order fallback for `envoy_selection_view` (`CSmoothListBox`, full envoy assignment/cooldown rows), dedicated `research_completed_view` with `Ctrl+R` summary and `Ctrl+Enter` on `New Research`, and aggregated `democratic_election_view` / `election_view` candidate rows (name, role, support, selected state, traits) with leading candidate summary.

## What's New in v2.0.0
- **4-Level Thematic Numpad (NumLock on only)**: immediate navigation and game control with no modifier (`1/3` jump 5 items, `0` Pause/activate, `+`/`-` native speed), extended window actions and announcement history on `Control+Alt+Numpad` (no `Shift`, and `.` intentionally left unbound to avoid Windows `Ctrl+Alt+Del`), screens and HUD readouts on `Alt+Numpad`, bookmarks and quick save on `Control+Numpad` (`1..9`, `0`, `.`), plus bookmark save and cursor park on `NVDA+Numpad` (`1..9`, `0`) with zero `clipboardEnhancement` conflicts. General help, settings, and primary confirm remain on main keyboard shortcuts. With NumLock off the Numpad stays fully native to NVDA.
- **Notification Hardening and Tier A UX Polish (Lot 9)**: teardown downgrade and 1-frame flicker suppression (`OBS-F8-09`), complete history capture for simultaneous notifications, idle `tutorial_mission_window_docked` guard, sanitization of raw keys, click hints, and unresolved scopes on notifications and alerts (`AN-F8-11`/`12`, `OBS-F8-10`/`11`), selected resource name on Market buy/sell buttons (`OBS-F8-12`), `wait_pause`/`wait_resume` resilience on `Control+S` (`AN-F8-13`, `OBS-F8-13`), and label polish in `databank_window`, `home_base_view`, `credits`, and `galaxy_view`.
- **Real HUD Notifications (`message_reader.py`)**: fail-closed direct reading of `CMessage*` (title, description, `$TOKEN$` variables, and extra text), automatic fallback to the `message_icon` sprite via the `437` types in `common/message_types/*.txt`, and stable instance IDs (`message_<addr>`) preventing false re-announcements.
- **Galactic Community HUD Fix (`oldgui_reader.py`)**: the persistent `galactic_community_button_window` unread-proposals button (`2264+`) no longer masks `maingui` when the Galactic Community panel is closed.
- **Debug Console Guard and NVDA Responsiveness**: async `send_key_vk` waiting for modifier release, explicit spoken guard when the debug console is open, and softer polling backoff on heavy views (`planet_view`).
- **One-Key Quick Save (`Control+S`)**: opens the Pause Menu, clicks `Save Game`, confirms saving (including overwrite dialogs), closes menus with automatic retry, and confirms with a short ascending sound chime and spoken announcement (safely guarded on Ironman, main menu, debug console, and active dialogs).
- **Complete Tier A Semantic Coverage (`v1.9.2` - `v2.0.0`)**: promoted all 60 views formerly in Tier B into dedicated bilingual IT/EN semantic builders (`anomaly_archaeology_views.py`, `savegame_election_views.py`, `diplomacy_trade_views.py`, `empire_mod_views.py`, `fleet_extra_views.py`, `megastructure_shroud_views.py`, `diplomacy_advanced_views.py`, `dlc_expansion_views.py`, `system_meta_views.py`) with strategic sections and `Ctrl+R` summaries.
- **Auto-Updater Thread-Safety Hardening**: speech announcements and GitHub Releases dialogs are always marshaled onto the `wx` main thread via `wx.CallAfter`.

## What's New in v1.9.1
- **Clean Startup and GitHub Auto-Updater**: suppresses false memory-read errors during initial game load (`BootGraceTracker` `60 s`), announces add-on name and version on startup, checks public GitHub Releases on `Nemex81/StellarisAccess` asynchronously and fail-silent with an accessible Yes/No/Ignore dialog, HTTPS/manifest/SHA-256 verification, atomic `AddonBundle` install, and toggle in Settings (`Alt+Shift+S`).

## What's New in v1.9.0
- **Two-Level Categorized General Help (`NVDA+H` / `Alt+H`)**: lists categories and command counts; `Up`/`Down` browses, `Right Arrow`/`Enter` enters, `Left Arrow` returns to the same category, `Escape` and `Backspace` go back (closing help from the category list). Inside a category `Right Arrow` stays on the current item reporting no submenu available. `Backspace` outside help passes natively to the game.
- **Log Stability and Event/Dialog Coverage**: eliminated `detached` `WARNING` log floods (transition plus `60 s` heartbeat and `READY` recovery log), anchored Z-order fallback for the `14` `option_button` event variants (enclaves, crises, leader recruitment), extended `popup_dialog` tail scan (`40` to `80` nodes), and priority tiers `4` (`popup_dialog`/`popup_view`) and `3` (`pause_menu`/`settings_view`/`rename_dialog`).
- **Live Playthrough Fixes (`2211` to `2213`)**: clickable `BUTTON` options on `options_box` (First Contact, Archaeology, Astral Rifts), bilingual labels for `pin_button` and `selected` in `situation_log`, and fixed `%SEQ%` fleet ordinals.

## What's New in v1.8.6
- **Event Window Stability (`oldgui_reader.py`, `window_readout.py`)**: short retry on mid-frame empty Z-order reads, fail-closed pointer cache validation for active event option buttons, full `(title, description, options)` signature deduplication (`2.5s`), bilingual console-open reminder on events, and expanded Z-order scanning for event accessory buttons.

## What's New in v1.8.5
- **Final Phase 6 Audit (`10` modules + user manual)**: extracted secondary agenda/seat panel in `council_view` (`focus_key="council_view:side"` vs `"council_view:main"`), added `hint=desc` on `empire:menu`, safe bilingual hints across `edicts_policies_view.py`, `leaders_traditions_view.py`, `diplomacy_view.py`, `federation_war_view.py`, `discoveries_view.py`, `exploration_views.py`, `politics_extra_views.py`, and `megastructure_system_views.py`, plus `generic_view_builder.py` dropdown values, `info_first`, `/expanded` priority, and `enrich_generic_items_hints`.

## What's New in v1.8.4
- **Military, Research, and Events Review (`7` modules)**: isolated `focus_key` in `technology_view`, `fleet_manager_view`, and `starbase_view`; `checked` state on `tech:res_tab:*`; Quick Orders before ship list and stable IDs in `fleet_view`; designer warnings isolated in their own section; `announce_value=True` on templates/modules/queues; Ally/Enemy prefixes on `combat_stats_view`.

## What's New in v1.8.3
- **Economy and Planet Review (`4` modules)**: isolated `focus_key` across all `9` `planet_view` side panels with `/row_\d+` grouping; `announce_value=True` on `market:res:*` and `checked` direction on `monthly_trade:buy`/`sell`; `announce_value=True` and `clip_kwargs` on `exp:planet:*`/`col:source:*`; contextual hints in `resettlement_economy_views.py`.

## What's New in v1.8.2
- **Core and Spatial Windows Review (`12` windows)**: active tab `checked` state in `settings_view`, grouped clickable save rows in `loadgame_view`, separated `focus_key` in `game_setup` and `empire_creation`, `announce_value=True` in `galaxy_atlas.py`, domain hints across menus/HUD/Outliner/`gotobox`/`system_bodies`, and `_smart_close_map["savegame_view"]` fix.

## What's New in v1.8.1
- **Direct In-Window Shortcuts (`shortcut_flow.py`)**: `Alt+1..9`/`Alt+0` priority controls, `Ctrl+Tab`/`Ctrl+Shift+Tab`/`Alt+Shift+1..9` tabs, `Ctrl+Enter` primary confirm, `Ctrl+F` search/Quick Navigator, `Alt+Left`/`Alt+Right` sibling entities.
- **Delayed Hints and Dynamic Context Help**: non-interrupting shortcut and description readout after the delay configured in `Alt+Shift+S` (`announce_control_hints` + `tooltip_wait_ms`) with Braille protection and a dynamic shortcut section in `Alt+Shift+H`.
- **Sub-Window Focus Memory (`VirtualView.focus_key`)**: preserves cursor position when opening and closing side panels.

## What's New in v1.8.0
- **3-Level Contextual Auto-Readout (`window_readout.py`)**: full content on dialogs/events/compact menus (Level 1), structured summary with sections/controls/shortcuts on management windows (Level 2), and anti-spam delta updates with `0.6s` debounce on `gotobox` (Level 3).
- **Universal `Ctrl+R` Summary**: paired with `Numpad /` via `format_view_summary` across all views.
- **`auto_read_window_content` Setting (`Alt+Shift+S`)**: toggles automatic readout on non-event windows while keeping priority events `CRITICAL`.

## What's New in v1.7.2
- **Blind Playtest Remediation (Lots 1–5)**: restored research slots, traditions/ascension, Outliner options, new game/`start_screen`, fleet orders, `4.6.2` building slots/armies, market resource names, dedicated `council_view` parser with localized `leader_trait_*`, `outliner`/`system_bodies`/`gotobox`/atlas, empire views, `starbase_view` queue, uniform `VirtualItemKind.TAB`, IT/EN text deduplication, single `CCheckBox` retry on transient `None`, and stable `hud:bottom:<name>` IDs.

## What's New in v1.7.1
- **Dedicated Edicts and Policies View (`edicts_policies_view.py`)**: sections for Policies, Edicts, Tabs, and Actions, `CCorneredTileSprite` (`0x27925E8`) support for clickable categories/options and Outliner headers, Edict Fund readout, and compiled `\x13name|frame` icon cleaning.
- **Reliable Checkbox Support**: fixed `checked_state_value = 1` with sprite frame `0x1A8` fallback, post-click state change announcement, and explicit `state unavailable` reporting when `checked is None`.
- **`gotobox`, Editbox `Escape`, and `main_bottom` Fixes**: Z-order tier alignment for `gotobox`/`ambient_object_view`, anti-loop `_last_exit_edit_key`, and `main_bottom` coexistence with `maingui`.

## What's New in v1.7.0
- **Internal Settings Dialog (`Alt+Shift+S` / `NVDA+Alt+Shift+S`)**: modal `wx.Dialog` inside Stellaris (zero `GlobalPlugin`, no NVDA `2026.3.3` conflicts) persisted in `config.conf["stellarisAccess"]` with 10 validated options and 2 quick actions.
- **Full Bilingual IT/EN Add-on Output**: AST-pure `i18n.py` engine, modular `locales/*.py` catalogs, native NVDA gettext (`addon/manifest.ini`, `addon/locale/it/manifest.ini`, `nvda.po`/`.mo`). Game strings remain controlled by Stellaris and `dlc_load.json`.
- **Dynamic `localisation_loader.py`**: removed hardcoded mod priority; strictly follows `dlc_load.json` (`enabled_mods`) and `settings.txt`.

## Core Coverage (`v1.6.0` and earlier)
- Dynamic Steam library and localization discovery, `reason_labels.py`, extended `text_cleaner.py` and `widget_labels.py`, `dropDownBoxType.expanded_window`, `CGridBox`, `popup_dialog_view.py`, `14` diplomatic/enclave/leader/crisis event variants, `generic_view_builder.py`, Main Menu, Settings, Load/Save Game, Custom Empire Creation, HUD, Outliner, Galaxy Atlas (`Alt+G`), System Bodies (`Alt+B`), Discoveries and Relics, Fleets, Starbases, Combat (`Alt+C`), Government and Council (`Alt+J`), Diplomacy and War (`Alt+W`), native Smart Hover tooltips (`NVDA+D`), Safe Cursor Parking (`Alt+Shift+P`), right click (`Shift+F10`), list scrolling (`Alt+PageUp`/`Alt+PageDown`), and safe `EDITBOX` exit (`Escape`).

## Architecture and Documentation
- `addon/appModules/stellaris.py`: thin NVDA AppModule router (`249` lines, cap `<= 250`).
- `addon/appModules/stellaris_core/`: AST-pure Python logic (zero `ctypes`, `wx`, `api`, `gui`, `win32` imports), `25` core modules, `7` `locales/` catalogs, and `46` `views/` modules.
- `addon/appModules/stellaris_platform/`: `17` Windows/NVDA/wx/GitHub adapter modules, read-only `pdx_oldgui` reader, and `oldgui_schema.json` (`96` Python modules total).
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): three-layer architecture, subsystem map, linear end-to-end flows, and invariants.
- [docs/API.md](docs/API.md): internal Python contracts, immutable data models, view extension API, and configuration/data schemas.
- [docs/manuale_utente/README.md](docs/manuale_utente/README.md): complete player manual in Italian optimized for NVDA.
- [CHANGELOG.md](CHANGELOG.md): full version history from `v0.1.0` to `v2.1.0` (English).
- [CHANGELOG_ita.md](CHANGELOG_ita.md): full version history in Italian.
- `addon/doc/en/readme.html` and `addon/doc/it/readme.html`: concise guides accessible directly from NVDA.

## Checksum, DLC, and Multiplayer Safety
- Strictly read-only `PROCESS_VM_READ` access and zero modifications to Stellaris installation files (`checksum_manifest.txt` untouched).
- Compatible with **Ironman**, **Steam Achievements**, and **Multiplayer**.
- Verified on `Stellaris 4.6.2 (9281)` with Utopia, Synthetic Dawn, Horizon Signal, Arachnoid Portrait Pack, and the *Stellaris Traduzione Italiana* mod (`2611194666`).
- Other official expansions are supported via dynamic `pdx_oldgui` scanning and navigable generic fallbacks.

## Testing
```powershell
python -m unittest discover -s tests -q
```

Verified on `v2.1.0`: `unittest` suite (`363/363` tests passing including anti-drift documentation guard `tests/test_docs_architecture_api.py`), AST purity, packaging contracts, and live read-only probes on `Stellaris 4.6.2 (9281)`.

## Authors
Developed by Luca and Antigravity (reviewed by Codex) under Astralis 3 governance.
