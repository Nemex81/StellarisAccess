"""Pure binary decoders and fail-closed validators for Clausewitz pdx_oldgui."""

from __future__ import annotations

import json
import math
from pathlib import Path
import struct
from typing import Any

try:
    from ..stellaris_core.models import GuiRect, ViewportInfo
except ImportError:
    from stellaris_core.models import GuiRect, ViewportInfo

from .win32_memory_backend import MAX_USER_ADDR, MIN_USER_ADDR, MemoryReader

DEFAULT_SCHEMA_PATH = Path(__file__).with_name("oldgui_schema.json")


def parse_int(value: int | str) -> int:
    """Parse a JSON integer stored as int or hexadecimal string."""
    if isinstance(value, bool):
        raise ValueError(f"Expected integer or hex string, got bool: {value!r}")
    if isinstance(value, int):
        return value
    return int(str(value).strip(), 0)


def load_oldgui_schema(path: Path | None = None) -> dict[str, Any]:
    """Load and validate the single-source-of-truth pdx_oldgui schema JSON."""
    schema_path = Path(path) if path is not None else DEFAULT_SCHEMA_PATH
    with schema_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("pdx_oldgui schema root must be a JSON object")
    required = (
        "schema_version",
        "process_name",
        "game_version",
        "pe",
        "globals_rva",
        "vtables_rva",
        "clausewitz",
        "cgui",
        "cgui_graphics",
        "cgraphics_object",
        "cgui_object",
        "ccontainer_window",
        "widgets",
        "cfrontend",
        "limits",
    )
    missing = [key for key in required if key not in data]
    if missing:
        raise ValueError(f"pdx_oldgui schema missing keys: {missing}")
    return data


def is_valid_user_ptr(address: int, align: int = 1) -> bool:
    """Validate that an address lies in canonical x64 user-mode space."""
    if not isinstance(address, int):
        return False
    if address < MIN_USER_ADDR or address > MAX_USER_ADDR:
        return False
    if align > 1 and (address % align) != 0:
        return False
    return True


def is_in_rdata(address: int, module_base: int, schema: dict[str, Any]) -> bool:
    """Return True when address points inside the PE .rdata section."""
    if not is_valid_user_ptr(address):
        return False
    pe = schema["pe"]
    rdata_start = module_base + parse_int(pe["rdata_rva"])
    rdata_end = rdata_start + parse_int(pe["rdata_size"])
    return rdata_start <= address < rdata_end


def read_u8(reader: MemoryReader, address: int) -> int | None:
    raw = reader.read_bytes(address, 1)
    return raw[0] if raw is not None else None


def read_i16(reader: MemoryReader, address: int) -> int | None:
    raw = reader.read_bytes(address, 2)
    return struct.unpack("<h", raw)[0] if raw is not None else None


def read_u16(reader: MemoryReader, address: int) -> int | None:
    raw = reader.read_bytes(address, 2)
    return struct.unpack("<H", raw)[0] if raw is not None else None


def read_i32(reader: MemoryReader, address: int) -> int | None:
    raw = reader.read_bytes(address, 4)
    return struct.unpack("<i", raw)[0] if raw is not None else None


def read_u32(reader: MemoryReader, address: int) -> int | None:
    raw = reader.read_bytes(address, 4)
    return struct.unpack("<I", raw)[0] if raw is not None else None


def read_u64(reader: MemoryReader, address: int) -> int | None:
    raw = reader.read_bytes(address, 8)
    return struct.unpack("<Q", raw)[0] if raw is not None else None


def read_f32(reader: MemoryReader, address: int) -> float | None:
    raw = reader.read_bytes(address, 4)
    if raw is None:
        return None
    val = float(struct.unpack("<f", raw)[0])
    if not math.isfinite(val):
        return None
    return val


