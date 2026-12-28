"""Virtualized NVDA-first view builder for Stellaris Outliner (outliner.gui)."""

from __future__ import annotations

import re

from ..i18n import tr
from ..models import ProbeSnapshot, RawWidgetNode, ScreenPoint, WidgetKind, WindowSnapshot
from .models import VirtualItem, VirtualItemKind, VirtualView

_PLACEHOLDER_VALUES: frozenset[str] = frozenset({"", "0", "?", "-1"})
_ROW_PREFIX_RE = re.compile(r"^(.*?/tab_\d+)(/.*)$", re.IGNORECASE)
_MIL_POWER_RE = re.compile(r"(?:\bmilitary_power\b\s*|^(?:potenza\s+militare|military\s+power)\s+)", re.IGNORECASE)
_ICON_PREFIX_RAW_RE = re.compile(r"^(?:sector_capital|capital|empire_capital)(?=[A-ZÀ-ÖØ-Ý])")
_ICON_PREFIX_LOC_RE = re.compile(
    r"^(?:capitale\s+di\s+settore|capitale\s+imperiale|capitale|sector\s+capital|empire\s+capital|capital)\s+(?=\S)",
    re.IGNORECASE,
)


def _clean_text(value: str) -> str:
    txt = (value or "").replace("\xa0", " ").strip()
    return re.sub(r"\s+", " ", txt)


def _clean_entity_name(value: str) -> str:
    txt = _clean_text(value)
    txt = _ICON_PREFIX_RAW_RE.sub("", txt).strip()
    txt = _ICON_PREFIX_LOC_RE.sub("", txt).strip()
    return txt


def _clean_power_value(value: str) -> str:
    txt = _clean_text(value)
    txt = _MIL_POWER_RE.sub("", txt).strip()
    return txt


def _slug(value: str) -> str:
    cleaned = _clean_entity_name(value).lower()
    cleaned = re.sub(r"[^a-z0-9àèéìòù]+", "_", cleaned)
    return cleaned.strip("_") or "item"


def _row_tuples(container_path: str) -> tuple[str, tuple[int, ...], str] | None:
    """Parse outliner/tab_N/list/row_A/.../leaf into (tab_prefix, row_indices, leaf)."""
    m = _ROW_PREFIX_RE.match(container_path)
    if not m:
        return None
    tab_prefix, rest = m.group(1), m.group(2)
    parts = [p for p in rest.split("/") if p]
    if not parts:
        return None
    leaf = parts[-1].lower()
    if parts[0].lower() != "list":
        return None
    rows: list[int] = []
    idx = 0
    while idx + 1 < len(parts) - 1:
        if parts[idx].lower() == "list" and parts[idx + 1].lower().startswith("row_"):
            try:
                rows.append(int(parts[idx + 1].split("_", 1)[1]))
            except ValueError:
                return None
            idx += 2
        else:
            break
    if not rows:
        return None
    # Skip nested container sub-lists (e.g. planet_status_container/planet_status_list)
    if idx < len(parts) - 1:
        return None
    return (tab_prefix, tuple(rows), leaf)


def _extract_point(node_map: dict[str, RawWidgetNode], preferred: tuple[str, ...]) -> ScreenPoint | None:
    for key in preferred:
        node = node_map.get(key)
        if node is not None and node.rect is not None and node.rect.client_center is not None:
            return node.rect.client_center
    for node in node_map.values():
        if node.rect is not None and node.rect.client_center is not None:
            return node.rect.client_center
    return None


def _text_val(node_map: dict[str, RawWidgetNode], key: str) -> str:
    node = node_map.get(key)
    if node is None or node.kind != WidgetKind.TEXT:
        return ""
    return _clean_text(node.text)


