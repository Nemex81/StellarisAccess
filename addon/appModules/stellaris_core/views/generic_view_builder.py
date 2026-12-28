"""AST-pure structured row-aware builder for generic windows and shared Lotto 10 views."""

from __future__ import annotations

from dataclasses import replace
import re
from typing import Iterable

from ..i18n import tr
from ..models import RawWidgetNode, ScreenPoint, WidgetKind, WindowSnapshot
from ..widget_labels import is_decorative_widget, resolve_widget_label
from .models import VirtualItem, VirtualItemKind, VirtualView

_ROW_GROUP_RE = re.compile(r"^(.*/(?:row_\d+|expanded))(?:/|$)", re.I)
_WS_RE = re.compile(r"\s+")
_INLINE_ICON_RE = re.compile(
    r"(?:\|\d+\s+|\b(?:influence|unity|edict_fund|military_power|diplomacy_weight)\s+(?=[0-9+\-]))",
    re.I,
)

_CLOSE_NAMES: frozenset[str] = frozenset(
    {
        "close",
        "close_button",
        "leader_pool_close",
        "cancel",
        "cancel_button",
        "back",
        "back_button",
        "hide",
    }
)
_CLOSE_LABELS_IT: frozenset[str] = frozenset(
    {"chiudi", "annulla", "close", "cancel", "indietro", "back"}
)


def clip_kwargs(node: RawWidgetNode | None) -> dict[str, object]:
    """Extract scroll/clipping metadata for any VirtualItem constructor."""
    if node is None:
        return {}
    return {
        "clipped": bool(node.clipped),
        "scroll_container_point": node.scroll_container_point,
        "scroll_direction": int(node.scroll_direction),
    }


def clean_inline(value: str) -> str:
    txt = _WS_RE.sub(" ", (value or "").replace("\xa0", " ")).strip()
    return _INLINE_ICON_RE.sub("", txt).strip()


def sort_by_pos(w: RawWidgetNode) -> tuple[int, int]:
    if w.rect is not None and w.rect.client_center is not None:
        return (int(w.rect.client_center.y), int(w.rect.client_center.x))
    return (9999, 9999)


def pair_adjustable_controls(
    widgets: list[RawWidgetNode],
) -> tuple[dict[int, tuple[RawWidgetNode | None, RawWidgetNode | None]], set[int]]:
    """Pair SPINNER/SCROLLBAR widgets with their child {name}_prev and {name}_next buttons."""
    by_parent_and_name: dict[tuple[str, str], RawWidgetNode] = {}
    for w in widgets:
        if w.kind == WidgetKind.BUTTON:
            by_parent_and_name[(w.container_path.rsplit("/", 1)[0], w.name.lower())] = w
            by_parent_and_name[(w.container_path, w.name.lower())] = w

    pairs: dict[int, tuple[RawWidgetNode | None, RawWidgetNode | None]] = {}
    consumed_addrs: set[int] = set()
    for w in widgets:
        if w.kind not in (WidgetKind.SPINNER, WidgetKind.SCROLLBAR):
            continue
        nl = w.name.lower()
        p_dir = w.container_path.rsplit("/", 1)[0]
        prev_btn = (
            by_parent_and_name.get((w.container_path, f"{nl}_prev"))
            or by_parent_and_name.get((p_dir, f"{nl}_prev"))
            or by_parent_and_name.get((w.container_path, "prev"))
            or by_parent_and_name.get((w.container_path, "left"))
        )
        next_btn = (
            by_parent_and_name.get((w.container_path, f"{nl}_next"))
            or by_parent_and_name.get((p_dir, f"{nl}_next"))
            or by_parent_and_name.get((w.container_path, "next"))
            or by_parent_and_name.get((w.container_path, "right"))
        )
        if prev_btn is not None:
            consumed_addrs.add(prev_btn.address)
        if next_btn is not None:
            consumed_addrs.add(next_btn.address)
        pairs[w.address] = (prev_btn, next_btn)
    return pairs, consumed_addrs


def _row_context_text(group: list[RawWidgetNode]) -> str:
    texts: list[str] = []
    seen: set[str] = set()
    for w in sorted(group, key=sort_by_pos):
        if w.kind == WidgetKind.TEXT:
            t = clean_inline(w.text)
            if t and t not in seen:
                seen.add(t)
                texts.append(t)
    return ", ".join(texts[:3])


