"""AST-pure semantic NVDA views (Lotto 10A) for multiplayer/co-op server browser and modal dialogs."""

from __future__ import annotations

import re

from ..i18n import tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .generic_view_builder import clean_inline, clip_kwargs, sort_by_pos
from .models import VirtualItem, VirtualItemKind, VirtualView

_SERVER_ROW_RE = re.compile(r"/servers/(row_\d+)(?:/|$)", re.I)
_INFO_ROW_RE = re.compile(r"/info_list/(row_\d+)(?:/|$)", re.I)

_IGNORED_NAMES: frozenset[str] = frozenset(
    {
        "filter_tags_search",
        "filter_scenarios",
        "version_button",
        "connection_restricted_link",
        "settings_tab",
        "settings_tab_active",
        "hex_bg",
        "empire_header_line",
        "header_line",
        "setting_bg_box",
        "setting_bg_box2",
        "setting_bg_frame",
        "setting_bg_frame2",
        "background",
    }
)

_ACTION_SPECS: tuple[tuple[str, str, str, str], ...] = (
    ("refresh_servers", "refresh", "Scansiona Server", "Refresh Servers"),
    ("host", "host", "Ospita Nuova Partita", "Host New Game"),
    ("host_savegame", "host_savegame", "Ospita Salvataggio", "Host Savegame"),
    ("join_direct", "join_direct", "Partecipa (connessione diretta)", "Direct Join"),
    ("join", "join", "Unisciti", "Join Server"),
    ("back", "back", "Indietro", "Back"),
)

_FILTER_SPECS: tuple[tuple[str, str, str, str], ...] = (
    ("filter_no_password", "no_password", "Senza password", "No password"),
    ("filter_not_full", "not_full", "Non pieno", "Not full"),
    ("filter_mod", "mod", "Stessa MOD", "Same MOD"),
    ("filter_version", "version", "Stessa versione", "Same version"),
    ("filter_coop", "coop", "Consenti cooperativa", "Allow co-op"),
    ("filter_crossplay", "crossplay", "Crossplay", "Crossplay"),
)

_SORT_SPECS: tuple[tuple[str, str, str, str], ...] = (
    ("sort_by_name", "name", "Ordina per nome server", "Sort by server name"),
    ("sort_by_slots", "slots", "Ordina per slot", "Sort by slots"),
    ("sort_by_status", "status", "Ordina per stato", "Sort by status"),
    ("sort_by_password", "password", "Ordina per password", "Sort by password"),
    ("sort_by_version", "version", "Ordina per versione", "Sort by version"),
    ("sort_by_tags", "tags", "Ordina per tag", "Sort by tags"),
    ("sort_by_mod", "mod", "Ordina per MOD", "Sort by MOD"),
    ("sort_by_allow_coop", "allow_coop", "Ordina per cooperativa", "Sort by co-op"),
)


def _is_offscreen(w: RawWidgetNode) -> bool:
    if (w.name or "").lower() in _IGNORED_NAMES:
        return True
    if w.rect is not None and w.rect.client_center is not None:
        pt = w.rect.client_center
        if pt.x < -20 or pt.y < -20:
            return True
    return False


def _pt(w: RawWidgetNode | None):
    return w.rect.client_center if (w is not None and w.rect is not None) else None


def _is_password_item(item: VirtualItem) -> bool:
    iid = (item.item_id or "").lower()
    lbl = (item.label or "").lower()
    return "password" in iid or "password" in lbl


def _mask_password_state(value: str) -> str:
    return tr("impostata", "set") if (value or "").strip() else tr("vuota", "empty")


def _clean_label_colon(text: str) -> str:
    return clean_inline(text).rstrip(":").strip()


def _find_visible(widgets: list[RawWidgetNode], name: str, kind: WidgetKind | None = None) -> RawWidgetNode | None:
    low = name.lower()
    for w in widgets:
        if w.name.lower() == low and (kind is None or w.kind == kind):
            return w
    return None


