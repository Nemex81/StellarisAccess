"""Virtualized view builder for Stellaris game_setup (Empire Select & Galaxy Details)."""

from __future__ import annotations

import re

from ..i18n import tr
from ..models import ProbeSnapshot, RawWidgetNode, ScreenPoint, WidgetKind, WindowSnapshot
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
    "dettagli partita",
    "game details",
    "precursori",
    "precursors",
    "durata del gioco",
    "game length",
}

_STALE_FRONTEND_TEXTS = {
    "continua",
    "continue",
    "nuova partita",
    "new game",
    "carica partita",
    "load game",
    "multigiocatore",
    "multiplayer",
    "impostazioni",
    "settings",
    "contenuti aggiuntivi",
    "additional content",
    "riconoscimenti",
    "credits",
    "esci",
    "exit",
    "quit",
    "giocatore singolo",
    "single player",
}

_EMP_HEADERS = {"seleziona impero", "select empire"}
_EMP_SPECIAL_BTNS = {"casuale", "random", "crea nuovo", "create new"}

_ADV_TAB_MARKERS = (
    "tipo di crisi",
    "crisis type",
    "gravità crisi",
    "crisis strength",
    "difficoltà scalare",
    "scaling difficulty",
    "precursori",
    "precursors",
    "aggressività ia",
    "ai aggressiveness",
    "vicini avanzati",
    "advanced neighbors",
    "durata del gioco",
    "game length",
)

_GEN_TAB_MARKERS = (
    "difficoltà",
    "difficulty",
    "modalità ironman",
    "ironman mode",
    "dimensione galassia",
    "galaxy size",
    "forma galassia",
    "galaxy shape",
    "imperi ia",
    "ai empires",
)

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _slugify(text: str, limit: int = 24) -> str:
    return _SLUG_RE.sub("_", text.strip().lower()).strip("_")[:limit] or "item"


def _pt(w: RawWidgetNode) -> tuple[int, int] | None:
    if w.rect is not None and w.rect.client_center is not None:
        return (int(w.rect.client_center.x), int(w.rect.client_center.y))
    return None


def _sort_pos(w: RawWidgetNode) -> tuple[int, int]:
    p = _pt(w)
    return (p[1], p[0]) if p is not None else (9999, 9999)


def _viewport_metrics(snapshot: ProbeSnapshot) -> tuple[int, int, float, float, float, float]:
    vp = snapshot.viewport
    vp_w = vp.viewport_width if (vp and vp.viewport_width > 0) else 1280
    vp_h = vp.viewport_height if (vp and vp.viewport_height > 0) else 720
    scale_x = float(vp.scale_x) if (vp and vp.scale_x and vp.scale_x > 0.1) else 1.0
    scale_y = float(vp.scale_y) if (vp and vp.scale_y and vp.scale_y > 0.1) else 1.0
    return (vp_w, vp_h, vp_w / 2.0, vp_h / 2.0, scale_x, scale_y)