def _format_member_label(node_map: dict[str, RawWidgetNode]) -> tuple[str, str]:
    """Return (stable_entity_name, full_linear_nvda_label) for an outliner member row."""
    raw_name = (
        _text_val(node_map, "name")
        or _text_val(node_map, "situation_name")
        or _text_val(node_map, "subject_name")
        or _text_val(node_map, "title")
    )
    name = _clean_entity_name(raw_name)
    if not name or name in _PLACEHOLDER_VALUES:
        btn = node_map.get("background")
        if btn is not None and btn.text:
            name = _clean_entity_name(btn.text)
    if not name:
        return ("", "")

    parts: list[str] = [name]
    role = (
        _text_val(node_map, "colony_type")
        or _text_val(node_map, "type")
        or _text_val(node_map, "starbase_type")
        or _text_val(node_map, "shipyard_type")
        or _text_val(node_map, "construction_status")
    )
    if role and role not in _PLACEHOLDER_VALUES and role.lower() != name.lower():
        parts.append(role)

    power_raw = (
        _text_val(node_map, "offensive_power")
        or _text_val(node_map, "military_power")
        or _text_val(node_map, "army_power")
    )
    power = _clean_power_value(power_raw)
    if power and power not in _PLACEHOLDER_VALUES:
        parts.append(tr(f"potenza {power}", f"power {power}"))

    size_limit = _text_val(node_map, "size_limit")
    if size_limit and size_limit not in _PLACEHOLDER_VALUES:
        parts.append(tr(f"navi {size_limit}", f"ships {size_limit}"))

    loc = (
        _text_val(node_map, "star")
        or _text_val(node_map, "location")
        or _text_val(node_map, "system")
    )
    if loc and loc not in _PLACEHOLDER_VALUES and loc.lower() != name.lower():
        parts.append(tr(f"sistema {loc}", f"system {loc}"))

    for key, it_prefix, en_prefix in (
        ("colony_count", "colonie", "colonies"),
        ("num_pops", "popolazione", "pops"),
        ("approval_label", "approvazione", "approval"),
        ("influence_label", "influenza", "influence"),
        ("monthly_change", "mensile", "monthly"),
        ("gain_cost", "stato", "status"),
        ("stockpile_status", "scorte", "stockpile"),
    ):
        val = _text_val(node_map, key)
        if val and val not in _PLACEHOLDER_VALUES:
            parts.append(f"{tr(it_prefix, en_prefix)} {val}")

    return (name, ", ".join(parts))


def _unique_id(base: str, seen_counts: dict[str, int]) -> str:
    cnt = seen_counts.get(base, 0) + 1
    seen_counts[base] = cnt
    return base if cnt == 1 else f"{base}#{cnt}"


def _clip_meta(node_map: dict[str, RawWidgetNode]) -> tuple[bool, object | None, int]:
    for key in ("background", "name", "title", "star", "location", "amount"):
        nd = node_map.get(key)
        if nd is not None and nd.clipped:
            return (True, nd.scroll_container_point, nd.scroll_direction)
    for nd in node_map.values():
        if nd.clipped:
            return (True, nd.scroll_container_point, nd.scroll_direction)
    return (False, None, 0)


def _find_outliner_window(snapshot: ProbeSnapshot, window: WindowSnapshot | None) -> WindowSnapshot | None:
    if window is not None and (window.name == "outliner" or window.source == "outliner"):
        return window
    for w in snapshot.windows:
        if w.name == "outliner" or w.source == "outliner":
            return w
    return None