def _emit_control_item(
    w: RawWidgetNode,
    *,
    item_id: str,
    label: str,
    section: str,
    adj_pairs: dict[int, tuple[RawWidgetNode | None, RawWidgetNode | None]],
    row_clip_node: RawWidgetNode | None = None,
) -> VirtualItem:
    tp: ScreenPoint | None = w.rect.client_center if w.rect is not None else None
    ck = clip_kwargs(w if w.clipped or w.scroll_container_point is not None else row_clip_node)
    if w.kind == WidgetKind.EDITBOX:
        return VirtualItem(
            item_id=item_id,
            label=label,
            value=clean_inline(w.text),
            kind=VirtualItemKind.EDITBOX,
            enabled=bool(w.enabled),
            checked=None,
            focused=bool(w.focused),
            section=section,
            target_point=tp,
            raw_path=w.container_path,
            **ck,
        )
    if w.kind == WidgetKind.CHECKBOX:
        return VirtualItem(
            item_id=item_id,
            label=label,
            value="",
            kind=VirtualItemKind.CHECKBOX,
            enabled=bool(w.enabled),
            checked=w.checked,
            focused=bool(w.focused),
            section=section,
            target_point=tp,
            raw_path=w.container_path,
            **ck,
        )
    if w.kind in (WidgetKind.SPINNER, WidgetKind.SCROLLBAR):
        prev_btn, next_btn = adj_pairs.get(w.address, (None, None))
        prev_pt = prev_btn.rect.client_center if (prev_btn is not None and prev_btn.rect is not None) else None
        next_pt = next_btn.rect.client_center if (next_btn is not None and next_btn.rect is not None) else None
        prev_en = bool(prev_btn.enabled and not prev_btn.covered) if prev_btn is not None else False
        next_en = bool(next_btn.enabled and not next_btn.covered) if next_btn is not None else False
        kind = VirtualItemKind.SPIN_OPTION if w.kind == WidgetKind.SPINNER else VirtualItemKind.SLIDER
        return VirtualItem(
            item_id=item_id,
            label=label,
            value=clean_inline(w.text),
            kind=kind,
            enabled=bool(prev_en or next_en or (w.enabled and tp is not None)),
            checked=None,
            focused=bool(w.focused),
            section=section,
            target_point=next_pt or prev_pt or tp,
            prev_point=prev_pt,
            next_point=next_pt,
            prev_enabled=prev_en,
            next_enabled=next_en,
            raw_path=w.container_path,
            **ck,
        )
    if w.kind == WidgetKind.DROPDOWN:
        val_txt = clean_inline(w.text)
        en = bool(w.enabled and tp is not None)
        return VirtualItem(
            item_id=item_id,
            label=label,
            value=val_txt,
            kind=VirtualItemKind.BUTTON,
            enabled=en,
            checked=None,
            focused=bool(w.focused),
            section=section,
            target_point=tp,
            raw_path=w.container_path,
            announce_value=bool(val_txt),
            hint=tr("Invio apre o seleziona un valore dall'elenco.", "Enter opens or selects a value from this list.") if (en and not ck.get("clipped")) else "",
            **ck,
        )
    is_checkbox_btn = w.checked is not None and "checkbox" in (w.sprite_name or "").lower()
    return VirtualItem(
        item_id=item_id,
        label=label,
        value="",
        kind=VirtualItemKind.CHECKBOX if is_checkbox_btn else VirtualItemKind.BUTTON,
        enabled=bool(w.enabled),
        checked=w.checked,
        focused=bool(w.focused),
        section=section,
        target_point=tp,
        raw_path=w.container_path,
        **ck,
    )


_DESTR_TOKENS: tuple[str, ...] = (
    "elimina", "delete", "distruggi", "destroy", "sciogli", "disband",
    "cancella", "demolisci", "demolish", "congeda", "dismiss",
    "arrenditi", "surrender", "resign", "cull",
)