def _clip_info(
    y: int,
    list_top: int,
    list_bottom: int,
    scroll_x: int,
) -> tuple[bool, ScreenPoint | None, int]:
    mid_y = (list_top + list_bottom) // 2
    if y < list_top:
        return (True, ScreenPoint(scroll_x, mid_y), -1)
    if y > list_bottom:
        return (True, ScreenPoint(scroll_x, mid_y), 1)
    return (False, None, 0)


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
    vp_w, _vp_h, panel_cx, panel_cy, scale_x, scale_y = _viewport_metrics(snapshot)
    in_bounds = [w for w in vis if not _is_offscreen(w, vp_w - int(5 * scale_x))]

    right_min_x = int(panel_cx - 40 * scale_x)
    right_max_x = int(panel_cx + 605 * scale_x)
    scroll_max_x = int(panel_cx + 635 * scale_x)
    dlc_x1 = vp_w - int(87 * scale_x)
    dlc_x2 = vp_w - int(37 * scale_x)
    dlc_tol = max(4, int(6 * scale_x))
    lbl_col_min_x = int(panel_cx + 60 * scale_x)
    lbl_col_max_x = int(panel_cx + 260 * scale_x)
    emp_summary_max_x = int(panel_cx - 90 * scale_x)
    row_min_y = int(panel_cy - 300 * scale_y)

    # Determine active tab deterministically from RIGHT-PANE visible texts only
    vis_lows = [
        w.text.strip().lower()
        for w in in_bounds
        if w.kind == WidgetKind.TEXT
        and not _is_noise_text(w.text)
        and (_pt(w) is not None and _pt(w)[0] >= right_min_x)  # type: ignore[index]
    ]
    is_adv_active = any(m in t for t in vis_lows for m in _ADV_TAB_MARKERS)
    is_gen_active = (not is_adv_active) and any(m in t for t in vis_lows for m in _GEN_TAB_MARKERS)

    # Detect Precursors and Game Length section Y markers
    precursor_y: int | None = None
    game_len_y: int | None = None
    for w in sorted(in_bounds, key=_sort_pos):
        if w.kind != WidgetKind.TEXT:
            continue
        p = _pt(w)
        if p is None or p[0] < right_min_x:
            continue
        low = w.text.strip().lower()
        if low in ("precursori", "precursors") and precursor_y is None:
            precursor_y = p[1]
        elif low in ("durata del gioco", "game length") and game_len_y is None:
            game_len_y = p[1]

    tabs: list[VirtualItem] = []
    actions: list[VirtualItem] = []
    consumed: set[int] = set()
    sec_tabs = tr("Schede", "Tabs")
    sec_actions = tr("Azioni", "Actions")
    sec_scroll = tr("Scorrimento Lista", "Scroll List")
    sec_shape = tr("Forma Galassia", "Galaxy Shape")
    sec_precursors = tr("Precursori", "Precursors")
    sec_settings = tr("Impostazioni Partita", "Game Settings")
    sec_empire = tr("Impero Selezionato", "Selected Empire")

    # 1. Named buttons -> Tabs and Actions
    for idx, btn in enumerate(sorted(in_bounds, key=_sort_pos)):
        if btn.kind != WidgetKind.BUTTON or not btn.text.strip():
            continue
        label = btn.text.strip()
        low = label.lower()
        is_gen_tab = any(k in low for k in ("impostazioni generali", "general settings"))
        is_adv_tab = any(k in low for k in ("impostazioni avanzate", "advanced settings"))
        is_tab = is_gen_tab or is_adv_tab
        tab_checked: bool | None = None
        if is_gen_tab and (is_gen_active or is_adv_active):
            tab_checked = is_gen_active
        elif is_adv_tab and (is_gen_active or is_adv_active):
            tab_checked = is_adv_active
        item = VirtualItem(
            item_id=f"btn:{low}:{idx}",
            label=label,
            value="",
            kind=VirtualItemKind.TAB if is_tab else VirtualItemKind.BUTTON,
            enabled=btn.enabled,
            checked=tab_checked,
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

    # 2. Settings list scrollbar buttons (centered panel coords, consumed BEFORE DLC/row pairing)
    scroll_items: list[VirtualItem] = []
    scroll_up: RawWidgetNode | None = None
    scroll_dn: RawWidgetNode | None = None
    for w in in_bounds:
        if id(w) in consumed or w.kind != WidgetKind.BUTTON or w.text.strip():
            continue
        p = _pt(w)
        if p is None or not (right_max_x <= p[0] <= scroll_max_x):
            continue
        if p[1] < panel_cy - int(150 * scale_y):
            scroll_up = w
            consumed.add(id(w))
        elif p[1] > panel_cy + int(150 * scale_y):
            scroll_dn = w
            consumed.add(id(w))

    list_top = _pt(scroll_up)[1] if (scroll_up is not None and _pt(scroll_up) is not None) else int(panel_cy - 258 * scale_y)  # type: ignore[index]
    list_bottom = (
        (_pt(scroll_dn)[1] + int(20 * scale_y))  # type: ignore[index]
        if (scroll_dn is not None and _pt(scroll_dn) is not None)
        else int(panel_cy + 274 * scale_y + 20 * scale_y)
    )
    scroll_x = int(panel_cx + 280 * scale_x)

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

    # Ignore central backdrop button (panel_cx, panel_cy) and right-edge DLC buttons
    # (only suppress DLC buttons if they do NOT have a shape/precursor label immediately above)
    pane_lbl_pts = [
        _pt(t)
        for t in in_bounds
        if t.kind == WidgetKind.TEXT and not _is_noise_text(t.text) and _pt(t) is not None
    ]
    for w in in_bounds:
        if id(w) in consumed or w.kind != WidgetKind.BUTTON or w.text.strip():
            continue
        p = _pt(w)
        if p is None:
            consumed.add(id(w))
            continue
        if abs(p[0] - panel_cx) <= int(20 * scale_x) and abs(p[1] - panel_cy) <= int(20 * scale_y):
            consumed.add(id(w))
        elif abs(p[0] - dlc_x1) <= dlc_tol or abs(p[0] - dlc_x2) <= dlc_tol:
            has_lbl_above = any(
                abs(p[0] - tp[0]) <= int(24 * scale_x) and int(10 * scale_y) <= (p[1] - tp[1]) <= int(48 * scale_y)
                for tp in pane_lbl_pts
                if tp is not None
            )
            if not has_lbl_above:
                consumed.add(id(w))

    # 3. Pair icon-picker buttons (Galaxy Shape & Precursors)
    shape_items: list[VirtualItem] = []
    precursor_items: list[VirtualItem] = []
    right_pane_btns = [
        w
        for w in in_bounds
        if id(w) not in consumed and w.kind == WidgetKind.BUTTON and not w.text.strip()
        and (_pt(w) is not None and right_min_x <= _pt(w)[0] < right_max_x)  # type: ignore[index]
    ]
    right_pane_txts = [
        w
        for w in in_bounds
        if id(w) not in consumed and w.kind == WidgetKind.TEXT and not _is_noise_text(w.text)
        and (_pt(w) is not None and right_min_x <= _pt(w)[0] < right_max_x)  # type: ignore[index]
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
            if dx <= int(24 * scale_x) and int(10 * scale_y) <= dy <= int(48 * scale_y):
                score = dx + dy
                if score < best_score:
                    best_score = score
                    best_txt = t
        if best_txt is not None:
            lbl = best_txt.text.strip()
            is_precursor = (
                precursor_y is not None
                and bp[1] > precursor_y
                and (game_len_y is None or bp[1] < game_len_y)
            )
            clipped, scroll_pt, scroll_dir = _clip_info(bp[1], list_top, list_bottom, scroll_x)
            if is_precursor:
                precursor_items.append(
                    VirtualItem(
                        item_id=f"gs:precursor:{_slugify(lbl)}",
                        label=lbl,
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=btn.enabled,
                        checked=None,
                        focused=btn.focused,
                        section=sec_precursors,
                        target_point=btn.rect.client_center if btn.rect is not None else None,
                        raw_path=btn.container_path,
                        clipped=clipped,
                        scroll_container_point=scroll_pt,
                        scroll_direction=scroll_dir,
                    )
                )
            else:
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
                        clipped=clipped,
                        scroll_container_point=scroll_pt,
                        scroll_direction=scroll_dir,
                    )
                )
            consumed.add(id(btn))
            consumed.add(id(best_txt))

    # 4. Pair horizontal settings rows in right pane (SPIN_OPTION + CHECKBOX, no upper Y cap)
    row_candidates = [
        w
        for w in in_bounds
        if id(w) not in consumed
        and w.kind in (WidgetKind.TEXT, WidgetKind.BUTTON, WidgetKind.CHECKBOX)
        and (
            _pt(w) is not None
            and right_min_x <= _pt(w)[0] < right_max_x  # type: ignore[index]
            and _pt(w)[1] >= row_min_y  # type: ignore[index]
        )
        and not (w.kind == WidgetKind.TEXT and _is_noise_text(w.text))
    ]
    rows: list[list[RawWidgetNode]] = []
    for w in sorted(row_candidates, key=_sort_pos):
        wy = _pt(w)[1]  # type: ignore[index]
        placed = False
        for row in rows:
            ry = _pt(row[0])[1]  # type: ignore[index]
            if abs(wy - ry) <= int(12 * scale_y):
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

        row_y = _pt(row[0])[1]  # type: ignore[index]
        clipped, scroll_pt, scroll_dir = _clip_info(row_y, list_top, list_bottom, scroll_x)

        # Identify row label vs value text
        label_node: RawWidgetNode | None = None
        val_parts: list[str] = []
        non_header_txts = [t for t in r_txts if t.text.strip().lower() not in _SECTION_HEADERS]
        if non_header_txts:
            in_lbl_col = [
                t
                for t in non_header_txts
                if _pt(t) is not None and lbl_col_min_x <= _pt(t)[0] <= lbl_col_max_x  # type: ignore[index]
            ]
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

        # Match prev/next pair on the row (delta x >= 100*scale_x)
        left_btn: RawWidgetNode | None = None
        right_btn: RawWidgetNode | None = None
        sorted_btns = sorted((b for b in r_btns if _pt(b) is not None), key=lambda b: _pt(b)[0])  # type: ignore[index]
        if len(sorted_btns) >= 2:
            b0 = sorted_btns[0]
            b1 = sorted_btns[-1]
            if (_pt(b1)[0] - _pt(b0)[0]) >= int(100 * scale_x):  # type: ignore[index]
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
                    clipped=clipped,
                    scroll_container_point=scroll_pt,
                    scroll_direction=scroll_dir,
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
                        clipped=clipped,
                        scroll_container_point=scroll_pt,
                        scroll_direction=scroll_dir,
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
                        clipped=clipped,
                        scroll_container_point=scroll_pt,
                        scroll_direction=scroll_dir,
                    )
                )
                consumed.add(id(chk))
            for t in r_txts:
                consumed.add(id(t))
            row_idx += 1

    # Fallback: label any remaining unpaired checkbox by nearest text within 20*scale_y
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
                and _pt(t) is not None and abs(_pt(t)[1] - cp[1]) <= int(20 * scale_y)  # type: ignore[index]
                and t.text.strip().lower() not in _SECTION_HEADERS
            ]
            if near:
                near.sort(key=lambda t: abs(_pt(t)[0] - cp[0]))  # type: ignore[index]
                lbl = near[0].text.strip()
        if not lbl:
            lbl = tr("Opzione", "Option")
        clipped, scroll_pt, scroll_dir = _clip_info(cp[1], list_top, list_bottom, scroll_x) if cp else (False, None, 0)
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
                clipped=clipped,
                scroll_container_point=scroll_pt,
                scroll_direction=scroll_dir,
            )
        )
        consumed.add(id(chk))
        row_idx += 1

    # 5. Selected empire summary (left panel: x < panel_cx - 90*scale_x)
    empire_items: list[VirtualItem] = []
    seen_emp: set[str] = set()
    for idx, t in enumerate(sorted(in_bounds, key=_sort_pos)):
        if id(t) in consumed or t.kind != WidgetKind.TEXT or _is_noise_text(t.text):
            continue
        tp = _pt(t)
        if tp is None or tp[0] >= emp_summary_max_x:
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

    items = tabs + setting_items + shape_items + precursor_items + scroll_items + empire_items + actions
    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)

    subtitle = (
        tr("Dettagli Partita — Impostazioni Avanzate", "Game Details — Advanced Settings")
        if is_adv_active
        else tr("Dettagli Partita e Galassia", "Game and Galaxy Details")
    )

    return VirtualView(
        view_id="game_setup",
        title=tr("Nuova Partita", "New Game"),
        subtitle=subtitle,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
        focus_key="game_setup:galaxy",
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

    vis = [
        w
        for w in win.widgets
        if w.visible
        and not w.covered
        and not (
            w.kind in (WidgetKind.TEXT, WidgetKind.BUTTON)
            and w.text.strip().lower() in _STALE_FRONTEND_TEXTS
        )
    ]
    texts = [w for w in vis if w.kind == WidgetKind.TEXT and not _is_noise_text(w.text)]
    buttons = [w for w in vis if w.kind == WidgetKind.BUTTON and w.text.strip()]
    checkboxes = [w for w in vis if w.kind == WidgetKind.CHECKBOX]
    editboxes = [w for w in vis if w.kind == WidgetKind.EDITBOX]

    low_texts = {t.text.strip().lower() for t in texts}
    low_btns = {b.text.strip().lower() for b in buttons}
    is_galaxy_page = (
        any("dettagli partita" in t or "game details" in t for t in low_texts)
        or any(b in ("gioca", "play") for b in low_btns)
        or any(k in b for b in low_btns for k in ("impostazioni generali", "general settings"))
    )

    if is_galaxy_page:
        return _build_galaxy_details_view(snapshot, vis)

    vp_w, vp_h, _panel_cx, panel_cy, scale_x, scale_y = _viewport_metrics(snapshot)
    # select_empire_design.gui is UPPER_LEFT anchored (width clamped 200..280, margin_bottom=130)
    left_sb_min_x = int(190 * scale_x)
    left_sb_max_x = int(315 * scale_x)

    sec_tabs = tr("Schede", "Tabs")
    sec_actions = tr("Azioni", "Actions")
    sec_options = tr("Opzioni", "Options")
    sec_emp_list = tr("Seleziona Impero", "Select Empire")
    sec_empires = tr("Dettagli Impero", "Empire Details")
    sec_scroll = tr("Scorrimento Lista", "Scroll List")

    action_items: list[VirtualItem] = []
    for idx, btn in enumerate(sorted(buttons, key=_sort_pos)):
        label = btn.text.strip()
        if label.lower() in _STALE_FRONTEND_TEXTS:
            continue
        is_tab = any(k in label.lower() for k in ("impostazioni generali", "impostazioni avanzate", "general settings", "advanced settings"))
        action_items.append(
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

    opt_items: list[VirtualItem] = []
    for idx, chk in enumerate(sorted(checkboxes, key=_sort_pos)):
        opt_items.append(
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
        opt_items.append(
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

    # Detect left empire list scrollbar buttons
    emp_scroll_up: RawWidgetNode | None = None
    emp_scroll_dn: RawWidgetNode | None = None
    scroll_items: list[VirtualItem] = []
    for w in vis:
        if w.kind != WidgetKind.BUTTON or w.text.strip():
            continue
        p = _pt(w)
        if p is None or not (left_sb_min_x <= p[0] <= left_sb_max_x):
            continue
        if p[1] < panel_cy - int(150 * scale_y):
            emp_scroll_up = w
        elif p[1] > panel_cy + int(150 * scale_y):
            emp_scroll_dn = w

    sb_x = _pt(emp_scroll_dn)[0] if (emp_scroll_dn is not None and _pt(emp_scroll_dn) is not None) else (
        _pt(emp_scroll_up)[0] if (emp_scroll_up is not None and _pt(emp_scroll_up) is not None) else None  # type: ignore[index]
    )
    if sb_x is not None:
        left_list_max_x = sb_x - int(5 * scale_x)
    else:
        left_list_max_x = min(int(290 * scale_x), max(int(200 * scale_x), int(vp_w * 0.2)))

    list_top = (
        (_pt(emp_scroll_up)[1] + int(18 * scale_y))  # type: ignore[index]
        if (emp_scroll_up is not None and _pt(emp_scroll_up) is not None)
        else int(50 * scale_y)
    )
    list_bottom = (
        _pt(emp_scroll_dn)[1]  # type: ignore[index]
        if (emp_scroll_dn is not None and _pt(emp_scroll_dn) is not None)
        else (vp_h - int(130 * scale_y))
    )
    scroll_x = max(1, left_list_max_x // 2)

    if emp_scroll_up is not None:
        scroll_items.append(
            VirtualItem(
                item_id="gs:emp_scroll:up",
                label=tr("Scorri Imperi Su", "Scroll Empires Up"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=emp_scroll_up.enabled,
                checked=None,
                focused=emp_scroll_up.focused,
                section=sec_scroll,
                target_point=emp_scroll_up.rect.client_center if emp_scroll_up.rect is not None else None,
                raw_path=emp_scroll_up.container_path,
            )
        )
    if emp_scroll_dn is not None:
        scroll_items.append(
            VirtualItem(
                item_id="gs:emp_scroll:down",
                label=tr("Scorri Imperi Giù", "Scroll Empires Down"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=emp_scroll_dn.enabled,
                checked=None,
                focused=emp_scroll_dn.focused,
                section=sec_scroll,
                target_point=emp_scroll_dn.rect.client_center if emp_scroll_dn.rect is not None else None,
                raw_path=emp_scroll_dn.container_path,
            )
        )

    # Separate left empire list texts (including special Casuale / Crea Nuovo BEFORE Y-grouping)
    special_items: list[VirtualItem] = []
    left_emp_nodes: list[RawWidgetNode] = []
    right_txt_nodes: list[RawWidgetNode] = []

    for txt in sorted(texts, key=_sort_pos):
        if _is_offscreen(txt, vp_w - int(5 * scale_x)):
            continue
        cleaned = txt.text.strip()
        low = cleaned.lower()
        if low in _STALE_FRONTEND_TEXTS:
            continue
        tp = _pt(txt)
        if tp is not None and tp[0] < left_list_max_x:
            if low in _EMP_HEADERS:
                continue
            if low in _EMP_SPECIAL_BTNS:
                special_items.append(
                    VirtualItem(
                        item_id=f"gs:emp_special:{_slugify(cleaned)}",
                        label=cleaned,
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=True,
                        checked=None,
                        focused=False,
                        section=sec_emp_list,
                        target_point=txt.rect.client_center if txt.rect is not None else None,
                        raw_path=txt.container_path,
                    )
                )
            else:
                left_emp_nodes.append(txt)
        else:
            right_txt_nodes.append(txt)

    # Group left empire triples by vertical proximity (<= 8 * scale_y) into clickable BUTTONs
    emp_groups: list[list[RawWidgetNode]] = []
    for node in sorted(left_emp_nodes, key=_sort_pos):
        ny = _pt(node)[1]  # type: ignore[index]
        placed = False
        for grp in emp_groups:
            gy = _pt(grp[0])[1]  # type: ignore[index]
            if abs(ny - gy) <= int(8 * scale_y):
                grp.append(node)
                placed = True
                break
        if not placed:
            emp_groups.append([node])

    empire_btn_items: list[VirtualItem] = []
    for eidx, grp in enumerate(emp_groups):
        parts: list[str] = []
        for gnode in grp:
            gt = gnode.text.strip()
            if gt and gt not in parts:
                parts.append(gt)
        if not parts:
            continue
        gy = _pt(grp[0])[1]  # type: ignore[index]
        gx = _pt(grp[0])[0]  # type: ignore[index]
        clipped, scroll_pt, scroll_dir = _clip_info(gy, list_top, list_bottom, max(gx, scroll_x))
        empire_btn_items.append(
            VirtualItem(
                item_id=f"gs:empire:{eidx}:{_slugify(parts[0])}",
                label=", ".join(parts),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_emp_list,
                target_point=grp[0].rect.client_center if grp[0].rect is not None else None,
                raw_path=grp[0].container_path,
                clipped=clipped,
                scroll_container_point=scroll_pt,
                scroll_direction=scroll_dir,
                hint=tr("Invio seleziona questo impero; Ctrl Invio prosegue alla configurazione galassia.", "Enter selects this empire; Ctrl Enter advances to galaxy setup."),
            )
        )

    # Right-side details texts (dedup only inside right panel, never suppressing left empire list!)
    detail_items: list[VirtualItem] = []
    seen_txt: set[str] = set()
    for idx, txt in enumerate(right_txt_nodes):
        cleaned = txt.text.strip()
        if cleaned in seen_txt:
            continue
        seen_txt.add(cleaned)
        detail_items.append(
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

    items = action_items + opt_items + special_items + empire_btn_items + scroll_items + detail_items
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
        focus_key="game_setup:empires",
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
