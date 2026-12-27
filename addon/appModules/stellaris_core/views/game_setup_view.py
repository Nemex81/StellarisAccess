"""Virtualized view builder for Stellaris game_setup (Empire Select & Galaxy Details)."""

from __future__ import annotations

from ..i18n import tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from ..widget_labels import resolve_widget_label
from .models import VirtualItem, VirtualItemKind, VirtualView

_IGNORED_TEXTS = {
    "posseduto",
    "non posseduto",
    "owned",
    "unowned",
    "dlc consigliato",
    "recommended dlc",
    "unknown",
}

_SECTION_HEADERS = {
    "gameplay",
    "galassia",
    "galaxy",
    "imperi",
    "empires",
    "casuale",
    "random",
    "dettagli partita",
    "game details",
}


def _pt(w: RawWidgetNode) -> tuple[int, int] | None:
    if w.rect is not None and w.rect.client_center is not None:
        return (int(w.rect.client_center.x), int(w.rect.client_center.y))
    return None


def _sort_pos(w: RawWidgetNode) -> tuple[int, int]:
    p = _pt(w)
    return (p[1], p[0]) if p is not None else (9999, 9999)


def _is_noise_text(text: str) -> bool:
    cleaned = text.strip()
    if not cleaned:
        return True
    low = cleaned.lower()
    if low in _IGNORED_TEXTS:
        return True
    if low.startswith("scorciatoia:") or low.startswith("shortcut:"):
        return True
    return False


def _is_offscreen(w: RawWidgetNode, vp_w: int) -> bool:
    p = _pt(w)
    if p is None:
        return False
    return p[0] < 0 or p[0] > vp_w


def _looks_like_value(text: str) -> bool:
    t = text.strip()
    if not t:
        return False
    if t[0].isdigit() or t.startswith(("+", "-")):
        return True
    return t.lower() in ("disattivato", "attivato", "off", "on", "si", "sì", "no", "casuale", "random")


