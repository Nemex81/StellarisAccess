"""Virtualized NVDA-first view builder for Stellaris technology_view (technology_view.gui)."""

from __future__ import annotations

import re

from ..i18n import is_english, tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .models import VirtualItem, VirtualItemKind, VirtualView

_WS_RE = re.compile(r"\s+")
_ICON_TOKEN_RE = re.compile(r"\b(?:job_[a-z_]+(?:\|\d+)?|energy|unity|physics|society|engineering|military_power)\b\s*", re.IGNORECASE)
_AREA_RE = re.compile(r"/(?:area_|areas_window/grid/row_)(\d+)/", re.IGNORECASE)
_SELECT_ROW_RE = re.compile(r"/select_window/list/row_(\d+)/", re.IGNORECASE)
_RES_ROW_RE = re.compile(r"/researched_window/list/row_(\d+)/", re.IGNORECASE)


def _clean(value: str) -> str:
    txt = (value or "").replace("\xa0", " ").strip()
    return _WS_RE.sub(" ", txt)


def _clean_unlock(value: str) -> str:
    txt = _clean(value)
    # Strip inline Clausewitz icon identifiers only when followed by localized text.
    txt = re.sub(r"\bjob_[a-z_]+(?:\|\d+)?\b\s*", "", txt, flags=re.IGNORECASE)
    txt = re.sub(r"^(?:energy|unity|physics|society|engineering)\s+(?=[A-ZÀ-ÖØ-Ý])", "", txt)
    txt = re.sub(r"\bunity\s+(?=(?:Unità|Unity)\b)", "", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\b(Unità|Unity)(?:\s+\1\b)+", r"\1", txt, flags=re.IGNORECASE)
    return _WS_RE.sub(" ", txt).strip()


def _slug(value: str) -> str:
    txt = re.sub(r"[^a-z0-9àèéìòù]+", "_", _clean(value).lower()).strip("_")
    return txt or "item"


def _build_select_subview(vis: list[RawWidgetNode]) -> VirtualView:
    header = next(
        (
            _clean(w.text)
            for w in vis
            if w.kind == WidgetKind.TEXT
            and w.name.lower() == "header"
            and w.container_path.lower().endswith("/select_window/header")
            and _clean(w.text)
        ),
        "",
    )
    if not header:
        header = next(
            (
                _clean(w.text)
                for w in vis
                if w.kind == WidgetKind.TEXT
                and w.name.lower() == "header"
                and "/select_window/" in w.container_path.lower()
                and "/list/" not in w.container_path.lower()
                and "/unlocks/" not in w.container_path.lower()
                and _clean(w.text)
            ),
            "",
        )
    rows: dict[int, dict[str, list[RawWidgetNode]]] = {}
    for w in vis:
        m = _SELECT_ROW_RE.search(w.container_path)
        if not m:
            continue
        ridx = int(m.group(1))
        rows.setdefault(ridx, {}).setdefault(w.name.lower(), []).append(w)

    items: list[VirtualItem] = []
    seen_ids: dict[str, int] = {}
    for ridx in sorted(rows):
        rmap = rows[ridx]
        name_node = next((n for n in rmap.get("name", []) if n.kind == WidgetKind.TEXT and _clean(n.text)), None)
        cost_node = next((n for n in rmap.get("cost", []) if n.kind == WidgetKind.TEXT and _clean(n.text)), None)
        btn_node = next((n for n in rmap.get("select", []) if n.kind == WidgetKind.BUTTON), None)
        unlocks = [
            _clean_unlock(n.text)
            for n in rmap.get("desc", [])
            if n.kind == WidgetKind.TEXT and _clean_unlock(n.text)
        ]
        tname = _clean(name_node.text) if name_node else (_clean(btn_node.text) if btn_node else "")
        if not tname:
            continue
        parts = [tname]
        if cost_node is not None and _clean(cost_node.text):
            parts.append(tr(f"costo {_clean(cost_node.text)}", f"cost {_clean(cost_node.text)}"))
        if unlocks:
            parts.append("; ".join(unlocks))
        pt = (
            btn_node.rect.client_center
            if (btn_node is not None and btn_node.rect is not None and btn_node.rect.client_center is not None)
            else (name_node.rect.client_center if (name_node is not None and name_node.rect is not None) else None)
        )
        base_id = f"tech:pick:{_slug(tname)}"
        cnt = seen_ids.get(base_id, 0) + 1
        seen_ids[base_id] = cnt
        item_id = base_id if cnt == 1 else f"{base_id}#{cnt}"
        items.append(
            VirtualItem(
                item_id=item_id,
                label=", ".join(parts),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(pt is not None and (btn_node.enabled if btn_node is not None else True)),
                checked=None,
                focused=bool(btn_node.focused if btn_node is not None else False),
                section=tr("Tecnologie Disponibili", "Available Technologies"),
                target_point=pt,
                raw_path=(btn_node or name_node).container_path if (btn_node or name_node) else "",
                hint=tr("Invio avvia la ricerca di questa tecnologia.", "Enter starts researching this technology.") if bool(pt is not None and (btn_node.enabled if btn_node is not None else True)) else "",
            )
        )

    close_btn = next(
        (
            w
            for w in vis
            if w.kind == WidgetKind.BUTTON
            and w.name.lower() == "close"
            and "/select_window/" in w.container_path.lower()
        ),
        None,
    )
    if close_btn is not None:
        items.append(
            VirtualItem(
                item_id="tech:select:close",
                label=tr("Chiudi scelta tecnologia", "Close technology selection"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=bool(close_btn.focused),
                section=tr("Azioni", "Actions"),
                target_point=close_btn.rect.client_center if close_btn.rect is not None else None,
                raw_path=close_btn.container_path,
                hint=tr("Torna alla panoramica ricerca (Escape).", "Returns to research overview (Escape).") if close_btn.enabled else "",
            )
        )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    opt_count = sum(1 for i in items if i.item_id.startswith("tech:pick:"))
    opt_txt = tr(f"{opt_count} opzioni", f"{opt_count} options")
    sub = f"{header}, {opt_txt}" if header else opt_txt
    return VirtualView(
        view_id="technology_view",
        title=tr("Scegli Tecnologia", "Choose Technology"),
        subtitle=sub,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
        focus_key="technology_view:select",
    )


_RES_TAB_LABELS_IT: dict[str, str] = {
    "tab_physics": "Fisica",
    "tab_physics_active": "Fisica",
    "tab_society": "Sociologia",
    "tab_society_active": "Sociologia",
    "tab_engineering": "Ingegneria",
    "tab_engineering_active": "Ingegneria",
    "tab_all": "Tutte",
    "tab_all_active": "Tutte",
}
_RES_TAB_LABELS_EN: dict[str, str] = {
    "tab_physics": "Physics",
    "tab_physics_active": "Physics",
    "tab_society": "Society",
    "tab_society_active": "Society",
    "tab_engineering": "Engineering",
    "tab_engineering_active": "Engineering",
    "tab_all": "All",
    "tab_all_active": "All",
}


def _get_res_tab_label(low: str) -> str:
    table = _RES_TAB_LABELS_EN if is_english() else _RES_TAB_LABELS_IT
    return table.get(low, tr("Scheda", "Tab"))


def _build_researched_subview(vis: list[RawWidgetNode]) -> VirtualView:
    items: list[VirtualItem] = []
    sec_tabs = tr("Schede", "Tabs")
    sec_done = tr("Tecnologie Ricercate", "Researched Technologies")
    sec_actions = tr("Azioni", "Actions")
    for w in vis:
        if w.kind == WidgetKind.BUTTON and "/researched_window/" in w.container_path.lower():
            low = w.name.lower()
            if low.startswith("tab_"):
                items.append(
                    VirtualItem(
                        item_id=f"tech:res_tab:{low}",
                        label=_clean(w.text) or _get_res_tab_label(low),
                        value="",
                        kind=VirtualItemKind.TAB,
                        enabled=bool(w.enabled),
                        checked=low.endswith("_active"),
                        focused=bool(w.focused or low.endswith("_active")),
                        section=sec_tabs,
                        target_point=w.rect.client_center if w.rect is not None else None,
                        raw_path=w.container_path,
                        hint=tr("Invio filtra le tecnologie ricercate per questo ramo.", "Enter filters researched technologies for this branch.") if w.enabled else "",
                    )
                )
    rows: dict[int, dict[str, list[RawWidgetNode]]] = {}
    for w in vis:
        m = _RES_ROW_RE.search(w.container_path)
        if m:
            rows.setdefault(int(m.group(1)), {}).setdefault(w.name.lower(), []).append(w)
    for ridx in sorted(rows):
        rmap = rows[ridx]
        nm_node = next((n for n in rmap.get("name", []) if n.kind == WidgetKind.TEXT and _clean(n.text)), None)
        nm = _clean(nm_node.text) if nm_node is not None else ""
        cost = next((_clean(n.text) for n in rmap.get("cost", []) if n.kind == WidgetKind.TEXT and _clean(n.text)), "")
        tp_node = next((n for n in rmap.get("background", []) + rmap.get("name", []) if n.rect and n.rect.client_center), None)
        if nm:
            items.append(
                VirtualItem(
                    item_id=f"tech:done:{_slug(nm)}",
                    label=nm,
                    value=(tr(f"costo {cost}", f"cost {cost}") if cost else ""),
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec_done,
                    target_point=tp_node.rect.client_center if (tp_node is not None and tp_node.rect is not None) else None,
                    raw_path=tp_node.container_path if tp_node is not None else "",
                    clipped=bool(tp_node.clipped) if tp_node is not None else False,
                    scroll_container_point=tp_node.scroll_container_point if tp_node is not None else None,
                    scroll_direction=int(tp_node.scroll_direction) if tp_node is not None else 0,
                )
            )
    close_btn = next(
        (w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() == "close" and "/researched_window/" in w.container_path.lower()),
        None,
    )
    if close_btn is not None:
        items.append(
            VirtualItem(
                item_id="tech:researched:close",
                label=tr("Chiudi tecnologie ricercate", "Close researched technologies"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=bool(close_btn.focused),
                section=sec_actions,
                target_point=close_btn.rect.client_center if close_btn.rect is not None else None,
                raw_path=close_btn.container_path,
                hint=tr("Torna alla panoramica ricerca (Escape).", "Returns to research overview (Escape).") if close_btn.enabled else "",
            )
        )
    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    done_count = sum(1 for i in items if i.item_id.startswith("tech:done:"))
    return VirtualView(
        view_id="technology_view",
        title=sec_done,
        subtitle=tr(f"{done_count} voci", f"{done_count} entries"),
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
        focus_key="technology_view:researched",
    )


def build_technology_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build virtualized view for Technology overview, selection popup, or researched list."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("technology_view", tr("Ricerca Scientifica", "Scientific Research"), "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    if any("/select_window/" in w.container_path.lower() for w in vis):
        return _build_select_subview(vis)
    if any("/researched_window/" in w.container_path.lower() for w in vis):
        return _build_researched_subview(vis)

    items: list[VirtualItem] = []
    areas: dict[int, list[RawWidgetNode]] = {}
    for w in vis:
        m = _AREA_RE.search(w.container_path)
        if m:
            areas.setdefault(int(m.group(1)), []).append(w)

    for aidx in sorted(areas):
        anodes = areas[aidx]
        area_name = next((_clean(w.text) for w in anodes if w.kind == WidgetKind.TEXT and w.name.lower() == "area_name" and _clean(w.text)), tr(f"Ramo {aidx + 1}", f"Branch {aidx + 1}"))
        mod_val = next((_clean(w.text) for w in anodes if w.kind == WidgetKind.TEXT and w.name.lower() == "modifier_value" and _clean(w.text)), "")
        area_slug = _slug(area_name)
        items.append(
            VirtualItem(
                item_id=f"tech:area:{area_slug}",
                label=area_name,
                value=(f"bonus {mod_val}" if mod_val else ""),
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=area_name,
                target_point=None,
            )
        )
        choose_btn = next((w for w in anodes if w.kind == WidgetKind.BUTTON and "/choose/select" in w.container_path.lower()), None)
        res_name = next((_clean(w.text) for w in anodes if w.kind == WidgetKind.TEXT and "/research/name" in w.container_path.lower() and _clean(w.text)), "")
        if res_name:
            prog = next((_clean(w.text) for w in anodes if w.kind == WidgetKind.TEXT and "/research/progress_value" in w.container_path.lower() and _clean(w.text)), "")
            eta = next((_clean(w.text) for w in anodes if w.kind == WidgetKind.TEXT and "/research/tech_progress/eta" in w.container_path.lower() and _clean(w.text)), "")
            val_parts = [p for p in (prog, eta) if p]
            items.append(
                VirtualItem(
                    item_id=f"tech:active:{area_slug}",
                    label=res_name,
                    value=", ".join(val_parts),
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=area_name,
                    target_point=None,
                )
            )
            unlocks = [
                _clean_unlock(w.text)
                for w in anodes
                if w.kind == WidgetKind.TEXT and "/research/unlocks/" in w.container_path.lower() and _clean_unlock(w.text)
            ]
            if unlocks:
                items.append(
                    VirtualItem(
                        item_id=f"tech:unlocks:{area_slug}",
                        label=tr("Effetti", "Effects"),
                        value="; ".join(unlocks),
                        kind=VirtualItemKind.TEXT,
                        enabled=True,
                        checked=None,
                        focused=False,
                        section=area_name,
                        target_point=None,
                    )
                )
            change_btn = next((w for w in anodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "cancel_research"), None)
            if change_btn is not None:
                items.append(
                    VirtualItem(
                        item_id=f"tech:change:{area_slug}",
                        label=tr(f"Cambia ricerca {area_name}", f"Change research {area_name}"),
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=bool(change_btn.enabled),
                        checked=None,
                        focused=bool(change_btn.focused),
                        section=area_name,
                        target_point=change_btn.rect.client_center if change_btn.rect is not None else None,
                        raw_path=change_btn.container_path,
                        hint=tr("Apre le opzioni per sostituire la ricerca attiva in questo ramo.", "Opens options to replace active research in this branch.") if change_btn.enabled else "",
                    )
                )
        elif choose_btn is not None:
            items.append(
                VirtualItem(
                    item_id=f"tech:choose:{area_slug}",
                    label=tr(f"Seleziona ricerca {area_name}", f"Select research {area_name}"),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(choose_btn.enabled),
                    checked=None,
                    focused=bool(choose_btn.focused),
                    section=area_name,
                    target_point=choose_btn.rect.client_center if choose_btn.rect is not None else None,
                    raw_path=choose_btn.container_path,
                    hint=tr("Apre la lista tecnologie disponibili per questo ramo.", "Opens available technologies for this branch.") if choose_btn.enabled else "",
                )
            )

        auto_btn = next((w for w in anodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "auto_research"), None)
        if auto_btn is not None and auto_btn.rect is not None and auto_btn.rect.client_center is not None:
            items.append(
                VirtualItem(
                    item_id=f"tech:auto:{area_slug}",
                    label=tr(f"Ricerca automatica {area_name}", f"Auto-research {area_name}"),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(auto_btn.enabled),
                    checked=None,
                    focused=bool(auto_btn.focused),
                    section=area_name,
                    target_point=auto_btn.rect.client_center,
                    raw_path=auto_btn.container_path,
                    hint=tr("Attiva o disattiva la ricerca automatica per questo ramo.", "Toggles auto-research for this branch.") if auto_btn.enabled else "",
                )
            )

    sec_actions = tr("Azioni Tecnologia", "Technology Actions")
    for btn_name, label in (
        ("researched", tr("Tecnologie Ricercate", "Researched Technologies")),
        ("policies", tr("Politiche di Ricerca", "Research Policies")),
        ("close", tr("Chiudi Tecnologia", "Close Technology")),
    ):
        btn = next(
            (
                w
                for w in vis
                if w.kind == WidgetKind.BUTTON
                and w.name.lower() == btn_name
                and w.container_path.lower() == f"technology_view/{btn_name}"
            ),
            None,
        )
        if btn is not None:
            items.append(
                VirtualItem(
                    item_id=f"tech:action:{btn_name}",
                    label=label,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(btn.enabled),
                    checked=None,
                    focused=bool(btn.focused),
                    section=sec_actions,
                    target_point=btn.rect.client_center if btn.rect is not None else None,
                    raw_path=btn.container_path,
                    hint=(
                        tr("Apre l'elenco delle tecnologie già completate.", "Opens the list of completed technologies.")
                        if btn_name == "researched"
                        else tr("Apre le politiche di ricerca dell'impero.", "Opens empire research policies.")
                        if btn_name == "policies"
                        else tr("Chiude la finestra ricerca (Escape).", "Closes the research window (Escape).")
                    ) if btn.enabled else "",
                )
            )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    leader = next((_clean(w.text) for w in vis if w.kind == WidgetKind.TEXT and w.name.lower() == "name_without_title_text" and _clean(w.text)), "")
    sub = tr(f"Capo ricerca: {leader}", f"Head of research: {leader}") if leader else tr(f"{len(areas)} rami", f"{len(areas)} branches")
    return VirtualView(
        view_id="technology_view",
        title=tr("Ricerca Scientifica", "Scientific Research"),
        subtitle=sub,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
        focus_key="technology_view:overview",
    )


def format_technology_summary(view: VirtualView) -> str:
    """Format concise bilingual readout of the 3 research areas."""
    if view.title in (
        "Scegli Tecnologia",
        "Choose Technology",
        "Tecnologie Ricercate",
        "Researched Technologies",
    ):
        return f"{view.title}, {view.subtitle}."
    parts: list[str] = []
    for sec in view.sections:
        if sec in ("Azioni Tecnologia", "Technology Actions"):
            continue
        active = next((i for i in view.items if i.section == sec and i.item_id.startswith("tech:active:")), None)
        if active is not None:
            parts.append(f"{sec}: {active.label}, {active.value}" if active.value else f"{sec}: {active.label}")
        else:
            parts.append(tr(f"{sec}: nessuna ricerca attiva", f"{sec}: no active research"))
    head = tr("Ricerca Scientifica: ", "Scientific Research: ")
    return head + "; ".join(parts) + "." if parts else tr("Stato ricerca non disponibile.", "Research status unavailable.")


def build_research_completed_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build accessible view for the 'Research Completed' popup from technology_view.gui."""
    win = window if window is not None else snapshot.active_window()
    vis = [w for w in (win.widgets if win is not None else ()) if w.visible]

    def _first_txt(name: str) -> str:
        low = name.lower()
        for w in vis:
            if w.kind == WidgetKind.TEXT and w.name.lower() == low and w.text.strip():
                return w.text.strip()
        return ""

    def _first_btn(names: tuple[str, ...]) -> RawWidgetNode | None:
        lows = {n.lower() for n in names}
        for n in names:
            for w in vis:
                if w.kind == WidgetKind.BUTTON and w.name.lower() == n.lower():
                    return w
        return next((w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() in lows), None)

    header = _first_txt("header")
    title = header or tr("Ricerca Completata", "Research Completed")
    tech_name = _first_txt("name")
    cost = _first_txt("cost")
    res_desc = _first_txt("researched_desc")
    effects = [
        w.text.strip()
        for w in vis
        if w.kind == WidgetKind.TEXT and w.name.lower() == "desc" and w.text.strip()
    ]

    sec_info = tr("Tecnologia Completata", "Completed Technology")
    sec_act = tr("Azioni", "Actions")
    items: list[VirtualItem] = []

    if tech_name:
        items.append(
            VirtualItem(
                item_id="tech_done:info:name",
                label=tr("Tecnologia", "Technology"),
                value=tech_name,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_info,
                target_point=None,
                announce_value=True,
            )
        )
    if cost:
        items.append(
            VirtualItem(
                item_id="tech_done:info:cost",
                label=tr("Costo", "Cost"),
                value=cost,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_info,
                target_point=None,
                announce_value=True,
            )
        )
    for idx, eff in enumerate(effects, start=1):
        items.append(
            VirtualItem(
                item_id=f"tech_done:info:effect_{idx}",
                label=tr("Effetto", "Effect"),
                value=eff,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_info,
                target_point=None,
                announce_value=True,
            )
        )
    if res_desc:
        items.append(
            VirtualItem(
                item_id="tech_done:info:desc",
                label=tr("Descrizione", "Description"),
                value=res_desc,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_info,
                target_point=None,
                announce_value=True,
            )
        )

    new_btn = _first_btn(("new_research",))
    if new_btn is not None:
        items.append(
            VirtualItem(
                item_id="tech_done:action:new_research",
                label=(new_btn.text or "").strip() or tr("Nuova Ricerca", "New Research"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(new_btn.enabled),
                checked=None,
                focused=bool(new_btn.focused),
                section=sec_act,
                target_point=new_btn.rect.client_center if new_btn.rect else None,
                raw_path=new_btn.container_path,
                announce_value=False,
            )
        )
    close_btn = _first_btn(("close_button", "close"))
    if close_btn is not None:
        items.append(
            VirtualItem(
                item_id="tech_done:action:close",
                label=(close_btn.text or "").strip() or tr("Chiudi", "Close"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=bool(close_btn.focused),
                section=sec_act,
                target_point=close_btn.rect.client_center if close_btn.rect else None,
                raw_path=close_btn.container_path,
                announce_value=False,
            )
        )

    sections = tuple(dict.fromkeys(it.section for it in items if it.section))
    return VirtualView(
        view_id="research_completed_view",
        title=title,
        subtitle=tech_name,
        sections=sections,
        items=tuple(items),
        escape_closes=True,
        focus_key="research_completed_view",
    )


def format_research_completed_summary(view: VirtualView) -> str:
    """Return a clean linear Ctrl+R summary for the Research Completed popup."""
    parts: list[str] = [view.title.strip()]
    for it in view.items:
        if it.kind == VirtualItemKind.TEXT and it.value.strip():
            parts.append(f"{it.label}: {it.value.strip()}")
    actions = [it.label for it in view.items if it.kind == VirtualItemKind.BUTTON and it.enabled]
    if actions:
        parts.append(tr("Azioni: ", "Actions: ") + ", ".join(actions))
    cleaned = [p.strip() for p in parts if p and p.strip()]
    if not cleaned:
        return view.title
    out = cleaned[0]
    for seg in cleaned[1:]:
        sep = " " if out[-1] in ".!?" else ". "
        out = f"{out}{sep}{seg}"
    return out if out[-1] in ".!?" else f"{out}."
