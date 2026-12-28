"""Virtualized view builder for Stellaris Custom Empire Creation (customize_species / editors)."""

from __future__ import annotations

import re

from ..i18n import is_english, tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .models import VirtualItem, VirtualItemKind, VirtualView

_INLINE_TOKEN_RE = re.compile(r"(?:£[A-Za-z0-9_]+£|\|\d+\s+)")

_CREATION_WINDOW_MARKERS: tuple[str, ...] = (
    "customize_species",
    "gamesetup_customization",
    "empire_creation",
    "species_editor",
)

_CREATION_WIDGET_NAMES: frozenset[str] = frozenset({
    "species_portrait",
    "species_traits",
    "species_name_list",
    "species_name",
    "species_plural",
    "species_adjective",
    "planet_class",
    "empire_origin",
    "empire_ethics_and_government",
    "empire_name",
    "empire_adjective",
    "empire_flag",
    "empire_advisor",
    "ship_gfx_culture",
    "planet_city_gfx_culture",
    "species_ruler",
    "ruler_traits",
    "secondary_species_portrait",
    "secondary_species_name_list",
    "secondary_species_name",
    "secondary_species_traits",
    "species_preview_done_button",
    "randomize_species_name",
    "randomize_empire_name",
    "apply_and_close",
    "ruler_title",
    "heir_title",
    "ruler_title_female_editbox",
    "heir_title_female_editbox",
    "leader_bio_edit_box",
})

_CREATION_LABEL_MARKERS: tuple[str, ...] = (
    "aspetto",
    "tratti",
    "origine",
    "governo ed etiche",
    "pianeta natale",
    "governante",
    "bandiera",
    "consigliere",
    "applica e chiudi",
    "apply and close",
    "salva",
    "save",
)

_CATEGORY_LABELS_IT: dict[str, str] = {
    "species_portrait": "Aspetto Specie",
    "species_name": "Nome Specie",
    "species_name_list": "Lista Nomi Specie",
    "species_traits": "Tratti Specie",
    "planet_class": "Pianeta Natale",
    "planet_city_gfx_culture": "Aspetto Città",
    "empire_origin": "Origine",
    "empire_ethics_and_government": "Governo ed Etiche",
    "empire_name": "Nome Impero",
    "empire_flag": "Bandiera",
    "empire_advisor": "Voce Consigliere",
    "ship_gfx_culture": "Aspetto Navi",
    "species_ruler": "Governante",
    "ruler_traits": "Tratti Governante",
    "secondary_species_portrait": "Specie Secondaria: Aspetto",
    "secondary_species_name_list": "Specie Secondaria: Lista Nomi",
    "secondary_species_name": "Specie Secondaria: Nome",
    "secondary_species_traits": "Specie Secondaria: Tratti",
}

_CATEGORY_LABELS_EN: dict[str, str] = {
    "species_portrait": "Species Appearance",
    "species_name": "Species Name",
    "species_name_list": "Species Name List",
    "species_traits": "Species Traits",
    "planet_class": "Homeworld",
    "planet_city_gfx_culture": "City Appearance",
    "empire_origin": "Origin",
    "empire_ethics_and_government": "Government and Ethics",
    "empire_name": "Empire Name",
    "empire_flag": "Flag",
    "empire_advisor": "Advisor Voice",
    "ship_gfx_culture": "Ship Appearance",
    "species_ruler": "Ruler",
    "ruler_traits": "Ruler Traits",
    "secondary_species_portrait": "Secondary Species: Appearance",
    "secondary_species_name_list": "Secondary Species: Name List",
    "secondary_species_name": "Secondary Species: Name",
    "secondary_species_traits": "Secondary Species: Traits",
}

_EDITBOX_LABELS_IT: dict[str, str] = {
    "species_name": "Nome Specie",
    "species_plural": "Plurale Specie",
    "species_adjective": "Aggettivo Specie",
    "bio": "Biografia Specie",
    "empire_name": "Nome Impero",
    "empire_adjective": "Aggettivo Impero",
    "prefix": "Prefisso Navi",
    "ruler_title": "Titolo Governante",
    "heir_title": "Titolo Erede",
    "ruler_title_female_editbox": "Titolo Governante (Femminile)",
    "heir_title_female_editbox": "Titolo Erede (Femminile)",
    "leader_bio_edit_box": "Biografia Governante",
    "homeworld_name": "Nome Pianeta Natale",
    "home_planet_name": "Nome Pianeta Natale",
    "star_name": "Nome Sistema Natale",
    "system_name": "Nome Sistema Natale",
    "ruler_name": "Nome Governante",
    "heir_name": "Nome Erede",
    "ship_prefix": "Prefisso Navi",
    "name": "Nome",
    "field": "Valore",
}

