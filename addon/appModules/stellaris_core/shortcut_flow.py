"""AST-pure in-window direct control shortcuts, delayed hint scheduler, and enrichment."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Callable

from .i18n import tr
from .speech_priority import SpeechPriority
from .views.models import VirtualItem, VirtualItemKind, VirtualView

if TYPE_CHECKING:
    from .controller import AccessibilityController

_INTERACTIVE_KINDS: frozenset[VirtualItemKind] = frozenset({
    VirtualItemKind.BUTTON,
    VirtualItemKind.CHECKBOX,
    VirtualItemKind.TAB,
    VirtualItemKind.SPIN_OPTION,
    VirtualItemKind.SLIDER,
    VirtualItemKind.EDITBOX,
})

_DESTRUCTIVE_ID_TOKENS: tuple[str, ...] = (
    "disband",
    "delete",
    "resign",
    "destroy",
    "demolish",
    "dismiss",
    "surrender",
    "cancel_button",
    "kick",
    "ban",
    "abandon",
)

_DESTRUCTIVE_LABEL_TOKENS: tuple[str, ...] = (
    "sciogli",
    "elimina",
    "arrenditi",
    "demolisci",
    "congeda",
    "espelli",
    "bandisci",
    "abbandona",
    "disband",
    "delete",
    "resign",
    "surrender",
    "demolish",
    "dismiss",
    "kick",
    "ban",
    "abandon",
)

_PRIMARY_CONFIRM_IDS: frozenset[str] = frozenset({
    "popup:agree",
    "action:applybutton",
    "ec:action:apply",
    "ec:action:done",
    "start_screen:close",
    "monthly_trade:add",
    "col:action:confirm",
    "mp_host:action:ok_host",
    "mp_connect:action:ok_join",
    "mp_country_settings:action:ok",
    "mp_country_password:action:join",
    "tech_done:action:new_research",
    "election:action:elect",
})

_MENU_VIEWS: frozenset[str] = frozenset({"frontendgui", "pause_menu"})

_PREV_ENTITY_TOKENS: tuple[str, ...] = ("prev_planet", "previous_starbase", "prev_ship", "previous_")
_NEXT_ENTITY_TOKENS: tuple[str, ...] = ("next_planet", "next_starbase", "next_ship")


def _is_destructive(item: VirtualItem) -> bool:
    iid = (item.item_id or "").lower()
    lbl = (item.label or "").lower()
    if any(tok in iid for tok in _DESTRUCTIVE_ID_TOKENS):
        return True
    return any(tok in lbl for tok in _DESTRUCTIVE_LABEL_TOKENS)


def _is_close_button(item: VirtualItem) -> bool:
    iid = (item.item_id or "").lower()
    lbl = (item.label or "").strip().lower()
    if iid.endswith((":close", ":action:close", ":side:close", ":cancel")) or iid in ("popup:decline", "action:backbutton", "empire:close"):
        return True
    return lbl in ("chiudi", "close", "indietro", "back", "annulla", "cancel")


def _find_primary_confirm_index(view: VirtualView) -> int | None:
    """Return index of the affirmative primary confirm button for Ctrl+Enter, if any."""
    vid = view.view_id or ""
    if vid == "gotobox":
        for idx, it in enumerate(view.items):
            if it.item_id.startswith("gotobox:row:") and it.enabled:
                return idx
        return None
    if vid.startswith("atlas:system:"):
        for idx, it in enumerate(view.items):
            if it.item_id.startswith("atlas:action:center:") and it.enabled:
                return idx
        return None
    for idx, it in enumerate(view.items):
        if it.enabled and it.item_id in _PRIMARY_CONFIRM_IDS:
            return idx
    if vid == "frontendgui":
        for kw in ("continua", "continue", "nuova partita", "new game"):
            for idx, it in enumerate(view.items):
                if it.kind == VirtualItemKind.BUTTON and it.enabled and kw in it.label.lower():
                    return idx
    if vid == "game_setup":
        for kw in ("gioca", "play", "seleziona", "select", "avanti", "next"):
            for idx, it in enumerate(view.items):
                if it.kind == VirtualItemKind.BUTTON and it.enabled and it.label.strip().lower() in (kw,):
                    return idx
    if vid == "loadgame_view":
        for kw in ("carica", "load"):
            for idx, it in enumerate(view.items):
                if it.kind == VirtualItemKind.BUTTON and it.enabled and kw in it.label.lower() and "elimina" not in it.label.lower() and "delete" not in it.label.lower():
                    return idx
    if vid in ("savegame_view", "ship_designer_view", "ship_designer_creatures"):
        for idx, it in enumerate(view.items):
            low = it.label.strip().lower()
            if it.kind == VirtualItemKind.BUTTON and it.enabled and ("salva" in low or "save" in low) and "chiudi" not in low:
                return idx
    if vid == "rename_dialog":
        for idx, it in enumerate(view.items):
            low = it.label.strip().lower()
            if it.kind == VirtualItemKind.BUTTON and it.enabled and low in ("ok", "conferma", "confirm", "rinomina", "rename", "accetta", "accept"):
                return idx
    if vid in ("agreement_negotiation_view", "war_goals_view", "claims_view", "trade_view"):
        for kw in ("proponi", "propose", "conferma", "confirm", "accetta", "accept", "invia", "send"):
            for idx, it in enumerate(view.items):
                if it.kind == VirtualItemKind.BUTTON and it.enabled and kw in it.label.lower():
                    return idx
    return None


def _find_prev_next_indices(view: VirtualView) -> tuple[int | None, int | None]:
    prev_idx: int | None = None
    next_idx: int | None = None
    for idx, it in enumerate(view.items):
        if it.kind != VirtualItemKind.BUTTON or not it.enabled:
            continue
        iid = it.item_id.lower()
        lbl = it.label.strip().lower()
        if prev_idx is None and (any(t in iid for t in _PREV_ENTITY_TOKENS) or lbl in ("pianeta precedente", "base stellare precedente", "previous planet", "previous starbase")):
            prev_idx = idx
        elif next_idx is None and (any(t in iid for t in _NEXT_ENTITY_TOKENS) or lbl in ("pianeta successivo", "base stellare successiva", "next planet", "next starbase")):
            next_idx = idx
    return prev_idx, next_idx


def _default_hint_for_item(item: VirtualItem, *, is_tab_view: bool = False) -> str:
    """Return a concise bilingual fallback hint for cursor dwell readout."""
    if item.clipped:
        return tr(
            "Fuori dall'area visibile: premi Invio per far scorrere l'elenco.",
            "Off screen: press Enter to scroll the list.",
        )
    if not item.enabled:
        if item.kind in (VirtualItemKind.BUTTON, VirtualItemKind.CHECKBOX):
            return tr(
                "Controllo non disponibile. Premi NVDA D per leggere i requisiti.",
                "Control unavailable. Press NVDA D to read requirements.",
            )
        return ""
    if item.kind == VirtualItemKind.TAB:
        return tr(
            "Invio apre la scheda; Ctrl Tab passa alla successiva.",
            "Enter opens this tab; Ctrl Tab switches to the next.",
        )
    if item.kind == VirtualItemKind.SPIN_OPTION:
        return tr(
            "Frecce Sinistra e Destra regolano di 1 passo; Shift con frecce di 5 passi.",
            "Left and Right arrows adjust by 1 step; Shift with arrows by 5 steps.",
        )
    if item.kind == VirtualItemKind.SLIDER:
        return tr(
            "Frecce Sinistra e Destra regolano il cursore; Pagina Su e Giù di 5 passi.",
            "Left and Right arrows adjust the slider; Page Up and Down by 5 steps.",
        )
    if item.kind == VirtualItemKind.EDITBOX:
        return tr(
            "Invio attiva la modifica testo; Escape la chiude.",
            "Enter starts editing text; Escape exits editing.",
        )
    if item.kind == VirtualItemKind.CHECKBOX:
        return tr(
            "Invio o Spazio attiva o disattiva la casella; NVDA D legge i dettagli.",
            "Enter or Space toggles the checkbox; NVDA D reads details.",
        )
    if item.kind == VirtualItemKind.BUTTON and _is_destructive(item):
        return tr(
            "Attenzione: azione irreversibile o di rimozione.",
            "Warning: irreversible or removal action.",
        )
    if _is_close_button(item) and item.kind == VirtualItemKind.BUTTON:
        return tr("Chiude o annulla (anche Escape).", "Closes or cancels (also Escape).")
    if is_tab_view and item.item_id.endswith(":close"):
        return tr("Chiude la finestra (anche Escape).", "Closes this window (also Escape).")
    return ""


def _alt_slot_label(slot: int) -> str:
    return "Alt 0" if slot == 10 else f"Alt {slot}"


def _parse_alt_slot(shortcut: str) -> int | None:
    if not shortcut:
        return None
    for part in shortcut.split(","):
        p = part.strip().lower()
        if p.startswith("alt ") and not p.startswith("alt shift "):
            tail = p[4:].strip()
            if tail.isdigit():
                val = int(tail)
                if val == 0:
                    return 10
                if 1 <= val <= 9:
                    return val
    return None


def _is_dropdown_option(item: VirtualItem) -> bool:
    rp = (item.raw_path or "").lower()
    sec = (item.section or "").lower()
    return "/expanded" in rp or "menu a tendina" in sec or "dropdown option" in sec


def enrich_view_shortcuts_and_hints(view: VirtualView) -> VirtualView:
    """Idempotently attach direct keyboard shortcuts and concise delayed hints to a VirtualView."""
    if not view.items:
        return view

    confirm_idx = _find_primary_confirm_index(view)
    prev_idx, next_idx = _find_prev_next_indices(view)
    is_menu = view.view_id in _MENU_VIEWS
    has_tabs = any(it.kind == VirtualItemKind.TAB for it in view.items)
    skip_global_alt_digits = view.view_id == "maingui"

    used_alt_slots: set[int] = set()
    used_tab_slots: set[int] = set()
    has_search_shortcut = False

    shortcuts: list[str] = [it.shortcut for it in view.items]
    hints: list[str] = [it.hint for it in view.items]

    for idx, it in enumerate(view.items):
        slot = _parse_alt_slot(shortcuts[idx])
        if slot is not None:
            used_alt_slots.add(slot)
        low_sc = shortcuts[idx].lower()
        if low_sc.startswith("alt shift "):
            tail = low_sc[10:].split(",", 1)[0].strip()
            if tail.isdigit():
                used_tab_slots.add(int(tail))
        if "ctrl f" in low_sc:
            has_search_shortcut = True

    # 1. Assign Alt Shift 1..9 to TAB items.
    tab_slot = 1
    for idx, it in enumerate(view.items):
        if it.kind != VirtualItemKind.TAB or shortcuts[idx]:
            continue
        while tab_slot in used_tab_slots and tab_slot <= 9:
            tab_slot += 1
        if tab_slot <= 9:
            shortcuts[idx] = f"Alt Shift {tab_slot}"
            used_tab_slots.add(tab_slot)
            tab_slot += 1

    # 2. Primary confirm (Ctrl Invio / Ctrl Enter).
    confirm_label = tr("Ctrl Invio", "Ctrl Enter")
    if confirm_idx is not None and confirm_label.lower() not in shortcuts[confirm_idx].lower():
        shortcuts[confirm_idx] = (
            f"{shortcuts[confirm_idx]}, {confirm_label}" if shortcuts[confirm_idx] else confirm_label
        )

    # 3. Primary search/input editbox (Ctrl F).
    if not has_search_shortcut:
        for idx, it in enumerate(view.items):
            if it.kind == VirtualItemKind.EDITBOX and it.enabled:
                if "ctrl f" not in shortcuts[idx].lower():
                    shortcuts[idx] = f"{shortcuts[idx]}, Ctrl F" if shortcuts[idx] else "Ctrl F"
                break

    # 4. Prev/Next entity buttons (Alt Left / Alt Right).
    prev_lbl = tr("Alt Freccia Sinistra", "Alt Left Arrow")
    next_lbl = tr("Alt Freccia Destra", "Alt Right Arrow")
    if prev_idx is not None and prev_lbl.lower() not in shortcuts[prev_idx].lower():
        shortcuts[prev_idx] = f"{shortcuts[prev_idx]}, {prev_lbl}" if shortcuts[prev_idx] else prev_lbl
    if next_idx is not None and next_lbl.lower() not in shortcuts[next_idx].lower():
        shortcuts[next_idx] = f"{shortcuts[next_idx]}, {next_lbl}" if shortcuts[next_idx] else next_lbl

    # 5. Assign remaining Alt 1..9, Alt 0 slots (dropdown options first; skip destructive/close except menus).
    if not skip_global_alt_digits or any(it.item_id.startswith(("hud:alert:", "hud:msg:")) for it in view.items):
        candidate_indices: list[int] = []
        if skip_global_alt_digits:
            candidate_indices = [
                idx
                for idx, it in enumerate(view.items)
                if it.enabled and it.item_id.startswith(("hud:alert:", "hud:msg:"))
            ]
        else:
            dd_idxs = [idx for idx, it in enumerate(view.items) if it.enabled and _is_dropdown_option(it)]
            other_idxs = [
                idx
                for idx, it in enumerate(view.items)
                if it.enabled
                and it.kind in _INTERACTIVE_KINDS
                and it.kind != VirtualItemKind.TAB
                and not _is_dropdown_option(it)
                and not _is_destructive(it)
                and (is_menu or not (view.escape_closes and _is_close_button(it)))
            ]
            candidate_indices = dd_idxs + other_idxs

        next_slot = 1
        for idx in candidate_indices:
            if _parse_alt_slot(shortcuts[idx]) is not None:
                continue
            while next_slot in used_alt_slots and next_slot <= 10:
                next_slot += 1
            if next_slot > 10:
                break
            sc = _alt_slot_label(next_slot)
            shortcuts[idx] = f"{sc}, {shortcuts[idx]}" if shortcuts[idx] else sc
            used_alt_slots.add(next_slot)
            next_slot += 1

    # 6. Populate fallback delayed hints where missing.
    new_items: list[VirtualItem] = []
    changed = False
    for idx, it in enumerate(view.items):
        h = hints[idx] or _default_hint_for_item(it, is_tab_view=has_tabs)
        sc = shortcuts[idx]
        if sc != it.shortcut or h != it.hint:
            changed = True
            new_items.append(replace(it, shortcut=sc, hint=h))
        else:
            new_items.append(it)

    if not changed:
        return view
    return replace(view, items=tuple(new_items))


def format_item_delayed_hint(view: VirtualView, item: VirtualItem) -> str:
    """Format shortcut + contextual description spoken after the configured dwell delay."""
    parts: list[str] = []
    sc = (item.shortcut or "").strip()
    ht = (item.hint or "").strip()
    if sc:
        parts.append(tr(f"Tasto rapido: {sc}.", f"Shortcut: {sc}."))
    if ht and (not sc or sc.lower() not in ht.lower()):
        parts.append(ht if ht[-1] in ".!?" else ht + ".")
    elif ht:
        # Hint already mentions the shortcut verbatim; keep only hint to avoid repeating it.
        return ht if ht[-1] in ".!?" else ht + "."
    return " ".join(parts)


def cancel_pending_hint(ctrl: AccessibilityController) -> None:
    """Invalidate any queued delayed hint immediately."""
    ctrl._hint_token = int(getattr(ctrl, "_hint_token", 0) or 0) + 1
    speech = getattr(ctrl, "_speech", None)
    fn = getattr(speech, "cancel_delayed", None)
    if callable(fn):
        fn()


def schedule_current_item_hint(ctrl: AccessibilityController) -> None:
    """Schedule a non-interrupting delayed hint for the currently focused virtual item."""
    cancel_pending_hint(ctrl)
    if not getattr(ctrl, "_enabled", True):
        return
    settings = getattr(ctrl, "_settings", None)
    if settings is not None and not bool(getattr(settings, "announce_control_hints", True)):
        return
    if getattr(ctrl, "_last_console_open", False) or ctrl.is_editing_text():
        return
    view = ctrl._nav.current_view
    item = ctrl._nav.current_item()
    if view is None or item is None:
        return
    text = format_item_delayed_hint(view, item)
    if not text:
        return
    delay_ms = max(50, int(getattr(settings, "tooltip_wait_ms", 550) or 550)) if settings is not None else 550
    token = int(getattr(ctrl, "_hint_token", 0) or 0)
    expected_key = view.memory_key
    expected_item_id = item.item_id

    def _fire() -> None:
        if int(getattr(ctrl, "_hint_token", 0) or 0) != token:
            return
        if not getattr(ctrl, "_enabled", True):
            return
        if getattr(ctrl, "_last_console_open", False) or ctrl.is_editing_text():
            return
        cur_settings = getattr(ctrl, "_settings", None)
        if cur_settings is not None and not bool(getattr(cur_settings, "announce_control_hints", True)):
            return
        cur_view = ctrl._nav.current_view
        cur_item = ctrl._nav.current_item()
        if cur_view is None or cur_item is None:
            return
        if cur_view.memory_key != expected_key or cur_item.item_id != expected_item_id:
            return
        speech = getattr(ctrl, "_speech", None)
        say_fn = getattr(speech, "say_delayed_hint", None)
        if callable(say_fn):
            say_fn(text)

    speech = getattr(ctrl, "_speech", None)
    sched_fn = getattr(speech, "schedule_delayed", None)
    if callable(sched_fn):
        sched_fn(delay_ms, _fire)


def activate_direct_slot(ctrl: AccessibilityController, slot: int) -> None:
    """Jump to and activate (or focus for sliders/spinners) the item bound to Alt+1..9/0."""
    cancel_pending_hint(ctrl)
    norm_slot = 10 if int(slot) == 0 else int(slot)
    key_lbl = "0" if norm_slot == 10 else str(norm_slot)
    view = ctrl._nav.current_view
    if view is None or not view.items:
        ctrl._announce_unavailable()
        return
    target_idx = next(
        (idx for idx, it in enumerate(view.items) if _parse_alt_slot(it.shortcut) == norm_slot),
        None,
    )
    if target_idx is None:
        ctrl._speech.beep(260.0, 40, volume=24)
        ctrl._speech.say(
            tr(
                f"Nessun controllo associato ad Alt {key_lbl} in questa finestra.",
                f"No control assigned to Alt {key_lbl} in this window.",
            ),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    item = ctrl._nav.jump_to_index(target_idx)
    if item is None:
        return
    ctrl._telemetry.record_command("direct_slot", view_id=view.view_id, item_id=item.item_id, detail=f"slot={key_lbl}")
    if item.kind in (VirtualItemKind.SPIN_OPTION, VirtualItemKind.SLIDER):
        ctrl._announce_current_item(SpeechPriority.USER_ACTION)
        return
    if not item.enabled:
        ctrl._speech.beep(260.0, 40, volume=26)
        ctrl._speech.say(tr(f"{item.label}, disabilitato.", f"{item.label}, disabled."), priority=SpeechPriority.USER_ACTION, interrupt=True)
        return
    ctrl.activate_current()


def switch_window_tab(
    ctrl: AccessibilityController,
    *,
    delta: int | None = None,
    tab_number: int | None = None,
) -> None:
    """Switch directly between VirtualItemKind.TAB controls in the active window."""
    cancel_pending_hint(ctrl)
    view = ctrl._nav.current_view
    if view is None or not view.items:
        ctrl._announce_unavailable()
        return
    tabs = [(idx, it) for idx, it in enumerate(view.items) if it.kind == VirtualItemKind.TAB]
    if not tabs:
        ctrl._speech.beep(260.0, 40, volume=24)
        ctrl._speech.say(
            tr("Nessuna scheda disponibile in questa finestra.", "No tabs available in this window."),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    if tab_number is not None:
        pos = int(tab_number) - 1
        if pos < 0 or pos >= len(tabs):
            ctrl._speech.beep(260.0, 40, volume=24)
            ctrl._speech.say(
                tr(
                    f"Scheda {tab_number} non presente. Disponibili: {len(tabs)}.",
                    f"Tab {tab_number} not available. Available: {len(tabs)}.",
                ),
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
            return
    else:
        active_pos = 0
        for p, (_i, t_item) in enumerate(tabs):
            if t_item.checked is True or (t_item.value or "").strip().lower() in ("attiva", "active"):
                active_pos = p
                break
        step = 1 if (delta is None or delta >= 0) else -1
        pos = (active_pos + step) % len(tabs)

    target_idx, target_tab = tabs[pos]
    ctrl._nav.jump_to_index(target_idx)
    if target_tab.checked is True or (target_tab.value or "").strip().lower() in ("attiva", "active"):
        ctrl._speech.say(
            tr(f"Scheda {target_tab.label} già attiva.", f"Tab {target_tab.label} already active."),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    if not target_tab.enabled:
        ctrl._speech.beep(260.0, 40, volume=26)
        ctrl._speech.say(
            tr(f"Scheda {target_tab.label} disabilitata.", f"Tab {target_tab.label} disabled."),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    ctrl._telemetry.record_command("switch_tab", view_id=view.view_id, item_id=target_tab.item_id, detail=f"pos={pos + 1}")
    ctrl.activate_current()


def activate_primary_confirm(ctrl: AccessibilityController) -> None:
    """Activate the active view's primary affirmative action (Ctrl+Enter)."""
    cancel_pending_hint(ctrl)
    view = ctrl._nav.current_view
    if view is None or not view.items:
        ctrl._announce_unavailable()
        return
    if view.view_id == "atlas:overview":
        cur = ctrl._nav.current_item()
        if cur is not None and cur.item_id.startswith("atlas:sys:") and cur.enabled:
            ctrl._activate_atlas_item(cur.item_id)
            v_sys = ctrl._nav.current_view
            if v_sys is not None:
                c_idx = _find_primary_confirm_index(v_sys)
                if c_idx is not None:
                    ctrl._nav.jump_to_index(c_idx)
                    ctrl.activate_current()
                    return
            return
    confirm_idx = _find_primary_confirm_index(view)
    if confirm_idx is None:
        ctrl._speech.beep(260.0, 40, volume=24)
        ctrl._speech.say(
            tr("Nessuna azione di conferma primaria in questa finestra.", "No primary confirm action in this window."),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    ctrl._nav.jump_to_index(confirm_idx)
    item = ctrl._nav.current_item()
    if item is None:
        return
    ctrl._telemetry.record_command("primary_confirm", view_id=view.view_id, item_id=item.item_id)
    ctrl.activate_current()


def trigger_in_window_search(
    ctrl: AccessibilityController,
    open_quick_nav_cb: Callable[[], None] | None = None,
) -> None:
    """Focus the first search/text editbox or open the searchable Quick Navigator (Ctrl+F)."""
    cancel_pending_hint(ctrl)
    view = ctrl._nav.current_view
    if view is None or not view.items:
        ctrl._announce_unavailable()
        return
    edit_idx = next(
        (
            idx
            for idx, it in enumerate(view.items)
            if it.kind == VirtualItemKind.EDITBOX
            and it.enabled
            and any(tok in (it.item_id or "").lower() or tok in (it.label or "").lower() for tok in ("filter", "search", "cerca"))
        ),
        None,
    )
    if edit_idx is None:
        edit_idx = next(
            (idx for idx, it in enumerate(view.items) if it.kind == VirtualItemKind.EDITBOX and it.enabled),
            None,
        )
    if edit_idx is not None:
        ctrl._nav.jump_to_index(edit_idx)
        ctrl._telemetry.record_command("focus_search_edit", view_id=view.view_id)
        ctrl.activate_current()
        return
    if callable(open_quick_nav_cb):
        ctrl._telemetry.record_command("open_quick_nav_ctrl_f", view_id=view.view_id)
        open_quick_nav_cb()
        return
    ctrl._speech.say(
        tr("Ricerca rapida non disponibile in questa finestra.", "Quick search unavailable in this window."),
        priority=SpeechPriority.USER_ACTION,
        interrupt=True,
    )


def cycle_sibling_entity(ctrl: AccessibilityController, direction: int) -> None:
    """Jump to previous (-1) or next (+1) sibling entity (planet/starbase) in the active view."""
    cancel_pending_hint(ctrl)
    view = ctrl._nav.current_view
    if view is None or not view.items:
        ctrl._announce_unavailable()
        return
    prev_idx, next_idx = _find_prev_next_indices(view)
    target_idx = prev_idx if direction < 0 else next_idx
    if target_idx is None:
        ctrl._speech.beep(260.0, 40, volume=24)
        ctrl._speech.say(
            tr("Navigazione tra elementi omologhi non disponibile in questa finestra.", "Sibling navigation unavailable in this window."),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        return
    ctrl._nav.jump_to_index(target_idx)
    item = ctrl._nav.current_item()
    if item is None:
        return
    ctrl._telemetry.record_command("cycle_sibling", view_id=view.view_id, item_id=item.item_id, detail=f"dir={direction}")
    ctrl.activate_current()


__all__ = [
    "activate_direct_slot",
    "activate_primary_confirm",
    "cancel_pending_hint",
    "cycle_sibling_entity",
    "enrich_view_shortcuts_and_hints",
    "format_item_delayed_hint",
    "schedule_current_item_hint",
    "switch_window_tab",
    "trigger_in_window_search",
]
