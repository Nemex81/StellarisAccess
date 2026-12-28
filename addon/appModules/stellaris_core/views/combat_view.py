"""Virtualized NVDA-first views for combat_view.gui and combat_stats_view.gui."""

from __future__ import annotations

import re

from ..i18n import tr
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
        return VirtualView("combat_view", tr("Combattimento Spaziale", "Space Combat"), "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    for side_tok, side_lbl in (("left", tr("Alleati", "Allies")), ("right", tr("Nemici", "Enemies"))):
        for stat_tok, stat_lbl in (
            ("outgoing_damage_hitpoints", tr("Danni scafo", "Hull damage")),
            ("outgoing_damage_armor", tr("Danni corazza", "Armor damage")),
            ("outgoing_damage_shields", tr("Danni scudi", "Shield damage")),
            ("outgoing_hit_ratio", tr("Precisione", "Hit ratio")),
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
                        section=tr(f"Statistiche {side_lbl}", f"{side_lbl} Stats"),
                        target_point=None,
                        raw_path=nd.container_path if nd else "",
                    )
                )

    for idx, w in enumerate(vis):
        if w.kind == WidgetKind.TEXT and w.name.lower() == "name" and _clean(w.text):
            sec = tr("Flotte Nemiche", "Enemy Fleets") if "/right/" in w.container_path.lower() else tr("Flotte Alleate", "Allied Fleets")
            items.append(VirtualItem(item_id=f"combat:fleet:{idx}", label=_clean(w.text), value="", kind=VirtualItemKind.TEXT, enabled=True, checked=None, focused=False, section=sec, target_point=None, raw_path=w.container_path))

    sec_actions = tr("Azioni Battaglia", "Battle Actions")
    for bname, iid, lbl_fb in (
        ("emergency_ftl", "combat:action:retreat", tr("Ritirata FTL di Emergenza", "Emergency FTL Retreat")),
        ("focus_on", "combat:action:focus", tr("Centra sulla Battaglia", "Center on Battle")),
        ("close", "combat:action:close", tr("Chiudi Finestra Combattimento", "Close Combat Window")),
    ):
        btn = _find(vis, bname, "", WidgetKind.BUTTON)
        if btn is not None and btn.rect and btn.rect.client_center:
            hint_txt = ""
            if btn.enabled:
                if bname == "focus_on":
                    hint_txt = tr("Centra la visuale sulla battaglia.", "Centers the camera on the battle.")
                elif bname == "close":
                    hint_txt = tr("Chiude la finestra combattimento (Escape).", "Closes the combat window (Escape).")
            items.append(VirtualItem(item_id=iid, label=_clean(btn.text) or lbl_fb, value="", kind=VirtualItemKind.BUTTON, enabled=bool(btn.enabled), checked=None, focused=bool(btn.focused), section=sec_actions, target_point=btn.rect.client_center, raw_path=btn.container_path, hint=hint_txt))

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    return VirtualView(
        view_id="combat_view",
        title=tr("Combattimento Spaziale", "Space Combat"),
        subtitle=tr("Battaglia in corso", "Battle in progress"),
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
    default_title = tr("Rapporto Battaglia", "Battle Report")
    if win is None:
        return VirtualView("combat_stats_view", default_title, "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    title_nd = _find(vis, "title", "", WidgetKind.TEXT)
    loc_nd = _find(vis, "combat_location", "", WidgetKind.TEXT)
    title_txt = _clean(title_nd.text) if title_nd else default_title
    loc_txt = _clean(loc_nd.text) if loc_nd else ""

    if loc_txt:
        items.append(VirtualItem(item_id="combat_stats:location", label=tr("Luogo", "Location"), value=loc_txt, kind=VirtualItemKind.TEXT, enabled=True, checked=None, focused=False, section=tr("Esito Battaglia", "Battle Outcome"), target_point=None, raw_path=loc_nd.container_path if loc_nd else ""))

    for idx, w in enumerate(vis):
        if w.kind == WidgetKind.TEXT and w.name.lower() == "fleet_name" and _clean(w.text):
            items.append(VirtualItem(item_id=f"combat_stats:fleet:{idx}", label=_clean(w.text), value="", kind=VirtualItemKind.TEXT, enabled=True, checked=None, focused=False, section=tr("Flotte Coinvolte", "Fleets Involved"), target_point=None, raw_path=w.container_path))
        elif w.kind == WidgetKind.TEXT and w.name.lower() == "ship_count_lost" and _clean(w.text):
            pl = w.container_path.lower()
            if "/right/" in pl or "enemy" in pl or "defender" in pl:
                lost_lbl = tr("Navi nemiche perse", "Enemy ships lost")
            elif "/left/" in pl or "ally" in pl or "attacker" in pl:
                lost_lbl = tr("Navi alleate perse", "Allied ships lost")
            else:
                lost_lbl = tr("Navi perse", "Ships lost")
            items.append(VirtualItem(item_id=f"combat_stats:lost:{idx}", label=lost_lbl, value=_clean(w.text), kind=VirtualItemKind.TEXT, enabled=True, checked=None, focused=False, section=tr("Perdite", "Losses"), target_point=None, raw_path=w.container_path))

    sec_rep = tr("Azioni Rapporto", "Report Actions")
    for bname, iid, lbl_fb in (
        ("focus", "combat_stats:action:focus", tr("Centra sul luogo della battaglia", "Center on battle location")),
        ("close", "combat_stats:action:close", tr("Chiudi Rapporto Battaglia", "Close Battle Report")),
    ):
        btn = _find(vis, bname, "", WidgetKind.BUTTON)
        if btn is not None and btn.rect and btn.rect.client_center:
            hint_txt = (
                tr("Centra la visuale sul luogo della battaglia.", "Centers the camera on the battle site.")
                if bname == "focus"
                else tr("Chiude il rapporto battaglia (Escape).", "Closes the battle report (Escape).")
            ) if btn.enabled else ""
            items.append(VirtualItem(item_id=iid, label=_clean(btn.text) or lbl_fb, value="", kind=VirtualItemKind.BUTTON, enabled=bool(btn.enabled), checked=None, focused=bool(btn.focused), section=sec_rep, target_point=btn.rect.client_center, raw_path=btn.container_path, hint=hint_txt))

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    return VirtualView(
        view_id="combat_stats_view",
        title=default_title,
        subtitle=f"{title_txt}, {loc_txt}".strip(", "),
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def format_combat_summary(view: VirtualView) -> str:
    """Return concise linear bilingual (IT/EN) readout for Numpad Divide or Alt+C on combat views."""
    vals = {i.item_id: i.value for i in view.items if i.value}
    if view.view_id == "combat_stats_view":
        lost = [f"{i.label}: {i.value}" for i in view.items if i.item_id.startswith("combat_stats:lost:") and i.value]
        parts = [tr(f"Rapporto Battaglia: {view.subtitle}.", f"Battle Report: {view.subtitle}.")]
        if lost:
            parts.append(tr("Perdite: ", "Losses: ") + ", ".join(lost) + ".")
        return " ".join(parts)
    fleets = [i.label for i in view.items if i.item_id.startswith("combat:fleet:")]
    parts = [tr("Combattimento spaziale in corso.", "Space combat in progress.")]
    if fleets:
        parts.append(tr("Flotte: ", "Fleets: ") + ", ".join(fleets[:4]) + ".")
    if vals.get("combat:left:outgoing_damage_hitpoints"):
        parts.append(tr(f"Danni scafo alleati: {vals['combat:left:outgoing_damage_hitpoints']}.", f"Allied hull damage: {vals['combat:left:outgoing_damage_hitpoints']}."))
    if vals.get("combat:right:outgoing_damage_hitpoints"):
        parts.append(tr(f"Danni scafo nemici: {vals['combat:right:outgoing_damage_hitpoints']}.", f"Enemy hull damage: {vals['combat:right:outgoing_damage_hitpoints']}."))
    return " ".join(parts)