def _build_server_row_items(
    widgets: list[RawWidgetNode],
    sec_servers: str,
) -> list[VirtualItem]:
    rows: dict[str, list[RawWidgetNode]] = {}
    for w in widgets:
        m = _SERVER_ROW_RE.search(w.container_path or "")
        if m:
            rows.setdefault(m.group(1).lower(), []).append(w)
    if not rows:
        return []
    ordered_keys = sorted(rows.keys(), key=lambda k: int(k.split("_", 1)[1]))
    items: list[VirtualItem] = []
    for idx, rkey in enumerate(ordered_keys, start=1):
        rwidgets = rows[rkey]
        by_name: dict[str, RawWidgetNode] = {rw.name.lower(): rw for rw in rwidgets}
        select_btn = by_name.get("select") or next((rw for rw in rwidgets if rw.kind == WidgetKind.BUTTON), None)
        name_txt = clean_inline(by_name["name"].text) if "name" in by_name else ""
        slots_txt = clean_inline(by_name["slots"].text) if "slots" in by_name else ""
        ver_txt = clean_inline(by_name["version"].text) if "version" in by_name else ""
        tags_txt = clean_inline(by_name["tags"].text) if "tags" in by_name else ""
        mod_txt = clean_inline(by_name["mod"].text) if "mod" in by_name else ""
        coop_txt = clean_inline(by_name["allow_coop"].text) if "allow_coop" in by_name else ""
        status_txt = clean_inline(by_name["status"].text) if "status" in by_name else ""
        has_pwd_icon = "password" in by_name and by_name["password"].visible

        parts: list[str] = [name_txt or tr(f"Server {idx}", f"Server {idx}")]
        if slots_txt:
            parts.append(tr(f"slot {slots_txt}", f"slots {slots_txt}"))
        if status_txt:
            parts.append(status_txt)
        if ver_txt:
            parts.append(ver_txt)
        if mod_txt:
            parts.append(tr(f"mod {mod_txt}", f"mod {mod_txt}"))
        if tags_txt:
            parts.append(tr(f"tag {tags_txt}", f"tags {tags_txt}"))
        if coop_txt:
            parts.append(coop_txt)
        if has_pwd_icon:
            parts.append(tr("con password", "password protected"))

        items.append(
            VirtualItem(
                item_id=f"mp:server:{idx}",
                label=", ".join(parts),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(select_btn.enabled) if select_btn is not None else False,
                checked=None,
                focused=bool(select_btn.focused) if select_btn is not None else False,
                section=sec_servers,
                target_point=_pt(select_btn),
                raw_path=select_btn.container_path if select_btn is not None else f"servers/{rkey}",
                announce_value=False,
                **clip_kwargs(select_btn),
            )
        )
    return items


