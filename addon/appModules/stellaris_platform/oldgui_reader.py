"""Read-only pdx_oldgui memory provider for Stellaris 4.6.2."""

from __future__ import annotations

import re
import struct
import time
from typing import Any, Callable

try:
    from ..stellaris_core.models import (
        BodyDeposit,
        GuiRect,
        ProbeSnapshot,
        ProviderStatus,
        RawWidgetNode,
        ScreenPoint,
        SystemBodyMapIcon,
        ViewportInfo,
        WidgetKind,
        WindowSnapshot,
    )
    from ..stellaris_core.text_cleaner import clean_stellaris_text
except ImportError:
    from stellaris_core.models import (
        BodyDeposit,
        GuiRect,
        ProbeSnapshot,
        ProviderStatus,
        RawWidgetNode,
        ScreenPoint,
        SystemBodyMapIcon,
        ViewportInfo,
        WidgetKind,
        WindowSnapshot,
    )
    from stellaris_core.text_cleaner import clean_stellaris_text

from .localisation_loader import StellarisLocalisationResolver
from .message_reader import read_hud_message_label
from .multiplayer_reader import enrich_multiplayer_windows, is_mp_window_source
from .oldgui_structures import (
    compute_widget_rect,
    is_in_rdata,
    is_valid_user_ptr,
    load_oldgui_schema,
    parse_int,
    read_carray_cstrings,
    read_carray_ptrs,
    read_cornered_tile_size,
    read_cstring,
    read_f32,
    read_graphics_node_raw,
    read_i32,
    read_sprite_size,
    read_std_string,
    read_std_u32string,
    read_u8,
    read_u16,
    read_u64,
    read_viewport,
    validate_pe_header,
)
from .win32_memory_backend import MemoryReader

_KIND_MAP: dict[str, WidgetKind] = {
    "container": WidgetKind.CONTAINER,
    "button": WidgetKind.BUTTON,
    "text": WidgetKind.TEXT,
    "checkbox": WidgetKind.CHECKBOX,
    "editbox": WidgetKind.EDITBOX,
    "list": WidgetKind.LIST,
    "dropdown": WidgetKind.DROPDOWN,
    "spinner": WidgetKind.SPINNER,
    "scrollbar": WidgetKind.SCROLLBAR,
    "icon": WidgetKind.ICON,
}


