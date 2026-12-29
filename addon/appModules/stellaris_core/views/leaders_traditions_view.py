"""Virtualized NVDA-first views for Leaders, Traits, Traditions, Ascension Perks, and Species."""

from __future__ import annotations

from dataclasses import replace
import re

from ..i18n import tr
from ..models import ProbeSnapshot, RawWidgetNode, ScreenPoint, WidgetKind, WindowSnapshot
from .generic_view_builder import build_structured_items, enrich_generic_items_hints
from .models import VirtualItem, VirtualItemKind, VirtualView

_WS_RE = re.compile(r"\s+")
_ICON_RE = re.compile(r"(?:\|\d+\s+|\b(?:unity|leader_skill|trait_points)\s*)", re.IGNORECASE)
_TRAD_ROW_RE = re.compile(r"/tradition_category_gridbox/row_(\d+)(?:/|$)", re.IGNORECASE)
_AP_SLOT_RE = re.compile(r"/ascension_perks/ap_(\d+)(?:/|$)", re.IGNORECASE)
_TR_SLUG_RE = re.compile(r"/(tr_[a-z0-9_]+)(?:/|$)", re.IGNORECASE)
_TREE_SLUG_RE = re.compile(r"/tree/tradition_([a-z0-9_]+)/", re.IGNORECASE)


def _clean(value: str) -> str:
    txt = _WS_RE.sub(" ", (value or "").replace("\xa0", " ")).strip()
    return _ICON_RE.sub("", txt).strip()


def _dedup_sections(items: list[VirtualItem]) -> tuple[str, ...]:
    out: list[str] = []
    for item in items:
        if item.section not in out:
            out.append(item.section)
    return tuple(out)


def _find_btn(vis: list[RawWidgetNode], names: tuple[str, ...]) -> RawWidgetNode | None:
    nset = {n.lower() for n in names}
    for w in vis:
        if w.kind == WidgetKind.BUTTON and w.name.lower() in nset:
            return w
    return None


def _humanize_perk_slug(container_path: str) -> str:
    matches = _TR_SLUG_RE.findall(container_path.lower())
    if not matches:
        return ""
    body = matches[-1]
    if body.startswith("tr_"):
        body = body[3:]
    tm = _TREE_SLUG_RE.search(container_path.lower())
    if tm and body.startswith(tm.group(1) + "_"):
        body = body[len(tm.group(1)) + 1 :]
    return body.replace("_", " ").strip().capitalize()


def _clip_bounds_for_traditions(
    snapshot: ProbeSnapshot,
    vis: list[RawWidgetNode],
) -> tuple[float | None, float | None, ScreenPoint | None]:
    """Return (top_y, bottom_y, scroll_point) for tradition grid clipping checks."""
    grid_container = next(
        (
            w
            for w in vis
            if w.name.lower() == "tradition_category_gridbox_container"
            and w.rect is not None
            and w.rect.height > 0
        ),
        None,
    )
    scroll_node = next(
        (
            w
            for w in vis
            if w.kind == WidgetKind.SCROLLBAR and w.rect is not None and w.rect.client_center is not None
        ),
        None,
    )
    scroll_pt = scroll_node.rect.client_center if (scroll_node is not None and scroll_node.rect is not None) else None
    log_h = (
        float(snapshot.viewport.logical_height)
        if (snapshot.viewport is not None and snapshot.viewport.logical_height > 0)
        else 0.0
    )
    top_y: float | None = None
    bottom_y: float | None = None
    if grid_container is not None and grid_container.rect is not None:
        top_y = float(grid_container.rect.y)
        bottom_y = float(grid_container.rect.y + grid_container.rect.height)
    if log_h > 0:
        bottom_y = min(bottom_y, log_h) if bottom_y is not None else log_h
        top_y = max(top_y, 0.0) if top_y is not None else 0.0
    return top_y, bottom_y, scroll_pt


def _item_clip_info(
    node: RawWidgetNode,
    top_y: float | None,
    bottom_y: float | None,
    scroll_pt: ScreenPoint | None,
) -> tuple[bool, int, ScreenPoint | None]:
    if node.clipped:
        return True, node.scroll_direction, (node.scroll_container_point or scroll_pt)
    if node.rect is None:
        return False, 0, None
    _gx, gy = node.rect.gui_center()
    if bottom_y is not None and (node.rect.y >= bottom_y or gy >= bottom_y - 10.0):
        return True, 1, scroll_pt
    if top_y is not None and node.rect.y < top_y:
        return True, -1, scroll_pt
    return False, 0, None


