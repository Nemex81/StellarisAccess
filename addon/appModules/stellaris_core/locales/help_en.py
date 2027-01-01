"""English help catalog entries for StellarisAccess."""

from __future__ import annotations

GLOBAL_CATEGORIES_EN: tuple[tuple[str, str, tuple[tuple[str, str], ...]], ...] = (
    (
        "navigation",
        "Navigation and Reading",
        (
            ("Up and Down or Numpad 8 and 2", "Moves selection to the previous or next item with wrap-around."),
            ("Tab and Shift Tab or Numpad 9 and 7", "Jumps to the next or previous section or category."),
            ("Page Up and Page Down", "Jumps forward or backward by 5 items (or adjusts sliders coarsely)."),
            ("Home and End", "Jumps to the first or last item of the current screen."),
            ("Alt Shift N or NVDA Shift N", "Opens the searchable Quick Navigator on the active screen."),
            ("Alt 1 to 9 and Alt 0", "Directly activates or focuses priority controls 1 to 10 in the active window."),
            ("Control Tab, Control Shift Tab, and Alt Shift 1 to 9", "Switches directly to the next, previous, or numbered tab in the active window."),
            ("Control Enter", "Triggers the primary confirm action in the active window (Confirm, Apply, Play, Save, Load, Colonize)."),
            ("Control F", "Focuses the search field in the active window or opens Quick Navigator."),
            ("Alt Left and Alt Right", "Moves to the previous or next sibling entity (planet or starbase)."),
            ("NVDA Tab", "Announces where am I: window, section, control, and current position."),
            ("Numpad 5", "Rereads the currently selected control."),
            ("NVDA D, Alt Shift D, or Numpad Multiply", "Reads the full native tooltip of the selected control."),
            ("Alt Shift P or NVDA Alt P", "Parks the mouse cursor outside the active area and dismisses open tooltips."),
            ("Applications key or Shift F10", "Right-clicks the current control (dismisses alerts, cancels build queue items, or opens context menus)."),
            ("Alt Page Up and Alt Page Down", "Manually scrolls the active list up or down."),
            ("Ctrl R or Numpad Slash", "Reads the summary of the active window."),
            ("Numpad Dot", "Immediate speech silence."),
        ),
    ),
    (
        "controls",
        "Controls, Selectors, and Text",
        (
            ("Left and Right or Numpad 4 and 6", "Adjusts selector or slider values, or moves selection."),
            ("Shift Left and Shift Right", "Coarse 5-step adjustment on audio or game sliders."),
            ("Enter or Numpad Enter", "Activates the selected button, tab, checkbox, or row."),
            ("Space", "Activates the current control in menus; toggles pause in game."),
            ("Escape", "Closes help, Outliner, Orders Menu, or the active secondary window (inside General Help, returns to categories first)."),
        ),
    ),
    (
        "ingame_outliner",
        "In-Game HUD, Outliner, and Fleets",
        (
            ("Alt O or NVDA Shift O", "Toggles between in-game HUD and virtualized Outliner (opens Outliner if closed)."),
            ("Alt G or NVDA Shift G", "Opens or closes the Dynamic Galaxy Atlas (known systems, hyperlanes, borders, and bodies)."),
            ("Alt Home, Alt Shift C, NVDA Shift Home, or NVDA Numpad Enter", "Centers the camera on the empire's capital star system, closing any open virtual overlays."),
            ("Alt B or NVDA Alt B", "Opens or closes System Bodies view for the active system to target or order a single planet, star, or asteroid."),
            ("Alt Shift B or NVDA Shift B", "Opens or closes persistent Galaxy Bookmarks for the current game."),
            ("NVDA Numpad 1 to 9", "Saves the active or selected Atlas system into a bookmark slot."),
            ("Control Numpad 1 to 9", "Opens the saved bookmark system directly in the Atlas."),
            ("Alt M or NVDA Shift M", "Opens or closes the Internal Market (buying, selling, and automatic monthly trades)."),
            ("Alt I or NVDA Shift I", "Reads the grouped Empire Budget highlighting any deficit resources upfront."),
            ("Alt F or NVDA Shift F", "Opens or closes System Quick Search (Gotobox)."),
            ("Alt K or NVDA Shift K", "Opens or closes Scientific Research (Physics, Society, Engineering)."),
            ("Alt Q or NVDA Shift Q", "Reads status and order queue of the selected fleet or ship."),
            ("Alt V or NVDA Shift V", "Opens or closes Fleet Manager (naval capacity, templates, reinforcements, and upgrades)."),
            ("Alt P or NVDA Shift P", "Opens or closes Expansion Planner (habitable planets and colonization)."),
            ("Alt C or NVDA Shift C", "Reads active combat status and your empire fleet positions."),
            ("Alt U or NVDA Shift U", "Opens or closes the Empire and Diplomacy Quick Menu (12 sidebar panels)."),
            ("Alt J or NVDA Shift J", "Opens or closes Government and Council (agendas, edicts, policies, and factions)."),
            ("Alt W or NVDA Shift W", "Reads known diplomatic contacts, closed borders, and active wars."),
            ("Alt Shift Enter (or Control Shift Enter)", "Opens the Orders Menu on the selected celestial body (in System Bodies view) or at map center."),
            ("Alt T or NVDA Shift T", "Reads current date, pause state, and game speed."),
            ("Alt R or NVDA Shift R", "Reads all main resources with monthly balances."),
            ("Alt A or NVDA Shift A", "Reads active alerts and notifications."),
            ("Control S (or Control Numpad Dot)", "Automatic quick save of the active game with sound and speech confirmation."),
            ("Plus and Minus", "Increases or decreases game speed while in game."),
        ),
    ),
    (
        "help_service",
        "Add-on Settings, Help, Announcements, and Service",
        (
            ("Alt Shift S or NVDA Alt Shift S", "Opens StellarisAccess Settings (add-on language, announcement verbosity, automatic window readout, delayed control hints, sound feedback, logging, cursor parking, and performance)."),
            ("NVDA H or Alt H", "Opens or closes this categorized General Help (Up and Down chooses, Right or Enter opens, Left goes back, Escape or Backspace goes back or closes; F1 stays native to Stellaris)."),
            ("Alt Shift H or NVDA Shift H", "Opens or closes Context Help filtered to the active screen."),
            ("Alt Shift F", "Cycles automatic announcement verbosity profile (Standard, Essential, Silent)."),
            ("Control Alt Page Up, Page Down, Home, and End", "Browses the history of the last 100 announcements and notifications."),
            ("Alt Shift L or NVDA Shift L", "Toggles runtime log level between standard Light and full Debug."),
            ("NVDA Shift S", "Announces version, reader status, log level, and active window."),
            ("NVDA Shift D", "Saves a JSON diagnostic report with telemetry, recent commands, and snapshot."),
            ("NVDA Shift E", "Temporarily suspends or resumes StellarisAccess."),
        ),
    ),
    (
        "numpad",
        "Numeric Keypad (NumLock On)",
        (
            ("Level 1 (no modifier) — Navigation and immediate control", "8 and 2 previous or next item; 4 and 6 value or category; 7 and 9 section; 1 and 3 jump 5 items; 5 repeat; 0 Pause or activate; Enter activate; / summary; * native tooltip; . silence; + and - native game speed."),
            ("Level 2 (Control + Alt + Numpad) — Extended window actions and history", "7 and 1 first and last item; 4 and 6 5-step adjust; 8 and 2 scroll list; 9 and 3 next or previous tab; 5 where am I; 0 back; Enter right-click; / context help; * Quick Navigator; - and + announcement history. Dot left unbound to avoid Windows Ctrl+Alt+Del."),
            ("Level 3 (Alt + Numpad) — Screens and HUD readouts", "Alt 7 Outliner; Alt 8 Atlas; Alt 9 System Bodies; Alt 4 Research; Alt 5 Government; Alt 6 Market; Alt 1 Fleet Manager; Alt 2 Expansion; Alt 3 Empire Menu; Alt 0 System Search; Alt / date; Alt * resources; Alt - alerts; Alt + fleet orders; Alt Enter map orders; Alt . budget."),
            ("Level 4 (Control + Numpad and NVDA + Numpad) — Bookmarks, quick save, and cursor", "Control 1..9 jump to bookmark slot; Control 0 bookmarks list; Control . quick save; NVDA 1..9 save bookmark slot; NVDA 0 park cursor; NVDA Enter capital system. General help, settings, and primary confirm remain on their main keyboard shortcuts."),
        ),
    ),
)

