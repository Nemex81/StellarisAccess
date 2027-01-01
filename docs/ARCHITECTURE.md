# StellarisAccess — Architecture (`v2.1.0`)

[Versione italiana](ARCHITECTURE_ita.md)

This document describes the structural design, layer boundaries, subsystem map, linear execution flows, and architectural invariants of **StellarisAccess `v2.1.0`** targeting **Stellaris `4.6.2 (9281) Corona Borealis`** (Steam Build `27144646`) on NVDA `2023.1+` (tested on `2026.3.3`).

For programmatic contracts, immutable data models, and view extension rules, see [docs/API.md](API.md). For player shortcuts and usage, see [docs/manuale_utente/README.md](manuale_utente/README.md).

---

## 1. Design Principles and Safety Guarantees

- **Strictly External Read-Only (`PROCESS_VM_READ`)**: memory inspection never calls `WriteProcessMemory` and never alters Stellaris installation files (`checksum_manifest.txt` stays untouched). Fully compatible with **Ironman**, **Steam Achievements**, and **Multiplayer**.
- **Zero Mouse and Zero OCR**: every game screen, alert, tooltip, and map entity is read directly from `pdx_oldgui` and game state structures in memory and exposed as linear NVDA speech and Braille output.
- **Fail-Closed on Memory, Fail-Operational on NVDA**: pointer reads, vtable checks, `CMessage*` links, and schema validations fail closed to prevent crashes or corrupt data. Assistive speech, keyboard fallbacks, and native key passthrough degrade gracefully with explicit announcements instead of silently disabling player input.
- **Strict Fog of War**: the Galaxy Atlas, System Bodies overlay, and diplomatic/war monitors expose only systems, hyperlanes, celestial bodies, and empires legally visible to the player.
- **NVDA-First Linear Accessibility**: all menus, views, help catalogs, and documentation use linear flows, deterministic focus memory per sub-window (`focus_key`), and explicit role/state announcements.

---

## 2. Three-Layer Architecture and Dependency Rules

StellarisAccess contains `96` Python modules organized into three strict layers:

1. **Layer 1 — NVDA AppModule Router (`addon/appModules/stellaris.py`)**:
   - Thin entry point capped at `<= 250` lines (currently `247`).
   - Owns NVDA lifecycle hooks (`__init__`, `terminate`, `event_appGainFocus`, `event_foreground`), `@script` bindings, `bindGestures` registration for the 4-level NumLock-only Numpad, and `getScript` gating.
   - Delegates all state and business logic to `AccessibilityController`.

2. **Layer 2 — AST-Pure Core (`addon/appModules/stellaris_core/`)**:
   - Zero imports from `ctypes`, `wx`, `api`, `gui`, `win32`, or `stellaris_platform` (enforced by automated AST tests).
   - Composed of `25` core modules, `7` bilingual catalog modules under `addon/appModules/stellaris_core/locales/`, and `46` view modules under `addon/appModules/stellaris_core/views/`.
   - Contains immutable snapshot models, virtual view builders, navigation state, speech pipeline, proactive feed diffing, shortcut enrichment, settings coercion, boot grace tracking, GitHub release payload parsing, and all flow modules.

3. **Layer 3 — Platform Adapter (`addon/appModules/stellaris_platform/`)**:
   - `17` modules plus `addon/appModules/stellaris_platform/oldgui_schema.json`.
   - Encapsulates Win32 `PROCESS_VM_READ` access, Clausewitz `pdx_oldgui` memory traversal, Galaxy/Fleet/Diplomacy reading, `CMessage*` HUD notification reading, async hardware input (`SendInput`), NVDA speech/Braille/`wx.Timer`, `config.conf` persistence, `wx.Dialog` windows (Settings, Quick Navigator, Update Prompt), localization loading from Steam and `dlc_load.json`, JSON bookmarks, runtime logging, and GitHub Releases networking.

Dependency rule: Layer 1 depends on Layers 2 and 3; Layer 3 depends on Layer 2; Layer 2 depends only on the Python standard library and itself.

---

## 3. Subsystem Inventory by Domain