_EDITBOX_LABELS_EN: dict[str, str] = {
    "species_name": "Species Name",
    "species_plural": "Species Plural",
    "species_adjective": "Species Adjective",
    "bio": "Species Biography",
    "empire_name": "Empire Name",
    "empire_adjective": "Empire Adjective",
    "prefix": "Ship Prefix",
    "ruler_title": "Ruler Title",
    "heir_title": "Heir Title",
    "ruler_title_female_editbox": "Ruler Title (Female)",
    "heir_title_female_editbox": "Heir Title (Female)",
    "leader_bio_edit_box": "Ruler Biography",
    "homeworld_name": "Homeworld Name",
    "home_planet_name": "Homeworld Name",
    "star_name": "Home Star Name",
    "system_name": "Home System Name",
    "ruler_name": "Ruler Name",
    "heir_name": "Heir Name",
    "ship_prefix": "Ship Prefix",
    "name": "Name",
    "field": "Value",
}

_IGNORED_TEXTS: frozenset[str] = frozenset({
    "unknown",
    "posseduto",
    "non posseduto",
    "owned",
    "unowned",
    "dlc consigliato",
    "recommended dlc",
})

_EDITOR_BUTTON_NAMES: frozenset[str] = frozenset({
    "apply_and_close",
    "randomize_species_name",
    "randomize_empire_name",
    "generate_adjective",
    "species_name_editbox_bg",
    "species_name_plural_editbox_bg",
    "species_name_adjective_editbox_bg",
    "empire_name_editbox_bg",
    "empire_name_plural_editbox_bg",
})


def _clean_text(raw: str) -> str:
    return re.sub(r"\s+", " ", _INLINE_TOKEN_RE.sub("", raw)).strip()


def _sort_pos(w: RawWidgetNode) -> tuple[int, int]:
    if w.rect is not None and w.rect.client_center is not None:
        return (w.rect.client_center.y, w.rect.client_center.x)
    return (9999, 9999)


def is_empire_creation_window(win: WindowSnapshot) -> bool:
    """Return True when win represents Custom Empire Creation or one of its editors."""
    meta = f"{win.name} {win.template_name} {win.source}".lower()
    if any(m in meta for m in _CREATION_WINDOW_MARKERS):
        return True
    if win.name != "game_setup" and win.source != "game_setup":
        return False
    vis = [w for w in win.widgets if w.visible and not w.covered]
    if not vis:
        return False
    cues = 0
    for w in vis:
        wname = w.name.strip().lower()
        if wname in _CREATION_WIDGET_NAMES:
            cues += 1
            if cues >= 2:
                return True
            continue
        if w.kind == WidgetKind.BUTTON and w.text.strip():
            low = _clean_text(w.text).lower()
            if any(m == low or (len(m) >= 6 and m in low) for m in _CREATION_LABEL_MARKERS):
                cues += 1
                if cues >= 2:
                    return True
    return False


def _detect_is_editor(vis: list[RawWidgetNode]) -> bool:
    for w in vis:
        wname = w.name.strip().lower()
        cpath = w.container_path.lower()
        if w.kind == WidgetKind.EDITBOX:
            return True
        if wname in _EDITOR_BUTTON_NAMES:
            return True
        if any(
            marker in cpath
            for marker in ("selected_entries", "available_entries", "authority_grid", "origins", "ethic_")
        ):
            return True
        if w.kind == WidgetKind.BUTTON and "applica e chiudi" in _clean_text(w.text).lower():
            return True
    return False


def _classify_action_id(name_low: str, label_low: str, *, is_editor: bool) -> str | None:
    if name_low == "apply_and_close" or "applica e chiudi" in label_low or "apply and close" in label_low:
        return "ec:action:apply"
    if name_low == "save" or label_low in ("salva", "save"):
        return "ec:action:save"
    if name_low == "species_preview_done_button" or label_low in ("fatto", "done"):
        return "ec:action:done"
    if name_low == "next" or label_low in ("successivo", "avanti", "next"):
        return "ec:action:next"
    if name_low in ("back", "cancel") or label_low in ("indietro", "annulla", "back", "cancel"):
        return "ec:action:back"
    if is_editor and label_low in ("chiudi", "close"):
        return "ec:action:back"
    return None