CONTEXT_HINTS_EN: dict[str, tuple[str, tuple[tuple[str, str], ...]]] = {
    "frontendgui": (
        "Main Menu",
        (
            ("Up and Down", "Browse main menu entries (New Game, Load Game, Settings, Exit)."),
            ("Enter", "Opens the selected section."),
            ("Alt Shift S or NVDA Alt Shift S", "Opens StellarisAccess Settings."),
            ("Ctrl R or Numpad Slash", "Reads the current Stellaris title and version."),
        ),
    ),
    "settings_view": (
        "Settings",
        (
            ("Tab and Shift Tab", "Moves between the five settings tabs and sections."),
            ("Left and Right", "Adjusts selectors and sliders by one step."),
            ("Page Up and Page Down or Shift Left and Right", "Adjusts sliders and selectors by 5 steps."),
            ("Enter or Space", "Switches tabs, toggles checkboxes, or enters a text field."),
            ("Alt Shift S or NVDA Alt Shift S", "Opens internal StellarisAccess Settings."),
            ("Escape", "Closes Settings without saving and returns to the main menu."),
        ),
    ),
    "game_setup": (
        "New Game",
        (
            ("Tab and Shift Tab or Numpad 9 and 7", "Jumps between Tabs, Game Settings, Galaxy Shape, Scroll List, Selected Empire, and Actions."),
            ("Up and Down or Numpad 8 and 2", "Browses settings, available empires, or galaxy shapes."),
            ("Left and Right or Numpad 4 and 6", "Directly adjusts game and galaxy selector values."),
            ("Enter", "Activates tabs, checkboxes (such as Ironman or Random), galaxy shapes, Scroll List, Custom Empire, or Play."),
            ("Ctrl R or Numpad Slash", "Reads empire summary, main settings, and selected galaxy shape."),
            ("Escape", "Returns to the previous screen or main menu."),
        ),
    ),
    "empire_creation": (
        "Custom Empire",
        (
            ("Tab and Shift Tab or Numpad 9 and 7", "Jumps between Empire Categories, Text Fields, Options, Summary, and Actions."),
            ("Up and Down or Numpad 8 and 2", "Browses empire categories or current editor controls."),
            ("Enter", "Opens the selected category, enters a text field to type, or activates Save or Apply and Close."),
            ("Left and Right or Numpad 4 and 6", "Adjusts selectors or cycles options when available."),
            ("Ctrl R or Numpad Slash", "Reads summary, field values, and validation status."),
            ("Escape", "Returns from the current editor to the categories menu or New Game."),
        ),
    ),
    "popup_dialog": (
        "Confirmation Dialog",
        (
            ("Up and Down or Numpad 8 and 2", "Reads the message and moves between Cancel and Confirm."),
            ("Enter", "Activates the selected button (Cancel is always listed first for safety)."),
            ("Ctrl R or Numpad Slash", "Rereads title, full message, and available options."),
            ("Escape", "Safely cancels and closes the confirmation dialog."),
        ),
    ),
    "loadgame_view": (
        "Load Game",
        (
            ("Up and Down", "Browses available save files."),
            ("Enter", "Selects or loads the current save file."),
            ("Escape", "Cancels and returns to the previous menu."),
        ),
    ),
    "atlas:overview": (
        "Galaxy Atlas",
        (
            ("Up and Down or Numpad 8 and 2", "Browses known systems sorted by jump distance from the origin."),
            ("Tab and Shift Tab or Numpad 9 and 7", "Jumps between Galaxy Summary, Known Systems, Bookmarks, and Atlas Actions."),
            ("Enter on a system", "Opens full details with hyperlanes, celestial bodies, transit, and route."),
            ("NVDA Numpad 1 to 9", "Saves the selected system to the chosen bookmark slot."),
            ("Control Numpad 1 to 9", "Jumps directly to the details of a bookmarked system."),
            ("Ctrl R or Numpad Slash", "Reads summary of known systems and fog of war."),
            ("Escape or Alt G", "Closes the Atlas and returns to the previous view."),
        ),
    ),
    "atlas:system": (
        "System Details",
        (
            ("Tab and Shift Tab or Numpad 9 and 7", "Jumps between System Status, Hyperlanes, Celestial Bodies, and System Actions."),
            ("Enter on a known hyperlane", "Moves directly to the connected system while staying in the Atlas."),
            ("Enter on Set as jump origin", "Recalculates all distances and routes starting from this system."),
            ("Enter on Add or Remove bookmark", "Saves or removes the system from this game's bookmarks."),
            ("Enter on Focus on map", "Opens Quick Search prefilled with the system name."),
            ("NVDA Numpad 1 to 9", "Saves this system directly to slot 1 through 9."),
            ("Ctrl R or Numpad Slash", "Reads class, control, transit, jumps, hyperlanes, and bodies."),
            ("Escape", "Returns to the systems list or bookmarks."),
        ),
    ),
    "atlas:bookmarks": (
        "Galaxy Bookmarks",
        (
            ("Up and Down or Numpad 8 and 2", "Browses bookmarks saved in the current game (filtered by fog of war)."),
            ("Enter on a slot", "Opens details for the saved system directly."),
            ("Enter on Remove slot", "Deletes the bookmark from the current game."),
            ("Control Numpad 1 to 9", "Quickly jumps to the corresponding bookmark from outside this view too (NVDA Numpad 1 to 9 saves a slot)."),
            ("Escape or Alt Shift B", "Closes Galaxy Bookmarks."),
        ),
    ),
    "maingui": (
        "Game HUD",
        (
            ("Alt O or NVDA Shift O", "Opens Outliner navigation for sectors, planets, fleets, ships, and shipyards."),
            ("Alt F or NVDA Shift F", "Opens System Quick Search to center the map on a known system."),
            ("Alt Q or NVDA Shift Q", "Reads status and order queue of the selected fleet or ship."),
            ("Alt V or NVDA Shift V", "Opens or closes Fleet Manager (naval capacity, templates, reinforcements, and upgrades)."),
            ("Alt P or NVDA Shift P", "Opens or closes Expansion Planner (habitable planets and colonization)."),
            ("Alt C or NVDA Shift C", "Reads active combat status and your empire fleet positions."),
            ("Alt U or NVDA Shift U", "Opens or closes the Empire and Diplomacy Quick Menu (12 sidebar panels)."),
            ("Alt J or NVDA Shift J", "Opens or closes Government and Council (agendas, edicts, policies, and factions)."),
            ("Alt W or NVDA Shift W", "Reads known diplomatic contacts, closed borders, and active wars."),
            ("Alt Shift Enter (or Control Shift Enter)", "Opens the Orders Menu on the selected celestial body or at map center."),
            ("Alt T or NVDA Shift T", "Reads current date, pause, and speed."),
            ("Alt R or NVDA Shift R", "Reads all resources with monthly balances."),
            ("Alt A or NVDA Shift A", "Reads active alerts and notifications."),
            ("Alt Shift S or NVDA Alt Shift S", "Opens StellarisAccess Settings."),
            ("Space, Plus, and Minus", "Native pause and game speed controls."),
            ("Escape", "Opens the Stellaris pause menu."),
        ),
    ),
    "outliner": (
        "Outliner",
        (
            ("Tab and Shift Tab or Numpad 9 and 7", "Jumps quickly between Outliner Tabs, categories (Sectors, Fleets, Ships, Shipyards), and Actions."),
            ("Up and Down", "Browses category headers, sectors, and individual entities."),
            ("Enter", "Expands or collapses a category or sector; opens planets, fleets, or ships."),
            ("Alt F and Alt Q", "Opens System Quick Search or reads selected fleet orders."),
            ("Alt T, Alt R, Alt A", "Reads time, resources, and alerts on the fly while staying in the Outliner."),
            ("Space", "Toggles pause in game."),
            ("Escape or Alt O", "Exits the Outliner back to the Game HUD without opening the pause menu."),
        ),
    ),
    "gotobox": (
        "System Quick Search",
        (
            ("Enter on search field", "Enters edit mode so you can type a known system name to filter results."),
            ("Up and Down", "Browses matching systems in the results list."),
            ("Enter on a system", "Centers the map on the selected system."),
            ("Escape", "Closes quick search and returns to the previous view."),
        ),
    ),
    "planet_view": (
        "Planet View",
        (
            ("Tab and Shift Tab or Numpad 9 and 7", "Jumps between Planet Tabs, Planet Status, Districts and Buildings, Build Queue, and Actions."),
            ("Up and Down", "Browses metrics, districts, build queue, decisions, and planet actions."),
            ("Enter", "Switches tabs (Z X C V B), builds a district, or opens panels such as Decisions."),
            ("Ctrl R or Numpad Slash", "Reads the colony economic and demographic summary."),
            ("Escape", "Closes the side panel first (such as Decisions), then Planet View."),
        ),
    ),
    "market_view": (
        "Internal Market",
        (
            ("Tab and Shift Tab or Numpad 9 and 7", "Jumps between Market Status, Resources, Buy, Sell, Automatic Monthly Trades, and Actions."),
            ("Up and Down", "Browses tradable resources, buy or sell lots, and active monthly trades."),
            ("Enter", "Selects a resource, executes an instant trade, or opens or edits a monthly trade."),
            ("Ctrl R or Numpad Slash", "Reads market status, unit prices, and active monthly trade count."),
            ("Escape or Alt M", "Closes the Internal Market."),
        ),
    ),
    "monthly_trade_view": (
        "Automatic Monthly Trade",
        (
            ("Up and Down", "Browses Trade Type (Buy or Sell), Resource, Monthly Quantity, Limit Price, and Actions."),
            ("Left and Right or Numpad 4 and 6", "Adjusts monthly quantity or unit limit price."),
            ("Enter", "Selects type and resource, or confirms or cancels the monthly trade."),
            ("Ctrl R or Numpad Slash", "Reads current resource, quantity, and limit price."),
            ("Escape", "Cancels or removes the monthly trade and returns to the Internal Market."),
        ),
    ),
    "fleet_view": (
        "Fleet View",
        (
            ("Alt Q or NVDA Shift Q", "Immediately reads fleet name, type, order queue, and current activity."),
            ("Alt F or NVDA Shift F", "Opens System Quick Search while keeping the ship selected."),
            ("Alt Shift Enter (or Control Shift Enter)", "Opens the Orders Menu on the selected celestial body (in System Bodies view) or at map center."),
            ("Up and Down", "Browses fleet status, orders, integrity, and actions."),
            ("Escape", "Closes Fleet View and returns to the previous Outliner row."),
        ),
    ),
    "event_window": (
        "Event",
        (
            ("Ctrl R or Numpad Slash", "Reads the full event title, description, and options list."),
            ("Up and Down", "Browses narrative text and available options (including disabled ones)."),
            ("Enter", "Chooses the selected option."),
        ),
    ),
    "technology_view": (
        "Scientific Research",
        (
            ("Tab and Shift Tab or Numpad 9 and 7", "Jumps directly between Physics, Society, Engineering, and Technology Actions."),
            ("Up and Down", "Browses bonus, active research, progress, effects, and choose or change buttons."),
            ("Enter", "Opens technology selection, picks a tech, or toggles auto-research."),
            ("Ctrl R or Numpad Slash", "Reads a quick summary of all three research branches."),
            ("Escape or Alt K", "Closes the selection list first, then Scientific Research."),
        ),
    ),
    "fleet_action_view": (
        "Fleet Orders Menu",
        (
            ("Up and Down", "Browses available actions."),
            ("Enter", "Executes the selected order."),
            ("Escape", "Closes the orders menu."),
        ),
    ),
    "starbase_view": (
        "Starbase and Shipyard",
        (
            ("Tab and Shift Tab or Numpad 9 and 7", "Jumps between Starbase Tabs, Status, Modules and Buildings, Shipyard, Queue, and Actions."),
            ("Enter on a tab", "Switches tabs via native keys Z Starbase, X Defenses, C Fleet Builder, V Shipyard."),
            ("Enter on a module, building, or ship", "Builds or cancels the selected item."),
            ("Ctrl R or Numpad Slash", "Reads class, module capacity, defenses, and queued items."),
            ("Escape", "Closes the side panel first, then Starbase."),
        ),
    ),
    "fleet_manager_view": (
        "Fleet Manager",
        (
            ("Tab and Shift Tab or Numpad 9 and 7", "Jumps between Tabs, Capacity and Reinforcements, Managed Fleets, Selected Fleet, and Actions."),
            ("Left and Right or Numpad 4 and 6", "Adjusts desired count for each ship design in the selected fleet."),
            ("Enter on a tab", "Switches between Fleet Manager (Z), Ship Designer (X), and Creature Designer (C)."),
            ("Ctrl R or Numpad Slash", "Reads naval capacity, selected fleet, and managed fleet count."),
            ("Escape or Alt V", "Closes add-design panel first, then Fleet Manager."),
        ),
    ),
    "expansion_planner_view": (
        "Expansion Planner",
        (
            ("Tab and Shift Tab or Numpad 9 and 7", "Jumps between Expansion Filters, Habitable Planets, and Sorting."),
            ("Enter or Space on a filter", "Toggles the filter (surveyed, colonizable, terraforming)."),
            ("Enter on a planet", "Selects the planet to center it or start colonization."),
            ("Ctrl R or Numpad Slash", "Reads how many planets were found and details of the first one."),
            ("Escape or Alt P", "Closes the Expansion Planner."),
        ),
    ),
    "colonize_planet_view": (
        "Colonize Planet",
        (
            ("Up and Down or Numpad 8 and 2", "Browses target planet info, available species or colony ships, and confirmation."),
            ("Enter on a species or colony ship", "Selects the colonization source."),
            ("Enter on Colonize", "Starts colonizing the planet."),
            ("Ctrl R or Numpad Slash", "Reads planet, class, size, and available options count."),
            ("Escape", "Cancels colonization and closes the dialog."),
        ),
    ),
    "combat_view": (
        "Space Combat",
        (
            ("Up and Down or Numpad 8 and 2", "Browses allied and enemy damage, involved fleets, and battle actions."),
            ("Enter on Emergency FTL Retreat", "Orders an immediate retreat for the fleet."),
            ("Alt C, Ctrl R, or Numpad Slash", "Rereads the concise summary of the ongoing battle."),
            ("Escape", "Closes the combat window."),
        ),
    ),
    "empire:menu": (
        "Empire and Diplomacy Menu",
        (
            ("Up and Down or Numpad 8 and 2", "Browses all 12 left sidebar screens."),
            ("Enter", "Directly opens the selected screen (Government, Traditions, Leaders, Species, Contacts, etc.)."),
            ("Escape or Alt U", "Closes the quick menu."),
        ),
    ),
    "council_view": (
        "Government Council",
        (
            ("Enter on tabs", "Switches between Council (Z), Edicts and Policies (X), Factions (C), and Ideologies (V)."),
            ("Escape or Alt J", "Closes agenda panels or the Council."),
        ),
    ),
    "government_view": (
        "Empire Government",
        (
            ("Enter on tabs", "Switches between Government (Z), Budget (X), Demographics (C), and Advisor (V)."),
            ("Escape", "Closes the Government screen."),
        ),
    ),
    "edicts_view": (
        "Edicts and Policies",
        (
            ("Enter on tabs", "Switches between Council (Z), Edicts and Policies (X), Factions (C), and Ideologies (V)."),
            ("Enter on an item", "Activates or modifies an edict or policy."),
            ("Escape", "Closes Edicts and Policies."),
        ),
    ),
    "factions_view": (
        "Political Factions",
        (
            ("Up and Down", "Browses factions, approval, support, and issues."),
            ("Escape", "Closes Political Factions."),
        ),
    ),
    "situation_log": (
        "Situation Log",
        (
            ("Enter on tabs", "Switches between Situations (Z), Anomalies (X), Objectives (C), and Victory (V)."),
            ("Escape", "Closes the Situation Log."),
        ),
    ),
    "leaders_view": (
        "Empire Leaders",
        (
            ("Up and Down", "Browses leaders, class, level, and actions (hire, dismiss, assign)."),
            ("Escape", "Closes Leaders."),
        ),
    ),
    "traditions_view": (
        "Traditions and Ascension",
        (
            ("Enter on tabs", "Switches between Traditions (Z) and Crisis (C)."),
            ("Enter", "Adopts a tradition or opens Ascension Perks."),
            ("Escape", "Closes Traditions and Ascension."),
        ),
    ),
    "species_view": (
        "Species",
        (
            ("Up and Down", "Browses species, pops, rights, and genetic templates."),
            ("Escape", "Closes Species."),
        ),
    ),
    "galaxy_view": (
        "Contacts and Empires",
        (
            ("Enter on tabs", "Switches between Contacts (Z), Agreements (X), and Shroud (C)."),
            ("Alt W, Ctrl R, or Numpad Slash", "Reads summary of contacted empires and wars."),
            ("Escape", "Closes Contacts and Empires."),
        ),
    ),
    "diplomacy_view": (
        "Diplomacy and Espionage",
        (
            ("Enter on tabs", "Switches between Diplomacy (Z) and Espionage (X)."),
            ("Alt W, Ctrl R, or Numpad Slash", "Reads summary of relations and espionage."),
            ("Escape", "Closes Diplomacy."),
        ),
    ),
    "first_contact_view": (
        "First Contact",
        (
            ("Up and Down", "Reads clues, difficulty, progress, and assigns a scientist."),
            ("Escape", "Closes First Contact."),
        ),
    ),
    "federation_view": (
        "Federation",
        (
            ("Enter on tabs", "Switches between Levels (Z), Members (X), Fleets (C), and Laws (V)."),
            ("Escape", "Closes Federation."),
        ),
    ),
    "galactic_community_view": (
        "Galactic Community",
        (
            ("Enter on tabs", "Switches between Community (Z), Senate (X), and Resolutions (C)."),
            ("Escape", "Closes Galactic Community."),
        ),
    ),
    "waroverview": (
        "War Overview",
        (
            ("Up and Down", "Reads war exhaustion, battles, and peace proposals."),
            ("Alt W, Ctrl R, or Numpad Slash", "Reads summary of the current war."),
            ("Escape", "Closes War Overview."),
        ),
    ),
    "war_goals_view": (
        "War Goals",
        (
            ("Up and Down", "Chooses war goal, allies, and confirms."),
            ("Escape", "Cancels and closes War Goals."),
        ),
    ),
    "claims_view": (
        "Claims",
        (
            ("Up and Down", "Browses systems, cost, and add or remove claim buttons."),
            ("Escape", "Closes Claims."),
        ),
    ),
    "combat_stats_view": (
        "Battle Report",
        (
            ("Up and Down or Numpad 8 and 2", "Browses location, involved fleets, and lost ships."),
            ("Alt C, Ctrl R, or Numpad Slash", "Rereads outcome and main battle losses."),
            ("Escape", "Closes the battle report."),
        ),
    ),
    "pause_menu": (
        "Pause Menu",
        (
            ("Up and Down", "Browses Save Game, Load Game, Settings, Main Menu, Exit, and Resume."),
            ("Enter", "Activates the selected entry."),
            ("Escape", "Resumes the game."),
        ),
    ),
    "start_screen": (
        "Empire Welcome",
        (
            ("Up and Down", "Reads the starting empire description."),
            ("Enter or Escape", "Closes the welcome screen and starts playing."),
        ),
    ),
    "leader_pool_view": (
        "Leader Recruitment",
        (
            ("Up and Down", "Browses available candidates, class, age, traits, and recruitment cost."),
            ("Enter", "Recruits the selected leader."),
            ("Escape", "Closes Leader Recruitment."),
        ),
    ),
    "assign_trait_view": (
        "Assign Trait",
        (
            ("Up and Down", "Browses available traits for the leader."),
            ("Enter", "Applies the selected trait."),
            ("Escape", "Closes without assigning traits."),
        ),
    ),
    "assign_leader_view": (
        "Assign Leader",
        (
            ("Up and Down", "Browses available leaders for the selected assignment."),
            ("Enter", "Assigns the chosen leader."),
            ("Escape", "Cancels and closes the selection."),
        ),
    ),
    "select_leader_view": (
        "Select Leader",
        (
            ("Up and Down", "Browses candidate leaders."),
            ("Enter", "Confirms the leader choice."),
            ("Escape", "Closes without changing selection."),
        ),
    ),
    "ascension_perks_view": (
        "Ascension Perks",
        (
            ("Up and Down", "Browses unlockable perks, requirements, and descriptions."),
            ("Enter", "Selects and confirms the chosen perk."),
            ("Escape", "Closes Ascension Perks."),
        ),
    ),
    "espionage_operation_view": (
        "Espionage Operation",
        (
            ("Up and Down", "Browses stages, progress, infiltration, and operation actions."),
            ("Enter", "Activates or confirms the selected action."),
            ("Escape", "Closes the operation panel."),
        ),
    ),
    "agreement_negotiation_view": (
        "Agreement Negotiation",
        (
            ("Tab and Shift Tab", "Jumps between conditions, terms, resources, and actions."),
            ("Up and Down", "Browses agreement clauses."),
            ("Enter", "Edits the clause or sends the proposal."),
            ("Escape", "Closes without sending the agreement."),
        ),
    ),
    "empire_view": (
        "Colonies and Sectors",
        (
            ("Tab and Shift Tab", "Jumps between tabs, sectors, planets, and actions."),
            ("Up and Down", "Browses planets, governors, and sector indicators."),
            ("Enter", "Opens the selected planet or control."),
            ("Escape", "Closes Colonies and Sectors."),
        ),
    ),
    "savegame_view": (
        "Save Game",
        (
            ("Tab and Shift Tab", "Moves between Text Fields, Controls and Actions, and Information."),
            ("Enter on Save Name", "Enters edit mode to type the save game name."),
            ("Enter on Save", "Confirms saving the game."),
            ("Escape", "Closes without saving."),
        ),
    ),
    "ship_designer_view": (
        "Ship Designer",
        (
            ("Tab and Shift Tab", "Jumps between text fields, controls, and information."),
            ("Up and Down", "Browses ship designs, auto-generate, save, or delete."),
            ("Enter", "Activates the control or edits the design name."),
            ("Escape", "Closes Ship Designer."),
        ),
    ),
    "discoveries_view": (
        "Discoveries and Relics",
        (
            ("Tab and Shift Tab", "Jumps between Tabs, Summary, Relics, Artifact Actions, Astral Actions, Collection, Vivarium, and Actions."),
            ("Up and Down", "Browses relics, artifact actions, specimens, or critters."),
            ("Enter", "Switches tabs (Z, X, C, V), activates a relic or artifact action, or closes the window."),
            ("NVDA D or Alt Shift D", "Reads the native tooltip of the selected relic, action, or specimen."),
            ("Ctrl R or Numpad Slash", "Reads summary of relics found, triumph, artifacts, and available actions."),
            ("Escape", "Closes Discoveries and Relics."),
        ),
    ),
    "context_orders": (
        "Orders Menu",
        (
            ("Up and Down or Numpad 8 and 2", "Browses available actions for the fleet or ship on the chosen target."),
            ("Enter", "Confirms and executes the selected order."),
            ("Escape", "Closes the Orders Menu without deselecting the fleet."),
        ),
    ),
    "outliner_options": (
        "Outliner Options",
        (
            ("Up and Down", "Browses categories, visibility checkboxes, and move up or down buttons."),
            ("Enter", "Toggles the category or changes its order."),
            ("Escape", "Closes Outliner Options."),
        ),
    ),
    "anomaly_view": (
        "Anomaly",
        (
            ("Up and Down", "Browses level, difficulty, scientist, and research options."),
            ("Enter", "Starts research, assigns a scientist, or leaves the anomaly."),
            ("Escape", "Closes the anomaly screen."),
        ),
    ),
    "archaeology_view": (
        "Archaeological Site",
        (
            ("Tab and Shift Tab", "Jumps between story, chapters, excavation options, and actions."),
            ("Enter", "Chooses the excavation option or assigns a scientist."),
            ("Escape", "Closes the archaeological site."),
        ),
    ),
    "astral_rift_view": (
        "Astral Rift",
        (
            ("Tab and Shift Tab", "Jumps between story, stages, options, and actions."),
            ("Enter", "Chooses the option or advances to the next stage."),
            ("Escape", "Closes the astral rift."),
        ),
    ),
    "manual_resettlement_view": (
        "Manual Resettlement",
        (
            ("Tab and Shift Tab", "Moves between planet dropdowns, pop list, and actions."),
            ("Enter", "Opens a planet dropdown or moves the selected pop."),
            ("Escape", "Closes resettlement."),
        ),
    ),
    "trade_view": (
        "Diplomatic Trade",
        (
            ("Tab and Shift Tab", "Jumps between offers, demands, trade balance, and confirmation."),
            ("Up and Down", "Browses resources, treaties, and increase or decrease buttons."),
            ("Escape", "Closes without sending the trade."),
        ),
    ),
    "category_policies_view": (
        "Policies",
        (
            ("Up and Down", "Browses available options for the selected policy."),
            ("Enter", "Applies the chosen option."),
            ("Escape", "Closes the policies panel."),
        ),
    ),
    "megastructure_view": (
        "Megastructure",
        (
            ("Tab and Shift Tab", "Jumps between status, modules, construction, and actions."),
            ("Enter", "Upgrades, manages modules, or opens the catalog."),
            ("Escape", "Closes the megastructure view."),
        ),
    ),
    "system_bodies": (
        "System Celestial Bodies",
        (
            ("Tab and Shift Tab", "Jumps between System Summary, Opportunity Bodies, Other Framed Bodies, Offscreen Bodies, and System Actions."),
            ("Up and Down", "Browses planets, stars, asteroids, worked or unworked deposits, anomalies, and archaeological sites."),
            ("Enter on a framed body", "Directly selects that celestial body in the system view."),
            ("Alt Shift Enter on a framed body", "Opens the Orders Menu (right-click) directly on that celestial body (alias Control Shift Enter; requires a selected fleet)."),
            ("NVDA D or Alt Shift D", "Reads the native tooltip of the highlighted control."),
            ("Ctrl R or Numpad Slash", "Reads system summary, unworked deposits, and anomalies."),
            ("Escape or Alt B", "Closes System Bodies view and returns to the HUD."),
        ),
    ),
    "multiplayer_view": (
        "Multiplayer Server Browser",
        (
            ("Tab and Shift Tab", "Jumps between Profile and Search, Main Actions, Available Servers, Filters, and Sorting."),
            ("Ctrl F", "Focuses the server name search field immediately."),
            ("Enter", "Refreshes servers, opens Host Game, Direct Join, or toggles a filter."),
            ("Escape", "Returns to the main menu."),
        ),
    ),
    "multiplayer_coop_view": (
        "Co-op Server Browser",
        (
            ("Tab and Shift Tab", "Jumps between Profile and Search, Main Actions, Available Servers, Filters, and Sorting."),
            ("Ctrl F", "Focuses the server name search field immediately."),
            ("Enter", "Refreshes servers, opens Host Game, Direct Join, or toggles a filter."),
            ("Escape", "Returns to the main menu."),
        ),
    ),
    "mp_host_window": (
        "Host Game",
        (
            ("Tab and Shift Tab", "Jumps between Server Configuration and Actions."),
            ("Left and Right", "Changes server visibility."),
            ("Ctrl Enter", "Confirms and starts hosting the game."),
            ("Escape", "Cancels and returns to the server browser."),
        ),
    ),
    "mp_connect_window": (
        "Direct Join Server",
        (
            ("Up and Down", "Moves through server address or ID, password, and actions."),
            ("Ctrl Enter", "Joins the entered server."),
            ("Escape", "Cancels and returns to the server browser."),
        ),
    ),
    "mp_game_setup": (
        "Multiplayer Lobby",
        (
            ("Tab and Shift Tab", "Jumps between Tabs, Players, Lobby Chat, Galaxy Settings, and Actions."),
            ("Enter", "Selects an empire, sends messages, or copies the server ID."),
            ("Escape", "Returns to the previous menu."),
        ),
    ),
    "ingame_mp_lobby": (
        "In-Game Lobby",
        (
            ("Tab and Shift Tab", "Jumps between Tabs, Chat, Players, and Actions."),
            ("Enter", "Opens chat input or activates lobby controls."),
            ("Escape", "Closes the in-game lobby."),
        ),
    ),
}

