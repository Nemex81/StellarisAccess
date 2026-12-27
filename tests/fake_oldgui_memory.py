"""Synthetic Clausewitz pdx_oldgui memory builder for real end-to-end tests."""

from __future__ import annotations

import struct
from typing import Any

from stellaris_platform.oldgui_structures import load_oldgui_schema, parse_int


class FakeMemoryReader:
    """In-memory sparse byte store implementing the read-only MemoryReader protocol."""

    def __init__(self, module_base: int = 0x140000000, pid: int = 4242) -> None:
        self._module_base = module_base
        self._pid = pid
        self._attached = True
        self._blocks: dict[int, bytearray] = {}
        self._next_alloc = 0x200000000

    def alloc(self, size: int, align: int = 16) -> int:
        if self._next_alloc % align != 0:
            self._next_alloc += align - (self._next_alloc % align)
        addr = self._next_alloc
        self._blocks[addr] = bytearray(size)
        self._next_alloc += max(size, align)
        return addr

    def write(self, address: int, data: bytes) -> None:
        for base, buf in self._blocks.items():
            if base <= address and address + len(data) <= base + len(buf):
                offset = address - base
                buf[offset : offset + len(data)] = data
                return
        self._blocks[address] = bytearray(data)

    def write_u8(self, address: int, value: int) -> None:
        self.write(address, struct.pack("<B", value & 0xFF))

    def write_u16(self, address: int, value: int) -> None:
        self.write(address, struct.pack("<H", value & 0xFFFF))

    def write_i32(self, address: int, value: int) -> None:
        self.write(address, struct.pack("<i", value))

    def write_u32(self, address: int, value: int) -> None:
        self.write(address, struct.pack("<I", value & 0xFFFFFFFF))

    def write_u64(self, address: int, value: int) -> None:
        self.write(address, struct.pack("<Q", value & 0xFFFFFFFFFFFFFFFF))

    def write_f32(self, address: int, value: float) -> None:
        self.write(address, struct.pack("<f", float(value)))

    def set_attached(self, attached: bool) -> None:
        self._attached = attached

    def read_bytes(self, address: int, size: int) -> bytes | None:
        if not self._attached or size <= 0:
            return None
        for base, buf in self._blocks.items():
            if base <= address and address + size <= base + len(buf):
                offset = address - base
                return bytes(buf[offset : offset + size])
        return None

    def get_module_base(self) -> int:
        return self._module_base

    def get_process_id(self) -> int:
        return self._pid

    def is_attached(self) -> bool:
        return self._attached

    def close(self) -> None:
        self._attached = False