def _button_label(w: RawWidgetNode) -> str:
    cleaned = _clean_text(w.text)
    if cleaned:
        return cleaned
    wname = w.name.strip().lower()
    cats = _CATEGORY_LABELS_EN if is_english() else _CATEGORY_LABELS_IT
    if wname in cats:
        return cats[wname]
    if wname == "save":
        return tr("Salva", "Save")
    if wname == "species_preview_done_button":
        return tr("Fatto", "Done")
    if wname == "apply_and_close":
        return tr("Applica e Chiudi", "Apply and Close")
    if wname == "next":
        return tr("Successivo", "Next")
    if wname == "back":
        return tr("Indietro", "Back")
    if wname == "cancel":
        return tr("Annulla", "Cancel")
    if wname == "randomize_species_name":
        return tr("Nome Specie Casuale", "Randomize Species Name")
    if wname == "randomize_empire_name":
        return tr("Nome Impero Casuale", "Randomize Empire Name")
    if wname == "generate_adjective":
        return tr("Genera Aggettivo", "Generate Adjective")
    return w.name.replace("_", " ").strip()


def _editbox_label(w: RawWidgetNode) -> str:
    wname = w.name.strip().lower()
    edits = _EDITBOX_LABELS_EN if is_english() else _EDITBOX_LABELS_IT
    if wname in edits:
        return edits[wname]
    return w.name.replace("_", " ").strip() or tr("Campo di testo", "Text field")


