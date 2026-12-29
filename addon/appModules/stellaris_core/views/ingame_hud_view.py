"""Virtualized view builder for Stellaris in-game HUD (maingui) and welcome screen."""

from __future__ import annotations

from ..i18n import is_english, tr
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

_RESOURCE_LABELS_EN: tuple[tuple[str, str], ...] = (
    ("tb_energy_group", "Energy Credits"),
    ("tb_mineral_group", "Minerals"),
    ("tb_food_group", "Food"),
    ("tb_consumer_goods_group", "Consumer Goods"),
    ("tb_biomass_group", "Biomass"),
    ("tb_alloys_group", "Alloys"),
    ("tb_trade_group", "Trade"),
    ("tb_operational_reserves_group", "Operational Reserves"),
    ("tb_others_group", "Strategic Resources"),
    ("tb_influence_group", "Influence"),
    ("tb_unity_group", "Unity"),
    ("tb_research_group", "Research"),
    ("empire_size_group", "Empire Size"),
    ("leaders_group", "Envoys"),
    ("starbase_group", "Starbases"),
    ("navy_group", "Naval Capacity"),
)

_RESOURCE_KEYS: frozenset[str] = frozenset(k for k, _ in _RESOURCE_LABELS)


def _get_resource_labels() -> tuple[tuple[str, str], ...]:
    return _RESOURCE_LABELS_EN if is_english() else _RESOURCE_LABELS


def _extract_group_name(container_path: str) -> str:
    parts = [p.lower() for p in container_path.split("/") if p]
    for part in reversed(parts[:-1]):
        if part in _RESOURCE_KEYS:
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
    """Build a linear NVDA HUD view covering Time, Resources, and Alerts/Notifications."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView(
            view_id="maingui",
            title=tr("HUD Partita", "Game HUD"),
            subtitle="",
            sections=(),
            items=(),
            escape_closes=False,
        )

    vis = [w for w in win.widgets if w.visible]
    items: list[VirtualItem] = []

    sec_time = tr("Tempo", "Time")
    sec_res = tr("Risorse", "Resources")
    sec_alerts = tr("Avvisi e Notifiche", "Alerts and Notifications")
    sec_bottom = tr("Barra Inferiore", "Bottom Bar")

    # 1. Time (date, pause/speed state, controls)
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
                label=tr("Data e stato", "Date and status"),
                value=subtitle,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_time,
                target_point=date_node.rect.client_center if (date_node and date_node.rect) else None,
                raw_path=date_node.container_path if date_node else "maingui/time_window/time",
                hint=tr("Spazio mette o toglie la pausa; Più e Meno regolano la velocità.", "Space pauses or resumes; Plus and Minus adjust speed."),
            )
        )
    for item_id, label, btn in (
        ("hud:pause_toggle", tr("Pausa o Riprendi", "Pause or Resume"), pause_btn),
        ("hud:speed_inc", tr("Aumenta Velocità", "Increase Speed"), inc_btn),
        ("hud:speed_dec", tr("Riduci Velocità", "Decrease Speed"), dec_btn),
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
                    section=sec_time,
                    target_point=btn.rect.client_center if btn.rect is not None else None,
                    raw_path=btn.container_path,
                )
            )

    # 2. Resources (ordered canonically by topbar group)
    amounts_by_group: dict[str, RawWidgetNode] = {}
    for w in vis:
        if w.kind == WidgetKind.TEXT and w.name.lower() == "amount" and w.text.strip():
            grp = _extract_group_name(w.container_path)
            if grp and grp not in amounts_by_group:
                amounts_by_group[grp] = w

    for grp_key, label in _get_resource_labels():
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
                section=sec_res,
                target_point=node.rect.client_center if node.rect is not None else None,
                raw_path=node.container_path,
                hint=tr("NVDA D o Numpad asterisco legge il dettaglio di entrate e spese.", "NVDA D or Numpad Multiply reads income and upkeep breakdown."),
            )
        )

    # 3. Alerts and Notifications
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
                label=w.text.strip() or (tr("Notifica", "Notification") if is_msg else tr("Avviso attivo", "Active alert")),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(w.enabled and not w.covered),
                checked=None,
                focused=bool(w.focused),
                section=sec_alerts,
                target_point=w.rect.client_center if w.rect is not None else None,
                raw_path=w.container_path,
                hint=tr("Invio apre il contesto; Shift F10 ignora o chiude la notifica; NVDA D legge il dettaglio.", "Enter opens context; Shift F10 dismisses; NVDA D reads details."),
            )
        )

    # Compact bottom bar support (main_bottom.gui) when present in snapshot.
    mb_win = next((w for w in snapshot.windows if (w.name == "main_bottom" or w.source == "main_bottom") and w.visible), None)
    if mb_win is not None:
        mb_seen: set[str] = set()
        mb_id_counts: dict[str, int] = {}
        for idx_mb, mb in enumerate(mb_win.widgets):
            if not mb.visible or is_decorative_widget(mb):
                continue
            if mb.kind == WidgetKind.BUTTON and mb.rect and mb.rect.client_center:
                lbl_mb = resolve_widget_label(mb, fallback_index=idx_mb + 1)
                if lbl_mb.startswith(("Pulsante ", "Button ")):
                    continue
                if lbl_mb in mb_seen:
                    continue
                mb_seen.add(lbl_mb)
                base_id = f"hud:bottom:{mb.name.lower()}"
                cnt = mb_id_counts.get(base_id, 0) + 1
                mb_id_counts[base_id] = cnt
                item_id = base_id if cnt == 1 else f"{base_id}#{cnt}"
                items.append(
                    VirtualItem(
                        item_id=item_id,
                        label=lbl_mb,
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=bool(mb.enabled and not mb.covered),
                        checked=None,
                        focused=bool(mb.focused),
                        section=sec_bottom,
                        target_point=mb.rect.client_center,
                        raw_path=mb.container_path,
                        clipped=bool(mb.clipped),
                        hint=tr("Invio attiva questo pulsante della barra inferiore.", "Enter activates this bottom toolbar button.") if (mb.enabled and not mb.covered and not mb.clipped) else "",
                    )
                )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)

    return VirtualView(
        view_id="maingui",
        title=tr("HUD Partita", "Game HUD"),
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
        return VirtualView("start_screen", tr("Benvenuto Impero", "Empire Welcome"), "", (), (), escape_closes=True)
    vis = [w for w in win.widgets if w.visible]
    items: list[VirtualItem] = []

    sec_actions = tr("Azioni", "Actions")
    sec_summary = tr("Riepilogo Impero", "Empire Summary")

    close_btn = _find_widget(vis, "close")
    if close_btn is not None:
        items.append(
            VirtualItem(
                item_id="start_screen:close",
                label=close_btn.text.strip() or tr("INIZIA!", "BEGIN!"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled and not close_btn.covered),
                checked=None,
                focused=bool(close_btn.focused),
                section=sec_actions,
                target_point=close_btn.rect.client_center if close_btn.rect is not None else None,
                raw_path=close_btn.container_path,
                hint=tr("Chiude la schermata iniziale e avvia la partita (Ctrl Invio o Escape).", "Closes welcome screen and begins game (Ctrl Enter or Escape)."),
            )
        )

    ethics_vals: list[str] = []
    civics_vals: list[str] = []
    traits_vals: list[str] = []
    ov_nodes: set[int] = set()
    for w in vis:
        if w.kind != WidgetKind.TEXT or not w.text.strip():
            continue
        pl = w.container_path.lower()
        if "/ethics/" in pl:
            ethics_vals.append(w.text.strip())
            ov_nodes.add(id(w))
        elif "/civics/" in pl:
            civics_vals.append(w.text.strip())
            ov_nodes.add(id(w))
        elif "/traits/" in pl:
            traits_vals.append(w.text.strip())
            ov_nodes.add(id(w))

    for w in vis:
        if id(w) in ov_nodes:
            continue
        if w.kind == WidgetKind.TEXT and w.text.strip():
            nl = w.name.lower()
            lbl = w.text.strip()
            val = ""
            if nl == "ethics_label" and ethics_vals:
                lbl = lbl.rstrip(":")
                val = ", ".join(ethics_vals)
                ethics_vals = []
            elif nl == "civics_label" and civics_vals:
                lbl = lbl.rstrip(":")
                val = ", ".join(civics_vals)
                civics_vals = []
            items.append(
                VirtualItem(
                    item_id=f"start_screen:txt:{w.name}",
                    label=lbl,
                    value=val,
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec_summary,
                    target_point=None,
                    raw_path=w.container_path,
                )
            )

    if ethics_vals:
        items.append(
            VirtualItem(
                item_id="start_screen:ov:ethics",
                label=tr("Etica", "Ethics"),
                value=", ".join(ethics_vals),
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_summary,
                target_point=None,
                raw_path="start_screen/ethics",
            )
        )
    if civics_vals:
        items.append(
            VirtualItem(
                item_id="start_screen:ov:civics",
                label=tr("Scelte Civiche", "Civics"),
                value=", ".join(civics_vals),
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_summary,
                target_point=None,
                raw_path="start_screen/civics",
            )
        )
    if traits_vals:
        items.append(
            VirtualItem(
                item_id="start_screen:ov:traits",
                label=tr("Tratti Specie", "Species Traits"),
                value=", ".join(traits_vals),
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_summary,
                target_point=None,
                raw_path="start_screen/traits",
            )
        )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    emp = _find_widget(vis, "empire_name")
    return VirtualView(
        view_id="start_screen",
        title=tr("Benvenuto Impero", "Empire Welcome"),
        subtitle=(emp.text.strip() if emp else ""),
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def format_time_summary(view: VirtualView) -> str:
    """Format concise bilingual readout of date, pause, and speed."""
    time_item = next((i for i in view.items if i.item_id == "hud:time_status"), None)
    if time_item is not None and time_item.value:
        return tr(f"Tempo: {time_item.value}.", f"Time: {time_item.value}.")
    if view.subtitle:
        return tr(f"Tempo: {view.subtitle}.", f"Time: {view.subtitle}.")
    return tr("Data e velocità non disponibili.", "Date and speed unavailable.")


def format_resources_summary(view: VirtualView) -> str:
    """Format concise bilingual readout of all visible topbar resources."""
    res_items = [i for i in view.items if i.item_id.startswith("hud:res:") and i.value]
    if not res_items:
        return tr("Nessuna risorsa leggibile.", "No readable resources.")
    parts = [f"{i.label}: {i.value}" for i in res_items]
    return tr("Risorse: ", "Resources: ") + ", ".join(parts) + "."


def _strip_single_period(text: str) -> str:
    s = (text or "").strip()
    if s.endswith(".") and not s.endswith("..."):
        return s[:-1]
    return s


def format_alerts_summary(view: VirtualView) -> str:
    """Format concise bilingual readout of active alerts and message notifications."""
    alerts = [i for i in view.items if i.item_id.startswith(("hud:alert:", "hud:msg:"))]
    if not alerts:
        return tr("Nessun avviso o notifica attiva.", "No active alerts or notifications.")
    n_alerts = sum(1 for i in alerts if i.item_id.startswith("hud:alert:"))
    n_msgs = sum(1 for i in alerts if i.item_id.startswith("hud:msg:"))
    labels = ", ".join(_strip_single_period(i.label) for i in alerts[:6] if (i.label or "").strip())
    return tr(
        f"Avvisi attivi: {n_alerts}. Notifiche: {n_msgs}. {labels}.",
        f"Active alerts: {n_alerts}. Notifications: {n_msgs}. {labels}.",
    )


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
    """Format structured bilingual empire budget summary highlighting any deficits upfront."""
    res_items = [i for i in view.items if i.item_id.startswith("hud:res:") and i.value]
    if not res_items:
        return tr("Bilancio imperiale non disponibile.", "Empire budget unavailable.")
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
    parts: list[str] = [tr("Bilancio Imperiale.", "Empire Budget.")]
    if deficits:
        parts.append(tr("Attenzione deficit: ", "Warning deficits: ") + ", ".join(deficits) + ".")
    else:
        parts.append(tr("Nessuna risorsa in deficit.", "No resource in deficit."))
    if basic:
        parts.append(tr("Risorse base: ", "Basic resources: ") + ", ".join(basic) + ".")
    if advanced:
        parts.append(tr("Risorse avanzate: ", "Advanced resources: ") + ", ".join(advanced) + ".")
    if capacity:
        parts.append(tr("Capacità impero: ", "Empire capacity: ") + ", ".join(capacity) + ".")
    return " ".join(parts)
