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

    # Level 2 — Shift + Numpad: Extended Navigation, Window & Control Actions
    # Windows kbdclass clears NumLock/Shift temporarily on Shift+Numpad0..9/.,
    # emitting shift+numLockNumpad*, shift+numpad*, or bare nav names while
    # GetKeyState(VK_NUMLOCK) & 1 remains 1. All 3 forms are safe because
    # getScript() passes them through natively whenever NumLock is OFF.
    "kb:shift+numLockNumpad7": "navEdge",
    "kb:shift+numpad7": "navEdge",
    "kb:numpad7": "navEdge",
    "kb:shift+numLockNumpad1": "navEdge",
    "kb:shift+numpad1": "navEdge",
    "kb:numpad1": "navEdge",
    "kb:shift+numLockNumpad4": "adjustCoarsePrev",
    "kb:shift+numpad4": "adjustCoarsePrev",
    "kb:numpad4": "adjustCoarsePrev",
    "kb:shift+numLockNumpad6": "adjustCoarseNext",
    "kb:shift+numpad6": "adjustCoarseNext",
    "kb:numpad6": "adjustCoarseNext",
    "kb:shift+numLockNumpad8": "scrollList",
    "kb:shift+numpad8": "scrollList",
    "kb:numpad8": "scrollList",
    "kb:shift+numLockNumpad2": "scrollList",
    "kb:shift+numpad2": "scrollList",
    "kb:numpad2": "scrollList",
    "kb:shift+numLockNumpad9": "switchTab",
    "kb:shift+numpad9": "switchTab",
    "kb:numpad9": "switchTab",
    "kb:shift+numLockNumpad3": "switchTab",
    "kb:shift+numpad3": "switchTab",
    "kb:numpad3": "switchTab",
    "kb:shift+numLockNumpad5": "whereAmI",
    "kb:shift+numpad5": "whereAmI",
    "kb:numpad5": "whereAmI",
    "kb:shift+numLockNumpad0": "goBack",
    "kb:shift+numpadInsert": "goBack",
    "kb:numpadInsert": "goBack",
    "kb:shift+numpadEnter": "rightClickCurrent",
    "kb:shift+numpadDivide": "contextHelp",
    "kb:shift+numpadMultiply": "quickNavigator",
    "kb:shift+numpadDecimal": "parkCursor",
    "kb:shift+numpadDelete": "parkCursor",
    "kb:numpadDelete": "parkCursor",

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

    # Level 4 — Control + Numpad & Control + Shift + Numpad: Bookmarks, Quick Save & Service
    "kb:control+numLockNumpad0": "toggleBookmarks",
    "kb:control+numpadEnter": "primaryConfirm",
    "kb:control+numpadDecimal": "quickSave",
    "kb:control+numpadDivide": "help",
    "kb:control+numpadMultiply": "openSettings",
    "kb:control+numpadMinus": "historyNav",
    "kb:control+numpadPlus": "historyNav",
}

for _slot in range(1, 10):
    NUMPAD_GESTURE_MAP[f"kb:control+numLockNumpad{_slot}"] = "bookmarkJump"
    NUMPAD_GESTURE_MAP[f"kb:control+shift+numLockNumpad{_slot}"] = "bookmarkSave"
    NUMPAD_GESTURE_MAP[f"kb:control+shift+numpad{_slot}"] = "bookmarkSave"

# Keep kb:numpadDivide/numpadMultiply on @script decorators for regression tests,
# while ensuring every gesture key is explicit here as the single source of truth.
__all__ = ["NUMPAD_GESTURE_MAP", "VK_NUMLOCK", "is_numlock_on", "is_numpad_gesture"]
