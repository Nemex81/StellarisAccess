"""AST-pure Galaxy Atlas domain models, fog-of-war-safe BFS routing, and NVDA views."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum
import math
from typing import Mapping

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
    """Format linear Italian readout of player fleet locations and active battles."""
    if snapshot.status != GalaxyStatus.READY:
        if snapshot.status == GalaxyStatus.NOT_IN_GAME:
            return "Lo stato flotte e combattimenti è disponibile solo in partita."
        return f"Stato flotte non disponibile: {translate_reason_it(snapshot.reason) or translate_status_it(snapshot.status)}."
    total = len(snapshot.fleets)
    if total == 0:
        return "Nessuna flotta del tuo impero rilevata."
    active = snapshot.in_combat_fleets
    if active:
        unit = "1 combattimento attivo" if len(active) == 1 else f"{len(active)} combattimenti attivi"
        details = ", ".join(
            f"{f.name} in {f.system_name}" if f.system_name else f.name for f in active[:5]
        )
        return f"Allarme: {unit}. Flotte impegnate: {details}. Totale flotte monitorate: {total}."
    locs = ", ".join(
        f"{f.name} ({f.system_name})" if f.system_name else f.name for f in snapshot.fleets[:5]
    )
    extra = f" e altre {total - 5}." if total > 5 else "."
    unit = "1 flotta o base stellare monitorata" if total == 1 else f"{total} flotte e basi stellari monitorate"
    return f"Nessun combattimento attivo. {unit}: {locs}{extra}"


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
    """Format linear Italian readout of known diplomatic contacts and active wars."""
    if snapshot.status != GalaxyStatus.READY:
        if snapshot.status == GalaxyStatus.NOT_IN_GAME:
            return "Lo stato diplomazia e guerre è disponibile solo in partita."
        return f"Stato diplomazia non disponibile: {translate_reason_it(snapshot.reason) or translate_status_it(snapshot.status)}."
    if not snapshot.contacts:
        return "Nessun contatto diplomatico stabilito e nessuna guerra attiva."
    wars = snapshot.wars
    closed = [c for c in snapshot.contacts if c.closed_borders]
    parts: list[str] = []
    if wars:
        w_lbl = "1 guerra attiva" if len(wars) == 1 else f"{len(wars)} guerre attive"
        parts.append(f"Allarme: {w_lbl} contro " + ", ".join(c.country_name for c in wars[:5]) + ".")
    else:
        parts.append("Nessuna guerra attiva.")
    c_lbl = "1 impero contattato" if len(snapshot.contacts) == 1 else f"{len(snapshot.contacts)} imperi contattati"
    parts.append(f"{c_lbl}: " + ", ".join(c.country_name for c in snapshot.contacts[:5]) + ".")
    if closed:
        parts.append("Confini chiusi da: " + ", ".join(c.country_name for c in closed[:5]) + ".")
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


def compass_direction(dx: float, dy: float) -> str:
    """Return Italian cardinal direction for galactic plane delta (y negative is North)."""
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return "Stessa posizione"
    angle_deg = math.degrees(math.atan2(-dy, dx))
    if angle_deg < 0.0:
        angle_deg += 360.0
    idx = int((angle_deg + 22.5) // 45.0) % 8
    return _COMPASS_SECTORS[idx]


def intel_level_label(level: int) -> str:
    """Human-readable Italian label for Stellaris intel level."""
    if level >= 4:
        return "Pieno"
    if level == 3:
        return "Alto"
    if level == 2:
        return "Medio"
    if level == 1:
        return "Basso"
    return "Sconosciuto"


def transit_status_label(transit_status: str, owner_name: str) -> str:
    """Human-readable Italian label for system ownership and transit permission."""
    owner = owner_name.strip()
    if transit_status == "proprio":
        return "Proprio, transito aperto"
    if transit_status == "chiuso":
        if owner:
            return f"Di {owner}, confini chiusi"
        return "Confini chiusi"
    if owner:
        return f"Di {owner}, transito aperto"
    return "Neutrale, transito aperto"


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
        return "Distanza non disponibile"
    if route.jumps == 0:
        return "Origine corrente (0 salti)"
    if route.reachable and route.jumps is not None:
        unit = "salto" if route.jumps == 1 else "salti"
        return f"{route.jumps} {unit}"
    if route.blocked_by_borders and route.jumps is not None:
        unit = "salto" if route.jumps == 1 else "salti"
        return f"Bloccato da confini chiusi (distanza teorica {route.jumps} {unit})"
    return "Non raggiungibile nella rete conosciuta"


def _format_route_steps(route: RouteInfo | None) -> str:
    if route is None or not route.path_names:
        return "Nessun percorso conosciuto dall'origine."
    if len(route.path_names) == 1:
        return f"Origine: {route.path_names[0]}."
    prefix = "Rotta: " if route.reachable else "Percorso bloccato da confini chiusi: "
    return prefix + ", poi ".join(route.path_names) + "."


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
    origin_name = smap[origin_id].name if origin_id is not None and origin_id in smap else "Nessuna"
    routes = compute_routes(snapshot, origin_id)
    unknown_count = max(0, int(snapshot.total_galaxy_systems) - len(snapshot.systems))
    bm_list = _filter_known_bookmarks(smap, bookmarks)
    bm_by_sys = {sid: slot for slot, sid, _name in bm_list}

    items: list[VirtualItem] = []
    items.append(
        VirtualItem(
            item_id="atlas:summary:info",
            label="Riepilogo",
            value=(
                f"{len(snapshot.systems)} sistemi conosciuti su {snapshot.total_galaxy_systems} totali, "
                f"{unknown_count} nascosti dalla nebbia di guerra. Origine salti: {origin_name}."
            ),
            kind=VirtualItemKind.TEXT,
            enabled=True,
            checked=None,
            focused=False,
            section="Riepilogo Galassia",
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
            f"informazioni {intel_level_label(node.intel_level)}",
            transit_status_label(node.transit_status, node.owner_name),
            f"{len(node.hyperlanes)} iperlinee",
        ]
        if node.bodies_hidden_by_intel:
            parts.append("corpi non ancora rilevati")
        elif node.total_bodies > 0:
            parts.append(f"{node.total_bodies} corpi, {node.surveyed_count} ispezionati")
        slot = bm_by_sys.get(node.system_id)
        if slot is not None:
            parts.append(f"segnalibro {slot}")
        items.append(
            VirtualItem(
                item_id=f"atlas:sys:{node.system_id}",
                label=node.name,
                value=", ".join(parts),
                kind=VirtualItemKind.BUTTON,
                enabled=True,
                checked=None,
                focused=False,
                section="Sistemi Conosciuti",
                target_point=None,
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
                    section="Segnalibri",
                    target_point=None,
                )
            )
    else:
        items.append(
            VirtualItem(
                item_id="atlas:bm:empty",
                label="Nessun segnalibro salvato",
                value="Apri un sistema e premi Invio su Aggiungi segnalibro oppure Control Shift Numpad da 1 a 9.",
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Segnalibri",
                target_point=None,
            )
        )

    items.extend(
        (
            VirtualItem(
                item_id="atlas:action:refresh",
                label="Aggiorna Atlante",
                value="Rilegge i sistemi conosciuti e i permessi di transito.",
                kind=VirtualItemKind.BUTTON,
                enabled=True,
                checked=None,
                focused=False,
                section="Azioni Atlante",
                target_point=None,
            ),
            VirtualItem(
                item_id="atlas:action:reset_origin",
                label="Reimposta origine sulla capitale",
                value="Riporta il calcolo dei salti al sistema capitale.",
                kind=VirtualItemKind.BUTTON,
                enabled=snapshot.capital_system_id is not None and snapshot.capital_system_id in smap,
                checked=None,
                focused=False,
                section="Azioni Atlante",
                target_point=None,
            ),
            VirtualItem(
                item_id="atlas:action:close",
                label="Chiudi Atlante",
                value="Torna alla schermata precedente.",
                kind=VirtualItemKind.BUTTON,
                enabled=True,
                checked=None,
                focused=False,
                section="Azioni Atlante",
                target_point=None,
            ),
        )
    )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)

    return VirtualView(
        view_id="atlas:overview",
        title="Atlante Galattico",
        subtitle=f"{len(snapshot.systems)} sistemi conosciuti, origine {origin_name}",
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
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

    items: list[VirtualItem] = []
    items.extend(
        (
            VirtualItem(
                item_id="atlas:info:class",
                label="Classe stella",
                value=node.star_class or "Sconosciuta",
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Stato Sistema",
                target_point=None,
            ),
            VirtualItem(
                item_id="atlas:info:ownership",
                label="Controllo e transito",
                value=transit_status_label(node.transit_status, node.owner_name),
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Stato Sistema",
                target_point=None,
            ),
            VirtualItem(
                item_id="atlas:info:intel",
                label="Livello informazioni",
                value=intel_level_label(node.intel_level),
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Stato Sistema",
                target_point=None,
            ),
            VirtualItem(
                item_id="atlas:info:route",
                label="Distanza dall'origine",
                value=f"{_format_route_prose(route)}. {_format_route_steps(route)}",
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Stato Sistema",
                target_point=None,
            ),
        )
    )

    if node.hyperlanes:
        for idx, edge in enumerate(node.hyperlanes):
            if edge.known and edge.target_system_id is not None and edge.target_system_id in smap:
                target_node = smap[edge.target_system_id]
                desc = (
                    f"{edge.direction}, lunghezza {edge.length:.0f}, "
                    f"{transit_status_label(target_node.transit_status, target_node.owner_name)}"
                )
                items.append(
                    VirtualItem(
                        item_id=f"atlas:hl:{edge.target_system_id}",
                        label=target_node.name,
                        value=desc,
                        kind=VirtualItemKind.BUTTON,
                        enabled=True,
                        checked=None,
                        focused=False,
                        section="Iperlinee",
                        target_point=None,
                    )
                )
            else:
                dir_txt = f"{edge.direction}, " if edge.direction else ""
                items.append(
                    VirtualItem(
                        item_id=f"atlas:hl:unknown:{idx}",
                        label="Sistema sconosciuto",
                        value=f"{dir_txt}nebbia di guerra",
                        kind=VirtualItemKind.TEXT,
                        enabled=False,
                        checked=None,
                        focused=False,
                        section="Iperlinee",
                        target_point=None,
                    )
                )
    else:
        items.append(
            VirtualItem(
                item_id="atlas:hl:none",
                label="Nessuna iperlinea",
                value="Questo sistema non presenta connessioni note.",
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Iperlinee",
                target_point=None,
            )
        )

    if node.bodies_hidden_by_intel:
        items.append(
            VirtualItem(
                item_id="atlas:body:hidden",
                label="Corpi celesti nascosti",
                value="Livello informazioni insufficiente per rilevare pianeti e corpi del sistema.",
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Corpi Celesti",
                target_point=None,
            )
        )
    elif node.bodies:
        for idx, body in enumerate(node.bodies):
            b_parts = [body.planet_class or "Corpo celeste"]
            if body.size > 0 and not body.is_star:
                b_parts.append(f"taglia {body.size}")
            if body.is_colony and body.owner_name:
                b_parts.append(f"colonia di {body.owner_name}")
            elif body.is_colony:
                b_parts.append("colonizzato")
            if body.surveyed:
                b_parts.append("ispezionato")
            elif not body.is_star:
                b_parts.append("non ispezionato")
            items.append(
                VirtualItem(
                    item_id=f"atlas:body:{node.system_id}:{idx}",
                    label=body.name,
                    value=", ".join(b_parts),
                    kind=VirtualItemKind.BUTTON,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section="Corpi Celesti",
                    target_point=None,
                )
            )
    else:
        items.append(
            VirtualItem(
                item_id="atlas:body:none",
                label="Nessun corpo celeste rilevato",
                value="",
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Corpi Celesti",
                target_point=None,
            )
        )

    bm_label = (
        f"Rimuovi segnalibro (slot {bm_slot})"
        if bm_slot is not None
        else "Aggiungi segnalibro"
    )
    items.extend(
        (
            VirtualItem(
                item_id=f"atlas:action:set_origin:{node.system_id}",
                label="Imposta come origine salti",
                value="Calcola distanze e rotte partendo da questo sistema.",
                kind=VirtualItemKind.BUTTON,
                enabled=origin_id != node.system_id,
                checked=None,
                focused=False,
                section="Azioni Sistema",
                target_point=None,
            ),
            VirtualItem(
                item_id=f"atlas:action:toggle_bm:{node.system_id}",
                label=bm_label,
                value="Salva o rimuove questo sistema nei segnalibri persistenti della partita.",
                kind=VirtualItemKind.BUTTON,
                enabled=True,
                checked=bm_slot is not None,
                focused=False,
                section="Azioni Sistema",
                target_point=None,
            ),
            VirtualItem(
                item_id=f"atlas:action:center:{node.system_id}",
                label="Centra sulla mappa tramite Ricerca Rapida",
                value="Apre la Ricerca Rapida Sistemi cercando il nome del sistema senza scrivere in memoria.",
                kind=VirtualItemKind.BUTTON,
                enabled=True,
                checked=None,
                focused=False,
                section="Azioni Sistema",
                target_point=None,
            ),
            VirtualItem(
                item_id="atlas:action:back",
                label="Torna all'elenco sistemi",
                value="Ritorna alla panoramica dell'Atlante Galattico.",
                kind=VirtualItemKind.BUTTON,
                enabled=True,
                checked=None,
                focused=False,
                section="Azioni Sistema",
                target_point=None,
            ),
            VirtualItem(
                item_id="atlas:action:close",
                label="Chiudi Atlante",
                value="Torna alla schermata precedente.",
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
        view_id=f"atlas:system:{node.system_id}",
        title=f"Sistema {node.name}",
        subtitle=(
            f"{_format_route_prose(route)}, "
            f"{transit_status_label(node.transit_status, node.owner_name)}"
        ),
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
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

    items: list[VirtualItem] = []
    if bm_list:
        for slot, sid, sname in bm_list:
            node = smap[sid]
            r = routes.get(sid)
            items.append(
                VirtualItem(
                    item_id=f"atlas:bm:open:{slot}:{sid}",
                    label=f"Slot {slot}: {sname}",
                    value=f"{_format_route_prose(r)}, {transit_status_label(node.transit_status, node.owner_name)}",
                    kind=VirtualItemKind.BUTTON,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section="Segnalibri Salvati",
                    target_point=None,
                )
            )
            items.append(
                VirtualItem(
                    item_id=f"atlas:bm:remove:{slot}:{sid}",
                    label=f"Rimuovi slot {slot}: {sname}",
                    value="Elimina questo segnalibro dalla partita corrente.",
                    kind=VirtualItemKind.BUTTON,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section="Segnalibri Salvati",
                    target_point=None,
                )
            )
    else:
        items.append(
            VirtualItem(
                item_id="atlas:bm:empty",
                label="Nessun segnalibro salvato",
                value="Apri l'Atlante con Alt G, seleziona un sistema e salvalo con Aggiungi segnalibro o Control Shift Numpad da 1 a 9.",
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Segnalibri Salvati",
                target_point=None,
            )
        )

    items.extend(
        (
            VirtualItem(
                item_id="atlas:action:open_atlas",
                label="Apri Atlante Galattico",
                value="Mostra tutti i sistemi conosciuti della partita.",
                kind=VirtualItemKind.BUTTON,
                enabled=True,
                checked=None,
                focused=False,
                section="Azioni Segnalibri",
                target_point=None,
            ),
            VirtualItem(
                item_id="atlas:action:close",
                label="Chiudi Segnalibri",
                value="Torna alla schermata precedente.",
                kind=VirtualItemKind.BUTTON,
                enabled=True,
                checked=None,
                focused=False,
                section="Azioni Segnalibri",
                target_point=None,
            ),
        )
    )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)

    return VirtualView(
        view_id="atlas:bookmarks",
        title="Segnalibri Galattici",
        subtitle=f"{len(bm_list)} segnalibri salvati in questa partita",
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def format_atlas_summary(
    snapshot: GalaxySnapshot,
    view: VirtualView,
    *,
    system_id: int | None = None,
    origin_system_id: int | None = None,
) -> str:
    """Return concise linear Italian speech summary for Numpad Divide in Atlas modes."""
    smap = snapshot.system_map()
    origin_id = _effective_origin(snapshot, origin_system_id)
    routes = compute_routes(snapshot, origin_id)
    if view.view_id.startswith("atlas:system:") and system_id is not None and system_id in smap:
        node = smap[system_id]
        r = routes.get(system_id)
        known_hl = sum(1 for e in node.hyperlanes if e.known)
        unk_hl = len(node.hyperlanes) - known_hl
        bodies_txt = (
            "corpi nascosti dalla nebbia di guerra"
            if node.bodies_hidden_by_intel
            else f"{node.total_bodies} corpi, {node.surveyed_count} ispezionati"
        )
        known_lbl = "1 iperlinea nota" if known_hl == 1 else f"{known_hl} iperlinee note"
        unk_lbl = "1 sconosciuta" if unk_hl == 1 else f"{unk_hl} sconosciute"
        return (
            f"Sistema {node.name}, {node.star_class or 'classe sconosciuta'}. "
            f"{transit_status_label(node.transit_status, node.owner_name)}. "
            f"Informazioni {intel_level_label(node.intel_level)}. "
            f"{_format_route_prose(r)}. "
            f"{known_lbl}, {unk_lbl}. {bodies_txt}."
        )
    if view.view_id == "atlas:bookmarks":
        return f"{view.title}. {view.subtitle}."
    unknown_count = max(0, int(snapshot.total_galaxy_systems) - len(snapshot.systems))
    origin_name = smap[origin_id].name if origin_id is not None and origin_id in smap else "Nessuna"
    return (
        f"Atlante Galattico di {snapshot.player_name or 'Impero corrente'}. "
        f"{len(snapshot.systems)} sistemi conosciuti su {snapshot.total_galaxy_systems}, "
        f"{unknown_count} nascosti dalla nebbia di guerra. Origine salti: {origin_name}."
    )
