"""AST-pure Galaxy Atlas domain models, fog-of-war-safe BFS routing, and NVDA views."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum
import math
from typing import Mapping

from .i18n import is_english, tr
from .reason_labels import translate_reason_it, translate_status_it
from .views.models import VirtualItem, VirtualItemKind, VirtualView


class GalaxyStatus(str, Enum):
    """Status reported by the read-only galaxy snapshot provider."""

    READY = "ready"
    DETACHED = "detached"
    NOT_IN_GAME = "not_in_game"
    SCHEMA_MISMATCH = "schema_mismatch"
    READ_ERROR = "read_error"


@dataclass(frozen=True)
class CelestialBody:
    """Single celestial body inside a known star system."""

    planet_id: int
    name: str
    planet_class: str
    size: int
    owner_name: str
    is_colony: bool
    is_star: bool
    surveyed: bool


@dataclass(frozen=True)
class HyperlaneEdge:
    """Hyperlane connection outgoing from a known star system."""

    target_system_id: int | None
    target_name: str
    known: bool
    transit_status: str
    direction: str
    length: float


@dataclass(frozen=True)
class StarSystemNode:
    """Known star system visible to the player (intel > 0 or extra intel)."""

    system_id: int
    name: str
    x: float
    y: float
    star_class: str
    intel_level: int
    owner_country_id: int | None
    owner_name: str
    transit_status: str
    surveyed_count: int
    total_bodies: int
    bodies_hidden_by_intel: bool
    hyperlanes: tuple[HyperlaneEdge, ...]
    bodies: tuple[CelestialBody, ...]


@dataclass(frozen=True)
class GalaxySnapshot:
    """Immutable snapshot containing ONLY systems allowed by player fog of war."""

    status: GalaxyStatus
    reason: str
    campaign_key: str
    player_country_id: int | None
    player_name: str
    capital_system_id: int | None
    total_galaxy_systems: int
    systems: tuple[StarSystemNode, ...]
    elapsed_ms: float = 0.0

    def system_map(self) -> dict[int, StarSystemNode]:
        return {s.system_id: s for s in self.systems}


@dataclass(frozen=True)
class PlayerFleetEntry:
    """Read-only summary of a single player-owned fleet or starbase."""

    fleet_id: int
    name: str
    system_id: int | None
    system_name: str
    in_combat: bool


@dataclass(frozen=True)
class FleetStatusSnapshot:
    """Snapshot containing exclusively player-owned fleets and combat state."""

    status: GalaxyStatus
    reason: str
    player_country_id: int | None
    fleets: tuple[PlayerFleetEntry, ...]
    elapsed_ms: float = 0.0

    @property
    def in_combat_fleets(self) -> tuple[PlayerFleetEntry, ...]:
        return tuple(f for f in self.fleets if f.in_combat)


def format_fleet_combat_status(snapshot: FleetStatusSnapshot) -> str:
    """Format linear bilingual (IT/EN) readout of player fleet locations and active battles."""
    if snapshot.status != GalaxyStatus.READY:
        if snapshot.status == GalaxyStatus.NOT_IN_GAME:
            return tr("Lo stato flotte e combattimenti è disponibile solo in partita.", "Fleet and combat status is available only in game.")
        err = translate_reason_it(snapshot.reason) or translate_status_it(snapshot.status)
        return tr(f"Stato flotte non disponibile: {err}.", f"Fleet status unavailable: {err}.")
    total = len(snapshot.fleets)
    if total == 0:
        return tr("Nessuna flotta del tuo impero rilevata.", "No fleets detected for your empire.")
    active = snapshot.in_combat_fleets
    if active:
        unit = tr("1 combattimento attivo", "1 active battle") if len(active) == 1 else tr(f"{len(active)} combattimenti attivi", f"{len(active)} active battles")
        details = ", ".join(f"{f.name} in {f.system_name}" if f.system_name else f.name for f in active[:5])
        return tr(f"Allarme: {unit}. Flotte impegnate: {details}. Totale flotte monitorate: {total}.", f"Alert: {unit}. Engaged fleets: {details}. Total monitored fleets: {total}.")
    locs = ", ".join(f"{f.name} ({f.system_name})" if f.system_name else f.name for f in snapshot.fleets[:5])
    extra = tr(f" e altre {total - 5}.", f" and {total - 5} more.") if total > 5 else "."
    unit = tr("1 flotta o base stellare monitorata", "1 monitored fleet or starbase") if total == 1 else tr(f"{total} flotte e basi stellari monitorate", f"{total} monitored fleets and starbases")
    return tr(f"Nessun combattimento attivo. {unit}: {locs}{extra}", f"No active combat. {unit}: {locs}{extra}")


@dataclass(frozen=True)
class DiplomaticRelationEntry:
    """Single empire with established communications (zero fog-of-war leak)."""

    country_id: int
    country_name: str
    at_war: bool
    closed_borders: bool


@dataclass(frozen=True)
class DiplomacyStatusSnapshot:
    """Snapshot containing ONLY empires with active communications."""

    status: GalaxyStatus
    reason: str
    player_country_id: int | None
    player_name: str
    contacts: tuple[DiplomaticRelationEntry, ...]
    elapsed_ms: float = 0.0

    @property
    def wars(self) -> tuple[DiplomaticRelationEntry, ...]:
        return tuple(c for c in self.contacts if c.at_war)


def format_diplomacy_war_status(snapshot: DiplomacyStatusSnapshot) -> str:
    """Format linear bilingual (IT/EN) readout of known diplomatic contacts and active wars."""
    if snapshot.status != GalaxyStatus.READY:
        if snapshot.status == GalaxyStatus.NOT_IN_GAME:
            return tr("Lo stato diplomazia e guerre è disponibile solo in partita.", "Diplomacy and war status is available only in game.")
        err = translate_reason_it(snapshot.reason) or translate_status_it(snapshot.status)
        return tr(f"Stato diplomazia non disponibile: {err}.", f"Diplomacy status unavailable: {err}.")
    if not snapshot.contacts:
        return tr("Nessun contatto diplomatico stabilito e nessuna guerra attiva.", "No established diplomatic contacts and no active wars.")
    wars = snapshot.wars
    closed = [c for c in snapshot.contacts if c.closed_borders]
    parts: list[str] = []
    if wars:
        w_lbl = tr("1 guerra attiva", "1 active war") if len(wars) == 1 else tr(f"{len(wars)} guerre attive", f"{len(wars)} active wars")
        parts.append(tr(f"Allarme: {w_lbl} contro ", f"Alert: {w_lbl} against ") + ", ".join(c.country_name for c in wars[:5]) + ".")
    else:
        parts.append(tr("Nessuna guerra attiva.", "No active wars."))
    c_lbl = tr("1 impero contattato", "1 contacted empire") if len(snapshot.contacts) == 1 else tr(f"{len(snapshot.contacts)} imperi contattati", f"{len(snapshot.contacts)} contacted empires")
    parts.append(f"{c_lbl}: " + ", ".join(c.country_name for c in snapshot.contacts[:5]) + ".")
    if closed:
        parts.append(tr("Confini chiusi da: ", "Borders closed by: ") + ", ".join(c.country_name for c in closed[:5]) + ".")
    return " ".join(parts)


@dataclass(frozen=True)
class RouteInfo:
    """Shortest path result across known systems from an origin system."""

    reachable: bool
    jumps: int | None
    path_ids: tuple[int, ...]
    path_names: tuple[str, ...]
    blocked_by_borders: bool


_COMPASS_SECTORS: tuple[str, ...] = (
    "Est",
    "Nord-Est",
    "Nord",
    "Nord-Ovest",
    "Ovest",
    "Sud-Ovest",
    "Sud",
    "Sud-Est",
)


_COMPASS_SECTORS_EN: tuple[str, ...] = ("East", "Northeast", "North", "Northwest", "West", "Southwest", "South", "Southeast")


def compass_direction(dx: float, dy: float) -> str:
    """Return cardinal direction for galactic plane delta (y negative is North)."""
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return tr("Stessa posizione", "Same position")
    angle_deg = math.degrees(math.atan2(-dy, dx))
    if angle_deg < 0.0:
        angle_deg += 360.0
    idx = int((angle_deg + 22.5) // 45.0) % 8
    return (_COMPASS_SECTORS_EN if is_english() else _COMPASS_SECTORS)[idx]


def intel_level_label(level: int) -> str:
    """Human-readable label for Stellaris intel level."""
    if level >= 4:
        return tr("Pieno", "Full")
    if level == 3:
        return tr("Alto", "High")
    if level == 2:
        return tr("Medio", "Medium")
    if level == 1:
        return tr("Basso", "Low")
    return tr("Sconosciuto", "Unknown")


def transit_status_label(transit_status: str, owner_name: str) -> str:
    """Human-readable label for system ownership and transit permission."""
    owner = owner_name.strip()
    if transit_status == "proprio":
        return tr("Proprio, transito aperto", "Owned, open borders")
    if transit_status == "chiuso":
        if owner:
            return tr(f"Di {owner}, confini chiusi", f"Owned by {owner}, closed borders")
        return tr("Confini chiusi", "Closed borders")
    if owner:
        return tr(f"Di {owner}, transito aperto", f"Owned by {owner}, open borders")
    return tr("Neutrale, transito aperto", "Neutral, open borders")


def _effective_origin(snapshot: GalaxySnapshot, origin_system_id: int | None) -> int | None:
    smap = snapshot.system_map()
    if origin_system_id is not None and origin_system_id in smap:
        return origin_system_id
    if snapshot.capital_system_id is not None and snapshot.capital_system_id in smap:
        return snapshot.capital_system_id
    if snapshot.systems:
        return snapshot.systems[0].system_id
    return None


def _bfs_paths(
    smap: dict[int, StarSystemNode],
    origin_id: int,
    *,
    respect_borders: bool,
) -> dict[int, tuple[int, ...]]:
    paths: dict[int, tuple[int, ...]] = {origin_id: (origin_id,)}
    queue: deque[int] = deque([origin_id])
    while queue:
        cur_id = queue.popleft()
        node = smap.get(cur_id)
        if node is None:
            continue
        cur_path = paths[cur_id]
        for edge in node.hyperlanes:
            if not edge.known or edge.target_system_id is None:
                continue
            tid = edge.target_system_id
            if tid in paths or tid not in smap:
                continue
            target_node = smap[tid]
            if respect_borders and target_node.transit_status == "chiuso":
                continue
            paths[tid] = cur_path + (tid,)
            queue.append(tid)
    return paths


def compute_routes(
    snapshot: GalaxySnapshot,
    origin_system_id: int | None,
) -> dict[int, RouteInfo]:
    """Compute BFS jump distances respecting both fog of war and closed borders."""
    smap = snapshot.system_map()
    origin_id = _effective_origin(snapshot, origin_system_id)
    if origin_id is None:
        return {}
    legal_paths = _bfs_paths(smap, origin_id, respect_borders=True)
    topo_paths = _bfs_paths(smap, origin_id, respect_borders=False)
    result: dict[int, RouteInfo] = {}
    for sys_id in smap:
        if sys_id in legal_paths:
            pids = legal_paths[sys_id]
            result[sys_id] = RouteInfo(
                reachable=True,
                jumps=max(0, len(pids) - 1),
                path_ids=pids,
                path_names=tuple(smap[i].name for i in pids),
                blocked_by_borders=False,
            )
        elif sys_id in topo_paths:
            pids = topo_paths[sys_id]
            result[sys_id] = RouteInfo(
                reachable=False,
                jumps=max(0, len(pids) - 1),
                path_ids=pids,
                path_names=tuple(smap[i].name for i in pids),
                blocked_by_borders=True,
            )
        else:
            result[sys_id] = RouteInfo(
                reachable=False,
                jumps=None,
                path_ids=(),
                path_names=(),
                blocked_by_borders=False,
            )
    return result


def _format_route_prose(route: RouteInfo | None) -> str:
    if route is None:
        return tr("Distanza non disponibile", "Distance unavailable")
    if route.jumps == 0:
        return tr("Origine corrente (0 salti)", "Current origin (0 jumps)")
    if route.reachable and route.jumps is not None:
        unit = tr("salto", "jump") if route.jumps == 1 else tr("salti", "jumps")
        return f"{route.jumps} {unit}"
    if route.blocked_by_borders and route.jumps is not None:
        unit = tr("salto", "jump") if route.jumps == 1 else tr("salti", "jumps")
        return tr(f"Bloccato da confini chiusi (distanza teorica {route.jumps} {unit})", f"Blocked by closed borders (direct distance {route.jumps} {unit})")
    return tr("Non raggiungibile nella rete conosciuta", "Unreachable in the known network")


def _format_route_steps(route: RouteInfo | None) -> str:
    if route is None or not route.path_names:
        return tr("Nessun percorso conosciuto dall'origine.", "No known route from origin.")
    if len(route.path_names) == 1:
        return tr(f"Origine: {route.path_names[0]}.", f"Origin: {route.path_names[0]}.")
    prefix = tr("Rotta: ", "Route: ") if route.reachable else tr("Percorso bloccato da confini chiusi: ", "Route blocked by closed borders: ")
    return prefix + tr(", poi ", ", then ").join(route.path_names) + "."


def _filter_known_bookmarks(
    smap: dict[int, StarSystemNode],
    bookmarks: Mapping[int, tuple[int, str]] | None,
) -> list[tuple[int, int, str]]:
    if not bookmarks:
        return []
    out: list[tuple[int, int, str]] = []
    for slot in sorted(bookmarks):
        sid, _saved_name = bookmarks[slot]
        node = smap.get(sid)
        if node is not None:
            out.append((slot, sid, node.name))
    return out


def build_galaxy_atlas_view(
    snapshot: GalaxySnapshot,
    *,
    origin_system_id: int | None = None,
    bookmarks: Mapping[int, tuple[int, str]] | None = None,
) -> VirtualView:
    """Build virtualized Galaxy Atlas overview listing ONLY known systems."""
    smap = snapshot.system_map()
    origin_id = _effective_origin(snapshot, origin_system_id)
    origin_name = smap[origin_id].name if origin_id is not None and origin_id in smap else tr("Nessuna", "None")
    routes = compute_routes(snapshot, origin_id)
    unknown_count = max(0, int(snapshot.total_galaxy_systems) - len(snapshot.systems))
    bm_list = _filter_known_bookmarks(smap, bookmarks)
    bm_by_sys = {sid: slot for slot, sid, _name in bm_list}

    sec_summary = tr("Riepilogo Galassia", "Galaxy Summary")
    sec_known = tr("Sistemi Conosciuti", "Known Systems")
    sec_bm = tr("Segnalibri", "Bookmarks")
    sec_actions = tr("Azioni Atlante", "Atlas Actions")

    items: list[VirtualItem] = []
    items.append(
        VirtualItem(
            item_id="atlas:summary:info",
            label=tr("Riepilogo", "Summary"),
            value=tr(
                f"{len(snapshot.systems)} sistemi conosciuti su {snapshot.total_galaxy_systems} totali, {unknown_count} nascosti dalla nebbia di guerra. Origine salti: {origin_name}.",
                f"{len(snapshot.systems)} known systems out of {snapshot.total_galaxy_systems} total, {unknown_count} hidden by fog of war. Jump origin: {origin_name}.",
            ),
            kind=VirtualItemKind.TEXT,
            enabled=True,
            checked=None,
            focused=False,
            section=sec_summary,
            target_point=None,
        )
    )

    def _sort_key(node: StarSystemNode) -> tuple[int, int, str]:
        r = routes.get(node.system_id)
        if r is not None and r.jumps == 0:
            return (0, 0, node.name.lower())
        if r is not None and r.reachable and r.jumps is not None:
            return (1, r.jumps, node.name.lower())
        if r is not None and r.blocked_by_borders and r.jumps is not None:
            return (2, r.jumps, node.name.lower())
        return (3, 9999, node.name.lower())

    for node in sorted(snapshot.systems, key=_sort_key):
        r = routes.get(node.system_id)
        parts = [
            _format_route_prose(r),
            tr(f"informazioni {intel_level_label(node.intel_level)}", f"intel {intel_level_label(node.intel_level)}"),
            transit_status_label(node.transit_status, node.owner_name),
            tr(f"{len(node.hyperlanes)} iperlinee", f"{len(node.hyperlanes)} hyperlanes"),
        ]
        if node.bodies_hidden_by_intel:
            parts.append(tr("corpi non ancora rilevati", "bodies not yet detected"))
        elif node.total_bodies > 0:
            parts.append(tr(f"{node.total_bodies} corpi, {node.surveyed_count} ispezionati", f"{node.total_bodies} bodies, {node.surveyed_count} surveyed"))
        slot = bm_by_sys.get(node.system_id)
        if slot is not None:
            parts.append(tr(f"segnalibro {slot}", f"bookmark {slot}"))
        items.append(
            VirtualItem(
                item_id=f"atlas:sys:{node.system_id}",
                label=node.name,
                value=", ".join(parts),
                kind=VirtualItemKind.BUTTON,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_known,
                target_point=None,
                announce_value=True,
                hint=tr("Invio apre iperlinee e corpi del sistema; Ctrl Invio lo centra sulla mappa.", "Enter opens hyperlanes and bodies; Ctrl Enter centers on map."),
            )
        )

    if bm_list:
        for slot, sid, sname in bm_list:
            r = routes.get(sid)
            items.append(
                VirtualItem(
                    item_id=f"atlas:bm:open:{slot}:{sid}",
                    label=f"Slot {slot}: {sname}",
                    value=_format_route_prose(r),
                    kind=VirtualItemKind.BUTTON,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec_bm,
                    target_point=None,
                    announce_value=True,
                    hint=tr("Invio apre i dettagli di questo sistema salvato.", "Enter opens details for this bookmarked system."),
                )
            )
    else:
        items.append(
            VirtualItem(
                item_id="atlas:bm:empty",
                label=tr("Nessun segnalibro salvato", "No bookmarks saved"),
                value=tr("Apri un sistema e premi Invio su Aggiungi segnalibro oppure Control Shift Numpad da 1 a 9.", "Open a system and press Enter on Add bookmark or Control Shift Numpad 1 to 9."),
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_bm,
                target_point=None,
            )
        )

    items.extend(
        (
            VirtualItem(item_id="atlas:action:refresh", label=tr("Aggiorna Atlante", "Refresh Atlas"), value="", kind=VirtualItemKind.BUTTON, enabled=True, checked=None, focused=False, section=sec_actions, target_point=None, hint=tr("Rilegge i sistemi conosciuti e i permessi di transito.", "Reloads known systems and transit permissions.")),
            VirtualItem(item_id="atlas:action:reset_origin", label=tr("Reimposta origine sulla capitale", "Reset origin to capital"), value="", kind=VirtualItemKind.BUTTON, enabled=snapshot.capital_system_id is not None and snapshot.capital_system_id in smap, checked=None, focused=False, section=sec_actions, target_point=None, hint=tr("Riporta il calcolo dei salti al sistema capitale.", "Sets jump calculation back to the capital system.")),
            VirtualItem(item_id="atlas:action:close", label=tr("Chiudi Atlante", "Close Atlas"), value="", kind=VirtualItemKind.BUTTON, enabled=True, checked=None, focused=False, section=sec_actions, target_point=None, hint=tr("Torna alla schermata precedente (Escape).", "Returns to the previous screen (Escape).")),
        )
    )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)

    from .shortcut_flow import enrich_view_shortcuts_and_hints

    return enrich_view_shortcuts_and_hints(
        VirtualView(
            view_id="atlas:overview",
            title=tr("Atlante Galattico", "Galaxy Atlas"),
            subtitle=tr(f"{len(snapshot.systems)} sistemi conosciuti, origine {origin_name}", f"{len(snapshot.systems)} known systems, origin {origin_name}"),
            sections=tuple(sections),
            items=tuple(items),
            escape_closes=True,
        )
    )


def build_system_detail_view(
    snapshot: GalaxySnapshot,
    system_id: int,
    *,
    origin_system_id: int | None = None,
    bookmarks: Mapping[int, tuple[int, str]] | None = None,
) -> VirtualView | None:
    """Build virtualized detail view for a single known star system."""
    smap = snapshot.system_map()
    node = smap.get(system_id)
    if node is None:
        return None
    origin_id = _effective_origin(snapshot, origin_system_id)
    routes = compute_routes(snapshot, origin_id)
    route = routes.get(system_id)
    bm_list = _filter_known_bookmarks(smap, bookmarks)
    bm_slot = next((slot for slot, sid, _name in bm_list if sid == system_id), None)

    sec_state = tr("Stato Sistema", "System Status")
    sec_hl = tr("Iperlinee", "Hyperlanes")
    sec_bodies = tr("Corpi Celesti", "Celestial Bodies")
    sec_sys_actions = tr("Azioni Sistema", "System Actions")
    items: list[VirtualItem] = []
    items.extend(
        (
            VirtualItem(item_id="atlas:info:class", label=tr("Classe stella", "Star class"), value=node.star_class or tr("Sconosciuta", "Unknown"), kind=VirtualItemKind.TEXT, enabled=True, checked=None, focused=False, section=sec_state, target_point=None),
            VirtualItem(item_id="atlas:info:ownership", label=tr("Controllo e transito", "Ownership and transit"), value=transit_status_label(node.transit_status, node.owner_name), kind=VirtualItemKind.TEXT, enabled=True, checked=None, focused=False, section=sec_state, target_point=None),
            VirtualItem(item_id="atlas:info:intel", label=tr("Livello informazioni", "Intel level"), value=intel_level_label(node.intel_level), kind=VirtualItemKind.TEXT, enabled=True, checked=None, focused=False, section=sec_state, target_point=None),
            VirtualItem(item_id="atlas:info:route", label=tr("Distanza dall'origine", "Distance from origin"), value=f"{_format_route_prose(route)}. {_format_route_steps(route)}", kind=VirtualItemKind.TEXT, enabled=True, checked=None, focused=False, section=sec_state, target_point=None),
        )
    )

    if node.hyperlanes:
        for idx, edge in enumerate(node.hyperlanes):
            if edge.known and edge.target_system_id is not None and edge.target_system_id in smap:
                target_node = smap[edge.target_system_id]
                desc = tr(
                    f"{edge.direction}, lunghezza {edge.length:.0f}, {transit_status_label(target_node.transit_status, target_node.owner_name)}",
                    f"{edge.direction}, length {edge.length:.0f}, {transit_status_label(target_node.transit_status, target_node.owner_name)}",
                )
                items.append(VirtualItem(item_id=f"atlas:hl:{edge.target_system_id}", label=target_node.name, value=desc, kind=VirtualItemKind.BUTTON, enabled=True, checked=None, focused=False, section=sec_hl, target_point=None, announce_value=True, hint=tr("Invio segue questa iperlinea verso il sistema collegato.", "Enter follows this hyperlane to the connected system.")))
            else:
                dir_txt = f"{edge.direction}, " if edge.direction else ""
                items.append(VirtualItem(item_id=f"atlas:hl:unknown:{idx}", label=tr("Sistema sconosciuto", "Unknown system"), value=f"{dir_txt}{tr('nebbia di guerra', 'fog of war')}", kind=VirtualItemKind.TEXT, enabled=False, checked=None, focused=False, section=sec_hl, target_point=None))
    else:
        items.append(VirtualItem(item_id="atlas:hl:none", label=tr("Nessuna iperlinea", "No hyperlanes"), value=tr("Questo sistema non presenta connessioni note.", "This system has no known connections."), kind=VirtualItemKind.TEXT, enabled=True, checked=None, focused=False, section=sec_hl, target_point=None))

    if node.bodies_hidden_by_intel:
        items.append(VirtualItem(item_id="atlas:body:hidden", label=tr("Corpi celesti nascosti", "Celestial bodies hidden"), value=tr("Livello informazioni insufficiente per rilevare pianeti e corpi del sistema.", "Intel level too low to detect planets and bodies in this system."), kind=VirtualItemKind.TEXT, enabled=True, checked=None, focused=False, section=sec_bodies, target_point=None))
    elif node.bodies:
        for idx, body in enumerate(node.bodies):
            b_parts = [body.planet_class or tr("Corpo celeste", "Celestial body")]
            if body.size > 0 and not body.is_star:
                b_parts.append(tr(f"taglia {body.size}", f"size {body.size}"))
            if body.is_colony and body.owner_name:
                b_parts.append(tr(f"colonia di {body.owner_name}", f"colony of {body.owner_name}"))
            elif body.is_colony:
                b_parts.append(tr("colonizzato", "colonized"))
            if body.surveyed:
                b_parts.append(tr("ispezionato", "surveyed"))
            elif not body.is_star:
                b_parts.append(tr("non ispezionato", "unsurveyed"))
            items.append(VirtualItem(item_id=f"atlas:body:{node.system_id}:{idx}", label=body.name, value=", ".join(b_parts), kind=VirtualItemKind.BUTTON, enabled=True, checked=None, focused=False, section=sec_bodies, target_point=None, announce_value=True, hint=tr("Invio seleziona il corpo in vista sistema o centra il sistema tramite Ricerca Rapida.", "Enter selects the body in system view or centers the system via Quick Search.")))
    else:
        items.append(VirtualItem(item_id="atlas:body:none", label=tr("Nessun corpo celeste rilevato", "No celestial bodies detected"), value="", kind=VirtualItemKind.TEXT, enabled=True, checked=None, focused=False, section=sec_bodies, target_point=None))

    bm_label = tr(f"Rimuovi segnalibro (slot {bm_slot})", f"Remove bookmark (slot {bm_slot})") if bm_slot is not None else tr("Aggiungi segnalibro", "Add bookmark")
    items.extend(
        (
            VirtualItem(item_id=f"atlas:action:set_origin:{node.system_id}", label=tr("Imposta come origine salti", "Set as jump origin"), value="", kind=VirtualItemKind.BUTTON, enabled=origin_id != node.system_id, checked=None, focused=False, section=sec_sys_actions, target_point=None, hint=tr("Calcola distanze e rotte partendo da questo sistema.", "Computes distances and routes starting from this system.")),
            VirtualItem(item_id=f"atlas:action:toggle_bm:{node.system_id}", label=bm_label, value="", kind=VirtualItemKind.BUTTON, enabled=True, checked=bm_slot is not None, focused=False, section=sec_sys_actions, target_point=None, hint=tr("Salva o rimuove questo sistema nei segnalibri della partita.", "Saves or removes this system in campaign bookmarks.")),
            VirtualItem(item_id=f"atlas:action:center:{node.system_id}", label=tr("Centra sulla mappa tramite Ricerca Rapida", "Center on map via Quick Search"), value="", kind=VirtualItemKind.BUTTON, enabled=True, checked=None, focused=False, section=sec_sys_actions, target_point=None, hint=tr("Apre la Ricerca Rapida con questo sistema (Ctrl Invio).", "Opens Quick Search for this system (Ctrl Enter).")),
            VirtualItem(item_id="atlas:action:back", label=tr("Torna all'elenco sistemi", "Back to systems list"), value="", kind=VirtualItemKind.BUTTON, enabled=True, checked=None, focused=False, section=sec_sys_actions, target_point=None, hint=tr("Ritorna alla panoramica dell'Atlante Galattico (Escape).", "Returns to Galaxy Atlas overview (Escape).")),
            VirtualItem(item_id="atlas:action:close", label=tr("Chiudi Atlante", "Close Atlas"), value="", kind=VirtualItemKind.BUTTON, enabled=True, checked=None, focused=False, section=sec_sys_actions, target_point=None, hint=tr("Torna alla schermata precedente.", "Returns to the previous screen.")),
        )
    )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)

    from .shortcut_flow import enrich_view_shortcuts_and_hints

    return enrich_view_shortcuts_and_hints(
        VirtualView(
            view_id=f"atlas:system:{node.system_id}",
            title=tr(f"Sistema {node.name}", f"System {node.name}"),
            subtitle=f"{_format_route_prose(route)}, {transit_status_label(node.transit_status, node.owner_name)}",
            sections=tuple(sections),
            items=tuple(items),
            escape_closes=True,
        )
    )


def build_bookmarks_view(
    snapshot: GalaxySnapshot,
    bookmarks: Mapping[int, tuple[int, str]] | None,
    *,
    origin_system_id: int | None = None,
) -> VirtualView:
    """Build virtualized Bookmarks view showing only bookmarks for known systems."""
    smap = snapshot.system_map()
    origin_id = _effective_origin(snapshot, origin_system_id)
    routes = compute_routes(snapshot, origin_id)
    bm_list = _filter_known_bookmarks(smap, bookmarks)

    sec_saved = tr("Segnalibri Salvati", "Saved Bookmarks")
    sec_actions = tr("Azioni Segnalibri", "Bookmark Actions")
    items: list[VirtualItem] = []
    if bm_list:
        for slot, sid, sname in bm_list:
            node = smap[sid]
            r = routes.get(sid)
            items.append(VirtualItem(item_id=f"atlas:bm:open:{slot}:{sid}", label=f"Slot {slot}: {sname}", value=f"{_format_route_prose(r)}, {transit_status_label(node.transit_status, node.owner_name)}", kind=VirtualItemKind.BUTTON, enabled=True, checked=None, focused=False, section=sec_saved, target_point=None, announce_value=True, hint=tr("Invio apre i dettagli di questo sistema salvato.", "Enter opens details for this bookmarked system.")))
            items.append(VirtualItem(item_id=f"atlas:bm:remove:{slot}:{sid}", label=tr(f"Rimuovi slot {slot}: {sname}", f"Remove slot {slot}: {sname}"), value="", kind=VirtualItemKind.BUTTON, enabled=True, checked=None, focused=False, section=sec_saved, target_point=None, hint=tr("Elimina questo segnalibro dalla partita corrente.", "Deletes this bookmark from the current campaign.")))
    else:
        items.append(VirtualItem(item_id="atlas:bm:empty", label=tr("Nessun segnalibro salvato", "No bookmarks saved"), value=tr("Apri l'Atlante con Alt G, seleziona un sistema e salvalo con Aggiungi segnalibro o Control Shift Numpad da 1 a 9.", "Open the Atlas with Alt G, select a system, and save it with Add bookmark or Control Shift Numpad 1 to 9."), kind=VirtualItemKind.TEXT, enabled=True, checked=None, focused=False, section=sec_saved, target_point=None))

    items.extend(
        (
            VirtualItem(item_id="atlas:action:open_atlas", label=tr("Apri Atlante Galattico", "Open Galaxy Atlas"), value="", kind=VirtualItemKind.BUTTON, enabled=True, checked=None, focused=False, section=sec_actions, target_point=None, hint=tr("Mostra tutti i sistemi conosciuti della partita.", "Shows all known systems in the campaign.")),
            VirtualItem(item_id="atlas:action:close", label=tr("Chiudi Segnalibri", "Close Bookmarks"), value="", kind=VirtualItemKind.BUTTON, enabled=True, checked=None, focused=False, section=sec_actions, target_point=None, hint=tr("Torna alla schermata precedente (Escape).", "Returns to the previous screen (Escape).")),
        )
    )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)

    from .shortcut_flow import enrich_view_shortcuts_and_hints

    return enrich_view_shortcuts_and_hints(
        VirtualView(
            view_id="atlas:bookmarks",
            title=tr("Segnalibri Galattici", "Galactic Bookmarks"),
            subtitle=tr(f"{len(bm_list)} segnalibri salvati in questa partita", f"{len(bm_list)} bookmarks saved in this campaign"),
            sections=tuple(sections),
            items=tuple(items),
            escape_closes=True,
        )
    )


def format_atlas_summary(
    snapshot: GalaxySnapshot,
    view: VirtualView,
    *,
    system_id: int | None = None,
    origin_system_id: int | None = None,
) -> str:
    """Return concise linear bilingual (IT/EN) speech summary for Numpad Divide in Atlas modes."""
    smap = snapshot.system_map()
    origin_id = _effective_origin(snapshot, origin_system_id)
    routes = compute_routes(snapshot, origin_id)
    if view.view_id.startswith("atlas:system:") and system_id is not None and system_id in smap:
        node = smap[system_id]
        r = routes.get(system_id)
        known_hl = sum(1 for e in node.hyperlanes if e.known)
        unk_hl = len(node.hyperlanes) - known_hl
        bodies_txt = (
            tr("corpi nascosti dalla nebbia di guerra", "bodies hidden by fog of war")
            if node.bodies_hidden_by_intel
            else tr(f"{node.total_bodies} corpi, {node.surveyed_count} ispezionati", f"{node.total_bodies} bodies, {node.surveyed_count} surveyed")
        )
        known_lbl = tr("1 iperlinea nota", "1 known hyperlane") if known_hl == 1 else tr(f"{known_hl} iperlinee note", f"{known_hl} known hyperlanes")
        unk_lbl = tr("1 sconosciuta", "1 unknown") if unk_hl == 1 else tr(f"{unk_hl} sconosciute", f"{unk_hl} unknown")
        return tr(
            f"Sistema {node.name}, {node.star_class or 'classe sconosciuta'}. {transit_status_label(node.transit_status, node.owner_name)}. Informazioni {intel_level_label(node.intel_level)}. {_format_route_prose(r)}. {known_lbl}, {unk_lbl}. {bodies_txt}.",
            f"System {node.name}, {node.star_class or 'unknown class'}. {transit_status_label(node.transit_status, node.owner_name)}. Intel {intel_level_label(node.intel_level)}. {_format_route_prose(r)}. {known_lbl}, {unk_lbl}. {bodies_txt}.",
        )
    if view.view_id == "atlas:bookmarks":
        return f"{view.title}. {view.subtitle}."
    unknown_count = max(0, int(snapshot.total_galaxy_systems) - len(snapshot.systems))
    origin_name = smap[origin_id].name if origin_id is not None and origin_id in smap else tr("Nessuna", "None")
    return tr(
        f"Atlante Galattico di {snapshot.player_name or 'Impero corrente'}. {len(snapshot.systems)} sistemi conosciuti su {snapshot.total_galaxy_systems}, {unknown_count} nascosti dalla nebbia di guerra. Origine salti: {origin_name}.",
        f"Galaxy Atlas for {snapshot.player_name or 'current empire'}. {len(snapshot.systems)} known systems out of {snapshot.total_galaxy_systems}, {unknown_count} hidden by fog of war. Jump origin: {origin_name}.",
    )
