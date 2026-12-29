"""Categorized general and context-aware help catalog for StellarisAccess."""

from __future__ import annotations

from dataclasses import dataclass

from .i18n import is_english, tr
from .locales.help_en import CONTEXT_HINTS_EN, GLOBAL_CATEGORIES_EN, GLOBAL_HELP_SUMMARY_EN
from .locales.help_it import CONTEXT_HINTS_IT, GLOBAL_CATEGORIES_IT, GLOBAL_HELP_SUMMARY_IT
from .views.models import VirtualItem, VirtualItemKind, VirtualView


@dataclass(frozen=True)
class HelpEntry:
    """Single keyboard shortcut entry formatted linearly for NVDA."""

    keys: str
    description: str


@dataclass(frozen=True)
class HelpCategory:
    """Logical group of shortcuts."""

    key: str
    title: str
    entries: tuple[HelpEntry, ...]


# Backwards-compatible aliases kept for tests/tools importing the Italian tables directly.
_GLOBAL_CATEGORIES = GLOBAL_CATEGORIES_IT
_CONTEXT_HINTS = CONTEXT_HINTS_IT


def _active_global_categories() -> tuple[tuple[str, str, tuple[tuple[str, str], ...]], ...]:
    return GLOBAL_CATEGORIES_EN if is_english() else GLOBAL_CATEGORIES_IT


def _active_context_hints() -> dict[str, tuple[str, tuple[tuple[str, str], ...]]]:
    return CONTEXT_HINTS_EN if is_english() else CONTEXT_HINTS_IT


def build_global_help_categories() -> tuple[HelpCategory, ...]:
    """Return all general help categories in the active add-on language."""
    return tuple(
        HelpCategory(
            key=cat_key,
            title=cat_title,
            entries=tuple(HelpEntry(keys=k, description=d) for k, d in raw_entries),
        )
        for cat_key, cat_title, raw_entries in _active_global_categories()
    )


def build_global_help_categories_view() -> VirtualView:
    """Build level-1 General Help view listing categories with command counts."""
    categories = build_global_help_categories()
    total_cmds = sum(len(cat.entries) for cat in categories)
    sec_cats = tr("Categorie", "Categories")
    items: list[VirtualItem] = []
    for cat in categories:
        count = len(cat.entries)
        count_txt = tr(
            f"{count} comando" if count == 1 else f"{count} comandi",
            f"{count} command" if count == 1 else f"{count} commands",
        )
        items.append(
            VirtualItem(
                item_id=f"help:cat:{cat.key}",
                label=cat.title,
                value=count_txt,
                kind=VirtualItemKind.BUTTON,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_cats,
                target_point=None,
                announce_value=True,
                hint=tr(
                    "Freccia Destra o Invio apre questa categoria.",
                    "Right Arrow or Enter opens this category.",
                ),
            )
        )
    return VirtualView(
        view_id="help:global",
        title=tr("Aiuto Generale StellarisAccess", "StellarisAccess General Help"),
        subtitle=tr(
            f"{len(categories)} categorie, {total_cmds} comandi. Su e Giù sceglie categoria, Destra o Invio apre, Escape o Backspace chiude",
            f"{len(categories)} categories, {total_cmds} commands. Up and Down chooses category, Right or Enter opens, Escape or Backspace closes",
        ),
        sections=(sec_cats,),
        items=tuple(items),
        escape_closes=True,
        focus_key="help:global:categories",
    )


def build_global_help_category_view(category_key: str) -> VirtualView | None:
    """Build level-2 General Help view for a single category, or None if unknown."""
    target_key = (category_key or "").strip()
    if not target_key:
        return None
    cat = next((c for c in build_global_help_categories() if c.key == target_key), None)
    if cat is None:
        return None
    count = len(cat.entries)
    count_txt = tr(
        f"{count} comando" if count == 1 else f"{count} comandi",
        f"{count} command" if count == 1 else f"{count} commands",
    )
    items = tuple(
        VirtualItem(
            item_id=f"help:global:{cat.key}:{idx}",
            label=entry.keys,
            value=entry.description,
            kind=VirtualItemKind.TEXT,
            enabled=True,
            checked=None,
            focused=False,
            section=cat.title,
            target_point=None,
            hint=tr(
                "Sinistra, Backspace o Escape torna alle categorie.",
                "Left, Backspace, or Escape returns to categories.",
            ),
        )
        for idx, entry in enumerate(cat.entries)
    )
    return VirtualView(
        view_id="help:global",
        title=tr(f"Aiuto Generale: {cat.title}", f"General Help: {cat.title}"),
        subtitle=tr(
            f"{count_txt}. Su e Giù scorre, Sinistra, Backspace o Escape torna alle categorie",
            f"{count_txt}. Up and Down browses, Left, Backspace, or Escape returns to categories",
        ),
        sections=(cat.title,),
        items=items,
        escape_closes=True,
        focus_key=f"help:global:cat:{cat.key}",
    )


