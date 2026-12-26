"""Virtualized NVDA-first views for combat_view.gui and combat_stats_view.gui."""

from __future__ import annotations

import re

from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .models import VirtualItem, VirtualItemKind, VirtualView

_WS_RE = re.compile(r"\s+")


def _clean(value: str) -> str:
    return _WS_RE.sub(" ", (value or "").replace("\xa0", " ")).strip()


def _find(
    widgets: list[RawWidgetNode],
    name_low: str,
    path_tok: str = "",
    kind: WidgetKind | None = None,
) -> RawWidgetNode | None:
    tok = path_tok.lower()
    for w in widgets:
        if w.name.lower() != name_low:
            continue
        if kind is not None and w.kind != kind:
            continue
        if tok and tok not in w.container_path.lower():
            continue
        return w
    return None


def build_combat_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a high-clarity linear NVDA view for an active space battle (combat_view.gui)."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("combat_view", "Combattimento Spaziale", "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    for side_tok, side_lbl in (("left", "Alleati"), ("right", "Nemici")):
        for stat_tok, stat_lbl in (
            ("outgoing_damage_hitpoints", "Danni scafo"),
            ("outgoing_damage_armor", "Danni corazza"),
            ("outgoing_damage_shields", "Danni scudi"),
            ("outgoing_hit_ratio", "Precisione"),
        ):
            nd = _find(vis, "stat_value", f"{side_tok}_stats/{stat_tok}", WidgetKind.TEXT)
            if nd is None:
                nd = _find(vis, "stat_value", stat_tok, WidgetKind.TEXT) if side_tok == "left" else None
            val = _clean(nd.text) if nd else ""
            if val:
                items.append(
                    VirtualItem(
                        item_id=f"combat:{side_tok}:{stat_tok}",
                        label=f"{side_lbl} - {stat_lbl}",
                        value=val,
                        kind=VirtualItemKind.TEXT,
                        enabled=True,
                        checked=None,
                        focused=False,
                        section=f"Statistiche {side_lbl}",
                        target_point=None,
                        raw_path=nd.container_path if nd else "",
                    )
                )

    for idx, w in enumerate(vis):
        if w.kind == WidgetKind.TEXT and w.name.lower() == "name" and _clean(w.text):
            sec = "Flotte Nemiche" if "/right/" in w.container_path.lower() else "Flotte Alleate"
            items.append(
                VirtualItem(
                    item_id=f"combat:fleet:{idx}",
                    label=_clean(w.text),
                    value="",
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec,
                    target_point=None,
                    raw_path=w.container_path,
                )
            )

    for bname, iid, lbl_fb in (
        ("emergency_ftl", "combat:action:retreat", "Ritirata FTL di Emergenza"),
        ("focus_on", "combat:action:focus", "Centra sulla Battaglia"),
        ("close", "combat:action:close", "Chiudi Finestra Combattimento"),
    ):
        btn = _find(vis, bname, "", WidgetKind.BUTTON)
        if btn is not None and btn.rect and btn.rect.client_center:
            items.append(
                VirtualItem(
                    item_id=iid,
                    label=_clean(btn.text) or lbl_fb,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(btn.enabled),
                    checked=None,
                    focused=bool(btn.focused),
                    section="Azioni Battaglia",
                    target_point=btn.rect.client_center,
                    raw_path=btn.container_path,
                )
            )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    return VirtualView(
        view_id="combat_view",
        title="Combattimento Spaziale",
        subtitle="Battaglia in corso",
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def build_combat_stats_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a linear NVDA view for the post-battle report (combat_stats_view.gui)."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("combat_stats_view", "Rapporto Battaglia", "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    title_nd = _find(vis, "title", "", WidgetKind.TEXT)
    loc_nd = _find(vis, "combat_location", "", WidgetKind.TEXT)
    title_txt = _clean(title_nd.text) if title_nd else "Rapporto Battaglia"
    loc_txt = _clean(loc_nd.text) if loc_nd else ""

    if loc_txt:
        items.append(
            VirtualItem(
                item_id="combat_stats:location",
                label="Luogo",
                value=loc_txt,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Esito Battaglia",
                target_point=None,
                raw_path=loc_nd.container_path if loc_nd else "",
            )
        )

    for idx, w in enumerate(vis):
        if w.kind == WidgetKind.TEXT and w.name.lower() == "fleet_name" and _clean(w.text):
            items.append(
                VirtualItem(
                    item_id=f"combat_stats:fleet:{idx}",
                    label=_clean(w.text),
                    value="",
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section="Flotte Coinvolte",
                    target_point=None,
                    raw_path=w.container_path,
                )
            )
        elif w.kind == WidgetKind.TEXT and w.name.lower() == "ship_count_lost" and _clean(w.text):
            items.append(
                VirtualItem(
                    item_id=f"combat_stats:lost:{idx}",
                    label="Navi perse",
                    value=_clean(w.text),
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section="Perdite",
                    target_point=None,
                    raw_path=w.container_path,
                )
            )

    for bname, iid, lbl_fb in (
        ("focus", "combat_stats:action:focus", "Centra sul luogo della battaglia"),
        ("close", "combat_stats:action:close", "Chiudi Rapporto Battaglia"),
    ):
        btn = _find(vis, bname, "", WidgetKind.BUTTON)
        if btn is not None and btn.rect and btn.rect.client_center:
            items.append(
                VirtualItem(
                    item_id=iid,
                    label=_clean(btn.text) or lbl_fb,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(btn.enabled),
                    checked=None,
                    focused=bool(btn.focused),
                    section="Azioni Rapporto",
                    target_point=btn.rect.client_center,
                    raw_path=btn.container_path,
                )
            )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    return VirtualView(
        view_id="combat_stats_view",
        title="Rapporto Battaglia",
        subtitle=f"{title_txt}, {loc_txt}".strip(", "),
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def format_combat_summary(view: VirtualView) -> str:
    """Return concise linear Italian readout for Numpad Divide or Alt+C on combat views."""
    vals = {i.item_id: i.value for i in view.items if i.value}
    if view.view_id == "combat_stats_view":
        lost = [i.value for i in view.items if i.item_id.startswith("combat_stats:lost:") and i.value]
        parts = [f"Rapporto Battaglia: {view.subtitle}."]
        if lost:
            parts.append("Perdite: " + ", ".join(lost) + ".")
        return " ".join(parts)
    fleets = [i.label for i in view.items if i.item_id.startswith("combat:fleet:")]
    parts = ["Combattimento spaziale in corso."]
    if fleets:
        parts.append("Flotte: " + ", ".join(fleets[:4]) + ".")
    if vals.get("combat:left:outgoing_damage_hitpoints"):
        parts.append(f"Danni scafo alleati: {vals['combat:left:outgoing_damage_hitpoints']}.")
    if vals.get("combat:right:outgoing_damage_hitpoints"):
        parts.append(f"Danni scafo nemici: {vals['combat:right:outgoing_damage_hitpoints']}.")
    return " ".join(parts)
