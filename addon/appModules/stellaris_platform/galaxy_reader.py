"""Strictly read-only Galaxy Atlas memory reader for Stellaris 4.6.2."""

from __future__ import annotations

import hashlib
import struct
import time
from typing import Any, Callable

try:
    from ..stellaris_core.galaxy_atlas import (
        CelestialBody,
        DiplomacyStatusSnapshot,
        DiplomaticRelationEntry,
        FleetStatusSnapshot,
        GalaxySnapshot,
        GalaxyStatus,
        HyperlaneEdge,
        PlayerFleetEntry,
        StarSystemNode,
        compass_direction,
    )
except ImportError:
    from stellaris_core.galaxy_atlas import (
        CelestialBody,
        DiplomacyStatusSnapshot,
        DiplomaticRelationEntry,
        FleetStatusSnapshot,
        GalaxySnapshot,
        GalaxyStatus,
        HyperlaneEdge,
        PlayerFleetEntry,
        StarSystemNode,
        compass_direction,
    )

from .localisation_loader import StellarisLocalisationResolver
from .oldgui_structures import (
    is_valid_user_ptr,
    load_oldgui_schema,
    parse_int,
    read_i32,
    read_std_string,
    read_u32,
    read_u64,
    validate_pe_header,
)
from .win32_memory_backend import MemoryReader

_INVALID_ID = 0xFFFFFFFF