class OldGuiMemoryProvider:
    """Fail-closed external reader for Clausewitz pdx_oldgui widget trees."""

    def __init__(
        self,
        reader: MemoryReader,
        schema: dict[str, Any] | None = None,
        clock: Callable[[], float] = time.monotonic,
        include_raw: bool = False,
        skip_hidden_subtrees: bool = False,
        localisation: StellarisLocalisationResolver | None = None,
    ) -> None:
        self._reader = reader
        self._schema = schema if schema is not None else load_oldgui_schema()
        self._clock = clock
        self._include_raw = bool(include_raw)
        self._skip_hidden_subtrees = bool(skip_hidden_subtrees)
        self._loc = localisation
        self._validated_identity: tuple[int, int] | None = None
        self._last_validation_error: str = ""
        self._last_viewport_size: tuple[int, int] = (0, 0)
        self._sidebar_cache: tuple[tuple[int, int, int], tuple[RawWidgetNode, ...]] | None = None
        self._console_focus_cache: tuple[int, int, bool] | None = None
        self._last_frontend_widget_addrs: set[int] = set()
        self._last_event_cache: tuple[int, tuple[int, ...], WindowSnapshot] | None = None

    def _get_loc(self) -> StellarisLocalisationResolver:
        if self._loc is None:
            self._loc = StellarisLocalisationResolver()
        return self._loc

    def last_viewport_size(self) -> tuple[int, int]:
        """Return (viewport_width, viewport_height) from the latest valid snapshot."""
        return self._last_viewport_size

    def read_active_tooltip(self) -> str:
        """Read the currently visible native Stellaris tooltip from CGuiGraphics Z-order tail."""
        if not self._reader.is_attached():
            return ""
        module_base = self._reader.get_module_base()
        if module_base <= 0:
            return ""
        globals_rva = self._schema["globals_rva"]
        gui_ptr = read_u64(self._reader, module_base + parse_int(globals_rva["g_pGui"]))
        if gui_ptr is None or not is_valid_user_ptr(gui_ptr):
            return ""
        gfx_ptr = read_u64(self._reader, gui_ptr + parse_int(self._schema["cgui"]["graphics"]))
        if gfx_ptr is None or not is_valid_user_ptr(gfx_ptr):
            return ""
        tt_cfg = self._schema.get("tooltip", {})
        target_file = str(tt_cfg.get("type_file", "interface/core.gui"))
        file_off = parse_int(tt_cfg.get("type_file_offset", "0x78"))
        tail_scan = int(tt_cfg.get("tail_scan", 12))
        _zmap, zowners, zvts = self._read_zorder_map_with_vtables(gfx_ptr, module_base)
        if not zowners:
            return ""
        vt_txt = module_base + parse_int(self._schema["vtables_rva"]["CInstantTextBox"])
        go_type_off = parse_int(self._schema["cgui_object"]["type_ptr"])
        go_vis_off = parse_int(self._schema["cgui_object"]["visible"])
        parts: list[str] = []
        for owner in zowners[-tail_scan:]:
            if not is_valid_user_ptr(owner):
                continue
            if zvts.get(owner) != vt_txt:
                continue
            if (read_u8(self._reader, owner + go_vis_off) or 0) == 0:
                continue
            tp = read_u64(self._reader, owner + go_type_off)
            if tp is None or not is_valid_user_ptr(tp):
                continue
            tfile = read_std_string(self._reader, tp + file_off, max_len=64) or ""
            if tfile != target_file:
                continue
            raw_txt = self._read_instant_text_box_string(owner)
            if raw_txt:
                cleaned = raw_txt.replace("\xa0", " ").replace("\\n", ". ").replace("\n", ". ").replace("\r", " ")
                # Normalize visual divider lines (e.g. '--------------') into clean pauses
                while "----" in cleaned:
                    cleaned = cleaned.replace("----", " ")
                cleaned = " ".join(cleaned.replace("---", " ").replace("--", " ").split()).strip(" .")
                if cleaned and cleaned not in parts:
                    parts.append(cleaned)
        return ". ".join(parts)

    def _invalidate_cache(self) -> None:
        self._validated_identity = None
        self._last_validation_error = ""
        self._last_viewport_size = (0, 0)
        self._sidebar_cache = None
        self._console_focus_cache = None
        self._last_frontend_widget_addrs = set()
        self._last_event_cache = None

    def _is_console_focused(self, focused_addr: int) -> bool:
        """Return True when Stellaris g_pGui->focus_object points to the debug console input."""
        if not focused_addr or not is_valid_user_ptr(focused_addr):
            return False
        go_type_off = parse_int(self._schema["cgui_object"]["type_ptr"])
        tp = read_u64(self._reader, focused_addr + go_type_off)
        if tp is None or not is_valid_user_ptr(tp):
            return False
        cache = self._console_focus_cache
        if cache is not None and cache[0] == focused_addr and cache[1] == tp:
            return cache[2]
        type_cfg = self._schema.get("cgui_object_type", {})
        tt_cfg = self._schema.get("tooltip", {})
        name_off = parse_int(type_cfg.get("name_offset", "0x48"))
        file_off = parse_int(type_cfg.get("file_offset", tt_cfg.get("type_file_offset", "0x78")))
        type_name = (read_std_string(self._reader, tp + name_off, max_len=64) or "").strip().lower()
        type_file = (read_std_string(self._reader, tp + file_off, max_len=96) or "").strip().lower()
        is_console = type_name == "console_edit" or "console.gui" in type_file
        self._console_focus_cache = (focused_addr, tp, is_console)
        return is_console

    def _empty_snapshot(
        self,
        status: ProviderStatus,
        reason: str,
        start_time: float,
        pid: int = 0,
    ) -> ProbeSnapshot:
        elapsed_ms = max(0.0, (self._clock() - start_time) * 1000.0)
        return ProbeSnapshot(
            status=status,
            reason=reason,
            timestamp=self._clock(),
            process_id=pid,
            build_version=str(self._schema.get("game_version", "unknown")),
            active_window_name="",
            focused_widget_addr=0,
            viewport=None,
            windows=(),
            read_duration_ms=elapsed_ms,
            stats={
                "windows_count": 0,
                "widgets_total": 0,
                "widgets_visible": 0,
                "buttons_actionable": 0,
            },
        )

    def _read_zorder_map_with_vtables(
        self,
        gfx_ptr: int,
        module_base: int,
    ) -> tuple[dict[int, int], list[int], dict[int, int]]:
        """Return (gui_obj_addr -> z_index, ordered_gui_objects, owner_vtable_map)."""
        cfg = self._schema["cgui_graphics"]
        go_owner_off = parse_int(self._schema["cgraphics_object"]["owner_gui_object"])
        max_z = int(self._schema["limits"]["max_zorder_count"])

        zmap: dict[int, int] = {}
        ordered_owners: list[int] = []
        owner_vtables: dict[int, int] = {}
        for attempt in range(3):
            zmap.clear()
            ordered_owners.clear()
            owner_vtables.clear()
            rank = 0
            for key in ("zorder_primary_array", "zorder_secondary_array"):
                arr_addr = gfx_ptr + parse_int(cfg[key])
                nodes = read_carray_ptrs(self._reader, arr_addr, self._schema, max_count=max_z)
                if not nodes:
                    continue
                for node_ptr in nodes:
                    if not is_valid_user_ptr(node_ptr):
                        continue
                    owner = read_u64(self._reader, node_ptr + go_owner_off)
                    if owner is None or not is_valid_user_ptr(owner):
                        continue
                    vtable = read_u64(self._reader, owner)
                    if vtable is None or not is_in_rdata(vtable, module_base, self._schema):
                        continue
                    zmap[owner] = rank
                    ordered_owners.append(owner)
                    owner_vtables[owner] = vtable
                    rank += 1
            if ordered_owners or attempt >= 2:
                break
            time.sleep(0.006)
        return (zmap, ordered_owners, owner_vtables)

    def _read_zorder_map(
        self,
        gfx_ptr: int,
        module_base: int,
    ) -> tuple[dict[int, int], list[int]]:
        """Return (gui_obj_addr -> z_index, ordered_gui_objects_bottom_to_top)."""
        zmap, ordered_owners, _ = self._read_zorder_map_with_vtables(gfx_ptr, module_base)
        return (zmap, ordered_owners)

    def _is_valid_container(
        self,
        win_ptr: int,
        gui_ptr: int,
        module_base: int,
    ) -> bool:
        if not is_valid_user_ptr(win_ptr):
            return False
        vtable = read_u64(self._reader, win_ptr)
        if vtable is None or not is_in_rdata(vtable, module_base, self._schema):
            return False
        cw_cfg = self._schema["ccontainer_window"]
        owner_gui = read_u64(self._reader, win_ptr + parse_int(cw_cfg["gui_ptr"]))
        return owner_gui == gui_ptr

    def _read_gui_object_flags(
        self,
        gui_obj_ptr: int,
        gui_ptr: int,
        module_base: int,
    ) -> tuple[bool, bool, bool, bool] | None:
        """Validate a CGuiObject in one bulk read and return (always_transparent, visible, locked, enabled)."""
        if not is_valid_user_ptr(gui_obj_ptr):
            return None
        go_cfg = self._schema["cgui_object"]
        gui_off = parse_int(go_cfg["gui_ptr"])
        trans_off = parse_int(go_cfg["always_transparent"])
        vis_off = parse_int(go_cfg["visible"])
        locked_off = parse_int(go_cfg["locked"])
        enabled_off = parse_int(go_cfg["enabled"])
        span = max(0x48, gui_off + 8, trans_off + 1, vis_off + 1, locked_off + 1, enabled_off + 1)
        raw = self._reader.read_bytes(gui_obj_ptr, span)
        if raw is None or len(raw) < span:
            return None
        vtable = struct.unpack_from("<Q", raw, 0)[0]
        if not is_in_rdata(vtable, module_base, self._schema):
            return None
        owner_gui = struct.unpack_from("<Q", raw, gui_off)[0]
        if owner_gui != gui_ptr:
            return None
        return (
            raw[trans_off] != 0,
            raw[vis_off] != 0,
            raw[locked_off] != 0,
            raw[enabled_off] != 0,
        )

    def _read_container_template_name(self, win_ptr: int) -> str:
        cw_cfg = self._schema["ccontainer_window"]
        type_ptr = read_u64(self._reader, win_ptr + parse_int(cw_cfg["type_ptr"]))
        if type_ptr is None or not is_valid_user_ptr(type_ptr):
            return ""
        name = read_cstring(
            self._reader,
            type_ptr + parse_int(cw_cfg["type_name_cstring"]),
            self._schema,
        )
        return name if name is not None else ""

    def _read_instant_text_box_string(self, widget_ptr: int) -> str:
        cfg = self._schema["widgets"]["instant_text_box"]
        alt_flag = read_u8(self._reader, widget_ptr + parse_int(cfg["alt_text_flag"]))
        if alt_flag is not None and alt_flag != 0:
            alt_text = read_std_string(
                self._reader,
                widget_ptr + parse_int(cfg["alt_text_std_string"]),
                max_len=int(self._schema["limits"]["max_string_len"]),
            )
            if alt_text:
                return clean_stellaris_text(alt_text)
        text = read_cstring(
            self._reader,
            widget_ptr + parse_int(cfg["text_cstring"]),
            self._schema,
        )
        return clean_stellaris_text(text) if text else ""

    def _read_edit_box_string(self, widget_ptr: int) -> str:
        cfg = self._schema["widgets"]["edit_box"]
        text = read_std_u32string(
            self._reader,
            widget_ptr + parse_int(cfg["utf32_text_string"]),
            sso_max=int(cfg.get("utf32_sso_max", 3)),
            max_len=int(self._schema["limits"]["max_string_len"]),
        )
        return clean_stellaris_text(text) if text else ""

    def _read_widget_entry(
        self,
        widget_ptr: int,
        widget_name: str,
        kind: WidgetKind,
        gui_ptr: int,
        module_base: int,
        viewport: ViewportInfo | None,
        ancestor_visible: bool,
        focused_addr: int,
        zmap: dict[int, int],
        container_path: str,
        collection_name: str = "",
    ) -> RawWidgetNode | None:
        widgets_cfg = self._schema["widgets"]
        gui_obj_offset = 0
        if kind == WidgetKind.DROPDOWN:
            dd_cfg = widgets_cfg.get("dropdown", {})
            gui_obj_offset = parse_int(dd_cfg.get("gui_object_offset", "0x00"))
        elif kind == WidgetKind.BUTTON:
            gui_obj_offset = parse_int(widgets_cfg["button"]["gui_object_offset"])
        elif kind == WidgetKind.TEXT:
            gui_obj_offset = parse_int(widgets_cfg["instant_text_box"]["gui_object_offset"])
        elif kind == WidgetKind.CHECKBOX:
            gui_obj_offset = parse_int(widgets_cfg["checkbox"]["gui_object_offset"])
        elif kind == WidgetKind.EDITBOX:
            gui_obj_offset = parse_int(widgets_cfg["edit_box"]["gui_object_offset"])
        elif kind == WidgetKind.LIST and collection_name in ("smoothListboxType", "listboxType", "gridBoxType"):
            cfg_key = (
                "smooth_listbox"
                if collection_name == "smoothListboxType"
                else ("listbox" if collection_name == "listboxType" else "gridbox")
            )
            slb_cfg = widgets_cfg.get(cfg_key, {})
            default_off = "0x00" if collection_name == "gridBoxType" else "0x08"
            gui_obj_offset = parse_int(slb_cfg.get("gui_object_offset", default_off))
        elif kind == WidgetKind.ICON:
            ic_cfg = widgets_cfg.get("icon", {})
            gui_obj_offset = parse_int(ic_cfg.get("gui_object_offset", "0x00"))
        elif collection_name == "overlappingElementsBoxType":
            ov_cfg = widgets_cfg.get("overlapping_box", {})
            gui_obj_offset = parse_int(ov_cfg.get("gui_object_offset", "0x00"))

        gui_obj_ptr = widget_ptr + gui_obj_offset
        flags = self._read_gui_object_flags(gui_obj_ptr, gui_ptr, module_base)
        if flags is None:
            return None
        transparent, own_visible, locked, gui_enabled = flags
        effective_visible = ancestor_visible and own_visible
        enabled = gui_enabled and not locked
        checked: bool | None = None
        text = ""
        sprite_name = ""
        rect: GuiRect | None = None

        if kind == WidgetKind.DROPDOWN:
            dd_cfg = widgets_cfg.get("dropdown", {})
            gui_obj_offset = parse_int(dd_cfg.get("gui_object_offset", "0x00"))
        elif kind == WidgetKind.BUTTON:
            bcfg = widgets_cfg["button"]
            state = read_i32(self._reader, widget_ptr + parse_int(bcfg["state"]))
            if state is not None and state == int(bcfg["disabled_state_value"]):
                enabled = False
            raw_text = read_cstring(
                self._reader,
                widget_ptr + parse_int(bcfg["text_cstring"]),
                self._schema,
            )
            text = clean_stellaris_text(raw_text) if raw_text else ""
            if not text and widget_name.lower() == "tradition_adopt_button":
                tr_matches = re.findall(r"/(tr_[a-z0-9_]+)(?:/|$)", container_path.lower())
                if tr_matches:
                    slug = tr_matches[-1]
                    resolved = ""
                    if self._loc is not None:
                        try:
                            resolved = self._loc.resolve(slug)
                        except Exception:
                            resolved = ""
                    raw_human = slug[3:].replace("_", " ").strip().lower()
                    if (
                        resolved
                        and resolved.lower() != slug
                        and not resolved.lower().startswith("tr_")
                        and resolved.lower() != raw_human
                    ):
                        text = clean_stellaris_text(resolved)
                    if not text:
                        tree_m = re.search(r"/tree/tradition_([a-z0-9_]+)/", container_path.lower())
                        body = slug[3:] if slug.startswith("tr_") else slug
                        if tree_m and body.startswith(tree_m.group(1) + "_"):
                            body = body[len(tree_m.group(1)) + 1 :]
                        text = body.replace("_", " ").strip().capitalize()
            gfx_node = read_u64(self._reader, widget_ptr + parse_int(bcfg["graphics_node"]))
            if gfx_node is not None:
                tile_size = read_cornered_tile_size(
                    self._reader,
                    gfx_node,
                    module_base,
                    self._schema,
                )
                if tile_size is not None:
                    # On CCorneredTileSprite, +0x160 stores int32 height, NOT CSpriteType*.
                    rect = compute_widget_rect(
                        self._reader,
                        gfx_node,
                        viewport,
                        self._schema,
                        override_size=tile_size,
                        centered_cartesian=True,
                        cartesian_top_anchored=True,
                    )
                else:
                    sp_ptr = read_u64(
                        self._reader,
                        gfx_node + parse_int(self._schema["cgraphics_object"]["sprite_type_ptr"]),
                    )
                    if sp_ptr is not None and is_valid_user_ptr(sp_ptr):
                        sprite_name = read_std_string(self._reader, sp_ptr + 0x18, max_len=80) or ""
                    frame_off_s = self._schema["cgraphics_object"].get("sprite_frame")
                    if frame_off_s and "checkbox" in sprite_name.lower():
                        frame = read_u16(self._reader, gfx_node + parse_int(frame_off_s))
                        if frame in (1, 2):
                            checked = (frame == 2)
                    sprite_size = read_sprite_size(self._reader, gfx_node, self._schema)
                    rect = compute_widget_rect(
                        self._reader,
                        gfx_node,
                        viewport,
                        self._schema,
                        override_size=sprite_size,
                        centered_cartesian=True,
                    )

        elif kind == WidgetKind.TEXT:
            tcfg = widgets_cfg["instant_text_box"]
            text = self._read_instant_text_box_string(widget_ptr)
            gfx_node = read_u64(self._reader, widget_ptr + parse_int(tcfg["graphics_node"]))
            if gfx_node is not None:
                bt_w = read_i32(
                    self._reader,
                    gfx_node + parse_int(self._schema["cgraphics_object"]["bitmap_text_width"]),
                )
                bt_h = read_i32(
                    self._reader,
                    gfx_node + parse_int(self._schema["cgraphics_object"]["bitmap_text_height"]),
                )
                override = (bt_w, bt_h) if (bt_w and bt_h and bt_w > 0 and bt_h > 0) else None
                rect = compute_widget_rect(
                    self._reader,
                    gfx_node,
                    viewport,
                    self._schema,
                    override_size=override,
                    centered_cartesian=False,
                )

        elif kind == WidgetKind.CHECKBOX:
            ccfg = widgets_cfg["checkbox"]
            state_val = read_i32(self._reader, widget_ptr + parse_int(ccfg["state"]))
            checked_val = int(ccfg["checked_state_value"])
            raw_text = read_cstring(
                self._reader,
                widget_ptr + parse_int(ccfg["text_cstring"]),
                self._schema,
            )
            text = clean_stellaris_text(raw_text) if raw_text else ""
            gfx_node = read_u64(self._reader, widget_ptr + parse_int(ccfg["graphics_node"]))
            if state_val == checked_val:
                checked = True
            elif state_val == 0:
                checked = False
            else:
                checked = None
            if gfx_node is not None and is_valid_user_ptr(gfx_node):
                tile_vt_rva = self._schema.get("vtables_rva", {}).get("CCorneredTileSprite")
                gfx_vt = read_u64(self._reader, gfx_node)
                is_cornered_tile = bool(tile_vt_rva and gfx_vt == module_base + parse_int(tile_vt_rva))
                if is_cornered_tile:
                    # On CCorneredTileSprite, +0x160 stores int32 height, NOT CSpriteType*.
                    tile_size = read_cornered_tile_size(
                        self._reader,
                        gfx_node,
                        module_base,
                        self._schema,
                    )
                    rect = compute_widget_rect(
                        self._reader,
                        gfx_node,
                        viewport,
                        self._schema,
                        override_size=tile_size,
                        centered_cartesian=True,
                        cartesian_top_anchored=True,
                    )
                else:
                    sp_ptr = read_u64(
                        self._reader,
                        gfx_node + parse_int(self._schema["cgraphics_object"]["sprite_type_ptr"]),
                    )
                    if sp_ptr is not None and is_valid_user_ptr(sp_ptr):
                        sp_name_off = parse_int(widgets_cfg.get("icon", {}).get("sprite_name_offset", "0x18"))
                        sprite_name = read_std_string(self._reader, sp_ptr + sp_name_off, max_len=80) or ""
                    if checked is None:
                        frame_off_s = self._schema["cgraphics_object"].get("sprite_frame")
                        if frame_off_s:
                            frame = read_u16(self._reader, gfx_node + parse_int(frame_off_s))
                            checked = (frame == 2) if frame in (1, 2) else None
                    sprite_size = read_sprite_size(self._reader, gfx_node, self._schema)
                    rect = compute_widget_rect(
                        self._reader,
                        gfx_node,
                        viewport,
                        self._schema,
                        override_size=sprite_size,
                        centered_cartesian=True,
                    )

        elif kind == WidgetKind.EDITBOX:
            ecfg = widgets_cfg["edit_box"]
            read_only = read_u8(self._reader, widget_ptr + parse_int(ecfg["read_only"]))
            if read_only is not None and read_only != 0:
                enabled = False
            text = self._read_edit_box_string(widget_ptr)
            width = read_i32(self._reader, widget_ptr + parse_int(ecfg["width"]))
            height = read_i32(self._reader, widget_ptr + parse_int(ecfg["height"]))
            override = (
                (width, height)
                if (width and height and width > 0 and height > 0)
                else None
            )
            gfx_node = read_u64(self._reader, widget_ptr + parse_int(ecfg["graphics_node"]))
            if gfx_node is not None:
                rect = compute_widget_rect(
                    self._reader,
                    gfx_node,
                    viewport,
                    self._schema,
                    override_size=override,
                    centered_cartesian=True,
                )

        elif kind == WidgetKind.ICON:
            ic_cfg = widgets_cfg.get("icon", {})
            gfx_off = parse_int(ic_cfg.get("graphics_node", "0x188"))
            gfx_node = read_u64(self._reader, widget_ptr + gfx_off)
            if gfx_node is not None and is_valid_user_ptr(gfx_node):
                if widget_name.lower() == "agenda_progress_bar":
                    # On progressbartype, skip +0x160 sprite_type_ptr / +0xE0 num_frames entirely.
                    frame_off_s = self._schema["cgraphics_object"].get("sprite_frame")
                    if frame_off_s:
                        frame = read_u16(self._reader, gfx_node + parse_int(frame_off_s))
                        if frame is not None and 0 <= frame <= 100:
                            text = f"{frame}%"
                    rect = compute_widget_rect(
                        self._reader,
                        gfx_node,
                        viewport,
                        self._schema,
                        override_size=None,
                        centered_cartesian=True,
                    )
                else:
                    sp = read_u64(self._reader, gfx_node + parse_int(self._schema["cgraphics_object"]["sprite_type_ptr"]))
                    if sp is not None and is_valid_user_ptr(sp):
                        name_off = parse_int(ic_cfg.get("sprite_name_offset", "0x18"))
                        sn = read_std_string(self._reader, sp + name_off, max_len=80) or ""
                        if sn:
                            sprite_name = sn
                    if widget_name.lower() == "building_icon" and sprite_name.lower().startswith("gfx_building_") and sprite_name.lower() != "gfx_building_unknown":
                        b_slug = sprite_name[4:].lower()
                        raw_human = b_slug[len("building_") :].replace("_", " ").strip().lower()
                        resolved = ""
                        if self._loc is not None:
                            try:
                                resolved = self._loc.resolve(b_slug)
                            except Exception:
                                resolved = ""
                        if resolved and resolved.lower() != b_slug and resolved.lower() != raw_human:
                            text = clean_stellaris_text(resolved)
                        elif raw_human:
                            text = raw_human.capitalize()
                    sprite_size = read_sprite_size(self._reader, gfx_node, self._schema)
                    rect = compute_widget_rect(
                        self._reader,
                        gfx_node,
                        viewport,
                        self._schema,
                        override_size=sprite_size,
                        centered_cartesian=True,
                    )

        elif kind == WidgetKind.SCROLLBAR:
            sb_cfg = widgets_cfg.get("scrollbar", {})
            if "value_float" in sb_cfg:
                val = read_f32(self._reader, widget_ptr + parse_int(sb_cfg["value_float"]))
                if val is not None and -1000.0 <= val <= 10000.0:
                    if abs(val - round(val)) < 1e-3:
                        text = str(int(round(val)))
                    else:
                        text = f"{val:.1f}"
            btn_key = "left_button" if "left_button" in sb_cfg else "thumb_button"
            if btn_key in sb_cfg:
                btn_ptr = read_u64(self._reader, widget_ptr + parse_int(sb_cfg[btn_key]))
                if btn_ptr is not None and is_valid_user_ptr(btn_ptr):
                    gfx_node = read_u64(
                        self._reader,
                        btn_ptr + parse_int(widgets_cfg["button"]["graphics_node"]),
                    )
                    if gfx_node is not None:
                        sprite_size = read_sprite_size(self._reader, gfx_node, self._schema)
                        rect = compute_widget_rect(
                            self._reader,
                            gfx_node,
                            viewport,
                            self._schema,
                            override_size=sprite_size,
                            centered_cartesian=True,
                        )

        z_index = zmap.get(gui_obj_ptr, zmap.get(widget_ptr, -1))
        full_path = f"{container_path}/{widget_name}" if widget_name else container_path
        return RawWidgetNode(
            address=widget_ptr,
            name=widget_name,
            kind=kind,
            text=text,
            visible=effective_visible,
            enabled=enabled,
            transparent=transparent,
            checked=checked,
            focused=(focused_addr != 0 and (focused_addr == gui_obj_ptr or focused_addr == widget_ptr)),
            covered=False,
            z_index=z_index,
            rect=rect,
            container_path=full_path,
            sprite_name=sprite_name,
        )

    def _pair_sibling_button_labels(
        self,
        local_widgets: list[RawWidgetNode],
    ) -> list[RawWidgetNode]:
        """Pair generic unlabeled buttons with transparent sibling text nodes."""
        if not local_widgets:
            return local_widgets
        text_candidates = [
            w
            for w in local_widgets
            if w.kind == WidgetKind.TEXT and w.text.strip()
        ]
        if not text_candidates:
            return local_widgets

        preferred = [
            w for w in text_candidates if w.name.lower() in ("text", "label", "title", "name")
        ]
        pool = preferred if preferred else text_candidates
        buttons = [w for w in local_widgets if w.kind == WidgetKind.BUTTON and not w.text.strip()]
        if not buttons:
            return local_widgets

        if len(buttons) == 1 and len(pool) >= 1:
            label_node = pool[0]
            btn = buttons[0]
            return [
                RawWidgetNode(
                    address=w.address,
                    name=w.name,
                    kind=w.kind,
                    text=label_node.text,
                    visible=w.visible,
                    enabled=w.enabled,
                    transparent=w.transparent,
                    checked=w.checked,
                    focused=w.focused,
                    covered=w.covered,
                    z_index=w.z_index,
                    rect=w.rect,
                    container_path=w.container_path,
                    paired_text_name=label_node.name or "text",
                    sprite_name=w.sprite_name,
                )
                if w is btn
                else w
                for w in local_widgets
            ]
        # Geometric proximity pairing when multiple unlabeled buttons share a container with text nodes.
        replacements: dict[int, RawWidgetNode] = {}
        used_texts: set[int] = set()
        for btn in buttons:
            if btn.rect is None or btn.rect.client_center is None:
                continue
            bx, by = btn.rect.client_center.x, btn.rect.client_center.y
            best_t: tuple[float, int, RawWidgetNode] | None = None
            for tidx, tn in enumerate(pool):
                if tidx in used_texts or tn.rect is None or tn.rect.client_center is None:
                    continue
                dx = abs(tn.rect.client_center.x - bx)
                dy = abs(tn.rect.client_center.y - by)
                dist = (dx * dx + dy * dy) ** 0.5
                if dist <= 40.0 and (best_t is None or dist < best_t[0]):
                    best_t = (dist, tidx, tn)
            if best_t is not None:
                _, tidx, label_node = best_t
                used_texts.add(tidx)
                replacements[id(btn)] = RawWidgetNode(
                    address=btn.address,
                    name=btn.name,
                    kind=btn.kind,
                    text=label_node.text,
                    visible=btn.visible,
                    enabled=btn.enabled,
                    transparent=btn.transparent,
                    checked=btn.checked,
                    focused=btn.focused,
                    covered=btn.covered,
                    z_index=btn.z_index,
                    rect=btn.rect,
                    container_path=btn.container_path,
                    paired_text_name=label_node.name or "text",
                    sprite_name=btn.sprite_name,
                )
        if replacements:
            return [replacements.get(id(w), w) for w in local_widgets]
        return local_widgets

    def _traverse_smooth_listbox_rows(
        self,
        list_ptr: int,
        list_path: str,
        gui_ptr: int,
        module_base: int,
        viewport: ViewportInfo | None,
        ancestor_visible: bool,
        focused_addr: int,
        zmap: dict[int, int],
        visited: set[int],
        depth: int,
        out_widgets: list[RawWidgetNode],
        raw_nodes: list[dict[str, Any]] | None,
        list_cfg_key: str = "smooth_listbox",
    ) -> None:
        slb_cfg = self._schema["widgets"].get(list_cfg_key)
        if not isinstance(slb_cfg, dict) or not ancestor_visible:
            return
        max_rows = int(slb_cfg.get("max_rows", 128))
        max_widgets = int(self._schema["limits"]["max_widgets_per_window"])
        head = read_u64(self._reader, list_ptr + parse_int(slb_cfg["list_head"]))
        raw_count = read_i32(self._reader, list_ptr + parse_int(slb_cfg["list_count"]))
        if head is None or not is_valid_user_ptr(head):
            return
        limit = max_rows if (raw_count is None or raw_count <= 0) else min(int(raw_count), max_rows)
        node_item_off = parse_int(slb_cfg["node_item"])
        node_next_off = parse_int(slb_cfg["node_next"])
        wrap_cw_off = parse_int(slb_cfg["node_container_offset"]) if "node_container_offset" in slb_cfg else None
        cw_sub = parse_int(self._schema["ccontainer_window"]["gui_object_offset"])

        # Compute visible vertical clipping bounds from CSmoothListBox CGraphicsObject (+0x278).
        clip_rect: GuiRect | None = None
        list_gfx_off_str = slb_cfg.get("graphics_node")
        if list_gfx_off_str:
            list_gfx = read_u64(self._reader, list_ptr + parse_int(list_gfx_off_str))
            if list_gfx is not None and is_valid_user_ptr(list_gfx):
                cand_rect = compute_widget_rect(
                    self._reader, list_gfx, viewport, self._schema, centered_cartesian=False
                )
                if cand_rect is not None and cand_rect.height >= 40.0 and cand_rect.client_center is not None:
                    clip_rect = cand_rect
        start_widget_idx = len(out_widgets)

        node = head
        seen_nodes: set[int] = set()
        row_idx = 0
        while node and is_valid_user_ptr(node) and node not in seen_nodes and row_idx < limit:
            if len(out_widgets) >= max_widgets:
                break
            seen_nodes.add(node)
            item_ptr = read_u64(self._reader, node + node_item_off)
            if item_ptr is not None and is_valid_user_ptr(item_ptr):
                row_path = f"{list_path}/row_{row_idx}"
                wrapped_cw = (
                    read_u64(self._reader, item_ptr + wrap_cw_off)
                    if wrap_cw_off is not None
                    else None
                )
                if self._is_valid_container(item_ptr, gui_ptr, module_base):
                    self._traverse_container(
                        win_ptr=item_ptr, container_path=row_path, gui_ptr=gui_ptr,
                        module_base=module_base, viewport=viewport, ancestor_visible=True,
                        focused_addr=focused_addr, zmap=zmap, visited=visited,
                        depth=depth + 1, out_widgets=out_widgets, raw_nodes=raw_nodes,
                    )
                elif self._is_valid_container(item_ptr - cw_sub, gui_ptr, module_base):
                    self._traverse_container(
                        win_ptr=item_ptr - cw_sub, container_path=row_path, gui_ptr=gui_ptr,
                        module_base=module_base, viewport=viewport, ancestor_visible=True,
                        focused_addr=focused_addr, zmap=zmap, visited=visited,
                        depth=depth + 1, out_widgets=out_widgets, raw_nodes=raw_nodes,
                    )
                elif wrapped_cw is not None and self._is_valid_container(wrapped_cw, gui_ptr, module_base):
                    self._traverse_container(
                        win_ptr=wrapped_cw, container_path=row_path, gui_ptr=gui_ptr,
                        module_base=module_base, viewport=viewport, ancestor_visible=True,
                        focused_addr=focused_addr, zmap=zmap, visited=visited,
                        depth=depth + 1, out_widgets=out_widgets, raw_nodes=raw_nodes,
                    )
                else:
                    leaf = self._read_widget_entry(
                        widget_ptr=item_ptr, widget_name=f"row_{row_idx}",
                        kind=WidgetKind.BUTTON, gui_ptr=gui_ptr, module_base=module_base,
                        viewport=viewport, ancestor_visible=True, focused_addr=focused_addr,
                        zmap=zmap, container_path=list_path,
                    )
                    if leaf is not None:
                        out_widgets.append(leaf)
            next_node = read_u64(self._reader, node + node_next_off)
            node = next_node if next_node is not None else 0
            row_idx += 1

        # Tag out-of-bounds row widgets as clipped using matching logical GUI coordinates.
        if clip_rect is not None and clip_rect.client_center is not None:
            top_y = clip_rect.y
            bot_y = clip_rect.y + clip_rect.height
            scroll_pt = clip_rect.client_center
            for idx_w in range(start_widget_idx, len(out_widgets)):
                w = out_widgets[idx_w]
                if w.rect is None or w.rect.client_center is None:
                    continue
                cy = float(w.rect.y) + float(w.rect.height) * 0.5
                if cy < top_y - 2.0 or cy > bot_y + 2.0:
                    direction = -1 if cy < top_y else 1
                    out_widgets[idx_w] = RawWidgetNode(
                        address=w.address,
                        name=w.name,
                        kind=w.kind,
                        text=w.text,
                        visible=w.visible,
                        enabled=w.enabled,
                        transparent=w.transparent,
                        checked=w.checked,
                        focused=w.focused,
                        covered=w.covered,
                        z_index=w.z_index,
                        rect=w.rect,
                        container_path=w.container_path,
                        paired_text_name=w.paired_text_name,
                        sprite_name=w.sprite_name,
                        clipped=True,
                        scroll_container_point=scroll_pt,
                        scroll_direction=direction,
                    )

    def _emit_grid_tile_node(
        self,
        entry_cw: int,
        row_path: str,
        gui_ptr: int,
        module_base: int,
        viewport: ViewportInfo | None,
        focused_addr: int,
        zmap: dict[int, int],
        out_widgets: list[RawWidgetNode],
    ) -> None:
        """Emit a clickable tile node when a CGridBox entry uses background 'bg' in unified children."""
        cw_cfg = self._schema["ccontainer_window"]
        uni_off = parse_int(cw_cfg.get("unified_children_array", "0xB28"))
        uni_ptrs = read_carray_ptrs(self._reader, entry_cw + uni_off, self._schema, max_count=32) or []
        if not uni_ptrs:
            return
        go_type_off = parse_int(self._schema["cgui_object"]["type_ptr"])
        go_vis_off = parse_int(self._schema["cgui_object"]["visible"])
        type_name_off = parse_int(self._schema["widgets"].get("button_type_name_std_string", "0x48"))
        has_bg = False
        bg_addr = entry_cw
        bg_visible = True
        selected: bool | None = None
        for child in uni_ptrs:
            if not is_valid_user_ptr(child):
                continue
            tp = read_u64(self._reader, child + go_type_off)
            if tp is None or not is_valid_user_ptr(tp):
                continue
            tn = read_std_string(self._reader, tp + type_name_off, max_len=64)
            vis = (read_u8(self._reader, child + go_vis_off) or 0) != 0
            if tn == "bg":
                has_bg = True
                bg_addr = child
                bg_visible = vis
            elif tn == "selected_overlay":
                selected = vis
        if not has_bg:
            return
        gfx_node = read_u64(self._reader, entry_cw + parse_int(cw_cfg["graphics_node"]))
        rect = (
            compute_widget_rect(self._reader, gfx_node, viewport, self._schema, centered_cartesian=False)
            if gfx_node is not None and is_valid_user_ptr(gfx_node)
            else None
        )
        # Check if disabled_bg icon is visible inside the entry container.
        tile_enabled = bg_visible
        icon_col = cw_cfg["collections"].get("iconType")
        if isinstance(icon_col, dict):
            iptrs = read_carray_ptrs(self._reader, entry_cw + parse_int(icon_col["objects"]), self._schema, max_count=16) or []
            inames = read_carray_cstrings(self._reader, entry_cw + parse_int(icon_col["names"]), self._schema, max_count=16) or []
            for iname, iptr in zip(inames, iptrs):
                if iname.lower() == "disabled_bg" and is_valid_user_ptr(iptr):
                    if (read_u8(self._reader, iptr + go_vis_off) or 0) != 0:
                        tile_enabled = False
        cw_sub = parse_int(cw_cfg["gui_object_offset"])
        flags = self._read_gui_object_flags(entry_cw + cw_sub, gui_ptr, module_base)
        if flags is not None and not flags[3]:
            tile_enabled = False
        z_index = zmap.get(bg_addr, zmap.get(entry_cw + cw_sub, -1))
        out_widgets.append(
            RawWidgetNode(
                address=bg_addr,
                name="tile",
                kind=WidgetKind.BUTTON,
                text="",
                visible=bool(flags[1]) if flags is not None else bg_visible,
                enabled=tile_enabled,
                transparent=False,
                checked=selected,
                focused=(focused_addr != 0 and (focused_addr == bg_addr or focused_addr == entry_cw)),
                covered=False,
                z_index=z_index,
                rect=rect,
                container_path=f"{row_path}/tile",
            )
        )

    def _traverse_gridbox_entries(
        self,
        grid_ptr: int,
        grid_path: str,
        gui_ptr: int,
        module_base: int,
        viewport: ViewportInfo | None,
        ancestor_visible: bool,
        focused_addr: int,
        zmap: dict[int, int],
        visited: set[int],
        depth: int,
        out_widgets: list[RawWidgetNode],
        raw_nodes: list[dict[str, Any]] | None,
    ) -> None:
        gb_cfg = self._schema["widgets"].get("gridbox")
        if not isinstance(gb_cfg, dict) or not ancestor_visible:
            return
        max_entries = int(gb_cfg.get("max_entries", 128))
        max_widgets = int(self._schema["limits"]["max_widgets_per_window"])
        arr_off = parse_int(gb_cfg.get("entries_array", "0x270"))
        entry_cw_off = parse_int(gb_cfg.get("entry_container_offset", "0x08"))
        cw_sub = parse_int(self._schema["ccontainer_window"]["gui_object_offset"])

        entries = read_carray_ptrs(
            self._reader, grid_ptr + arr_off, self._schema, max_count=max_entries
        )
        if not entries:
            return
        seen_entries: set[int] = set()
        for row_idx, entry_ptr in enumerate(entries):
            if len(out_widgets) >= max_widgets:
                break
            if not is_valid_user_ptr(entry_ptr) or entry_ptr in seen_entries:
                continue
            seen_entries.add(entry_ptr)
            wrapped_cw = read_u64(self._reader, entry_ptr + entry_cw_off)
            entry_cw = 0
            if wrapped_cw is not None and self._is_valid_container(wrapped_cw, gui_ptr, module_base):
                entry_cw = wrapped_cw
            elif self._is_valid_container(entry_ptr, gui_ptr, module_base):
                entry_cw = entry_ptr
            elif self._is_valid_container(entry_ptr - cw_sub, gui_ptr, module_base):
                entry_cw = entry_ptr - cw_sub
            if not entry_cw or entry_cw in visited:
                continue
            row_path = f"{grid_path}/row_{row_idx}"
            self._emit_grid_tile_node(
                entry_cw=entry_cw,
                row_path=row_path,
                gui_ptr=gui_ptr,
                module_base=module_base,
                viewport=viewport,
                focused_addr=focused_addr,
                zmap=zmap,
                out_widgets=out_widgets,
            )
            self._traverse_container(
                win_ptr=entry_cw, container_path=row_path, gui_ptr=gui_ptr,
                module_base=module_base, viewport=viewport, ancestor_visible=True,
                focused_addr=focused_addr, zmap=zmap, visited=visited,
                depth=depth + 1, out_widgets=out_widgets, raw_nodes=raw_nodes,
            )

    def _traverse_container(
        self,
        win_ptr: int,
        container_path: str,
        gui_ptr: int,
        module_base: int,
        viewport: ViewportInfo | None,
        ancestor_visible: bool,
        focused_addr: int,
        zmap: dict[int, int],
        visited: set[int],
        depth: int,
        out_widgets: list[RawWidgetNode],
        raw_nodes: list[dict[str, Any]] | None,
    ) -> None:
        max_depth = int(self._schema["limits"]["max_tree_depth"])
        max_widgets = int(self._schema["limits"]["max_widgets_per_window"])
        if depth > max_depth or len(out_widgets) >= max_widgets or win_ptr in visited:
            return
        if not self._is_valid_container(win_ptr, gui_ptr, module_base):
            return
        visited.add(win_ptr)

        cw_cfg = self._schema["ccontainer_window"]
        sub_offset = parse_int(cw_cfg["gui_object_offset"])
        flags = self._read_gui_object_flags(win_ptr + sub_offset, gui_ptr, module_base)
        if flags is None:
            return
        _transparent, own_visible, _locked, _enabled = flags
        effective_visible = ancestor_visible and own_visible
        if self._skip_hidden_subtrees and not effective_visible:
            return

        if raw_nodes is not None and len(raw_nodes) < 16:
            gfx_node = read_u64(self._reader, win_ptr + parse_int(cw_cfg["graphics_node"]))
            if gfx_node is not None:
                raw_info = read_graphics_node_raw(self._reader, gfx_node, self._schema)
                if raw_info is not None:
                    raw_info["container_path"] = container_path
                    raw_info["visible"] = effective_visible
                    raw_nodes.append(raw_info)

        collections = cw_cfg["collections"]
        local_widgets: list[RawWidgetNode] = []
        child_containers: list[tuple[int, str]] = []

        for col_name, col_def in collections.items():
            if len(out_widgets) + len(local_widgets) >= max_widgets:
                break
            kind_str = str(col_def["kind"])
            kind = _KIND_MAP.get(kind_str, WidgetKind.UNKNOWN)
            if kind == WidgetKind.ICON:
                path_low = container_path.lower()
                want_icons = any(
                    tok in path_low
                    for tok in (
                        "discoveries_view",
                        "relic",
                        "astral",
                        "specimen",
                        "vivarium",
                        "leader_view",
                        "buildings_box",
                        "council_agenda_container",
                    )
                )
                if not want_icons:
                    continue
            ptrs = read_carray_ptrs(
                self._reader, win_ptr + parse_int(col_def["objects"]), self._schema
            )
            names = read_carray_cstrings(
                self._reader, win_ptr + parse_int(col_def["names"]), self._schema
            )
            if not ptrs or names is None:
                continue
            count = min(len(ptrs), len(names))
            for idx in range(count):
                child_ptr = ptrs[idx]
                child_name = names[idx]
                if not is_valid_user_ptr(child_ptr):
                    continue
                if kind == WidgetKind.ICON:
                    nl = child_name.lower()
                    if any(skip in nl for skip in ("hex_bg", "line", "frame", "border", "shadow", "glow", "bg", "background", "stripe")):
                        if nl not in ("frame_unused",):
                            continue
                if kind == WidgetKind.SCROLLBAR:
                    nl = child_name.lower()
                    if nl in ("vertical_scrollbar", "horizontal_scrollbar", "extended_scrollbar"):
                        continue
                if col_name == "containerWindowType":
                    child_path = f"{container_path}/{child_name}" if child_name else container_path
                    if (
                        effective_visible
                        and child_name.lower() == "on_hover_container"
                        and "council_view" in container_path.lower()
                        and child_ptr not in visited
                    ):
                        cw_sub_h = parse_int(cw_cfg["gui_object_offset"])
                        go_vis_h = parse_int(self._schema["cgui_object"]["visible"])
                        if read_u8(self._reader, child_ptr + cw_sub_h + go_vis_h) == 0:
                            visited.add(child_ptr)
                            local_widgets.extend(
                                self._read_council_hover_names(
                                    hover_win_ptr=child_ptr,
                                    hover_path=child_path,
                                    gui_ptr=gui_ptr,
                                    module_base=module_base,
                                    viewport=viewport,
                                    focused_addr=focused_addr,
                                    zmap=zmap,
                                )
                            )
                            continue
                    child_containers.append((child_ptr, child_path))
                else:
                    if len(out_widgets) + len(local_widgets) >= max_widgets:
                        break
                    widget = self._read_widget_entry(
                        widget_ptr=child_ptr,
                        widget_name=child_name,
                        kind=kind,
                        gui_ptr=gui_ptr,
                        module_base=module_base,
                        viewport=viewport,
                        ancestor_visible=effective_visible,
                        focused_addr=focused_addr,
                        zmap=zmap,
                        container_path=container_path,
                        collection_name=col_name,
                    )
                    if widget is not None:
                        local_widgets.append(widget)
                        if col_name == "dropDownBoxType" and widget.visible:
                            dd_cfg = self._schema["widgets"].get("dropdown", {})
                            hdr_off = parse_int(dd_cfg.get("header_window", "0x2F8"))
                            hdr_ptr = read_u64(self._reader, child_ptr + hdr_off)
                            if hdr_ptr is not None and is_valid_user_ptr(hdr_ptr):
                                self._traverse_container(
                                    win_ptr=hdr_ptr,
                                    container_path=widget.container_path,
                                    gui_ptr=gui_ptr,
                                    module_base=module_base,
                                    viewport=viewport,
                                    ancestor_visible=widget.visible,
                                    focused_addr=focused_addr,
                                    zmap=zmap,
                                    visited=visited,
                                    depth=depth + 1,
                                    out_widgets=out_widgets,
                                    raw_nodes=raw_nodes,
                                )
                            exp_off = parse_int(dd_cfg.get("expanded_window", "0x2F0"))
                            exp_ptr = read_u64(self._reader, child_ptr + exp_off)
                            if exp_ptr is not None and is_valid_user_ptr(exp_ptr) and self._is_valid_container(exp_ptr, gui_ptr, module_base):
                                cw_sub_dd = parse_int(self._schema["ccontainer_window"]["gui_object_offset"])
                                vis_dd = parse_int(self._schema["cgui_object"]["visible"])
                                if (read_u8(self._reader, exp_ptr + cw_sub_dd + vis_dd) or 0) != 0:
                                    self._traverse_container(
                                        win_ptr=exp_ptr,
                                        container_path=f"{widget.container_path}/expanded",
                                        gui_ptr=gui_ptr,
                                        module_base=module_base,
                                        viewport=viewport,
                                        ancestor_visible=True,
                                        focused_addr=focused_addr,
                                        zmap=zmap,
                                        visited=visited,
                                        depth=depth + 1,
                                        out_widgets=out_widgets,
                                        raw_nodes=raw_nodes,
                                    )
                        if col_name in ("smoothListboxType", "listboxType") and widget.visible:
                            self._traverse_smooth_listbox_rows(
                                list_ptr=child_ptr,
                                list_path=widget.container_path,
                                gui_ptr=gui_ptr,
                                module_base=module_base,
                                viewport=viewport,
                                ancestor_visible=effective_visible,
                                focused_addr=focused_addr,
                                zmap=zmap,
                                visited=visited,
                                depth=depth,
                                out_widgets=out_widgets,
                                raw_nodes=raw_nodes,
                                list_cfg_key=("smooth_listbox" if col_name == "smoothListboxType" else "listbox"),
                            )
                        if col_name == "overlappingElementsBoxType" and widget.visible:
                            ov_entries = self._read_overlapping_box_entries(
                                box_ptr=child_ptr,
                                box_path=widget.container_path,
                                gui_ptr=gui_ptr,
                                module_base=module_base,
                                viewport=viewport,
                                ancestor_visible=effective_visible,
                                focused_addr=focused_addr,
                                zmap=zmap,
                                remaining_budget=max(0, max_widgets - (len(out_widgets) + len(local_widgets))),
                            )
                            local_widgets.extend(ov_entries)
                        if col_name == "gridBoxType" and widget.visible:
                            self._traverse_gridbox_entries(
                                grid_ptr=child_ptr,
                                grid_path=widget.container_path,
                                gui_ptr=gui_ptr,
                                module_base=module_base,
                                viewport=viewport,
                                ancestor_visible=effective_visible,
                                focused_addr=focused_addr,
                                zmap=zmap,
                                visited=visited,
                                depth=depth,
                                out_widgets=out_widgets,
                                raw_nodes=raw_nodes,
                            )
                        if kind == WidgetKind.SCROLLBAR:
                            sb_cfg = self._schema["widgets"].get("scrollbar", {})
                            for suffix, key in (("prev", "left_button"), ("next", "right_button")):
                                if key not in sb_cfg:
                                    continue
                                btn_ptr = read_u64(
                                    self._reader,
                                    child_ptr + parse_int(sb_cfg[key]),
                                )
                                if btn_ptr is None or not is_valid_user_ptr(btn_ptr):
                                    continue
                                child_btn = self._read_widget_entry(
                                    widget_ptr=btn_ptr,
                                    widget_name=f"{child_name}_{suffix}",
                                    kind=WidgetKind.BUTTON,
                                    gui_ptr=gui_ptr,
                                    module_base=module_base,
                                    viewport=viewport,
                                    ancestor_visible=widget.visible,
                                    focused_addr=focused_addr,
                                    zmap=zmap,
                                    container_path=widget.container_path,
                                )
                                if child_btn is not None:
                                    local_widgets.append(child_btn)
                        if kind == WidgetKind.SPINNER:
                            sp_cfg = self._schema["widgets"].get("spinner", {})
                            for suffix, key in (("prev", "prev_button"), ("next", "next_button")):
                                if key not in sp_cfg:
                                    continue
                                btn_ptr = read_u64(
                                    self._reader,
                                    child_ptr + parse_int(sp_cfg[key]),
                                )
                                if btn_ptr is None or not is_valid_user_ptr(btn_ptr):
                                    continue
                                child_btn = self._read_widget_entry(
                                    widget_ptr=btn_ptr,
                                    widget_name=f"{child_name}_{suffix}" if child_name else suffix,
                                    kind=WidgetKind.BUTTON,
                                    gui_ptr=gui_ptr,
                                    module_base=module_base,
                                    viewport=viewport,
                                    ancestor_visible=widget.visible,
                                    focused_addr=focused_addr,
                                    zmap=zmap,
                                    container_path=widget.container_path,
                                )
                                if child_btn is not None:
                                    local_widgets.append(child_btn)

        out_widgets.extend(self._pair_sibling_button_labels(local_widgets))

        for child_ptr, child_path in child_containers:
            if len(out_widgets) >= max_widgets:
                break
            self._traverse_container(
                win_ptr=child_ptr,
                container_path=child_path,
                gui_ptr=gui_ptr,
                module_base=module_base,
                viewport=viewport,
                ancestor_visible=effective_visible,
                focused_addr=focused_addr,
                zmap=zmap,
                visited=visited,
                depth=depth + 1,
                out_widgets=out_widgets,
                raw_nodes=raw_nodes,
            )

    def _read_overlapping_box_entries(
        self,
        box_ptr: int,
        box_path: str,
        gui_ptr: int,
        module_base: int,
        viewport: ViewportInfo | None,
        ancestor_visible: bool,
        focused_addr: int,
        zmap: dict[int, int],
        remaining_budget: int,
    ) -> list[RawWidgetNode]:
        """Fail-closed traversal for Clausewitz COverlappingElementsBox entries."""
        if remaining_budget <= 0 or not is_valid_user_ptr(box_ptr):
            return []
        ov_cfg = self._schema.get("widgets", {}).get("overlapping_box")
        vt_rva_s = self._schema.get("vtables_rva", {}).get("COverlappingElementsBox")
        if not isinstance(ov_cfg, dict) or not vt_rva_s:
            return []
        vtable = read_u64(self._reader, box_ptr)
        expected_vt = module_base + parse_int(vt_rva_s)
        if vtable is None or not is_in_rdata(vtable, module_base, self._schema) or vtable != expected_vt:
            return []

        list_count = read_i32(self._reader, box_ptr + parse_int(ov_cfg.get("list_count", "0x130")))
        if list_count is None or list_count <= 0 or list_count > 1024:
            return []
        list_head = read_u64(self._reader, box_ptr + parse_int(ov_cfg.get("list_head", "0x120")))
        if list_head is None or not is_valid_user_ptr(list_head):
            return []
        list_tail = read_u64(self._reader, box_ptr + parse_int(ov_cfg.get("list_tail", "0x128")))
        if list_tail is None or not is_valid_user_ptr(list_tail):
            return []

        node_item_off = parse_int(ov_cfg.get("node_item", "0x00"))
        node_next_off = parse_int(ov_cfg.get("node_next", "0x10"))
        item_cwin_off = parse_int(ov_cfg.get("item_container_offset", "0x50"))
        item_data_off = parse_int(ov_cfg.get("item_data_offset", "0x80"))
        data_key_off = parse_int(ov_cfg.get("data_key_std_string", "0x20"))
        max_items = min(int(ov_cfg.get("max_items", 32)), list_count, remaining_budget)
        max_steps = min(list_count, max(max_items * 2, 1), 128)
        cw_gfx_off = parse_int(self._schema["ccontainer_window"]["graphics_node"])

        results: list[RawWidgetNode] = []
        seen_nodes: set[int] = set()
        cur = list_head
        idx = 0
        steps = 0
        while cur is not None and is_valid_user_ptr(cur) and cur not in seen_nodes and idx < max_items and steps < max_steps:
            seen_nodes.add(cur)
            steps += 1
            item_ptr = read_u64(self._reader, cur + node_item_off)
            if item_ptr is not None and is_valid_user_ptr(item_ptr):
                data_ptr = read_u64(self._reader, item_ptr + item_data_off)
                raw_key = ""
                if data_ptr is not None and is_valid_user_ptr(data_ptr):
                    cand_key = read_std_string(self._reader, data_ptr + data_key_off, max_len=64) or ""
                    if re.match(r"^[a-z][a-z0-9_]{2,63}$", cand_key):
                        raw_key = cand_key
                if raw_key:
                    body = raw_key
                    for pfx in ("leader_trait_", "ethic_", "civic_", "trait_"):
                        if body.startswith(pfx):
                            body = body[len(pfx) :]
                            break
                    raw_human = body.replace("_", " ").strip().lower()
                    label = ""
                    if self._loc is not None:
                        try:
                            resolved = self._loc.resolve(raw_key)
                        except Exception:
                            resolved = ""
                        if resolved and resolved.lower() != raw_key and resolved.lower() != raw_human:
                            label = clean_stellaris_text(resolved)
                    if not label:
                        label = raw_human.capitalize()

                    rect: GuiRect | None = None
                    cwin_ptr = read_u64(self._reader, item_ptr + item_cwin_off)
                    if cwin_ptr is not None and is_valid_user_ptr(cwin_ptr) and self._is_valid_container(cwin_ptr, gui_ptr, module_base):
                        gfx_node = read_u64(self._reader, cwin_ptr + cw_gfx_off)
                        if gfx_node is not None and is_valid_user_ptr(gfx_node):
                            rect = compute_widget_rect(
                                self._reader,
                                gfx_node,
                                viewport,
                                self._schema,
                                override_size=None,
                                centered_cartesian=False,
                            )

                    results.append(
                        RawWidgetNode(
                            address=item_ptr,
                            name=f"ov_{idx}",
                            kind=WidgetKind.TEXT,
                            text=label,
                            visible=ancestor_visible,
                            enabled=True,
                            transparent=True,
                            checked=None,
                            focused=False,
                            covered=False,
                            z_index=zmap.get(item_ptr, -1),
                            rect=rect,
                            container_path=f"{box_path}/{raw_key}",
                        )
                    )
                    idx += 1
            cur = read_u64(self._reader, cur + node_next_off)
        return results

    def _read_council_hover_names(
        self,
        hover_win_ptr: int,
        hover_path: str,
        gui_ptr: int,
        module_base: int,
        viewport: ViewportInfo | None,
        focused_addr: int,
        zmap: dict[int, int],
    ) -> list[RawWidgetNode]:
        """Read only non-empty counselor name texts from hidden council_view on_hover_container."""
        if not self._is_valid_container(hover_win_ptr, gui_ptr, module_base):
            return []
        cw_cfg = self._schema["ccontainer_window"]
        tx_col = cw_cfg["collections"].get("instantTextBoxType")
        if not isinstance(tx_col, dict):
            return []
        ptrs = read_carray_ptrs(self._reader, hover_win_ptr + parse_int(tx_col["objects"]), self._schema)
        names = read_carray_cstrings(self._reader, hover_win_ptr + parse_int(tx_col["names"]), self._schema)
        if not ptrs or names is None:
            return []
        out: list[RawWidgetNode] = []
        for child_ptr, child_name in zip(ptrs, names):
            if child_name.lower() not in ("name_with_title_text", "name_without_title_text"):
                continue
            if not is_valid_user_ptr(child_ptr):
                continue
            raw_text = self._read_instant_text_box_string(child_ptr)
            cleaned = clean_stellaris_text(raw_text) if raw_text else ""
            if not cleaned:
                continue
            out.append(
                RawWidgetNode(
                    address=child_ptr,
                    name=child_name,
                    kind=WidgetKind.TEXT,
                    text=cleaned,
                    visible=True,
                    enabled=True,
                    transparent=True,
                    checked=None,
                    focused=False,
                    covered=False,
                    z_index=zmap.get(child_ptr, -1),
                    rect=None,
                    container_path=f"{hover_path}/{child_name}",
                )
            )
        return out

    def _build_window_snapshot(
        self,
        win_ptr: int,
        fallback_name: str,
        source: str,
        gui_ptr: int,
        module_base: int,
        viewport: ViewportInfo | None,
        focused_addr: int,
        zmap: dict[int, int],
        raw_nodes: list[dict[str, Any]] | None,
    ) -> WindowSnapshot | None:
        if not self._is_valid_container(win_ptr, gui_ptr, module_base):
            return None
        cw_cfg = self._schema["ccontainer_window"]
        sub_obj = win_ptr + parse_int(cw_cfg["gui_object_offset"])
        flags = self._read_gui_object_flags(sub_obj, gui_ptr, module_base)
        if flags is None:
            return None
        _transparent, visible, locked, gui_enabled = flags
        template_name = self._read_container_template_name(win_ptr)
        name = fallback_name or template_name or f"window_0x{win_ptr:X}"
        z_index = zmap.get(sub_obj, zmap.get(win_ptr, -1))
        if self._skip_hidden_subtrees and not visible:
            return WindowSnapshot(
                name=name,
                template_name=template_name,
                address=win_ptr,
                source=source,
                visible=False,
                enabled=(gui_enabled and not locked),
                active=False,
                z_index=z_index,
                widgets=(),
            )
        widgets: list[RawWidgetNode] = []
        self._traverse_container(
            win_ptr=win_ptr,
            container_path=name,
            gui_ptr=gui_ptr,
            module_base=module_base,
            viewport=viewport,
            ancestor_visible=visible,
            focused_addr=focused_addr,
            zmap=zmap,
            visited=set(),
            depth=0,
            out_widgets=widgets,
            raw_nodes=raw_nodes,
        )
        effective_z = max(
            [z_index] + [w.z_index for w in widgets if w.visible and w.z_index >= 0]
        )
        return WindowSnapshot(
            name=name,
            template_name=template_name,
            address=win_ptr,
            source=source,
            visible=visible,
            enabled=(gui_enabled and not locked),
            active=False,
            z_index=effective_z,
            widgets=tuple(widgets),
        )

    def _apply_active_and_coverage(
        self,
        windows: list[WindowSnapshot],
    ) -> tuple[str, tuple[WindowSnapshot, ...]]:
        """Identify the topmost active window and mark obscured underlying controls."""
        # Ignore idle floating advisor_window (only 3D icon/button, no informative text).
        def _is_idle_advisor(w: WindowSnapshot) -> bool:
            if w.source != "advisor_window" and w.name != "advisor_window":
                return False
            vis_w = [it for it in w.widgets if it.visible]
            has_txt = any(it.kind == WidgetKind.TEXT and it.text.strip() for it in vis_w)
            btns = [it for it in vis_w if it.kind == WidgetKind.BUTTON]
            return (not has_txt) and len(btns) <= 2

        # Ignore persistent Galactic Community unread-proposals HUD button window
        # (offset 0xD08 points to galactic_community_button_window when closed).
        def _is_idle_galactic_community_btn(w: WindowSnapshot) -> bool:
            src_low = (w.source or "").lower()
            name_low = (w.name or "").lower()
            if name_low == "galactic_community_button_window":
                return True
            if src_low not in ("galactic_community_view", "galactic_community_alt") and name_low not in ("galactic_community_view", "galactic_community_alt"):
                return False
            vis_btns = [it for it in w.widgets if it.visible and it.kind == WidgetKind.BUTTON]
            return 0 < len(vis_btns) <= 1 and all("galactic_community_button" in (it.name or "").lower() for it in vis_btns)

        # Ignore empty docked tutorial banner when it has no text and <= 1 visible button.
        def _is_idle_tutorial_docked(w: WindowSnapshot) -> bool:
            if w.source != "tutorial_mission_window_docked" and w.name != "tutorial_mission_window_docked":
                return False
            vis_w = [it for it in w.widgets if it.visible]
            has_txt = any(it.kind == WidgetKind.TEXT and it.text.strip() for it in vis_w)
            btns = [it for it in vis_w if it.kind == WidgetKind.BUTTON]
            return (not has_txt) and len(btns) <= 1

        visible_windows = [
            w for w in windows
            if w.visible
            and not _is_idle_advisor(w)
            and not _is_idle_galactic_community_btn(w)
            and not _is_idle_tutorial_docked(w)
        ]
        if not visible_windows:
            return ("", tuple(windows))

        def _window_priority(win: WindowSnapshot) -> tuple[int, int, int, int]:
            # Priority tiers: 4 confirmation popups, 3 system menus/events/modals, 2 sub-overlays/pickers, 1 entity/panel views, 0 base HUD, -1 helper bar.
            tier4_ids = ("popup_dialog", "popup_view")
            tier3_ids = (
                "event_window", "pause_menu", "settings_view", "savegame_view", "loadgame_view",
                "context_orders", "outliner_options",
                "monthly_trade_view", "colonize_planet_view", "combat_stats_view",
                "assign_trait_view", "select_leader_view", "assign_leader_view", "ascension_perks_view",
                "war_goals_view", "agreement_negotiation_view", "espionage_operation_view",
                "diplomacy_incoming_view", "diplomacy_voting_view", "rename_dialog",
                "megastructure_selection", "destination_selection", "select_new_tenet_view",
                "envoy_selection_view", "contract_accept_view", "ship_designer_role_selection",
                "focus_completed", "traditions_alt",
                "mp_host_window", "mp_connect_window", "mp_connecting_window",
                "mp_country_settings_view", "mp_country_password_view",
                "hotjoin_country_selection_view", "ingame_lobby_window",
                "research_completed_view",
            )
            if win.source == "main_bottom":
                tier = -1
            elif win.source in tier4_ids or win.name in tier4_ids:
                tier = 4
            elif win.source in tier3_ids or win.name in tier3_ids:
                tier = 3
            elif win.source in ("frontendgui", "maingui", "outliner", "zorder"):
                tier = 0
            elif win.source in (
                "technology_view", "planet_view", "market_view", "fleet_view", "fleet_action_view",
                "starbase_view", "fleet_manager_view", "expansion_planner_view", "combat_view",
                "ship_designer_view", "ship_designer_creatures", "ship_view", "ship_design_view",
                "army_view", "home_base_view", "leader_view",
                "council_view", "government_view", "edicts_view", "factions_view", "situation_log", "empire_view",
                "leaders_view", "leader_pool_view", "traditions_view", "species_view", "galaxy_view",
                "diplomacy_view", "first_contact_view", "federation_view", "galactic_community_view",
                "galactic_community_alt", "waroverview", "waroverview_alt", "claims_view",
                "discoveries_view", "anomaly_view", "archaeology_view", "astral_rift_view",
                "megastructure_view", "waystation_view", "waystation_network_view",
                "manual_resettlement_view", "slave_pool_view", "sector_edit_view", "category_policies_view",
                "diplomatic_favors_view", "synaptic_lathe_view", "cosmic_storm_visible_view",
                "alliance_view", "proxy_war_view", "election_view", "democratic_election_view",
                "endscreen", "endscreen_alt", "databank_window", "contract_selection_view",
                "the_tempest_invocator_relic_view",
                "advisor_window", "tutorial_mission_window", "tutorial_mission_window_docked",
                "musicplayer", "bottombar_help_menu",
                "gotobox", "ambient_object_view",
            ):
                tier = 1
            else:
                tier = 2
            prefer_main = 1 if win.source == "maingui" else 0
            return (tier, prefer_main, win.z_index, 1 if win.enabled else 0)

        active_win = max(visible_windows, key=_window_priority)
        active_name = active_win.name
        updated: list[WindowSnapshot] = []
        for win in windows:
            is_active = win.address == active_win.address and win.visible
            coexists_with_main = (
                active_win.source == "maingui" and win.source in ("outliner", "main_bottom")
            )
            covered_window = (
                win.visible
                and not is_active
                and not coexists_with_main
                and (
                    win.z_index < active_win.z_index
                    or active_win.source not in ("frontendgui", "maingui", "outliner", "zorder")
                )
            )
            if covered_window:
                new_widgets = tuple(
                    RawWidgetNode(
                        address=w.address,
                        name=w.name,
                        kind=w.kind,
                        text=w.text,
                        visible=w.visible,
                        enabled=w.enabled,
                        transparent=w.transparent,
                        checked=w.checked,
                        focused=w.focused,
                        covered=True,
                        z_index=w.z_index,
                        rect=w.rect,
                        container_path=w.container_path,
                        paired_text_name=w.paired_text_name,
                        sprite_name=w.sprite_name,
                        clipped=w.clipped,
                        scroll_container_point=w.scroll_container_point,
                        scroll_direction=w.scroll_direction,
                    )
                    for w in win.widgets
                )
            else:
                new_widgets = win.widgets
            updated.append(
                WindowSnapshot(
                    name=win.name,
                    template_name=win.template_name,
                    address=win.address,
                    source=win.source,
                    visible=win.visible,
                    enabled=win.enabled,
                    active=is_active,
                    z_index=win.z_index,
                    widgets=new_widgets,
                )
            )
        return (active_name, tuple(updated))

    def _collect_zorder_widgets(
        self,
        window_name: str,
        ordered_z_owners: list[int],
        exclude_addrs: set[int],
        gui_ptr: int,
        module_base: int,
        viewport: ViewportInfo | None,
        focused_addr: int,
        zmap: dict[int, int],
    ) -> list[RawWidgetNode]:
        """Collect visible leaf widgets directly from CGuiGraphics Z-order (handles empty root containers like game_setup)."""
        vts = self._schema["vtables_rva"]
        vt_btn = module_base + parse_int(vts["CButton"])
        vt_txt = module_base + parse_int(vts["CInstantTextBox"])
        vt_chk_sub = module_base + parse_int(vts["CCheckBox_gui_object"])
        vt_edit = module_base + parse_int(vts["CEditBox"])
        chk_off = parse_int(self._schema["widgets"]["checkbox"]["gui_object_offset"])
        max_widgets = int(self._schema["limits"]["max_widgets_per_window"])

        out: list[RawWidgetNode] = []
        seen: set[int] = set()
        for idx, owner in enumerate(ordered_z_owners):
            if len(out) >= max_widgets or owner in seen or owner in exclude_addrs:
                continue
            vt = read_u64(self._reader, owner)
            if vt is None or not is_in_rdata(vt, module_base, self._schema):
                continue
            widget_ptr = owner
            kind: WidgetKind | None = None
            wname = f"z_{idx}"
            if vt == vt_btn:
                kind = WidgetKind.BUTTON
                wname = f"btn_{idx}"
            elif vt == vt_txt:
                kind = WidgetKind.TEXT
                wname = f"txt_{idx}"
            elif vt == vt_chk_sub:
                widget_ptr = owner - chk_off
                kind = WidgetKind.CHECKBOX
                wname = f"chk_{idx}"
            elif vt == vt_edit:
                kind = WidgetKind.EDITBOX
                wname = f"edit_{idx}"
            if kind is None or widget_ptr in exclude_addrs or widget_ptr in seen:
                continue
            seen.add(owner)
            seen.add(widget_ptr)
            node = self._read_widget_entry(
                widget_ptr=widget_ptr,
                widget_name=wname,
                kind=kind,
                gui_ptr=gui_ptr,
                module_base=module_base,
                viewport=viewport,
                ancestor_visible=True,
                focused_addr=focused_addr,
                zmap=zmap,
                container_path=f"{window_name}/zorder",
            )
            if node is not None and node.visible:
                out.append(node)
        return out

    def _collect_outliner_tab_buttons(
        self,
        ordered_z_owners: list[int],
        tab_names: list[str],
        gui_ptr: int,
        module_base: int,
        viewport: ViewportInfo | None,
        focused_addr: int,
        zmap: dict[int, int],
    ) -> list[RawWidgetNode]:
        """Collect visible deduplicated button_overlay tab buttons from Z-order."""
        ol_cfg = self._schema.get("outliner", {})
        target_type = str(ol_cfg.get("tab_button_type_name", "button_overlay"))
        vt_btn = module_base + parse_int(self._schema["vtables_rva"]["CButton"])
        go_type_off = parse_int(self._schema["cgui_object"]["type_ptr"])
        type_name_off = parse_int(self._schema["widgets"].get("button_type_name_std_string", "0x48"))
        go_vis_off = parse_int(self._schema["cgui_object"]["visible"])

        seen: set[int] = set()
        candidates: list[RawWidgetNode] = []
        for owner in ordered_z_owners:
            if not is_valid_user_ptr(owner) or owner in seen:
                continue
            if read_u64(self._reader, owner) != vt_btn:
                continue
            if (read_u8(self._reader, owner + go_vis_off) or 0) == 0:
                continue
            type_ptr = read_u64(self._reader, owner + go_type_off)
            if type_ptr is None or not is_valid_user_ptr(type_ptr):
                continue
            tname = read_std_string(self._reader, type_ptr + type_name_off, max_len=64)
            if tname != target_type:
                continue
            seen.add(owner)
            node = self._read_widget_entry(
                widget_ptr=owner,
                widget_name="tab_btn",
                kind=WidgetKind.BUTTON,
                gui_ptr=gui_ptr,
                module_base=module_base,
                viewport=viewport,
                ancestor_visible=True,
                focused_addr=focused_addr,
                zmap=zmap,
                container_path="outliner/tabs",
            )
            if node is not None and node.visible:
                candidates.append(node)

        candidates.sort(
            key=lambda n: (n.rect.client_center.x if (n.rect and n.rect.client_center) else 9999)
        )
        out: list[RawWidgetNode] = []
        for idx, node in enumerate(candidates):
            label = tab_names[idx] if idx < len(tab_names) and tab_names[idx] else f"Scheda {idx + 1}"
            out.append(
                RawWidgetNode(
                    address=node.address,
                    name=f"tab_btn_{idx}",
                    kind=node.kind,
                    text=label,
                    visible=node.visible,
                    enabled=node.enabled,
                    transparent=node.transparent,
                    checked=node.checked,
                    focused=node.focused,
                    covered=False,
                    z_index=node.z_index,
                    rect=node.rect,
                    container_path=f"outliner/tabs/tab_btn_{idx}",
                )
            )
        return out

    def _read_outliner_tab_label(self, tab_cw: int) -> str:
        """Read tab_name instantTextBox directly from an outliner_tab_window without traversing its list."""
        tcol = self._schema["ccontainer_window"]["collections"].get("instantTextBoxType")
        if not isinstance(tcol, dict):
            return ""
        ptrs = read_carray_ptrs(self._reader, tab_cw + parse_int(tcol["objects"]), self._schema, max_count=16)
        names = read_carray_cstrings(self._reader, tab_cw + parse_int(tcol["names"]), self._schema, max_count=16)
        if not ptrs or not names:
            return ""
        for nm, ptr in zip(names, ptrs):
            if nm.lower() == "tab_name" and is_valid_user_ptr(ptr):
                txt = self._read_instant_text_box_string(ptr)
                if txt:
                    return txt.strip()
        return ""

    def _read_outliner_window(
        self,
        ingame_ptr: int,
        gui_ptr: int,
        module_base: int,
        viewport: ViewportInfo | None,
        focused_addr: int,
        zmap: dict[int, int],
        ordered_z_owners: list[int],
        raw_nodes: list[dict[str, Any]] | None,
    ) -> WindowSnapshot | None:
        """Build a unified WindowSnapshot for COutliner (controller, tab buttons, and active tab)."""
        ingame_cfg = self._schema.get("ingame", {})
        ol_cfg = self._schema.get("outliner", {})
        ol_off_str = ingame_cfg.get("outliner_view_offset") if isinstance(ingame_cfg, dict) else None
        if not ol_off_str or not isinstance(ol_cfg, dict):
            return None
        ol_ptr = read_u64(self._reader, ingame_ptr + parse_int(ol_off_str))
        if ol_ptr is None or not is_valid_user_ptr(ol_ptr):
            return None

        cw_sub = parse_int(self._schema["ccontainer_window"]["gui_object_offset"])
        ctrl_off = parse_int(ol_cfg.get("controller_window_offset", "0x78"))
        tabs_win_off = parse_int(ol_cfg.get("tabs_window_offset", "0x498"))
        tab_arr_off = parse_int(ol_cfg.get("tab_views_array_offset", "0x4C8"))
        tab_cw_off = parse_int(ol_cfg.get("tab_view_container_offset", "0x78"))

        widgets: list[RawWidgetNode] = []
        ctrl_cw = read_u64(self._reader, ol_ptr + ctrl_off)
        if ctrl_cw is not None and self._is_valid_container(ctrl_cw, gui_ptr, module_base):
            self._traverse_container(
                win_ptr=ctrl_cw, container_path="outliner/controller", gui_ptr=gui_ptr,
                module_base=module_base, viewport=viewport, ancestor_visible=True,
                focused_addr=focused_addr, zmap=zmap, visited=set(), depth=0,
                out_widgets=widgets, raw_nodes=raw_nodes,
            )

        tabs_cw = read_u64(self._reader, ol_ptr + tabs_win_off)
        tabs_visible = False
        if tabs_cw is not None and self._is_valid_container(tabs_cw, gui_ptr, module_base):
            tflags = self._read_gui_object_flags(tabs_cw + cw_sub, gui_ptr, module_base)
            tabs_visible = bool(tflags and tflags[1])

        tab_names: list[str] = []
        tab_views = read_carray_ptrs(self._reader, ol_ptr + tab_arr_off, self._schema, max_count=16) or []
        active_tab_cws: list[tuple[int, int]] = []
        for idx, sub_ptr in enumerate(tab_views):
            if not is_valid_user_ptr(sub_ptr):
                tab_names.append("")
                continue
            tab_cw = read_u64(self._reader, sub_ptr + tab_cw_off)
            if tab_cw is None or not self._is_valid_container(tab_cw, gui_ptr, module_base):
                tab_names.append("")
                continue
            tab_names.append(self._read_outliner_tab_label(tab_cw))
            if tabs_visible:
                fl = self._read_gui_object_flags(tab_cw + cw_sub, gui_ptr, module_base)
                if fl and fl[1]:
                    active_tab_cws.append((idx, tab_cw))

        if tabs_visible:
            tab_btns = self._collect_outliner_tab_buttons(
                ordered_z_owners=ordered_z_owners,
                tab_names=tab_names,
                gui_ptr=gui_ptr,
                module_base=module_base,
                viewport=viewport,
                focused_addr=focused_addr,
                zmap=zmap,
            )
            widgets.extend(tab_btns)
            for idx, tab_cw in active_tab_cws:
                self._traverse_container(
                    win_ptr=tab_cw, container_path=f"outliner/tab_{idx}", gui_ptr=gui_ptr,
                    module_base=module_base, viewport=viewport, ancestor_visible=True,
                    focused_addr=focused_addr, zmap=zmap, visited=set(), depth=0,
                    out_widgets=widgets, raw_nodes=raw_nodes,
                )

        if not tabs_visible and not widgets:
            return None
        eff_z = max([-1] + [w.z_index for w in widgets if w.visible and w.z_index >= 0])
        return WindowSnapshot(
            name="outliner",
            template_name="interface/outliner.gui",
            address=ol_ptr,
            source="outliner",
            visible=(tabs_visible or any(w.visible for w in widgets)),
            enabled=True,
            active=False,
            z_index=eff_z,
            widgets=tuple(widgets),
        )

    def _read_technology_view_window(
        self,
        ingame_ptr: int,
        gui_ptr: int,
        module_base: int,
        viewport: ViewportInfo | None,
        focused_addr: int,
        zmap: dict[int, int],
        ordered_z_owners: list[int],
        raw_nodes: list[dict[str, Any]] | None,
    ) -> WindowSnapshot | None:
        """Read CTechnologyView including its 3 CGridBox area windows and select/researched dialogs."""
        ingame_cfg = self._schema.get("ingame", {})
        tech_cfg = self._schema.get("technology", {})
        tv_off_str = ingame_cfg.get("technology_view_offset") if isinstance(ingame_cfg, dict) else None
        if not tv_off_str or not isinstance(tech_cfg, dict):
            return None
        tv_ptr = read_u64(self._reader, ingame_ptr + parse_int(tv_off_str))
        if tv_ptr is None or not is_valid_user_ptr(tv_ptr):
            return None
        vw_off = parse_int(ingame_cfg.get("view_container_window", "0x78"))
        tv_cw = read_u64(self._reader, tv_ptr + vw_off)
        if tv_cw is None or not self._is_valid_container(tv_cw, gui_ptr, module_base):
            return None
        cw_sub = parse_int(self._schema["ccontainer_window"]["gui_object_offset"])
        flags = self._read_gui_object_flags(tv_cw + cw_sub, gui_ptr, module_base)
        if not (flags and flags[1]):
            return None

        widgets: list[RawWidgetNode] = []
        visited: set[int] = set()
        self._traverse_container(
            win_ptr=tv_cw, container_path="technology_view", gui_ptr=gui_ptr,
            module_base=module_base, viewport=viewport, ancestor_visible=True,
            focused_addr=focused_addr, zmap=zmap, visited=visited, depth=0,
            out_widgets=widgets, raw_nodes=raw_nodes,
        )

        # Only scan Z-order area_name containers as fallback when visible grid areas were not traversed.
        has_grid_areas = any(
            w.visible and w.name.lower() == "area_name" and "/areas_window/grid/row_" in w.container_path.lower()
            for w in widgets
        )
        if not has_grid_areas:
            vt_txt = module_base + parse_int(self._schema["vtables_rva"]["CInstantTextBox"])
            go_type_off = parse_int(self._schema["cgui_object"]["type_ptr"])
            type_name_off = parse_int(self._schema["widgets"].get("button_type_name_std_string", "0x48"))
            area_type = str(tech_cfg.get("area_name_type_name", "area_name"))
            sub_off = parse_int(tech_cfg.get("area_owner_sub_offset", "0x28"))
            cw_delta = int(tech_cfg.get("area_sub_container_offset", "-0x50"), 0)

            area_cws: list[tuple[float, int]] = []
            seen_areas: set[int] = set()
            for owner in ordered_z_owners:
                if not is_valid_user_ptr(owner):
                    continue
                if read_u64(self._reader, owner) != vt_txt:
                    continue
                tp = read_u64(self._reader, owner + go_type_off)
                if tp is None or not is_valid_user_ptr(tp):
                    continue
                if read_std_string(self._reader, tp + type_name_off, max_len=64) != area_type:
                    continue
                sub_ptr = read_u64(self._reader, owner + sub_off)
                if sub_ptr is None or not is_valid_user_ptr(sub_ptr):
                    continue
                area_cw = read_u64(self._reader, sub_ptr + cw_delta)
                if area_cw is None or area_cw in seen_areas or not self._is_valid_container(area_cw, gui_ptr, module_base):
                    continue
                aflags = self._read_gui_object_flags(area_cw + cw_sub, gui_ptr, module_base)
                if not (aflags and aflags[1]):
                    continue
                seen_areas.add(area_cw)
                nd = self._read_widget_entry(
                    widget_ptr=owner, widget_name="area_name", kind=WidgetKind.TEXT,
                    gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                    ancestor_visible=True, focused_addr=focused_addr, zmap=zmap,
                    container_path="technology_view",
                )
                sort_y = float(nd.rect.y) if (nd is not None and nd.rect is not None) else 0.0
                area_cws.append((sort_y, area_cw))

            area_cws.sort(key=lambda item: item[0])
            for idx, (_sy, area_cw) in enumerate(area_cws):
                self._traverse_container(
                    win_ptr=area_cw, container_path=f"technology_view/area_{idx}", gui_ptr=gui_ptr,
                    module_base=module_base, viewport=viewport, ancestor_visible=True,
                    focused_addr=focused_addr, zmap=zmap, visited=visited, depth=0,
                    out_widgets=widgets, raw_nodes=raw_nodes,
                )

        # Ensure select_window / researched_window are also read even if nested separately.
        for key, path_name in (("select_window_offset", "select_window"), ("researched_window_offset", "researched_window")):
            off_s = tech_cfg.get(key)
            if not off_s:
                continue
            sub_cw = read_u64(self._reader, tv_ptr + parse_int(off_s))
            if sub_cw is not None and sub_cw not in visited and self._is_valid_container(sub_cw, gui_ptr, module_base):
                sflags = self._read_gui_object_flags(sub_cw + cw_sub, gui_ptr, module_base)
                if sflags and sflags[1]:
                    self._traverse_container(
                        win_ptr=sub_cw, container_path=f"technology_view/{path_name}", gui_ptr=gui_ptr,
                        module_base=module_base, viewport=viewport, ancestor_visible=True,
                        focused_addr=focused_addr, zmap=zmap, visited=visited, depth=0,
                        out_widgets=widgets, raw_nodes=raw_nodes,
                    )

        eff_z = max([-1] + [w.z_index for w in widgets if w.visible and w.z_index >= 0])
        return WindowSnapshot(
            name="technology_view",
            template_name="interface/technology_view.gui",
            address=tv_cw,
            source="technology_view",
            visible=True,
            enabled=True,
            active=False,
            z_index=eff_z,
            widgets=tuple(widgets),
        )

    def _read_event_window(
        self,
        gui_ptr: int,
        module_base: int,
        viewport: ViewportInfo | None,
        focused_addr: int,
        zmap: dict[int, int],
        ordered_z_owners: list[int],
        raw_nodes: list[dict[str, Any]] | None,
        owner_vtables: dict[int, int] | None = None,
        pid: int = 0,
        exclude_addrs: set[int] | None = None,
    ) -> WindowSnapshot | None:
        """Detect visible EventWindow popups from CGui roots, Z-order, or validated cached pointers."""
        ev_cfg = self._schema.get("events", {})
        if not isinstance(ev_cfg, dict):
            return None
        markers = tuple(str(m).lower() for m in ev_cfg.get("template_markers", ("eventwindow", "event_window")))
        opt_btn_name = str(ev_cfg.get("option_button_type_name", "event_option_button")).lower()
        alt_opt_name = str(ev_cfg.get("alt_option_button_type_name", "option_button")).lower()
        alt_opt_names = frozenset({alt_opt_name, "hire_leader_button", "dismiss_leader_button"})
        alt_anchor_names = frozenset(
            str(n).lower()
            for n in ev_cfg.get(
                "alt_event_anchor_names",
                (
                    "alien_message",
                    "alien_message_background",
                    "confirm_button",
                    "hire_leader_button",
                    "dismiss_leader_button",
                    "speech_replay_button",
                    "tts_button",
                ),
            )
        )
        # Only event-specific accessory buttons in free Z-order scan (never generic close/cancel from other windows).
        acc_btn_names = (
            "focus_button",
            "tts_button",
            "speech_replay_button",
            "message_settings_button",
            "event_chain_goto_button",
            "situation_goto_button",
        )
        alt_acc_btn_names = acc_btn_names + ("confirm_button", "close")
        txt_names = ("title", "description", "event_chain", "situation_title", "alien_message")
        alt_txt_names = txt_names + ("heading", "empire_name", "leader_name")
        cw_sub = parse_int(self._schema["ccontainer_window"]["gui_object_offset"])
        vts = self._schema["vtables_rva"]
        vt_btn = module_base + parse_int(vts["CButton"])
        vt_txt = module_base + parse_int(vts["CInstantTextBox"])
        go_type_off = parse_int(self._schema["cgui_object"]["type_ptr"])
        type_name_off = parse_int(self._schema["widgets"].get("button_type_name_std_string", "0x48"))
        go_vis_off = parse_int(self._schema["cgui_object"]["visible"])
        excluded = exclude_addrs or set()

        def _cache_and_return(ev_snap: WindowSnapshot, track_addrs: tuple[int, ...] | None = None) -> WindowSnapshot:
            btn_addrs = track_addrs if track_addrs is not None else tuple(
                w.address for w in ev_snap.widgets if w.kind == WidgetKind.BUTTON and w.visible
            )
            if pid > 0 and btn_addrs:
                self._last_event_cache = (pid, btn_addrs, ev_snap)
            return ev_snap

        def _validate_cached_event() -> WindowSnapshot | None:
            cache = self._last_event_cache
            if cache is None:
                return None
            c_pid, c_btn_addrs, c_snap = cache
            if pid <= 0 or c_pid != pid or not c_btn_addrs:
                self._last_event_cache = None
                return None
            for addr in c_btn_addrs:
                if not is_valid_user_ptr(addr):
                    continue
                if read_u64(self._reader, addr) != vt_btn:
                    continue
                if (read_u8(self._reader, addr + go_vis_off) or 0) != 0:
                    return c_snap
            self._last_event_cache = None
            return None

        # 1. Primary path: check CGui root_objects_array for event window containers.
        roots = read_carray_ptrs(
            self._reader, gui_ptr + parse_int(self._schema["cgui"]["root_objects_array"]),
            self._schema, max_count=256,
        ) or []
        for root_ptr in roots:
            cand = root_ptr if self._is_valid_container(root_ptr, gui_ptr, module_base) else (
                root_ptr - cw_sub if self._is_valid_container(root_ptr - cw_sub, gui_ptr, module_base) else 0
            )
            if not cand:
                continue
            tpl = self._read_container_template_name(cand).lower()
            if not any(m in tpl for m in markers):
                continue
            snap = self._build_window_snapshot(
                win_ptr=cand, fallback_name="event_window", source="event_window",
                gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                focused_addr=focused_addr, zmap=zmap, raw_nodes=raw_nodes,
            )
            if snap is not None and snap.visible:
                return _cache_and_return(snap)

        # 2. Fallback path: detect live visible event option buttons in Z-order.
        if not ordered_z_owners:
            return _validate_cached_event()

        opt_buttons: list[RawWidgetNode] = []
        opt_addrs: set[int] = set()
        first_opt_idx = -1
        last_opt_idx = -1
        for idx, owner in enumerate(ordered_z_owners):
            if not is_valid_user_ptr(owner):
                continue
            vt = owner_vtables.get(owner) if owner_vtables is not None else read_u64(self._reader, owner)
            if vt != vt_btn:
                continue
            if (read_u8(self._reader, owner + go_vis_off) or 0) == 0:
                continue
            tp = read_u64(self._reader, owner + go_type_off)
            if tp is None or not is_valid_user_ptr(tp):
                continue
            tname_low = (read_std_string(self._reader, tp + type_name_off, max_len=64) or "").lower()
            if tname_low != opt_btn_name or owner in excluded:
                continue
            nd = self._read_widget_entry(
                widget_ptr=owner, widget_name=f"event_option_button_{len(opt_buttons)}",
                kind=WidgetKind.BUTTON, gui_ptr=gui_ptr, module_base=module_base,
                viewport=viewport, ancestor_visible=True, focused_addr=focused_addr,
                zmap=zmap, container_path="event_window/options",
            )
            if nd is not None and nd.visible:
                if first_opt_idx < 0:
                    first_opt_idx = idx
                last_opt_idx = idx
                opt_buttons.append(nd)
                opt_addrs.add(owner)
        used_alt_fallback = False
        if not opt_buttons:
            # Secondary anchored Z-order fallback for diplomacy/enclave/crisis/leader event variants (option_button).
            cand_buttons: list[tuple[int, int, str]] = []
            for idx, owner in enumerate(ordered_z_owners):
                if owner in excluded or not is_valid_user_ptr(owner):
                    continue
                vt = owner_vtables.get(owner) if owner_vtables is not None else read_u64(self._reader, owner)
                if vt != vt_btn:
                    continue
                if (read_u8(self._reader, owner + go_vis_off) or 0) == 0:
                    continue
                tp = read_u64(self._reader, owner + go_type_off)
                if tp is None or not is_valid_user_ptr(tp):
                    continue
                tname_low = (read_std_string(self._reader, tp + type_name_off, max_len=64) or "").lower()
                if tname_low in alt_opt_names:
                    cand_buttons.append((idx, owner, tname_low))
            if not cand_buttons:
                return _validate_cached_event()
            c_first = cand_buttons[0][0]
            c_last = cand_buttons[-1][0]
            c_start = max(0, c_first - 25)
            c_end = min(len(ordered_z_owners), c_last + 12)
            has_anchor = False
            for idx in range(c_start, c_end):
                owner = ordered_z_owners[idx]
                if owner in excluded or not is_valid_user_ptr(owner):
                    continue
                vt = owner_vtables.get(owner) if owner_vtables is not None else read_u64(self._reader, owner)
                if vt not in (vt_btn, vt_txt):
                    continue
                if (read_u8(self._reader, owner + go_vis_off) or 0) == 0:
                    continue
                tp = read_u64(self._reader, owner + go_type_off)
                if tp is None or not is_valid_user_ptr(tp):
                    continue
                tname_low = (read_std_string(self._reader, tp + type_name_off, max_len=64) or "").lower()
                if tname_low in alt_anchor_names:
                    has_anchor = True
                    break
            if not has_anchor:
                return _validate_cached_event()
            for _idx, owner, tname_low in cand_buttons:
                nd = self._read_widget_entry(
                    widget_ptr=owner, widget_name=tname_low,
                    kind=WidgetKind.BUTTON, gui_ptr=gui_ptr, module_base=module_base,
                    viewport=viewport, ancestor_visible=True, focused_addr=focused_addr,
                    zmap=zmap, container_path="event_window/options",
                )
                if nd is not None and nd.visible:
                    if first_opt_idx < 0:
                        first_opt_idx = _idx
                    last_opt_idx = _idx
                    opt_buttons.append(nd)
                    opt_addrs.add(owner)
            if not opt_buttons:
                return _validate_cached_event()
            used_alt_fallback = True

        # Collect nearby Title/description texts and accessory buttons in Z-order.
        event_widgets: list[RawWidgetNode] = []
        accessory_buttons: list[RawWidgetNode] = []
        scan_txt_names = alt_txt_names if used_alt_fallback else txt_names
        scan_acc_names = alt_acc_btn_names if used_alt_fallback else acc_btn_names
        start_scan = max(0, first_opt_idx - 25)
        end_scan = min(len(ordered_z_owners), last_opt_idx + 12)
        for idx in range(start_scan, end_scan):
            owner = ordered_z_owners[idx]
            if owner in opt_addrs or owner in excluded:
                continue
            vt = owner_vtables.get(owner) if owner_vtables is not None else read_u64(self._reader, owner)
            if vt == vt_txt:
                tp = read_u64(self._reader, owner + go_type_off)
                tname = read_std_string(self._reader, tp + type_name_off, max_len=64) if (tp and is_valid_user_ptr(tp)) else ""
                if tname.lower() in scan_txt_names:
                    tnd = self._read_widget_entry(
                        widget_ptr=owner, widget_name=tname, kind=WidgetKind.TEXT,
                        gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                        ancestor_visible=True, focused_addr=focused_addr, zmap=zmap,
                        container_path="event_window",
                    )
                    if tnd is not None and tnd.visible and tnd.text.strip():
                        event_widgets.append(tnd)
            elif vt == vt_btn:
                if (read_u8(self._reader, owner + go_vis_off) or 0) == 0:
                    continue
                tp = read_u64(self._reader, owner + go_type_off)
                tname_low = (read_std_string(self._reader, tp + type_name_off, max_len=64) or "").lower() if (tp and is_valid_user_ptr(tp)) else ""
                if tname_low in scan_acc_names:
                    bnd = self._read_widget_entry(
                        widget_ptr=owner, widget_name=tname_low, kind=WidgetKind.BUTTON,
                        gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                        ancestor_visible=True, focused_addr=focused_addr, zmap=zmap,
                        container_path="event_window",
                    )
                    if bnd is not None and bnd.visible:
                        accessory_buttons.append(bnd)
        event_widgets.extend(opt_buttons)
        event_widgets.extend(accessory_buttons)
        eff_z = max(w.z_index for w in event_widgets)
        return _cache_and_return(
            WindowSnapshot(
                name="event_window",
                template_name="interface/eventwindow.gui",
                address=opt_buttons[0].address,
                source="event_window",
                visible=True,
                enabled=True,
                active=False,
                z_index=eff_z,
                widgets=tuple(event_widgets),
            ),
            track_addrs=tuple(b.address for b in opt_buttons),
        )

    def _read_context_orders_window(
        self,
        ordered_z_owners: list[int],
        gui_ptr: int,
        module_base: int,
        viewport: ViewportInfo | None,
        focused_addr: int,
        zmap: dict[int, int],
        owner_vtables: dict[int, int] | None = None,
    ) -> WindowSnapshot | None:
        """Detect the live right-click 'Ordini'/'Orders' context menu at the tail of Z-order."""
        if not ordered_z_owners:
            return None
        vts = self._schema["vtables_rva"]
        vt_btn = module_base + parse_int(vts["CButton"])
        vt_txt = module_base + parse_int(vts["CInstantTextBox"])
        go_type_off = parse_int(self._schema["cgui_object"]["type_ptr"])
        type_name_off = parse_int(self._schema["widgets"].get("button_type_name_std_string", "0x48"))
        tail = ordered_z_owners[-24:]
        base_idx = len(ordered_z_owners) - len(tail)
        header_pos = -1
        header_label = ""
        for i in range(len(tail) - 1, -1, -1):
            owner = tail[i]
            vt = owner_vtables.get(owner) if owner_vtables is not None else read_u64(self._reader, owner)
            if vt != vt_txt:
                continue
            nd = self._read_widget_entry(
                widget_ptr=owner, widget_name="header", kind=WidgetKind.TEXT,
                gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                ancestor_visible=True, focused_addr=focused_addr, zmap=zmap,
                container_path="context_orders",
            )
            if nd is not None and nd.visible and nd.text.strip().lower() in ("ordini", "orders"):
                header_pos = i
                header_label = nd.text.strip()
                break
        if header_pos < 0:
            return None
        items: list[RawWidgetNode] = []
        pending_btn: RawWidgetNode | None = None
        for i in range(header_pos + 1, len(tail)):
            owner = tail[i]
            vt = owner_vtables.get(owner) if owner_vtables is not None else read_u64(self._reader, owner)
            if vt == vt_btn:
                tp = read_u64(self._reader, owner + go_type_off)
                tn = read_std_string(self._reader, tp + type_name_off, max_len=64) if (tp and is_valid_user_ptr(tp)) else ""
                if tn == "background":
                    btn_nd = self._read_widget_entry(
                        widget_ptr=owner, widget_name=f"order_btn_{len(items)}", kind=WidgetKind.BUTTON,
                        gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                        ancestor_visible=True, focused_addr=focused_addr, zmap=zmap,
                        container_path="context_orders",
                    )
                    if btn_nd is not None and btn_nd.visible:
                        pending_btn = btn_nd
            elif vt == vt_txt and pending_btn is not None:
                txt_nd = self._read_widget_entry(
                    widget_ptr=owner, widget_name="label", kind=WidgetKind.TEXT,
                    gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                    ancestor_visible=True, focused_addr=focused_addr, zmap=zmap,
                    container_path="context_orders",
                )
                if txt_nd is not None and txt_nd.visible and txt_nd.text.strip():
                    items.append(
                        RawWidgetNode(
                            address=pending_btn.address,
                            name=pending_btn.name,
                            kind=WidgetKind.BUTTON,
                            text=txt_nd.text.strip(),
                            visible=True,
                            enabled=pending_btn.enabled,
                            transparent=False,
                            checked=None,
                            focused=pending_btn.focused,
                            covered=False,
                            z_index=max(pending_btn.z_index, txt_nd.z_index),
                            rect=pending_btn.rect if (pending_btn.rect and pending_btn.rect.client_center) else txt_nd.rect,
                            container_path=f"context_orders/{pending_btn.name}",
                            paired_text_name=header_label,
                        )
                    )
                    pending_btn = None
        if not items:
            return None
        eff_z = max(w.z_index for w in items)
        return WindowSnapshot(
            name="context_orders",
            template_name="context_orders_zorder",
            address=tail[header_pos],
            source="context_orders",
            visible=True,
            enabled=True,
            active=False,
            z_index=eff_z + base_idx,
            widgets=tuple(items),
        )

    @staticmethod
    def _row_clip_state(
        row_y: float | None,
        list_top: float,
        list_bottom: float,
        scroll_pt: ScreenPoint | None,
    ) -> tuple[bool, int, ScreenPoint | None]:
        if row_y is None:
            return False, 0, None
        if row_y > list_bottom:
            return True, 1, scroll_pt
        if row_y < list_top:
            return True, -1, scroll_pt
        return False, 0, None

    def _read_outliner_options_window(
        self,
        ordered_z_owners: list[int],
        gui_ptr: int,
        module_base: int,
        viewport: ViewportInfo | None,
        focused_addr: int,
        zmap: dict[int, int],
        owner_vtables: dict[int, int] | None = None,
        raw_nodes: list[dict[str, Any]] | None = None,
    ) -> WindowSnapshot | None:
        """Detect live Outliner Options popup via root_objects_array or full Z-order scan."""
        cw_sub = parse_int(self._schema["ccontainer_window"]["gui_object_offset"])

        def _is_ol_opt_header(text: str) -> bool:
            tl = (text or "").strip().lower()
            return "opzioni menu rapido" in tl or "outliner options" in tl

        # 1. Primary path: scan CGui root_objects_array for an outliner.gui container with the options header.
        roots = read_carray_ptrs(
            self._reader, gui_ptr + parse_int(self._schema["cgui"]["root_objects_array"]),
            self._schema, max_count=256,
        ) or []
        for rp in roots:
            cand = rp if self._is_valid_container(rp, gui_ptr, module_base) else (
                rp - cw_sub if self._is_valid_container(rp - cw_sub, gui_ptr, module_base) else 0
            )
            if not cand:
                continue
            tpl = self._read_container_template_name(cand).lower()
            if "outliner.gui" not in tpl and "outliner_options_window" not in tpl:
                continue
            # Probe without appending to raw_nodes to avoid polluting debug output when options popup is closed.
            snap = self._build_window_snapshot(
                win_ptr=cand, fallback_name="outliner_options", source="outliner_options",
                gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                focused_addr=focused_addr, zmap=zmap, raw_nodes=None,
            )
            if snap is not None and snap.visible and any(
                w.visible and w.kind == WidgetKind.TEXT and w.name.lower() == "header" and _is_ol_opt_header(w.text)
                for w in snap.widgets
            ):
                if raw_nodes is not None:
                    snap_dbg = self._build_window_snapshot(
                        win_ptr=cand, fallback_name="outliner_options", source="outliner_options",
                        gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                        focused_addr=focused_addr, zmap=zmap, raw_nodes=raw_nodes,
                    )
                    if snap_dbg is not None:
                        snap = snap_dbg
                return WindowSnapshot(
                    name="outliner_options",
                    template_name=snap.template_name,
                    address=snap.address,
                    source="outliner_options",
                    visible=True,
                    enabled=True,
                    active=False,
                    z_index=snap.z_index,
                    widgets=snap.widgets,
                )

        # 2. Fallback path: full Z-order scan bounded spatially in pure logical GUI space.
        if not ordered_z_owners:
            return None
        vts = self._schema["vtables_rva"]
        vt_btn = module_base + parse_int(vts["CButton"])
        vt_txt = module_base + parse_int(vts["CInstantTextBox"])
        vt_chk = module_base + parse_int(vts.get("CCheckBox_gui_object", "0x278D420"))
        go_type_off = parse_int(self._schema["cgui_object"]["type_ptr"])
        go_vis_off = parse_int(self._schema["cgui_object"]["visible"])
        type_name_off = parse_int(self._schema["widgets"].get("button_type_name_std_string", "0x48"))
        chk_off = parse_int(self._schema["widgets"]["checkbox"]["gui_object_offset"])

        header_pos = -1
        header_nd: RawWidgetNode | None = None
        for i in range(len(ordered_z_owners) - 1, -1, -1):
            owner = ordered_z_owners[i]
            if not is_valid_user_ptr(owner):
                continue
            vt = owner_vtables.get(owner) if owner_vtables is not None else read_u64(self._reader, owner)
            if vt != vt_txt:
                continue
            if (read_u8(self._reader, owner + go_vis_off) or 0) == 0:
                continue
            tp = read_u64(self._reader, owner + go_type_off)
            if tp is None or not is_valid_user_ptr(tp):
                continue
            if read_std_string(self._reader, tp + type_name_off, max_len=32) != "header":
                continue
            nd = self._read_widget_entry(
                widget_ptr=owner, widget_name="header", kind=WidgetKind.TEXT,
                gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                ancestor_visible=True, focused_addr=focused_addr, zmap=zmap,
                container_path="outliner_options",
            )
            if nd is not None and nd.visible and _is_ol_opt_header(nd.text):
                header_pos = i
                header_nd = nd
                break
        if header_pos < 0 or header_nd is None:
            return None

        # Compare strictly in logical GUI coordinates (outliner_options_window size is 300x625 logical).
        hr = header_nd.rect
        hx_min = (hr.x - 40.0) if hr is not None else -1e9
        hx_max = (hr.x + 340.0) if hr is not None else 1e9
        hy_min = (hr.y - 20.0) if hr is not None else -1e9
        hy_max = (hr.y + 660.0) if hr is not None else 1e9

        def _in_popup(node: RawWidgetNode | None) -> bool:
            if node is None or not node.visible:
                return False
            if hr is None or node.rect is None:
                return True
            gx, gy = node.rect.gui_center()
            return hx_min <= gx <= hx_max and hy_min <= gy <= hy_max

        raw_row_nodes: list[RawWidgetNode] = []
        items: list[RawWidgetNode] = [header_nd]
        for i in range(header_pos + 1, len(ordered_z_owners)):
            owner = ordered_z_owners[i]
            if not is_valid_user_ptr(owner):
                continue
            vt = owner_vtables.get(owner) if owner_vtables is not None else read_u64(self._reader, owner)
            if vt not in (vt_btn, vt_txt, vt_chk):
                continue
            if (read_u8(self._reader, owner + go_vis_off) or 0) == 0:
                continue
            tp = read_u64(self._reader, owner + go_type_off)
            if tp is None or not is_valid_user_ptr(tp):
                continue
            tn = read_std_string(self._reader, tp + type_name_off, max_len=64) or ""
            tn_low = tn.lower()
            if tn_low in ("button_topbar_government", "topbar_shield_decoration", "tabbed_outliner_toggle"):
                break
            nd: RawWidgetNode | None = None
            is_row_item = False
            if vt == vt_btn and tn_low in ("close", "close_button"):
                nd = self._read_widget_entry(
                    widget_ptr=owner, widget_name="close", kind=WidgetKind.BUTTON,
                    gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                    ancestor_visible=True, focused_addr=focused_addr, zmap=zmap,
                    container_path="outliner_options",
                )
            elif vt == vt_txt and tn_low == "title":
                nd = self._read_widget_entry(
                    widget_ptr=owner, widget_name="title", kind=WidgetKind.TEXT,
                    gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                    ancestor_visible=True, focused_addr=focused_addr, zmap=zmap,
                    container_path="outliner_options",
                )
                if nd is not None and not nd.text.strip():
                    nd = None
                is_row_item = nd is not None
            elif vt == vt_chk and tn_low == "disable":
                nd = self._read_widget_entry(
                    widget_ptr=owner - chk_off, widget_name="disable", kind=WidgetKind.CHECKBOX,
                    gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                    ancestor_visible=True, focused_addr=focused_addr, zmap=zmap,
                    container_path="outliner_options",
                )
                is_row_item = True
            elif vt == vt_btn and tn_low in ("up", "down"):
                nd = self._read_widget_entry(
                    widget_ptr=owner, widget_name=tn_low, kind=WidgetKind.BUTTON,
                    gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                    ancestor_visible=True, focused_addr=focused_addr, zmap=zmap,
                    container_path="outliner_options",
                )
                is_row_item = True
            elif vt == vt_txt and tn_low in ("planet_display_mode_spinner_title", "planet_display_mode_spinner_value"):
                nd = self._read_widget_entry(
                    widget_ptr=owner, widget_name=tn_low, kind=WidgetKind.TEXT,
                    gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                    ancestor_visible=True, focused_addr=focused_addr, zmap=zmap,
                    container_path="outliner_options/planet_mode_container",
                )
            elif vt == vt_btn and tn_low in ("spinner_upbutton", "spinner_downbutton"):
                nd = self._read_widget_entry(
                    widget_ptr=owner, widget_name=tn_low, kind=WidgetKind.BUTTON,
                    gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                    ancestor_visible=True, focused_addr=focused_addr, zmap=zmap,
                    container_path="outliner_options/planet_mode_container",
                )
            elif vt == vt_chk and tn_low in ("notification_checkbox", "custom_tab_checkbox"):
                sub_c = "notification_toggle_container" if tn_low == "notification_checkbox" else "custom_tab_toggle_container"
                nd = self._read_widget_entry(
                    widget_ptr=owner - chk_off, widget_name=tn_low, kind=WidgetKind.CHECKBOX,
                    gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                    ancestor_visible=True, focused_addr=focused_addr, zmap=zmap,
                    container_path=f"outliner_options/{sub_c}",
                )
            elif vt == vt_txt and tn_low in ("notification_checkbox_text", "custom_tab_checkbox_text"):
                sub_c = "notification_toggle_container" if tn_low == "notification_checkbox_text" else "custom_tab_toggle_container"
                nd = self._read_widget_entry(
                    widget_ptr=owner, widget_name=tn_low, kind=WidgetKind.TEXT,
                    gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                    ancestor_visible=True, focused_addr=focused_addr, zmap=zmap,
                    container_path=f"outliner_options/{sub_c}",
                )
            if _in_popup(nd) and nd is not None:
                if is_row_item:
                    raw_row_nodes.append(nd)
                else:
                    items.append(nd)

        # Group row controls by logical Y proximity (0-based row_N) so Z-order permutation never swaps rows.
        row_buckets: list[tuple[float, list[RawWidgetNode]]] = []
        raw_row_nodes.sort(key=lambda w: (w.rect is None, w.rect.gui_center()[1] if w.rect is not None else 0.0))
        for rn in raw_row_nodes:
            gy = rn.rect.gui_center()[1] if rn.rect is not None else 0.0
            placed = False
            for idx_b, (ry, bucket) in enumerate(row_buckets):
                if rn.rect is not None and abs(gy - ry) <= 18.0:
                    bucket.append(rn)
                    row_buckets[idx_b] = ((ry * (len(bucket) - 1) + gy) / len(bucket), bucket)
                    placed = True
                    break
            if not placed:
                row_buckets.append((gy, [rn]))

        # Logical bounds of the scrollable category list inside outliner_options_window (outliner.gui:1525-1556).
        list_top = (hr.y + 55.0) if hr is not None else -1e9
        sp_title_nd = next(
            (w for w in items if w.name.lower() == "planet_display_mode_spinner_title" and w.rect is not None),
            None,
        ) or next(
            (w for w in items if w.name.lower() == "planet_display_mode_spinner_value" and w.rect is not None),
            None,
        )
        list_bottom = (hr.y + 445.0) if hr is not None else 1e9
        if sp_title_nd is not None and sp_title_nd.rect is not None:
            list_bottom = min(list_bottom, sp_title_nd.rect.y - 6.0)
        list_scroll_pt = (
            viewport.project_gui_point(hr.x + 140.0, hr.y + 240.0)
            if (hr is not None and viewport is not None)
            else None
        )

        for ridx, (ry, bucket) in enumerate(row_buckets):
            rpath = f"outliner_options/row_{ridx}"
            has_rect = any(rn.rect is not None for rn in bucket)
            row_clipped, row_sdir, row_spt = self._row_clip_state(
                ry if has_rect else None, list_top, list_bottom, list_scroll_pt,
            )
            for rn in bucket:
                rn_clipped = rn.clipped or row_clipped
                rn_sdir = rn.scroll_direction if rn.clipped else row_sdir
                rn_spt = rn.scroll_container_point if rn.clipped else row_spt
                items.append(
                    RawWidgetNode(
                        address=rn.address,
                        name=rn.name,
                        kind=rn.kind,
                        text=rn.text,
                        visible=rn.visible,
                        enabled=rn.enabled,
                        transparent=rn.transparent,
                        checked=rn.checked,
                        focused=rn.focused,
                        covered=rn.covered,
                        z_index=rn.z_index,
                        rect=rn.rect,
                        container_path=f"{rpath}/{rn.name}" if rn.name else rpath,
                        paired_text_name=rn.paired_text_name,
                        sprite_name=rn.sprite_name,
                        clipped=rn_clipped,
                        scroll_container_point=rn_spt,
                        scroll_direction=rn_sdir,
                    )
                )

        if len(items) <= 1:
            return None
        eff_z = max([w.z_index for w in items if w.z_index >= 0] + [header_pos])
        return WindowSnapshot(
            name="outliner_options",
            template_name="outliner_options_zorder",
            address=ordered_z_owners[header_pos],
            source="outliner_options",
            visible=True,
            enabled=True,
            active=False,
            z_index=eff_z,
            widgets=tuple(items),
        )

    def _read_envoy_selection_zorder_window(
        self,
        ordered_z_owners: list[int],
        gui_ptr: int,
        module_base: int,
        viewport: ViewportInfo | None,
        focused_addr: int,
        zmap: dict[int, int],
        owner_vtables: dict[int, int] | None = None,
        raw_nodes: list[dict[str, Any]] | None = None,
    ) -> WindowSnapshot | None:
        """Detect live envoy_selection_view.gui spawned outside g_pIngameIdler+0xD20 via Z-order."""
        if not ordered_z_owners:
            return None
        vts = self._schema["vtables_rva"]
        vt_btn = module_base + parse_int(vts["CButton"])
        vt_txt = module_base + parse_int(vts["CInstantTextBox"])
        vt_chk = module_base + parse_int(vts.get("CCheckBox_gui_object", "0x278D420"))
        vt_edit = module_base + parse_int(vts.get("CEditBox", "0x278D140"))
        vt_slb_raw = vts.get("CSmoothListBox_gui_object", "0x278D748")
        vt_slb = module_base + parse_int(vt_slb_raw) if vt_slb_raw else 0
        target_vts = {vt_btn, vt_txt, vt_chk, vt_edit} | ({vt_slb} if vt_slb else set())
        go_type_off = parse_int(self._schema["cgui_object"]["type_ptr"])
        go_vis_off = parse_int(self._schema["cgui_object"]["visible"])
        type_cfg = self._schema.get("cgui_object_type", {})
        tt_cfg = self._schema.get("tooltip", {})
        name_off = parse_int(type_cfg.get("name_offset", self._schema["widgets"].get("button_type_name_std_string", "0x48")))
        file_off = parse_int(type_cfg.get("file_offset", tt_cfg.get("type_file_offset", "0x78")))
        chk_off = parse_int(self._schema["widgets"]["checkbox"]["gui_object_offset"])
        slb_off = parse_int(self._schema["widgets"]["smooth_listbox"]["gui_object_offset"])
        target_file = "interface/envoy_selection_view.gui"

        entries: list[tuple[int, int, str]] = []
        for owner in ordered_z_owners:
            if not is_valid_user_ptr(owner):
                continue
            vt = owner_vtables.get(owner) if owner_vtables is not None else read_u64(self._reader, owner)
            if vt not in target_vts:
                continue
            if (read_u8(self._reader, owner + go_vis_off) or 0) == 0:
                continue
            tp = read_u64(self._reader, owner + go_type_off)
            if tp is None or not is_valid_user_ptr(tp):
                continue
            tfile = (read_std_string(self._reader, tp + file_off, max_len=96) or "").strip().replace("\\", "/").lower()
            if tfile != target_file:
                continue
            tname = (read_std_string(self._reader, tp + name_off, max_len=64) or "").strip()
            entries.append((owner, vt, tname))

        if not entries:
            return None

        widgets: list[RawWidgetNode] = []
        row_addrs: set[int] = set()
        if vt_slb:
            for owner, vt, tname in entries:
                if vt == vt_slb and tname.lower() == "envoys_list":
                    slb_ptr = owner - slb_off
                    if is_valid_user_ptr(slb_ptr):
                        self._traverse_smooth_listbox_rows(
                            list_ptr=slb_ptr,
                            list_path="envoy_selection_view/envoys_list",
                            gui_ptr=gui_ptr,
                            module_base=module_base,
                            viewport=viewport,
                            ancestor_visible=True,
                            focused_addr=focused_addr,
                            zmap=zmap,
                            visited=set(),
                            depth=1,
                            out_widgets=widgets,
                            raw_nodes=raw_nodes,
                            list_cfg_key="smooth_listbox",
                        )
                        for rw in widgets:
                            row_addrs.add(rw.address)

        for owner, vt, tname in entries:
            if vt == vt_slb:
                continue
            kind: WidgetKind | None = None
            wptr = owner
            if vt == vt_btn:
                kind = WidgetKind.BUTTON
            elif vt == vt_txt:
                kind = WidgetKind.TEXT
            elif vt == vt_chk:
                kind = WidgetKind.CHECKBOX
                wptr = owner - chk_off
            elif vt == vt_edit:
                kind = WidgetKind.EDITBOX
            if kind is None or not is_valid_user_ptr(wptr) or wptr in row_addrs:
                continue
            nd = self._read_widget_entry(
                widget_ptr=wptr,
                widget_name=tname or kind.value,
                kind=kind,
                gui_ptr=gui_ptr,
                module_base=module_base,
                viewport=viewport,
                ancestor_visible=True,
                focused_addr=focused_addr,
                zmap=zmap,
                container_path=f"envoy_selection_view/{tname or kind.value}",
            )
            if nd is not None and nd.visible and nd.address not in row_addrs:
                widgets.append(nd)

        if not widgets:
            return None
        deduped: list[RawWidgetNode] = []
        seen_addrs: set[int] = set()
        for w in widgets:
            if w.address in seen_addrs:
                continue
            seen_addrs.add(w.address)
            deduped.append(w)
        max_z = max((w.z_index for w in deduped if w.z_index >= 0), default=0)
        return WindowSnapshot(
            name="envoy_selection_view",
            template_name=target_file,
            address=0x9F0200,
            source="envoy_selection_view",
            visible=True,
            enabled=True,
            active=False,
            z_index=max_z,
            widgets=tuple(deduped),
        )

    def _read_research_completed_zorder_window(
        self,
        ordered_z_owners: list[int],
        gui_ptr: int,
        module_base: int,
        viewport: ViewportInfo | None,
        focused_addr: int,
        zmap: dict[int, int],
        owner_vtables: dict[int, int] | None = None,
    ) -> WindowSnapshot | None:
        """Detect live 'Research Completed' popup spawned from interface/technology_view.gui via Z-order."""
        if not ordered_z_owners:
            return None
        vts = self._schema["vtables_rva"]
        vt_btn = module_base + parse_int(vts["CButton"])
        vt_txt = module_base + parse_int(vts["CInstantTextBox"])
        target_vts = (vt_btn, vt_txt)
        go_type_off = parse_int(self._schema["cgui_object"]["type_ptr"])
        go_vis_off = parse_int(self._schema["cgui_object"]["visible"])
        type_cfg = self._schema.get("cgui_object_type", {})
        tt_cfg = self._schema.get("tooltip", {})
        name_off = parse_int(type_cfg.get("name_offset", self._schema["widgets"].get("button_type_name_std_string", "0x48")))
        file_off = parse_int(type_cfg.get("file_offset", tt_cfg.get("type_file_offset", "0x78")))
        target_file = "interface/technology_view.gui"
        allowed_btns = {"new_research", "close_button", "close"}
        allowed_txts = {"header", "name", "cost", "desc", "researched_desc"}

        entries: list[tuple[int, int, str]] = []
        has_anchor = False
        for owner in ordered_z_owners:
            if not is_valid_user_ptr(owner):
                continue
            vt = owner_vtables.get(owner) if owner_vtables is not None else read_u64(self._reader, owner)
            if vt not in target_vts:
                continue
            if (read_u8(self._reader, owner + go_vis_off) or 0) == 0:
                continue
            tp = read_u64(self._reader, owner + go_type_off)
            if tp is None or not is_valid_user_ptr(tp):
                continue
            tfile = (read_std_string(self._reader, tp + file_off, max_len=96) or "").strip().replace("\\", "/").lower()
            if tfile != target_file:
                continue
            tname = (read_std_string(self._reader, tp + name_off, max_len=64) or "").strip()
            tlow = tname.lower()
            if (vt == vt_btn and tlow == "new_research") or (vt == vt_txt and tlow == "researched_desc"):
                has_anchor = True
            if (vt == vt_btn and tlow in allowed_btns) or (vt == vt_txt and tlow in allowed_txts):
                entries.append((owner, vt, tname))

        if not has_anchor or not entries:
            return None

        widgets: list[RawWidgetNode] = []
        seen_addrs: set[int] = set()
        for owner, vt, tname in entries:
            if owner in seen_addrs:
                continue
            kind = WidgetKind.BUTTON if vt == vt_btn else WidgetKind.TEXT
            nd = self._read_widget_entry(
                widget_ptr=owner,
                widget_name=tname or kind.value,
                kind=kind,
                gui_ptr=gui_ptr,
                module_base=module_base,
                viewport=viewport,
                ancestor_visible=True,
                focused_addr=focused_addr,
                zmap=zmap,
                container_path=f"research_completed_view/{tname or kind.value}",
            )
            if nd is not None and nd.visible and nd.address not in seen_addrs:
                seen_addrs.add(nd.address)
                widgets.append(nd)

        if not widgets:
            return None
        max_z = max((w.z_index for w in widgets if w.z_index >= 0), default=0)
        return WindowSnapshot(
            name="research_completed_view",
            template_name=target_file,
            address=0x9F0201,
            source="research_completed_view",
            visible=True,
            enabled=True,
            active=False,
            z_index=max_z,
            widgets=tuple(widgets),
        )

    def _read_popup_dialog_window(
        self,
        ordered_z_owners: list[int],
        gui_ptr: int,
        module_base: int,
        viewport: ViewportInfo | None,
        focused_addr: int,
        zmap: dict[int, int],
        owner_vtables: dict[int, int] | None = None,
    ) -> WindowSnapshot | None:
        """Detect live modal confirmation, text input, and 3-option popups in Z-order tail."""
        if not ordered_z_owners:
            return None
        vts = self._schema["vtables_rva"]
        vt_btn = module_base + parse_int(vts["CButton"])
        vt_txt = module_base + parse_int(vts["CInstantTextBox"])
        vt_edit = module_base + parse_int(vts.get("CEditBox", "0x278D140"))
        vt_chk = module_base + parse_int(vts.get("CCheckBox_gui_object", "0x278D420"))
        go_type_off = parse_int(self._schema["cgui_object"]["type_ptr"])
        go_vis_off = parse_int(self._schema["cgui_object"]["visible"])
        type_name_off = parse_int(self._schema["widgets"].get("button_type_name_std_string", "0x48"))
        primary_btns = {"AgreeButton", "DeclineButton", "AgreeAll", "OkButton", "CloseButton"}
        pair_a = {"YesButton", "NoButton"}
        pair_b = {"ConfirmButton", "CancelButton"}
        extra_btns = {"OpenButton", "focus_on", "RandomizeButton", "OptionA", "OptionB", "OptionC", "rating0", "rating1", "rating2", "rating3"}
        all_target_btns = primary_btns | pair_a | pair_b | extra_btns
        target_txts = {"title", "description", "text", "message", "header", "name"}

        tail_lengths = (40, 80) if len(ordered_z_owners) > 40 else (len(ordered_z_owners),)
        tail: list[int] = []
        base_idx = 0
        matched_btns: list[tuple[int, str]] = []
        for tlen in tail_lengths:
            tail = ordered_z_owners[-tlen:]
            base_idx = len(ordered_z_owners) - len(tail)
            matched_btns = []
            for i, owner in enumerate(tail):
                vt = owner_vtables.get(owner) if owner_vtables is not None else read_u64(self._reader, owner)
                if vt != vt_btn:
                    continue
                if not is_valid_user_ptr(owner):
                    continue
                if (read_u8(self._reader, owner + go_vis_off) or 0) == 0:
                    continue
                tp = read_u64(self._reader, owner + go_type_off)
                if tp is None or not is_valid_user_ptr(tp):
                    continue
                tn = read_std_string(self._reader, tp + type_name_off, max_len=64)
                if tn in all_target_btns:
                    matched_btns.append((i, tn))
            if not matched_btns:
                continue
            matched_names = {nm for _, nm in matched_btns}
            has_valid_popup = (
                bool(matched_names & primary_btns)
                or pair_a.issubset(matched_names)
                or pair_b.issubset(matched_names)
                or {"OptionA", "OptionB"}.issubset(matched_names)
            )
            if has_valid_popup:
                break
            matched_btns = []
        if not matched_btns:
            return None

        first_idx = matched_btns[0][0]
        last_idx = matched_btns[-1][0]
        lo = max(0, first_idx - 10)
        hi = min(len(tail), last_idx + 10)

        widgets: list[RawWidgetNode] = []
        for i in range(lo, hi):
            owner = tail[i]
            if not is_valid_user_ptr(owner):
                continue
            vt = owner_vtables.get(owner) if owner_vtables is not None else read_u64(self._reader, owner)
            if vt not in (vt_btn, vt_txt, vt_edit, vt_chk):
                continue
            if (read_u8(self._reader, owner + go_vis_off) or 0) == 0:
                continue
            tp = read_u64(self._reader, owner + go_type_off)
            if tp is None or not is_valid_user_ptr(tp):
                continue
            tn = read_std_string(self._reader, tp + type_name_off, max_len=64)
            if vt == vt_btn and tn in all_target_btns:
                nd = self._read_widget_entry(
                    widget_ptr=owner, widget_name=tn, kind=WidgetKind.BUTTON,
                    gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                    ancestor_visible=True, focused_addr=focused_addr, zmap=zmap,
                    container_path=f"popup_dialog/{tn}",
                )
                if nd is not None and nd.visible:
                    widgets.append(nd)
            elif vt == vt_edit:
                nd = self._read_widget_entry(
                    widget_ptr=owner, widget_name=tn or "edit", kind=WidgetKind.EDITBOX,
                    gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                    ancestor_visible=True, focused_addr=focused_addr, zmap=zmap,
                    container_path=f"popup_dialog/{tn or 'edit'}",
                )
                if nd is not None and nd.visible:
                    widgets.append(nd)
            elif vt == vt_chk:
                chk_off = parse_int(self._schema["widgets"]["checkbox"]["gui_object_offset"])
                nd = self._read_widget_entry(
                    widget_ptr=owner - chk_off, widget_name=tn or "chk", kind=WidgetKind.CHECKBOX,
                    gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                    ancestor_visible=True, focused_addr=focused_addr, zmap=zmap,
                    container_path=f"popup_dialog/{tn or 'chk'}",
                )
                if nd is not None and nd.visible:
                    widgets.append(nd)
            elif vt == vt_txt and (tn.lower() in target_txts or "title" in tn.lower() or "desc" in tn.lower()):
                nd = self._read_widget_entry(
                    widget_ptr=owner, widget_name=tn, kind=WidgetKind.TEXT,
                    gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                    ancestor_visible=True, focused_addr=focused_addr, zmap=zmap,
                    container_path=f"popup_dialog/{tn}",
                )
                if nd is not None and nd.visible and nd.text.strip():
                    widgets.append(nd)
        if not any(w.kind == WidgetKind.BUTTON for w in widgets):
            return None
        eff_z = max([w.z_index for w in widgets if w.z_index >= 0] + [base_idx + last_idx])
        return WindowSnapshot(
            name="popup_dialog",
            template_name="popup_dialog_zorder",
            address=tail[first_idx],
            source="popup_dialog",
            visible=True,
            enabled=True,
            active=False,
            z_index=eff_z,
            widgets=tuple(widgets),
        )

    def _collect_hud_alerts_and_messages(
        self,
        ordered_z_owners: list[int],
        gui_ptr: int,
        module_base: int,
        viewport: ViewportInfo | None,
        focused_addr: int,
        zmap: dict[int, int],
        owner_vtables: dict[int, int] | None = None,
    ) -> list[RawWidgetNode]:
        """Collect live visible alerticon_banner and message_icon_button nodes from Z-order."""
        vts = self._schema["vtables_rva"]
        vt_btn = module_base + parse_int(vts["CButton"])
        widgets_cfg = self._schema["widgets"]
        go_type_off = parse_int(self._schema["cgui_object"]["type_ptr"])
        type_name_off = parse_int(widgets_cfg.get("button_type_name_std_string", "0x48"))

        out: list[RawWidgetNode] = []
        alert_idx = 0
        msg_idx = 0
        for idx, owner in enumerate(ordered_z_owners):
            if not is_valid_user_ptr(owner):
                continue
            vt = owner_vtables.get(owner) if owner_vtables is not None else read_u64(self._reader, owner)
            if vt != vt_btn:
                continue
            if (read_u8(self._reader, owner + parse_int(self._schema["cgui_object"]["visible"])) or 0) == 0:
                continue
            type_ptr = read_u64(self._reader, owner + go_type_off)
            if type_ptr is None or not is_valid_user_ptr(type_ptr):
                continue
            tname = read_std_string(self._reader, type_ptr + type_name_off, max_len=64)
            if tname not in ("alerticon_banner", "message_icon_button"):
                continue
            node = self._read_widget_entry(
                widget_ptr=owner,
                widget_name=(f"alert_{alert_idx}" if tname == "alerticon_banner" else f"message_{owner:x}"),
                kind=WidgetKind.BUTTON,
                gui_ptr=gui_ptr,
                module_base=module_base,
                viewport=viewport,
                ancestor_visible=True,
                focused_addr=focused_addr,
                zmap=zmap,
                container_path=("maingui/alerts" if tname == "alerticon_banner" else "maingui/messages"),
            )
            if node is None or not node.visible:
                continue
            if tname == "alerticon_banner":
                alert_idx += 1
                label = ""
                if idx + 1 < len(ordered_z_owners):
                    icon_owner = ordered_z_owners[idx + 1]
                    if is_valid_user_ptr(icon_owner):
                        icon_tp = read_u64(self._reader, icon_owner + go_type_off)
                        if icon_tp is not None and is_valid_user_ptr(icon_tp):
                            icon_tn = read_std_string(self._reader, icon_tp + type_name_off, max_len=64)
                            if icon_tn == "alerticon":
                                gfx_node = read_u64(self._reader, icon_owner + 0x188)
                                if gfx_node is not None and is_valid_user_ptr(gfx_node):
                                    sp_ptr = read_u64(self._reader, gfx_node + parse_int(self._schema["cgraphics_object"]["sprite_type_ptr"]))
                                    if sp_ptr is not None and is_valid_user_ptr(sp_ptr):
                                        sp_name = read_std_string(self._reader, sp_ptr + 0x18, max_len=80) or ""
                                        if sp_name.upper().startswith("GFX_"):
                                            label = self._get_loc().resolve_alert(sp_name)
                if not label:
                    try:
                        from ..stellaris_core.i18n import tr as _tr
                    except ImportError:
                        from stellaris_core.i18n import tr as _tr
                    label = _tr(f"Avviso attivo {alert_idx}", f"Active alert {alert_idx}")
            else:
                msg_idx += 1
                label = read_hud_message_label(
                    self._reader,
                    owner,
                    ordered_z_owners,
                    idx,
                    self._schema,
                    self._get_loc(),
                    msg_idx,
                )
            out.append(
                RawWidgetNode(
                    address=node.address,
                    name=node.name,
                    kind=node.kind,
                    text=label,
                    visible=node.visible,
                    enabled=node.enabled,
                    transparent=node.transparent,
                    checked=node.checked,
                    focused=node.focused,
                    covered=False,
                    z_index=node.z_index,
                    rect=node.rect,
                    container_path=node.container_path,
                )
            )
        return out

    def _find_sidebar_buttons(
        self,
        ordered_z_owners: list[int],
        gui_ptr: int,
        module_base: int,
        viewport: ViewportInfo | None,
        focused_addr: int,
        zmap: dict[int, int],
        owner_vtables: dict[int, int] | None = None,
    ) -> list[RawWidgetNode]:
        """Locate hidden/slid-out left sidebar navigation buttons from Z-order in a single pass."""
        if not ordered_z_owners:
            return []
        specs: tuple[tuple[str, tuple[str, ...]], ...] = (
            ("situation_log_button", ("rapporto", "situation log")),
            ("government_button", ("governo", "government")),
            ("traditions_button", ("gestione società", "society management", "traditions")),
            ("leaders_button", ("leader", "leaders")),
            ("species_button", ("specie", "species")),
            ("empire_button", ("colonie e settori", "planets and sectors")),
            ("expansion_planner_button", ("planner espansione", "expansion planner")),
            ("fleet_manager_button", ("gestione navale", "fleet manager", "ship management")),
            ("contacts_button", ("contatti", "contacts")),
            ("discoveries_button", ("scoperte", "discoveries")),
            ("claims_button", ("rivendicazioni", "claims")),
            ("market_button", ("mercato", "market")),
        )
        label_map = {lbl: btn_name for btn_name, labels in specs for lbl in labels}
        vts = self._schema["vtables_rva"]
        vt_btn = module_base + parse_int(vts["CButton"])
        vt_txt = module_base + parse_int(vts["CInstantTextBox"])
        go_type_off = parse_int(self._schema["cgui_object"]["type_ptr"])
        type_name_off = parse_int(self._schema["widgets"].get("button_type_name_std_string", "0x48"))
        owner_off = parse_int(self._schema["widgets"].get("button_owner_obj", "0x28"))
        found: dict[str, RawWidgetNode] = {}
        for idx, owner in enumerate(ordered_z_owners):
            if len(found) == len(specs):
                break
            if not is_valid_user_ptr(owner):
                continue
            vt = owner_vtables.get(owner) if owner_vtables is not None else read_u64(self._reader, owner)
            if vt != vt_txt:
                continue
            tp = read_u64(self._reader, owner + go_type_off)
            if tp is None or not is_valid_user_ptr(tp):
                continue
            if read_std_string(self._reader, tp + type_name_off, max_len=64) != "text":
                continue
            txt = self._read_instant_text_box_string(owner).strip().lower()
            btn_name = label_map.get(txt)
            if btn_name is None or btn_name in found:
                continue
            par = read_u64(self._reader, owner + owner_off) or 0
            for j in range(max(0, idx - 3), min(len(ordered_z_owners), idx + 4)):
                cand = ordered_z_owners[j]
                if not is_valid_user_ptr(cand):
                    continue
                cvt = owner_vtables.get(cand) if owner_vtables is not None else read_u64(self._reader, cand)
                if cvt != vt_btn:
                    continue
                if par and (read_u64(self._reader, cand + owner_off) or 0) != par:
                    continue
                nd = self._read_widget_entry(
                    widget_ptr=cand, widget_name=btn_name, kind=WidgetKind.BUTTON,
                    gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                    ancestor_visible=True, focused_addr=focused_addr, zmap=zmap,
                    container_path="maingui/sidebar",
                )
                if nd is not None and nd.rect is not None and nd.rect.client_center is not None:
                    found[btn_name] = RawWidgetNode(
                        address=nd.address,
                        name=btn_name,
                        kind=WidgetKind.BUTTON,
                        text=txt.title(),
                        visible=False,
                        enabled=nd.enabled,
                        transparent=False,
                        checked=None,
                        focused=False,
                        covered=False,
                        z_index=nd.z_index,
                        rect=nd.rect,
                        container_path=f"maingui/sidebar/{btn_name}",
                    )
                    break
        return list(found.values())

    def read_snapshot(self) -> ProbeSnapshot:
        """Perform one complete, fail-closed, read-only pass over pdx_oldgui."""
        start_time = self._clock()
        if not self._reader.is_attached():
            self._invalidate_cache()
            return self._empty_snapshot(
                ProviderStatus.DETACHED,
                "process_not_running",
                start_time,
            )

        pid = self._reader.get_process_id()
        module_base = self._reader.get_module_base()
        identity = (pid, module_base)
        if self._validated_identity != identity:
            ok, reason = validate_pe_header(self._reader, module_base, self._schema)
            if not ok:
                self._validated_identity = None
                self._last_validation_error = reason
                return self._empty_snapshot(
                    ProviderStatus.SCHEMA_MISMATCH,
                    reason,
                    start_time,
                    pid=pid,
                )
            self._validated_identity = identity
            self._last_validation_error = ""

        globals_rva = self._schema["globals_rva"]
        gui_ptr = read_u64(self._reader, module_base + parse_int(globals_rva["g_pGui"]))
        if gui_ptr is None or not is_valid_user_ptr(gui_ptr):
            return self._empty_snapshot(
                ProviderStatus.READ_ERROR,
                "invalid_g_pGui",
                start_time,
                pid=pid,
            )

        cgui_cfg = self._schema["cgui"]
        gfx_ptr = read_u64(self._reader, gui_ptr + parse_int(cgui_cfg["graphics"]))
        viewport = (
            read_viewport(self._reader, gfx_ptr, self._schema)
            if gfx_ptr is not None and is_valid_user_ptr(gfx_ptr)
            else None
        )
        if viewport is not None and viewport.viewport_width > 0 and viewport.viewport_height > 0:
            self._last_viewport_size = (int(viewport.viewport_width), int(viewport.viewport_height))
        focused_addr = read_u64(self._reader, gui_ptr + parse_int(cgui_cfg["focus_object"])) or 0
        console_open = self._is_console_focused(focused_addr)
        if gfx_ptr is not None and is_valid_user_ptr(gfx_ptr):
            zmap, ordered_z_owners, owner_vtables = self._read_zorder_map_with_vtables(gfx_ptr, module_base)
        else:
            zmap, ordered_z_owners, owner_vtables = {}, [], {}

        cw_sub_off = parse_int(self._schema["ccontainer_window"]["gui_object_offset"])
        go_vis_off = parse_int(self._schema["cgui_object"]["visible"])

        raw_nodes: list[dict[str, Any]] | None = [] if self._include_raw else None
        windows: list[WindowSnapshot] = []
        seen_windows: set[int] = set()

        fe_cfg = self._schema["cfrontend"]
        fe_ptr = read_u64(self._reader, module_base + parse_int(globals_rva["g_pFrontEnd"]))
        if fe_ptr is not None and is_valid_user_ptr(fe_ptr):
            views = read_carray_ptrs(
                self._reader, fe_ptr + parse_int(fe_cfg["views_array"]), self._schema, max_count=64
            )
            if views:
                known = fe_cfg["known_view_indices"]
                view_win_off = parse_int(fe_cfg["view_container_window"])
                for idx, view_ptr in enumerate(views):
                    if not is_valid_user_ptr(view_ptr):
                        continue
                    win_ptr = read_u64(self._reader, view_ptr + view_win_off)
                    if win_ptr is None or not is_valid_user_ptr(win_ptr) or win_ptr in seen_windows:
                        continue
                    known_name = known.get(str(idx), "")
                    source = known_name if known_name else f"frontend_view_{idx}"
                    if self._skip_hidden_subtrees and known_name not in ("frontendgui", "settings_view"):
                        if read_u8(self._reader, win_ptr + cw_sub_off + go_vis_off) == 0:
                            continue
                    snap = self._build_window_snapshot(
                        win_ptr=win_ptr,
                        fallback_name=known_name,
                        source=source,
                        gui_ptr=gui_ptr,
                        module_base=module_base,
                        viewport=viewport,
                        focused_addr=focused_addr,
                        zmap=zmap,
                        raw_nodes=raw_nodes,
                    )
                    if snap is not None and (snap.visible or known_name in ("frontendgui", "settings_view")):
                        seen_windows.add(win_ptr)
                        windows.append(snap)

        # Detect in-game views via g_pIngameIdler (maingui, start_screen, pause_menu, savegame, loadgame).
        ingame_cfg = self._schema.get("ingame", {})
        ingame_rva = globals_rva.get("g_pIngameIdler")
        if ingame_rva and isinstance(ingame_cfg, dict):
            ingame_ptr = read_u64(self._reader, module_base + parse_int(ingame_rva))
            if ingame_ptr is not None and is_valid_user_ptr(ingame_ptr):
                vw_off = parse_int(ingame_cfg.get("view_container_window", "0x78"))
                ig_specs = (
                    ("main_view_offset", "maingui", True),
                    ("start_screen_view_offset", "start_screen", False),
                    ("pause_view_offset", "pause_menu", False),
                    ("leader_pool_view_offset", "leader_pool_view", False),
                    ("planet_view_offset", "planet_view", False),
                    ("fleet_view_offset", "fleet_view", False),
                    ("fleet_action_view_offset", "fleet_action_view", False),
                    ("combat_view_offset", "combat_view", False),
                    ("combat_stats_view_offset", "combat_stats_view", False),
                    ("starbase_view_offset", "starbase_view", False),
                    ("diplomacy_view_offset", "diplomacy_view", False),
                    ("gotobox_view_offset", "gotobox", False),
                    ("savegame_view_offset", "savegame_view", False),
                    ("loadgame_view_offset", "loadgame_view", False),
                    ("waroverview_view_offset", "waroverview", False),
                    ("federation_view_offset", "federation_view", False),
                    ("war_goals_view_offset", "war_goals_view", False),
                    ("ascension_perks_view_offset", "ascension_perks_view", False),
                    ("galactic_community_view_offset", "galactic_community_view", False),
                    ("first_contact_view_offset", "first_contact_view", False),
                    ("espionage_operation_view_offset", "espionage_operation_view", False),
                    ("assign_trait_view_offset", "assign_trait_view", False),
                    ("assign_leader_view_offset", "assign_leader_view", False),
                    ("agreement_negotiation_view_offset", "agreement_negotiation_view", False),
                    ("select_leader_view_offset", "select_leader_view", False),
                    ("colonize_planet_view_offset", "colonize_planet_view", False),
                    ("situation_log_view_offset", "situation_log", False),
                    ("council_view_offset", "council_view", False),
                    ("traditions_view_offset", "traditions_view", False),
                    ("leaders_view_offset", "leaders_view", False),
                    ("species_view_offset", "species_view", False),
                    ("empire_view_offset", "empire_view", False),
                    ("expansion_planner_view_offset", "expansion_planner_view", False),
                    ("fleet_manager_view_offset", "fleet_manager_view", False),
                    ("galaxy_view_offset", "galaxy_view", False),
                    ("factions_view_offset", "factions_view", False),
                    ("edicts_view_offset", "edicts_view", False),
                    ("ship_designer_view_offset", "ship_designer_view", False),
                    ("government_view_offset", "government_view", False),
                    ("discoveries_view_offset", "discoveries_view", False),
                    ("claims_view_offset", "claims_view", False),
                    ("market_view_offset", "market_view", False),
                    ("monthly_trade_view_offset", "monthly_trade_view", False),
                    ("anomaly_view_offset", "anomaly_view", False),
                    ("archaeology_view_offset", "archaeology_view", False),
                    ("leader_view_offset", "leader_view", False),
                    ("ship_view_offset", "ship_view", False),
                    ("ship_design_view_offset", "ship_design_view", False),
                    ("army_view_offset", "army_view", False),
                    ("megastructure_view_offset", "megastructure_view", False),
                    ("megastructure_selection_offset", "megastructure_selection", False),
                    ("manual_resettlement_view_offset", "manual_resettlement_view", False),
                    ("slave_pool_view_offset", "slave_pool_view", False),
                    ("sector_edit_view_offset", "sector_edit_view", False),
                    ("category_policies_view_offset", "category_policies_view", False),
                    ("diplomatic_favors_view_offset", "diplomatic_favors_view", False),
                    ("envoy_selection_view_offset", "envoy_selection_view", False),
                    ("astral_rift_view_offset", "astral_rift_view", False),
                    ("synaptic_lathe_view_offset", "synaptic_lathe_view", False),
                    ("cosmic_storm_visible_view_offset", "cosmic_storm_visible_view", False),
                    ("alliance_view_offset", "alliance_view", False),
                    ("proxy_war_view_offset", "proxy_war_view", False),
                    ("home_base_view_offset", "home_base_view", False),
                    ("election_view_offset", "election_view", False),
                    ("democratic_election_view_offset", "democratic_election_view", False),
                    ("endscreen_offset", "endscreen", False),
                    ("databank_window_offset", "databank_window", False),
                    ("contract_selection_view_offset", "contract_selection_view", False),
                    ("contract_accept_view_offset", "contract_accept_view", False),
                    ("musicplayer_offset", "musicplayer", False),
                    ("advisor_window_offset", "advisor_window", False),
                    ("tutorial_mission_window_offset", "tutorial_mission_window", False),
                    ("tutorial_mission_window_docked_offset", "tutorial_mission_window_docked", False),
                    ("bottombar_help_menu_offset", "bottombar_help_menu", False),
                    ("main_bottom_offset", "main_bottom", False),
                    ("waystation_view_offset", "waystation_view", False),
                    ("waystation_network_view_offset", "waystation_network_view", False),
                    ("ambient_object_view_offset", "ambient_object_view", False),
                    ("destination_selection_offset", "destination_selection", False),
                    ("select_new_tenet_view_offset", "select_new_tenet_view", False),
                    ("ideology_editor_view_offset", "ideology_editor_view", False),
                    ("country_select_view_offset", "country_select_view", False),
                    ("ship_designer_role_selection_offset", "ship_designer_role_selection", False),
                    ("popup_view_offset", "popup_view", False),
                    ("waroverview_alt_offset", "waroverview_alt", False),
                    ("endscreen_alt_offset", "endscreen_alt", False),
                    ("traditions_alt_offset", "traditions_alt", False),
                    ("galactic_community_alt_offset", "galactic_community_alt", False),
                    ("the_tempest_invocator_relic_view_offset", "the_tempest_invocator_relic_view", False),
                    ("ship_designer_creatures_offset", "ship_designer_creatures", False),
                )
                for cfg_key, win_name, attach_alerts in ig_specs:
                    off_str = ingame_cfg.get(cfg_key)
                    if not off_str:
                        continue
                    view_ptr = read_u64(self._reader, ingame_ptr + parse_int(off_str))
                    if view_ptr is None or not is_valid_user_ptr(view_ptr):
                        continue
                    win_ptr = read_u64(self._reader, view_ptr + vw_off)
                    if win_ptr is None or not is_valid_user_ptr(win_ptr) or win_ptr in seen_windows:
                        continue
                    if self._skip_hidden_subtrees and read_u8(self._reader, win_ptr + cw_sub_off + go_vis_off) == 0:
                        continue
                    ig_snap = self._build_window_snapshot(
                        win_ptr=win_ptr,
                        fallback_name=win_name,
                        source=win_name,
                        gui_ptr=gui_ptr,
                        module_base=module_base,
                        viewport=viewport,
                        focused_addr=focused_addr,
                        zmap=zmap,
                        raw_nodes=raw_nodes,
                    )
                    if ig_snap is not None and ig_snap.visible:
                        if attach_alerts:
                            extra = self._collect_hud_alerts_and_messages(
                                ordered_z_owners=ordered_z_owners,
                                gui_ptr=gui_ptr,
                                module_base=module_base,
                                viewport=viewport,
                                focused_addr=focused_addr,
                                zmap=zmap,
                                owner_vtables=owner_vtables,
                            )
                            cache_key = (
                                pid,
                                module_base,
                                win_ptr,
                                int(viewport.viewport_width) if viewport else 0,
                                int(viewport.viewport_height) if viewport else 0,
                                round(float(viewport.scale_x), 3) if viewport else 1.0,
                                round(float(viewport.scale_y), 3) if viewport else 1.0,
                            )
                            if self._sidebar_cache is not None and self._sidebar_cache[0] == cache_key:
                                sb_btns = list(self._sidebar_cache[1])
                            else:
                                sb_btns = self._find_sidebar_buttons(
                                    ordered_z_owners=ordered_z_owners,
                                    gui_ptr=gui_ptr,
                                    module_base=module_base,
                                    viewport=viewport,
                                    focused_addr=focused_addr,
                                    zmap=zmap,
                                    owner_vtables=owner_vtables,
                                )
                                if sb_btns:
                                    self._sidebar_cache = (cache_key, tuple(sb_btns))
                            if sb_btns:
                                extra.extend(sb_btns)
                            if extra:
                                ig_snap = WindowSnapshot(
                                    name=ig_snap.name,
                                    template_name=ig_snap.template_name,
                                    address=ig_snap.address,
                                    source=ig_snap.source,
                                    visible=ig_snap.visible,
                                    enabled=ig_snap.enabled,
                                    active=ig_snap.active,
                                    z_index=ig_snap.z_index,
                                    widgets=ig_snap.widgets + tuple(extra),
                                )
                        seen_windows.add(win_ptr)
                        windows.append(ig_snap)
                # Discover in-game settings_view nested inside pause_view (CPauseMenu -> +0xA8).
                pv_off_str = ingame_cfg.get("pause_view_offset")
                if pv_off_str:
                    pv_ptr = read_u64(self._reader, ingame_ptr + parse_int(pv_off_str))
                    if pv_ptr is not None and is_valid_user_ptr(pv_ptr):
                        pset_off = parse_int(ingame_cfg.get("pause_settings_view_offset", "0xA8"))
                        pset_vptr = read_u64(self._reader, pv_ptr + pset_off)
                        if pset_vptr is not None and is_valid_user_ptr(pset_vptr):
                            pset_win = read_u64(self._reader, pset_vptr + vw_off)
                            if (
                                pset_win is not None
                                and is_valid_user_ptr(pset_win)
                                and pset_win not in seen_windows
                                and (
                                    not self._skip_hidden_subtrees
                                    or (read_u8(self._reader, pset_win + cw_sub_off + go_vis_off) or 0) != 0
                                )
                            ):
                                pset_snap = self._build_window_snapshot(
                                    win_ptr=pset_win,
                                    fallback_name="settings_view",
                                    source="settings_view",
                                    gui_ptr=gui_ptr,
                                    module_base=module_base,
                                    viewport=viewport,
                                    focused_addr=focused_addr,
                                    zmap=zmap,
                                    raw_nodes=raw_nodes,
                                )
                                if pset_snap is not None and pset_snap.visible:
                                    seen_windows.add(pset_win)
                                    windows.append(pset_snap)
                ol_snap = self._read_outliner_window(
                    ingame_ptr=ingame_ptr,
                    gui_ptr=gui_ptr,
                    module_base=module_base,
                    viewport=viewport,
                    focused_addr=focused_addr,
                    zmap=zmap,
                    ordered_z_owners=ordered_z_owners,
                    raw_nodes=raw_nodes,
                )
                if ol_snap is not None and ol_snap.visible:
                    seen_windows.add(ol_snap.address)
                    windows.append(ol_snap)
                tech_snap = self._read_technology_view_window(
                    ingame_ptr=ingame_ptr,
                    gui_ptr=gui_ptr,
                    module_base=module_base,
                    viewport=viewport,
                    focused_addr=focused_addr,
                    zmap=zmap,
                    ordered_z_owners=ordered_z_owners,
                    raw_nodes=raw_nodes,
                )
                if tech_snap is not None and tech_snap.visible:
                    seen_windows.add(tech_snap.address)
                    windows.append(tech_snap)
                known_ev_exclude = {w.address for win in windows for w in win.widgets}
                ev_snap = self._read_event_window(
                    gui_ptr=gui_ptr,
                    module_base=module_base,
                    viewport=viewport,
                    focused_addr=focused_addr,
                    zmap=zmap,
                    ordered_z_owners=ordered_z_owners,
                    raw_nodes=raw_nodes,
                    owner_vtables=owner_vtables,
                    pid=pid,
                    exclude_addrs=known_ev_exclude,
                )
                if ev_snap is not None and ev_snap.visible:
                    seen_windows.add(ev_snap.address)
                    windows.append(ev_snap)
                ctx_snap = self._read_context_orders_window(
                    ordered_z_owners=ordered_z_owners,
                    gui_ptr=gui_ptr,
                    module_base=module_base,
                    viewport=viewport,
                    focused_addr=focused_addr,
                    zmap=zmap,
                    owner_vtables=owner_vtables,
                )
                if ctx_snap is not None and ctx_snap.visible:
                    seen_windows.add(ctx_snap.address)
                    windows.append(ctx_snap)
                ol_opt_snap = self._read_outliner_options_window(
                    ordered_z_owners=ordered_z_owners,
                    gui_ptr=gui_ptr,
                    module_base=module_base,
                    viewport=viewport,
                    focused_addr=focused_addr,
                    zmap=zmap,
                    owner_vtables=owner_vtables,
                    raw_nodes=raw_nodes,
                )
                if ol_opt_snap is not None and ol_opt_snap.visible:
                    seen_windows.add(ol_opt_snap.address)
                    windows.append(ol_opt_snap)
                if not any((w.source == "envoy_selection_view" or w.name == "envoy_selection_view") and w.visible for w in windows):
                    envoy_snap = self._read_envoy_selection_zorder_window(
                        ordered_z_owners=ordered_z_owners,
                        gui_ptr=gui_ptr,
                        module_base=module_base,
                        viewport=viewport,
                        focused_addr=focused_addr,
                        zmap=zmap,
                        owner_vtables=owner_vtables,
                        raw_nodes=raw_nodes,
                    )
                    if envoy_snap is not None and envoy_snap.visible:
                        seen_windows.add(envoy_snap.address)
                        windows.append(envoy_snap)
                if not any((w.source == "research_completed_view" or w.name == "research_completed_view") and w.visible for w in windows):
                    rc_snap = self._read_research_completed_zorder_window(
                        ordered_z_owners=ordered_z_owners,
                        gui_ptr=gui_ptr,
                        module_base=module_base,
                        viewport=viewport,
                        focused_addr=focused_addr,
                        zmap=zmap,
                        owner_vtables=owner_vtables,
                    )
                    if rc_snap is not None and rc_snap.visible:
                        seen_windows.add(rc_snap.address)
                        windows.append(rc_snap)

        # Detect live modal confirmation popups in Z-order tail (both frontend and in-game).
        popup_snap = self._read_popup_dialog_window(
            ordered_z_owners=ordered_z_owners,
            gui_ptr=gui_ptr,
            module_base=module_base,
            viewport=viewport,
            focused_addr=focused_addr,
            zmap=zmap,
            owner_vtables=owner_vtables,
        )
        if popup_snap is not None and popup_snap.visible:
            seen_windows.add(popup_snap.address)
            windows.append(popup_snap)

        # Universal unregistered overlay detection (runs even when maingui is visible).
        cw_sub = parse_int(self._schema["ccontainer_window"]["gui_object_offset"])
        if not any(w.visible for w in windows):
            for owner in reversed(ordered_z_owners):
                candidate = owner - cw_sub
                if candidate in seen_windows:
                    continue
                if self._is_valid_container(candidate, gui_ptr, module_base):
                    snap = self._build_window_snapshot(
                        win_ptr=candidate,
                        fallback_name="",
                        source="zorder",
                        gui_ptr=gui_ptr,
                        module_base=module_base,
                        viewport=viewport,
                        focused_addr=focused_addr,
                        zmap=zmap,
                        raw_nodes=raw_nodes,
                    )
                    if snap is not None and snap.visible:
                        seen_windows.add(candidate)
                        windows.append(snap)
                        if len(windows) >= 8:
                            break
        else:
            known_widget_addrs = {item.address for w in windows for item in w.widgets}
            base_z = max(
                (w.z_index for w in windows if w.source in ("maingui", "outliner", "frontendgui")),
                default=0,
            )
            roots = read_carray_ptrs(
                self._reader, gui_ptr + parse_int(self._schema["cgui"]["root_objects_array"]),
                self._schema, max_count=256,
            ) or []
            for rp in roots:
                cand = rp if self._is_valid_container(rp, gui_ptr, module_base) else (
                    rp - cw_sub if self._is_valid_container(rp - cw_sub, gui_ptr, module_base) else 0
                )
                if not cand or cand in seen_windows:
                    continue
                if read_u8(self._reader, cand + cw_sub + go_vis_off) == 0:
                    continue
                tpl = self._read_container_template_name(cand).lower()
                if not tpl or any(bad in tpl for bad in ("tooltip", "core.gui", "main.gui", "outliner.gui", "main_bottom")):
                    continue
                snap = self._build_window_snapshot(
                    win_ptr=cand, fallback_name="", source="dynamic_overlay",
                    gui_ptr=gui_ptr, module_base=module_base, viewport=viewport,
                    focused_addr=focused_addr, zmap=zmap, raw_nodes=raw_nodes,
                )
                if snap is not None and snap.visible and snap.z_index > base_z:
                    has_new = any(
                        it.visible and it.kind in (WidgetKind.BUTTON, WidgetKind.EDITBOX, WidgetKind.CHECKBOX, WidgetKind.SPINNER, WidgetKind.SCROLLBAR)
                        and it.address not in known_widget_addrs
                        for it in snap.widgets
                    )
                    if has_new:
                        seen_windows.add(cand)
                        windows.append(snap)

        # Populate empty active overlay views (e.g. game_setup/main.gui, loadgame_view) from Z-order.
        base_addrs: set[int] = set()
        fe_visible = False
        maingui_visible = False
        for win in windows:
            if win.source == "maingui" and win.visible:
                maingui_visible = True
            if win.source == "frontendgui" and win.visible:
                fe_visible = True
                for item in win.widgets:
                    base_addrs.add(item.address)
        if maingui_visible:
            self._last_frontend_widget_addrs.clear()
        elif fe_visible and base_addrs:
            self._last_frontend_widget_addrs = set(base_addrs)
        else:
            base_addrs.update(self._last_frontend_widget_addrs)
        for i, win in enumerate(windows):
            if win.visible and not win.widgets and win.source not in ("frontendgui", "zorder") and not is_mp_window_source(win.source):
                z_widgets = self._collect_zorder_widgets(
                    window_name=win.name,
                    ordered_z_owners=ordered_z_owners,
                    exclude_addrs=base_addrs,
                    gui_ptr=gui_ptr,
                    module_base=module_base,
                    viewport=viewport,
                    focused_addr=focused_addr,
                    zmap=zmap,
                )
                if z_widgets:
                    eff_z = max([win.z_index] + [w.z_index for w in z_widgets if w.z_index >= 0])
                    windows[i] = WindowSnapshot(
                        name=win.name,
                        template_name=win.template_name,
                        address=win.address,
                        source=win.source,
                        visible=win.visible,
                        enabled=win.enabled,
                        active=win.active,
                        z_index=eff_z,
                        widgets=tuple(z_widgets),
                    )

        windows = enrich_multiplayer_windows(
            self,
            windows=windows,
            ordered_z_owners=ordered_z_owners,
            owner_vtables=owner_vtables,
            gui_ptr=gui_ptr,
            module_base=module_base,
            viewport=viewport,
            focused_addr=focused_addr,
            zmap=zmap,
            raw_nodes=raw_nodes,
        )

        active_name, final_windows = self._apply_active_and_coverage(windows)
        widgets_total = sum(len(w.widgets) for w in final_windows)
        widgets_visible = sum(1 for w in final_windows for item in w.widgets if item.visible)
        buttons_actionable = sum(
            1
            for w in final_windows
            for item in w.widgets
            if item.kind == WidgetKind.BUTTON and item.actionable
        )
        raw_debug: dict[str, Any] | None = None
        if self._include_raw:
            raw_debug = {
                "module_base": f"0x{module_base:X}",
                "g_pGui": f"0x{gui_ptr:X}",
                "m_pGraphics": f"0x{gfx_ptr:X}" if gfx_ptr else "0x0",
                "g_pFrontEnd": f"0x{fe_ptr:X}" if fe_ptr else "0x0",
                "zorder_entries": len(ordered_z_owners),
                "sample_nodes": raw_nodes if raw_nodes is not None else [],
            }

        elapsed_ms = max(0.0, (self._clock() - start_time) * 1000.0)
        return ProbeSnapshot(
            status=ProviderStatus.READY,
            reason="ok",
            timestamp=self._clock(),
            process_id=pid,
            build_version=str(self._schema.get("game_version", "unknown")),
            active_window_name=active_name,
            focused_widget_addr=focused_addr,
            viewport=viewport,
            windows=final_windows,
            read_duration_ms=elapsed_ms,
            stats={
                "windows_count": len(final_windows),
                "widgets_total": widgets_total,
                "widgets_visible": widgets_visible,
                "buttons_actionable": buttons_actionable,
            },
            raw_debug=raw_debug,
            console_open=console_open,
        )

    _RESOURCE_SPRITE_LABELS_IT: dict[str, str] = {
        "GFX_resource_energy": "Energia",
        "GFX_resource_minerals": "Minerali",
        "GFX_resource_food": "Cibo",
        "GFX_resource_physics_research": "Ricerca Fisica",
        "GFX_resource_society_research": "Ricerca Sociologica",
        "GFX_resource_engineering_research": "Ricerca Ingegneristica",
        "GFX_resource_alloys": "Leghe",
        "GFX_resource_consumer_goods": "Beni di Consumo",
        "GFX_resource_trade": "Commercio",
        "GFX_resource_unity": "Unità",
        "GFX_resource_influence": "Influenza",
        "GFX_resource_volatile_motes": "Particelle volatili",
        "GFX_resource_exotic_gases": "Gas Esotici",
        "GFX_resource_rare_crystals": "Cristalli Rari",
        "GFX_resource_sr_living_metal": "Metallo Vivente",
        "GFX_resource_sr_zro": "Zro",
        "GFX_resource_sr_dark_matter": "Materia Oscura",
        "GFX_resource_nanites": "Naniti",
        "GFX_resource_minor_artifacts": "Manufatti Minori",
        "GFX_resource_astral_threads": "Fili Astrali",
        "GFX_resource_biomass": "Biomassa",
        "GFX_resource_physics": "Ricerca Fisica",
        "GFX_resource_society": "Ricerca Sociologica",
        "GFX_resource_engineering": "Ricerca Ingegneristica",
        "GFX_resource_trade_value": "Valore Commerciale",
    }

    def _read_mapicon_sprite(self, obj_ptr: int) -> str:
        """Read sprite name from a CIcon mapicon node (verified live at +0x188)."""
        for gfx_off in (0x188, 0x128, 0x190):
            gp = read_u64(self._reader, obj_ptr + gfx_off)
            if gp is None or not is_valid_user_ptr(gp):
                continue
            sp = read_u64(self._reader, gp + parse_int(self._schema["cgraphics_object"]["sprite_type_ptr"]))
            if sp is None or not is_valid_user_ptr(sp):
                continue
            name = read_std_string(self._reader, sp + 0x18, max_len=80) or ""
            if name.startswith("GFX_"):
                return name
        return ""

    _RESOURCE_SPRITE_LABELS_EN: dict[str, str] = {
        "GFX_resource_energy": "Energy", "GFX_resource_minerals": "Minerals",
        "GFX_resource_food": "Food", "GFX_resource_physics_research": "Physics Research",
        "GFX_resource_society_research": "Society Research",
        "GFX_resource_engineering_research": "Engineering Research",
        "GFX_resource_alloys": "Alloys", "GFX_resource_consumer_goods": "Consumer Goods",
        "GFX_resource_trade": "Trade", "GFX_resource_unity": "Unity",
        "GFX_resource_influence": "Influence", "GFX_resource_volatile_motes": "Volatile Motes",
        "GFX_resource_exotic_gases": "Exotic Gases", "GFX_resource_rare_crystals": "Rare Crystals",
        "GFX_resource_sr_living_metal": "Living Metal", "GFX_resource_sr_zro": "Zro",
        "GFX_resource_sr_dark_matter": "Dark Matter", "GFX_resource_nanites": "Nanites",
        "GFX_resource_minor_artifacts": "Minor Artifacts", "GFX_resource_astral_threads": "Astral Threads",
        "GFX_resource_biomass": "Biomass", "GFX_resource_physics": "Physics Research",
        "GFX_resource_society": "Society Research", "GFX_resource_engineering": "Engineering Research",
        "GFX_resource_trade_value": "Trade Value",
    }

    def _humanize_resource_sprite(self, sprite_name: str) -> tuple[str, str]:
        try:
            from ..stellaris_core.i18n import is_english as _is_en
        except ImportError:
            from stellaris_core.i18n import is_english as _is_en
        en = _is_en()
        table = self._RESOURCE_SPRITE_LABELS_EN if en else self._RESOURCE_SPRITE_LABELS_IT
        if sprite_name in table:
            return (sprite_name, table[sprite_name])
        return (sprite_name, "Resource" if en else "Risorsa")

    def read_system_map_bodies(self) -> tuple[bool, str, tuple[SystemBodyMapIcon, ...]]:
        """Read live celestial body map icons inside the active Stellaris system view (read-only)."""
        if not self._reader.ensure_attached():
            return (False, "", ())
        module_base = self._reader.get_module_base()
        pid = self._reader.get_process_id()
        if self._validated_identity != (pid, module_base):
            ok_pe, _reason = validate_pe_header(self._reader, module_base, self._schema)
            if not ok_pe:
                return (False, "", ())
            self._validated_identity = (pid, module_base)
        gui_ptr = read_u64(self._reader, module_base + parse_int(self._schema["globals_rva"]["g_pGui"]))
        if gui_ptr is None or not is_valid_user_ptr(gui_ptr):
            return (False, "", ())
        gfx_ptr = read_u64(self._reader, gui_ptr + parse_int(self._schema["cgui"]["graphics"]))
        if gfx_ptr is None or not is_valid_user_ptr(gfx_ptr):
            return (False, "", ())
        viewport = read_viewport(self._reader, gfx_ptr, self._schema)
        if viewport is None:
            return (False, "", ())
        vp_w = int(viewport.viewport_width) or int(viewport.logical_width)
        vp_h = int(viewport.viewport_height) or int(viewport.logical_height)
        scale_x = float(viewport.scale_x) if viewport.scale_x > 0 else 1.0
        scale_y = float(viewport.scale_y) if viewport.scale_y > 0 else 1.0
        if vp_w <= 0 or vp_h <= 0:
            return (False, "", ())

        _zmap, ordered_owners, owner_vts = self._read_zorder_map_with_vtables(gfx_ptr, module_base)
        if not ordered_owners:
            return (False, "", ())

        tp_off = parse_int(self._schema["cgui_object"]["type_ptr"])
        vis_off = parse_int(self._schema["cgui_object"]["visible"])
        vt_txt = parse_int(self._schema["vtables_rva"]["CInstantTextBox"])
        vt_btn = parse_int(self._schema["vtables_rva"]["CButton"])
        txt_cstr_off = parse_int(self._schema["widgets"]["instant_text_box"]["text_cstring"])
        txt_gfx_off = parse_int(self._schema["widgets"]["instant_text_box"]["graphics_node"])
        btn_gfx_off = parse_int(self._schema["widgets"]["button"]["graphics_node"])
        raw_x_off = parse_int(self._schema["cgraphics_object"]["raw_x"])

        def _is_on_screen(x: int, y: int) -> bool:
            return 44 <= x <= (vp_w - 44) and 44 <= y <= (vp_h - 60)

        def _read_xy(obj_ptr: int, g_off: int) -> tuple[float, float] | None:
            gp = read_u64(self._reader, obj_ptr + g_off)
            if gp is None or not is_valid_user_ptr(gp):
                return None
            raw = self._reader.read_bytes(gp + raw_x_off, 8)
            if raw is None or len(raw) < 8:
                return None
            return struct.unpack("<ff", raw)

        in_system_view = False
        system_name = ""
        entries: list[tuple[int, int, str, str, str]] = []
        for ow in ordered_owners:
            vb = self._reader.read_bytes(ow + vis_off, 1)
            if not vb or vb[0] == 0:
                continue
            tp = read_u64(self._reader, ow + tp_off)
            if tp is None or not is_valid_user_ptr(tp):
                continue
            tf = read_std_string(self._reader, tp + 0x78, max_len=120) or ""
            if tf == "interface/main_bottom.gui":
                tn = read_std_string(self._reader, tp + 0x48, max_len=80) or ""
                if tn == "starsystem_panel":
                    in_system_view = True
                elif tn == "system_name":
                    in_system_view = True
                    raw_sn = read_cstring(self._reader, ow + txt_cstr_off, self._schema) or ""
                    clean_sn = clean_stellaris_text(raw_sn).strip()
                    if clean_sn:
                        system_name = clean_sn
            elif tf == "interface/mapicons.gui":
                tn = read_std_string(self._reader, tp + 0x48, max_len=80) or ""
                vt_rva = owner_vts.get(ow, 0) - module_base
                raw_t = ""
                if vt_rva == vt_txt:
                    raw_t = read_cstring(self._reader, ow + txt_cstr_off, self._schema) or ""
                entries.append((ow, vt_rva, tf, tn, raw_t))

        icons: list[SystemBodyMapIcon] = []
        n = len(entries)
        i = 0
        while i < n:
            ow, vt_rva, _tf, tn, _rt = entries[i]
            if vt_rva == vt_btn and tn in ("bg", "bg_capital") and (i + 1) < n:
                n_ow, n_vt, _n_tf, n_tn, n_raw = entries[i + 1]
                if n_vt == vt_txt and n_tn == "name":
                    body_name = clean_stellaris_text(n_raw).strip()
                    xy = _read_xy(n_ow, txt_gfx_off)
                    pt: ScreenPoint | None = None
                    on_screen = False
                    if xy is not None:
                        cx = int(round(xy[0] * scale_x))
                        cy = int(round((-xy[1] + 14.0) * scale_y))
                        if _is_on_screen(cx, cy):
                            pt = ScreenPoint(x=cx, y=cy)
                            on_screen = True
                    deposits: list[BodyDeposit] = []
                    anomaly_pt: ScreenPoint | None = None
                    arch_pt: ScreenPoint | None = None
                    proj_pt: ScreenPoint | None = None
                    last_sprite = ""
                    j = i + 2
                    while j < n:
                        j_ow, j_vt, _j_tf, j_tn, j_raw = entries[j]
                        if j_vt == vt_btn and j_tn in ("bg", "bg_capital"):
                            break
                        if j_tn in ("armor", "shield", "offensive_power", "ship_counters"):
                            break
                        if j_tn == "icon":
                            sp_name = self._read_mapicon_sprite(j_ow)
                            if sp_name:
                                last_sprite = sp_name
                        elif j_vt == vt_txt and j_tn == "num":
                            exploited = "\x11G" in j_raw
                            amt = clean_stellaris_text(j_raw).strip()
                            if amt and last_sprite:
                                rkey, rlbl = self._humanize_resource_sprite(last_sprite)
                                deposits.append(BodyDeposit(rkey, rlbl, amt, exploited))
                            last_sprite = ""
                        elif j_vt == vt_btn and j_tn in ("anomaly", "arch_site", "special_project"):
                            bxy = _read_xy(j_ow, btn_gfx_off)
                            if bxy is not None:
                                bcx = int(round(vp_w * 0.5 + bxy[0] * scale_x))
                                bcy = int(round(vp_h * 0.5 - bxy[1] * scale_y))
                                if _is_on_screen(bcx, bcy):
                                    bpt = ScreenPoint(x=bcx, y=bcy)
                                    if j_tn == "anomaly":
                                        anomaly_pt = bpt
                                    elif j_tn == "arch_site":
                                        arch_pt = bpt
                                    elif j_tn == "special_project":
                                        proj_pt = bpt
                        j += 1
                    if body_name:
                        icons.append(
                            SystemBodyMapIcon(
                                name=body_name,
                                target_point=pt,
                                on_screen=on_screen,
                                is_capital=(tn == "bg_capital"),
                                deposits=tuple(deposits),
                                anomaly_point=anomaly_pt,
                                arch_site_point=arch_pt,
                                special_project_point=proj_pt,
                            )
                        )
                    i = j
                    continue
            i += 1

        if not in_system_view and not icons:
            return (False, "", ())
        return (True, system_name, tuple(icons))