def _build_generic_lt_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None,
    *,
    view_id: str,
    title: str,
    tab_specs: tuple[tuple[str, tuple[str, ...], str], ...] = (),
    main_section: str = "",
    action_section: str = "",
) -> VirtualView:
    sec_main = main_section or tr("Elenco", "List")
    sec_act = action_section or tr("Azioni", "Actions")
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView(view_id, title, "", (), (), escape_closes=True)
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    exclude = {"close", "close_button"}
    for iid, names, fb_lbl in tab_specs:
        nset = {n.lower() for n in names}
        exclude.update(nset)
        matching_btns = [w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() in nset]
        if matching_btns:
            is_act = any(b.name.lower().endswith(("_active", "_selected")) for b in matching_btns)
            btn = next((b for b in matching_btns if _clean(b.text)), matching_btns[0])
            items.append(VirtualItem(item_id=iid, label=_clean(btn.text) or fb_lbl, value=tr("attiva", "active") if is_act else "", kind=VirtualItemKind.TAB, enabled=True, checked=is_act, focused=False, section=tr("Schede", "Tabs"), target_point=btn.rect.client_center if btn.rect else None, raw_path=btn.container_path, clipped=bool(btn.clipped)))

    exclude_extra = {"leader_pool_close", "selected", "selected_entry"}
    items.extend(build_structured_items(vis, prefix="lt", exclude_names=exclude | exclude_extra, section_edit=tr("Campi di Testo", "Text Fields"), section_ctrl=sec_act, section_rows=sec_act, section_text=sec_main, assign_generic_close=False, max_items=240))

    close_btn = _find_btn(vis, ("close", "close_button", "leader_pool_close"))
    if close_btn is not None and close_btn.rect and close_btn.rect.client_center:
        items.append(VirtualItem(item_id="lt:action:close", label=tr(f"Chiudi {title}", f"Close {title}"), value="", kind=VirtualItemKind.BUTTON, enabled=bool(close_btn.enabled), checked=None, focused=False, section=tr("Azioni", "Actions"), target_point=close_btn.rect.client_center, raw_path=close_btn.container_path, clipped=bool(close_btn.clipped)))

    items = enrich_generic_items_hints(items)
    dd_sec_lbl = tr("Opzioni Menu a Tendina", "Dropdown Options")
    fk = f"{view_id}:dropdown" if any(i.section == dd_sec_lbl for i in items) else ""
    sub = next((i.label for i in items if i.kind == VirtualItemKind.TEXT and i.label), "")
    return VirtualView(view_id=view_id, title=title, subtitle=sub[:80], sections=_dedup_sections(items), items=tuple(items), escape_closes=True, focus_key=fk)