def validate_pe_header(
    reader: MemoryReader,
    module_base: int,
    schema: dict[str, Any],
) -> tuple[bool, str]:
    """Fail-closed validation against the target PE TimeDateStamp, SizeOfImage, and EP."""
    if not is_valid_user_ptr(module_base):
        return (False, "invalid_module_base")
    dos_magic = reader.read_bytes(module_base, 2)
    if dos_magic != b"MZ":
        return (False, "missing_mz_signature")
    e_lfanew = read_u32(reader, module_base + 0x3C)
    if e_lfanew is None or e_lfanew < 0x40 or e_lfanew > 0x1000:
        return (False, "invalid_e_lfanew")
    pe_header = reader.read_bytes(module_base + e_lfanew, 0x70)
    if pe_header is None or pe_header[:4] != b"PE\x00\x00":
        return (False, "missing_pe_signature")

    time_date_stamp = struct.unpack_from("<I", pe_header, 0x08)[0]
    opt_magic = struct.unpack_from("<H", pe_header, 0x18)[0]
    if opt_magic != 0x20B:
        return (False, f"unexpected_pe_magic:0x{opt_magic:X}")
    entry_point_rva = struct.unpack_from("<I", pe_header, 0x18 + 0x10)[0]
    size_of_image = struct.unpack_from("<I", pe_header, 0x18 + 0x38)[0]

    expected = schema["pe"]
    exp_ts = parse_int(expected["time_date_stamp"])
    exp_size = parse_int(expected["size_of_image"])
    exp_ep = parse_int(expected["entry_point_rva"])

    if time_date_stamp != exp_ts:
        return (
            False,
            f"timestamp_mismatch:got=0x{time_date_stamp:X}:expected=0x{exp_ts:X}",
        )
    if size_of_image != exp_size:
        return (
            False,
            f"size_of_image_mismatch:got=0x{size_of_image:X}:expected=0x{exp_size:X}",
        )
    if entry_point_rva != exp_ep:
        return (
            False,
            f"entry_point_mismatch:got=0x{entry_point_rva:X}:expected=0x{exp_ep:X}",
        )
    return (True, "ok")


def read_std_string(
    reader: MemoryReader,
    address: int,
    max_len: int = 1024,
) -> str | None:
    """Decode an MSVC x64 std::string (inline SSO or heap buffer)."""
    if not is_valid_user_ptr(address):
        return None
    raw = reader.read_bytes(address, 0x20)
    if raw is None:
        return None
    size = struct.unpack_from("<Q", raw, 0x10)[0]
    capacity = struct.unpack_from("<Q", raw, 0x18)[0]
    if size == 0:
        return ""
    if size > capacity or size > max_len or capacity > max_len * 64 + 64:
        return None
    if capacity < 0x10:
        data = raw[:size]
    else:
        heap_ptr = struct.unpack_from("<Q", raw, 0x00)[0]
        if not is_valid_user_ptr(heap_ptr):
            return None
        data = reader.read_bytes(heap_ptr, size)
        if data is None:
            return None
    null_pos = data.find(b"\x00")
    if null_pos != -1:
        data = data[:null_pos]
    return data.decode("utf-8", errors="replace")


def read_std_u32string(
    reader: MemoryReader,
    address: int,
    sso_max: int = 3,
    max_len: int = 1024,
) -> str | None:
    """Decode an MSVC x64 std::basic_string<char32_t> (inline SSO or heap buffer)."""
    if not is_valid_user_ptr(address):
        return None
    raw = reader.read_bytes(address, 0x20)
    if raw is None:
        return None
    size = struct.unpack_from("<Q", raw, 0x10)[0]
    capacity = struct.unpack_from("<Q", raw, 0x18)[0]
    if size == 0:
        return ""
    if size > capacity or size > max_len or capacity > max_len * 64 + 64:
        return None
    byte_len = size * 4
    if capacity <= sso_max:
        data = raw[:byte_len]
    else:
        heap_ptr = struct.unpack_from("<Q", raw, 0x00)[0]
        if not is_valid_user_ptr(heap_ptr):
            return None
        data = reader.read_bytes(heap_ptr, byte_len)
        if data is None:
            return None
    decoded = data.decode("utf-32le", errors="replace")
    null_pos = decoded.find("\x00")
    if null_pos != -1:
        decoded = decoded[:null_pos]
    return decoded