class OldGuiWorldBuilder:
    """Builds a realistic Stellaris 4.6.2 frontend + settings_view memory graph."""

    def __init__(
        self,
        schema: dict[str, Any] | None = None,
        module_base: int = 0x140000000,
        scale: float = 1.0,
    ) -> None:
        self.schema = schema if schema is not None else load_oldgui_schema()
        self.mem = FakeMemoryReader(module_base=module_base)
        self.base = module_base
        self.pe = self.schema["pe"]
        self.vts = {k: module_base + parse_int(v) for k, v in self.schema["vtables_rva"].items()}
        self._install_pe_header()
        self.gui_ptr = self.mem.alloc(0x300)
        self.gfx_ptr = self.mem.alloc(0x400)
        self.fe_ptr = self.mem.alloc(0x800)
        self.mem.write_u64(
            self.base + parse_int(self.schema["globals_rva"]["g_pGui"]),
            self.gui_ptr,
        )
        self.mem.write_u64(
            self.base + parse_int(self.schema["globals_rva"]["g_pFrontEnd"]),
            self.fe_ptr,
        )
        self.mem.write_u64(
            self.gui_ptr + parse_int(self.schema["cgui"]["graphics"]),
            self.gfx_ptr,
        )
        self._install_viewport(1280, 720, scale, scale, 1280, 720)
        self.z_primary: list[int] = []
        self.z_secondary: list[int] = []

    def _install_pe_header(self) -> None:
        e_lfanew = 0x80
        dos = bytearray(0x100)
        dos[0:2] = b"MZ"
        struct.pack_into("<I", dos, 0x3C, e_lfanew)
        dos[e_lfanew : e_lfanew + 4] = b"PE\x00\x00"
        struct.pack_into("<I", dos, e_lfanew + 0x08, parse_int(self.pe["time_date_stamp"]))
        struct.pack_into("<H", dos, e_lfanew + 0x18, 0x20B)
        struct.pack_into("<I", dos, e_lfanew + 0x18 + 0x10, parse_int(self.pe["entry_point_rva"]))
        struct.pack_into("<I", dos, e_lfanew + 0x18 + 0x38, parse_int(self.pe["size_of_image"]))
        self.mem.write(self.base, bytes(dos))

    def _install_viewport(
        self,
        log_w: int,
        log_h: int,
        sx: float,
        sy: float,
        vp_w: int,
        vp_h: int,
    ) -> None:
        cfg = self.schema["cgui_graphics"]
        self.mem.write_i32(self.gfx_ptr + parse_int(cfg["logical_width"]), log_w)
        self.mem.write_i32(self.gfx_ptr + parse_int(cfg["logical_height"]), log_h)
        self.mem.write_f32(self.gfx_ptr + parse_int(cfg["scale_x"]), sx)
        self.mem.write_f32(self.gfx_ptr + parse_int(cfg["scale_y"]), sy)
        self.mem.write_u32(self.gfx_ptr + parse_int(cfg["viewport_width"]), vp_w)
        self.mem.write_u32(self.gfx_ptr + parse_int(cfg["viewport_height"]), vp_h)

    def write_std_string(self, addr: int, text: str) -> None:
        raw = text.encode("utf-8")
        if len(raw) <= 15:
            buf = bytearray(0x20)
            buf[: len(raw)] = raw
            struct.pack_into("<Q", buf, 0x10, len(raw))
            struct.pack_into("<Q", buf, 0x18, 15)
            self.mem.write(addr, bytes(buf))
        else:
            heap = self.mem.alloc(len(raw) + 1)
            self.mem.write(heap, raw + b"\x00")
            buf = bytearray(0x20)
            struct.pack_into("<Q", buf, 0x00, heap)
            struct.pack_into("<Q", buf, 0x10, len(raw))
            struct.pack_into("<Q", buf, 0x18, max(31, len(raw)))
            self.mem.write(addr, bytes(buf))

    def write_std_u32string(self, addr: int, text: str) -> None:
        raw = text.encode("utf-32le")
        length = len(text)
        if length <= 3:
            buf = bytearray(0x20)
            buf[: len(raw)] = raw
            struct.pack_into("<Q", buf, 0x10, length)
            struct.pack_into("<Q", buf, 0x18, 3)
            self.mem.write(addr, bytes(buf))
        else:
            heap = self.mem.alloc(len(raw) + 4)
            self.mem.write(heap, raw + b"\x00\x00\x00\x00")
            buf = bytearray(0x20)
            struct.pack_into("<Q", buf, 0x00, heap)
            struct.pack_into("<Q", buf, 0x10, length)
            struct.pack_into("<Q", buf, 0x18, max(7, length))
            self.mem.write(addr, bytes(buf))

    def write_cstring(self, addr: int, text: str) -> None:
        self.write_std_string(addr + 0x10, text)

    def write_carray_ptrs(self, addr: int, ptrs: list[int]) -> None:
        data_ptr = self.mem.alloc(max(8, len(ptrs) * 8)) if ptrs else 0
        for idx, p in enumerate(ptrs):
            self.mem.write_u64(data_ptr + idx * 8, p)
        self.mem.write_u64(addr + 0x08, data_ptr)
        self.mem.write_i32(addr + 0x10, len(ptrs))
        self.mem.write_i32(addr + 0x14, len(ptrs))

    def write_carray_cstrings(self, addr: int, strings: list[str]) -> None:
        data_ptr = self.mem.alloc(max(0x30, len(strings) * 0x30)) if strings else 0
        for idx, text in enumerate(strings):
            self.write_cstring(data_ptr + idx * 0x30, text)
        self.mem.write_u64(addr + 0x08, data_ptr)
        self.mem.write_i32(addr + 0x10, len(strings))
        self.mem.write_i32(addr + 0x14, len(strings))

    def make_gfx_node(
        self,
        owner_gui_obj: int,
        raw_x: float,
        raw_y: float,
        size_w: int,
        size_h: int,
        ref_w: int = 1280,
        ref_h: int = 720,
    ) -> int:
        node = self.mem.alloc(0x200)
        self.mem.write_f32(node + 0x68, raw_x)
        self.mem.write_f32(node + 0x6C, raw_y)
        self.mem.write_u64(node + 0x98, owner_gui_obj)
        self.mem.write_u16(node + 0xD4, ref_w)
        self.mem.write_u16(node + 0xD6, ref_h)
        self.mem.write_i32(node + 0x10C, size_w)
        self.mem.write_i32(node + 0x110, size_h)
        return node

    def _init_gui_obj(
        self,
        gui_obj_addr: int,
        vtable: int,
        visible: bool = True,
        enabled: bool = True,
        transparent: bool = False,
        locked: bool = False,
    ) -> None:
        self.mem.write_u64(gui_obj_addr + 0x00, vtable)
        self.mem.write_u8(gui_obj_addr + 0x08, 1 if transparent else 0)
        self.mem.write_u8(gui_obj_addr + 0x09, 1 if visible else 0)
        self.mem.write_u8(gui_obj_addr + 0x12, 1 if locked else 0)
        self.mem.write_u8(gui_obj_addr + 0x15, 1 if enabled else 0)
        self.mem.write_u64(gui_obj_addr + 0x40, self.gui_ptr)

    def make_container(
        self,
        template_name: str,
        visible: bool = True,
        enabled: bool = True,
        raw_x: float = -640.0,
        raw_y: float = 360.0,
        size_w: int = 1280,
        size_h: int = 720,
    ) -> int:
        win = self.mem.alloc(0xC10)
        self.mem.write_u64(win + 0x00, self.vts["CContainerWindow_primary"])
        self._init_gui_obj(
            win + 0x38,
            self.vts["CContainerWindow_gui_object"],
            visible=visible,
            enabled=enabled,
        )
        self.mem.write_u64(win + 0xB10, self.gui_ptr)
        type_ptr = self.mem.alloc(0x100)
        self.write_cstring(type_ptr + 0x68, template_name)
        self.mem.write_u64(win + 0xB18, type_ptr)
        gfx_node = self.make_gfx_node(win + 0x38, raw_x, raw_y, size_w, size_h)
        self.mem.write_u64(win + 0xB50, gfx_node)
        return win

    def make_button(
        self,
        text: str = "",
        visible: bool = True,
        enabled: bool = True,
        state: int = 0,
        raw_x: float = -100.0,
        raw_y: float = 0.0,
        size_w: int = 200,
        size_h: int = 40,
        sprite_frames: int = 0,
        sprite_scale: float = 1.0,
    ) -> int:
        btn = self.mem.alloc(0x300)
        self._init_gui_obj(btn, self.vts["CButton"], visible=visible, enabled=enabled)
        self.mem.write_i32(btn + 0x11C, state)
        self.write_cstring(btn + 0x258, text)
        gfx_node = self.make_gfx_node(
            btn,
            raw_x,
            raw_y,
            0 if sprite_frames > 0 else size_w,
            0 if sprite_frames > 0 else size_h,
        )
        if sprite_frames > 0:
            st = self.mem.alloc(0x200)
            self.mem.write_u32(st + 0xE0, sprite_frames)
            self.mem.write_i32(st + 0xF0, size_w * sprite_frames)
            self.mem.write_i32(st + 0xF4, size_h)
            self.mem.write_u8(st + 0x139, 0)
            self.mem.write_u8(st + 0x178, 0)
            self.mem.write_u8(st + 0x184, 0)
            self.mem.write_f32(gfx_node + 0xC4, sprite_scale)
            self.mem.write_u64(gfx_node + 0x160, st)
        self.mem.write_u64(btn + 0x190, gfx_node)
        return btn

    def make_instant_text(
        self,
        text: str,
        transparent: bool = True,
        visible: bool = True,
        alt_text: str | None = None,
    ) -> int:
        txt = self.mem.alloc(0x230)
        self._init_gui_obj(
            txt,
            self.vts["CInstantTextBox"],
            visible=visible,
            enabled=True,
            transparent=transparent,
        )
        self.write_cstring(txt + 0x158, text)
        if alt_text is not None:
            self.mem.write_u8(txt + 0x188, 1)
            self.write_std_string(txt + 0x1A0, alt_text)
        gfx_node = self.make_gfx_node(txt, -50.0, 0.0, 120, 24)
        self.mem.write_i32(gfx_node + 0x1C0, 120)
        self.mem.write_i32(gfx_node + 0x1C4, 24)
        self.mem.write_u64(txt + 0x128, gfx_node)
        return txt

    def make_checkbox(
        self,
        label: str,
        checked: bool = False,
        visible: bool = True,
        enabled: bool = True,
    ) -> int:
        chk = self.mem.alloc(0x2A0)
        self.mem.write_u64(chk + 0x00, self.vts["CCheckBox_primary"])
        # Critical: CCheckBox CGuiObject subobject is at +0x08!
        self._init_gui_obj(
            chk + 0x08,
            self.vts["CCheckBox_gui_object"],
            visible=visible,
            enabled=enabled,
        )
        self.write_cstring(chk + 0x160, label)
        # Live Stellaris 4.6.2 stores checkbox state int32 at +0x118 (0 = unchecked, 1 = checked)
        # and mirrors it to 1-indexed CSprite frame u16 at gfx_node+0x1A8 (1 = unchecked, 2 = checked).
        self.mem.write_i32(chk + 0x118, 1 if checked else 0)
        gfx_node = self.make_gfx_node(chk + 0x08, -100.0, -40.0, 28, 28)
        self.mem.write_u16(gfx_node + 0x1A8, 2 if checked else 1)
        self.mem.write_u64(chk + 0x128, gfx_node)
        return chk

    def make_editbox(
        self,
        text: str,
        read_only: bool = False,
        visible: bool = True,
    ) -> int:
        edit = self.mem.alloc(0x300)
        self._init_gui_obj(edit, self.vts["CEditBox"], visible=visible, enabled=True)
        # Live Stellaris stores editbox text as MSVC std::u32string at +0x110.
        self.write_std_u32string(edit + 0x110, text)
        # Live Stellaris stores font name at +0x228 and texture path at +0x258.
        self.write_cstring(edit + 0x228, "cg_16b")
        self.write_cstring(edit + 0x258, "gfx/interface/tiles/small_tiles_dialog.dds")
        self.mem.write_i32(edit + 0x2A0, 220)
        self.mem.write_i32(edit + 0x2A4, 30)
        self.mem.write_u8(edit + 0x2A9, 1 if read_only else 0)
        gfx_node = self.make_gfx_node(edit, -120.0, 80.0, 220, 30)
        self.mem.write_u64(edit + 0x210, gfx_node)
        return edit

    def make_spinner(self, visible: bool = True) -> tuple[int, int, int]:
        sp = self.mem.alloc(0x280)
        self._init_gui_obj(sp, self.vts["CButton"], visible=visible, enabled=True)
        prev_btn = self.make_button(raw_x=44.0, raw_y=158.0, size_w=27, size_h=27, sprite_frames=3, visible=visible)
        next_btn = self.make_button(raw_x=376.0, raw_y=158.0, size_w=27, size_h=27, sprite_frames=3, visible=visible)
        self.mem.write_u64(sp + 0x150, prev_btn)
        self.mem.write_u64(sp + 0x228, next_btn)
        return (sp, prev_btn, next_btn)

    def set_collection(
        self,
        container_ptr: int,
        collection_key: str,
        items: list[tuple[str, int]],
    ) -> None:
        col = self.schema["ccontainer_window"]["collections"][collection_key]
        self.write_carray_ptrs(container_ptr + parse_int(col["objects"]), [p for _, p in items])
        self.write_carray_cstrings(container_ptr + parse_int(col["names"]), [n for n, _ in items])

    def push_zorder(self, gui_obj_ptr: int, primary: bool = True) -> None:
        node = self.make_gfx_node(gui_obj_ptr, -640.0, 360.0, 1280, 720)
        if primary:
            self.z_primary.append(node)
        else:
            self.z_secondary.append(node)

    def commit_zorder(self) -> None:
        cfg = self.schema["cgui_graphics"]
        self.write_carray_ptrs(self.gfx_ptr + parse_int(cfg["zorder_primary_array"]), self.z_primary)
        self.write_carray_ptrs(
            self.gfx_ptr + parse_int(cfg["zorder_secondary_array"]), self.z_secondary
        )

    def set_frontend_views(self, views: dict[int, int]) -> None:
        count = max(views.keys()) + 1 if views else 0
        view_ptrs: list[int] = []
        for idx in range(count):
            if idx in views:
                view_obj = self.mem.alloc(0x100)
                self.mem.write_u64(view_obj + 0x78, views[idx])
                view_ptrs.append(view_obj)
            else:
                view_ptrs.append(0)
        self.write_carray_ptrs(
            self.fe_ptr + parse_int(self.schema["cfrontend"]["views_array"]),
            view_ptrs,
        )