def build_outliner_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a linear, section-grouped virtual view of Stellaris Outliner."""
    win = _find_outliner_window(snapshot, window)
    if win is None:
        return VirtualView(
            view_id="outliner",
            title="Outliner",
            subtitle=tr("Non disponibile", "Unavailable"),
            sections=(),
            items=(),
            escape_closes=True,
        )

    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []
    seen_ids: dict[str, int] = {}

    sec_tabs = tr("Schede Outliner", "Outliner Tabs")
    sec_actions = tr("Azioni Outliner", "Outliner Actions")

    # 1. Optional Outliner tabs
    tab_btns = [
        w
        for w in vis
        if w.kind == WidgetKind.BUTTON and "/tabs/tab_btn_" in w.container_path.lower()
    ]
    tab_btns.sort(key=lambda w: (w.rect.client_center.x if (w.rect and w.rect.client_center) else 9999))

    active_tab_name = ""
    for w in vis:
        if w.kind == WidgetKind.TEXT and w.name.lower() == "tab_name" and _clean_text(w.text):
            active_tab_name = _clean_text(w.text)
            break

    if len(tab_btns) >= 2:
        for idx, btn in enumerate(tab_btns):
            tlabel = _clean_text(btn.text) or tr(f"Scheda {idx + 1}", f"Tab {idx + 1}")
            is_cur = bool(active_tab_name and tlabel.lower() == active_tab_name.lower())
            if is_cur:
                tlabel = tr(f"{tlabel}, attiva", f"{tlabel}, active")
            items.append(
                VirtualItem(
                    item_id=f"outliner:tab:{idx}",
                    label=tlabel,
                    value="",
                    kind=VirtualItemKind.TAB,
                    enabled=bool(btn.enabled),
                    checked=None,
                    focused=bool(btn.focused or is_cur),
                    section=sec_tabs,
                    target_point=btn.rect.client_center if btn.rect is not None else None,
                    raw_path=btn.container_path,
                )
            )

    # 2. Group row widgets by (row_index_tuple) -> {widget_name_low: RawWidgetNode}
    nodes_by_row: dict[tuple[int, ...], dict[str, RawWidgetNode]] = {}
    for w in vis:
        parsed = _row_tuples(w.container_path)
        if parsed is None:
            continue
        _tab_prefix, row_path, leaf = parsed
        if w.kind not in (WidgetKind.BUTTON, WidgetKind.TEXT):
            continue
        bucket = nodes_by_row.setdefault(row_path, {})
        if leaf not in bucket:
            bucket[leaf] = w

    cat_indices = sorted({rp[0] for rp in nodes_by_row if len(rp) >= 1})
    cat_count = 0
    member_count = 0

    for cat_idx in cat_indices:
        cat_map = nodes_by_row.get((cat_idx,), {})
        cat_title = _clean_entity_name(_text_val(cat_map, "title"))
        if not cat_title:
            btn = cat_map.get("background")
            cat_title = _clean_entity_name(btn.text) if btn else tr(f"Categoria {cat_idx + 1}", f"Category {cat_idx + 1}")
        cat_amount = _text_val(cat_map, "amount")
        cat_slug = _slug(cat_title)
        cat_pt = _extract_point(cat_map, ("background", "title", "amount"))
        child_rows = sorted(
            [rp for rp in nodes_by_row if len(rp) == 2 and rp[0] == cat_idx]
        )
        has_visible_children = bool(child_rows)
        try:
            amt_num = int(cat_amount) if cat_amount.isdigit() else -1
        except ValueError:
            amt_num = -1

        if has_visible_children:
            state_txt = tr("espansa", "expanded")
        elif amt_num > 0:
            state_txt = tr("compressa", "collapsed")
        else:
            state_txt = tr("vuota", "empty")
        count_part = f" ({cat_amount})" if cat_amount else ""
        header_label = f"{cat_title}{count_part}, {state_txt}"
        cat_count += 1

        c_clip, c_sp, c_dir = _clip_meta(cat_map)
        items.append(
            VirtualItem(
                item_id=_unique_id(f"outliner:cat:{cat_slug}", seen_ids),
                label=header_label,
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=cat_pt is not None,
                checked=None,
                focused=False,
                section=cat_title,
                target_point=cat_pt,
                raw_path=(cat_map.get("background") or cat_map.get("title")).container_path
                if (cat_map.get("background") or cat_map.get("title"))
                else "",
                clipped=c_clip,
                scroll_container_point=c_sp,
                scroll_direction=c_dir,
                hint=tr("Invio espande o comprime questa categoria.", "Enter expands or collapses this category."),
            )
        )

        for rp2 in child_rows:
            row2_map = nodes_by_row[rp2]
            grandchildren = sorted(
                [rp for rp in nodes_by_row if len(rp) == 3 and rp[0] == rp2[0] and rp[1] == rp2[1]]
            )
            is_sector_header = bool(
                ("sectors" in row2_map or "title" in row2_map) and "name" not in row2_map
            )
            if is_sector_header:
                sec_name = _clean_entity_name(_text_val(row2_map, "title")) or tr("Settore", "Sector")
                sec_amt = _text_val(row2_map, "amount")
                sec_state = tr("espanso", "expanded") if grandchildren else (tr("compresso", "collapsed") if sec_amt not in _PLACEHOLDER_VALUES else tr("vuoto", "empty"))
                sec_cnt = f" ({sec_amt})" if sec_amt else ""
                sec_pt = _extract_point(row2_map, ("background", "title", "amount", "sectors"))
                s_clip, s_sp, s_dir = _clip_meta(row2_map)
                items.append(
                    VirtualItem(
                        item_id=_unique_id(f"outliner:sector:{cat_slug}:{_slug(sec_name)}", seen_ids),
                        label=tr(f"Settore {sec_name}{sec_cnt}, {sec_state}", f"Sector {sec_name}{sec_cnt}, {sec_state}"),
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=sec_pt is not None,
                        checked=None,
                        focused=False,
                        section=cat_title,
                        target_point=sec_pt,
                        raw_path=(row2_map.get("background") or row2_map.get("title")).container_path
                        if (row2_map.get("background") or row2_map.get("title"))
                        else "",
                        clipped=s_clip,
                        scroll_container_point=s_sp,
                        scroll_direction=s_dir,
                        hint=tr("Invio espande o comprime questo settore.", "Enter expands or collapses this sector."),
                    )
                )
                for rp3 in grandchildren:
                    row3_map = nodes_by_row[rp3]
                    m_name, m_label = _format_member_label(row3_map)
                    if not m_name:
                        continue
                    m_pt = _extract_point(row3_map, ("background", "name", "star", "colony_type"))
                    member_count += 1
                    m_clip, m_sp, m_dir = _clip_meta(row3_map)
                    items.append(
                        VirtualItem(
                            item_id=_unique_id(f"outliner:item:{cat_slug}:{_slug(m_name)}", seen_ids),
                            label=m_label,
                            value="",
                            kind=VirtualItemKind.BUTTON,
                            enabled=m_pt is not None,
                            checked=None,
                            focused=False,
                            section=cat_title,
                            target_point=m_pt,
                            raw_path=(row3_map.get("background") or row3_map.get("name")).container_path
                            if (row3_map.get("background") or row3_map.get("name"))
                            else "",
                            clipped=m_clip,
                            scroll_container_point=m_sp,
                            scroll_direction=m_dir,
                        )
                    )
            else:
                m_name, m_label = _format_member_label(row2_map)
                if not m_name:
                    continue
                m_pt = _extract_point(row2_map, ("background", "name", "title", "location", "system"))
                member_count += 1
                m_clip, m_sp, m_dir = _clip_meta(row2_map)
                items.append(
                    VirtualItem(
                        item_id=_unique_id(f"outliner:item:{cat_slug}:{_slug(m_name)}", seen_ids),
                        label=m_label,
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=m_pt is not None,
                        checked=None,
                        focused=False,
                        section=cat_title,
                        target_point=m_pt,
                        raw_path=(row2_map.get("background") or row2_map.get("name")).container_path
                        if (row2_map.get("background") or row2_map.get("name"))
                        else "",
                        clipped=m_clip,
                        scroll_container_point=m_sp,
                        scroll_direction=m_dir,
                    )
                )

    # 3. Optional Outliner actions (options / rearrange)
    for w in vis:
        if w.kind != WidgetKind.BUTTON:
            continue
        low = w.name.lower()
        if low == "options" and "/tab_" in w.container_path.lower():
            items.append(
                VirtualItem(
                    item_id="outliner:action:options",
                    label=tr("Opzioni Outliner", "Outliner Options"),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(w.enabled),
                    checked=None,
                    focused=bool(w.focused),
                    section=sec_actions,
                    target_point=w.rect.client_center if w.rect is not None else None,
                    raw_path=w.container_path,
                    hint=tr("Configura visibilità e ordine delle categorie dell'Outliner.", "Configures visibility and order of Outliner categories."),
                )
            )
        elif low == "rearrange" and "/tab_" in w.container_path.lower():
            items.append(
                VirtualItem(
                    item_id="outliner:action:rearrange",
                    label=tr("Riordina Pianeti", "Rearrange Planets"),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(w.enabled),
                    checked=None,
                    focused=bool(w.focused),
                    section=sec_actions,
                    target_point=w.rect.client_center if w.rect is not None else None,
                    raw_path=w.container_path,
                    hint=tr("Configura visibilità e ordine delle categorie dell'Outliner.", "Configures visibility and order of Outliner categories."),
                )
            )

    # 4. Collapsed Outliner fallback: expose toggle button so player can open it
    if cat_count == 0:
        toggle_btn = next(
            (w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() == "tabbed_outliner_toggle"),
            None,
        )
        if toggle_btn is not None:
            items.append(
                VirtualItem(
                    item_id="outliner:action:open",
                    label=tr("Apri Outliner", "Open Outliner"),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(toggle_btn.enabled),
                    checked=None,
                    focused=bool(toggle_btn.focused),
                    section=sec_actions,
                    target_point=toggle_btn.rect.client_center if toggle_btn.rect is not None else None,
                    raw_path=toggle_btn.container_path,
                )
            )
            return VirtualView(
                view_id="outliner",
                title="Outliner",
                subtitle=tr("Chiuso", "Closed"),
                sections=(sec_actions,),
                items=tuple(items),
                escape_closes=True,
            )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)

    sub_parts: list[str] = []
    if active_tab_name and active_tab_name.lower() != "outliner":
        sub_parts.append(active_tab_name)
    sub_parts.append(tr(f"{cat_count} categorie, {member_count} voci", f"{cat_count} categories, {member_count} entries"))
    return VirtualView(
        view_id="outliner",
        title="Outliner",
        subtitle=", ".join(sub_parts),
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )
