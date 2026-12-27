"""Virtualized view builder for Stellaris in-game HUD (maingui) and welcome screen."""

from __future__ import annotations

from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from ..widget_labels import is_decorative_widget, resolve_widget_label
from .models import VirtualItem, VirtualItemKind, VirtualView

_RESOURCE_LABELS: tuple[tuple[str, str], ...] = (
    ("tb_energy_group", "Crediti Energetici"),
    ("tb_mineral_group", "Minerali"),
    ("tb_food_group", "Cibo"),
    ("tb_consumer_goods_group", "Beni di Consumo"),
    ("tb_biomass_group", "Biomassa"),
    ("tb_alloys_group", "Leghe"),
    ("tb_trade_group", "Commercio"),
    ("tb_operational_reserves_group", "Riserve Operative"),
    ("tb_others_group", "Risorse Strategiche"),
    ("tb_influence_group", "Influenza"),
    ("tb_unity_group", "Unità"),
    ("tb_research_group", "Ricerca"),
    ("empire_size_group", "Dimensione Impero"),
    ("leaders_group", "Inviati"),
    ("starbase_group", "Basi Stellari"),
    ("navy_group", "Capacità Navale"),
)


def _extract_group_name(container_path: str) -> str:
    parts = [p.lower() for p in container_path.split("/") if p]
    for part in reversed(parts[:-1]):
        if part in dict(_RESOURCE_LABELS):
            return part
    return ""


def _find_widget(widgets: list[RawWidgetNode], name_low: str, path_token: str = "") -> RawWidgetNode | None:
    tok = path_token.lower()
    for w in widgets:
        if w.name.lower() == name_low and (not tok or tok in w.container_path.lower()):
            return w
    return None