def build_multiplayer_browser_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build accessible 5-section view for multiplayer_view and multiplayer_coop_view."""
    win = window if window is not None else snapshot.active_window()
    src = (win.source or win.name or "multiplayer_view") if win is not None else "multiplayer_view"
    tpl = (win.template_name or "").lower() if win is not None else ""
    is_coop = "coop" in src.lower() or "matchmaking_coop" in tpl
    view_id = "multiplayer_coop_view" if is_coop else "multiplayer_view"
    visible = [w for w in (win.widgets if win is not None else ()) if w.visible and not _is_offscreen(w)]

    title_node = _find_visible(visible, "matchmaking_title", WidgetKind.TEXT)
    title = clean_inline(title_node.text) if (title_node is not None and title_node.text.strip()) else (
        tr("Cerca Partite Cooperativa", "Co-op Server Browser")
        if is_coop
        else tr("Cerca Partite Multiplayer", "Multiplayer Server Browser")
    )

    version_node = _find_visible(visible, "version", WidgetKind.TEXT)
    no_servers_node = _find_visible(visible, "no_servers", WidgetKind.TEXT)
    player_lbl_node = _find_visible(visible, "player_name_label", WidgetKind.TEXT)

    sec_profile = tr("Profilo e Ricerca", "Profile and Search")
    sec_actions = tr("Azioni Principali", "Main Actions")
    sec_servers = tr("Server Disponibili", "Available Servers")
    sec_filters = tr("Filtri", "Filters")
    sec_sort = tr("Ordinamento Colonne", "Column Sorting")

    server_items = _build_server_row_items(visible, sec_servers)
    sub_parts: list[str] = []
    if version_node is not None and version_node.text.strip():
        sub_parts.append(clean_inline(version_node.text))
    if server_items:
        sub_parts.append(
            tr(f"{len(server_items)} server trovati", f"{len(server_items)} servers found")
        )
    elif no_servers_node is not None and no_servers_node.text.strip():
        sub_parts.append(clean_inline(no_servers_node.text))
    subtitle = ". ".join(sub_parts)

    items: list[VirtualItem] = []

    # 1. Profile and Search
    pn_edit = _find_visible(visible, "playername", WidgetKind.EDITBOX)
    if pn_edit is not None:
        pn_lbl = _clean_label_colon(player_lbl_node.text) if (player_lbl_node is not None and player_lbl_node.text.strip()) else ""
        items.append(
            VirtualItem(
                item_id="mp:edit:playername",
                label=pn_lbl or tr("Nome Giocatore", "Player Name"),
                value=clean_inline(pn_edit.text),
                kind=VirtualItemKind.EDITBOX,
                enabled=pn_edit.enabled,
                checked=None,
                focused=pn_edit.focused,
                section=sec_profile,
                target_point=_pt(pn_edit),
                raw_path=pn_edit.container_path,
            )
        )
    for ename, key, it_lbl, en_lbl in (
        ("filter_name", "filter_name", "Cerca per nome server", "Search by server name"),
        ("filter_tags", "filter_tags", "Cerca per tag", "Search by tags"),
    ):
        ew = _find_visible(visible, ename, WidgetKind.EDITBOX)
        if ew is not None:
            items.append(
                VirtualItem(
                    item_id=f"mp:edit:{key}",
                    label=tr(it_lbl, en_lbl),
                    value=clean_inline(ew.text),
                    kind=VirtualItemKind.EDITBOX,
                    enabled=ew.enabled,
                    checked=None,
                    focused=ew.focused,
                    section=sec_profile,
                    target_point=_pt(ew),
                    raw_path=ew.container_path,
                )
            )

    # 2. Main Actions
    for wname, key, it_lbl, en_lbl in _ACTION_SPECS:
        bw = _find_visible(visible, wname, WidgetKind.BUTTON)
        if bw is not None:
            lbl = clean_inline(bw.text) or tr(it_lbl, en_lbl)
            items.append(
                VirtualItem(
                    item_id=f"mp:action:{key}",
                    label=lbl,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bw.enabled,
                    checked=None,
                    focused=bw.focused,
                    section=sec_actions,
                    target_point=_pt(bw),
                    raw_path=bw.container_path,
                    announce_value=False,
                )
            )

    # 3. Available Servers
    if server_items:
        items.extend(server_items)
    else:
        empty_txt = clean_inline(no_servers_node.text) if (no_servers_node is not None and no_servers_node.text.strip()) else tr("Nessun server trovato.", "No servers found.")
        items.append(
            VirtualItem(
                item_id="mp:info:no_servers",
                label=empty_txt,
                value="",
                kind=VirtualItemKind.TEXT,
                enabled=False,
                checked=None,
                focused=False,
                section=sec_servers,
                target_point=None,
                raw_path=no_servers_node.container_path if no_servers_node is not None else "",
                announce_value=False,
            )
        )

    # 4. Filters
    for cname, key, it_lbl, en_lbl in _FILTER_SPECS:
        cw = _find_visible(visible, cname, WidgetKind.CHECKBOX)
        if cw is not None:
            tw = _find_visible(visible, f"{cname}_title", WidgetKind.TEXT)
            lbl = (
                clean_inline(cw.text)
                or (clean_inline(tw.text) if tw is not None else "")
                or tr(it_lbl, en_lbl)
            )
            items.append(
                VirtualItem(
                    item_id=f"mp:filter:{key}",
                    label=lbl,
                    value="",
                    kind=VirtualItemKind.CHECKBOX,
                    enabled=cw.enabled,
                    checked=cw.checked,
                    focused=cw.focused,
                    section=sec_filters,
                    target_point=_pt(cw),
                    raw_path=cw.container_path,
                )
            )

    # 5. Column Sorting
    for sname, key, it_lbl, en_lbl in _SORT_SPECS:
        sw = _find_visible(visible, sname, WidgetKind.BUTTON)
        if sw is not None:
            raw_lbl = clean_inline(sw.text)
            lbl = tr(f"Ordina per {raw_lbl}", f"Sort by {raw_lbl}") if raw_lbl else tr(it_lbl, en_lbl)
            items.append(
                VirtualItem(
                    item_id=f"mp:sort:{key}",
                    label=lbl,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=sw.enabled,
                    checked=None,
                    focused=sw.focused,
                    section=sec_sort,
                    target_point=_pt(sw),
                    raw_path=sw.container_path,
                    announce_value=False,
                )
            )

    present_sections = tuple(dict.fromkeys(it.section for it in items if it.section))
    return VirtualView(
        view_id=view_id,
        title=title,
        subtitle=subtitle,
        sections=present_sections,
        items=tuple(items),
        escape_closes=True,
        focus_key=view_id,
    )


def build_mp_host_window_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build accessible view for multiplayer host_window modal dialog."""
    win = window if window is not None else snapshot.active_window()
    visible = [w for w in (win.widgets if win is not None else ()) if w.visible and not _is_offscreen(w)]
    title_node = _find_visible(visible, "title", WidgetKind.TEXT)
    title = clean_inline(title_node.text) if (title_node is not None and title_node.text.strip()) else tr("Ospita Partita", "Host Game")

    sec_cfg = tr("Configurazione Server", "Server Configuration")
    sec_act = tr("Azioni", "Actions")
    items: list[VirtualItem] = []

    for ename, title_name, key, it_lbl, en_lbl in (
        ("edit", "edit_title", "name", "Nome Server", "Server Name"),
        ("password", "password_title", "password", "Password", "Password"),
        ("tags", "tags_title", "tags", "Tag", "Tags"),
        ("desc", "desc_title", "desc", "Descrizione", "Description"),
    ):
        ew = _find_visible(visible, ename, WidgetKind.EDITBOX)
        if ew is not None:
            tw = _find_visible(visible, title_name, WidgetKind.TEXT)
            lbl = _clean_label_colon(tw.text) if (tw is not None and tw.text.strip()) else tr(it_lbl, en_lbl)
            items.append(
                VirtualItem(
                    item_id=f"mp_host:edit:{key}",
                    label=lbl,
                    value=clean_inline(ew.text),
                    kind=VirtualItemKind.EDITBOX,
                    enabled=ew.enabled,
                    checked=None,
                    focused=ew.focused,
                    section=sec_cfg,
                    target_point=_pt(ew),
                    raw_path=ew.container_path,
                )
            )

    vis_val = _find_visible(visible, "value", WidgetKind.TEXT)
    vis_prev = _find_visible(visible, "visibility_prev_button", WidgetKind.BUTTON)
    vis_next = _find_visible(visible, "visibility_next_button", WidgetKind.BUTTON)
    if vis_val is not None or vis_prev is not None or vis_next is not None:
        items.append(
            VirtualItem(
                item_id="mp_host:spin:visibility",
                label=tr("Visibilità Server", "Server Visibility"),
                value=clean_inline(vis_val.text) if vis_val is not None else "",
                kind=VirtualItemKind.SPIN_OPTION,
                enabled=bool((vis_prev and vis_prev.enabled) or (vis_next and vis_next.enabled)),
                checked=None,
                focused=False,
                section=sec_cfg,
                target_point=_pt(vis_next or vis_prev),
                prev_point=_pt(vis_prev),
                next_point=_pt(vis_next),
                prev_enabled=bool(vis_prev and vis_prev.enabled),
                next_enabled=bool(vis_next and vis_next.enabled),
                raw_path=(vis_val or vis_next or vis_prev).container_path if (vis_val or vis_next or vis_prev) else "",
            )
        )

    for cname, tname, key, it_lbl, en_lbl in (
        ("allow_coop_checkbox", "allow_coop_title", "allow_coop", "Consenti cooperativa", "Allow co-op"),
        ("filter_crossplay_checkbox", "filter_crossplay_title", "crossplay", "Crossplay", "Crossplay"),
    ):
        cw = _find_visible(visible, cname, WidgetKind.CHECKBOX)
        if cw is not None:
            tw = _find_visible(visible, tname, WidgetKind.TEXT)
            lbl = clean_inline(cw.text) or (clean_inline(tw.text) if tw is not None else "") or tr(it_lbl, en_lbl)
            items.append(
                VirtualItem(
                    item_id=f"mp_host:chk:{key}",
                    label=lbl,
                    value="",
                    kind=VirtualItemKind.CHECKBOX,
                    enabled=cw.enabled,
                    checked=cw.checked,
                    focused=cw.focused,
                    section=sec_cfg,
                    target_point=_pt(cw),
                    raw_path=cw.container_path,
                )
            )

    conn_node = _find_visible(visible, "connection_status", WidgetKind.TEXT)
    if conn_node is not None and conn_node.text.strip():
        items.append(
            VirtualItem(
                item_id="mp_host:info:connection_status",
                label=clean_inline(conn_node.text),
                value="",
                kind=VirtualItemKind.TEXT,
                enabled=False,
                checked=None,
                focused=False,
                section=sec_cfg,
                target_point=None,
                raw_path=conn_node.container_path,
                announce_value=False,
            )
        )

    for bname, key, it_lbl, en_lbl in (
        ("ok_host_button", "ok_host", "Ospita", "Host"),
        ("back_button", "back", "Annulla", "Cancel"),
    ):
        bw = _find_visible(visible, bname, WidgetKind.BUTTON)
        if bw is not None:
            items.append(
                VirtualItem(
                    item_id=f"mp_host:action:{key}",
                    label=clean_inline(bw.text) or tr(it_lbl, en_lbl),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bw.enabled,
                    checked=None,
                    focused=bw.focused,
                    section=sec_act,
                    target_point=_pt(bw),
                    raw_path=bw.container_path,
                    announce_value=False,
                )
            )

    present_sections = tuple(dict.fromkeys(it.section for it in items if it.section))
    return VirtualView(
        view_id="mp_host_window",
        title=title,
        subtitle="",
        sections=present_sections,
        items=tuple(items),
        escape_closes=True,
        focus_key="mp_host_window",
    )


