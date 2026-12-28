"""Virtualized view builder for Stellaris settings_view (all 5 tabs)."""

from __future__ import annotations

from ..i18n import is_english, tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from ..widget_labels import resolve_widget_label
from .generic_view_builder import build_structured_items, clip_kwargs
from .models import VirtualItem, VirtualItemKind, VirtualView

_TAB_ORDER = (
    "video_button",
    "audio_button",
    "gameplay_button",
    "message_tab_button",
    "accessibility_button",
)

_ACTION_ORDER = ("applybutton", "resetbutton", "backbutton")

_SPINNER_TAB_LABELS = {
    "settings_video": "Grafica",
    "settings_gameplay": "Gioco",
    "settings_accessibility": "Accessibilità",
}
_SPINNER_TAB_LABELS_EN = {
    "settings_video": "Graphics",
    "settings_gameplay": "Gameplay",
    "settings_accessibility": "Accessibility",
}

# Known mismatches between *_label, *_value, and *_spinner stems in settings_view.gui.
_VALUE_ALIASES: dict[str, tuple[str, ...]] = {
    "stt_shortcut": ("use_stt_shortcut", "stt_shortcut"),
    "portrait_substitution_mode": ("portrait_substitution_mode", "portrait_substitution"),
    "guiscale": ("guiscale", "gui_scale"),
}

_SPINNER_ALIASES: dict[str, tuple[str, ...]] = {
    "guiscale": ("gui_scale", "guiscale"),
    "stt_shortcut": ("use_stt_shortcut", "stt_shortcut"),
    "portrait_substitution_mode": ("portrait_substitution", "portrait_substitution_mode"),
}


def _stem(name: str, suffix: str) -> str:
    low = name.lower()
    if low.endswith(suffix):
        return low[: -len(suffix)]
    return low


def _lookup_first(mapping: dict[str, RawWidgetNode], keys: tuple[str, ...]) -> RawWidgetNode | None:
    for key in keys:
        if key in mapping:
            return mapping[key]
    return None