def build_ingame_hud_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a linear NVDA HUD view covering Tempo, Risorse, and Avvisi e Notifiche."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView(
            view_id="maingui",
            title="HUD Partita",
            subtitle="",
            sections=(),
            items=(),
            escape_closes=False,
        )

    vis = [w for w in win.widgets if w.visible]
    items: list[VirtualItem] = []

    # 1. Tempo (date, pause/speed state, controls)
    date_node = _find_widget(vis, "time", "/time_window/")
    desc_node = _find_widget(vis, "time_description", "/time_window/")
    date_txt = (date_node.text if date_node else "").strip()
    speed_txt = (desc_node.text if desc_node else "").strip()
    subtitle = ", ".join(p for p in (date_txt, speed_txt) if p)

    pause_btn = _find_widget(vis, "start_stop_icons", "/time_window/") or _find_widget(
        vis, "pause_bg_stop", "/time_window/"
    ) or _find_widget(vis, "pause_bg", "/time_window/")
    inc_btn = _find_widget(vis, "increase_speed", "/time_window/")
    dec_btn = _find_widget(vis, "decrease_speed", "/time_window/")

    if date_txt or speed_txt:
        items.append(
            VirtualItem(
                item_id="hud:time_status",
                label="Data e stato",
                value=subtitle,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Tempo",
                target_point=date_node.rect.client_center if (date_node and date_node.rect) else None,
                raw_path=date_node.container_path if date_node else "maingui/time_window/time",
            )
        )
    for item_id, label, btn in (
        ("hud:pause_toggle", "Pausa o Riprendi", pause_btn),
        ("hud:speed_inc", "Aumenta Velocità", inc_btn),
        ("hud:speed_dec", "Riduci Velocità", dec_btn),
    ):
        if btn is not None:
            items.append(
                VirtualItem(
                    item_id=item_id,
                    label=label,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(btn.enabled and not btn.covered),
                    checked=None,
                    focused=bool(btn.focused),
                    section="Tempo",
                    target_point=btn.rect.client_center if btn.rect is not None else None,
                    raw_path=btn.container_path,
                )
            )

    # 2. Risorse (ordered canonically by topbar group)
    amounts_by_group: dict[str, RawWidgetNode] = {}
    for w in vis:
        if w.kind == WidgetKind.TEXT and w.name.lower() == "amount" and w.text.strip():
            grp = _extract_group_name(w.container_path)
            if grp and grp not in amounts_by_group:
                amounts_by_group[grp] = w

    for grp_key, label in _RESOURCE_LABELS:
        node = amounts_by_group.get(grp_key)
        if node is None:
            continue
        items.append(
            VirtualItem(
                item_id=f"hud:res:{grp_key}",
                label=label,
                value=node.text.strip(),
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Risorse",
                target_point=node.rect.client_center if node.rect is not None else None,
                raw_path=node.container_path,
            )
        )

    # 3. Avvisi e Notifiche (alerts and message icons attached from Z-order)
    alert_nodes = [
        w
        for w in vis
        if w.kind == WidgetKind.BUTTON
        and ("/alerts/" in w.container_path.lower() or "/messages/" in w.container_path.lower())
    ]
    alert_nodes.sort(
        key=lambda w: (
            0 if "/alerts/" in w.container_path.lower() else 1,
            w.rect.client_center.x if (w.rect and w.rect.client_center) else 9999,
        )
    )
    for w in alert_nodes:
        is_msg = "/messages/" in w.container_path.lower()
        prefix = "hud:msg:" if is_msg else "hud:alert:"
        items.append(
            VirtualItem(
                item_id=f"{prefix}{w.name}",
                label=w.text.strip() or ("Notifica" if is_msg else "Avviso attivo"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(w.enabled and not w.covered),
                checked=None,
                focused=bool(w.focused),
                section="Avvisi e Notifiche",
                target_point=w.rect.client_center if w.rect is not None else None,
                raw_path=w.container_path,
            )
        )

    # Compact bottom bar support (main_bottom.gui) when present in snapshot.
    mb_win = next((w for w in snapshot.windows if (w.name == "main_bottom" or w.source == "main_bottom") and w.visible), None)
    if mb_win is not None:
        mb_seen: set[str] = set()
        for idx_mb, mb in enumerate(mb_win.widgets):
            if not mb.visible or is_decorative_widget(mb):
                continue
            if mb.kind == WidgetKind.BUTTON and mb.rect and mb.rect.client_center:
                lbl_mb = resolve_widget_label(mb, fallback_index=idx_mb + 1)
                if lbl_mb.startswith("Pulsante "):
                    continue
                if lbl_mb in mb_seen:
                    continue
                mb_seen.add(lbl_mb)
                items.append(
                    VirtualItem(
                        item_id=f"hud:bottom:{mb.name.lower()}:{idx_mb}",
                        label=lbl_mb,
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=bool(mb.enabled and not mb.covered),
                        checked=None,
                        focused=bool(mb.focused),
                        section="Barra Inferiore",
                        target_point=mb.rect.client_center,
                        raw_path=mb.container_path,
                    )
                )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)

    return VirtualView(
        view_id="maingui",
        title="HUD Partita",
        subtitle=subtitle,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=False,
    )


def build_start_screen_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a clean view for the initial empire welcome popup (start_screen.gui)."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("start_screen", "Benvenuto Impero", "", (), (), escape_closes=True)
    vis = [w for w in win.widgets if w.visible]
    items: list[VirtualItem] = []

    close_btn = _find_widget(vis, "close")
    if close_btn is not None:
        items.append(
            VirtualItem(
                item_id="start_screen:close",
                label=close_btn.text.strip() or "INIZIA!",
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled and not close_btn.covered),
                checked=None,
                focused=bool(close_btn.focused),
                section="Azioni",
                target_point=close_btn.rect.client_center if close_btn.rect is not None else None,
                raw_path=close_btn.container_path,
            )
        )

    for w in vis:
        if w.kind == WidgetKind.TEXT and w.text.strip():
            items.append(
                VirtualItem(
                    item_id=f"start_screen:txt:{w.name}",
                    label=w.text.strip(),
                    value="",
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section="Riepilogo Impero",
                    target_point=None,
                    raw_path=w.container_path,
                )
            )

    # Compact bottom bar support (main_bottom.gui) when present in snapshot.
    mb_win = next((w for w in snapshot.windows if (w.name == "main_bottom" or w.source == "main_bottom") and w.visible), None)
    if mb_win is not None:
        mb_seen: set[str] = set()
        for idx_mb, mb in enumerate(mb_win.widgets):
            if not mb.visible or is_decorative_widget(mb):
                continue
            if mb.kind == WidgetKind.BUTTON and mb.rect and mb.rect.client_center:
                lbl_mb = resolve_widget_label(mb, fallback_index=idx_mb + 1)
                if lbl_mb.startswith("Pulsante "):
                    continue
                if lbl_mb in mb_seen:
                    continue
                mb_seen.add(lbl_mb)
                items.append(
                    VirtualItem(
                        item_id=f"hud:bottom:{mb.name.lower()}:{idx_mb}",
                        label=lbl_mb,
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=bool(mb.enabled and not mb.covered),
                        checked=None,
                        focused=bool(mb.focused),
                        section="Barra Inferiore",
                        target_point=mb.rect.client_center,
                        raw_path=mb.container_path,
                    )
                )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    emp = _find_widget(vis, "empire_name")
    return VirtualView(
        view_id="start_screen",
        title="Benvenuto Impero",
        subtitle=(emp.text.strip() if emp else ""),
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def format_time_summary(view: VirtualView) -> str:
    """Format concise Italian readout of date, pause, and speed."""
    time_item = next((i for i in view.items if i.item_id == "hud:time_status"), None)
    if time_item is not None and time_item.value:
        return f"Tempo: {time_item.value}."
    if view.subtitle:
        return f"Tempo: {view.subtitle}."
    return "Data e velocità non disponibili."


def format_resources_summary(view: VirtualView) -> str:
    """Format concise Italian readout of all visible topbar resources."""
    res_items = [i for i in view.items if i.section == "Risorse" and i.value]
    if not res_items:
        return "Nessuna risorsa leggibile."
    parts = [f"{i.label}: {i.value}" for i in res_items]
    return "Risorse: " + ", ".join(parts) + "."


def format_alerts_summary(view: VirtualView) -> str:
    """Format concise Italian readout of active alerts and message notifications."""
    alerts = [i for i in view.items if i.section == "Avvisi e Notifiche"]
    if not alerts:
        return "Nessun avviso o notifica attiva."
    n_alerts = sum(1 for i in alerts if i.item_id.startswith("hud:alert:"))
    n_msgs = sum(1 for i in alerts if i.item_id.startswith("hud:msg:"))
    labels = ", ".join(i.label for i in alerts[:6])
    return f"Avvisi attivi: {n_alerts}. Notifiche: {n_msgs}. {labels}."


_BASIC_GROUPS = frozenset({"tb_energy_group", "tb_mineral_group", "tb_food_group"})
_ADV_GROUPS = frozenset({
    "tb_consumer_goods_group",
    "tb_biomass_group",
    "tb_alloys_group",
    "tb_trade_group",
    "tb_operational_reserves_group",
    "tb_others_group",
    "tb_influence_group",
    "tb_unity_group",
    "tb_research_group",
})


def _has_negative_balance(value: str) -> bool:
    tokens = (value or "").replace("\xa0", " ").split()
    return any(tok.startswith("-") and any(ch.isdigit() for ch in tok) for tok in tokens)


def format_empire_budget_summary(view: VirtualView) -> str:
    """Format structured Italian empire budget summary highlighting any deficits upfront."""
    res_items = [i for i in view.items if i.section == "Risorse" and i.value]
    if not res_items:
        return "Bilancio imperiale non disponibile."
    deficits: list[str] = []
    basic: list[str] = []
    advanced: list[str] = []
    capacity: list[str] = []
    for item in res_items:
        grp = item.item_id.removeprefix("hud:res:")
        entry = f"{item.label}: {item.value}"
        if _has_negative_balance(item.value):
            deficits.append(entry)
        if grp in _BASIC_GROUPS:
            basic.append(entry)
        elif grp in _ADV_GROUPS:
            advanced.append(entry)
        else:
            capacity.append(entry)
    parts: list[str] = ["Bilancio Imperiale."]
    if deficits:
        parts.append("Attenzione deficit: " + ", ".join(deficits) + ".")
    else:
        parts.append("Nessuna risorsa in deficit.")
    if basic:
        parts.append("Risorse base: " + ", ".join(basic) + ".")
    if advanced:
        parts.append("Risorse avanzate: " + ", ".join(advanced) + ".")
    if capacity:
        parts.append("Capacità impero: " + ", ".join(capacity) + ".")
    return " ".join(parts)