class GalaxyMemoryProvider:
    """Fail-closed, strictly read-only reader enforcing Stellaris official fog of war."""

    def __init__(
        self,
        reader: MemoryReader,
        schema: dict[str, Any] | None = None,
        localisation: StellarisLocalisationResolver | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._reader = reader
        self._schema = schema if schema is not None else load_oldgui_schema()
        self._loc = localisation if localisation is not None else StellarisLocalisationResolver()
        self._clock = clock
        self._validated_identity: tuple[int, int] | None = None
        self._last_validation_error: str = ""

    def _empty(self, status: GalaxyStatus, reason: str, t0: float) -> GalaxySnapshot:
        return GalaxySnapshot(
            status=status,
            reason=reason,
            campaign_key="",
            player_country_id=None,
            player_name="",
            capital_system_id=None,
            total_galaxy_systems=0,
            systems=(),
            elapsed_ms=max(0.0, (self._clock() - t0) * 1000.0),
        )

    def _ensure_pe_valid(self, pid: int, module_base: int) -> tuple[bool, str]:
        ident = (pid, module_base)
        if self._validated_identity == ident:
            return (True, "")
        ok, reason = validate_pe_header(self._reader, module_base, self._schema)
        if ok:
            self._validated_identity = ident
            self._last_validation_error = ""
            return (True, "")
        self._validated_identity = None
        self._last_validation_error = reason
        return (False, reason)

    def _pool_lookup(
        self,
        module_base: int,
        pool_rva: int,
        obj_id: int,
        gcfg: dict[str, Any],
        pool_cache: dict[int, tuple[int, int]] | None = None,
    ) -> int:
        if obj_id == _INVALID_ID:
            return 0
        pcfg = gcfg["pool"]
        meta = pool_cache.get(pool_rva) if pool_cache is not None else None
        if meta is None:
            pool_ptr = read_u64(self._reader, module_base + pool_rva)
            if pool_ptr is None or not is_valid_user_ptr(pool_ptr):
                return 0
            slots_base = read_u64(self._reader, pool_ptr + parse_int(pcfg["slots_ptr"]))
            capacity = read_u32(self._reader, pool_ptr + parse_int(pcfg["capacity"]))
            if slots_base is None or capacity is None or not is_valid_user_ptr(slots_base):
                return 0
            meta = (slots_base, capacity)
            if pool_cache is not None:
                pool_cache[pool_rva] = meta
        slots_base, capacity = meta
        idx = obj_id & parse_int(pcfg["id_mask"])
        if idx >= capacity:
            return 0
        stride = parse_int(pcfg["slot_stride"])
        obj_off = parse_int(pcfg["slot_obj_ptr"])
        obj_ptr = read_u64(self._reader, slots_base + obj_off + idx * stride)
        if obj_ptr is None or not is_valid_user_ptr(obj_ptr):
            return 0
        return obj_ptr

    def _read_u32_array(self, ptr_addr: int, count_addr: int, max_count: int) -> list[int]:
        data_ptr = read_u64(self._reader, ptr_addr)
        count = read_i32(self._reader, count_addr)
        if data_ptr is None or count is None or count <= 0 or count > max_count:
            return []
        if not is_valid_user_ptr(data_ptr):
            return []
        raw = self._reader.read_bytes(data_ptr, count * 4)
        if raw is None or len(raw) < count * 4:
            return []
        return list(struct.unpack_from(f"<{count}I", raw, 0))

    def _read_carray_u32(self, carray_addr: int, max_count: int) -> list[int]:
        return self._read_u32_array(carray_addr + 0x08, carray_addr + 0x14, max_count)

    def _read_loc_string(
        self,
        loc_addr: int,
        gcfg: dict[str, Any],
        depth: int = 0,
    ) -> str:
        """Recursively decode a Clausewitz CLocalisationString (key + variable array)."""
        lcfg = gcfg.get("loc_string")
        if not isinstance(lcfg, dict) or not is_valid_user_ptr(loc_addr):
            return ""
        max_depth = int(lcfg.get("max_depth", 4))
        if depth > max_depth:
            return ""
        key_off = parse_int(lcfg["key_std_string"])
        raw_key = read_std_string(self._reader, loc_addr + key_off) or ""
        if not raw_key:
            return ""
        vars_ptr = read_u64(self._reader, loc_addr + parse_int(lcfg["vars_ptr"]))
        vars_cnt = read_i32(self._reader, loc_addr + parse_int(lcfg["vars_count"]))
        max_vars = int(lcfg.get("max_vars", 8))
        if (
            vars_ptr is None
            or vars_cnt is None
            or vars_cnt <= 0
            or vars_cnt > max_vars
            or not is_valid_user_ptr(vars_ptr)
        ):
            return self._loc.resolve(raw_key)
        stride = parse_int(lcfg["var_stride"])
        vname_off = parse_int(lcfg["var_name_std_string"])
        vptr_off = parse_int(lcfg["var_value_ptr"])
        variables: dict[str, str] = {}
        for i in range(vars_cnt):
            entry = vars_ptr + i * stride
            vname = read_std_string(self._reader, entry + vname_off) or ""
            sub_ptr = read_u64(self._reader, entry + vptr_off)
            if vname and sub_ptr is not None and is_valid_user_ptr(sub_ptr):
                sub_val = self._read_loc_string(sub_ptr, gcfg, depth + 1)
                if sub_val:
                    variables[vname] = sub_val
        return self._loc.resolve_template(raw_key, variables or None)

    def _read_country_name(
        self,
        module_base: int,
        country_id: int,
        gcfg: dict[str, Any],
        cache: dict[int, tuple[int, str]],
        pool_cache: dict[int, tuple[int, int]] | None = None,
    ) -> tuple[int, str]:
        if country_id == _INVALID_ID:
            return (0, "")
        cached = cache.get(country_id)
        if cached is not None:
            return cached
        country_rva = parse_int(gcfg["globals_rva"]["country_pool"])
        ccfg = gcfg["country"]
        cptr = self._pool_lookup(module_base, country_rva, country_id, gcfg, pool_cache)
        if not cptr:
            cache[country_id] = (0, "")
            return (0, "")
        actual_id = read_u32(self._reader, cptr + parse_int(ccfg["id"]))
        if actual_id != country_id:
            cache[country_id] = (0, "")
            return (0, "")
        raw_name = read_std_string(self._reader, cptr + parse_int(ccfg["name_std_string"])) or ""
        loc_name = self._loc.resolve(raw_name) if raw_name else f"Impero {country_id}"
        cache[country_id] = (cptr, loc_name)
        return (cptr, loc_name)

    def _has_closed_borders(
        self,
        owner_country_ptr: int,
        player_country_id: int,
        gcfg: dict[str, Any],
    ) -> bool:
        """Read CRelationsManager on owner country to check closed_borders bit toward player."""
        ccfg = gcfg["country"]
        max_rels = int(gcfg["limits"]["max_relations"])
        rm_addr = owner_country_ptr + parse_int(ccfg["relations_manager"])
        rm_owner = read_u64(self._reader, rm_addr + parse_int(ccfg["rm_owner_ptr"]))
        if rm_owner != owner_country_ptr:
            return False
        ids_ptr = read_u64(self._reader, rm_addr + parse_int(ccfg["rm_target_ids_ptr"]))
        rels_ptr = read_u64(self._reader, rm_addr + parse_int(ccfg["rm_relations_ptr"]))
        count = read_i32(self._reader, rm_addr + parse_int(ccfg["rm_count"]))
        if (
            ids_ptr is None
            or rels_ptr is None
            or count is None
            or count <= 0
            or count > max_rels
            or not is_valid_user_ptr(ids_ptr)
            or not is_valid_user_ptr(rels_ptr)
        ):
            return False
        raw_ids = self._reader.read_bytes(ids_ptr, count * 4)
        if raw_ids is None or len(raw_ids) < count * 4:
            return False
        target_ids = struct.unpack_from(f"<{count}I", raw_ids, 0)
        # Binary search matching FUN_140bc81b0 (with linear fallback if tiny/unsorted)
        lo, hi = 0, count - 1
        found_idx = -1
        while lo <= hi:
            mid = (lo + hi) // 2
            val = target_ids[mid]
            if val == player_country_id:
                found_idx = mid
                break
            if val < player_country_id:
                lo = mid + 1
            else:
                hi = mid - 1
        if found_idx < 0:
            for idx, val in enumerate(target_ids):
                if val == player_country_id:
                    found_idx = idx
                    break
        if found_idx < 0:
            return False
        rel_ptr = read_u64(self._reader, rels_ptr + found_idx * 8)
        if rel_ptr is None or not is_valid_user_ptr(rel_ptr):
            return False
        flags = read_u32(self._reader, rel_ptr + parse_int(ccfg["relation_flags"]))
        if flags is None:
            return False
        bit = int(ccfg["closed_borders_bit"])
        return bool((flags >> bit) & 1)

    def _read_surveyed_planets(self, player_ptr: int, gcfg: dict[str, Any]) -> set[int]:
        ccfg = gcfg["country"]
        max_surv = int(gcfg["limits"]["max_surveyed"])
        arr_ptr = read_u64(self._reader, player_ptr + parse_int(ccfg["surveyed_array_ptr"]))
        count = read_i32(self._reader, player_ptr + parse_int(ccfg["surveyed_count"]))
        if arr_ptr is None or count is None or count <= 0 or count > max_surv:
            return set()
        if not is_valid_user_ptr(arr_ptr):
            return set()
        stride = parse_int(ccfg["surveyed_stride"])
        type_off = parse_int(ccfg["surveyed_type"])
        id_off = parse_int(ccfg["surveyed_obj_id"])
        raw = self._reader.read_bytes(arr_ptr, count * stride)
        if raw is None or len(raw) < count * stride:
            return set()
        surveyed: set[int] = set()
        for i in range(count):
            base = i * stride
            obj_type = struct.unpack_from("<i", raw, base + type_off)[0]
            if obj_type == 0:
                obj_id = struct.unpack_from("<I", raw, base + id_off)[0]
                surveyed.add(obj_id)
        return surveyed

    def _read_extra_intel_systems(
        self,
        module_base: int,
        player_ptr: int,
        gcfg: dict[str, Any],
        pool_cache: dict[int, tuple[int, int]] | None = None,
    ) -> set[int]:
        ccfg = gcfg["country"]
        max_extra = int(gcfg["limits"]["max_extra_intel"])
        extra_ids = self._read_u32_array(
            player_ptr + parse_int(ccfg["extra_intel_ids_ptr"]),
            player_ptr + parse_int(ccfg["extra_intel_count"]),
            max_extra,
        )
        if not extra_ids:
            return set()
        pool_rva = parse_int(gcfg["globals_rva"]["extra_intel_pool"])
        go_off = parse_int(gcfg["extra_intel"]["galactic_object_id"])
        revealed: set[int] = set()
        for eid in extra_ids:
            eptr = self._pool_lookup(module_base, pool_rva, eid, gcfg, pool_cache)
            if not eptr:
                continue
            sys_id = read_u32(self._reader, eptr + go_off)
            if sys_id is not None and sys_id != _INVALID_ID:
                revealed.add(sys_id)
        return revealed

    def _read_system_owner(
        self,
        module_base: int,
        sys_ptr: int,
        gcfg: dict[str, Any],
        pool_cache: dict[int, tuple[int, int]] | None = None,
    ) -> int | None:
        gocfg = gcfg["galactic_object"]
        max_sb = int(gcfg["limits"]["max_starbases_per_system"])
        sb_ids = self._read_carray_u32(
            sys_ptr + parse_int(gocfg["starbases_carray"]),
            max_sb,
        )
        if not sb_ids:
            return None
        sb_pool_rva = parse_int(gcfg["globals_rva"]["starbase_pool"])
        sb_owner_off = parse_int(gcfg["starbase"]["owner_country_id"])
        for sb_id in sb_ids:
            if sb_id == _INVALID_ID:
                continue
            sb_ptr = self._pool_lookup(module_base, sb_pool_rva, sb_id, gcfg, pool_cache)
            if not sb_ptr:
                continue
            owner_id = read_u32(self._reader, sb_ptr + sb_owner_off)
            if owner_id is not None and owner_id != _INVALID_ID:
                return owner_id
        return None

    def read_galaxy_snapshot(self) -> GalaxySnapshot:
        """Read a fog-of-war-safe snapshot of all known star systems."""
        t0 = self._clock()
        gcfg = self._schema.get("galaxy")
        if not isinstance(gcfg, dict):
            return self._empty(GalaxyStatus.SCHEMA_MISMATCH, "missing_galaxy_schema", t0)
        if not self._reader.is_attached():
            return self._empty(GalaxyStatus.DETACHED, "process_not_attached", t0)
        pid = int(self._reader.get_process_id() or 0)
        module_base = int(self._reader.get_module_base() or 0)
        if module_base <= 0:
            return self._empty(GalaxyStatus.READ_ERROR, "invalid_module_base", t0)
        pe_ok, pe_reason = self._ensure_pe_valid(pid, module_base)
        if not pe_ok:
            return self._empty(GalaxyStatus.SCHEMA_MISMATCH, pe_reason, t0)

        grva = gcfg["globals_rva"]
        gscfg = gcfg["gamestate"]
        ccfg = gcfg["country"]
        gocfg = gcfg["galactic_object"]
        plcfg = gcfg["planet"]
        lim = gcfg["limits"]
        mask = parse_int(gcfg["pool"]["id_mask"])

        gs_ptr = read_u64(self._reader, module_base + parse_int(grva["g_pGameState"]))
        if gs_ptr is None or not is_valid_user_ptr(gs_ptr):
            return self._empty(GalaxyStatus.NOT_IN_GAME, "gamestate_null", t0)

        players_ptr = read_u64(self._reader, gs_ptr + parse_int(gscfg["players_ptr"]))
        players_cnt = read_i32(self._reader, gs_ptr + parse_int(gscfg["players_count"]))
        if (
            players_ptr is None
            or players_cnt is None
            or players_cnt <= 0
            or not is_valid_user_ptr(players_ptr)
        ):
            return self._empty(GalaxyStatus.NOT_IN_GAME, "no_players", t0)

        player_country_id = read_u32(
            self._reader, players_ptr + parse_int(gscfg["player_country_id"])
        )
        if player_country_id is None or player_country_id == _INVALID_ID:
            return self._empty(GalaxyStatus.NOT_IN_GAME, "invalid_player_country", t0)

        country_cache: dict[int, tuple[int, str]] = {}
        pool_cache: dict[int, tuple[int, int]] = {}
        player_ptr, player_name = self._read_country_name(
            module_base, player_country_id, gcfg, country_cache, pool_cache
        )
        if not player_ptr:
            return self._empty(GalaxyStatus.READ_ERROR, "player_country_lookup_failed", t0)

        capital_raw = read_u32(self._reader, player_ptr + parse_int(ccfg["capital_system_id"]))
        capital_id = None if (capital_raw is None or capital_raw == _INVALID_ID) else capital_raw

        intel_ptr = read_u64(self._reader, player_ptr + parse_int(ccfg["intel_bytes_ptr"]))
        intel_cnt = read_i32(self._reader, player_ptr + parse_int(ccfg["intel_count"]))
        max_systems = int(lim["max_systems"])
        if (
            intel_ptr is None
            or intel_cnt is None
            or intel_cnt <= 0
            or intel_cnt > max_systems
            or not is_valid_user_ptr(intel_ptr)
        ):
            return self._empty(GalaxyStatus.READ_ERROR, "intel_array_invalid", t0)
        intel_bytes = self._reader.read_bytes(intel_ptr, intel_cnt)
        if intel_bytes is None or len(intel_bytes) < intel_cnt:
            return self._empty(GalaxyStatus.READ_ERROR, "intel_array_unreadable", t0)

        all_sys_ids = self._read_u32_array(
            gs_ptr + parse_int(gscfg["systems_array_ptr"]),
            gs_ptr + parse_int(gscfg["systems_count"]),
            max_systems,
        )
        if not all_sys_ids:
            return self._empty(GalaxyStatus.NOT_IN_GAME, "systems_array_empty", t0)

        extra_revealed = self._read_extra_intel_systems(module_base, player_ptr, gcfg, pool_cache)
        surveyed_planets = self._read_surveyed_planets(player_ptr, gcfg)

        # Strictly filter to systems allowed by official Stellaris fog of war.
        intel_by_sys: dict[int, int] = {}
        for sid in all_sys_ids:
            idx = sid & mask
            lvl = intel_bytes[idx] if idx < len(intel_bytes) else 0
            if lvl == 0 and sid in extra_revealed:
                lvl = 1
            if lvl > 0:
                intel_by_sys[sid] = lvl

        go_pool_rva = parse_int(grva["galactic_object_pool"])
        planet_pool_rva = parse_int(grva["planet_pool"])
        fixed_scale = float(gocfg["fixed_scale"])
        fx_off = parse_int(gocfg["fixed_x"])
        fy_off = parse_int(gocfg["fixed_y"])
        id_off = parse_int(gocfg["id"])
        sc_ptr_off = parse_int(gocfg["star_class_ptr"])
        sc_key_off = parse_int(gocfg["star_class_key_std_string"])
        name_off = parse_int(gocfg["name_std_string"])
        pl_arr_off = parse_int(gocfg["planets_carray"])
        hl_arr_off = parse_int(gocfg["hyperlanes_carray"])
        hl_stride = parse_int(gocfg["hyperlane_stride"])
        hl_to_off = parse_int(gocfg["hyperlane_to_id"])
        hl_len_off = parse_int(gocfg["hyperlane_fixed_length"])
        max_hl = int(lim["max_hyperlanes_per_system"])
        max_pl = int(lim["max_planets_per_system"])

        # First pass: read core fields ONLY for known systems.
        known_ptrs: dict[int, int] = {}
        known_coords: dict[int, tuple[float, float]] = {}
        known_owners: dict[int, tuple[int | None, str, str]] = {}
        transit_cache: dict[int, str] = {}

        for sid in intel_by_sys:
            sptr = self._pool_lookup(module_base, go_pool_rva, sid, gcfg, pool_cache)
            if not sptr:
                continue
            actual_id = read_u32(self._reader, sptr + id_off)
            if actual_id != sid:
                continue
            raw_x = read_i32(self._reader, sptr + fx_off)
            raw_y = read_i32(self._reader, sptr + fy_off)
            if raw_x is None or raw_y is None:
                continue
            known_ptrs[sid] = sptr
            known_coords[sid] = (raw_x / fixed_scale, raw_y / fixed_scale)

            owner_id = self._read_system_owner(module_base, sptr, gcfg, pool_cache)
            if owner_id is None:
                known_owners[sid] = (None, "", "aperto")
            elif owner_id == player_country_id:
                known_owners[sid] = (owner_id, player_name, "proprio")
            else:
                owner_ptr, owner_name = self._read_country_name(
                    module_base, owner_id, gcfg, country_cache, pool_cache
                )
                if owner_id in transit_cache:
                    t_status = transit_cache[owner_id]
                elif owner_ptr and self._has_closed_borders(owner_ptr, player_country_id, gcfg):
                    t_status = "chiuso"
                    transit_cache[owner_id] = t_status
                else:
                    t_status = "aperto"
                    transit_cache[owner_id] = t_status
                known_owners[sid] = (owner_id, owner_name, t_status)

        # Second pass: build immutable StarSystemNode objects.
        nodes: list[StarSystemNode] = []
        for sid, sptr in known_ptrs.items():
            sx, sy = known_coords[sid]
            lvl = intel_by_sys[sid]
            owner_id, owner_name, t_status = known_owners[sid]

            raw_name = read_std_string(self._reader, sptr + name_off) or ""
            sys_name = self._loc.resolve(raw_name) if raw_name else f"Sistema {sid}"

            star_class = ""
            sc_ptr = read_u64(self._reader, sptr + sc_ptr_off)
            if sc_ptr is not None and is_valid_user_ptr(sc_ptr):
                sc_key = read_std_string(self._reader, sc_ptr + sc_key_off) or ""
                star_class = self._loc.resolve(sc_key) if sc_key else ""

            # Hyperlanes: hide everything about unknown targets (no ID, no name, no coords).
            edges: list[HyperlaneEdge] = []
            hl_data = read_u64(self._reader, sptr + hl_arr_off + 0x08)
            hl_cnt = read_i32(self._reader, sptr + hl_arr_off + 0x14)
            if (
                hl_data is not None
                and hl_cnt is not None
                and 0 < hl_cnt <= max_hl
                and is_valid_user_ptr(hl_data)
            ):
                raw_hl = self._reader.read_bytes(hl_data, hl_cnt * hl_stride)
                if raw_hl is not None and len(raw_hl) >= hl_cnt * hl_stride:
                    for i in range(hl_cnt):
                        base = i * hl_stride
                        to_id = struct.unpack_from("<I", raw_hl, base + hl_to_off)[0]
                        raw_len = struct.unpack_from("<i", raw_hl, base + hl_len_off)[0]
                        edge_len = max(0.0, raw_len / fixed_scale)
                        if to_id in known_ptrs:
                            tx, ty = known_coords[to_id]
                            t_raw_name = (
                                read_std_string(self._reader, known_ptrs[to_id] + name_off) or ""
                            )
                            t_name = (
                                self._loc.resolve(t_raw_name) if t_raw_name else f"Sistema {to_id}"
                            )
                            edges.append(
                                HyperlaneEdge(
                                    target_system_id=to_id,
                                    target_name=t_name,
                                    known=True,
                                    transit_status=known_owners[to_id][2],
                                    direction=compass_direction(tx - sx, ty - sy),
                                    length=edge_len,
                                )
                            )
                        else:
                            # Read ONLY target coordinates to report outgoing line direction.
                            direction = ""
                            uptr = self._pool_lookup(module_base, go_pool_rva, to_id, gcfg, pool_cache)
                            if uptr:
                                ux = read_i32(self._reader, uptr + fx_off)
                                uy = read_i32(self._reader, uptr + fy_off)
                                if ux is not None and uy is not None:
                                    direction = compass_direction(
                                        (ux / fixed_scale) - sx,
                                        (uy / fixed_scale) - sy,
                                    )
                            edges.append(
                                HyperlaneEdge(
                                    target_system_id=None,
                                    target_name="Sistema sconosciuto",
                                    known=False,
                                    transit_status="sconosciuto",
                                    direction=direction,
                                    length=edge_len,
                                )
                            )

            # Bodies: strictly gated by intel >= 2, player ownership, or surveyed planet ID.
            planet_ids = self._read_carray_u32(sptr + pl_arr_off, max_pl)
            has_surveyed = any(pid_val in surveyed_planets for pid_val in planet_ids)
            expose_bodies = (lvl >= 2) or (owner_id == player_country_id) or has_surveyed

            bodies: list[CelestialBody] = []
            surveyed_count = 0
            if expose_bodies:
                p_id_off = parse_int(plcfg["id"])
                p_owner_off = parse_int(plcfg["owner_country_id"])
                p_loc_off = parse_int(plcfg["loc_string_base"]) if "loc_string_base" in plcfg else -1
                p_name_off = parse_int(plcfg["name_std_string"])
                p_cls_ptr_off = parse_int(plcfg["planet_class_ptr"])
                p_cls_key_off = parse_int(plcfg["planet_class_key_std_string"])
                p_size_off = parse_int(plcfg["planet_size"])
                for p_id in planet_ids:
                    pptr = self._pool_lookup(module_base, planet_pool_rva, p_id, gcfg, pool_cache)
                    if not pptr:
                        continue
                    actual_pid = read_u32(self._reader, pptr + p_id_off)
                    if actual_pid != p_id:
                        continue
                    p_name = self._read_loc_string(pptr + p_loc_off, gcfg) if p_loc_off >= 0 else ""
                    if not p_name:
                        raw_pname = read_std_string(self._reader, pptr + p_name_off) or ""
                        p_name = self._loc.resolve(raw_pname) if raw_pname else f"Corpo {p_id}"
                    p_cls_key = ""
                    p_cls_label = ""
                    pcls_ptr = read_u64(self._reader, pptr + p_cls_ptr_off)
                    if pcls_ptr is not None and is_valid_user_ptr(pcls_ptr):
                        p_cls_key = read_std_string(self._reader, pcls_ptr + p_cls_key_off) or ""
                        p_cls_label = self._loc.resolve(p_cls_key) if p_cls_key else ""
                    p_size = read_i32(self._reader, pptr + p_size_off) or 0
                    p_owner_raw = read_u32(self._reader, pptr + p_owner_off)
                    is_colony = p_owner_raw is not None and p_owner_raw != _INVALID_ID
                    p_owner_name = ""
                    if is_colony and p_owner_raw is not None:
                        _, p_owner_name = self._read_country_name(
                            module_base, p_owner_raw, gcfg, country_cache, pool_cache
                        )
                    is_star = p_cls_key.startswith("pc_") and "star" in p_cls_key
                    is_surveyed = (
                        (p_id in surveyed_planets)
                        or (is_colony and p_owner_raw == player_country_id)
                        or (owner_id == player_country_id)
                    )
                    if is_surveyed:
                        surveyed_count += 1
                    bodies.append(
                        CelestialBody(
                            planet_id=p_id,
                            name=p_name,
                            planet_class=p_cls_label,
                            size=max(0, p_size),
                            owner_name=p_owner_name,
                            is_colony=is_colony,
                            is_star=is_star,
                            surveyed=is_surveyed,
                        )
                    )

            nodes.append(
                StarSystemNode(
                    system_id=sid,
                    name=sys_name,
                    x=sx,
                    y=sy,
                    star_class=star_class,
                    intel_level=lvl,
                    owner_country_id=owner_id,
                    owner_name=owner_name,
                    transit_status=t_status,
                    surveyed_count=surveyed_count,
                    total_bodies=len(bodies) if expose_bodies else 0,
                    bodies_hidden_by_intel=not expose_bodies,
                    hyperlanes=tuple(edges),
                    bodies=tuple(bodies),
                )
            )

        cap_xy = known_coords.get(capital_id, (0.0, 0.0)) if capital_id is not None else (0.0, 0.0)
        sig = (
            f"{player_country_id}|{player_name}|{capital_id}|"
            f"{len(all_sys_ids)}|{int(round(cap_xy[0]))}|{int(round(cap_xy[1]))}"
        )
        campaign_key = hashlib.sha256(sig.encode("utf-8")).hexdigest()[:12]

        return GalaxySnapshot(
            status=GalaxyStatus.READY,
            reason="",
            campaign_key=campaign_key,
            player_country_id=player_country_id,
            player_name=player_name,
            capital_system_id=capital_id,
            total_galaxy_systems=len(all_sys_ids),
            systems=tuple(nodes),
            elapsed_ms=max(0.0, (self._clock() - t0) * 1000.0),
        )

    def read_player_fleets_status(self) -> FleetStatusSnapshot:
        """Read ONLY player-owned fleets and combat state (zero AI/enemy leak)."""
        t0 = self._clock()

        def _fail(status: GalaxyStatus, reason: str) -> FleetStatusSnapshot:
            return FleetStatusSnapshot(
                status=status,
                reason=reason,
                player_country_id=None,
                fleets=(),
                elapsed_ms=max(0.0, (self._clock() - t0) * 1000.0),
            )

        gcfg = self._schema.get("galaxy")
        if not isinstance(gcfg, dict) or not isinstance(gcfg.get("fleet"), dict):
            return _fail(GalaxyStatus.SCHEMA_MISMATCH, "missing_fleet_schema")
        if not self._reader.is_attached():
            return _fail(GalaxyStatus.DETACHED, "process_not_attached")
        pid = int(self._reader.get_process_id() or 0)
        module_base = int(self._reader.get_module_base() or 0)
        if module_base <= 0:
            return _fail(GalaxyStatus.READ_ERROR, "invalid_module_base")
        pe_ok, pe_reason = self._ensure_pe_valid(pid, module_base)
        if not pe_ok:
            return _fail(GalaxyStatus.SCHEMA_MISMATCH, pe_reason)

        grva = gcfg["globals_rva"]
        gscfg = gcfg["gamestate"]
        fcfg = gcfg["fleet"]
        gocfg = gcfg["galactic_object"]
        fleet_pool_rva_raw = grva.get("fleet_pool")
        if not fleet_pool_rva_raw:
            return _fail(GalaxyStatus.SCHEMA_MISMATCH, "missing_fleet_pool_rva")

        gs_ptr = read_u64(self._reader, module_base + parse_int(grva["g_pGameState"]))
        if gs_ptr is None or not is_valid_user_ptr(gs_ptr):
            return _fail(GalaxyStatus.NOT_IN_GAME, "gamestate_null")
        players_ptr = read_u64(self._reader, gs_ptr + parse_int(gscfg["players_ptr"]))
        players_cnt = read_i32(self._reader, gs_ptr + parse_int(gscfg["players_count"]))
        if (
            players_ptr is None
            or players_cnt is None
            or players_cnt <= 0
            or not is_valid_user_ptr(players_ptr)
        ):
            return _fail(GalaxyStatus.NOT_IN_GAME, "no_players")
        player_country_id = read_u32(
            self._reader, players_ptr + parse_int(gscfg["player_country_id"])
        )
        if player_country_id is None or player_country_id == _INVALID_ID:
            return _fail(GalaxyStatus.NOT_IN_GAME, "invalid_player_country")

        fleet_pool_ptr = read_u64(self._reader, module_base + parse_int(fleet_pool_rva_raw))
        if fleet_pool_ptr is None or not is_valid_user_ptr(fleet_pool_ptr):
            return _fail(GalaxyStatus.READ_ERROR, "fleet_pool_null")
        pcfg = gcfg["pool"]
        slots_base = read_u64(self._reader, fleet_pool_ptr + parse_int(pcfg["slots_ptr"]))
        capacity = read_u32(self._reader, fleet_pool_ptr + parse_int(pcfg["capacity"]))
        if slots_base is None or capacity is None or not is_valid_user_ptr(slots_base):
            return _fail(GalaxyStatus.READ_ERROR, "fleet_pool_invalid")

        max_fleets = min(int(capacity), int(fcfg.get("max_fleets", 2048)))
        slot_stride = parse_int(pcfg["slot_stride"])
        slot_obj_off = parse_int(pcfg["slot_obj_ptr"])
        fid_off = parse_int(fcfg["id"])
        floc_off = parse_int(fcfg["loc_string_base"])
        fowner_off = parse_int(fcfg["owner_country_id"])
        fsys_off = parse_int(fcfg["current_system_id"])
        fcombat_off = parse_int(fcfg["in_combat"])
        go_pool_rva = parse_int(grva["galactic_object_pool"])
        go_id_off = parse_int(gocfg["id"])
        go_name_off = parse_int(gocfg["name_std_string"])
        sys_name_cache: dict[int, str] = {}
        pool_cache: dict[int, tuple[int, int]] = {}
        fleets: list[PlayerFleetEntry] = []

        raw_slots = self._reader.read_bytes(slots_base, max_fleets * slot_stride)
        use_bulk_slots = raw_slots is not None and len(raw_slots) >= max_fleets * slot_stride

        for idx in range(max_fleets):
            if use_bulk_slots:
                fptr = struct.unpack_from("<Q", raw_slots, idx * slot_stride + slot_obj_off)[0]
            else:
                fptr = read_u64(self._reader, slots_base + slot_obj_off + idx * slot_stride)
            if fptr is None or not is_valid_user_ptr(fptr):
                continue
            owner_id = read_u32(self._reader, fptr + fowner_off)
            if owner_id != player_country_id:
                continue
            fid = read_u32(self._reader, fptr + fid_off)
            if fid is None or fid == _INVALID_ID:
                continue
            fname = self._read_loc_string(fptr + floc_off, gcfg) or f"Flotta {fid}"
            sys_raw = read_u32(self._reader, fptr + fsys_off)
            sys_id = None if (sys_raw is None or sys_raw == _INVALID_ID) else sys_raw
            sys_name = ""
            if sys_id is not None:
                if sys_id in sys_name_cache:
                    sys_name = sys_name_cache[sys_id]
                else:
                    sptr = self._pool_lookup(module_base, go_pool_rva, sys_id, gcfg, pool_cache)
                    if sptr and read_u32(self._reader, sptr + go_id_off) == sys_id:
                        rname = read_std_string(self._reader, sptr + go_name_off) or ""
                        sys_name = self._loc.resolve(rname) if rname else f"Sistema {sys_id}"
                    sys_name_cache[sys_id] = sys_name
            in_combat = (read_i32(self._reader, fptr + fcombat_off) or 0) != 0
            fleets.append(
                PlayerFleetEntry(
                    fleet_id=fid,
                    name=fname,
                    system_id=sys_id,
                    system_name=sys_name,
                    in_combat=in_combat,
                )
            )

        return FleetStatusSnapshot(
            status=GalaxyStatus.READY,
            reason="",
            player_country_id=player_country_id,
            fleets=tuple(fleets),
            elapsed_ms=max(0.0, (self._clock() - t0) * 1000.0),
        )

    def read_diplomacy_status(self) -> DiplomacyStatusSnapshot:
        """Read ONLY contacted empires (has_communications bit 3) and active wars (+0xF4)."""
        t0 = self._clock()

        def _fail(status: GalaxyStatus, reason: str) -> DiplomacyStatusSnapshot:
            return DiplomacyStatusSnapshot(
                status=status,
                reason=reason,
                player_country_id=None,
                player_name="",
                contacts=(),
                elapsed_ms=max(0.0, (self._clock() - t0) * 1000.0),
            )

        gcfg = self._schema.get("galaxy")
        if not isinstance(gcfg, dict) or not isinstance(gcfg.get("country"), dict):
            return _fail(GalaxyStatus.SCHEMA_MISMATCH, "missing_country_schema")
        if not self._reader.is_attached():
            return _fail(GalaxyStatus.DETACHED, "process_not_attached")
        pid = int(self._reader.get_process_id() or 0)
        module_base = int(self._reader.get_module_base() or 0)
        if module_base <= 0:
            return _fail(GalaxyStatus.READ_ERROR, "invalid_module_base")
        pe_ok, pe_reason = self._ensure_pe_valid(pid, module_base)
        if not pe_ok:
            return _fail(GalaxyStatus.SCHEMA_MISMATCH, pe_reason)

        grva = gcfg["globals_rva"]
        gscfg = gcfg["gamestate"]
        ccfg = gcfg["country"]
        gs_ptr = read_u64(self._reader, module_base + parse_int(grva["g_pGameState"]))
        if gs_ptr is None or not is_valid_user_ptr(gs_ptr):
            return _fail(GalaxyStatus.NOT_IN_GAME, "gamestate_null")
        players_ptr = read_u64(self._reader, gs_ptr + parse_int(gscfg["players_ptr"]))
        players_cnt = read_i32(self._reader, gs_ptr + parse_int(gscfg["players_count"]))
        if (
            players_ptr is None
            or players_cnt is None
            or players_cnt <= 0
            or not is_valid_user_ptr(players_ptr)
        ):
            return _fail(GalaxyStatus.NOT_IN_GAME, "no_players")
        player_country_id = read_u32(
            self._reader, players_ptr + parse_int(gscfg["player_country_id"])
        )
        if player_country_id is None or player_country_id == _INVALID_ID:
            return _fail(GalaxyStatus.NOT_IN_GAME, "invalid_player_country")

        country_cache: dict[int, tuple[int, str]] = {}
        pool_cache: dict[int, tuple[int, int]] = {}
        player_ptr, player_name = self._read_country_name(
            module_base, player_country_id, gcfg, country_cache, pool_cache
        )
        if not player_ptr:
            return _fail(GalaxyStatus.READ_ERROR, "player_country_lookup_failed")

        max_rels = int(gcfg["limits"]["max_relations"])
        rm_addr = player_ptr + parse_int(ccfg["relations_manager"])
        rm_owner = read_u64(self._reader, rm_addr + parse_int(ccfg["rm_owner_ptr"]))
        if rm_owner != player_ptr:
            return _fail(GalaxyStatus.READ_ERROR, "relations_owner_mismatch")
        ids_ptr = read_u64(self._reader, rm_addr + parse_int(ccfg["rm_target_ids_ptr"]))
        rels_ptr = read_u64(self._reader, rm_addr + parse_int(ccfg["rm_relations_ptr"]))
        count = read_i32(self._reader, rm_addr + parse_int(ccfg["rm_count"]))
        if (
            ids_ptr is None
            or rels_ptr is None
            or count is None
            or count <= 0
            or count > max_rels
            or not is_valid_user_ptr(ids_ptr)
            or not is_valid_user_ptr(rels_ptr)
        ):
            return DiplomacyStatusSnapshot(
                status=GalaxyStatus.READY,
                reason="",
                player_country_id=player_country_id,
                player_name=player_name,
                contacts=(),
                elapsed_ms=max(0.0, (self._clock() - t0) * 1000.0),
            )

        raw_ids = self._reader.read_bytes(ids_ptr, count * 4)
        if raw_ids is None or len(raw_ids) < count * 4:
            return _fail(GalaxyStatus.READ_ERROR, "relations_ids_unreadable")
        target_ids = struct.unpack_from(f"<{count}I", raw_ids, 0)
        war_off = parse_int(ccfg.get("relation_at_war", "0xF4"))
        flags_off = parse_int(ccfg["relation_flags"])
        comm_bit = int(ccfg.get("has_communications_bit", 3))
        closed_bit = int(ccfg["closed_borders_bit"])

        contacts: list[DiplomaticRelationEntry] = []
        for idx, tid in enumerate(target_ids):
            if tid == player_country_id or tid == _INVALID_ID:
                continue
            rel_ptr = read_u64(self._reader, rels_ptr + idx * 8)
            if rel_ptr is None or not is_valid_user_ptr(rel_ptr):
                continue
            flags = read_u32(self._reader, rel_ptr + flags_off)
            if flags is None or not ((flags >> comm_bit) & 1):
                continue
            tptr, tname = self._read_country_name(module_base, tid, gcfg, country_cache, pool_cache)
            if not tptr or not tname:
                continue
            at_war = (read_i32(self._reader, rel_ptr + war_off) or 0) != 0
            closed = bool((flags >> closed_bit) & 1)
            contacts.append(
                DiplomaticRelationEntry(
                    country_id=tid,
                    country_name=tname,
                    at_war=at_war,
                    closed_borders=closed,
                )
            )

        return DiplomacyStatusSnapshot(
            status=GalaxyStatus.READY,
            reason="",
            player_country_id=player_country_id,
            player_name=player_name,
            contacts=tuple(contacts),
            elapsed_ms=max(0.0, (self._clock() - t0) * 1000.0),
        )