def _build_option_tab_items(
    sub_name: str,
    widgets: list[RawWidgetNode],
) -> list[VirtualItem]:
    labels: list[tuple[str, RawWidgetNode]] = []
    values: dict[str, RawWidgetNode] = {}
    spinners: dict[str, RawWidgetNode] = {}
    spinner_prev: dict[str, RawWidgetNode] = {}
    spinner_next: dict[str, RawWidgetNode] = {}
    sliders: dict[str, RawWidgetNode] = {}
    slider_prev: dict[str, RawWidgetNode] = {}
    slider_next: dict[str, RawWidgetNode] = {}
    editboxes: list[RawWidgetNode] = []

    for w in widgets:
        low = w.name.lower()
        if w.kind == WidgetKind.TEXT and low.endswith("_label"):
            labels.append((_stem(low, "_label"), w))
        elif w.kind == WidgetKind.TEXT and low.endswith("_value"):
            values[_stem(low, "_value")] = w
        elif w.kind == WidgetKind.SPINNER and low.endswith("_spinner"):
            spinners[_stem(low, "_spinner")] = w
        elif w.kind == WidgetKind.BUTTON and low.endswith("_spinner_prev"):
            spinner_prev[_stem(low, "_spinner_prev")] = w
        elif w.kind == WidgetKind.BUTTON and low.endswith("_spinner_next"):
            spinner_next[_stem(low, "_spinner_next")] = w
        elif w.kind == WidgetKind.SCROLLBAR and low.endswith("_slider"):
            sliders[_stem(low, "_slider")] = w
        elif w.kind == WidgetKind.BUTTON and low.endswith("_slider_prev"):
            slider_prev[_stem(low, "_slider_prev")] = w
        elif w.kind == WidgetKind.BUTTON and low.endswith("_slider_next"):
            slider_next[_stem(low, "_slider_next")] = w
        elif w.kind == WidgetKind.EDITBOX:
            editboxes.append(w)

    items: list[VirtualItem] = []
    label_map = dict(labels)
    sec_options = tr("Opzioni", "Options")
    lbl_opt_fb = tr("Opzione", "Option")

    for stem, label_node in labels:
        # 1. Sliders across all option tabs (settings_audio, settings_video, settings_gameplay)
        sb = sliders.get(stem)
        if sb is not None or sub_name == "settings_audio":
            p_btn = slider_prev.get(stem)
            n_btn = slider_next.get(stem)
            prev_en = bool(p_btn.enabled and not p_btn.covered) if p_btn is not None else False
            next_en = bool(n_btn.enabled and not n_btn.covered) if n_btn is not None else False
            prev_pt = p_btn.rect.client_center if (p_btn is not None and p_btn.rect is not None) else None
            next_pt = n_btn.rect.client_center if (n_btn is not None and n_btn.rect is not None) else None
            sb_pt = sb.rect.client_center if (sb is not None and sb.rect is not None) else None
            items.append(
                VirtualItem(
                    item_id=f"{sub_name}:{stem}",
                    label=label_node.text or lbl_opt_fb,
                    value=sb.text if sb is not None else "",
                    kind=VirtualItemKind.SLIDER,
                    enabled=(prev_en or next_en or (bool(sb.enabled) if sb is not None else True)),
                    checked=None,
                    focused=bool(sb.focused) if sb is not None else False,
                    section=sec_options,
                    target_point=(next_pt or sb_pt),
                    prev_point=prev_pt,
                    next_point=next_pt,
                    prev_enabled=prev_en,
                    next_enabled=next_en,
                    raw_path=sb.container_path if sb is not None else label_node.container_path,
                )
            )
            continue

        # 2. Match spinner + value + label
        val_keys = _VALUE_ALIASES.get(stem, (stem,))
        sp_keys = _SPINNER_ALIASES.get(stem, (stem,))
        val_node = _lookup_first(values, val_keys)
        prev_btn = _lookup_first(spinner_prev, sp_keys)
        next_btn = _lookup_first(spinner_next, sp_keys)
        sp_node = _lookup_first(spinners, sp_keys)

        if sp_node is not None or prev_btn is not None or next_btn is not None:
            prev_en = bool(prev_btn.enabled and not prev_btn.covered) if prev_btn is not None else False
            next_en = bool(next_btn.enabled and not next_btn.covered) if next_btn is not None else False
            items.append(
                VirtualItem(
                    item_id=f"{sub_name}:{stem}",
                    label=label_node.text or lbl_opt_fb,
                    value=val_node.text if val_node is not None else "",
                    kind=VirtualItemKind.SPIN_OPTION,
                    enabled=(prev_en or next_en),
                    checked=None,
                    focused=False,
                    section=sec_options,
                    target_point=(
                        next_btn.rect.client_center
                        if (next_btn is not None and next_btn.rect is not None)
                        else None
                    ),
                    prev_point=(
                        prev_btn.rect.client_center
                        if (prev_btn is not None and prev_btn.rect is not None)
                        else None
                    ),
                    next_point=(
                        next_btn.rect.client_center
                        if (next_btn is not None and next_btn.rect is not None)
                        else None
                    ),
                    prev_enabled=prev_en,
                    next_enabled=next_en,
                    raw_path=sp_node.container_path if sp_node is not None else label_node.container_path,
                )
            )
            continue

        # 3. Skip label if it pairs directly with an editbox emitted below
        if any(e.name.lower().startswith(stem) for e in editboxes):
            continue

        # 4. Standalone label (no real slider/spinner buttons attached -> TEXT, never a broken SLIDER)
        items.append(
            VirtualItem(
                item_id=f"{sub_name}:{stem}",
                label=label_node.text or lbl_opt_fb,
                value=val_node.text if val_node is not None else "",
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_options,
                target_point=(
                    label_node.rect.client_center if label_node.rect is not None else None
                ),
                raw_path=label_node.container_path,
                **clip_kwargs(label_node),
            )
        )

    # 5. Checkboxes inside option tabs (video, audio, gameplay, accessibility)
    seen_chk_paths: set[str] = set()
    for idx_c, w in enumerate(widgets):
        if w.kind != WidgetKind.CHECKBOX or not w.visible:
            continue
        if w.container_path in seen_chk_paths:
            continue
        seen_chk_paths.add(w.container_path)
        stem = _stem(w.name.lower(), "_value")
        lbl = label_map.get(stem)
        items.append(
            VirtualItem(
                item_id=f"{sub_name}:chk:{w.name.lower()}:{idx_c}",
                label=(lbl.text if lbl is not None and lbl.text else resolve_widget_label(w, fallback_index=idx_c + 1)),
                value="",
                kind=VirtualItemKind.CHECKBOX,
                enabled=bool(w.enabled and not w.covered),
                checked=w.checked,
                focused=bool(w.focused),
                section=sec_options,
                target_point=w.rect.client_center if w.rect is not None else None,
                raw_path=w.container_path,
                **clip_kwargs(w),
            )
        )

    for edit in editboxes:
        stem = _stem(edit.name.lower(), "_value")
        lbl = label_map.get(stem)
        items.append(
            VirtualItem(
                item_id=f"{sub_name}:{edit.name.lower()}",
                label=(lbl.text if lbl is not None and lbl.text else tr("Campo di testo", "Text field")),
                value=edit.text,
                kind=VirtualItemKind.EDITBOX,
                enabled=bool(edit.enabled and not edit.covered),
                checked=None,
                focused=bool(edit.focused),
                section=sec_options,
                target_point=edit.rect.client_center if edit.rect is not None else None,
                raw_path=edit.container_path,
                hint=tr("Invio per modificare questo campo di testo; Escape termina la modifica.", "Enter edits this text field; Escape exits editing."),
            )
        )

    return items


