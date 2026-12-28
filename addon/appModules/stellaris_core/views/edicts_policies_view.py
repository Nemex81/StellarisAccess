"""Dedicated bilingual (IT/EN) virtualized view for Edicts and Policies (edicts_view.gui)."""

from __future__ import annotations

import re

from ..i18n import tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .generic_view_builder import clip_kwargs
from .models import VirtualItem, VirtualItemKind, VirtualView

_WS_RE = re.compile(r"\s+")
_REDUNDANT_CAT_ICON_RE = re.compile(
    r"^(?:Peso diplomatico|Diplomatic weight)\s+(?=.+)",
    re.IGNORECASE,
)
_POLICY_OPT_RE = re.compile(r"/policy_list/row_(\d+)/options/row_(\d+)/([^/]+)$", re.IGNORECASE)
_POLICY_ROW_RE = re.compile(r"/policy_list/row_(\d+)/([^/]+)$", re.IGNORECASE)
_EDICT_ROW_RE = re.compile(r"/edict_list/row_(\d+)/([^/]+)$", re.IGNORECASE)


def _clean(value: str) -> str:
    return _WS_RE.sub(" ", (value or "").replace("\xa0", " ")).strip()


def _clean_category(value: str) -> str:
    txt = _clean(value)
    return _REDUNDANT_CAT_ICON_RE.sub("", txt).strip() or txt


def _dedup_sections(items: list[VirtualItem]) -> tuple[str, ...]:
    out: list[str] = []
    for item in items:
        if item.section not in out:
            out.append(item.section)
    return tuple(out)


def _find_widget(
    vis: list[RawWidgetNode],
    *,
    name: str,
    kind: WidgetKind | None = None,
    path_substr: str = "",
) -> RawWidgetNode | None:
    target = name.lower()
    sub = path_substr.lower()
    for w in vis:
        if w.name.lower() != target:
            continue
        if kind is not None and w.kind != kind:
            continue
        if sub and sub not in w.container_path.lower():
            continue
        return w
    return None


def _format_cost_upkeep(cost: str, upkeep: str) -> str:
    c = _clean(cost)
    u = _clean(upkeep)
    if c and u:
        return tr(f"Costo: {c}, Mantenimento: {u}", f"Cost: {c}, Upkeep: {u}")
    if c:
        return tr(f"Costo: {c}", f"Cost: {c}")
    if u:
        return tr(f"Mantenimento: {u}", f"Upkeep: {u}")
    return ""


