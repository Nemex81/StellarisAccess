"""AST-pure virtualized view builder for targeting individual celestial bodies inside a star system."""

from __future__ import annotations

from ..galaxy_atlas import StarSystemNode
from ..i18n import tr
from ..models import SystemBodyMapIcon
from .models import VirtualItem, VirtualItemKind, VirtualView


def _format_deposits(icon: SystemBodyMapIcon) -> tuple[str, int]:
    if not icon.deposits:
        return ("", 0)
    parts: list[str] = []
    unexploited = 0
    for d in icon.deposits:
        if d.exploited:
            parts.append(tr(f"+{d.amount} {d.resource_label} (sfruttato)", f"+{d.amount} {d.resource_label} (exploited)"))
        else:
            unexploited += 1
            parts.append(tr(f"+{d.amount} {d.resource_label} (non sfruttato)", f"+{d.amount} {d.resource_label} (unexploited)"))
    return (", ".join(parts), unexploited)


def build_system_bodies_view(
    system_name: str,
    map_icons: tuple[SystemBodyMapIcon, ...],
    system_node: StarSystemNode | None = None,
) -> VirtualView:
    """Fuse live system-view map icons with fog-of-war-safe GalaxySnapshot body metadata."""
    raw_sys_name = (system_name or (system_node.name if system_node is not None else "")).strip()
    has_sys_name = bool(raw_sys_name)
    display_sys = raw_sys_name or tr("Sistema Attivo", "Active System")
    body_meta = {}
    if system_node is not None and not system_node.bodies_hidden_by_intel:
        for b in system_node.bodies:
            body_meta[b.name.strip().lower()] = b

    matched_names: set[str] = set()
    opp_items: list[VirtualItem] = []
    other_items: list[VirtualItem] = []
    offscreen_items: list[VirtualItem] = []
    total_unexploited = 0
    total_anomalies = 0

    for idx, icon in enumerate(map_icons):
        key = icon.name.strip().lower()
        matched_names.add(key)
        meta = body_meta.get(key)
        dep_txt, unexp = _format_deposits(icon)
        total_unexploited += unexp
        has_special = bool(icon.anomaly_point or icon.arch_site_point or icon.special_project_point)
        if icon.anomaly_point is not None:
            total_anomalies += 1

        desc_parts: list[str] = []
        if meta is not None:
            if meta.planet_class:
                desc_parts.append(meta.planet_class)
            if meta.size > 0 and not meta.is_star:
                desc_parts.append(tr(f"taglia {meta.size}", f"size {meta.size}"))
            if meta.is_colony and meta.owner_name:
                desc_parts.append(tr(f"colonia di {meta.owner_name}", f"colony of {meta.owner_name}"))
            elif meta.is_colony:
                desc_parts.append(tr("colonia", "colony"))
            if meta.surveyed:
                desc_parts.append(tr("ispezionato", "surveyed"))
            elif not meta.is_star:
                desc_parts.append(tr("non ispezionato", "unsurveyed"))
        if icon.is_capital and "colonia" not in " ".join(desc_parts).lower() and "colony" not in " ".join(desc_parts).lower():
            desc_parts.append(tr("capitale", "capital"))
        if dep_txt:
            desc_parts.append(dep_txt)
        if icon.anomaly_point is not None:
            desc_parts.append(tr("anomalia rilevata", "anomaly detected"))
        if icon.arch_site_point is not None:
            desc_parts.append(tr("sito archeologico", "archaeological site"))
        if icon.special_project_point is not None:
            desc_parts.append(tr("progetto speciale", "special project"))

        if icon.on_screen and icon.target_point is not None:
            is_opp = bool(
                icon.is_capital
                or (meta is not None and meta.is_colony)
                or unexp > 0
                or has_special
            )
            section = tr("Corpi con Opportunità", "Bodies with Opportunities") if is_opp else tr("Altri Corpi Inquadrati", "Other Visible Bodies")
            val = ", ".join(desc_parts) if desc_parts else tr("Visibile nello schermo", "Visible on screen")
            btn = VirtualItem(
                item_id=f"sysbody:body:{idx}",
                label=icon.name,
                value=val,
                kind=VirtualItemKind.BUTTON,
                enabled=True,
                checked=None,
                focused=False,
                section=section,
                target_point=icon.target_point,
                raw_path=f"mapicons/{icon.name}",
                announce_value=True,
            )
            target_list = opp_items if is_opp else other_items
            target_list.append(btn)
            if icon.anomaly_point is not None:
                target_list.append(
                    VirtualItem(
                        item_id=f"sysbody:anomaly:{idx}",
                        label=tr(f"Anomalia su {icon.name}", f"Anomaly on {icon.name}"),
                        value=tr("Invio per aprire la finestra anomalia", "Enter to open the anomaly window"),
                        kind=VirtualItemKind.BUTTON,
                        enabled=True,
                        checked=None,
                        focused=False,
                        section=section,
                        target_point=icon.anomaly_point,
                        raw_path=f"mapicons/{icon.name}/anomaly",
                        announce_value=True,
                    )
                )
            if icon.arch_site_point is not None:
                target_list.append(
                    VirtualItem(
                        item_id=f"sysbody:arch:{idx}",
                        label=tr(f"Sito archeologico su {icon.name}", f"Archaeological site on {icon.name}"),
                        value=tr("Invio per aprire il sito archeologico", "Enter to open the archaeological site"),
                        kind=VirtualItemKind.BUTTON,
                        enabled=True,
                        checked=None,
                        focused=False,
                        section=section,
                        target_point=icon.arch_site_point,
                        raw_path=f"mapicons/{icon.name}/arch_site",
                        announce_value=True,
                    )
                )
            if icon.special_project_point is not None:
                target_list.append(
                    VirtualItem(
                        item_id=f"sysbody:project:{idx}",
                        label=tr(f"Progetto speciale su {icon.name}", f"Special project on {icon.name}"),
                        value=tr("Invio per aprire il progetto speciale", "Enter to open the special project"),
                        kind=VirtualItemKind.BUTTON,
                        enabled=True,
                        checked=None,
                        focused=False,
                        section=section,
                        target_point=icon.special_project_point,
                        raw_path=f"mapicons/{icon.name}/special_project",
                        announce_value=True,
                    )
                )
        else:
            desc_parts.append(tr("fuori vista o coperto dall'HUD", "off screen or covered by HUD"))
            offscreen_items.append(
                VirtualItem(
                    item_id=f"sysbody:offscreen:{idx}",
                    label=icon.name,
                    value=", ".join(desc_parts),
                    kind=VirtualItemKind.BUTTON,
                    enabled=False,
                    checked=None,
                    focused=False,
                    section=tr("Corpi Fuori Vista", "Off-Screen Bodies"),
                    target_point=None,
                    raw_path=f"mapicons/{icon.name}",
                    announce_value=True,
                )
            )

    # Known bodies from GalaxySnapshot not currently represented by a mapicon
    if system_node is not None and not system_node.bodies_hidden_by_intel:
        for b_idx, body in enumerate(system_node.bodies):
            if body.name.strip().lower() in matched_names:
                continue
            b_parts = [body.planet_class or tr("Corpo celeste", "Celestial body")]
            if body.size > 0 and not body.is_star:
                b_parts.append(tr(f"taglia {body.size}", f"size {body.size}"))
            if body.is_colony:
                b_parts.append(tr("colonia", "colony"))
            b_parts.append(tr("fuori inquadratura o senza icona", "off screen or no map icon"))
            offscreen_items.append(
                VirtualItem(
                    item_id=f"sysbody:offscreen:gal:{b_idx}",
                    label=body.name,
                    value=", ".join(b_parts),
                    kind=VirtualItemKind.BUTTON,
                    enabled=False,
                    checked=None,
                    focused=False,
                    section=tr("Corpi Fuori Vista", "Off-Screen Bodies"),
                    target_point=None,
                    raw_path="",
                    announce_value=True,
                )
            )

    on_screen_count = sum(1 for i in map_icons if i.on_screen and i.target_point is not None)
    summary_parts = [tr(f"{on_screen_count} corpi inquadrati", f"{on_screen_count} visible bodies")]
    if on_screen_count == 0:
        summary_parts.append(
            tr(
                "allontana lo zoom o sposta la camera, poi premi Aggiorna elenco corpi, oppure premi E o apri l'Atlante con Alt G",
                "zoom out or move the camera, then press Refresh body list, or press E or open the Atlas with Alt G",
            )
        )
    if total_unexploited:
        summary_parts.append(tr(f"{total_unexploited} depositi non sfruttati", f"{total_unexploited} unexploited deposits"))
    if total_anomalies:
        summary_parts.append(tr(f"{total_anomalies} anomalie", f"{total_anomalies} anomalies"))
    if offscreen_items:
        summary_parts.append(tr(f"{len(offscreen_items)} fuori vista", f"{len(offscreen_items)} off screen"))

    sec_actions = tr("Azioni Sistema", "System Actions")
    summary_label = (
        tr(f"Sistema {display_sys}", f"System {display_sys}")
        if has_sys_name
        else tr("Sistema Attivo", "Active System")
    )
    items: list[VirtualItem] = [
        VirtualItem(
            item_id="sysbody:summary",
            label=summary_label,
            value=", ".join(summary_parts),
            kind=VirtualItemKind.TEXT,
            enabled=True,
            checked=None,
            focused=False,
            section=tr("Riepilogo Sistema", "System Summary"),
            target_point=None,
        )
    ]
    items.extend(opp_items)
    items.extend(other_items)
    items.extend(offscreen_items)
    items.extend(
        (
            VirtualItem(item_id="sysbody:action:refresh", label=tr("Aggiorna elenco corpi", "Refresh body list"), value="", kind=VirtualItemKind.BUTTON, enabled=True, checked=None, focused=False, section=sec_actions, target_point=None, hint=tr("Rilegge le icone attualmente visibili nella vista sistema.", "Reloads icons currently visible in the system view.")),
            VirtualItem(item_id="sysbody:action:open_atlas", label=tr("Apri sistema nell'Atlante", "Open system in Atlas"), value="", kind=VirtualItemKind.BUTTON, enabled=system_node is not None, checked=None, focused=False, section=sec_actions, target_point=None, hint=tr("Mostra iperlinee, confini e tutti i corpi conosciuti.", "Shows hyperlanes, borders, and all known bodies.")),
            VirtualItem(item_id="sysbody:action:close", label=tr("Chiudi", "Close"), value="", kind=VirtualItemKind.BUTTON, enabled=True, checked=None, focused=False, section=sec_actions, target_point=None, hint=tr("Torna alla vista precedente (Escape).", "Returns to the previous view (Escape).")),
        )
    )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)

    title = (
        tr(f"Corpi Celesti di {display_sys}", f"Celestial Bodies in {display_sys}")
        if has_sys_name
        else tr("Corpi Celesti del Sistema Attivo", "Celestial Bodies in Active System")
    )
    from ..shortcut_flow import enrich_view_shortcuts_and_hints

    return enrich_view_shortcuts_and_hints(
        VirtualView(
            view_id="system_bodies",
            title=title,
            subtitle=", ".join(summary_parts),
            sections=tuple(sections),
            items=tuple(items),
            escape_closes=True,
        )
    )


def format_system_bodies_summary(view: VirtualView) -> str:
    """Return concise Italian speech summary for Numpad Divide on system_bodies."""
    return f"{view.title}. {view.subtitle}."
