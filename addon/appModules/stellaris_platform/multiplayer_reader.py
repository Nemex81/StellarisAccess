"""Read-only Z-order discovery and enrichment for Stellaris multiplayer, co-op, lobby, and chat UI."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

try:
    from ..stellaris_core.models import (
        RawWidgetNode,
        ViewportInfo,
        WidgetKind,
        WindowSnapshot,
    )
except ImportError:
    from stellaris_core.models import (
        RawWidgetNode,
        ViewportInfo,
        WidgetKind,
        WindowSnapshot,
    )

from .oldgui_structures import (
    is_valid_user_ptr,
    parse_int,
    read_std_string,
    read_u8,
    read_u64,
)

MP_TYPE_FILES: frozenset[str] = frozenset(
    {
        "interface/multiplayer_view.gui",
        "interface/matchmaking.gui",
        "interface/matchmaking_coop.gui",
        "interface/mp_gamesetup.gui",
        "interface/hotjoin_view.gui",
        "interface/mp_country_settings_view.gui",
        "interface/mp_country_password_view.gui",
        "interface/ingame_mp_lobby.gui",
        "interface/ingamelobby.gui",
        "interface/matchmaking_chat.gui",
        "interface/chat.gui",
    }
)

MP_WINDOW_SOURCES: frozenset[str] = frozenset(
    {
        "multiplayer_view",
        "multiplayer_coop_view",
        "mp_host_window",
        "mp_connect_window",
        "mp_connecting_window",
        "coop_sp_gamesetup",
        "mp_game_setup",
        "mp_game_setup_coop",
        "hotjoin_view",
        "hotjoin_country_selection_view",
        "mp_country_settings_view",
        "mp_country_password_view",
        "ingame_mp_lobby",
        "ingame_lobby_window",
        "matchmaking_chat_window",
        "chat_window",
    }
)

_SOURCE_TO_TYPE_FILE: dict[str, str] = {
    "coop_sp_gamesetup": "interface/coop_sp_gamesetup.gui",
    "mp_game_setup": "interface/mp_gamesetup.gui",
    "mp_game_setup_coop": "interface/mp_gamesetup.gui",
    "hotjoin_view": "interface/hotjoin_view.gui",
    "hotjoin_country_selection_view": "interface/hotjoin_view.gui",
    "mp_country_settings_view": "interface/mp_country_settings_view.gui",
    "mp_country_password_view": "interface/mp_country_password_view.gui",
}

_OVERLAY_FILE_TO_SOURCE: tuple[tuple[str, str], ...] = (
    ("interface/ingame_mp_lobby.gui", "ingame_mp_lobby"),
    ("interface/ingamelobby.gui", "ingame_lobby_window"),
    ("interface/matchmaking_chat.gui", "matchmaking_chat_window"),
    ("interface/chat.gui", "chat_window"),
)

_MULTIPLAYER_MENU_NAMES: frozenset[str] = frozenset(
    {"player_name_label", "playername", "version", "version_button"}
)

_HIDDEN_OR_OFFSCREEN_NAMES: frozenset[str] = frozenset(
    {
        "filter_tags_search",
        "filter_scenarios",
        "version_button",
        "settings_tab",
        "settings_tab_active",
        "connection_restricted_link",
    }
)

_OVERLAY_LIST_NAMES: frozenset[str] = frozenset(
    {"chat", "chatlog", "multiplayer_list", "users", "players", "info_list", "selectable_countries"}
)


def is_mp_window_source(source: str) -> bool:
    """Return True if source identifies a multiplayer/co-op/lobby/chat window."""
    return (source or "").lower() in MP_WINDOW_SOURCES


def _is_offscreen_or_ignored(node: RawWidgetNode) -> bool:
    if (node.name or "").lower() in _HIDDEN_OR_OFFSCREEN_NAMES:
        return True
    if node.rect is not None and node.rect.client_center is not None:
        pt = node.rect.client_center
        if pt.x < -20 or pt.y < -20:
            return True
    return False


def _pair_filter_checkboxes(widgets: list[RawWidgetNode]) -> list[RawWidgetNode]:
    """Attach sibling *_title instantTextBox labels to matchmaking filter checkboxes."""
    titles: dict[str, RawWidgetNode] = {}
    for w in widgets:
        if w.kind == WidgetKind.TEXT and w.name.lower().endswith("_title") and w.text.strip():
            base = w.name.lower()[:-6]
            titles[base] = w
    out: list[RawWidgetNode] = []
    for w in widgets:
        if w.kind == WidgetKind.CHECKBOX:
            title_node = titles.get(w.name.lower())
            if title_node is not None and not w.text.strip():
                out.append(
                    replace(
                        w,
                        text=title_node.text.strip(),
                        paired_text_name=title_node.name,
                    )
                )
                continue
        out.append(w)
    return out


def _read_type_meta(
    reader: Any,
    owner: int,
    go_type_off: int,
    name_off: int,
    file_off: int,
) -> tuple[str, str]:
    tp = read_u64(reader, owner + go_type_off)
    if tp is None or not is_valid_user_ptr(tp):
        return ("", "")
    tname = (read_std_string(reader, tp + name_off, max_len=64) or "").strip()
    tfile = (read_std_string(reader, tp + file_off, max_len=128) or "").strip().replace("\\", "/").lower()
    return (tname, tfile)


def _traverse_listbox(
    provider: Any,
    *,
    owner: int,
    lb_gui_obj_off: int,
    list_path: str,
    gui_ptr: int,
    module_base: int,
    viewport: ViewportInfo | None,
    focused_addr: int,
    zmap: dict[int, int],
    raw_nodes: list[dict[str, Any]] | None,
) -> list[RawWidgetNode]:
    lb_ptr = owner - lb_gui_obj_off
    if not is_valid_user_ptr(lb_ptr):
        return []
    collected: list[RawWidgetNode] = []
    provider._traverse_smooth_listbox_rows(
        list_ptr=lb_ptr,
        list_path=list_path,
        gui_ptr=gui_ptr,
        module_base=module_base,
        viewport=viewport,
        ancestor_visible=True,
        focused_addr=focused_addr,
        zmap=zmap,
        visited=set(),
        depth=1,
        out_widgets=collected,
        raw_nodes=raw_nodes,
        list_cfg_key="listbox",
    )
    return collected


def _read_single_entry(
    provider: Any,
    *,
    owner: int,
    vt: int,
    tname: str,
    win_name: str,
    vt_btn: int,
    vt_txt: int,
    vt_chk: int,
    vt_edit: int,
    chk_off: int,
    gui_ptr: int,
    module_base: int,
    viewport: ViewportInfo | None,
    focused_addr: int,
    zmap: dict[int, int],
) -> RawWidgetNode | None:
    widget_ptr = owner
    kind: WidgetKind | None = None
    if vt == vt_btn:
        kind = WidgetKind.BUTTON
    elif vt == vt_txt:
        kind = WidgetKind.TEXT
    elif vt == vt_chk:
        kind = WidgetKind.CHECKBOX
        widget_ptr = owner - chk_off
    elif vt == vt_edit:
        kind = WidgetKind.EDITBOX
    if kind is None or not is_valid_user_ptr(widget_ptr):
        return None
    node = provider._read_widget_entry(
        widget_ptr=widget_ptr,
        widget_name=tname or kind.value,
        kind=kind,
        gui_ptr=gui_ptr,
        module_base=module_base,
        viewport=viewport,
        ancestor_visible=True,
        focused_addr=focused_addr,
        zmap=zmap,
        container_path=f"{win_name}/{tname or kind.value}",
    )
    if node is None or not node.visible or _is_offscreen_or_ignored(node):
        return None
    return node


def _dedupe_widgets(widgets: list[RawWidgetNode]) -> tuple[RawWidgetNode, ...]:
    seen: set[int] = set()
    out: list[RawWidgetNode] = []
    for w in widgets:
        if w.address in seen:
            continue
        seen.add(w.address)
        out.append(w)
    return tuple(out)


def _max_z(widgets: list[RawWidgetNode], fallback: int = 0) -> int:
    vals = [w.z_index for w in widgets if w.z_index >= 0]
    return max(vals) if vals else fallback


def enrich_multiplayer_windows(
    provider: Any,
    *,
    windows: list[WindowSnapshot],
    ordered_z_owners: list[int],
    owner_vtables: dict[int, int] | None,
    gui_ptr: int,
    module_base: int,
    viewport: ViewportInfo | None,
    focused_addr: int,
    zmap: dict[int, int],
    raw_nodes: list[dict[str, Any]] | None = None,
) -> list[WindowSnapshot]:
    """Enrich multiplayer/co-op browser, modal dialogs, lobbies, and chat from Z-order (read-only)."""
    has_visible_mp = any(w.visible and is_mp_window_source(w.source or w.name) for w in windows)
    if not ordered_z_owners and not has_visible_mp:
        return windows

    reader = provider._reader
    schema = provider._schema
    vts = schema.get("vtables_rva", {})
    vt_btn = module_base + parse_int(vts["CButton"])
    vt_txt = module_base + parse_int(vts["CInstantTextBox"])
    vt_chk = module_base + parse_int(vts.get("CCheckBox_gui_object", "0x278D420"))
    vt_edit = module_base + parse_int(vts.get("CEditBox", "0x278D140"))
    vt_lb_raw = vts.get("CListBox_gui_object", "0x278CC58")
    vt_lb = module_base + parse_int(vt_lb_raw) if vt_lb_raw else 0
    target_vts = {vt_btn, vt_txt, vt_chk, vt_edit} | ({vt_lb} if vt_lb else set())

    go_type_off = parse_int(schema["cgui_object"]["type_ptr"])
    go_vis_off = parse_int(schema["cgui_object"]["visible"])
    type_cfg = schema.get("cgui_object_type", {})
    tt_cfg = schema.get("tooltip", {})
    name_off = parse_int(type_cfg.get("name_offset", schema.get("widgets", {}).get("button_type_name_std_string", "0x48")))
    file_off = parse_int(type_cfg.get("file_offset", tt_cfg.get("type_file_offset", "0x78")))
    chk_off = parse_int(schema["widgets"]["checkbox"]["gui_object_offset"])
    lb_gui_obj_off = parse_int(schema["widgets"].get("listbox", {}).get("gui_object_offset", "0x08"))

    by_file: dict[str, list[tuple[int, int, str, int]]] = {}
    for z_idx, owner in enumerate(ordered_z_owners):
        if not is_valid_user_ptr(owner):
            continue
        vt = owner_vtables.get(owner) if owner_vtables is not None else read_u64(reader, owner)
        if vt not in target_vts:
            continue
        if (read_u8(reader, owner + go_vis_off) or 0) == 0:
            continue
        tname, tfile = _read_type_meta(reader, owner, go_type_off, name_off, file_off)
        if tfile not in MP_TYPE_FILES:
            continue
        by_file.setdefault(tfile, []).append((owner, vt, tname, z_idx))

    if not by_file and not has_visible_mp:
        return windows

    result = list(windows)
    existing_by_source: dict[str, int] = {}
    for i, w in enumerate(result):
        existing_by_source[w.source] = i

    def _upsert(win_snap: WindowSnapshot) -> None:
        idx = existing_by_source.get(win_snap.source)
        if idx is not None:
            result[idx] = win_snap
        else:
            existing_by_source[win_snap.source] = len(result)
            result.append(win_snap)

    # 1. Sub-dialogs hosted in interface/multiplayer_view.gui (Host / Direct Join / Connecting).
    mp_entries = by_file.get("interface/multiplayer_view.gui", [])
    mp_names_vis = {(tname.lower(), vt) for _, vt, tname, _ in mp_entries}
    has_host = ("ok_host_button", vt_btn) in mp_names_vis
    has_connect = ("ok_join_button", vt_btn) in mp_names_vis
    has_connecting = ("hot_join_label", vt_txt) in mp_names_vis
    modal_spec: tuple[str, int] | None = None
    if has_host:
        modal_spec = ("mp_host_window", 0x9F0001)
    elif has_connect:
        modal_spec = ("mp_connect_window", 0x9F0002)
    elif has_connecting:
        modal_spec = ("mp_connecting_window", 0x9F0003)

    if modal_spec is not None:
        m_name, m_addr = modal_spec
        m_widgets: list[RawWidgetNode] = []
        m_list_addrs: set[int] = set()
        if m_name == "mp_connecting_window" and vt_lb:
            for owner, vt, tname, _z in mp_entries:
                if vt == vt_lb and tname.lower() == "info_list":
                    rows = _traverse_listbox(
                        provider,
                        owner=owner,
                        lb_gui_obj_off=lb_gui_obj_off,
                        list_path=f"{m_name}/info_list",
                        gui_ptr=gui_ptr,
                        module_base=module_base,
                        viewport=viewport,
                        focused_addr=focused_addr,
                        zmap=zmap,
                        raw_nodes=raw_nodes,
                    )
                    for rw in rows:
                        if rw.visible and not _is_offscreen_or_ignored(rw):
                            m_widgets.append(rw)
                            m_list_addrs.add(rw.address)
        for owner, vt, tname, _z in mp_entries:
            if vt == vt_lb:
                continue
            low = tname.lower()
            if low in _MULTIPLAYER_MENU_NAMES or low in _HIDDEN_OR_OFFSCREEN_NAMES:
                continue
            node = _read_single_entry(
                provider,
                owner=owner,
                vt=vt,
                tname=tname,
                win_name=m_name,
                vt_btn=vt_btn,
                vt_txt=vt_txt,
                vt_chk=vt_chk,
                vt_edit=vt_edit,
                chk_off=chk_off,
                gui_ptr=gui_ptr,
                module_base=module_base,
                viewport=viewport,
                focused_addr=focused_addr,
                zmap=zmap,
            )
            if node is not None and node.address not in m_list_addrs:
                m_widgets.append(node)
        if m_widgets:
            m_widgets = _pair_filter_checkboxes(m_widgets)
            _upsert(
                WindowSnapshot(
                    name=m_name,
                    template_name="interface/multiplayer_view.gui",
                    address=m_addr,
                    source=m_name,
                    visible=True,
                    enabled=True,
                    active=False,
                    z_index=_max_z(m_widgets, fallback=100),
                    widgets=_dedupe_widgets(m_widgets),
                )
            )

    # 2. Server Browser (matchmaking_coop.gui / matchmaking.gui merged with multiplayer_menu).
    coop_entries = by_file.get("interface/matchmaking_coop.gui", [])
    std_entries = by_file.get("interface/matchmaking.gui", [])
    existing_coop_idx = existing_by_source.get("multiplayer_coop_view")
    existing_std_idx = existing_by_source.get("multiplayer_view")
    coop_vis = existing_coop_idx is not None and result[existing_coop_idx].visible
    std_vis = existing_std_idx is not None and result[existing_std_idx].visible

    if coop_entries or std_entries or coop_vis or std_vis:
        is_coop = bool(coop_entries) or (coop_vis and not std_entries)
        browser_name = "multiplayer_coop_view" if is_coop else "multiplayer_view"
        mm_file = "interface/matchmaking_coop.gui" if is_coop else "interface/matchmaking.gui"
        mm_entries = coop_entries if is_coop else std_entries
        b_widgets: list[RawWidgetNode] = []
        server_addrs: set[int] = set()

        # First traverse CListBox `servers` rows if present.
        if vt_lb:
            for owner, vt, tname, _z in mm_entries:
                if vt == vt_lb and tname.lower() == "servers":
                    rows = _traverse_listbox(
                        provider,
                        owner=owner,
                        lb_gui_obj_off=lb_gui_obj_off,
                        list_path=f"{browser_name}/servers",
                        gui_ptr=gui_ptr,
                        module_base=module_base,
                        viewport=viewport,
                        focused_addr=focused_addr,
                        zmap=zmap,
                        raw_nodes=raw_nodes,
                    )
                    for rw in rows:
                        if rw.visible and not _is_offscreen_or_ignored(rw):
                            b_widgets.append(rw)
                            server_addrs.add(rw.address)

        # Collect flat matchmaking widgets (deduplicating listbox rows and dropping off-screen items).
        for owner, vt, tname, _z in mm_entries:
            if vt == vt_lb:
                continue
            node = _read_single_entry(
                provider,
                owner=owner,
                vt=vt,
                tname=tname,
                win_name=browser_name,
                vt_btn=vt_btn,
                vt_txt=vt_txt,
                vt_chk=vt_chk,
                vt_edit=vt_edit,
                chk_off=chk_off,
                gui_ptr=gui_ptr,
                module_base=module_base,
                viewport=viewport,
                focused_addr=focused_addr,
                zmap=zmap,
            )
            if node is not None and node.address not in server_addrs:
                b_widgets.append(node)

        # Merge visible multiplayer_menu header widgets (player_name_label, playername, version).
        existing_idx = existing_by_source.get(browser_name)
        base_win = result[existing_idx] if existing_idx is not None else None
        if base_win is not None:
            for bw in base_win.widgets:
                if bw.visible and not _is_offscreen_or_ignored(bw):
                    b_widgets.append(bw)
        else:
            for owner, vt, tname, _z in mp_entries:
                if vt == vt_lb or tname.lower() not in _MULTIPLAYER_MENU_NAMES:
                    continue
                node = _read_single_entry(
                    provider,
                    owner=owner,
                    vt=vt,
                    tname=tname,
                    win_name=browser_name,
                    vt_btn=vt_btn,
                    vt_txt=vt_txt,
                    vt_chk=vt_chk,
                    vt_edit=vt_edit,
                    chk_off=chk_off,
                    gui_ptr=gui_ptr,
                    module_base=module_base,
                    viewport=viewport,
                    focused_addr=focused_addr,
                    zmap=zmap,
                )
                if node is not None:
                    b_widgets.append(node)

        if b_widgets:
            b_widgets = _pair_filter_checkboxes(b_widgets)
            base_z = base_win.z_index if base_win is not None else 0
            base_addr = base_win.address if base_win is not None else (0x9F0012 if is_coop else 0x9F0011)
            _upsert(
                WindowSnapshot(
                    name=browser_name,
                    template_name=mm_file if mm_entries else (base_win.template_name if base_win else mm_file),
                    address=base_addr,
                    source=browser_name,
                    visible=True,
                    enabled=True,
                    active=False,
                    z_index=max(base_z, _max_z(b_widgets, fallback=base_z)),
                    widgets=_dedupe_widgets(b_widgets),
                )
            )

    # 3. Overlay lobbies and chats (Lotto 10B).
    for o_file, o_src in _OVERLAY_FILE_TO_SOURCE:
        entries = by_file.get(o_file, [])
        if not entries:
            continue
        existing_idx = existing_by_source.get(o_src)
        if existing_idx is not None and result[existing_idx].visible and result[existing_idx].widgets:
            continue
        o_widgets: list[RawWidgetNode] = []
        o_list_addrs: set[int] = set()
        if vt_lb:
            for owner, vt, tname, _z in entries:
                if vt == vt_lb and tname.lower() in _OVERLAY_LIST_NAMES:
                    rows = _traverse_listbox(
                        provider,
                        owner=owner,
                        lb_gui_obj_off=lb_gui_obj_off,
                        list_path=f"{o_src}/{tname.lower()}",
                        gui_ptr=gui_ptr,
                        module_base=module_base,
                        viewport=viewport,
                        focused_addr=focused_addr,
                        zmap=zmap,
                        raw_nodes=raw_nodes,
                    )
                    for rw in rows:
                        if rw.visible and not _is_offscreen_or_ignored(rw):
                            o_widgets.append(rw)
                            o_list_addrs.add(rw.address)
        for owner, vt, tname, _z in entries:
            if vt == vt_lb:
                continue
            node = _read_single_entry(
                provider,
                owner=owner,
                vt=vt,
                tname=tname,
                win_name=o_src,
                vt_btn=vt_btn,
                vt_txt=vt_txt,
                vt_chk=vt_chk,
                vt_edit=vt_edit,
                chk_off=chk_off,
                gui_ptr=gui_ptr,
                module_base=module_base,
                viewport=viewport,
                focused_addr=focused_addr,
                zmap=zmap,
            )
            if node is not None and node.address not in o_list_addrs:
                o_widgets.append(node)
        if o_widgets:
            o_widgets = _pair_filter_checkboxes(o_widgets)
            base_win = result[existing_idx] if existing_idx is not None else None
            _upsert(
                WindowSnapshot(
                    name=o_src,
                    template_name=o_file,
                    address=base_win.address if base_win is not None else (0x9F0100 + len(o_src)),
                    source=o_src,
                    visible=True,
                    enabled=True,
                    active=False,
                    z_index=max(base_win.z_index if base_win else 0, _max_z(o_widgets, fallback=0)),
                    widgets=_dedupe_widgets(o_widgets),
                )
            )

    # 4. Populate empty visible frontend MP containers strictly by their .gui file (Lotto 10B).
    for i, win in enumerate(result):
        if not win.visible or win.widgets:
            continue
        target_file = _SOURCE_TO_TYPE_FILE.get(win.source, "")
        if not target_file:
            continue
        entries = by_file.get(target_file, [])
        if not entries:
            continue
        f_widgets: list[RawWidgetNode] = []
        f_list_addrs: set[int] = set()
        if vt_lb:
            for owner, vt, tname, _z in entries:
                if vt == vt_lb and tname.lower() in _OVERLAY_LIST_NAMES:
                    rows = _traverse_listbox(
                        provider,
                        owner=owner,
                        lb_gui_obj_off=lb_gui_obj_off,
                        list_path=f"{win.source}/{tname.lower()}",
                        gui_ptr=gui_ptr,
                        module_base=module_base,
                        viewport=viewport,
                        focused_addr=focused_addr,
                        zmap=zmap,
                        raw_nodes=raw_nodes,
                    )
                    for rw in rows:
                        if rw.visible and not _is_offscreen_or_ignored(rw):
                            f_widgets.append(rw)
                            f_list_addrs.add(rw.address)
        for owner, vt, tname, _z in entries:
            if vt == vt_lb:
                continue
            node = _read_single_entry(
                provider,
                owner=owner,
                vt=vt,
                tname=tname,
                win_name=win.source,
                vt_btn=vt_btn,
                vt_txt=vt_txt,
                vt_chk=vt_chk,
                vt_edit=vt_edit,
                chk_off=chk_off,
                gui_ptr=gui_ptr,
                module_base=module_base,
                viewport=viewport,
                focused_addr=focused_addr,
                zmap=zmap,
            )
            if node is not None and node.address not in f_list_addrs:
                f_widgets.append(node)
        if f_widgets:
            f_widgets = _pair_filter_checkboxes(f_widgets)
            result[i] = WindowSnapshot(
                name=win.name,
                template_name=target_file,
                address=win.address,
                source=win.source,
                visible=win.visible,
                enabled=win.enabled,
                active=win.active,
                z_index=max(win.z_index, _max_z(f_widgets, fallback=win.z_index)),
                widgets=_dedupe_widgets(f_widgets),
            )

    return result


__all__ = [
    "MP_TYPE_FILES",
    "MP_WINDOW_SOURCES",
    "enrich_multiplayer_windows",
    "is_mp_window_source",
]