def read_cstring(
    reader: MemoryReader,
    address: int,
    schema: dict[str, Any],
    max_len: int | None = None,
) -> str | None:
    """Decode a Clausewitz CString (std::string at +0x10)."""
    if not is_valid_user_ptr(address):
        return None
    std_offset = parse_int(schema["clausewitz"]["cstring_std_string"])
    limit = int(max_len if max_len is not None else schema["limits"]["max_string_len"])
    return read_std_string(reader, address + std_offset, max_len=limit)


def read_carray_header(
    reader: MemoryReader,
    address: int,
    schema: dict[str, Any],
    max_count: int | None = None,
) -> tuple[int, int, int] | None:
    """Return (data_ptr, capacity, count) when a CArray header passes bounds checks."""
    if not is_valid_user_ptr(address):
        return None
    cw = schema["clausewitz"]
    size = parse_int(cw["carray_size"])
    raw = reader.read_bytes(address, size)
    if raw is None:
        return None
    data_ptr = struct.unpack_from("<Q", raw, parse_int(cw["carray_data_ptr"]))[0]
    capacity = struct.unpack_from("<i", raw, parse_int(cw["carray_capacity"]))[0]
    count = struct.unpack_from("<i", raw, parse_int(cw["carray_count"]))[0]
    limit = int(max_count if max_count is not None else schema["limits"]["max_array_count"])
    if count < 0 or capacity < 0 or count > capacity or count > limit:
        return None
    if capacity > limit * 16 + 64:
        return None
    if count > 0 and not is_valid_user_ptr(data_ptr, align=8):
        return None
    return (data_ptr, capacity, count)


def read_carray_ptrs(
    reader: MemoryReader,
    address: int,
    schema: dict[str, Any],
    max_count: int | None = None,
) -> list[int] | None:
    """Read a CArray<T*> pointer array with strict bounds checks."""
    header = read_carray_header(reader, address, schema, max_count=max_count)
    if header is None:
        return None
    data_ptr, _capacity, count = header
    if count == 0:
        return []
    raw = reader.read_bytes(data_ptr, count * 8)
    if raw is None:
        return None
    return list(struct.unpack_from(f"<{count}Q", raw, 0))


def read_carray_cstrings(
    reader: MemoryReader,
    address: int,
    schema: dict[str, Any],
    max_count: int | None = None,
) -> list[str] | None:
    """Read a CArray<CString> array of 0x30-byte entries."""
    header = read_carray_header(reader, address, schema, max_count=max_count)
    if header is None:
        return None
    data_ptr, _capacity, count = header
    if count == 0:
        return []
    stride = parse_int(schema["clausewitz"]["cstring_size"])
    max_str = int(schema["limits"]["max_string_len"])
    out: list[str] = []
    for index in range(count):
        entry_addr = data_ptr + index * stride
        text = read_cstring(reader, entry_addr, schema, max_len=max_str)
        out.append(text if text is not None else "")
    return out


def read_viewport(
    reader: MemoryReader,
    gfx_ptr: int,
    schema: dict[str, Any],
) -> ViewportInfo | None:
    """Decode logical GUI size, UI scale, and physical viewport from CGuiGraphics."""
    if not is_valid_user_ptr(gfx_ptr):
        return None
    cfg = schema["cgui_graphics"]
    logical_w = read_i32(reader, gfx_ptr + parse_int(cfg["logical_width"]))
    logical_h = read_i32(reader, gfx_ptr + parse_int(cfg["logical_height"]))
    scale_x = read_f32(reader, gfx_ptr + parse_int(cfg["scale_x"]))
    scale_y = read_f32(reader, gfx_ptr + parse_int(cfg["scale_y"]))
    vp_h = read_u32(reader, gfx_ptr + parse_int(cfg["viewport_height"]))
    vp_w = read_u32(reader, gfx_ptr + parse_int(cfg["viewport_width"]))
    vp_off_x = read_u32(reader, gfx_ptr + parse_int(cfg["viewport_offset_x"]))
    vp_off_y = read_u32(reader, gfx_ptr + parse_int(cfg["viewport_offset_y"]))
    if (
        logical_w is None
        or logical_h is None
        or scale_x is None
        or scale_y is None
        or vp_w is None
        or vp_h is None
        or vp_off_x is None
        or vp_off_y is None
    ):
        return None
    if logical_w <= 0 or logical_h <= 0 or vp_w <= 0 or vp_h <= 0:
        return None
    if scale_x <= 0.0 or scale_y <= 0.0:
        return None
    return ViewportInfo(
        logical_width=int(logical_w),
        logical_height=int(logical_h),
        scale_x=float(scale_x),
        scale_y=float(scale_y),
        viewport_width=int(vp_w),
        viewport_height=int(vp_h),
        viewport_offset_x=int(vp_off_x),
        viewport_offset_y=int(vp_off_y),
    )