### Core Orchestration and Modular Flows
- `addon/appModules/stellaris_core/controller.py`: `AccessibilityController` central orchestrator (`1472` lines, cap `< 1500`).
- `addon/appModules/stellaris_core/overlay_flow.py`: overlay management (`help:global` two-level categories, `help:context`, `empire:menu`, `outliner`, `system_bodies`, `gotobox`, `technology_view`, left sidebar launching, debug console guards).
- `addon/appModules/stellaris_core/atlas_flow.py`: Galaxy Atlas navigation (`overview`, `system`, `bookmarks`), snapshot refresh, and bookmark slot management.
- `addon/appModules/stellaris_core/hud_readout_flow.py`: HUD readouts, war/combat status monitors, summary routing (`format_view_summary`), `issue_map_center_order`, and diagnostic export.
- `addon/appModules/stellaris_core/interaction_flow.py`: activation, `CCheckBox` single retry on transient `None`, off-screen sidebar dismissal, and cursor helpers.
- `addon/appModules/stellaris_core/shortcut_flow.py`: direct in-window shortcuts (`Alt+1..0`, `Ctrl+Tab`, `Alt+Shift+1..9`, `Ctrl+Enter`, `Ctrl+F`, `Alt+Left`/`Alt+Right`) and delayed non-interrupting hints.
- `addon/appModules/stellaris_core/quicksave_flow.py`: AST-pure state machine for one-key Quick Save (`Control+S` / `Control+Numpad .`) with chime feedback, single retries on `wait_pause` and `wait_resume`, and honest `quicksave_partial` reporting.

### View Engine and Semantic View Builders (`46` Modules in `addon/appModules/stellaris_core/views/`)
- Core infrastructure: `models.py`, `builder.py`, `generic_view_builder.py`.
- Frontend, menus, setup, and dialogs: `frontend_view.py`, `game_setup_view.py`, `empire_creation_view.py`, `loadgame_view.py`, `settings_view.py`, `pause_menu_view.py`, `popup_dialog_view.py`.
- Multiplayer, co-op, lobbies, and chat: `multiplayer_views.py`, `multiplayer_lobby_views.py`.
- HUD, Outliner, and spatial navigation: `ingame_hud_view.py`, `outliner_view.py`, `gotobox_view.py`, `system_bodies_view.py`.
- Economy, planets, and research: `planet_view.py`, `market_view.py`, `expansion_planner_view.py`, `resettlement_economy_views.py`, `technology_view.py`.
- Fleets, starbases, and combat: `fleet_view.py`, `fleet_manager_view.py`, `fleet_extra_views.py`, `ship_designer_view.py`, `starbase_view.py`, `combat_view.py`.
- Government, empire, and society: `government_view.py`, `edicts_policies_view.py`, `leaders_traditions_view.py`, `empire_mod_views.py`, `savegame_election_views.py`.
- Diplomacy, war, exploration, and DLC: `diplomacy_view.py`, `diplomacy_trade_views.py`, `diplomacy_advanced_views.py`, `federation_war_view.py`, `politics_extra_views.py`, `event_view.py`, `exploration_views.py`, `anomaly_archaeology_views.py`, `discoveries_view.py`, `megastructure_shroud_views.py`, `megastructure_system_views.py`, `dlc_expansion_views.py`.
- System and meta screens: `system_meta_views.py` (`endscreen`, `advisor_window`, `tutorial_mission_window`, `focus_*`, `databank_window`, `musicplayer`, `bottombar_help_menu`, `startup_info_view`, `additional_content`, `credits`).

### Speech Pipeline, Proactive Feed, and Navigation
- `addon/appModules/stellaris_core/navigation.py`: `NavigationState` with per-`memory_key` cursor restoration, `normalize_volatile_label`, and `last_change_kind`.
- `addon/appModules/stellaris_core/speech_priority.py` and `addon/appModules/stellaris_core/speech_pipeline.py`: prioritized speech queue with deduplication and sink abstraction.
- `addon/appModules/stellaris_core/announcement_feed.py`: `FeedDiffTracker` (`OrderedDict` anti-flicker/anti-downgrade cap `64`), `AnnouncementHistory` (last `100` entries), `FeedVerbosity`, and `process_hud_feed_tick`.
- `addon/appModules/stellaris_core/window_readout.py`: 3-level contextual auto-readout, `event_window` signature deduplication (`2.5 s`), and console-open reminders.
- `addon/appModules/stellaris_platform/nvda_speech.py`: NVDA speech/Braille output, bounded earcons, and reusable one-shot `wx.Timer` for delayed hints.