def _build_policies_section(vis: list[RawWidgetNode], section: str) -> tuple[list[VirtualItem], int, int]:
    items: list[VirtualItem] = []

    collapse_btn = _find_widget(vis, name="collapse_all_button", kind=WidgetKind.BUTTON)
    if collapse_btn is not None:
        pt = collapse_btn.rect.client_center if collapse_btn.rect is not None else None
        items.append(
            VirtualItem(
                item_id="edicts:policies:collapse_all",
                label=tr(
                    "Espandi o comprimi tutte le politiche",
                    "Expand or collapse all policies",
                ),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(collapse_btn.enabled and pt is not None),
                checked=None,
                focused=bool(collapse_btn.focused),
                section=section,
                target_point=pt,
                raw_path=collapse_btn.container_path,
                hint=tr(
                    "Invio espande o comprime tutte le categorie di politiche.",
                    "Enter expands or collapses all policy categories.",
                )
                if (collapse_btn.enabled and pt is not None and not collapse_btn.clipped)
                else "",
                **clip_kwargs(collapse_btn),
            )
        )

    breach_hdr = _find_widget(
        vis,
        name="in_breach_header",
        kind=WidgetKind.TEXT,
        path_substr="in_breach_container",
    )
    if breach_hdr is not None:
        raw_breach = _clean(breach_hdr.text)
        items.append(
            VirtualItem(
                item_id="edicts:policies:in_breach",
                label=tr(
                    "Avviso: in violazione della Legge Galattica",
                    "Warning: in breach of Galactic Law",
                ),
                value=raw_breach,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=section,
                target_point=None,
                raw_path=breach_hdr.container_path,
            )
        )

    policy_rows: dict[int, dict[str, RawWidgetNode]] = {}
    policy_opts: dict[int, dict[int, dict[str, RawWidgetNode]]] = {}
    for w in vis:
        om = _POLICY_OPT_RE.search(w.container_path)
        if om:
            ridx, oidx, leaf = int(om.group(1)), int(om.group(2)), om.group(3).lower()
            policy_opts.setdefault(ridx, {}).setdefault(oidx, {})[leaf] = w
            continue
        rm = _POLICY_ROW_RE.search(w.container_path)
        if rm:
            ridx, leaf = int(rm.group(1)), rm.group(2).lower()
            policy_rows.setdefault(ridx, {})[leaf] = w

    cat_count = 0
    pol_count = 0
    for ridx in sorted(policy_rows):
        rmap = policy_rows[ridx]
        cat_node = rmap.get("category_name")
        pol_node = rmap.get("policy_name")
        bg_btn = rmap.get("background")
        pt = bg_btn.rect.client_center if (bg_btn is not None and bg_btn.rect is not None) else None
        btn_enabled = bool(bg_btn is not None and bg_btn.enabled and pt is not None)

        if cat_node is not None:
            cat_label = _clean_category(cat_node.text) or _clean_category(bg_btn.text if bg_btn else "")
            if not cat_label:
                continue
            cat_count += 1
            items.append(
                VirtualItem(
                    item_id=f"edicts:policy_cat:{ridx}",
                    label=cat_label,
                    value=tr("categoria politiche", "policy category"),
                    kind=VirtualItemKind.BUTTON,
                    enabled=btn_enabled,
                    checked=None,
                    focused=bool(bg_btn.focused) if bg_btn is not None else False,
                    section=section,
                    target_point=pt,
                    raw_path=bg_btn.container_path if bg_btn is not None else cat_node.container_path,
                    hint=tr("Invio apre o chiude questa categoria di politiche.", "Enter expands or collapses this policy category.") if (btn_enabled and not (bg_btn.clipped if bg_btn is not None else False)) else "",
                    **clip_kwargs(bg_btn),
                )
            )
            continue

        if pol_node is not None:
            pol_label = _clean(pol_node.text)
            if not pol_label:
                continue
            sel_node = rmap.get("selected_option_name")
            sel_opt = _clean(sel_node.text) if sel_node is not None else ""
            full_label = f"{pol_label}: {sel_opt}" if sel_opt else pol_label
            pol_count += 1
            items.append(
                VirtualItem(
                    item_id=f"edicts:policy:{ridx}",
                    label=full_label,
                    value=sel_opt,
                    kind=VirtualItemKind.BUTTON,
                    enabled=btn_enabled,
                    checked=None,
                    focused=bool(bg_btn.focused) if bg_btn is not None else False,
                    section=section,
                    target_point=pt,
                    raw_path=bg_btn.container_path if bg_btn is not None else pol_node.container_path,
                    hint=tr("Invio espande o chiude le opzioni per questa politica.", "Enter expands or collapses options for this policy.") if (btn_enabled and not (bg_btn.clipped if bg_btn is not None else False)) else "",
                    **clip_kwargs(bg_btn),
                )
            )

            opts_map = policy_opts.get(ridx, {})
            for oidx in sorted(opts_map):
                omap = opts_map[oidx]
                opt_btn = omap.get("option_button")
                opt_name = omap.get("name")
                opt_label = _clean(opt_name.text if opt_name is not None else (opt_btn.text if opt_btn else ""))
                if not opt_label:
                    continue
                is_sel = bool(sel_opt and opt_label.lower() == sel_opt.lower())
                opt_pt = opt_btn.rect.client_center if (opt_btn is not None and opt_btn.rect is not None) else None
                opt_enabled = bool(opt_btn is not None and opt_btn.enabled and opt_pt is not None)
                items.append(
                    VirtualItem(
                        item_id=f"edicts:policy:{ridx}:opt:{oidx}",
                        label=f"{pol_label}: {opt_label}",
                        value=tr("selezionata", "selected") if is_sel else "",
                        kind=VirtualItemKind.CHECKBOX,
                        enabled=opt_enabled,
                        checked=is_sel,
                        focused=bool(opt_btn.focused) if opt_btn is not None else False,
                        section=section,
                        target_point=opt_pt,
                        raw_path=opt_btn.container_path if opt_btn is not None else (opt_name.container_path if opt_name else ""),
                        hint=tr("Invio o Spazio seleziona questa opzione di politica.", "Enter or Space selects this policy option.") if (opt_enabled and not (opt_btn.clipped if opt_btn is not None else False)) else "",
                        **clip_kwargs(opt_btn),
                    )
                )

    return items, cat_count, pol_count