def _build_traditions_alt_view(snapshot: ProbeSnapshot, win: WindowSnapshot) -> VirtualView:
    title = tr("Selezione Tradizione", "Select Tradition")
    vis = [w for w in win.widgets if w.visible and not w.covered]
    top_y, bottom_y, scroll_pt = _clip_bounds_for_traditions(snapshot, vis)
    rows: dict[int, list[RawWidgetNode]] = {}
    for w in vis:
        m = _TRAD_ROW_RE.search(w.container_path)
        if m:
            rows.setdefault(int(m.group(1)), []).append(w)

    items: list[VirtualItem] = []
    sec_trees = tr("Alberi di Tradizione", "Tradition Trees")
    sec_perks = tr("Tradizioni dell'Albero", "Tree Traditions")
    sec_info = tr("Informazioni", "Information")

    for ridx in sorted(rows):
        rnodes = rows[ridx]
        lbl_nd = next((w for w in rnodes if w.kind == WidgetKind.TEXT and w.name.lower() == "category_label" and _clean(w.text)), None)
        desc_nd = next((w for w in rnodes if w.kind == WidgetKind.TEXT and w.name.lower() == "category_desc" and _clean(w.text)), None)
        cat_btn = next((w for w in rnodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "category_adopt_button"), None)
        tree_name = _clean(lbl_nd.text) if lbl_nd is not None else tr(f"Albero {ridx + 1}", f"Tree {ridx + 1}")
        desc_txt = _clean(desc_nd.text) if desc_nd is not None else ""
        if cat_btn is not None:
            btn_txt = _clean(cat_btn.text) or tr("Adotta", "Adopt")
            label = f"{tree_name}, {btn_txt}"
            if desc_txt:
                label = f"{label} — {desc_txt}"
            clipped, sdir, spt = _item_clip_info(cat_btn, top_y, bottom_y, scroll_pt)
            items.append(
                VirtualItem(
                    item_id=f"lt:btn:trad_cat:{ridx}",
                    label=label,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(cat_btn.enabled),
                    checked=None,
                    focused=bool(cat_btn.focused),
                    section=sec_trees,
                    target_point=cat_btn.rect.client_center if cat_btn.rect else None,
                    raw_path=cat_btn.container_path,
                    clipped=clipped,
                    scroll_container_point=spt,
                    scroll_direction=sdir,
                    hint=tr("Invio adotta questo albero di tradizione.", "Enter adopts this tradition tree.") if (cat_btn.enabled and not clipped) else "",
                )
            )
        elif lbl_nd is not None:
            items.append(
                VirtualItem(
                    item_id=f"lt:txt:trad_cat:{ridx}",
                    label=tree_name,
                    value=desc_txt,
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec_trees,
                    target_point=None,
                    raw_path=lbl_nd.container_path,
                )
            )

        perk_btns = [w for w in rnodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "tradition_adopt_button"]
        perk_btns.sort(key=lambda w: (w.rect.y if w.rect else 0.0, w.rect.x if w.rect else 0.0))
        for pidx, pb in enumerate(perk_btns):
            perk_name = _clean(pb.text) or _humanize_perk_slug(pb.container_path) or tr(f"Tradizione {pidx + 1}", f"Tradition {pidx + 1}")
            clipped, sdir, spt = _item_clip_info(pb, top_y, bottom_y, scroll_pt)
            items.append(
                VirtualItem(
                    item_id=f"lt:btn:trad_perk:{ridx}:{pidx}",
                    label=f"{tree_name}: {perk_name}",
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(pb.enabled),
                    checked=None,
                    focused=bool(pb.focused),
                    section=sec_perks,
                    target_point=pb.rect.client_center if pb.rect else None,
                    raw_path=pb.container_path,
                    clipped=clipped,
                    scroll_container_point=spt,
                    scroll_direction=sdir,
                    hint=tr("Invio sblocca questa tradizione.", "Enter unlocks this tradition.") if (pb.enabled and not clipped) else "",
                )
            )

    seen_txt_low = {i.label.lower() for i in items} | {title.lower()}
    for w in vis:
        if w.kind == WidgetKind.TEXT and not _TRAD_ROW_RE.search(w.container_path):
            txt = _clean(w.text)
            if txt and txt.lower() not in seen_txt_low:
                seen_txt_low.add(txt.lower())
                items.append(
                    VirtualItem(
                        item_id=f"lt:txt:alt:{len(items)}",
                        label=txt,
                        value="",
                        kind=VirtualItemKind.TEXT,
                        enabled=True,
                        checked=None,
                        focused=False,
                        section=sec_info,
                        target_point=None,
                        raw_path=w.container_path,
                    )
                )

    close_btn = _find_btn(vis, ("close", "close_button"))
    if close_btn is not None and close_btn.rect and close_btn.rect.client_center:
        items.append(
            VirtualItem(
                item_id="lt:action:close",
                label=tr(f"Chiudi {title}", f"Close {title}"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=False,
                section=tr("Azioni", "Actions"),
                target_point=close_btn.rect.client_center,
                raw_path=close_btn.container_path,
                clipped=bool(close_btn.clipped),
            )
        )

    items = enrich_generic_items_hints(items)
    sub = tr(f"{len(rows)} alberi disponibili", f"{len(rows)} tradition trees") if rows else ""
    return VirtualView(
        view_id="traditions_view",
        title=title,
        subtitle=sub,
        sections=_dedup_sections(items),
        items=tuple(items),
        escape_closes=True,
        focus_key="traditions_view:alt",
    )


def _build_traditions_overview_view(snapshot: ProbeSnapshot, win: WindowSnapshot) -> VirtualView:
    title = tr("Tradizioni e Ascensione", "Traditions and Ascension")
    vis = [w for w in win.widgets if w.visible and not w.covered]
    tabs = (
        ("trad:tab:traditions", ("tab_traditions", "tab_traditions_active"), tr("Tradizioni", "Traditions")),
        ("trad:tab:crisis", ("tab_crisis", "tab_crisis_active"), tr("Crisi", "Crisis")),
    )
    items: list[VirtualItem] = []
    for iid, names, fb_lbl in tabs:
        btn = _find_btn(vis, names)
        if btn is not None:
            is_act = btn.name.lower().endswith("_active") or btn.name.lower().endswith("_selected")
            items.append(
                VirtualItem(
                    item_id=iid,
                    label=_clean(btn.text) or fb_lbl,
                    value=tr("attiva", "active") if is_act else "",
                    kind=VirtualItemKind.TAB,
                    enabled=True,
                    checked=is_act,
                    focused=False,
                    section=tr("Schede", "Tabs"),
                    target_point=btn.rect.client_center if btn.rect else None,
                    raw_path=btn.container_path,
                    clipped=bool(btn.clipped),
                )
            )

    sec_info = tr("Tradizioni e Costi", "Traditions and Costs")
    seen_txt: set[str] = set()
    for w in vis:
        if w.kind == WidgetKind.TEXT and not _TRAD_ROW_RE.search(w.container_path) and not _AP_SLOT_RE.search(w.container_path):
            txt = _clean(w.text)
            if txt and txt not in seen_txt:
                seen_txt.add(txt)
                items.append(
                    VirtualItem(
                        item_id=f"lt:txt:ov:{len(seen_txt)}",
                        label=txt,
                        value="",
                        kind=VirtualItemKind.TEXT,
                        enabled=True,
                        checked=None,
                        focused=False,
                        section=sec_info,
                        target_point=None,
                        raw_path=w.container_path,
                    )
                )

    rows: dict[int, list[RawWidgetNode]] = {}
    ap_slots: dict[int, list[RawWidgetNode]] = {}
    for w in vis:
        tm = _TRAD_ROW_RE.search(w.container_path)
        if tm:
            rows.setdefault(int(tm.group(1)), []).append(w)
            continue
        am = _AP_SLOT_RE.search(w.container_path)
        if am:
            ap_slots.setdefault(int(am.group(1)), []).append(w)

    sec_slots = tr("Slot Tradizioni", "Tradition Slots")
    sec_perks = tr("Tradizioni dell'Albero", "Tree Traditions")
    for ridx in sorted(rows):
        rnodes = rows[ridx]
        lbl_nd = next((w for w in rnodes if w.kind == WidgetKind.TEXT and w.name.lower() == "category_label" and _clean(w.text)), None)
        desc_nd = next((w for w in rnodes if w.kind == WidgetKind.TEXT and w.name.lower() == "category_desc" and _clean(w.text)), None)
        cat_btn = next((w for w in rnodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "category_adopt_button"), None)
        tree_lbl = _clean(lbl_nd.text) if lbl_nd is not None else tr("Vuoto", "Empty")
        desc_txt = _clean(desc_nd.text) if desc_nd is not None else ""
        slot_head = tr(f"Slot Tradizione {ridx + 1}: {tree_lbl}", f"Tradition Slot {ridx + 1}: {tree_lbl}")
        if cat_btn is not None:
            btn_txt = _clean(cat_btn.text) or tr("Seleziona", "Select")
            lbl = f"{slot_head}, {btn_txt}"
            if desc_txt:
                lbl = f"{lbl} — {desc_txt}"
            items.append(
                VirtualItem(
                    item_id=f"lt:btn:trad_slot:{ridx}",
                    label=lbl,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(cat_btn.enabled),
                    checked=None,
                    focused=bool(cat_btn.focused),
                    section=sec_slots,
                    target_point=cat_btn.rect.client_center if cat_btn.rect else None,
                    raw_path=cat_btn.container_path,
                )
            )
        else:
            items.append(
                VirtualItem(
                    item_id=f"lt:txt:trad_slot:{ridx}",
                    label=slot_head,
                    value=desc_txt,
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec_slots,
                    target_point=None,
                )
            )
        perk_btns = [w for w in rnodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "tradition_adopt_button"]
        perk_btns.sort(key=lambda w: (w.rect.y if w.rect else 0.0, w.rect.x if w.rect else 0.0))
        for pidx, pb in enumerate(perk_btns):
            perk_name = _clean(pb.text) or _humanize_perk_slug(pb.container_path) or tr(f"Tradizione {pidx + 1}", f"Tradition {pidx + 1}")
            items.append(
                VirtualItem(
                    item_id=f"lt:btn:trad_perk:{ridx}:{pidx}",
                    label=f"{tree_lbl}: {perk_name}",
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(pb.enabled),
                    checked=None,
                    focused=bool(pb.focused),
                    section=sec_perks,
                    target_point=pb.rect.client_center if pb.rect else None,
                    raw_path=pb.container_path,
                )
            )

    sec_ap = tr("Benefici di Ascensione", "Ascension Perks")
    for ap_idx in sorted(ap_slots):
        anodes = ap_slots[ap_idx]
        ap_btn = next((w for w in anodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "ascension_perk_button"), None)
        if ap_btn is None:
            continue
        extra_txt = _clean(ap_btn.text)
        lbl = tr(f"Slot Beneficio di Ascensione {ap_idx + 1}", f"Ascension Perk Slot {ap_idx + 1}")
        if extra_txt:
            lbl = f"{lbl}: {extra_txt}"
        items.append(
            VirtualItem(
                item_id=f"lt:btn:ap:{ap_idx}",
                label=lbl,
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(ap_btn.enabled),
                checked=None,
                focused=bool(ap_btn.focused),
                section=sec_ap,
                target_point=ap_btn.rect.client_center if ap_btn.rect else None,
                raw_path=ap_btn.container_path,
            )
        )

    close_btn = _find_btn(vis, ("close", "close_button"))
    if close_btn is not None and close_btn.rect and close_btn.rect.client_center:
        items.append(
            VirtualItem(
                item_id="lt:action:close",
                label=tr(f"Chiudi {title}", f"Close {title}"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=False,
                section=tr("Azioni", "Actions"),
                target_point=close_btn.rect.client_center,
                raw_path=close_btn.container_path,
                clipped=bool(close_btn.clipped),
            )
        )

    items = enrich_generic_items_hints(items)
    sub = next((i.label for i in items if i.kind == VirtualItemKind.TEXT and i.label), "")
    return VirtualView(
        view_id="traditions_view",
        title=title,
        subtitle=sub[:80],
        sections=_dedup_sections(items),
        items=tuple(items),
        escape_closes=True,
        focus_key="traditions_view:overview",
    )


def build_leaders_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    win = window if window is not None else snapshot.active_window()
    vid = win.name if win is not None else "leaders_view"
    titles = {
        "leaders_view": tr("Leader dell'Impero", "Empire Leaders"),
        "leader_pool_view": tr("Reclutamento Leader", "Leader Recruitment"),
        "assign_trait_view": tr("Scelta Tratto Leader", "Choose Leader Trait"),
        "select_leader_view": tr("Selezione Leader", "Select Leader"),
        "assign_leader_view": tr("Assegnazione Leader", "Assign Leader"),
    }
    view = _build_generic_lt_view(snapshot, win, view_id=vid, title=titles.get(vid, tr("Leader", "Leaders")), main_section=tr("Leader e Dettagli", "Leaders and Details"))
    if win is None or vid != "leaders_view":
        return view
    vis = [w for w in win.widgets if w.visible and not w.covered]
    if not view.focus_key:
        has_pool = any(
            "leader_pool" in w.container_path.lower() or "recruit" in w.container_path.lower()
            for w in vis
        )
        view = replace(view, focus_key="leaders_view:pool" if has_pool else "leaders_view:main")
    # Enrich generic 'Espandi dettagli leader' buttons with innermost row's leader name/role/class when available
    row_re = re.compile(r"^(.+/(?:row|entry)_\d+)/", re.IGNORECASE)
    row_texts: dict[str, list[str]] = {}
    row_seen: dict[str, set[str]] = {}
    for w in vis:
        if w.kind != WidgetKind.TEXT:
            continue
        txt = _clean(w.text)
        if not txt:
            continue
        m = row_re.search(w.container_path)
        if m:
            key = m.group(1).lower()
            bucket = row_texts.setdefault(key, [])
            seen = row_seen.setdefault(key, set())
            tlow = txt.lower()
            if tlow not in seen:
                seen.add(tlow)
                bucket.append(txt)
            # Promote only across non-list sub-containers (portrait/council/busy), never across item_gridbox/list
            pm = row_re.search(m.group(1))
            if pm:
                tail_segs = [s.lower() for s in m.group(1)[len(pm.group(1)):].split("/") if s]
                if not any(s in ("item_gridbox", "list") or s.endswith(("_list", "_gridbox")) for s in tail_segs):
                    pkey = pm.group(1).lower()
                    pbucket = row_texts.setdefault(pkey, [])
                    pseen = row_seen.setdefault(pkey, set())
                    if tlow not in pseen:
                        pseen.add(tlow)
                        pbucket.append(txt)
    if not row_texts:
        return view
    new_items: list[VirtualItem] = []
    for it in view.items:
        if it.kind == VirtualItemKind.BUTTON and "expand_leader_button" in it.raw_path.lower():
            m = row_re.search(it.raw_path)
            if m:
                rtxts = row_texts.get(m.group(1).lower(), [])
                lbl_low = it.label.lower()
                extra = [
                    t
                    for t in rtxts
                    if not re.search(rf"(?<!\w){re.escape(t.lower())}(?!\w)", lbl_low)
                ][:3]
                if extra:
                    it = replace(it, label=f"{it.label}: {', '.join(extra)}")
        new_items.append(it)
    return VirtualView(
        view_id=view.view_id,
        title=view.title,
        subtitle=view.subtitle,
        sections=view.sections,
        items=tuple(new_items),
        escape_closes=view.escape_closes,
        focus_key=view.focus_key,
    )


def build_traditions_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    win = window if window is not None else snapshot.active_window()
    if win is not None:
        if win.name == "traditions_alt" or win.source == "traditions_alt":
            return _build_traditions_alt_view(snapshot, win)
        vis = [w for w in win.widgets if w.visible and not w.covered]
        if any(_TRAD_ROW_RE.search(w.container_path) or _AP_SLOT_RE.search(w.container_path) for w in vis):
            return _build_traditions_overview_view(snapshot, win)
    tabs = (
        ("trad:tab:traditions", ("tab_traditions", "tab_traditions_active"), tr("Tradizioni", "Traditions")),
        ("trad:tab:crisis", ("tab_crisis", "tab_crisis_active"), tr("Crisi", "Crisis")),
    )
    return _build_generic_lt_view(snapshot, win, view_id="traditions_view", title=tr("Tradizioni e Ascensione", "Traditions and Ascension"), tab_specs=tabs, main_section=tr("Tradizioni e Costi", "Traditions and Costs"))


def build_ascension_perks_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_generic_lt_view(snapshot, window, view_id="ascension_perks_view", title=tr("Benefici di Ascensione", "Ascension Perks"), main_section=tr("Benefici Disponibili", "Available Perks"))


def build_species_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    tabs = (
        ("lt:tab:empire_species", ("show_empire_species_tab_button", "show_empire_species_tab_button_selected"), tr("Specie dell'Impero", "Empire Species")),
        ("lt:tab:galaxy_species", ("show_galaxy_species_tab_button", "show_galaxy_species_tab_button_selected"), tr("Specie della Galassia", "Galactic Species")),
    )
    return _build_generic_lt_view(snapshot, window, view_id="species_view", title=tr("Specie", "Species"), tab_specs=tabs, main_section=tr("Specie e Diritti", "Species and Rights"))


def format_leaders_traditions_summary(view: VirtualView) -> str:
    """Return concise linear bilingual (IT/EN) readout for Numpad Divide on leader/tradition/species views."""
    title_low = (view.title or "").strip().lower()
    texts: list[str] = []
    for i in view.items:
        if i.kind != VirtualItemKind.TEXT:
            continue
        lbl = (i.label or "").strip()
        val = (i.value or "").strip()
        if not lbl and not val:
            continue
        if not val and (lbl.lower() == title_low or lbl.endswith(":")):
            continue
        entry = f"{lbl.rstrip(':')}: {val}" if (lbl and val) else (lbl or val)
        entry = entry.rstrip(".;:")
        if entry:
            texts.append(entry)
        if len(texts) >= 4:
            break
    btns = sum(1 for i in view.items if i.kind == VirtualItemKind.BUTTON and i.item_id.startswith("lt:btn:"))
    head = f"{view.title.strip().rstrip('.')}."
    sub_clean = (view.subtitle or "").strip().rstrip(".;:")
    if sub_clean and sub_clean.lower() != title_low and not any(t == sub_clean or t.startswith(sub_clean) for t in texts):
        head += f" {sub_clean}."
    if texts:
        head += " " + ", ".join(texts) + "."
    if btns:
        lbl = tr("1 comando disponibile", "1 command available") if btns == 1 else tr(f"{btns} comandi disponibili", f"{btns} commands available")
        head += f" {lbl}."
    return head
