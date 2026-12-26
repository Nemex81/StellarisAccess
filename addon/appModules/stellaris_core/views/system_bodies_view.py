"""AST-pure virtualized view builder for targeting individual celestial bodies inside a star system."""

from __future__ import annotations

from ..galaxy_atlas import StarSystemNode
from ..models import SystemBodyMapIcon
from .models import VirtualItem, VirtualItemKind, VirtualView


def _format_deposits(icon: SystemBodyMapIcon) -> tuple[str, int]:
    if not icon.deposits:
        return ("", 0)
    parts: list[str] = []
    unexploited = 0
    for d in icon.deposits:
        if d.exploited:
            parts.append(f"+{d.amount} {d.resource_label} (sfruttato)")
        else:
            unexploited += 1
            parts.append(f"+{d.amount} {d.resource_label} (non sfruttato)")
    return (", ".join(parts), unexploited)


def build_system_bodies_view(
    system_name: str,
    map_icons: tuple[SystemBodyMapIcon, ...],
    system_node: StarSystemNode | None = None,
) -> VirtualView:
    """Fuse live system-view map icons with fog-of-war-safe GalaxySnapshot body metadata."""
    display_sys = (system_name or (system_node.name if system_node is not None else "")).strip() or "Sistema Attivo"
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
                desc_parts.append(f"taglia {meta.size}")
            if meta.is_colony and meta.owner_name:
                desc_parts.append(f"colonia di {meta.owner_name}")
            elif meta.is_colony:
                desc_parts.append("colonia")
            if meta.surveyed:
                desc_parts.append("ispezionato")
            elif not meta.is_star:
                desc_parts.append("non ispezionato")
        if icon.is_capital and "colonia" not in " ".join(desc_parts).lower():
            desc_parts.append("capitale")
        if dep_txt:
            desc_parts.append(dep_txt)
        if icon.anomaly_point is not None:
            desc_parts.append("anomalia rilevata")
        if icon.arch_site_point is not None:
            desc_parts.append("sito archeologico")
        if icon.special_project_point is not None:
            desc_parts.append("progetto speciale")

        if icon.on_screen and icon.target_point is not None:
            is_opp = bool(
                icon.is_capital
                or (meta is not None and meta.is_colony)
                or unexp > 0
                or has_special
            )
            section = "Corpi con Opportunità" if is_opp else "Altri Corpi Inquadrati"
            val = ", ".join(desc_parts) if desc_parts else "Visibile nello schermo"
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
            )
            target_list = opp_items if is_opp else other_items
            target_list.append(btn)
            if icon.anomaly_point is not None:
                target_list.append(
                    VirtualItem(
                        item_id=f"sysbody:anomaly:{idx}",
                        label=f"Anomalia su {icon.name}",
                        value="Invio per aprire la finestra anomalia",
                        kind=VirtualItemKind.BUTTON,
                        enabled=True,
                        checked=None,
                        focused=False,
                        section=section,
                        target_point=icon.anomaly_point,
                        raw_path=f"mapicons/{icon.name}/anomaly",
                    )
                )
            if icon.arch_site_point is not None:
                target_list.append(
                    VirtualItem(
                        item_id=f"sysbody:arch:{idx}",
                        label=f"Sito archeologico su {icon.name}",
                        value="Invio per aprire il sito archeologico",
                        kind=VirtualItemKind.BUTTON,
                        enabled=True,
                        checked=None,
                        focused=False,
                        section=section,
                        target_point=icon.arch_site_point,
                        raw_path=f"mapicons/{icon.name}/arch_site",
                    )
                )
            if icon.special_project_point is not None:
                target_list.append(
                    VirtualItem(
                        item_id=f"sysbody:project:{idx}",
                        label=f"Progetto speciale su {icon.name}",
                        value="Invio per aprire il progetto speciale",
                        kind=VirtualItemKind.BUTTON,
                        enabled=True,
                        checked=None,
                        focused=False,
                        section=section,
                        target_point=icon.special_project_point,
                        raw_path=f"mapicons/{icon.name}/special_project",
                    )
                )
        else:
            desc_parts.append("fuori vista o coperto dall'HUD")
            offscreen_items.append(
                VirtualItem(
                    item_id=f"sysbody:offscreen:{idx}",
                    label=icon.name,
                    value=", ".join(desc_parts),
                    kind=VirtualItemKind.BUTTON,
                    enabled=False,
                    checked=None,
                    focused=False,
                    section="Corpi Fuori Vista",
                    target_point=None,
                    raw_path=f"mapicons/{icon.name}",
                )
            )

    # Known bodies from GalaxySnapshot not currently represented by a mapicon
    if system_node is not None and not system_node.bodies_hidden_by_intel:
        for b_idx, body in enumerate(system_node.bodies):
            if body.name.strip().lower() in matched_names:
                continue
            b_parts = [body.planet_class or "Corpo celeste"]
            if body.size > 0 and not body.is_star:
                b_parts.append(f"taglia {body.size}")
            if body.is_colony:
                b_parts.append("colonia")
            b_parts.append("fuori inquadratura o senza icona")
            offscreen_items.append(
                VirtualItem(
                    item_id=f"sysbody:offscreen:gal:{b_idx}",
                    label=body.name,
                    value=", ".join(b_parts),
                    kind=VirtualItemKind.BUTTON,
                    enabled=False,
                    checked=None,
                    focused=False,
                    section="Corpi Fuori Vista",
                    target_point=None,
                    raw_path="",
                )
            )

    on_screen_count = sum(1 for i in map_icons if i.on_screen and i.target_point is not None)
    summary_parts = [f"{on_screen_count} corpi inquadrati"]
    if total_unexploited:
        summary_parts.append(f"{total_unexploited} depositi non sfruttati")
    if total_anomalies:
        summary_parts.append(f"{total_anomalies} anomalie")
    if offscreen_items:
        summary_parts.append(f"{len(offscreen_items)} fuori vista")

    items: list[VirtualItem] = [
        VirtualItem(
            item_id="sysbody:summary",
            label=f"Sistema {display_sys}",
            value=", ".join(summary_parts),
            kind=VirtualItemKind.TEXT,
            enabled=True,
            checked=None,
            focused=False,
            section="Riepilogo Sistema",
            target_point=None,
        )
    ]
    items.extend(opp_items)
    items.extend(other_items)
    items.extend(offscreen_items)
    items.extend(
        (
            VirtualItem(
                item_id="sysbody:action:refresh",
                label="Aggiorna elenco corpi",
                value="Rilegge le icone attualmente visibili nella vista sistema.",
                kind=VirtualItemKind.BUTTON,
                enabled=True,
                checked=None,
                focused=False,
                section="Azioni Sistema",
                target_point=None,
            ),
            VirtualItem(
                item_id="sysbody:action:open_atlas",
                label="Apri sistema nell'Atlante",
                value="Mostra iperlinee, confini e tutti i corpi conosciuti.",
                kind=VirtualItemKind.BUTTON,
                enabled=system_node is not None,
                checked=None,
                focused=False,
                section="Azioni Sistema",
                target_point=None,
            ),
            VirtualItem(
                item_id="sysbody:action:close",
                label="Chiudi",
                value="Torna alla vista precedente.",
                kind=VirtualItemKind.BUTTON,
                enabled=True,
                checked=None,
                focused=False,
                section="Azioni Sistema",
                target_point=None,
            ),
        )
    )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)

    return VirtualView(
        view_id="system_bodies",
        title=f"Corpi Celesti di {display_sys}",
        subtitle=", ".join(summary_parts),
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def format_system_bodies_summary(view: VirtualView) -> str:
    """Return concise Italian speech summary for Numpad Divide on system_bodies."""
    return f"{view.title}. {view.subtitle}."