def _build_edicts_section(vis: list[RawWidgetNode], section: str) -> tuple[list[VirtualItem], str, int, int]:
    items: list[VirtualItem] = []

    fund_node = _find_widget(vis, name="edict_fund", kind=WidgetKind.TEXT, path_substr="edicts_view")
    fund_text = _clean(fund_node.text) if fund_node is not None else ""
    if fund_text:
        items.append(
            VirtualItem(
                item_id="edicts:fund",
                label=tr("Fondo Editti", "Edict Fund"),
                value=fund_text,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=section,
                target_point=None,
                raw_path=fund_node.container_path if fund_node is not None else "",
            )
        )

    edict_rows: dict[int, dict[str, RawWidgetNode]] = {}
    for w in vis:
        em = _EDICT_ROW_RE.search(w.container_path)
        if em:
            ridx, leaf = int(em.group(1)), em.group(2).lower()
            edict_rows.setdefault(ridx, {})[leaf] = w

    total_edicts = 0
    active_edicts = 0
    for ridx in sorted(edict_rows):
        rmap = edict_rows[ridx]
        name_node = rmap.get("edicts_name")
        sel_btn = rmap.get("select_button")
        edict_name = _clean(name_node.text if name_node is not None else (sel_btn.text if sel_btn else ""))
        if not edict_name:
            continue
        is_active = "active" in rmap
        cost_node = rmap.get("cost")
        upkeep_node = rmap.get("upkeep")
        cost_upkeep = _format_cost_upkeep(
            cost_node.text if cost_node is not None else "",
            upkeep_node.text if upkeep_node is not None else "",
        )
        label = f"{edict_name}, {cost_upkeep}" if cost_upkeep else edict_name
        pt = sel_btn.rect.client_center if (sel_btn is not None and sel_btn.rect is not None) else None
        enabled = bool(sel_btn is not None and sel_btn.enabled and pt is not None)
        total_edicts += 1
        if is_active:
            active_edicts += 1
        items.append(
            VirtualItem(
                item_id=f"edicts:edict:{ridx}",
                label=label,
                value=cost_upkeep,
                kind=VirtualItemKind.CHECKBOX,
                enabled=enabled,
                checked=is_active,
                focused=bool(sel_btn.focused) if sel_btn is not None else False,
                section=section,
                target_point=pt,
                raw_path=sel_btn.container_path if sel_btn is not None else (name_node.container_path if name_node else ""),
                hint=tr("Invio o Spazio attiva o disattiva questo editto.", "Enter or Space toggles this edict.") if (enabled and not (sel_btn.clipped if sel_btn is not None else False)) else "",
            )
        )

    return items, fund_text, active_edicts, total_edicts


def _build_tabs_section(vis: list[RawWidgetNode], section: str) -> list[VirtualItem]:
    items: list[VirtualItem] = []
    tab_specs: tuple[tuple[str, tuple[str, ...], str, bool], ...] = (
        ("gov:tab:council", ("tab_council",), tr("Consiglio", "Council"), False),
        ("gov:tab:edicts", ("tab_edicts_and_policies", "tab_edicts_policies"), tr("Editti e Politiche", "Edicts and Policies"), True),
        ("gov:tab:factions", ("tab_factions",), tr("Fazioni", "Factions"), False),
        ("gov:tab:ideologies", ("tab_ideologies",), tr("Ideologie", "Ideologies"), False),
    )
    for iid, names, fb_lbl, is_active in tab_specs:
        nset = {n.lower() for n in names}
        btn = next((w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() in nset), None)
        if btn is None:
            continue
        base_lbl = _clean(btn.text) or fb_lbl
        lbl = f"{base_lbl}, {tr('attiva', 'active')}" if is_active else base_lbl
        pt = btn.rect.client_center if btn.rect is not None else None
        items.append(
            VirtualItem(
                item_id=iid,
                label=lbl,
                value=tr("attiva", "active") if is_active else "",
                kind=VirtualItemKind.TAB,
                enabled=bool(btn.enabled and pt is not None),
                checked=is_active,
                focused=bool(btn.focused),
                section=section,
                target_point=pt,
                raw_path=btn.container_path,
                hint=tr("Invio apre questa scheda di governo.", "Enter opens this government tab.") if (btn.enabled and pt is not None and not btn.clipped) else "",
            )
        )
    return items