def build_mp_connect_window_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build accessible view for multiplayer connect_window direct-join dialog."""
    win = window if window is not None else snapshot.active_window()
    visible = [w for w in (win.widgets if win is not None else ()) if w.visible and not _is_offscreen(w)]
    title_node = _find_visible(visible, "title", WidgetKind.TEXT)
    title = clean_inline(title_node.text) if (title_node is not None and title_node.text.strip()) else tr("Connessione Diretta al Server", "Direct Join Server")

    sec_data = tr("Dati Connessione", "Connection Details")
    sec_act = tr("Azioni", "Actions")
    items: list[VirtualItem] = []

    info_node = _find_visible(visible, "info_text", WidgetKind.TEXT)
    if info_node is not None and info_node.text.strip():
        items.append(
            VirtualItem(
                item_id="mp_connect:info:text",
                label=clean_inline(info_node.text),
                value="",
                kind=VirtualItemKind.TEXT,
                enabled=False,
                checked=None,
                focused=False,
                section=sec_data,
                target_point=None,
                raw_path=info_node.container_path,
                announce_value=False,
            )
        )

    for ename, tname, key, it_lbl, en_lbl in (
        ("edit", "edit_title", "address", "Indirizzo o ID Server", "Server Address or ID"),
        ("password", "password_title", "password", "Password", "Password"),
    ):
        ew = _find_visible(visible, ename, WidgetKind.EDITBOX)
        if ew is not None:
            tw = _find_visible(visible, tname, WidgetKind.TEXT)
            lbl = _clean_label_colon(tw.text) if (tw is not None and tw.text.strip()) else tr(it_lbl, en_lbl)
            items.append(
                VirtualItem(
                    item_id=f"mp_connect:edit:{key}",
                    label=lbl,
                    value=clean_inline(ew.text),
                    kind=VirtualItemKind.EDITBOX,
                    enabled=ew.enabled,
                    checked=None,
                    focused=ew.focused,
                    section=sec_data,
                    target_point=_pt(ew),
                    raw_path=ew.container_path,
                )
            )

    for bname, key, it_lbl, en_lbl in (
        ("ok_join_button", "ok_join", "Unisciti", "Join"),
        ("back_button", "back", "Annulla", "Cancel"),
    ):
        bw = _find_visible(visible, bname, WidgetKind.BUTTON)
        if bw is not None:
            items.append(
                VirtualItem(
                    item_id=f"mp_connect:action:{key}",
                    label=clean_inline(bw.text) or tr(it_lbl, en_lbl),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bw.enabled,
                    checked=None,
                    focused=bw.focused,
                    section=sec_act,
                    target_point=_pt(bw),
                    raw_path=bw.container_path,
                    announce_value=False,
                )
            )

    present_sections = tuple(dict.fromkeys(it.section for it in items if it.section))
    return VirtualView(
        view_id="mp_connect_window",
        title=title,
        subtitle="",
        sections=present_sections,
        items=tuple(items),
        escape_closes=True,
        focus_key="mp_connect_window",
    )


def build_mp_connecting_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build accessible view for multiplayer_connect_menu status overlay."""
    win = window if window is not None else snapshot.active_window()
    visible = [w for w in (win.widgets if win is not None else ()) if w.visible and not _is_offscreen(w)]
    hot_node = _find_visible(visible, "hot_join_label", WidgetKind.TEXT)
    title = clean_inline(hot_node.text) if (hot_node is not None and hot_node.text.strip()) else tr("Connessione Multiplayer", "Multiplayer Connection")

    sec_status = tr("Stato Connessione", "Connection Status")
    sec_act = tr("Azioni", "Actions")
    items: list[VirtualItem] = []

    if hot_node is not None and hot_node.text.strip():
        items.append(
            VirtualItem(
                item_id="mp_connecting:info:status",
                label=clean_inline(hot_node.text),
                value="",
                kind=VirtualItemKind.TEXT,
                enabled=False,
                checked=None,
                focused=False,
                section=sec_status,
                target_point=None,
                raw_path=hot_node.container_path,
                announce_value=False,
            )
        )

    info_texts = [
        w for w in sorted(visible, key=sort_by_pos)
        if w.kind == WidgetKind.TEXT and w.name.lower() != "hot_join_label" and w.text.strip()
        and (_INFO_ROW_RE.search(w.container_path or "") or True)
    ]
    for idx, tw in enumerate(info_texts, start=1):
        items.append(
            VirtualItem(
                item_id=f"mp_connecting:info:row_{idx}",
                label=clean_inline(tw.text),
                value="",
                kind=VirtualItemKind.TEXT,
                enabled=False,
                checked=None,
                focused=False,
                section=sec_status,
                target_point=None,
                raw_path=tw.container_path,
                announce_value=False,
                **clip_kwargs(tw),
            )
        )

    for bname, key, it_lbl, en_lbl in (
        ("connectivity_help", "help", "Aiuto connessione", "Connectivity Help"),
        ("back", "back", "Indietro", "Back"),
    ):
        bw = _find_visible(visible, bname, WidgetKind.BUTTON)
        if bw is not None:
            items.append(
                VirtualItem(
                    item_id=f"mp_connecting:action:{key}",
                    label=clean_inline(bw.text) or tr(it_lbl, en_lbl),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bw.enabled,
                    checked=None,
                    focused=bw.focused,
                    section=sec_act,
                    target_point=_pt(bw),
                    raw_path=bw.container_path,
                    announce_value=False,
                )
            )

    present_sections = tuple(dict.fromkeys(it.section for it in items if it.section))
    return VirtualView(
        view_id="mp_connecting_window",
        title=title,
        subtitle="",
        sections=present_sections,
        items=tuple(items),
        escape_closes=True,
        focus_key="mp_connecting_window",
    )