def build_global_help_view() -> VirtualView:
    """Build a navigable virtual view for General Help (NVDA+H / Alt+H)."""
    categories = build_global_help_categories()
    items: list[VirtualItem] = []
    sections: list[str] = []
    for cat in categories:
        sections.append(cat.title)
        for idx, entry in enumerate(cat.entries):
            items.append(
                VirtualItem(
                    item_id=f"help:global:{cat.key}:{idx}",
                    label=entry.keys,
                    value=entry.description,
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=cat.title,
                    target_point=None,
                )
            )
    return VirtualView(
        view_id="help:global",
        title=tr("Aiuto Generale StellarisAccess", "StellarisAccess General Help"),
        subtitle=tr(
            f"{len(categories)} categorie, {len(items)} comandi, Escape chiude",
            f"{len(categories)} categories, {len(items)} commands, Escape closes",
        ),
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def build_context_help_view(active_view: VirtualView | None) -> VirtualView:
    """Build a navigable contextual help view tailored to the current screen."""
    vid = active_view.view_id if active_view is not None else ""
    lookup_vid = "atlas:system" if vid.startswith("atlas:system:") else vid
    hints = _active_context_hints()
    if lookup_vid in hints:
        ctx_name, base_entries = hints[lookup_vid]
    else:
        ctx_name = (
            active_view.title
            if active_view is not None and active_view.title
            else tr("Generico", "Generic")
        )
        base_entries = (
            (tr("Su e Giù", "Up and Down"), tr("Scorri le voci disponibili nella schermata corrente.", "Browses available items on the current screen.")),
            (tr("Tab e Shift Tab", "Tab and Shift Tab"), tr("Cambia sezione se presente.", "Switches section if available.")),
            (tr("Invio", "Enter"), tr("Attiva il controllo selezionato.", "Activates the selected control.")),
            ("Escape", tr("Chiude la finestra secondaria se supportato.", "Closes the secondary window if supported.")),
        )

    sec_screen = tr("Comandi di questa schermata", "Commands for this screen")
    sec_detected = tr("Controlli rilevati", "Detected controls")
    sec_help = tr("Aiuto", "Help")

    items: list[VirtualItem] = []
    for idx, (keys, desc) in enumerate(base_entries):
        items.append(
            VirtualItem(
                item_id=f"help:ctx:{vid or 'generic'}:{idx}",
                label=keys,
                value=desc,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_screen,
                target_point=None,
            )
        )

    if active_view is not None:
        kinds = {i.kind for i in active_view.items}
        dynamic_notes: list[tuple[str, str]] = []
        if VirtualItemKind.SLIDER in kinds:
            dynamic_notes.append(
                (
                    tr("Cursori presenti", "Sliders present"),
                    tr(
                        "Usa Sinistra e Destra o Numpad 4 e 6 per passo singolo; Pagina Su e Pagina Giù, Shift con frecce, Numpad 1 e 3 oppure Control Alt Numpad 4 e 6 per 5 passi.",
                        "Use Left and Right or Numpad 4 and 6 for a single step; Page Up and Page Down, Shift with arrows, Numpad 1 and 3, or Control Alt Numpad 4 and 6 for 5 steps.",
                    ),
                )
            )
        if VirtualItemKind.SPIN_OPTION in kinds:
            dynamic_notes.append(
                (
                    tr("Selettori presenti", "Selectors present"),
                    tr(
                        "Usa Sinistra e Destra o Numpad 4 e 6 per cambiare il valore.",
                        "Use Left and Right or Numpad 4 and 6 to change the value.",
                    ),
                )
            )
        if VirtualItemKind.CHECKBOX in kinds:
            dynamic_notes.append(
                (
                    tr("Caselle presenti", "Checkboxes present"),
                    tr(
                        "Premi Invio o Spazio per attivare o disattivare la casella.",
                        "Press Enter or Space to toggle the checkbox.",
                    ),
                )
            )
        if VirtualItemKind.EDITBOX in kinds:
            dynamic_notes.append(
                (
                    tr("Campi di testo presenti", "Text fields present"),
                    tr(
                        "Premi Invio per modificare il testo; quando sei in modifica i tasti arrivano direttamente al gioco.",
                        "Press Enter to edit text; while editing, keys go directly to the game.",
                    ),
                )
            )
        for idx, (keys, desc) in enumerate(dynamic_notes):
            items.append(
                VirtualItem(
                    item_id=f"help:ctx:dyn:{idx}",
                    label=keys,
                    value=desc,
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec_detected,
                    target_point=None,
                )
            )

    if active_view is not None:
        sec_direct = tr("Scorciatoie Dirette Controlli", "Direct Control Shortcuts")
        direct_entries: list[tuple[str, str]] = []
        if any(i.kind == VirtualItemKind.TAB for i in active_view.items):
            direct_entries.append((
                tr("Ctrl Tab, Ctrl Shift Tab, Alt Shift 1..9 o Control Alt Numpad 9 e 3", "Ctrl Tab, Ctrl Shift Tab, Alt Shift 1..9, or Control Alt Numpad 9 and 3"),
                tr("Passa direttamente tra le schede della finestra attiva.", "Switches directly between tabs in the active window."),
            ))
        if not any("ctrl f" in (getattr(i, "shortcut", "") or "").lower() for i in active_view.items):
            direct_entries.append((
                "Ctrl F",
                tr("Porta il fuoco al campo di ricerca o apre il Navigatore Rapido.", "Focuses the search field or opens Quick Navigator."),
            ))
        for it in active_view.items:
            sc = (getattr(it, "shortcut", "") or "").strip()
            if not sc:
                continue
            desc = (it.label or "").strip()
            ht = (getattr(it, "hint", "") or "").strip()
            if ht:
                desc = f"{desc} — {ht}" if desc else ht
            direct_entries.append((sc, desc))
            if len(direct_entries) >= 20:
                break
        for idx, (keys, desc) in enumerate(direct_entries):
            items.append(
                VirtualItem(
                    item_id=f"help:ctx:direct:{idx}",
                    label=keys,
                    value=desc,
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec_direct,
                    target_point=None,
                )
            )

    items.append(
        VirtualItem(
            item_id="help:ctx:numpad",
            label=tr("Tastierino Numerico (Bloc Num Acceso)", "Numeric Keypad (NumLock On)"),
            value=tr(
                "Control Alt Numpad: 7 e 1 inizio o fine, 8 e 2 scorri, 9 e 3 schede, 5 dove sono, 0 indietro, Invio clic destro, / aiuto contestuale, * Navigatore Rapido, - e + cronologia annunci; NVDA Numpad 0 parcheggia cursore.",
                "Control Alt Numpad: 7 and 1 first or last, 8 and 2 scroll, 9 and 3 tabs, 5 where am I, 0 back, Enter right-click, / context help, * Quick Navigator, - and + announcement history; NVDA Numpad 0 parks cursor.",
            ),
            kind=VirtualItemKind.TEXT,
            enabled=True,
            checked=None,
            focused=False,
            section=sec_help,
            target_point=None,
        )
    )

    items.append(
        VirtualItem(
            item_id="help:ctx:close",
            label=tr("NVDA H, Alt H, Alt Shift H o Control Alt Numpad diviso", "NVDA H, Alt H, Alt Shift H, or Control Alt Numpad Slash"),
            value=tr(
                "NVDA H o Alt H apre l'Aiuto Generale completo; Escape, Alt Shift H o Control Alt Numpad diviso chiude questo aiuto.",
                "NVDA H or Alt H opens full General Help; Escape, Alt Shift H, or Control Alt Numpad Slash closes this help.",
            ),
            kind=VirtualItemKind.TEXT,
            enabled=True,
            checked=None,
            focused=False,
            section=sec_help,
            target_point=None,
        )
    )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)

    return VirtualView(
        view_id="help:context",
        title=tr(f"Aiuto Contestuale: {ctx_name}", f"Context Help: {ctx_name}"),
        subtitle=tr(
            "Escape chiude e torna alla voce precedente",
            "Escape closes and returns to the previous item",
        ),
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def get_context_short_hints(view_id: str, max_entries: int = 3) -> str:
    """Return concise key-label hints for a mapped view, or empty string if unmapped."""
    vid = (view_id or "").strip()
    if not vid or max_entries <= 0:
        return ""
    lookup_vid = "atlas:system" if vid.startswith("atlas:system:") else vid
    entry = _active_context_hints().get(lookup_vid)
    if entry is None:
        return ""
    _ctx_name, base_entries = entry
    keys = [k.strip() for k, _desc in base_entries if k and k.strip()][:max_entries]
    if not keys:
        return ""
    return tr("Tasti rapidi: ", "Shortcuts: ") + "; ".join(keys) + "."


def format_global_help_text() -> str:
    """Return concise single-paragraph summary of main commands in active language."""
    return GLOBAL_HELP_SUMMARY_EN if is_english() else GLOBAL_HELP_SUMMARY_IT


def format_context_help_text(active_view: VirtualView | None) -> str:
    """Return concise contextual help summary for speech in active language."""
    view = build_context_help_view(active_view)
    parts = [f"{i.label}: {i.value}" for i in view.items[:4] if i.value]
    return f"{view.title}. " + " ".join(parts)