def read_graphics_node_raw(
    reader: MemoryReader,
    gfx_node_ptr: int,
    schema: dict[str, Any],
) -> dict[str, Any] | None:
    """Read raw Cartesian transform and size fields from a CGraphicsObject."""
    if not is_valid_user_ptr(gfx_node_ptr):
        return None
    go = schema["cgraphics_object"]
    raw_x = read_f32(reader, gfx_node_ptr + parse_int(go["raw_x"]))
    raw_y = read_f32(reader, gfx_node_ptr + parse_int(go["raw_y"]))
    ref_w = read_u16(reader, gfx_node_ptr + parse_int(go["ref_width"]))
    ref_h = read_u16(reader, gfx_node_ptr + parse_int(go["ref_height"]))
    size_w = read_i32(reader, gfx_node_ptr + parse_int(go["size_width"]))
    size_h = read_i32(reader, gfx_node_ptr + parse_int(go["size_height"]))
    if (
        raw_x is None
        or raw_y is None
        or ref_w is None
        or ref_h is None
        or size_w is None
        or size_h is None
    ):
        return None
    return {
        "node_addr": f"0x{gfx_node_ptr:X}",
        "raw_x": raw_x,
        "raw_y": raw_y,
        "ref_w": int(ref_w),
        "ref_h": int(ref_h),
        "size_w": int(size_w),
        "size_h": int(size_h),
    }


def read_sprite_size(
    reader: MemoryReader,
    gfx_node_ptr: int,
    schema: dict[str, Any],
) -> tuple[int, int] | None:
    """Decode CSprite dimensions from CSpriteType (FUN_141e1f320 + FUN_141dee730)."""
    if not is_valid_user_ptr(gfx_node_ptr):
        return None
    go = schema["cgraphics_object"]
    st_cfg = schema.get("csprite_type")
    if not isinstance(st_cfg, dict):
        return None
    sprite_type_ptr = read_u64(reader, gfx_node_ptr + parse_int(go["sprite_type_ptr"]))
    if sprite_type_ptr is None or not is_valid_user_ptr(sprite_type_ptr):
        return None
    scale = read_f32(reader, gfx_node_ptr + parse_int(go["sprite_scale"]))
    if scale is None or not (0.0 < scale < 10.0):
        scale = 1.0

    crop_a = read_u8(reader, sprite_type_ptr + parse_int(st_cfg["crop_flag_a"]))
    crop_b = read_u8(reader, sprite_type_ptr + parse_int(st_cfg["crop_flag_b"]))
    width = 0
    height = 0
    if crop_a and crop_b:
        x1 = read_i16(reader, sprite_type_ptr + parse_int(st_cfg["crop_x1"]))
        y1 = read_i16(reader, sprite_type_ptr + parse_int(st_cfg["crop_y1"]))
        x2 = read_i16(reader, sprite_type_ptr + parse_int(st_cfg["crop_x2"]))
        y2 = read_i16(reader, sprite_type_ptr + parse_int(st_cfg["crop_y2"]))
        if None not in (x1, y1, x2, y2):
            width = int(x2) - int(x1)
            height = int(y2) - int(y1)
    else:
        tex_w = read_i32(reader, sprite_type_ptr + parse_int(st_cfg["tex_width"]))
        tex_h = read_i32(reader, sprite_type_ptr + parse_int(st_cfg["tex_height"]))
        nframes = read_u32(reader, sprite_type_ptr + parse_int(st_cfg["num_frames"]))
        is_vert = read_u8(reader, sprite_type_ptr + parse_int(st_cfg["is_vertical_frames"]))
        if tex_w is None or tex_h is None or tex_w <= 0 or tex_h <= 0:
            return None
        frames = max(1, int(nframes) if nframes is not None else 1)
        if is_vert:
            width = int(tex_w)
            height = int(tex_h) // frames
        else:
            width = int(tex_w) // frames
            height = int(tex_h)

    if width <= 0 or height <= 0:
        return None
    scaled_w = int(round(width * scale))
    scaled_h = int(round(height * scale))
    if scaled_w <= 0 or scaled_h <= 0:
        return None
    return (scaled_w, scaled_h)