def enrich_generic_items_hints(items: list[VirtualItem]) -> list[VirtualItem]:
    """Attach safe bilingual hints and announce_value flags without masking disabled/clipped/destructive items."""
    out: list[VirtualItem] = []
    for it in items:
        upd: dict[str, object] = {}
        if (
            it.kind == VirtualItemKind.BUTTON
            and it.value
            and not it.announce_value
            and not it.item_id.startswith(("empire:", "discoveries:relic:", "edicts:policy"))
            and it.item_id != "discoveries:action:close"
        ):
            upd["announce_value"] = True
        low_l = it.label.lower()
        low_id = it.item_id.lower()
        is_destr = any(t in low_l for t in _DESTR_TOKENS) or any(
            t in low_id for t in ("disband", "delete", "dismiss", "surrender", "cull")
        )
        if not it.hint and it.enabled and not it.clipped and not is_destr:
            if it.kind == VirtualItemKind.TAB:
                upd["hint"] = tr("Invio apre questa scheda.", "Enter opens this tab.")
            elif it.kind == VirtualItemKind.CHECKBOX:
                upd["hint"] = tr("Invio o Spazio attiva o disattiva questa opzione.", "Enter or Space toggles this option.")
            elif it.kind == VirtualItemKind.EDITBOX:
                upd["hint"] = tr("Campo modificabile: Invio entra in modifica testo.", "Editable field: Enter starts text editing.")
            elif it.kind in (VirtualItemKind.SPIN_OPTION, VirtualItemKind.SLIDER):
                upd["hint"] = tr("Freccia Sinistra diminuisce, Freccia Destra aumenta.", "Left Arrow decreases, Right Arrow increases.")
            elif it.kind == VirtualItemKind.BUTTON:
                if it.item_id == "generic:action:close" or it.item_id.endswith((":action:close", ":side:close", ":close")):
                    upd["hint"] = tr("Chiude questa finestra o pannello (Escape).", "Closes this window or panel (Escape).")
                elif ":dd:" in it.item_id or (":row:" in it.item_id and "dropdown" in (it.raw_path or "").lower()):
                    upd["hint"] = tr("Invio apre o seleziona un valore dall'elenco.", "Enter opens or selects a value from this list.")
                else:
                    upd["hint"] = tr("Invio attiva questo controllo.", "Enter activates this control.")
        out.append(replace(it, **upd) if upd else it)
    return out


