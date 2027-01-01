"""NumLock-only 4-level thematic Numpad gesture map for StellarisAccess."""

from __future__ import annotations

import ctypes

VK_NUMLOCK = 0x90


def is_numlock_on() -> bool:
    """Return True when Windows NumLock toggle state is ON."""
    try:
        return bool(int(ctypes.windll.user32.GetKeyState(VK_NUMLOCK)) & 1)
    except Exception:
        return True


def is_numpad_gesture(gesture) -> bool:
    """Return True if the gesture originates from any numeric keypad key."""
    main = str(getattr(gesture, "mainKeyName", "") or "").lower()
    if "numpad" in main:
        return True
    for ident in getattr(gesture, "identifiers", ()) or ():
        if "numpad" in str(ident).lower():
            return True
    return False


# All gestures below are gated by AppModule.getScript(): when NumLock is OFF,
# every numpad gesture returns None and remains 100% native to NVDA / Windows.
NUMPAD_GESTURE_MAP: dict[str, str] = {
    # Level 1 — No modifier: Navigation, Reading, Immediate Control
    "kb:numLockNumpad8": "navPrev",
    "kb:numLockNumpad2": "navNext",
    "kb:numLockNumpad4": "adjustPrev",
    "kb:numLockNumpad6": "adjustNext",
    "kb:numLockNumpad7": "prevSection",
    "kb:numLockNumpad9": "nextSection",
    "kb:numLockNumpad1": "adjustCoarsePrev",
    "kb:numLockNumpad3": "adjustCoarseNext",
    "kb:numLockNumpad5": "readCurrent",
    "kb:numLockNumpad0": "activate",
    "kb:numpadEnter": "activate",
    "kb:numpadDivide": "readSummary",
    "kb:numpadMultiply": "readTooltip",
    "kb:numpadDecimal": "silence",
    # Note: kb:numpadPlus and kb:numpadMinus stay unbound for Stellaris speed +/-

    # Level 2 — Control + Alt + Numpad: Extended Navigation, Window Actions & History
    # Replaces Shift + Numpad to avoid Windows kbdclass NumLock suppression.
    # NOTE: kb:control+alt+numpadDecimal is intentionally unbound to avoid
    # triggering Windows Ctrl+Alt+Del (SAS) on keyboards that map Numpad . to Del.
    "kb:control+alt+numLockNumpad7": "navEdge",
    "kb:control+alt+numLockNumpad1": "navEdge",
    "kb:control+alt+numLockNumpad4": "adjustCoarsePrev",
    "kb:control+alt+numLockNumpad6": "adjustCoarseNext",
    "kb:control+alt+numLockNumpad8": "scrollList",
    "kb:control+alt+numLockNumpad2": "scrollList",
    "kb:control+alt+numLockNumpad9": "switchTab",
    "kb:control+alt+numLockNumpad3": "switchTab",
    "kb:control+alt+numLockNumpad5": "whereAmI",
    "kb:control+alt+numLockNumpad0": "goBack",
    "kb:control+alt+numpadEnter": "rightClickCurrent",
    "kb:control+alt+numpadDivide": "contextHelp",
    "kb:control+alt+numpadMultiply": "quickNavigator",
    "kb:control+alt+numpadMinus": "historyNav",
    "kb:control+alt+numpadPlus": "historyNav",

    # Level 3 — Alt + Numpad: Game Screens, Map & HUD Quick Readouts
    "kb:alt+numLockNumpad7": "toggleOutliner",
    "kb:alt+numLockNumpad8": "toggleAtlas",
    "kb:alt+numLockNumpad9": "toggleSystemBodies",
    "kb:alt+numLockNumpad4": "openTechnology",
    "kb:alt+numLockNumpad5": "openGovernment",
    "kb:alt+numLockNumpad6": "openMarket",
    "kb:alt+numLockNumpad1": "openFleetManager",
    "kb:alt+numLockNumpad2": "openExpansionPlanner",
    "kb:alt+numLockNumpad3": "toggleEmpireMenu",
    "kb:alt+numLockNumpad0": "openGotobox",
    "kb:alt+numpadDivide": "readHudTime",
    "kb:alt+numpadMultiply": "readHudResources",
    "kb:alt+numpadMinus": "readHudAlerts",
    "kb:alt+numpadPlus": "readFleetOrders",
    "kb:alt+numpadEnter": "mapCenterOrder",
    "kb:alt+numpadDecimal": "readBudget",

    # Level 4 — Control + Numpad & NVDA + Numpad: Bookmarks, Quick Save & Cursor Parking
    # control+numpad{Divide,Multiply,Minus,Plus,Enter} are intentionally unbound
    # to avoid conflicts with the clipboardEnhancement GlobalPlugin. General Help,
    # Settings, and Primary Confirm stay on their main keyboard shortcuts.
    "kb:control+numLockNumpad0": "toggleBookmarks",
    "kb:control+numpadDecimal": "quickSave",
    "kb:nvda+numLockNumpad0": "parkCursor",
    "kb:nvda+numpadEnter": "focusCapitalSystem",
}

for _slot in range(1, 10):
    NUMPAD_GESTURE_MAP[f"kb:control+numLockNumpad{_slot}"] = "bookmarkJump"
    NUMPAD_GESTURE_MAP[f"kb:nvda+numLockNumpad{_slot}"] = "bookmarkSave"

# Keep kb:numpadDivide/numpadMultiply on @script decorators for regression tests,
# while ensuring every gesture key is explicit here as the single source of truth.
__all__ = ["NUMPAD_GESTURE_MAP", "VK_NUMLOCK", "is_numlock_on", "is_numpad_gesture"]