def build_standard_frontend_world(
    settings_visible: bool = False,
    version_text: str = "§YCorona Borealis v4.6.2 (9281)§!",
    scale: float = 1.0,
) -> tuple[OldGuiWorldBuilder, dict[str, int]]:
    """Build frontendgui (9 buttons + version + disabled/hidden edge cases) and settings_view."""
    wb = OldGuiWorldBuilder(scale=scale)
    frontend = wb.make_container("frontendgui", visible=True)
    menu = wb.make_container("menu", visible=True)
    buttons = wb.make_container("buttons", visible=True)

    entries = [
        ("start_game_container", "Start Game", True, 0, 220.0),
        ("load_game_container", "Load Game", True, 0, 170.0),
        ("multiplayer_container", "Multiplayer", True, 0, 120.0),
        ("coop_container", "Co-op", True, 3, 70.0),  # disabled button_state=3
        ("scenarios_container", "Scenarios", False, 0, 20.0),  # hidden container
        ("additional_content_container", "Additional Content", True, 0, -30.0),
        ("settings_container", "Settings", True, 0, -80.0),
        ("credits_container", "Credits", True, 0, -130.0),
        ("quit_container", "Quit", True, 0, -180.0),
    ]
    sub_containers: list[tuple[str, int]] = []
    settings_btn_ptr = 0
    for cname, label, vis, state, ry in entries:
        cptr = wb.make_container(cname, visible=vis, raw_x=-100.0, raw_y=ry, size_w=200, size_h=40)
        bptr = wb.make_button(text="", visible=True, enabled=True, state=state, raw_x=-100.0, raw_y=ry)
        tptr = wb.make_instant_text(text=label, transparent=True, visible=True)
        wb.set_collection(cptr, "buttonType", [("button", bptr)])
        wb.set_collection(cptr, "instantTextBoxType", [("text", tptr)])
        sub_containers.append((cname, cptr))
        if cname == "settings_container":
            settings_btn_ptr = bptr

    wb.set_collection(buttons, "containerWindowType", sub_containers)
    wb.set_collection(menu, "containerWindowType", [("buttons", buttons)])
    version_txt = wb.make_instant_text(text=version_text, transparent=True, visible=True)
    wb.set_collection(frontend, "containerWindowType", [("menu", menu)])
    wb.set_collection(frontend, "instantTextBoxType", [("version", version_txt)])

    settings = wb.make_container("settings_view", visible=settings_visible)
    back_btn = wb.make_button(text="Back", visible=True, enabled=True, state=0, raw_x=-200.0, raw_y=-200.0)
    apply_btn = wb.make_button(text="Apply", visible=True, enabled=True, state=3, raw_x=10.0, raw_y=-200.0)
    chk = wb.make_checkbox(label="Auto Unpause", checked=True, visible=True, enabled=True)
    edit = wb.make_editbox(text="Search...", read_only=False, visible=True)
    wb.set_collection(settings, "buttonType", [("BackButton", back_btn), ("ApplyButton", apply_btn)])
    wb.set_collection(settings, "checkboxType", [("auto_unpause_value", chk)])
    wb.set_collection(settings, "editBoxType", [("search_box", edit)])

    wb.push_zorder(frontend + 0x38)
    if settings_visible:
        wb.push_zorder(settings + 0x38)
    wb.commit_zorder()
    wb.set_frontend_views({0: frontend, 12: settings})

    refs = {
        "frontend": frontend,
        "settings": settings,
        "settings_btn": settings_btn_ptr,
        "version_txt": version_txt,
        "back_btn": back_btn,
        "apply_btn": apply_btn,
        "chk": chk,
        "edit": edit,
    }
    return (wb, refs)