GLOBAL_HELP_SUMMARY_EN = (
    "StellarisAccess commands: "
    "Up and Down or Numpad 8 and 2 to navigate. "
    "Left and Right or Numpad 4 and 6 to adjust selectors and sliders. "
    "Page Up and Page Down or Shift Left and Shift Right for coarse slider adjustment or jumping 5 items. "
    "Tab and Shift Tab or Numpad 7 and 9 to switch sections. "
    "Enter to activate. Space pauses in game. "
    "Escape closes help, Outliner, Orders Menu, or windows. "
    "Alt O for Outliner, Alt U empire menu, Alt J government and council, Alt W diplomacy and wars, Alt G galaxy atlas, Alt Home or Alt Shift C capital system, Alt B system bodies, Alt Shift B bookmarks, Alt V fleet manager, Alt P expansion planner, Alt C combat status, Alt M market, Alt I budget, Alt K technology, Alt F system search, Alt Q fleet orders, Alt Shift Enter orders menu on body or map center. "
    "Alt T time and pause, Alt R resources, Alt A alerts and notifications. "
    "Numpad 5 to reread. NVDA D, Alt Shift D, or Numpad Multiply reads tooltip. Alt Shift P or NVDA Alt P parks cursor and dismisses tooltips. NVDA Tab for where am I. Ctrl R or Numpad Slash for summary. "
    "Home and End first and last item. Alt Shift N Quick Navigator. "
    "Numpad Dot to silence speech. "
    "Alt Shift S or NVDA Alt Shift S for add-on Settings. "
    "NVDA H or Alt H for General Help. Alt Shift H or NVDA Shift H for Context Help. "
    "Alt Shift F announcement verbosity profile. Control Alt Page Up, Page Down, Home, and End announcement history. "
    "Alt Shift L for light or debug log level. "
    "NVDA Shift S for status. NVDA Shift E to suspend or resume. "
    "NVDA Shift D to save diagnostics."
)
