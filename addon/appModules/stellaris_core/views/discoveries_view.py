"""Virtualized NVDA-first view builder for Stellaris Discoveries, Relics, Collection, Vivarium, and Astral Actions."""

from __future__ import annotations

import re

from ..i18n import tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .models import VirtualItem, VirtualItemKind, VirtualView

_ENTRY_ROW_RE = re.compile(r"^(.*?/(?:row|entry)_\d+)/([^/]+)$", re.IGNORECASE)
_TAB_DEFS: tuple[tuple[str, str, str, str, str], ...] = (
    ("relics", "tab_relics", "Reliquie", "Relics", "Z"),
    ("collection", "tab_collection", "Collezione", "Collection", "X"),
    ("vivarium", "tab_vivarium", "Vivario", "Vivarium", "C"),
    ("astral_actions", "tab_astral_actions", "Azioni Astrali", "Astral Actions", "V"),
)


def _humanize_sprite(sprite: str, fallback: str) -> str:
    # Keep localized fallback rather than emitting raw sprite slugs.
    return fallback


def _safe_point(node: RawWidgetNode | None, vp: tuple[int, int] | None = None):
    if node is None or node.rect is None:
        return None
    pt = node.rect.client_center
    if pt is None:
        return None
    if vp is not None and vp[0] > 0 and vp[1] > 0:
        vw, vh = int(vp[0]), int(vp[1])
        if pt.x < 0 or pt.x >= vw or pt.y < 0 or pt.y >= vh:
            x0 = max(0, int(node.rect.x))
            x1 = min(vw - 1, int(node.rect.x + node.rect.width))
            y0 = max(0, int(node.rect.y))
            y1 = min(vh - 1, int(node.rect.y + node.rect.height))
            if x1 >= x0 and y1 >= y0:
                from ..models import ScreenPoint
                return ScreenPoint(x=(x0 + x1) // 2, y=(y0 + y1) // 2)
    return pt


def _parse_int_text(val: str) -> int | None:
    m = re.search(r"\d+", val or "")
    return int(m.group(0)) if m else None


def build_discoveries_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a clean, linear bilingual view for discoveries_view.gui."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("discoveries_view", tr("Scoperte e Reliquie", "Discoveries and Relics"), "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    by_name: dict[str, list[RawWidgetNode]] = {}
    for w in vis:
        by_name.setdefault(w.name.lower(), []).append(w)

    items: list[VirtualItem] = []

    sec_tabs = tr("Schede", "Tabs")
    sec_summary = tr("Riepilogo", "Summary")
    sec_relics = tr("Reliquie", "Relics")
    sec_artifacts = tr("Azioni Manufatti", "Artifact Actions")
    sec_astral = tr("Azioni Astrali", "Astral Actions")
    sec_collection = tr("Collezione ed Esposizioni", "Collection and Exhibitions")
    sec_vivarium = tr("Vivario", "Vivarium")
    sec_actions = tr("Azioni", "Actions")

    # 1. Tabs (Z/X/C/V) — deduplicated so active/inactive never emit twice
    active_tab_label = ""
    for key, base_name, it_label, en_label, hotkey in _TAB_DEFS:
        default_label = tr(it_label, en_label)
        active_node = next(iter(by_name.get(f"{base_name}_active", ())), None)
        inactive_node = next(iter(by_name.get(base_name, ())), None)
        if active_node is None and inactive_node is None:
            continue
        is_active = active_node is not None
        node = active_node if is_active else inactive_node
        if is_active:
            active_tab_label = default_label
        items.append(
            VirtualItem(
                item_id=f"discoveries:tab:{key}",
                label=default_label,
                value=tr("attiva", "active") if is_active else tr(f"scorciatoia {hotkey}", f"shortcut {hotkey}"),
                kind=VirtualItemKind.TAB,
                enabled=bool(node.enabled) if node is not None else True,
                checked=is_active,
                focused=bool(node.focused) if node is not None else False,
                section=sec_tabs,
                target_point=_safe_point(node),
                raw_path=node.container_path if node is not None else "",
                hint=tr("Invio apre questa scheda di Scoperte e Reliquie.", "Enter opens this Discoveries and Relics tab.") if (node is not None and node.enabled and not node.clipped) else "",
            )
        )

    # 2. Summary metrics
    relics_found_val = ""
    found_txt = next(iter(by_name.get("relics_found_text", ())), None)
    found_val = next(iter(by_name.get("relics_found_value", ())), None)
    if found_val is not None and found_val.text.strip():
        relics_found_val = found_val.text.strip()
        lbl = found_txt.text.strip() if (found_txt is not None and found_txt.text.strip()) else tr("Reliquie ritrovate", "Relics found")
        items.append(
            VirtualItem(
                item_id="discoveries:summary:relics_found",
                label=lbl,
                value=relics_found_val,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_summary,
                target_point=None,
                raw_path=found_val.container_path,
            )
        )

    active_triumph_txt = next(iter(by_name.get("active_triumph_text", ())), None)
    active_triumph_val = next(iter(by_name.get("active_triumph_value", ())), None)
    no_triumph_txt = next(iter(by_name.get("no_triumph_text", ())), None)
    if active_triumph_val is not None and active_triumph_val.text.strip():
        lbl = active_triumph_txt.text.strip() if (active_triumph_txt and active_triumph_txt.text.strip()) else tr("Tripudio attivo", "Active triumph")
        items.append(
            VirtualItem(
                item_id="discoveries:summary:triumph",
                label=lbl,
                value=active_triumph_val.text.strip(),
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_summary,
                target_point=None,
                raw_path=active_triumph_val.container_path,
            )
        )
    elif no_triumph_txt is not None and no_triumph_txt.text.strip():
        items.append(
            VirtualItem(
                item_id="discoveries:summary:triumph",
                label=tr("Tripudio da reliquia", "Relic triumph"),
                value=no_triumph_txt.text.strip(),
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_summary,
                target_point=None,
                raw_path=no_triumph_txt.container_path,
            )
        )

    for w in vis:
        pl = w.container_path.lower()
        if w.kind == WidgetKind.TEXT and w.name.lower() == "amount" and w.text.strip():
            if "artifacts_topbar" in pl:
                hdr = next(iter(by_name.get("artifacts_header", ())), None)
                lbl = hdr.text.strip() if (hdr and hdr.text.strip()) else tr("Manufatti minori", "Minor artifacts")
                items.append(
                    VirtualItem(
                        item_id="discoveries:summary:artifacts",
                        label=lbl,
                        value=w.text.strip(),
                        kind=VirtualItemKind.TEXT,
                        enabled=True,
                        checked=None,
                        focused=False,
                        section=sec_summary,
                        target_point=None,
                        raw_path=w.container_path,
                    )
                )
            elif "astral_threads_topbar" in pl:
                items.append(
                    VirtualItem(
                        item_id="discoveries:summary:astral_threads",
                        label=tr("Fili astrali", "Astral threads"),
                        value=w.text.strip(),
                        kind=VirtualItemKind.TEXT,
                        enabled=True,
                        checked=None,
                        focused=False,
                        section=sec_summary,
                        target_point=None,
                        raw_path=w.container_path,
                    )
                )
        elif w.kind == WidgetKind.TEXT and w.name.lower() == "rifts_completed" and w.text.strip():
            items.append(
                VirtualItem(
                    item_id="discoveries:summary:rifts",
                    label=tr("Fenditure astrali completate", "Astral rifts completed"),
                    value=w.text.strip(),
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec_summary,
                    target_point=None,
                    raw_path=w.container_path,
                )
            )

    # Group row/entry widgets by parent entry path
    entries: dict[str, dict[str, RawWidgetNode]] = {}
    for w in vis:
        m = _ENTRY_ROW_RE.match(w.container_path)
        if not m:
            continue
        prefix, leaf = m.group(1), m.group(2).lower()
        entries.setdefault(prefix, {})[leaf] = w

    def _entry_order(prefix: str) -> tuple[str, int]:
        m = re.search(r"(\d+)$", prefix)
        return (prefix.rsplit("/", 1)[0], int(m.group(1)) if m else 0)

    # 3. Relics Grid (handles both live 'tile' buttons and 'bg'/'relic_portrait' entries)
    relic_prefixes = sorted(
        (p for p in entries if "relics_grid/" in p.lower()),
        key=_entry_order,
    )
    relics_count_num = _parse_int_text(relics_found_val)
    empty_relic_slots = 0
    active_relic_idx = 0
    for idx, pfx in enumerate(relic_prefixes):
        rmap = entries[pfx]
        frame_unused = rmap.get("frame_unused")
        portrait = rmap.get("relic_portrait")
        btn = rmap.get("tile") or rmap.get("bg")
        if btn is None:
            continue
        has_portrait_sprite = bool(
            portrait is not None
            and portrait.sprite_name
            and "transparent" not in portrait.sprite_name.lower()
            and "invisible" not in portrait.sprite_name.lower()
        )
        is_empty = False
        if frame_unused is not None and frame_unused.visible:
            is_empty = True
        elif relics_count_num is not None and idx >= relics_count_num and not has_portrait_sprite and not btn.text.strip():
            is_empty = True
        if is_empty:
            empty_relic_slots += 1
            continue
        active_relic_idx += 1
        lbl = (
            btn.text.strip()
            or (
                _humanize_sprite(portrait.sprite_name, tr(f"Reliquia {active_relic_idx}", f"Relic {active_relic_idx}"))
                if has_portrait_sprite
                else tr(f"Reliquia {active_relic_idx}", f"Relic {active_relic_idx}")
            )
        )
        items.append(
            VirtualItem(
                item_id=f"discoveries:relic:{idx}",
                label=lbl,
                value=tr(
                    "Premi NVDA+D per dettagli ed effetti, Invio per attivare.",
                    "Press NVDA+D for details and effects, Enter to activate.",
                ),
                kind=VirtualItemKind.BUTTON,
                enabled=bool(btn.enabled),
                checked=None,
                focused=bool(btn.focused),
                section=sec_relics,
                target_point=_safe_point(btn),
                raw_path=btn.container_path,
                hint=tr("Premi NVDA+D per dettagli ed effetti, Invio per attivare.", "Press NVDA+D for details and effects, Enter to activate.") if (btn.enabled and not btn.clipped) else "",
            )
        )
    if relic_prefixes and active_relic_idx == 0 and empty_relic_slots > 0:
        items.append(
            VirtualItem(
                item_id="discoveries:relic:empty_summary",
                label=tr("Nessuna reliquia sbloccata", "No relics unlocked"),
                value=tr(f"{empty_relic_slots} slot vuoti disponibili", f"{empty_relic_slots} empty slots available"),
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_relics,
                target_point=None,
                raw_path="",
            )
        )
    elif empty_relic_slots > 0:
        items.append(
            VirtualItem(
                item_id="discoveries:relic:empty_summary",
                label=tr("Slot reliquia vuoti", "Empty relic slots"),
                value=str(empty_relic_slots),
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_relics,
                target_point=None,
                raw_path="",
            )
        )

    # 4. Artifact Actions Grid
    artifact_prefixes = sorted(
        (p for p in entries if "artifact_actions_grid/" in p.lower()),
        key=_entry_order,
    )
    for idx, pfx in enumerate(artifact_prefixes):
        rmap = entries[pfx]
        title_node = rmap.get("title")
        cost_node = rmap.get("cost")
        btn = rmap.get("button")
        if btn is None and title_node is None:
            continue
        lbl = (
            title_node.text.strip()
            if (title_node is not None and title_node.text.strip())
            else (btn.text.strip() if (btn is not None and btn.text.strip()) else tr(f"Azione manufatto {idx + 1}", f"Artifact action {idx + 1}"))
        )
        cost_txt = cost_node.text.strip() if (cost_node is not None and cost_node.text.strip()) else ""
        items.append(
            VirtualItem(
                item_id=f"discoveries:artifact:{idx}",
                label=lbl,
                value=tr(f"Costo: {cost_txt}", f"Cost: {cost_txt}") if cost_txt else "",
                kind=VirtualItemKind.BUTTON if btn is not None else VirtualItemKind.TEXT,
                enabled=bool(btn.enabled) if btn is not None else True,
                checked=None,
                focused=bool(btn.focused) if btn is not None else False,
                section=sec_artifacts,
                target_point=_safe_point(btn),
                raw_path=(btn or title_node).container_path,
                announce_value=bool(cost_txt),
                hint=tr("Invio attiva questa azione manufatti.", "Enter activates this artifact action.") if (btn is not None and btn.enabled and not btn.clipped) else "",
            )
        )

    # 5. Astral Actions
    astral_prefixes = sorted(
        (p for p in entries if "unlimited_use_actions_grid/" in p.lower() or "limited_use_actions_grid/" in p.lower()),
        key=_entry_order,
    )
    for idx, pfx in enumerate(astral_prefixes):
        rmap = entries[pfx]
        btn = rmap.get("astral_action_grid_entry_background") or rmap.get("button")
        cost_node = rmap.get("astral_actions_cost")
        locked = rmap.get("astral_action_locked")
        unlocked = rmap.get("astral_action_unlocked")
        is_limited = "limited_use_actions_grid/" in pfx.lower()
        kind_lbl = tr("uso limitato", "limited use") if is_limited else tr("uso illimitato", "unlimited use")
        state_lbl = tr("bloccata", "locked") if (locked is not None and locked.visible) else tr("sbloccata", "unlocked")
        base_lbl = (
            _humanize_sprite(unlocked.sprite_name, tr(f"Azione astrale {idx + 1}", f"Astral action {idx + 1}"))
            if (unlocked is not None and unlocked.sprite_name)
            else tr(f"Azione astrale {idx + 1}", f"Astral action {idx + 1}")
        )
        cost_txt = cost_node.text.strip() if (cost_node is not None and cost_node.text.strip()) else ""
        val_parts = [state_lbl, kind_lbl]
        if cost_txt:
            val_parts.append(tr(f"costo {cost_txt}", f"cost {cost_txt}"))
        items.append(
            VirtualItem(
                item_id=f"discoveries:astral:{idx}",
                label=base_lbl,
                value=", ".join(val_parts),
                kind=VirtualItemKind.BUTTON if btn is not None else VirtualItemKind.TEXT,
                enabled=bool(btn.enabled) if btn is not None else True,
                checked=None,
                focused=bool(btn.focused) if btn is not None else False,
                section=sec_astral,
                target_point=_safe_point(btn),
                raw_path=(btn or cost_node or locked or unlocked).container_path,
                announce_value=True,
                hint=tr("Invio attiva questa azione astrale.", "Enter activates this astral action.") if (btn is not None and btn.enabled and not btn.clipped) else "",
            )
        )

    # 6. Collection & Exhibitions
    exhibit_prefixes = sorted(
        (p for p in entries if any(k in p.lower() for k in ("exhibits_grid", "exhibition", "specimen_storage"))),
        key=_entry_order,
    )
    for idx, pfx in enumerate(exhibit_prefixes):
        rmap = entries[pfx]
        ex_name = rmap.get("exhibition_name")
        btn = rmap.get("exhibit_button") or rmap.get("inactive_exhibit_button") or rmap.get("pedestal")
        specimen = rmap.get("specimen")
        income = rmap.get("income")
        if ex_name is not None and ex_name.text.strip() and btn is None:
            items.append(
                VirtualItem(
                    item_id=f"discoveries:exhibition:{idx}",
                    label=ex_name.text.strip(),
                    value=tr("Categoria esposizione", "Exhibition category"),
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec_collection,
                    target_point=None,
                    raw_path=ex_name.container_path,
                )
            )
            continue
        if btn is None:
            continue
        has_spec = bool(specimen is not None and specimen.sprite_name and "invisible" not in specimen.sprite_name.lower())
        lbl = (
            _humanize_sprite(specimen.sprite_name, tr(f"Esemplare slot {idx + 1}", f"Specimen slot {idx + 1}"))
            if has_spec
            else tr(f"Piedistallo vuoto {idx + 1}", f"Empty pedestal {idx + 1}")
        )
        inc_txt = income.text.strip() if (income is not None and income.text.strip()) else ""
        val = tr(f"Rendita: {inc_txt}", f"Output: {inc_txt}") if inc_txt else (tr("occupato", "occupied") if has_spec else tr("vuoto", "empty"))
        items.append(
            VirtualItem(
                item_id=f"discoveries:exhibit:{idx}",
                label=lbl,
                value=val,
                kind=VirtualItemKind.BUTTON,
                enabled=bool(btn.enabled),
                checked=has_spec,
                focused=bool(btn.focused),
                section=sec_collection,
                target_point=_safe_point(btn),
                raw_path=btn.container_path,
                announce_value=bool(val),
                hint=tr("Invio gestisce o sostituisce questo esemplare.", "Enter manages or replaces this specimen.") if (btn.enabled and not btn.clipped) else "",
            )
        )

    # 7. Vivarium
    viv_prefixes = sorted(
        (p for p in entries if any(k in p.lower() for k in ("vivarium_critters_list", "vivarium_category", "auto_cull_setting"))),
        key=_entry_order,
    )
    for idx, pfx in enumerate(viv_prefixes):
        rmap = entries[pfx]
        chk = rmap.get("auto_cull_category_checkbox")
        title_node = rmap.get("auto_cull_category_title")
        if chk is not None:
            lbl = title_node.text.strip() if (title_node is not None and title_node.text.strip()) else tr(f"Filtro sfoltimento {idx + 1}", f"Auto-cull filter {idx + 1}")
            items.append(
                VirtualItem(
                    item_id=f"discoveries:vivarium:cull_opt:{idx}",
                    label=lbl,
                    value=tr("stato non disponibile", "state unavailable") if chk.checked is None else (tr("attivo", "enabled") if chk.checked else tr("disattivo", "disabled")),
                    kind=VirtualItemKind.CHECKBOX,
                    enabled=bool(chk.enabled),
                    checked=chk.checked,
                    focused=bool(chk.focused),
                    section=sec_vivarium,
                    target_point=_safe_point(chk),
                    raw_path=chk.container_path,
                    hint=tr("Invio o Spazio attiva o disattiva lo sfoltimento automatico.", "Enter or Space toggles auto-cull for this category.") if (chk.enabled and not chk.clipped) else "",
                )
            )
            continue
        cname = rmap.get("critter_name")
        csize = rmap.get("critter_ship_size_name")
        details = rmap.get("details_button")
        cull = rmap.get("cull_button")
        if cname is None and details is None and cull is None:
            continue
        lbl = cname.text.strip() if (cname is not None and cname.text.strip()) else tr(f"Creatura {idx + 1}", f"Critter {idx + 1}")
        sz = csize.text.strip() if (csize is not None and csize.text.strip()) else ""
        if details is not None:
            items.append(
                VirtualItem(
                    item_id=f"discoveries:vivarium:details:{idx}",
                    label=tr(f"Dettagli {lbl}", f"Details {lbl}"),
                    value=sz,
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(details.enabled),
                    checked=None,
                    focused=bool(details.focused),
                    section=sec_vivarium,
                    target_point=_safe_point(details),
                    raw_path=details.container_path,
                    announce_value=bool(sz),
                    hint=tr("Invio apre i dettagli di questa creatura.", "Enter opens details for this critter.") if (details.enabled and not details.clipped) else "",
                )
            )
        if cull is not None:
            items.append(
                VirtualItem(
                    item_id=f"discoveries:vivarium:cull:{idx}",
                    label=tr(f"Elimina {lbl}", f"Cull {lbl}"),
                    value=sz,
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(cull.enabled),
                    checked=None,
                    focused=bool(cull.focused),
                    section=sec_vivarium,
                    target_point=_safe_point(cull),
                    raw_path=cull.container_path,
                    announce_value=bool(sz),
                )
            )

    # 8. Actions — ALWAYS label close as localized "Chiudi"/"Close" (Stellaris puts "Relics" in close.text!)
    vp = (
        (
            int(snapshot.viewport.viewport_width or snapshot.viewport.logical_width),
            int(snapshot.viewport.viewport_height or snapshot.viewport.logical_height),
        )
        if snapshot.viewport is not None
        and (snapshot.viewport.viewport_width > 0 or snapshot.viewport.logical_width > 0)
        and (snapshot.viewport.viewport_height > 0 or snapshot.viewport.logical_height > 0)
        else None
    )
    close_btn = (
        next(iter(by_name.get("close", ())), None)
        or next(iter(by_name.get("close_button", ())), None)
    )
    if close_btn is not None:
        items.append(
            VirtualItem(
                item_id="discoveries:action:close",
                label=tr("Chiudi", "Close"),
                value=tr("Chiude Scoperte e Reliquie", "Closes Discoveries and Relics"),
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=bool(close_btn.focused),
                section=sec_actions,
                target_point=_safe_point(close_btn, vp),
                raw_path=close_btn.container_path,
                hint=tr("Chiude Scoperte e Reliquie (Escape).", "Closes Discoveries and Relics (Escape).") if (close_btn.enabled and not close_btn.clipped) else "",
            )
        )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)

    subtitle = active_tab_label or tr("Reliquie, Manufatti e Collezione", "Relics, Artifacts and Collection")
    return VirtualView(
        view_id="discoveries_view",
        title=tr("Scoperte e Reliquie", "Discoveries and Relics"),
        subtitle=subtitle,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def format_discoveries_summary(view: VirtualView) -> str:
    """Return concise bilingual speech summary for Numpad Divide on discoveries_view."""
    parts = [view.title]
    if view.subtitle:
        parts.append(tr(f"scheda {view.subtitle}", f"tab {view.subtitle}"))
    for item in view.items:
        if item.item_id.startswith("discoveries:summary:") and item.value:
            parts.append(f"{item.label}: {item.value}")
    n_relics = sum(1 for i in view.items if i.item_id.startswith("discoveries:relic:") and i.kind == VirtualItemKind.BUTTON)
    n_artifacts = sum(1 for i in view.items if i.item_id.startswith("discoveries:artifact:"))
    n_astral = sum(1 for i in view.items if i.item_id.startswith("discoveries:astral:"))
    if n_relics:
        parts.append(tr(f"{n_relics} reliquie sbloccate", f"{n_relics} relics unlocked"))
    if n_artifacts:
        parts.append(tr(f"{n_artifacts} azioni manufatti", f"{n_artifacts} artifact actions"))
    if n_astral:
        parts.append(tr(f"{n_astral} azioni astrali", f"{n_astral} astral actions"))
    return ". ".join(parts) + "."