def format_multiplayer_summary(view: VirtualView) -> str:
    """Return a concise linear Ctrl+R summary for any MP view, strictly masking passwords."""
    parts: list[str] = [view.title]
    if view.subtitle:
        parts.append(view.subtitle)

    servers = [it for it in view.items if it.item_id.startswith("mp:server:")]
    actions = [it for it in view.items if it.kind == VirtualItemKind.BUTTON and it.enabled and not it.item_id.startswith("mp:server:")]
    checks = [it for it in view.items if it.kind == VirtualItemKind.CHECKBOX]
    edits = [it for it in view.items if it.kind == VirtualItemKind.EDITBOX]

    if servers:
        parts.append(tr(f"{len(servers)} server in elenco", f"{len(servers)} servers listed"))
    if checks:
        active_filters = [c.label for c in checks if c.checked is True]
        if active_filters:
            parts.append(
                tr("Filtri attivi: ", "Active filters: ") + ", ".join(active_filters[:4])
            )
    for ed in edits:
        if _is_password_item(ed):
            parts.append(f"{ed.label}: {_mask_password_state(ed.value)}")
        elif ed.value.strip():
            parts.append(f"{ed.label}: {ed.value.strip().rstrip('.…')}")
    if actions:
        parts.append(
            tr(f"{len(actions)} azioni disponibili", f"{len(actions)} actions available")
        )
    if len(parts) <= 1:
        parts.append(tr(f"{len(view.items)} controlli", f"{len(view.items)} controls"))
    cleaned = [p.strip() for p in parts if p and p.strip()]
    if not cleaned:
        return view.title
    out = cleaned[0]
    for seg in cleaned[1:]:
        sep = " " if out[-1] in ".!?" else ". "
        out = f"{out}{sep}{seg}"
    return out if out[-1] in ".!?" else f"{out}."


__all__ = [
    "build_mp_connect_window_view",
    "build_mp_connecting_view",
    "build_mp_host_window_view",
    "build_multiplayer_browser_view",
    "format_multiplayer_summary",
]