def _build_messages_tab_items(widgets: list[RawWidgetNode]) -> list[VirtualItem]:
    items: list[VirtualItem] = []
    by_name = {w.name.lower(): w for w in widgets}
    sec_options = tr("Opzioni", "Options")
    sec_msg_types = tr("Tipi di Messaggio e Avviso", "Message and Alert Types")

    msg_fb = {
        "messages_sub_tab": tr("Messaggi", "Messages"),
        "alerts_sub_tab": tr("Avvisi", "Alerts"),
        "reset_message_settings_button": tr("Ripristina impostazioni messaggi", "Reset message settings"),
    }
    for key in ("messages_sub_tab", "alerts_sub_tab", "reset_message_settings_button"):
        w = by_name.get(key)
        if w is not None:
            items.append(
                VirtualItem(
                    item_id=f"settings_messages:{key}",
                    label=w.text or msg_fb.get(key, tr("Opzione", "Option")),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(w.enabled and not w.covered),
                    checked=None,
                    focused=bool(w.focused),
                    section=sec_options,
                    target_point=w.rect.client_center if w.rect is not None else None,
                    raw_path=w.container_path,
                )
            )

    chk = by_name.get("auto_unpause_value")
    chk_lbl = by_name.get("auto_unpause_label")
    if chk is not None:
        items.append(
            VirtualItem(
                item_id="settings_messages:auto_unpause_value",
                label=(chk_lbl.text if chk_lbl is not None and chk_lbl.text else tr("Riprendi automaticamente", "Auto-unpause")),
                value="",
                kind=VirtualItemKind.CHECKBOX,
                enabled=bool(chk.enabled and not chk.covered),
                checked=chk.checked,
                focused=bool(chk.focused),
                section=sec_options,
                target_point=chk.rect.client_center if chk.rect is not None else None,
                raw_path=chk.container_path,
            )
        )

    edit = by_name.get("search_box")
    if edit is not None:
        items.append(
            VirtualItem(
                item_id="settings_messages:search_box",
                label=tr("Cerca", "Search"),
                value=edit.text,
                kind=VirtualItemKind.EDITBOX,
                enabled=bool(edit.enabled and not edit.covered),
                checked=None,
                focused=bool(edit.focused),
                section=sec_options,
                target_point=edit.rect.client_center if edit.rect is not None else None,
                raw_path=edit.container_path,
                hint=tr("Digita per filtrare i tipi di messaggio e avviso (Ctrl F).", "Type to filter message and alert types (Ctrl F)."),
            )
        )

    filter_fb = {
        "filter_all_button": tr("Tutti", "All"),
        "filter_popup_button": tr("Avvisi a finestra", "Popups"),
        "filter_toast_button": tr("Avvisi rapidi", "Toasts"),
        "filter_notification_button": tr("Notifiche", "Notifications"),
        "filter_pause_button": tr("Con pausa", "Pausing"),
        "filter_hidden_button": tr("Nascosti", "Hidden"),
    }
    for w in widgets:
        low = w.name.lower()
        if w.kind == WidgetKind.BUTTON and low.startswith("filter_") and low.endswith("_button"):
            items.append(
                VirtualItem(
                    item_id=f"settings_messages:{low}",
                    label=w.text or filter_fb.get(low, tr("Filtro", "Filter")),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(w.enabled and not w.covered),
                    checked=None,
                    focused=bool(w.focused),
                    section=sec_options,
                    target_point=w.rect.client_center if w.rect is not None else None,
                    raw_path=w.container_path,
                )
            )
    # Message and alert list rows inside settings_messages.
    msg_rows = [
        w
        for w in widgets
        if w.visible and not w.covered and "/row_" in w.container_path.lower()
    ]
    if msg_rows:
        items.extend(
            build_structured_items(
                msg_rows,
                prefix="settings_messages:row",
                section_edit=sec_msg_types,
                section_ctrl=sec_msg_types,
                section_rows=sec_msg_types,
                section_text=sec_msg_types,
                assign_generic_close=False,
                max_items=200,
            )
        )
    return items