def build_empire_creation_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a linear NVDA view for Custom Empire Creation and its sub-editors."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView(
            view_id="empire_creation",
            title=tr("Creazione Impero", "Custom Empire"),
            subtitle=tr("Editor non disponibile", "Editor unavailable"),
            sections=(),
            items=(),
            escape_closes=True,
        )

    vis = [w for w in win.widgets if w.visible and not w.covered]
    is_editor = _detect_is_editor(vis)

    items: list[VirtualItem] = []

    if is_editor:
        sec_fields = tr("Campi di Testo", "Text Fields")
        sec_ed_actions = tr("Azioni Editor", "Editor Actions")
        sec_opts = tr("Opzioni e Selettori", "Options and Selectors")
        sec_reqs = tr("Riepilogo e Requisiti", "Summary and Requirements")

        editboxes = sorted((w for w in vis if w.kind == WidgetKind.EDITBOX), key=_sort_pos)
        for idx, eb in enumerate(editboxes):
            val = _clean_text(eb.text)
            items.append(
                VirtualItem(
                    item_id=f"ec:edit:{eb.name.lower() or idx}:{idx}",
                    label=_editbox_label(eb),
                    value=val,
                    kind=VirtualItemKind.EDITBOX,
                    enabled=eb.enabled,
                    checked=None,
                    focused=eb.focused,
                    section=sec_fields,
                    target_point=eb.rect.client_center if eb.rect is not None else None,
                    raw_path=eb.container_path,
                )
            )

        action_items: list[VirtualItem] = []
        option_items: list[VirtualItem] = []
        for idx, w in enumerate(sorted(vis, key=_sort_pos)):
            if w.kind not in (WidgetKind.BUTTON, WidgetKind.CHECKBOX, WidgetKind.SPINNER):
                continue
            name_low = w.name.strip().lower()
            if w.kind == WidgetKind.BUTTON:
                label = _button_label(w)
                if not label:
                    continue
                act_id = _classify_action_id(name_low, label.lower(), is_editor=True)
                if act_id is not None:
                    action_items.append(
                        VirtualItem(
                            item_id=act_id,
                            label=label,
                            value="",
                            kind=VirtualItemKind.BUTTON,
                            enabled=w.enabled,
                            checked=None,
                            focused=w.focused,
                            section=sec_ed_actions,
                            target_point=w.rect.client_center if w.rect is not None else None,
                            raw_path=w.container_path,
                        )
                    )
                else:
                    option_items.append(
                        VirtualItem(
                            item_id=f"ec:opt:{name_low or idx}:{idx}",
                            label=label,
                            value="",
                            kind=VirtualItemKind.BUTTON,
                            enabled=w.enabled,
                            checked=w.checked,
                            focused=w.focused,
                            section=sec_opts,
                            target_point=w.rect.client_center if w.rect is not None else None,
                            raw_path=w.container_path,
                        )
                    )
            elif w.kind == WidgetKind.CHECKBOX:
                label = _clean_text(w.text) or w.name.replace("_", " ").strip()
                option_items.append(
                    VirtualItem(
                        item_id=f"ec:chk:{name_low or idx}:{idx}",
                        label=label,
                        value="",
                        kind=VirtualItemKind.CHECKBOX,
                        enabled=w.enabled,
                        checked=w.checked,
                        focused=w.focused,
                        section=sec_opts,
                        target_point=w.rect.client_center if w.rect is not None else None,
                        raw_path=w.container_path,
                    )
                )
            else:
                label = _clean_text(w.text) or w.name.replace("_", " ").strip()
                option_items.append(
                    VirtualItem(
                        item_id=f"ec:spin:{name_low or idx}:{idx}",
                        label=label,
                        value="",
                        kind=VirtualItemKind.SPIN_OPTION,
                        enabled=w.enabled,
                        checked=None,
                        focused=w.focused,
                        section=sec_opts,
                        target_point=w.rect.client_center if w.rect is not None else None,
                        raw_path=w.container_path,
                    )
                )

        items.extend(option_items)

        seen_txt: set[str] = set()
        for idx, t in enumerate(sorted((w for w in vis if w.kind == WidgetKind.TEXT), key=_sort_pos)):
            cleaned = _clean_text(t.text)
            low = cleaned.lower()
            if not cleaned or low in _IGNORED_TEXTS or cleaned in seen_txt:
                continue
            seen_txt.add(cleaned)
            items.append(
                VirtualItem(
                    item_id=f"ec:txt:{idx}:{low[:24]}",
                    label=cleaned,
                    value="",
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec_reqs,
                    target_point=t.rect.client_center if t.rect is not None else None,
                    raw_path=t.container_path,
                )
            )

        items.extend(action_items)
        subtitle = tr("Editor Singola Sezione", "Section Editor")
    else:
        sec_actions = tr("Azioni", "Actions")
        sec_cats = tr("Categorie Impero", "Empire Categories")
        sec_valid = tr("Riepilogo e Validazione", "Summary and Validation")

        cat_items: list[VirtualItem] = []
        action_items = []
        seen_actions: set[str] = set()
        for idx, w in enumerate(sorted(vis, key=_sort_pos)):
            if w.kind != WidgetKind.BUTTON:
                continue
            name_low = w.name.strip().lower()
            label = _button_label(w)
            if not label:
                continue
            act_id = _classify_action_id(name_low, label.lower(), is_editor=False)
            if act_id is not None and act_id not in seen_actions:
                seen_actions.add(act_id)
                action_items.append(
                    VirtualItem(
                        item_id=act_id,
                        label=label,
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=w.enabled,
                        checked=None,
                        focused=w.focused,
                        section=sec_actions,
                        target_point=w.rect.client_center if w.rect is not None else None,
                        raw_path=w.container_path,
                    )
                )
            else:
                cat_items.append(
                    VirtualItem(
                        item_id=f"ec:cat:{name_low or idx}:{idx}",
                        label=label,
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=w.enabled,
                        checked=w.checked,
                        focused=w.focused,
                        section=sec_cats,
                        target_point=w.rect.client_center if w.rect is not None else None,
                        raw_path=w.container_path,
                    )
                )

        items.extend(cat_items)

        seen_txt = set()
        for idx, t in enumerate(sorted((w for w in vis if w.kind == WidgetKind.TEXT), key=_sort_pos)):
            cleaned = _clean_text(t.text)
            low = cleaned.lower()
            if not cleaned or low in _IGNORED_TEXTS or cleaned in seen_txt:
                continue
            seen_txt.add(cleaned)
            items.append(
                VirtualItem(
                    item_id=f"ec:summary:{idx}:{low[:24]}",
                    label=cleaned,
                    value="",
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec_valid,
                    target_point=t.rect.client_center if t.rect is not None else None,
                    raw_path=t.container_path,
                )
            )

        items.extend(action_items)
        subtitle = tr("Menu Categorie Impero", "Empire Categories Menu")

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)

    return VirtualView(
        view_id="empire_creation",
        title=tr("Creazione Impero", "Custom Empire"),
        subtitle=subtitle,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
        focus_key="empire_creation:editor" if is_editor else "empire_creation:categories",
    )


def format_empire_creation_summary(view: VirtualView) -> str:
    """Return a concise linear bilingual summary of Custom Empire Creation for Numpad /."""
    title = tr("Creazione Impero", "Custom Empire")
    parts = [f"{title}, {view.subtitle}." if view.subtitle else f"{title}."]
    edit_vals = [
        f"{i.label}: {i.value}" if i.value else tr(f"{i.label}: vuoto", f"{i.label}: empty")
        for i in view.items
        if i.kind == VirtualItemKind.EDITBOX
    ]
    if edit_vals:
        parts.append(tr("Campi: ", "Fields: ") + "; ".join(edit_vals[:4]) + ".")
    summary_texts = [
        i.label
        for i in view.items
        if i.kind == VirtualItemKind.TEXT and i.item_id.startswith(("ec:summary:", "ec:txt:"))
    ]
    if summary_texts:
        parts.append(tr("Riepilogo: ", "Summary: ") + "; ".join(summary_texts[:5]) + ".")
    parts.append(tr(f"{len(view.items)} controlli navigabili.", f"{len(view.items)} navigable controls."))
    return " ".join(parts)