def _build_galaxy_details_view(
    snapshot: ProbeSnapshot,
    vis: list[RawWidgetNode],
) -> VirtualView:
    vp_w = snapshot.viewport.viewport_width if (snapshot.viewport and snapshot.viewport.viewport_width > 0) else 1280
    vp_h = snapshot.viewport.viewport_height if (snapshot.viewport and snapshot.viewport.viewport_height > 0) else 720
    sx = vp_w / 1280.0
    sy = vp_h / 720.0
    if sx <= 0.1:
        sx = 1.0
    if sy <= 0.1:
        sy = 1.0

    in_bounds = [w for w in vis if not _is_offscreen(w, vp_w - int(5 * sx))]

    tabs: list[VirtualItem] = []
    actions: list[VirtualItem] = []
    consumed: set[int] = set()
    sec_tabs = tr("Schede", "Tabs")
    sec_actions = tr("Azioni", "Actions")
    sec_scroll = tr("Scorrimento Lista", "Scroll List")
    sec_shape = tr("Forma Galassia", "Galaxy Shape")
    sec_settings = tr("Impostazioni Partita", "Game Settings")
    sec_empire = tr("Impero Selezionato", "Selected Empire")

    # 1. Named buttons -> Tabs and Actions
    for idx, btn in enumerate(sorted(in_bounds, key=_sort_pos)):
        if btn.kind != WidgetKind.BUTTON or not btn.text.strip():
            continue
        label = btn.text.strip()
        low = label.lower()
        is_tab = any(k in low for k in ("impostazioni generali", "impostazioni avanzate", "general settings", "advanced settings"))
        item = VirtualItem(
            item_id=f"btn:{low}:{idx}",
            label=label,
            value="",
            kind=VirtualItemKind.TAB if is_tab else VirtualItemKind.BUTTON,
            enabled=btn.enabled,
            checked=None,
            focused=btn.focused,
            section=sec_tabs if is_tab else sec_actions,
            target_point=btn.rect.client_center if btn.rect is not None else None,
            raw_path=btn.container_path,
        )
        if is_tab:
            tabs.append(item)
        else:
            actions.append(item)
        consumed.add(id(btn))

    # Ignore central full-screen backdrop button (around 640x360) and right-edge DLC buttons
    for w in in_bounds:
        if id(w) in consumed or w.kind != WidgetKind.BUTTON or w.text.strip():
            continue
        p = _pt(w)
        if p is None:
            consumed.add(id(w))
            continue
        if abs(p[0] - int(640 * sx)) <= int(20 * sx) and abs(p[1] - int(360 * sy)) <= int(20 * sy):
            consumed.add(id(w))
        # Ignore background right-edge DLC toggle buttons (x=1193 and x=1243 in 1280x720)
        elif abs(p[0] - int(1193 * sx)) <= int(5 * sx) or abs(p[0] - int(1243 * sx)) <= int(5 * sx):
            consumed.add(id(w))

    # 2. Settings list scrollbar buttons (right edge: x >= 1245*sx)
    scroll_items: list[VirtualItem] = []
    scroll_up: RawWidgetNode | None = None
    scroll_dn: RawWidgetNode | None = None
    for w in in_bounds:
        if id(w) in consumed or w.kind != WidgetKind.BUTTON or w.text.strip():
            continue
        p = _pt(w)
        if p is None or p[0] < int(1245 * sx):
            continue
        if p[1] < int(200 * sy):
            scroll_up = w
            consumed.add(id(w))
        elif p[1] > int(500 * sy):
            scroll_dn = w
            consumed.add(id(w))
    if scroll_up is not None:
        scroll_items.append(
            VirtualItem(
                item_id="gs:scroll:up",
                label=tr("Scorri Impostazioni Su", "Scroll Settings Up"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=scroll_up.enabled,
                checked=None,
                focused=scroll_up.focused,
                section=sec_scroll,
                target_point=scroll_up.rect.client_center if scroll_up.rect is not None else None,
                raw_path=scroll_up.container_path,
            )
        )
    if scroll_dn is not None:
        scroll_items.append(
            VirtualItem(
                item_id="gs:scroll:down",
                label=tr("Scorri Impostazioni Giù", "Scroll Settings Down"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=scroll_dn.enabled,
                checked=None,
                focused=scroll_dn.focused,
                section=sec_scroll,
                target_point=scroll_dn.rect.client_center if scroll_dn.rect is not None else None,
                raw_path=scroll_dn.container_path,
            )
        )

    # 3. Pair icon-picker / galaxy shape buttons (unnamed button directly below its text label)
    shape_items: list[VirtualItem] = []
    right_pane_btns = [
        w
        for w in in_bounds
        if id(w) not in consumed and w.kind == WidgetKind.BUTTON and not w.text.strip()
        and (_pt(w) is not None and _pt(w)[0] >= int(600 * sx) and _pt(w)[0] < int(1245 * sx))
    ]
    right_pane_txts = [
        w
        for w in in_bounds
        if id(w) not in consumed and w.kind == WidgetKind.TEXT and not _is_noise_text(w.text)
        and (_pt(w) is not None and _pt(w)[0] >= int(600 * sx))
    ]
    for btn in sorted(right_pane_btns, key=_sort_pos):
        bp = _pt(btn)
        if bp is None:
            continue
        best_txt: RawWidgetNode | None = None
        best_score = 999999
        for t in right_pane_txts:
            if id(t) in consumed:
                continue
            tp = _pt(t)
            if tp is None:
                continue
            dx = abs(bp[0] - tp[0])
            dy = bp[1] - tp[1]
            if dx <= int(24 * sx) and int(10 * sx) <= dy <= int(35 * sx):
                score = dx + dy
                if score < best_score:
                    best_score = score
                    best_txt = t
        if best_txt is not None:
            lbl = best_txt.text.strip()
            selected = not btn.enabled
            shape_items.append(
                VirtualItem(
                    item_id=f"gs:shape:{lbl.lower()}",
                    label=tr(f"{lbl} (selezionata)", f"{lbl} (selected)") if selected else lbl,
                    value=tr("Selezionata", "Selected") if selected else "",
                    kind=VirtualItemKind.BUTTON,
                    enabled=True,
                    checked=selected,
                    focused=btn.focused,
                    section=sec_shape,
                    target_point=btn.rect.client_center if btn.rect is not None else None,
                    raw_path=btn.container_path,
                )
            )
            consumed.add(id(btn))
            consumed.add(id(best_txt))

    # 4. Pair horizontal settings rows in right pane (SPIN_OPTION + CHECKBOX)
    row_candidates = [
        w
        for w in in_bounds
        if id(w) not in consumed
        and w.kind in (WidgetKind.TEXT, WidgetKind.BUTTON, WidgetKind.CHECKBOX)
        and (_pt(w) is not None and _pt(w)[0] >= int(600 * sx) and int(110 * sx) <= _pt(w)[1] <= int(760 * sx))
        and not (w.kind == WidgetKind.TEXT and _is_noise_text(w.text))
    ]
    rows: list[list[RawWidgetNode]] = []
    for w in sorted(row_candidates, key=_sort_pos):
        wy = _pt(w)[1]  # type: ignore[index]
        placed = False
        for row in rows:
            ry = _pt(row[0])[1]  # type: ignore[index]
            if abs(wy - ry) <= int(12 * sx):
                row.append(w)
                placed = True
                break
        if not placed:
            rows.append([w])

    setting_items: list[VirtualItem] = []
    row_idx = 0
    for row in rows:
        r_txts = [w for w in row if w.kind == WidgetKind.TEXT and not _is_noise_text(w.text)]
        r_btns = [w for w in row if w.kind == WidgetKind.BUTTON and not w.text.strip()]
        r_chks = [w for w in row if w.kind == WidgetKind.CHECKBOX]
        if not r_btns and not r_chks:
            continue

        # Identify row label vs value text
        label_node: RawWidgetNode | None = None
        val_parts: list[str] = []
        non_header_txts = [t for t in r_txts if t.text.strip().lower() not in _SECTION_HEADERS]
        if non_header_txts:
            # Prefer text positioned in the label column (700..900)
            in_lbl_col = [t for t in non_header_txts if int(700 * sx) <= (_pt(t)[0] if _pt(t) else 0) <= int(900 * sx)]
            if in_lbl_col:
                label_node = in_lbl_col[0]
            else:
                non_val = [t for t in non_header_txts if not _looks_like_value(t.text)]
                label_node = non_val[0] if non_val else non_header_txts[0]
            for t in non_header_txts:
                if t is not label_node:
                    val_parts.append(t.text.strip())
        elif r_txts:
            label_node = r_txts[0]

        if label_node is None:
            continue
        row_label = label_node.text.strip()
        row_value = ", ".join(val_parts)

        # Match prev/next pair on the row (delta x >= 100*sx)
        left_btn: RawWidgetNode | None = None
        right_btn: RawWidgetNode | None = None
        sorted_btns = sorted((b for b in r_btns if _pt(b) is not None), key=lambda b: _pt(b)[0])  # type: ignore[index]
        if len(sorted_btns) >= 2:
            b0 = sorted_btns[0]
            b1 = sorted_btns[-1]
            if (_pt(b1)[0] - _pt(b0)[0]) >= int(100 * sx):  # type: ignore[index]
                left_btn, right_btn = b0, b1

        if left_btn is not None and right_btn is not None:
            setting_items.append(
                VirtualItem(
                    item_id=f"gs:spin:{row_idx}:{row_label.lower()[:24]}",
                    label=row_label,
                    value=row_value,
                    kind=VirtualItemKind.SPIN_OPTION,
                    enabled=bool(left_btn.enabled or right_btn.enabled),
                    checked=None,
                    focused=bool(left_btn.focused or right_btn.focused),
                    section=sec_settings,
                    target_point=right_btn.rect.client_center if right_btn.rect is not None else None,
                    prev_point=left_btn.rect.client_center if left_btn.rect is not None else None,
                    next_point=right_btn.rect.client_center if right_btn.rect is not None else None,
                    prev_enabled=left_btn.enabled,
                    next_enabled=right_btn.enabled,
                    raw_path=f"{left_btn.container_path}|{right_btn.container_path}",
                )
            )
            consumed.add(id(left_btn))
            consumed.add(id(right_btn))
            for chk in r_chks:
                setting_items.append(
                    VirtualItem(
                        item_id=f"gs:chk:{row_idx}:{row_label.lower()[:24]}",
                        label=tr(f"{row_label} (Casuale)", f"{row_label} (Random)"),
                        value="",
                        kind=VirtualItemKind.CHECKBOX,
                        enabled=chk.enabled,
                        checked=chk.checked,
                        focused=chk.focused,
                        section=sec_settings,
                        target_point=chk.rect.client_center if chk.rect is not None else None,
                        raw_path=chk.container_path,
                    )
                )
                consumed.add(id(chk))
            for t in r_txts:
                consumed.add(id(t))
            row_idx += 1
        elif r_chks:
            for chk in r_chks:
                setting_items.append(
                    VirtualItem(
                        item_id=f"gs:chk:{row_idx}:{row_label.lower()[:24]}",
                        label=row_label,
                        value=row_value,
                        kind=VirtualItemKind.CHECKBOX,
                        enabled=chk.enabled,
                        checked=chk.checked,
                        focused=chk.focused,
                        section=sec_settings,
                        target_point=chk.rect.client_center if chk.rect is not None else None,
                        raw_path=chk.container_path,
                    )
                )
                consumed.add(id(chk))
            for t in r_txts:
                consumed.add(id(t))
            row_idx += 1

    # Fallback: label any remaining unpaired checkbox by nearest text within 20*sx (never raw chk_110)
    for chk in sorted(in_bounds, key=_sort_pos):
        if id(chk) in consumed or chk.kind != WidgetKind.CHECKBOX:
            continue
        cp = _pt(chk)
        lbl = chk.text.strip()
        if not lbl and cp is not None:
            near = [
                t
                for t in in_bounds
                if t.kind == WidgetKind.TEXT and not _is_noise_text(t.text)
                and _pt(t) is not None and abs(_pt(t)[1] - cp[1]) <= int(20 * sx)
                and t.text.strip().lower() not in _SECTION_HEADERS
            ]
            if near:
                near.sort(key=lambda t: abs(_pt(t)[0] - cp[0]))  # type: ignore[index]
                lbl = near[0].text.strip()
        if not lbl:
            lbl = tr("Opzione", "Option")
        setting_items.append(
            VirtualItem(
                item_id=f"gs:chk:fb:{chk.name}:{row_idx}",
                label=lbl,
                value="",
                kind=VirtualItemKind.CHECKBOX,
                enabled=chk.enabled,
                checked=chk.checked,
                focused=chk.focused,
                section=sec_settings,
                target_point=chk.rect.client_center if chk.rect is not None else None,
                raw_path=chk.container_path,
            )
        )
        consumed.add(id(chk))
        row_idx += 1

    # 5. Selected empire summary (left panel: x < 550*sx)
    empire_items: list[VirtualItem] = []
    seen_emp: set[str] = set()
    for idx, t in enumerate(sorted(in_bounds, key=_sort_pos)):
        if id(t) in consumed or t.kind != WidgetKind.TEXT or _is_noise_text(t.text):
            continue
        tp = _pt(t)
        if tp is None or tp[0] >= int(550 * sx):
            continue
        cleaned = t.text.strip()
        if cleaned.lower() in _SECTION_HEADERS or cleaned in seen_emp:
            continue
        seen_emp.add(cleaned)
        empire_items.append(
            VirtualItem(
                item_id=f"gs:emp:{idx}:{cleaned.lower()[:24]}",
                label=cleaned,
                value="",
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_empire,
                target_point=t.rect.client_center if t.rect is not None else None,
                raw_path=t.container_path,
            )
        )

    items = tabs + setting_items + shape_items + scroll_items + empire_items + actions
    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)

    return VirtualView(
        view_id="game_setup",
        title=tr("Nuova Partita", "New Game"),
        subtitle=tr("Dettagli Partita e Galassia", "Game and Galaxy Details"),
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def build_game_setup_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a linear NVDA view for both Empire Selection and Galaxy Setup pages."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView(
            view_id="game_setup",
            title=tr("Nuova Partita", "New Game"),
            subtitle="",
            sections=(),
            items=(),
            escape_closes=True,
        )

    vis = [w for w in win.widgets if w.visible and not w.covered]
    texts = [w for w in vis if w.kind == WidgetKind.TEXT and not _is_noise_text(w.text)]
    buttons = [w for w in vis if w.kind == WidgetKind.BUTTON and w.text.strip()]
    checkboxes = [w for w in vis if w.kind == WidgetKind.CHECKBOX]
    editboxes = [w for w in vis if w.kind == WidgetKind.EDITBOX]

    low_texts = {t.text.strip().lower() for t in texts}
    low_btns = {b.text.strip().lower() for b in buttons}
    is_galaxy_page = (
        any("dettagli partita" in t or "game details" in t for t in low_texts)
        or any(k in b for b in low_btns for k in ("gioca", "play", "impostazioni generali", "general settings"))
    )

    if is_galaxy_page:
        return _build_galaxy_details_view(snapshot, vis)

    vp_w = snapshot.viewport.viewport_width if (snapshot.viewport and snapshot.viewport.viewport_width > 0) else 1280
    items: list[VirtualItem] = []

    sec_tabs = tr("Schede", "Tabs")
    sec_actions = tr("Azioni", "Actions")
    sec_options = tr("Opzioni", "Options")
    sec_empires = tr("Dettagli e Imperi", "Details and Empires")

    for idx, btn in enumerate(sorted(buttons, key=_sort_pos)):
        label = btn.text.strip()
        is_tab = any(k in label.lower() for k in ("impostazioni generali", "impostazioni avanzate", "general", "advanced"))
        items.append(
            VirtualItem(
                item_id=f"btn:{label.lower()}:{idx}",
                label=label,
                value="",
                kind=VirtualItemKind.TAB if is_tab else VirtualItemKind.BUTTON,
                enabled=btn.enabled,
                checked=None,
                focused=btn.focused,
                section=sec_tabs if is_tab else sec_actions,
                target_point=btn.rect.client_center if btn.rect is not None else None,
                raw_path=btn.container_path,
            )
        )

    for idx, chk in enumerate(sorted(checkboxes, key=_sort_pos)):
        items.append(
            VirtualItem(
                item_id=f"chk:{chk.name}:{idx}",
                label=chk.text.strip() or tr("Opzione", "Option"),
                value="",
                kind=VirtualItemKind.CHECKBOX,
                enabled=chk.enabled,
                checked=chk.checked,
                focused=chk.focused,
                section=sec_options,
                target_point=chk.rect.client_center if chk.rect is not None else None,
                raw_path=chk.container_path,
            )
        )

    for idx, edit in enumerate(sorted(editboxes, key=_sort_pos)):
        items.append(
            VirtualItem(
                item_id=f"edit:{edit.name}:{idx}",
                label=resolve_widget_label(edit, fallback_index=idx + 1),
                value=edit.text,
                kind=VirtualItemKind.EDITBOX,
                enabled=edit.enabled,
                checked=None,
                focused=edit.focused,
                section=sec_options,
                target_point=edit.rect.client_center if edit.rect is not None else None,
                raw_path=edit.container_path,
            )
        )

    seen_txt: set[str] = set()
    for idx, txt in enumerate(sorted(texts, key=_sort_pos)):
        if _is_offscreen(txt, vp_w - 5):
            continue
        cleaned = txt.text.strip()
        if cleaned in seen_txt:
            continue
        seen_txt.add(cleaned)
        items.append(
            VirtualItem(
                item_id=f"txt:{idx}:{cleaned.lower()[:24]}",
                label=cleaned,
                value="",
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_empires,
                target_point=txt.rect.client_center if txt.rect is not None else None,
                raw_path=txt.container_path,
            )
        )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)

    return VirtualView(
        view_id="game_setup",
        title=tr("Nuova Partita", "New Game"),
        subtitle=tr("Selezione Impero", "Empire Selection"),
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def format_game_setup_summary(view: VirtualView) -> str:
    """Return a concise linear bilingual summary of New Game for Numpad /."""
    title = tr("Nuova Partita", "New Game")
    parts = [f"{title}, {view.subtitle}." if view.subtitle else f"{title}."]
    emp = [i.label for i in view.items if i.item_id.startswith("gs:emp:")]
    if emp:
        parts.append(tr("Impero: ", "Empire: ") + ", ".join(emp[:4]) + ".")
    settings = [
        f"{i.label}: {i.value}" if i.value else i.label
        for i in view.items
        if i.item_id.startswith("gs:spin:") and i.kind == VirtualItemKind.SPIN_OPTION
    ]
    if settings:
        parts.append(tr("Impostazioni visibili: ", "Visible settings: ") + "; ".join(settings[:4]) + ".")
    selected_shape = next(
        (i.label for i in view.items if i.item_id.startswith("gs:shape:") and i.checked),
        "",
    )
    if selected_shape:
        clean_shape = selected_shape.replace(" (selezionata)", "").replace(" (selected)", "")
        parts.append(tr(f"Forma galassia selezionata: {clean_shape}.", f"Selected galaxy shape: {clean_shape}."))
    parts.append(tr(f"{len(view.items)} voci navigabili.", f"{len(view.items)} navigable items."))
    return " ".join(parts)