def build_edicts_policies_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a dedicated, NVDA-first bilingual view for Edicts and Policies."""
    title = tr("Editti e Politiche", "Edicts and Policies")
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("edicts_view", title, "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    sec_policies = tr("Politiche", "Policies")
    sec_edicts = tr("Editti", "Edicts")
    sec_tabs = tr("Schede", "Tabs")
    sec_actions = tr("Azioni", "Actions")

    pol_items, cat_count, pol_count = _build_policies_section(vis, sec_policies)
    edict_items, fund_text, active_edicts, total_edicts = _build_edicts_section(vis, sec_edicts)
    tab_items = _build_tabs_section(vis, sec_tabs)

    items: list[VirtualItem] = []
    items.extend(pol_items)
    items.extend(edict_items)
    items.extend(tab_items)

    close_btn = next(
        (w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() in ("close", "close_button")),
        None,
    )
    if close_btn is not None and close_btn.rect is not None and close_btn.rect.client_center is not None:
        items.append(
            VirtualItem(
                item_id="gov:action:close",
                label=tr("Chiudi Editti e Politiche", "Close Edicts and Policies"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=bool(close_btn.focused),
                section=sec_actions,
                target_point=close_btn.rect.client_center,
                raw_path=close_btn.container_path,
            )
        )

    sub_parts: list[str] = []
    if fund_text:
        sub_parts.append(tr(f"Fondo Editti {fund_text}", f"Edict Fund {fund_text}"))
    if total_edicts > 0:
        sub_parts.append(tr(f"{active_edicts} di {total_edicts} editti attivi", f"{active_edicts} of {total_edicts} active edicts"))
    if cat_count > 0:
        cat_lbl = tr("1 categoria politiche", "1 policy category") if cat_count == 1 else tr(f"{cat_count} categorie politiche", f"{cat_count} policy categories")
        sub_parts.append(cat_lbl)
    elif pol_count > 0:
        pol_lbl = tr("1 politica", "1 policy") if pol_count == 1 else tr(f"{pol_count} politiche", f"{pol_count} policies")
        sub_parts.append(pol_lbl)

    return VirtualView(
        view_id="edicts_view",
        title=title,
        subtitle=", ".join(sub_parts),
        sections=_dedup_sections(items),
        items=tuple(items),
        escape_closes=True,
    )


def format_edicts_policies_summary(view: VirtualView) -> str:
    """Return concise linear bilingual (IT/EN) readout for Numpad Divide on edicts_view."""
    parts: list[str] = [f"{view.title}."]
    breach = next((i for i in view.items if i.item_id == "edicts:policies:in_breach"), None)
    if breach is not None:
        parts.append(f"{breach.label}.")
    fund = next((i for i in view.items if i.item_id == "edicts:fund"), None)
    if fund is not None and fund.value:
        parts.append(tr(f"Fondo Editti: {fund.value}.", f"Edict Fund: {fund.value}."))
    edicts = [i for i in view.items if i.item_id.startswith("edicts:edict:")]
    if edicts:
        active_n = sum(1 for i in edicts if i.checked)
        parts.append(
            tr(
                f"Editti attivi: {active_n} su {len(edicts)}.",
                f"Active edicts: {active_n} of {len(edicts)}.",
            )
        )
    cats = sum(1 for i in view.items if i.item_id.startswith("edicts:policy_cat:"))
    pols = sum(1 for i in view.items if re.match(r"^edicts:policy:\d+$", i.item_id))
    if cats or pols:
        if cats and pols:
            parts.append(
                tr(
                    f"Politiche: {cats} categorie e {pols} politiche visibili.",
                    f"Policies: {cats} categories and {pols} visible policies.",
                )
            )
        elif cats:
            parts.append(
                tr(
                    f"Politiche: {cats} categorie disponibili.",
                    f"Policies: {cats} categories available.",
                )
            )
        else:
            parts.append(
                tr(
                    f"Politiche: {pols} politiche visibili.",
                    f"Policies: {pols} visible policies.",
                )
            )
    return " ".join(parts)