def build_structured_items(
    vis: list[RawWidgetNode],
    *,
    prefix: str,
    exclude_names: Iterable[str] = (),
    section_edit: str | None = None,
    section_ctrl: str | None = None,
    section_rows: str | None = None,
    section_text: str | None = None,
    assign_generic_close: bool = False,
    max_items: int = 240,
    info_first: bool = False,
) -> list[VirtualItem]:
    """Build coherent row-grouped items exposing every interactive Clausewitz widget type."""
    if section_edit is None:
        section_edit = tr("Campi di Testo", "Text Fields")
    if section_ctrl is None:
        section_ctrl = tr("Controlli e Azioni", "Controls and Actions")
    if section_rows is None:
        section_rows = tr("Elenco", "List")
    if section_text is None:
        section_text = tr("Informazioni", "Information")
    excl = {n.lower() for n in exclude_names}
    filtered = [
        w
        for w in vis
        if w.name.lower() not in excl and not is_decorative_widget(w)
    ]
    adj_pairs, consumed_addrs = pair_adjustable_controls(filtered)

    # Separate list/grid rows and expanded dropdown options from loose top-level controls.
    groups: dict[str, list[RawWidgetNode]] = {}
    loose: list[RawWidgetNode] = []
    for w in filtered:
        if w.address in consumed_addrs:
            continue
        m = _ROW_GROUP_RE.match(w.container_path)
        if m:
            groups.setdefault(m.group(1), []).append(w)
        else:
            loose.append(w)

    edit_items: list[VirtualItem] = []
    ctrl_items: list[VirtualItem] = []
    row_items: list[VirtualItem] = []
    info_items: list[VirtualItem] = []
    seen_texts: set[str] = set()
    btn_fb_idx = 0
    close_assigned = False

    for idx, w in enumerate(sorted(loose, key=sort_by_pos)):
        if len(edit_items) + len(ctrl_items) >= max_items:
            break
        if w.kind == WidgetKind.EDITBOX:
            label = resolve_widget_label(w, fallback_index=len(edit_items) + 1)
            edit_items.append(
                _emit_control_item(
                    w,
                    item_id=f"{prefix}:edit:{idx}:{w.name}",
                    label=label,
                    section=section_edit,
                    adj_pairs=adj_pairs,
                )
            )
        elif w.kind in (
            WidgetKind.BUTTON,
            WidgetKind.CHECKBOX,
            WidgetKind.SPINNER,
            WidgetKind.SCROLLBAR,
            WidgetKind.DROPDOWN,
        ):
            if w.kind == WidgetKind.BUTTON:
                btn_fb_idx += 1
                fb = btn_fb_idx
            else:
                fb = len(ctrl_items) + 1
            label = resolve_widget_label(w, fallback_index=fb)
            name_low = w.name.strip().lower()
            lbl_low = label.lower()
            is_close = (
                assign_generic_close
                and not close_assigned
                and w.kind == WidgetKind.BUTTON
                and (name_low in _CLOSE_NAMES or lbl_low in _CLOSE_LABELS_IT)
            )
            if is_close:
                close_assigned = True
                iid = "generic:action:close"
            else:
                kind_tag = {
                    WidgetKind.BUTTON: "btn",
                    WidgetKind.CHECKBOX: "chk",
                    WidgetKind.SPINNER: "spin",
                    WidgetKind.SCROLLBAR: "slider",
                    WidgetKind.DROPDOWN: "dd",
                }.get(w.kind, "ctrl")
                iid = f"{prefix}:{kind_tag}:{idx}:{w.name}"
            ctrl_items.append(
                _emit_control_item(
                    w,
                    item_id=iid,
                    label=label,
                    section=section_ctrl,
                    adj_pairs=adj_pairs,
                )
            )
        elif w.kind == WidgetKind.TEXT:
            cleaned = clean_inline(w.text)
            if not cleaned or cleaned in seen_texts:
                continue
            seen_texts.add(cleaned)
            info_items.append(
                VirtualItem(
                    item_id=f"{prefix}:txt:{idx}:{w.name}",
                    label=cleaned,
                    value="",
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=section_text,
                    target_point=None,
                    raw_path=w.container_path,
                    **clip_kwargs(w),
                )
            )

    # Row-grouped list/grid entries and expanded dropdown menus.
    for g_idx, g_path in enumerate(sorted(groups, key=lambda gp: min(sort_by_pos(x) for x in groups[gp]))):
        if len(edit_items) + len(ctrl_items) + len(row_items) >= max_items:
            break
        group = sorted(groups[g_path], key=sort_by_pos)
        is_expanded_dd = g_path.lower().endswith("/expanded")
        sec = tr("Opzioni Menu a Tendina", "Dropdown Options") if is_expanded_dd else section_rows
        row_clip_node = next((x for x in group if x.clipped or x.scroll_container_point is not None), None)
        ctx = _row_context_text(group)
        ctrls = [
            x
            for x in group
            if x.kind
            in (
                WidgetKind.BUTTON,
                WidgetKind.CHECKBOX,
                WidgetKind.EDITBOX,
                WidgetKind.SPINNER,
                WidgetKind.SCROLLBAR,
                WidgetKind.DROPDOWN,
            )
        ]
        if not ctrls:
            if ctx and ctx not in seen_texts:
                seen_texts.add(ctx)
                # First Contact / Archaeology / Astral Rift option rows use a container background sprite
                # (GFX_button_light) instead of a child buttonType; promote their positioned text to a clickable BUTTON.
                is_opt_box_row = "/options_box/" in g_path.lower()
                opt_node = next(
                    (
                        x
                        for x in group
                        if x.kind == WidgetKind.TEXT
                        and clean_inline(x.text)
                        and x.rect is not None
                        and x.rect.client_center is not None
                    ),
                    None,
                ) if is_opt_box_row else None
                if opt_node is not None and opt_node.rect is not None and opt_node.rect.client_center is not None:
                    row_items.append(
                        VirtualItem(
                            item_id=f"{prefix}:rowbtn:{g_idx}:option",
                            label=clean_inline(opt_node.text),
                            value="",
                            kind=VirtualItemKind.BUTTON,
                            enabled=True,
                            checked=None,
                            focused=bool(opt_node.focused),
                            section=sec,
                            target_point=opt_node.rect.client_center,
                            raw_path=g_path,
                            hint=tr("Invio sceglie questa opzione.", "Enter chooses this option."),
                            **clip_kwargs(row_clip_node),
                        )
                    )
                else:
                    row_items.append(
                        VirtualItem(
                            item_id=f"{prefix}:rowtxt:{g_idx}",
                            label=ctx,
                            value="",
                            kind=VirtualItemKind.TEXT,
                            enabled=True,
                            checked=None,
                            focused=False,
                            section=sec,
                            target_point=None,
                            raw_path=g_path,
                            **clip_kwargs(row_clip_node),
                        )
                    )
            continue
        for c_idx, c in enumerate(ctrls):
            if len(edit_items) + len(ctrl_items) + len(row_items) >= max_items:
                break
            own_lbl = resolve_widget_label(c, fallback_index=c_idx + 1)
            # Combine row text with control action label so icon-only buttons carry full context.
            if ctx and c.kind == WidgetKind.BUTTON and (not c.text.strip() or c.name.lower() in ("bg", "background", "tile", "button", "select_button", "option_button")):
                label = ctx if c.name.lower() in ("bg", "background", "tile", "button", "select_button", "option_button") else f"{ctx}, {own_lbl}"
            elif ctx and c.kind in (WidgetKind.CHECKBOX, WidgetKind.SPINNER, WidgetKind.SCROLLBAR, WidgetKind.EDITBOX):
                label = ctx if not clean_inline(c.text) else f"{ctx}, {own_lbl}"
            else:
                label = own_lbl
            if (
                c.kind == WidgetKind.BUTTON
                and c.name.strip().lower() in ("delete", "delete_button", "remove_button")
                and not any(tok in label.lower() for tok in (*_DESTR_TOKENS, "rimuovi", "remove"))
            ):
                label = f"{tr('Elimina', 'Delete')}: {label}"
            emitted = _emit_control_item(
                c,
                item_id=f"{prefix}:row:{g_idx}:{c_idx}:{c.name}",
                label=label,
                section=sec,
                adj_pairs=adj_pairs,
                row_clip_node=row_clip_node,
            )
            if is_expanded_dd and emitted.kind == VirtualItemKind.BUTTON and emitted.enabled and not emitted.clipped and not emitted.hint and not any(t in emitted.label.lower() for t in _DESTR_TOKENS):
                emitted = replace(
                    emitted,
                    hint=tr("Invio seleziona questa opzione del menu a tendina.", "Enter selects this dropdown option."),
                )
            row_items.append(emitted)

    dd_sec_lbl = tr("Opzioni Menu a Tendina", "Dropdown Options")
    dd_opt_items = [i for i in row_items if i.section == dd_sec_lbl]
    regular_row_items = [i for i in row_items if i.section != dd_sec_lbl]
    if info_first:
        return dd_opt_items + info_items + edit_items + ctrl_items + regular_row_items
    return dd_opt_items + edit_items + ctrl_items + regular_row_items + info_items