### Galaxy Atlas, Localization, and Real `CMessage*` Notifications
- `addon/appModules/stellaris_platform/win32_memory_backend.py`: read-only Win32 process handle and `get_exe_path()`.
- `addon/appModules/stellaris_platform/oldgui_structures.py`, `addon/appModules/stellaris_platform/oldgui_reader.py`, `addon/appModules/stellaris_platform/multiplayer_reader.py`, `addon/appModules/stellaris_platform/oldgui_schema.json`: Clausewitz widget decoding, Z-order priority tiers, clipping bounds (`CSmoothListBox`), `CCorneredTileSprite`, idle HUD button guards (`galactic_community_button_window`, `tutorial_mission_window_docked`), multiplayer/co-op/lobby/chat Z-order discovery and `CListBox` server row traversal, tooltip reading (`interface/core.gui`), and system map body icons.
- `addon/appModules/stellaris_platform/galaxy_reader.py` and `addon/appModules/stellaris_core/galaxy_atlas.py`: fog-of-war-safe stars, hyperlanes, borders, BFS pathfinding, fleets, and diplomacy monitors.
- `addon/appModules/stellaris_platform/bookmark_store.py`: per-campaign JSON bookmarks.
- `addon/appModules/stellaris_platform/localisation_loader.py` and `addon/appModules/stellaris_platform/message_reader.py`: dynamic Steam/`dlc_load.json` localization resolver (`_cap` suffix included), fail-closed `CMessage*` reader via `CButton+0xd8` observer list, Tier 2 `message_icon` + `common/message_types/*.txt` fallback, raw key/click-token/scope sanitization.
- `addon/appModules/stellaris_core/text_cleaner.py`, `addon/appModules/stellaris_core/widget_labels.py`, `addon/appModules/stellaris_core/reason_labels.py`: inline icon cleaning, IT/EN deduplication, universal icon-button labels, and natural-language status codes.

### Input, Numpad, Settings, Updater, and Diagnostics
- `addon/appModules/stellaris_platform/action_executor.py`: async Win32 clicks, wheel scroll, right-click with modifier release wait, async `send_key_vk`, and 2-level Safe Cursor Parking (`_motion_seq` race guard).
- `addon/appModules/stellaris_platform/numpad_keymap.py`: `66` bindings across 4 thematic levels gated strictly by NumLock state, zero `Shift+Numpad`, `.` unbound on `Control+Alt+Numpad`, zero `clipboardEnhancement` conflicts.
- `addon/appModules/stellaris_core/i18n.py`, `addon/appModules/stellaris_core/locales/`, `addon/appModules/stellaris_core/help_catalog.py`, `addon/appModules/stellaris_platform/quick_navigator_dialog.py`: bilingual IT/EN engine, categorized General Help, dynamic Context Help, searchable Quick Navigator.
- `addon/appModules/stellaris_core/settings_model.py`, `addon/appModules/stellaris_platform/nvda_settings.py`, `addon/appModules/stellaris_platform/settings_dialog.py`: immutable settings, `config.conf["stellarisAccess"]` persistence, modal `wx.Dialog`.
- `addon/appModules/stellaris_core/update_model.py`, `addon/appModules/stellaris_platform/update_manager.py`: `BootGraceTracker` (`60 s`), startup version banner, async HTTPS GitHub Releases updater with SHA-256 and manifest validation.
- `addon/appModules/stellaris_core/telemetry.py`, `addon/appModules/stellaris_platform/runtime_logger.py`, `addon/appModules/stellaris_core/dlc_compat.py`: `LIGHT`/`DEBUG` rotating logs, `detached` heartbeat suppression (`60 s`), sanitized diagnostic JSON exports, DLC compatibility matrix.

---

## 4. Linear End-to-End Execution Flows

### Polling and Vocal Readout Loop
1. `stellaris.py` triggers `AccessibilityController.poll_once()` on the configured interval (`150`, `200`, or `300 ms`), applying softer backoff on heavy views.
2. `OldGuiMemoryProvider.read_snapshot()` reads `g_pGui`, active idler windows, Z-order arrays (with brief mid-frame retry), `console_open`, and HUD alerts/notifications, returning an immutable `ProbeSnapshot`.
3. `BootGraceTracker` suppresses expected `invalid_g_pGui` `READ_ERROR` states during the initial `60 s` splash window before first `READY`.
4. `quicksave_flow.tick_quicksave()` advances any active Quick Save state machine step before normal view readout.
5. `views.builder.build_virtual_view()` maps the active window to its semantic `VirtualView`, and `shortcut_flow.enrich_view_shortcuts_and_hints()` attaches direct shortcuts and hints idempotently.
6. `NavigationState.apply_view()` restores cursor position per `memory_key` and classifies `last_change_kind` (`view`, `subview`, `title`, `subtitle`).
7. When `quicksave` silencing is inactive, `window_readout.announce_view_change()` emits the appropriate Level 1/2/3 announcement, and `announcement_feed.process_hud_feed_tick()` diffs `maingui` notifications/alerts, records all simultaneous messages in `AnnouncementHistory`, and speaks up to 2 queued items.