def build_settings_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a structured virtual view over Stellaris settings_view (all 5 tabs)."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView(
            view_id="settings_view",
            title=tr("Impostazioni", "Settings"),
            subtitle="",
            sections=(),
            items=(),
            escape_closes=True,
        )

    visible_widgets = [w for w in win.widgets if w.visible]
    by_name = {w.name.lower(): w for w in visible_widgets}

    items: list[VirtualItem] = []

    sec_tabs = tr("Schede", "Tabs")
    sec_actions = tr("Azioni", "Actions")

    # 1. Detect active sub-tab first so TAB items expose checked state.
    active_sub = ""
    sub_widgets_found: list[RawWidgetNode] = []
    for sub in ("settings_video", "settings_audio", "settings_gameplay", "settings_messages", "settings_accessibility"):
        sub_widgets = [w for w in visible_widgets if f"/{sub}/" in w.container_path.lower()]
        if sub_widgets:
            active_sub = sub
            sub_widgets_found = sub_widgets
            break
    _sub_to_tab_btn = {
        "settings_video": "video_button",
        "settings_audio": "audio_button",
        "settings_gameplay": "gameplay_button",
        "settings_messages": "message_tab_button",
        "settings_accessibility": "accessibility_button",
    }
    active_tab_btn = _sub_to_tab_btn.get(active_sub, "")

    # Tabs section (stable container button names, language-independent)
    tab_nodes: list[tuple[int, VirtualItem]] = []
    tab_fb = {
        "video_button": tr("Grafica", "Graphics"),
        "audio_button": "Audio",
        "gameplay_button": tr("Gioco", "Gameplay"),
        "message_tab_button": tr("Messaggi e Avvisi", "Messages and Alerts"),
        "accessibility_button": tr("Accessibilità", "Accessibility"),
    }
    for idx, tab_name in enumerate(_TAB_ORDER):
        w = by_name.get(tab_name)
        if w is None:
            continue
        center = w.rect.client_center if w.rect is not None else None
        sort_x = center.x if center is not None else idx
        tab_nodes.append(
            (
                sort_x,
                VirtualItem(
                    item_id=f"tab:{tab_name}",
                    label=w.text or tab_fb.get(tab_name, tr("Scheda", "Tab")),
                    value="",
                    kind=VirtualItemKind.TAB,
                    enabled=bool(w.enabled and not w.covered),
                    checked=(tab_name == active_tab_btn) if active_tab_btn else None,
                    focused=bool(w.focused),
                    section=sec_tabs,
                    target_point=center,
                    raw_path=w.container_path,
                    hint=tr("Invio apre questa scheda impostazioni.", "Enter opens this settings tab."),
                ),
            )
        )
    tab_nodes.sort(key=lambda pair: pair[0])
    items.extend(item for _, item in tab_nodes)

    # 2. Active tab options
    if active_sub:
        if active_sub == "settings_messages":
            items.extend(_build_messages_tab_items(sub_widgets_found))
        else:
            items.extend(_build_option_tab_items(active_sub, sub_widgets_found))

    # 3. Bottom action buttons
    _act_hints = {
        "applybutton": tr("Salva e applica tutte le modifiche (Ctrl Invio).", "Saves and applies all changes (Ctrl Enter)."),
        "resetbutton": tr("Ripristina i valori predefiniti.", "Restores default values."),
        "backbutton": tr("Chiude le impostazioni senza applicare (Escape).", "Closes settings without applying (Escape)."),
    }
    for act_name in _ACTION_ORDER:
        w = by_name.get(act_name)
        if w is None:
            continue
        items.append(
            VirtualItem(
                item_id=f"action:{act_name}",
                label=w.text or act_name,
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(w.enabled and not w.covered),
                checked=None,
                focused=bool(w.focused),
                section=sec_actions,
                target_point=w.rect.client_center if w.rect is not None else None,
                raw_path=w.container_path,
                hint=_act_hints.get(act_name, ""),
            )
        )

    tab_labels = _SPINNER_TAB_LABELS_EN if is_english() else _SPINNER_TAB_LABELS
    subtitle = tab_labels.get(active_sub, "")
    if active_sub == "settings_audio":
        subtitle = "Audio"
    elif active_sub == "settings_messages":
        subtitle = tr("Messaggi e Avvisi", "Messages and Alerts")

    ordered_sections: list[str] = []
    for item in items:
        if item.section not in ordered_sections:
            ordered_sections.append(item.section)

    title_node = by_name.get("load_label")
    title = title_node.text if (title_node is not None and title_node.text) else tr("Impostazioni", "Settings")
    return VirtualView(
        view_id="settings_view",
        title=title,
        subtitle=subtitle,
        sections=tuple(ordered_sections),
        items=tuple(items),
        escape_closes=True,
    )