def build_enhanced_generic_view(
    win: WindowSnapshot,
    window_titles_it: dict[str, str],
) -> VirtualView:
    """Build a row-grouped bilingual (IT/EN) virtual view for any unregistered or generic window."""
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items = enrich_generic_items_hints(
        build_structured_items(
            vis,
            prefix=win.name or "generic",
            section_edit=tr("Campi di Testo", "Text Fields"),
            section_ctrl=tr("Controlli e Azioni", "Controls and Actions"),
            section_rows=tr("Elenco", "List"),
            section_text=tr("Informazioni", "Information"),
            assign_generic_close=True,
            max_items=240,
        )
    )
    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    raw_title = (
        window_titles_it.get(win.name)
        or window_titles_it.get(win.source)
        or window_titles_it.get((win.template_name or "").replace("interface/", "").replace(".gui", "").strip())
    )
    if raw_title:
        title = raw_title
    elif (win.name or "").startswith("window_0x"):
        title = tr("Finestra", "Window")
    elif (win.name or "").startswith("frontend_view_"):
        title = tr("Schermata Menu", "Menu Screen")
    else:
        title = tr("Finestra di Gioco", "Game Window")
    dd_sec_lbl = tr("Opzioni Menu a Tendina", "Dropdown Options")
    has_dd = any(i.section == dd_sec_lbl for i in items)
    return VirtualView(
        view_id=win.name or "generic",
        title=title,
        subtitle="",
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
        focus_key=f"{win.name or 'generic'}:dropdown" if has_dd else "",
    )
