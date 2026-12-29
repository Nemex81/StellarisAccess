"""Read-only HUD notification (CMessage / message_icon_button) reader for Stellaris 4.6.2."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Any, Iterable

from .oldgui_structures import (
    is_valid_user_ptr,
    parse_int,
    read_std_string,
    read_u32,
    read_u64,
)

_MSG_BLOCK_RE = re.compile(r"^\s*message_type\s*=\s*\{([^}]+)\}", re.M)
_KEY_RE = re.compile(r'^\s*key\s*=\s*"([^"]+)"', re.M)
_ICON_RE = re.compile(r'^\s*icon\s*=\s*"([^"]+)"', re.M)
_NAME_RE = re.compile(r'^\s*name\s*=\s*"([^"]+)"', re.M)
_RAW_LOC_KEY_RE = re.compile(r"^[A-Za-z0-9_.\-]+$")
_CLICK_HINT_TOKEN_RE = re.compile(r"\$(?:LEFT|RIGHT)?_?CLICK_[A-Za-z0-9_.\-|]+\$")
_UNRESOLVED_SCOPE_RE = re.compile(r"\[[A-Za-z_][A-Za-z0-9_.]*\]")


def _is_raw_loc_key(text: str) -> bool:
    """Return True if text looks like an unresolved Paradox localisation key."""
    s = (text or "").strip()
    if not s or any(ch.isspace() for ch in s):
        return False
    if not _RAW_LOC_KEY_RE.match(s):
        return False
    if not any("a" <= ch.lower() <= "z" for ch in s):
        return False
    if "_" in s:
        return True
    parts = s.split(".")
    return len(parts) >= 2 and all(len(p) >= 2 for p in parts)

_DEFAULT_MSG_CFG: dict[str, Any] = {
    "button_observer_head": "0xe8",
    "button_observer_count": "0xf8",
    "observer_delegate_ptr": "0x00",
    "observer_next_ptr": "0x10",
    "delegate_offset": "0xc08",
    "window_ptr": "0xc00",
    "type_ptr": "0x18",
    "desc_key_std_string": "0x30",
    "vars1_ptr": "0x58",
    "vars1_count": "0x64",
    "vars2_ptr": "0x70",
    "vars2_count": "0x7c",
    "var_stride": "0x68",
    "var_str_a_std_string": "0x18",
    "var_str_b_std_string": "0x48",
    "extra_text_std_string": "0xa30",
    "type_title_key_std_string": "0xf8",
    "type_name_std_string": "0x80",
    "type_key_std_string": "0x20",
    "type_icon_std_string": "0xc0",
    "max_observers": 8,
    "max_vars": 16,
    "max_sibling_scan": 4,
}


@dataclass(frozen=True)
class HudMessageData:
    """Extracted read-only notification metadata from a validated CMessage instance."""

    title_keys: tuple[str, ...] = ()
    desc_key: str = ""
    var_pairs: tuple[tuple[str, str], ...] = ()
    extra_text: str = ""
    icon_sprite: str = ""


def _msg_cfg(schema: dict[str, Any] | None) -> dict[str, Any]:
    if not schema:
        return _DEFAULT_MSG_CFG
    custom = schema.get("widgets", {}).get("hud_message")
    if isinstance(custom, dict):
        merged = dict(_DEFAULT_MSG_CFG)
        merged.update(custom)
        return merged
    return _DEFAULT_MSG_CFG


def _clean_str(val: str | None) -> str:
    return (val or "").strip()


def load_message_types_index(
    loc_dirs: Iterable[Path],
    exe_path: str = "",
) -> tuple[dict[str, str], dict[str, str]]:
    """Parse common/message_types/*.txt into (type_key->title_key, icon_sprite->title_key)."""
    type_titles: dict[str, str] = {}
    icon_candidates: dict[str, list[str]] = {}
    roots: list[Path] = []
    seen_roots: set[str] = set()

    def _add_root(candidate: Path) -> None:
        key = str(candidate).lower()
        if key not in seen_roots and candidate.is_dir():
            seen_roots.add(key)
            roots.append(candidate)

    for loc_dir in loc_dirs:
        p = Path(loc_dir)
        _add_root(p.parent / "common" / "message_types")
        if p.name.lower() != "localisation":
            _add_root(p / "common" / "message_types")
    if exe_path:
        _add_root(Path(exe_path).resolve().parent / "common" / "message_types")

    for mt_dir in roots:
        try:
            files = sorted(mt_dir.glob("*.txt"))
        except OSError:
            continue
        for fpath in files:
            try:
                text = fpath.read_text(encoding="utf-8-sig", errors="ignore")
            except OSError:
                continue
            for m in _MSG_BLOCK_RE.finditer(text):
                blk = m.group(1)
                km = _KEY_RE.search(blk)
                if not km:
                    continue
                mkey = km.group(1).strip()
                im = _ICON_RE.search(blk)
                nm = _NAME_RE.search(blk)
                icon = im.group(1).strip() if im else ""
                name_key = nm.group(1).strip() if nm else ""
                # Paradox convention: explicit `name`, otherwise MESSAGE_<key>_TITLE
                title_key = name_key or f"MESSAGE_{mkey}_TITLE"
                if mkey and mkey not in type_titles:
                    type_titles[mkey] = title_key
                if icon:
                    icon_candidates.setdefault(icon, [])
                    if title_key not in icon_candidates[icon]:
                        icon_candidates[icon].append(title_key)

    # Prefer 1:1 unique icons; for shared icons keep the first declared title key
    icon_titles: dict[str, str] = {
        icon: cands[0] for icon, cands in icon_candidates.items() if cands
    }
    return type_titles, icon_titles


def find_cmessage_for_button(
    reader: Any,
    button_ptr: int,
    parent_win: int,
    cfg: dict[str, Any] | None = None,
) -> int | None:
    """Locate the owning CMessage* from CButton's +0xd8 observer list with fail-closed validation."""
    if not is_valid_user_ptr(button_ptr) or not is_valid_user_ptr(parent_win):
        return None
    c = cfg if cfg is not None else _DEFAULT_MSG_CFG
    head_off = parse_int(c["button_observer_head"])
    count_off = parse_int(c["button_observer_count"])
    del_ptr_off = parse_int(c["observer_delegate_ptr"])
    next_off = parse_int(c["observer_next_ptr"])
    delegate_off = parse_int(c["delegate_offset"])
    window_off = parse_int(c["window_ptr"])
    max_obs = max(1, min(16, int(c.get("max_observers", 8))))

    count = read_u32(reader, button_ptr + count_off)
    if count is None or count <= 0:
        return None
    node = read_u64(reader, button_ptr + head_off)
    if node is None or not is_valid_user_ptr(node):
        return None

    limit = min(count, max_obs)
    seen: set[int] = set()
    for _ in range(limit):
        if not is_valid_user_ptr(node) or node in seen:
            break
        seen.add(node)
        delegate = read_u64(reader, node + del_ptr_off)
        if delegate is not None and is_valid_user_ptr(delegate) and delegate > delegate_off:
            cand = delegate - delegate_off
            if is_valid_user_ptr(cand):
                owner_win = read_u64(reader, cand + window_off)
                if owner_win == parent_win:
                    return cand
                # Verified on Stellaris 4.6.2 (0x1403c05ca): CButton+0x28 can store
                # CMessage's embedded base (cmsg + 0x08) while cmsg + 0xc00 holds CWindow*.
                if cand + 0x08 == parent_win and owner_win is not None and is_valid_user_ptr(owner_win):
                    return cand
        nxt = read_u64(reader, node + next_off)
        if nxt is None or not is_valid_user_ptr(nxt):
            break
        node = nxt
    return None


def _read_var_array(
    reader: Any,
    cmsg_ptr: int,
    ptr_off: int,
    cnt_off: int,
    stride: int,
    str_a_off: int,
    str_b_off: int,
    max_vars: int,
    max_len: int,
) -> list[tuple[str, str]]:
    count = read_u32(reader, cmsg_ptr + cnt_off)
    if count is None or count <= 0:
        return []
    arr_ptr = read_u64(reader, cmsg_ptr + ptr_off)
    if arr_ptr is None or not is_valid_user_ptr(arr_ptr):
        return []
    pairs: list[tuple[str, str]] = []
    limit = min(count, max_vars)
    str_cap = min(160, max_len)
    for i in range(limit):
        elem = arr_ptr + i * stride
        if not is_valid_user_ptr(elem):
            break
        sa = _clean_str(read_std_string(reader, elem + str_a_off, max_len=str_cap))
        sb = _clean_str(read_std_string(reader, elem + str_b_off, max_len=str_cap))
        if sa or sb:
            pairs.append((sa, sb))
    return pairs


def read_cmessage_data(
    reader: Any,
    cmsg_ptr: int,
    cfg: dict[str, Any] | None = None,
    max_len: int = 256,
) -> HudMessageData:
    """Read title keys, description key, substitution variables, extra text, and icon from CMessage*."""
    if not is_valid_user_ptr(cmsg_ptr):
        return HudMessageData()
    c = cfg if cfg is not None else _DEFAULT_MSG_CFG
    type_off = parse_int(c["type_ptr"])
    desc_off = parse_int(c["desc_key_std_string"])
    extra_off = parse_int(c["extra_text_std_string"])
    t_title_off = parse_int(c["type_title_key_std_string"])
    t_name_off = parse_int(c["type_name_std_string"])
    t_key_off = parse_int(c["type_key_std_string"])
    t_icon_off = parse_int(c["type_icon_std_string"])
    stride = parse_int(c["var_stride"])
    str_a_off = parse_int(c["var_str_a_std_string"])
    str_b_off = parse_int(c["var_str_b_std_string"])
    max_vars = max(1, min(32, int(c.get("max_vars", 16))))
    key_cap = min(128, max_len)

    title_keys: list[str] = []
    icon_sprite = ""
    mtype = read_u64(reader, cmsg_ptr + type_off)
    if mtype is not None and is_valid_user_ptr(mtype):
        for off in (t_title_off, t_name_off, t_key_off):
            val = _clean_str(read_std_string(reader, mtype + off, max_len=key_cap))
            if val and val not in title_keys:
                title_keys.append(val)
        icon_sprite = _clean_str(read_std_string(reader, mtype + t_icon_off, max_len=key_cap))

    desc_key = _clean_str(read_std_string(reader, cmsg_ptr + desc_off, max_len=min(256, max_len)))
    extra_text = _clean_str(read_std_string(reader, cmsg_ptr + extra_off, max_len=min(320, max_len)))

    var_pairs: list[tuple[str, str]] = []
    for p_key, c_key in (("vars1_ptr", "vars1_count"), ("vars2_ptr", "vars2_count")):
        var_pairs.extend(
            _read_var_array(
                reader,
                cmsg_ptr,
                parse_int(c[p_key]),
                parse_int(c[c_key]),
                stride,
                str_a_off,
                str_b_off,
                max_vars,
                max_len,
            )
        )

    return HudMessageData(
        title_keys=tuple(title_keys),
        desc_key=desc_key,
        var_pairs=tuple(var_pairs),
        extra_text=extra_text,
        icon_sprite=icon_sprite,
    )


def read_sibling_message_icon_sprite(
    reader: Any,
    ordered_z_owners: list[int],
    idx: int,
    parent_win: int,
    schema: dict[str, Any],
) -> str:
    """Scan up to 4 following Z-order owners for the sibling message_icon GFX_message_* sprite."""
    cfg = _msg_cfg(schema)
    max_scan = max(1, min(8, int(cfg.get("max_sibling_scan", 4))))
    go_type_off = parse_int(schema["cgui_object"]["type_ptr"])
    type_name_off = parse_int(schema["widgets"].get("button_type_name_std_string", "0x48"))
    owner_off = parse_int(schema["widgets"].get("button_owner_obj", "0x28"))
    sprite_ptr_off = parse_int(schema["cgraphics_object"]["sprite_type_ptr"])

    upper = min(len(ordered_z_owners), idx + 1 + max_scan)
    for j in range(idx + 1, upper):
        cand = ordered_z_owners[j]
        if not is_valid_user_ptr(cand):
            continue
        if is_valid_user_ptr(parent_win):
            cand_parent = read_u64(reader, cand + owner_off)
            if cand_parent is not None and is_valid_user_ptr(cand_parent) and cand_parent != parent_win:
                continue
        tp = read_u64(reader, cand + go_type_off)
        if tp is None or not is_valid_user_ptr(tp):
            continue
        tname = read_std_string(reader, tp + type_name_off, max_len=64)
        if tname != "message_icon":
            continue
        gfx_node = read_u64(reader, cand + 0x188)
        if gfx_node is None or not is_valid_user_ptr(gfx_node):
            continue
        sp_ptr = read_u64(reader, gfx_node + sprite_ptr_off)
        if sp_ptr is None or not is_valid_user_ptr(sp_ptr):
            continue
        sp_name = _clean_str(read_std_string(reader, sp_ptr + 0x18, max_len=96))
        if sp_name:
            return sp_name
    return ""


def read_hud_message_label(
    reader: Any,
    button_ptr: int,
    ordered_z_owners: list[int],
    idx: int,
    schema: dict[str, Any],
    loc: Any,
    fallback_index: int,
) -> str:
    """Resolve a live message_icon_button label via Tier-1 CMessage*, Tier-2 icon sprite, Tier-3 fallback."""
    cfg = _msg_cfg(schema)
    owner_off = parse_int(schema["widgets"].get("button_owner_obj", "0x28"))
    max_len = int(schema.get("limits", {}).get("max_string_len", 256))
    parent_win = read_u64(reader, button_ptr + owner_off) or 0

    # Tier 1: validated CMessage* via CButton +0xd8 observer list
    cmsg_ptr = find_cmessage_for_button(reader, button_ptr, parent_win, cfg)
    if cmsg_ptr is not None:
        data = read_cmessage_data(reader, cmsg_ptr, cfg, max_len=max_len)
        label = loc.format_hud_message(
            title_keys=data.title_keys,
            desc_key=data.desc_key,
            var_pairs=data.var_pairs,
            extra_text=data.extra_text,
            icon_sprite=data.icon_sprite,
        )
        if label:
            return label

    # Tier 2: sibling message_icon GFX_message_* sprite in Z-order
    sprite = read_sibling_message_icon_sprite(reader, ordered_z_owners, idx, parent_win, schema)
    if sprite:
        label = loc.resolve_message_sprite(sprite)
        if label:
            return label

    # Tier 3: explicit fallback
    try:
        from ..stellaris_core.i18n import tr as _tr
    except ImportError:
        from stellaris_core.i18n import tr as _tr
    return _tr(f"Notifica {fallback_index}", f"Notification {fallback_index}")


def substitute_message_vars(
    template: str,
    var_pairs: Iterable[tuple[str, str]],
    entries: dict[str, str],
    normalize_fn: Any,
    var_pattern: re.Pattern[str],
) -> str:
    """Substitute Paradox $VAR$, $VAR|fmt$, and [Scope.GetX] tokens safely in notification templates."""
    if ("$" not in template and "[" not in template) or not var_pairs:
        return template
    var_map: dict[str, str] = {}
    for sa, sb in var_pairs:
        a, b = str(sa or "").strip(), str(sb or "").strip()
        if not (a and b):
            continue
        if a.startswith("[") and a in template:
            template = template.replace(a, b)
        elif b.startswith("[") and b in template:
            template = template.replace(b, a)
        elif f"${a}$" in template or f"${a}|" in template:
            var_map[a] = b
        elif f"${b}$" in template or f"${b}|" in template:
            var_map[b] = a
        else:
            var_map.setdefault(a, b)
    if not var_map or "$" not in template:
        return template

    def _repl(match: re.Match[str]) -> str:
        tok = match.group(1)
        val = var_map.get(tok)
        if val is None:
            return match.group(0)
        resolved = entries.get(val)
        return normalize_fn(resolved) if resolved else val

    return var_pattern.sub(_repl, template)


def format_hud_message_text(
    *,
    loc: Any,
    title_keys: Iterable[str],
    desc_key: str,
    var_pairs: Iterable[tuple[str, str]],
    extra_text: str,
    icon_sprite: str,
    fallback_map: dict[str, str],
    var_pattern: re.Pattern[str],
) -> str:
    """Format a live CMessage notification into concise single-line NVDA speech text."""
    pairs = tuple(var_pairs)
    entries = loc._entries
    norm = loc._normalize_text
    title = ""
    for tk in title_keys:
        cand = loc._lookup_message_title_key(tk)
        if cand:
            title = cand
            break
    if not title and icon_sprite:
        title = loc.resolve_message_sprite(icon_sprite)
    if not title:
        for tk in title_keys:
            upper = str(tk or "").strip().upper()
            if upper in fallback_map:
                title = fallback_map[upper]
                break
    if title:
        title = _CLICK_HINT_TOKEN_RE.sub("", title)
        title = norm(substitute_message_vars(title, pairs, entries, norm, var_pattern))
        title = norm(_CLICK_HINT_TOKEN_RE.sub("", title))

    desc = ""
    dk = str(desc_key or "").strip()
    if dk:
        raw_desc = entries.get(dk)
        if raw_desc is not None:
            cleaned_desc = _CLICK_HINT_TOKEN_RE.sub("", raw_desc)
            desc = norm(substitute_message_vars(cleaned_desc, pairs, entries, norm, var_pattern))
        elif not _is_raw_loc_key(dk):
            cleaned_desc = _CLICK_HINT_TOKEN_RE.sub("", dk)
            desc = norm(substitute_message_vars(cleaned_desc, pairs, entries, norm, var_pattern))
    if desc:
        desc = norm(_CLICK_HINT_TOKEN_RE.sub("", desc))
        if var_pattern.search(desc) or _UNRESOLVED_SCOPE_RE.search(desc):
            desc = ""

    extra = norm(extra_text) if extra_text else ""
    if extra and (
        _is_raw_loc_key(extra)
        or var_pattern.search(extra)
        or _UNRESOLVED_SCOPE_RE.search(extra)
    ):
        extra = ""
    if extra and extra.lower() not in (title.lower(), desc.lower()):
        desc = f"{desc} {extra}".strip() if desc else extra
    if desc and title and desc.lower() == title.lower():
        desc = ""
    if len(desc) > 180:
        cut = desc[:177].rsplit(" ", 1)[0].rstrip(",;:")
        desc = (cut or desc[:177]) + "..."
    out = f"{title}: {desc}" if (title and desc) else (title or desc)
    return out[:-1] if (out.endswith(".") and not out.endswith("...")) else out