def read_cornered_tile_size(
    reader: MemoryReader,
    gfx_node_ptr: int,
    module_base: int,
    schema: dict[str, Any],
) -> tuple[int, int] | None:
    """Decode (width, height) from a CCorneredTileSprite with fail-closed vtable verification."""
    if not is_valid_user_ptr(gfx_node_ptr) or module_base <= 0:
        return None
    vt_cfg = schema.get("vtables_rva")
    go = schema.get("cgraphics_object")
    if not isinstance(vt_cfg, dict) or not isinstance(go, dict):
        return None
    ct_rva = vt_cfg.get("CCorneredTileSprite")
    w_off = go.get("cornered_tile_width")
    h_off = go.get("cornered_tile_height")
    if not ct_rva or not w_off or not h_off:
        return None
    vt = read_u64(reader, gfx_node_ptr)
    if vt != module_base + parse_int(ct_rva):
        return None
    w = read_i32(reader, gfx_node_ptr + parse_int(w_off))
    h = read_i32(reader, gfx_node_ptr + parse_int(h_off))
    if w is None or h is None or not (0 < w <= 4096 and 0 < h <= 4096):
        return None
    return (int(w), int(h))


def compute_widget_rect(
    reader: MemoryReader,
    gfx_node_ptr: int,
    viewport: ViewportInfo | None,
    schema: dict[str, Any],
    override_size: tuple[int, int] | None = None,
    centered_cartesian: bool = True,
    cartesian_top_anchored: bool = False,
) -> GuiRect | None:
    """Convert CGraphicsObject coordinates into top-left GUI rect and client center."""
    raw = read_graphics_node_raw(reader, gfx_node_ptr, schema)
    if raw is None:
        return None
    raw_x = float(raw["raw_x"])
    raw_y = float(raw["raw_y"])
    ref_w = float(raw["ref_w"])
    ref_h = float(raw["ref_h"])
    width = float(override_size[0] if override_size is not None else raw["size_w"])
    height = float(override_size[1] if override_size is not None else raw["size_h"])

    # Root containers may leave ref_width/ref_height zero; fall back to logical GUI dimensions.
    if ref_w <= 0.0 and viewport is not None:
        ref_w = float(viewport.logical_width)
    if ref_h <= 0.0 and viewport is not None:
        ref_h = float(viewport.logical_height)

    if centered_cartesian:
        # Verified on CSprite (FUN_141e06990):
        # top_left_x = raw_x + 0.5 * ref_width
        # top_left_y = -((raw_y - 0.5 * ref_height) + height)
        # On CCorneredTileSprite (cartesian_top_anchored=True), raw_y already marks top edge.
        top_left_x = raw_x + 0.5 * ref_w
        if cartesian_top_anchored:
            top_left_y = -(raw_y - 0.5 * ref_h)
        else:
            top_left_y = -((raw_y - 0.5 * ref_h) + max(0.0, height))
    else:
        # Verified on CBitmapText / CContainerWindow live nodes: top-left GUI origin with Y-up.
        top_left_x = raw_x
        top_left_y = -raw_y

    if not math.isfinite(top_left_x) or not math.isfinite(top_left_y):
        return None

    client_center = None
    if viewport is not None and width > 0.0 and height > 0.0:
        client_center = viewport.project_gui_point(
            top_left_x + width * 0.5,
            top_left_y + height * 0.5,
        )
    return GuiRect(
        x=top_left_x,
        y=top_left_y,
        width=max(0.0, width),
        height=max(0.0, height),
        client_center=client_center,
    )