### One-Key Quick Save (`Control+S` / `Control+Numpad .`)
1. `trigger_quicksave()` closes virtual overlays, rejects main-menu/Ironman/debug-console/modal contexts fail-closed, announces start, and enters `pending_open_pause`.
2. Once modifiers (`Ctrl`, `Shift`, `Alt`) are released, `tick_quicksave()` sends hardware `VK_ESCAPE` via async `SendInput` (never `Ctrl+Esc`) and moves to `wait_pause` (single retry after `1.6 s` if still on `maingui`).
3. When `pause_menu` opens, it clicks `Save Game` (`wait_save_view`); on `savegame_view`, it records `save_name`, clicks `Save`, sets `save_confirmed=True`, and enters `after_save_click`.
4. Optional overwrite `popup_dialog` prompts are confirmed (`after_overwrite_click`); once back on `pause_menu`, it clicks `Resume` (fallback `VK_ESCAPE`) and enters `wait_resume` (single retry after `1.6 s`, extended `8.0 s` timeout when `save_confirmed=True`).
5. Reaching `maingui` plays the ascending chime and announces completion (`quicksave_ok`); if `wait_resume` expires after a confirmed save (for example under concurrent autosave), it plays the chime, logs `quicksave_partial`, and honestly informs the player that the save completed while the pause menu remained open.

### Async Native Tooltip Reading (`NVDA+D`)
1. `read_current_tooltip()` checks that the focused item has a valid, non-clipped `target_point`.
2. `Win32ActionExecutor.hover_client()` moves the cursor asynchronously without clicking and waits for `tooltip_wait_ms`.
3. `OldGuiMemoryProvider.read_active_tooltip()` reads the `interface/core.gui` tooltip subtree from the Z-order tail without OCR.
4. The tooltip text is cleaned, spoken, recorded in `AnnouncementHistory`, and `park_cursor()` immediately dismisses the hover tooltip.

### Startup Grace and GitHub Releases Auto-Updater
1. On `AppModule` startup (outside `unittest`), `UpdateManager.start_startup_flow()` announces `"StellarisAccess version X.Y.Z"` once.
2. If `check_updates_on_startup` is enabled, a daemon worker queries `https://api.github.com/repos/Nemex81/StellarisAccess/releases/latest` (`4.5 s` timeout, fail-silent on HTTP/network errors).
3. `parse_github_release_payload()` returns a `ReleaseInfo` only for non-draft, non-prerelease versions strictly newer than `ADDON_VERSION` with an HTTPS asset hosted on `ALLOWED_DOWNLOAD_HOSTS`.
4. If not ignored, `wx.CallAfter` presents the accessible Yes/No/Ignore `wx.Dialog` on the main thread.
5. On `Yes`, the worker downloads the `.nvda-addon` and optional `.sha256` to `%TEMP%`, verifies SHA-256 and `manifest.ini`, installs via `addonHandler.installAddonBundle()` on the main thread, and calls `core.restart()` without closing Stellaris.

### Debug Console Guard and Safe Cursor Parking
1. When `ProbeSnapshot.console_open` is `True`, `overlay_flow.guard_console_open()` blocks virtual overlay launches and speaks a reminder (`notify_console_nav_passthrough`, `4 s` cooldown) while passing navigation keys natively to the console.
2. `Win32ActionExecutor.park_cursor()` uses Level 1 off-client/titlebar parking when available and Level 2 in-client dead-zone parking (`0.22*w, 0.90*h`, fallback `0.72*w`) in fullscreen, protected by `_motion_seq` so late async motions never clobber newer clicks.

---

## 5. Architectural Invariants, Testing, and Release Pipeline

- **Automated Verification**: `python -m unittest discover -s tests -q` runs `56+` test suites (`344+` tests including AST purity, `WriteProcessMemory` ban, UTF-8 without BOM / CRLF checks, localization parity, and documentation anti-drift via `tests/test_docs_architecture_api.py`).
- **Module Size Caps**: `addon/appModules/stellaris.py <= 250` lines; `controller.py < 1500` lines; `localisation_loader.py < 800` lines; `locales/help_*.py < 800` lines.
- **Translation Compilation**: `tools/compile_po.py` compiles `addon/locale/it/LC_MESSAGES/nvda.po` into `nvda.mo` in pure Python.
- **Packaging and Deployment**: `scripts/build_nvda_addon_package.ps1` builds `dist/stellaris-<version>.nvda-addon` from `addon/` (excluding `__pycache__`, `.pyc`, `.pyo`, `.gitkeep`), accompanied by a `.sha256` file; `scripts/deploy_nvda_addon.ps1` deploys `1:1` with SHA-256 verification.
