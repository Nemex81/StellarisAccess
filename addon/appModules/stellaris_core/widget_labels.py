"""AST-pure widget label resolver and decorative filter for pdx_oldgui controls."""

from __future__ import annotations

import re

from .models import RawWidgetNode, WidgetKind

_INLINE_TOKEN_RE = re.compile(r"(?:£[A-Za-z0-9_]+£|\|\d+\s+)")
_GENERIC_WIDGET_NAME_RE = re.compile(r"^(?:btn|button|txt|text|chk|checkbox|edit|editbox|icon|item|entry|row|slot|bg)(?:_\d+|_icon)?$", re.I)
_GENERIC_SPRITE_RE = re.compile(
    r"^gfx_(?:(?:standard_)?button(?:_\d+|_small|_med|_large)?|(?:bg|invisible|tile|frame|border|box|black|white|blank|transparent)(?:_.*|\d*)?)$",
    re.I,
)

_DECORATIVE_NAME_TOKENS: tuple[str, ...] = (
    "background",
    "hex_bg",
    "portrait_",
    "stellarisita_",
    "discord",
    "overlay",
    "border",
    "shadow",
    "glow",
    "divider",
    "header_line",
)

_WIDGET_NAME_LABELS_IT: dict[str, str] = {
    "close": "Chiudi",
    "close_button": "Chiudi",
    "back": "Indietro",
    "back_button": "Indietro",
    "cancel": "Annulla",
    "cancel_button": "Annulla",
    "ok": "OK",
    "confirm": "Conferma",
    "apply": "Applica",
    "save": "Salva",
    "save_button": "Salva",
    "load": "Carica",
    "load_button": "Carica",
    "delete": "Elimina",
    "remove": "Rimuovi",
    "add": "Aggiungi",
    "rename": "Rinomina",
    "upgrade": "Potenzia",
    "repair": "Ripara",
    "disband": "Sciogli",
    "merge": "Unisci",
    "split": "Dividi",
    "reinforce": "Rinforza",
    "home": "Base Natale",
    "go_to": "Vai a",
    "goto": "Vai a",
    "zoom": "Centra",
    "follow": "Segui",
    "patrol": "Pattuglia",
    "bombard": "Bombarda",
    "return": "Rientra",
    "stop": "Ferma",
    "clear": "Svuota",
    "reset": "Ripristina",
    "sort": "Ordina",
    "filter": "Filtra",
    "prev": "Precedente",
    "next": "Successivo",
    "increase": "Aumenta",
    "decrease": "Riduci",
    "expand": "Espandi",
    "collapse": "Comprimi",
    "auto_explore": "Esplorazione Automatica",
    "auto_construct": "Costruzione Automatica",
    "auto_generate": "Genera Automaticamente",
    "auto_upgrade": "Aggiornamento Automatico",
    "build": "Costruisci",
    "demolish": "Demolisci",
    "replace": "Sostituisci",
    "enable": "Attiva",
    "disable": "Disattiva",
    "toggle": "Alterna",
    "policy": "Politica",
    "edict": "Editto",
    "decision": "Decisione",
    "focus": "Focus Imperiale",
    "discoveries": "Scoperte",
    "new_design": "Nuovo Progetto",
    "save_design": "Salva Progetto",
    "delete_design": "Elimina Progetto",
    "clear_design": "Svuota Progetto",
    "save_name": "Nome Salvataggio",
    "filename": "Nome File",
    "name": "Nome",
    "search": "Cerca",
    "search_box": "Ricerca",
    "cloud": "Salvataggio Cloud",
    "ironman": "Modalita' Ironman",
    "overwrite": "Sovrascrivi",
    "edit": "Modifica",
    "select": "Seleziona",
}


def _clean_text(raw: str) -> str:
    return re.sub(r"\s+", " ", _INLINE_TOKEN_RE.sub("", raw or "")).strip()


def is_decorative_widget(widget: RawWidgetNode) -> bool:
    """Return True when a widget is purely decorative (background, frame, portrait, mod logo)."""
    if widget.kind in (WidgetKind.EDITBOX, WidgetKind.CHECKBOX, WidgetKind.SPINNER, WidgetKind.SCROLLBAR):
        return False
    name_low = widget.name.strip().lower()
    if name_low in ("bg", "frame", "lines", "line"):
        return True
    hay = f"{name_low} {widget.container_path.lower()}"
    if any(tok in hay for tok in _DECORATIVE_NAME_TOKENS):
        return True
    if widget.kind == WidgetKind.BUTTON and not widget.text.strip():
        if name_low in ("backdrop", "blocker", "input_blocker"):
            return True
    return False


def _translate_widget_name(name: str) -> str:
    raw = name.strip().lower()
    if not raw:
        return ""
    if raw in _WIDGET_NAME_LABELS_IT:
        return _WIDGET_NAME_LABELS_IT[raw]
    for suffix in ("_button", "_btn", "_editbox", "_box", "_icon"):
        if raw.endswith(suffix):
            stem = raw[: -len(suffix)]
            if stem in _WIDGET_NAME_LABELS_IT:
                return _WIDGET_NAME_LABELS_IT[stem]
    return ""


def _humanize_sprite(sprite_name: str) -> str:
    raw = sprite_name.strip()
    if not raw or _GENERIC_SPRITE_RE.match(raw):
        return ""
    stem = raw[4:] if raw.lower().startswith("gfx_") else raw
    for prefix in ("button_", "icon_", "btn_", "topbar_", "outliner_"):
        if stem.lower().startswith(prefix):
            stem = stem[len(prefix) :]
    stem = stem.replace("_", " ").strip()
    if not stem or stem.isdigit():
        return ""
    return stem.capitalize()


def _fallback_noun(kind: WidgetKind) -> str:
    if kind == WidgetKind.BUTTON:
        return "Pulsante"
    if kind == WidgetKind.CHECKBOX:
        return "Casella"
    if kind == WidgetKind.EDITBOX:
        return "Campo di testo"
    if kind == WidgetKind.SPINNER:
        return "Selettore"
    if kind == WidgetKind.SCROLLBAR:
        return "Cursore"
    return "Controllo"


def resolve_widget_label(
    widget: RawWidgetNode,
    *,
    fallback_index: int = 1,
    sibling_text: str = "",
    sprite_label: str = "",
) -> str:
    """Resolve the clearest Italian label for any widget without ever dropping it."""
    if widget.kind != WidgetKind.EDITBOX:
        txt = _clean_text(widget.text)
        if txt:
            return txt
    sib = _clean_text(sibling_text)
    if sib:
        return sib
    translated = _translate_widget_name(widget.name)
    if translated:
        return translated
    sp_lbl = _clean_text(sprite_label)
    if sp_lbl:
        return sp_lbl
    sp_human = _humanize_sprite(widget.sprite_name)
    if sp_human:
        return sp_human
    raw_name = widget.name.strip()
    if raw_name and not _GENERIC_WIDGET_NAME_RE.match(raw_name):
        return raw_name.replace("_", " ").strip().capitalize()
    return f"{_fallback_noun(widget.kind)} {fallback_index}"
