"""AST-pure semantic NVDA views (Lotto 10B) for multiplayer lobbies, hotjoin, country setup, and chat."""

from __future__ import annotations

import re

from ..i18n import tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .generic_view_builder import build_structured_items, clean_inline, clip_kwargs, sort_by_pos
from .models import VirtualItem, VirtualItemKind, VirtualView

_IGNORED_LOBBY_NAMES: frozenset[str] = frozenset(
    {
        "settings_tab",
        "settings_tab_active",
        "connection_restricted_link",
        "version_button",
        "hex_bg",
        "empire_header_line",
        "header_line",
        "background",
        "mp_game_setup_background",
        "country_selection_view_background",
        "customization_species_background",
    }
)

_ROW_RE = re.compile(r"/(row_\d+)(?:/|$)", re.I)


def _is_ignored(w: RawWidgetNode) -> bool:
    if (w.name or "").lower() in _IGNORED_LOBBY_NAMES:
        return True
    if w.rect is not None and w.rect.client_center is not None:
        pt = w.rect.client_center
        if pt.x < -20 or pt.y < -20:
            return True
    return False


def _pt(w: RawWidgetNode | None):
    return w.rect.client_center if (w is not None and w.rect is not None) else None


def _find_visible(widgets: list[RawWidgetNode], name: str, kind: WidgetKind | None = None) -> RawWidgetNode | None:
    low = name.lower()
    for w in widgets:
        if w.name.lower() == low and (kind is None or w.kind == kind):
            return w
    return None


def _button_label_for(w: RawWidgetNode) -> str:
    low = w.name.lower()
    txt = clean_inline(w.text)
    if txt:
        return txt
    fallback_map = {
        "kick": ("Espelli giocatore", "Kick player"),
        "button_kick": ("Espelli giocatore", "Kick player"),
        "ban": ("Bandisci giocatore", "Ban player"),
        "button_ban": ("Bandisci giocatore", "Ban player"),
        "copy_id": ("Copia ID Server", "Copy Server ID"),
        "stt_toggle": ("Microfono sintesi vocale", "Voice dictation toggle"),
        "send": ("Invia messaggio", "Send message"),
        "inspect": ("Ispeziona impero", "Inspect empire"),
        "password_button": ("Password impero", "Empire password"),
        "close": ("Chiudi", "Close"),
        "back": ("Indietro", "Back"),
        "back_button": ("Abbandona Partita", "Abandon Game"),
        "start": ("Avvia", "Start"),
        "start_button": ("Avvia", "Start"),
        "quit": ("Esci", "Quit"),
        "whisper": ("Messaggio privato", "Whisper"),
    }
    if low in fallback_map:
        return tr(*fallback_map[low])
    return w.name


def build_mp_game_setup_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build accessible view for mp_game_setup and mp_game_setup_coop pre-game lobbies."""
    win = window if window is not None else snapshot.active_window()
    src = (win.source or win.name or "mp_game_setup") if win is not None else "mp_game_setup"
    is_coop = "coop" in src.lower()
    view_id = "mp_game_setup_coop" if is_coop else "mp_game_setup"
    visible = [w for w in (win.widgets if win is not None else ()) if w.visible and not _is_ignored(w)]

    title_node = _find_visible(visible, "title", WidgetKind.TEXT)
    title = clean_inline(title_node.text) if (title_node is not None and title_node.text.strip()) else (
        tr("Lobby Cooperativa", "Co-op Lobby") if is_coop else tr("Lobby Multiplayer", "Multiplayer Lobby")
    )

    humans_count = _find_visible(visible, "humans_count", WidgetKind.TEXT)
    conn_status = _find_visible(visible, "connection_status", WidgetKind.TEXT)
    version_node = _find_visible(visible, "version", WidgetKind.TEXT)
    sub_parts = [clean_inline(n.text) for n in (humans_count, conn_status, version_node) if n is not None and n.text.strip()]
    subtitle = ". ".join(sub_parts)

    sec_tabs = tr("Schede", "Tabs")
    sec_players = tr("Giocatori", "Players")
    sec_chat = tr("Chat Lobby", "Lobby Chat")
    sec_settings = tr("Impostazioni Galassia", "Galaxy Settings")
    sec_actions = tr("Azioni", "Actions")

    items: list[VirtualItem] = []
    consumed: set[int] = set()

    for tname, key, it_lbl, en_lbl in (
        ("general_settings_tab", "general", "Generali", "General"),
        ("advanced_settings_tab", "advanced", "Avanzate", "Advanced"),
    ):
        tw = _find_visible(visible, tname, WidgetKind.BUTTON)
        if tw is not None:
            consumed.add(tw.address)
            items.append(
                VirtualItem(
                    item_id=f"{view_id}:tab:{key}",
                    label=clean_inline(tw.text) or tr(it_lbl, en_lbl),
                    value="",
                    kind=VirtualItemKind.TAB,
                    enabled=tw.enabled,
                    checked=None,
                    focused=tw.focused,
                    section=sec_tabs,
                    target_point=_pt(tw),
                    raw_path=tw.container_path,
                )
            )

    # Players section (including explicit destructive kick/ban actions).
    for idx, w in enumerate(sorted(visible, key=sort_by_pos), start=1):
        p_low = (w.container_path or "").lower()
        n_low = w.name.lower()
        if "humans_list" in p_low or n_low in (
            "select_design_button",
            "join_empire_button",
            "leave_empire_button",
            "allow_coop_checkbox",
            "password_button",
            "inspect",
            "kick",
            "ban",
        ):
            if n_low in ("humans_label", "humans_count", "allow_coop_text"):
                consumed.add(w.address)
                continue
            consumed.add(w.address)
            if w.kind == WidgetKind.BUTTON:
                items.append(
                    VirtualItem(
                        item_id=f"{view_id}:player:{n_low}:{idx}",
                        label=_button_label_for(w),
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=w.enabled,
                        checked=None,
                        focused=w.focused,
                        section=sec_players,
                        target_point=_pt(w),
                        raw_path=w.container_path,
                        announce_value=False,
                        **clip_kwargs(w),
                    )
                )
            elif w.kind == WidgetKind.CHECKBOX:
                items.append(
                    VirtualItem(
                        item_id=f"{view_id}:player:chk_{n_low}:{idx}",
                        label=clean_inline(w.text) or tr("Consenti cooperativa", "Allow co-op"),
                        value="",
                        kind=VirtualItemKind.CHECKBOX,
                        enabled=w.enabled,
                        checked=w.checked,
                        focused=w.focused,
                        section=sec_players,
                        target_point=_pt(w),
                        raw_path=w.container_path,
                        **clip_kwargs(w),
                    )
                )
            elif w.kind == WidgetKind.TEXT and w.text.strip():
                items.append(
                    VirtualItem(
                        item_id=f"{view_id}:player:txt:{idx}",
                        label=clean_inline(w.text),
                        value="",
                        kind=VirtualItemKind.TEXT,
                        enabled=False,
                        checked=None,
                        focused=False,
                        section=sec_players,
                        target_point=None,
                        raw_path=w.container_path,
                        announce_value=False,
                        **clip_kwargs(w),
                    )
                )

    # Chat section.
    for idx, w in enumerate(sorted(visible, key=sort_by_pos), start=1):
        if w.address in consumed:
            continue
        p_low = (w.container_path or "").lower()
        n_low = w.name.lower()
        if "/chat" in p_low or n_low in ("chat_input", "largefont_chat_input", "send", "stt_toggle"):
            consumed.add(w.address)
            if w.kind == WidgetKind.EDITBOX:
                items.append(
                    VirtualItem(
                        item_id=f"{view_id}:chat:input",
                        label=tr("Messaggio chat", "Chat message"),
                        value=clean_inline(w.text),
                        kind=VirtualItemKind.EDITBOX,
                        enabled=w.enabled,
                        checked=None,
                        focused=w.focused,
                        section=sec_chat,
                        target_point=_pt(w),
                        raw_path=w.container_path,
                    )
                )
            elif w.kind == WidgetKind.BUTTON:
                items.append(
                    VirtualItem(
                        item_id=f"{view_id}:chat:{n_low}:{idx}",
                        label=_button_label_for(w),
                        value="",
                        kind=VirtualItemKind.BUTTON,
                        enabled=w.enabled,
                        checked=None,
                        focused=w.focused,
                        section=sec_chat,
                        target_point=_pt(w),
                        raw_path=w.container_path,
                        announce_value=False,
                        **clip_kwargs(w),
                    )
                )
            elif w.kind == WidgetKind.TEXT and w.text.strip():
                items.append(
                    VirtualItem(
                        item_id=f"{view_id}:chat:msg:{idx}",
                        label=clean_inline(w.text),
                        value="",
                        kind=VirtualItemKind.TEXT,
                        enabled=False,
                        checked=None,
                        focused=False,
                        section=sec_chat,
                        target_point=None,
                        raw_path=w.container_path,
                        announce_value=False,
                        **clip_kwargs(w),
                    )
                )

    # Actions.
    for bname, key, it_lbl, en_lbl in (
        ("start", "start", "Avvia Partita", "Start Game"),
        ("copy_id", "copy_id", "Copia ID Server", "Copy Server ID"),
        ("reset_button", "reset", "Ripristina predefiniti", "Reset defaults"),
        ("back", "back", "Indietro", "Back"),
    ):
        bw = _find_visible(visible, bname, WidgetKind.BUTTON)
        if bw is not None:
            consumed.add(bw.address)
            items.append(
                VirtualItem(
                    item_id=f"{view_id}:action:{key}",
                    label=clean_inline(bw.text) or tr(it_lbl, en_lbl),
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

    # Remaining galaxy settings widgets via generic row-aware builder.
    skip_meta = {n.address for n in (title_node, humans_count, conn_status, version_node) if n is not None}
    remaining = [w for w in visible if w.address not in consumed and w.address not in skip_meta and w.name.lower() != "humans_label"]
    if remaining:
        struct_items = build_structured_items(
            remaining,
            prefix=f"{view_id}:set",
            section_edit=sec_settings,
            section_ctrl=sec_settings,
            section_rows=sec_settings,
            section_text=sec_settings,
        )
        items.extend(struct_items)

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


def build_coop_sp_gamesetup_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build lightweight view for coop_sp_gamesetup container."""
    win = window if window is not None else snapshot.active_window()
    visible = [w for w in (win.widgets if win is not None else ()) if w.visible and not _is_ignored(w)]
    sec_coop = tr("Configurazione Cooperativa", "Co-op Setup")
    items = build_structured_items(
        visible,
        prefix="coop_sp",
        section_edit=sec_coop,
        section_ctrl=sec_coop,
        section_rows=sec_coop,
        section_text=sec_coop,
    )
    if not items:
        items = [
            VirtualItem(
                item_id="coop_sp:info:empty",
                label=tr("Configurazione cooperativa attiva.", "Co-op setup active."),
                value="",
                kind=VirtualItemKind.TEXT,
                enabled=False,
                checked=None,
                focused=False,
                section=tr("Configurazione Cooperativa", "Co-op Setup"),
                target_point=None,
                announce_value=False,
            )
        ]
    present_sections = tuple(dict.fromkeys(it.section for it in items if it.section))
    return VirtualView(
        view_id="coop_sp_gamesetup",
        title=tr("Configurazione Cooperativa", "Co-op Setup"),
        subtitle="",
        sections=present_sections,
        items=tuple(items),
        escape_closes=True,
        focus_key="coop_sp_gamesetup",
    )


def build_hotjoin_country_selection_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build accessible view for hotjoin_country_selection_view and hotjoin_view."""
    win = window if window is not None else snapshot.active_window()
    src = (win.source or win.name or "hotjoin_country_selection_view") if win is not None else "hotjoin_country_selection_view"
    view_id = "hotjoin_view" if src == "hotjoin_view" else "hotjoin_country_selection_view"
    visible = [w for w in (win.widgets if win is not None else ()) if w.visible and not _is_ignored(w)]

    title_node = _find_visible(visible, "country_select_title", WidgetKind.TEXT)
    title = clean_inline(title_node.text) if (title_node is not None and title_node.text.strip()) else tr("Selezione Impero Hotjoin", "Hotjoin Empire Selection")

    sec_countries = tr("Imperi Selezionabili", "Selectable Empires")
    sec_actions = tr("Azioni", "Actions")
    items: list[VirtualItem] = []

    rows: dict[str, list[RawWidgetNode]] = {}
    consumed: set[int] = set()
    for w in visible:
        m = _ROW_RE.search(w.container_path or "")
        if m and "selectable_countries" in (w.container_path or "").lower():
            rows.setdefault(m.group(1).lower(), []).append(w)
            consumed.add(w.address)

    if rows:
        for idx, rkey in enumerate(sorted(rows.keys(), key=lambda k: int(k.split("_", 1)[1])), start=1):
            rws = rows[rkey]
            by_name = {rw.name.lower(): rw for rw in rws}
            btn = by_name.get("background") or next((rw for rw in rws if rw.kind == WidgetKind.BUTTON), None)
            fields = (
                "country_name",
                "label",
                "government",
                "species_name",
                "alliance",
                "coop_capacity",
                "current_player_names",
                "fleet_power",
                "tech_level",
                "systems",
                "colonies",
                "pops",
                "energy",
                "minerals",
                "food",
                "influence",
                "unity",
            )
            parts = [clean_inline(by_name[fn].text) for fn in fields if fn in by_name and by_name[fn].text.strip()]
            lbl = ", ".join(parts) if parts else tr(f"Impero {idx}", f"Empire {idx}")
            items.append(
                VirtualItem(
                    item_id=f"{view_id}:country:{idx}",
                    label=lbl,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(btn.enabled) if btn is not None else False,
                    checked=None,
                    focused=bool(btn.focused) if btn is not None else False,
                    section=sec_countries,
                    target_point=_pt(btn),
                    raw_path=btn.container_path if btn is not None else f"selectable_countries/{rkey}",
                    announce_value=False,
                    **clip_kwargs(btn),
                )
            )

    quit_btn = _find_visible(visible, "quit", WidgetKind.BUTTON)
    if quit_btn is not None:
        consumed.add(quit_btn.address)
        items.append(
            VirtualItem(
                item_id=f"{view_id}:action:quit",
                label=clean_inline(quit_btn.text) or tr("Esci", "Quit"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=quit_btn.enabled,
                checked=None,
                focused=quit_btn.focused,
                section=sec_actions,
                target_point=_pt(quit_btn),
                raw_path=quit_btn.container_path,
                announce_value=False,
            )
        )

    skip = {title_node.address} if title_node is not None else set()
    leftover = [w for w in visible if w.address not in consumed and w.address not in skip]
    if leftover:
        items.extend(
            build_structured_items(
                leftover,
                prefix=f"{view_id}:extra",
                section_edit=sec_countries,
                section_ctrl=sec_countries,
                section_rows=sec_countries,
                section_text=sec_countries,
            )
        )

    present_sections = tuple(dict.fromkeys(it.section for it in items if it.section))
    return VirtualView(
        view_id=view_id,
        title=title,
        subtitle="",
        sections=present_sections,
        items=tuple(items),
        escape_closes=True,
        focus_key=view_id,
    )


def build_mp_country_settings_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build accessible view for mp_country_settings_view dialog."""
    win = window if window is not None else snapshot.active_window()
    visible = [w for w in (win.widgets if win is not None else ()) if w.visible and not _is_ignored(w)]
    title_node = _find_visible(visible, "title", WidgetKind.TEXT)
    title = clean_inline(title_node.text) if (title_node is not None and title_node.text.strip()) else tr("Impostazioni Impero Multiplayer", "Multiplayer Empire Settings")

    sec_cfg = tr("Opzioni Impero", "Empire Options")
    sec_act = tr("Azioni", "Actions")
    items: list[VirtualItem] = []

    for cname, tname, key, it_lbl, en_lbl in (
        ("is_coop_checkbox", "is_coop_title", "is_coop", "Consenti cooperativa", "Allow co-op"),
        ("has_password_checkbox", "has_password_title", "has_password", "Protetto da password", "Password protected"),
    ):
        cw = _find_visible(visible, cname, WidgetKind.CHECKBOX)
        if cw is not None:
            tw = _find_visible(visible, tname, WidgetKind.TEXT)
            lbl = clean_inline(cw.text) or (clean_inline(tw.text) if tw is not None else "") or tr(it_lbl, en_lbl)
            items.append(
                VirtualItem(
                    item_id=f"mp_country_settings:chk:{key}",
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

    pwd = _find_visible(visible, "password", WidgetKind.EDITBOX)
    if pwd is not None:
        items.append(
            VirtualItem(
                item_id="mp_country_settings:edit:password",
                label=tr("Password impero", "Empire password"),
                value=clean_inline(pwd.text),
                kind=VirtualItemKind.EDITBOX,
                enabled=pwd.enabled,
                checked=None,
                focused=pwd.focused,
                section=sec_cfg,
                target_point=_pt(pwd),
                raw_path=pwd.container_path,
            )
        )

    for bname, key, it_lbl, en_lbl in (
        ("ok_button", "ok", "OK", "OK"),
        ("cancel_button", "cancel", "Annulla", "Cancel"),
    ):
        bw = _find_visible(visible, bname, WidgetKind.BUTTON)
        if bw is not None:
            items.append(
                VirtualItem(
                    item_id=f"mp_country_settings:action:{key}",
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
        view_id="mp_country_settings_view",
        title=title,
        subtitle="",
        sections=present_sections,
        items=tuple(items),
        escape_closes=True,
        focus_key="mp_country_settings_view",
    )


def build_mp_country_password_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build accessible view for mp_country_password_view dialog."""
    win = window if window is not None else snapshot.active_window()
    visible = [w for w in (win.widgets if win is not None else ()) if w.visible and not _is_ignored(w)]
    title_node = _find_visible(visible, "title", WidgetKind.TEXT)
    title = clean_inline(title_node.text) if (title_node is not None and title_node.text.strip()) else tr("Password Impero Cooperativa", "Co-op Empire Password")

    sec_data = tr("Accesso Impero", "Empire Access")
    sec_act = tr("Azioni", "Actions")
    items: list[VirtualItem] = []

    info_node = _find_visible(visible, "info_text", WidgetKind.TEXT)
    if info_node is not None and info_node.text.strip():
        items.append(
            VirtualItem(
                item_id="mp_country_password:info:text",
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

    pwd = _find_visible(visible, "password", WidgetKind.EDITBOX)
    if pwd is not None:
        items.append(
            VirtualItem(
                item_id="mp_country_password:edit:password",
                label=tr("Password impero", "Empire password"),
                value=clean_inline(pwd.text),
                kind=VirtualItemKind.EDITBOX,
                enabled=pwd.enabled,
                checked=None,
                focused=pwd.focused,
                section=sec_data,
                target_point=_pt(pwd),
                raw_path=pwd.container_path,
            )
        )

    for bname, key, it_lbl, en_lbl in (
        ("join_button", "join", "Unisciti", "Join"),
        ("cancel_button", "cancel", "Annulla", "Cancel"),
    ):
        bw = _find_visible(visible, bname, WidgetKind.BUTTON)
        if bw is not None:
            items.append(
                VirtualItem(
                    item_id=f"mp_country_password:action:{key}",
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
        view_id="mp_country_password_view",
        title=title,
        subtitle="",
        sections=present_sections,
        items=tuple(items),
        escape_closes=True,
        focus_key="mp_country_password_view",
    )


def build_ingame_mp_lobby_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build accessible view for ingame_mp_lobby and ingame_lobby_window."""
    win = window if window is not None else snapshot.active_window()
    src = (win.source or win.name or "ingame_mp_lobby") if win is not None else "ingame_mp_lobby"
    view_id = "ingame_lobby_window" if src == "ingame_lobby_window" else "ingame_mp_lobby"
    visible = [w for w in (win.widgets if win is not None else ()) if w.visible and not _is_ignored(w)]

    heading = _find_visible(visible, "heading", WidgetKind.TEXT) or _find_visible(visible, "customize_appearance_label", WidgetKind.TEXT)
    title = clean_inline(heading.text) if (heading is not None and heading.text.strip()) else (
        tr("Attesa Giocatori", "Waiting for Players") if view_id == "ingame_lobby_window" else tr("Lobby di Partita", "In-Game Lobby")
    )

    sec_tabs = tr("Schede", "Tabs")
    sec_chat = tr("Chat", "Chat")
    sec_players = tr("Giocatori", "Players")
    sec_actions = tr("Azioni", "Actions")

    items: list[VirtualItem] = []
    consumed: set[int] = set()
    if heading is not None:
        consumed.add(heading.address)

    # Tabs (excluding off-screen settings_tab / settings_tab_active).
    for tname, active_flag, key, it_lbl, en_lbl in (
        ("chat_tab", False, "chat", "Chat", "Chat"),
        ("chat_tab_active", True, "chat", "Chat", "Chat"),
        ("players_tab", False, "players", "Giocatori", "Players"),
        ("players_tab_active", True, "players", "Giocatori", "Players"),
    ):
        tw = _find_visible(visible, tname, WidgetKind.BUTTON)
        if tw is not None:
            consumed.add(tw.address)
            items.append(
                VirtualItem(
                    item_id=f"{view_id}:tab:{key}",
                    label=clean_inline(tw.text) or tr(it_lbl, en_lbl),
                    value="",
                    kind=VirtualItemKind.TAB,
                    enabled=tw.enabled,
                    checked=active_flag,
                    focused=tw.focused,
                    section=sec_tabs,
                    target_point=_pt(tw),
                    raw_path=tw.container_path,
                )
            )

    # Actions (back_button in ingame_lobby_window is "Abandon Game" - destructive!).
    for bname, key, it_lbl, en_lbl in (
        ("start_button", "start", "Avvia", "Start"),
        ("back_button", "abandon", "Abbandona Partita", "Abandon Game"),
        ("close", "close", "Chiudi", "Close"),
    ):
        bw = _find_visible(visible, bname, WidgetKind.BUTTON)
        if bw is not None:
            consumed.add(bw.address)
            items.append(
                VirtualItem(
                    item_id=f"{view_id}:action:{key}",
                    label=clean_inline(bw.text) or tr(it_lbl, en_lbl),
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

    for idx, w in enumerate(sorted(visible, key=sort_by_pos), start=1):
        if w.address in consumed:
            continue
        p_low = (w.container_path or "").lower()
        n_low = w.name.lower()
        is_player_item = any(tok in p_low for tok in ("/players/", "/multiplayer_list/")) or n_low in ("kick", "ban", "button_kick", "button_ban")
        sec = sec_players if is_player_item else sec_chat
        consumed.add(w.address)
        if w.kind == WidgetKind.EDITBOX:
            items.append(
                VirtualItem(
                    item_id=f"{view_id}:chat:input",
                    label=tr("Messaggio chat", "Chat message"),
                    value=clean_inline(w.text),
                    kind=VirtualItemKind.EDITBOX,
                    enabled=w.enabled,
                    checked=None,
                    focused=w.focused,
                    section=sec_chat,
                    target_point=_pt(w),
                    raw_path=w.container_path,
                )
            )
        elif w.kind == WidgetKind.BUTTON:
            items.append(
                VirtualItem(
                    item_id=f"{view_id}:{n_low}:{idx}",
                    label=_button_label_for(w),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=w.enabled,
                    checked=None,
                    focused=w.focused,
                    section=sec,
                    target_point=_pt(w),
                    raw_path=w.container_path,
                    announce_value=False,
                    **clip_kwargs(w),
                )
            )
        elif w.kind == WidgetKind.TEXT and w.text.strip():
            items.append(
                VirtualItem(
                    item_id=f"{view_id}:txt:{idx}",
                    label=clean_inline(w.text),
                    value="",
                    kind=VirtualItemKind.TEXT,
                    enabled=False,
                    checked=None,
                    focused=False,
                    section=sec,
                    target_point=None,
                    raw_path=w.container_path,
                    announce_value=False,
                    **clip_kwargs(w),
                )
            )

    present_sections = tuple(dict.fromkeys(it.section for it in items if it.section))
    return VirtualView(
        view_id=view_id,
        title=title,
        subtitle="",
        sections=present_sections,
        items=tuple(items),
        escape_closes=True,
        focus_key=view_id,
    )


def build_mp_chat_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build accessible view for matchmaking_chat_window and chat_window."""
    win = window if window is not None else snapshot.active_window()
    src = (win.source or win.name or "chat_window") if win is not None else "chat_window"
    view_id = "matchmaking_chat_window" if src == "matchmaking_chat_window" else "chat_window"
    visible = [w for w in (win.widgets if win is not None else ()) if w.visible and not _is_ignored(w)]

    sec_messages = tr("Messaggi", "Messages")
    sec_input = tr("Composizione", "Compose")
    sec_users = tr("Utenti", "Users")
    sec_actions = tr("Azioni", "Actions")

    items: list[VirtualItem] = []
    for idx, w in enumerate(sorted(visible, key=sort_by_pos), start=1):
        n_low = w.name.lower()
        p_low = (w.container_path or "").lower()
        if w.kind == WidgetKind.EDITBOX:
            items.append(
                VirtualItem(
                    item_id=f"{view_id}:edit:{n_low}",
                    label=tr("Messaggio chat", "Chat message"),
                    value=clean_inline(w.text),
                    kind=VirtualItemKind.EDITBOX,
                    enabled=w.enabled,
                    checked=None,
                    focused=w.focused,
                    section=sec_input,
                    target_point=_pt(w),
                    raw_path=w.container_path,
                )
            )
        elif w.kind == WidgetKind.BUTTON and n_low == "close":
            items.append(
                VirtualItem(
                    item_id=f"{view_id}:action:close",
                    label=tr("Chiudi Chat", "Close Chat"),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=w.enabled,
                    checked=None,
                    focused=w.focused,
                    section=sec_actions,
                    target_point=_pt(w),
                    raw_path=w.container_path,
                    announce_value=False,
                )
            )
        elif w.kind == WidgetKind.BUTTON:
            sec = sec_users if ("/users/" in p_low or n_low in ("whisper", "kick", "country_icon")) else sec_messages
            items.append(
                VirtualItem(
                    item_id=f"{view_id}:btn:{n_low}:{idx}",
                    label=_button_label_for(w),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=w.enabled,
                    checked=None,
                    focused=w.focused,
                    section=sec,
                    target_point=_pt(w),
                    raw_path=w.container_path,
                    announce_value=False,
                    **clip_kwargs(w),
                )
            )
        elif w.kind == WidgetKind.TEXT and w.text.strip():
            sec = sec_users if "/users/" in p_low else sec_messages
            items.append(
                VirtualItem(
                    item_id=f"{view_id}:txt:{idx}",
                    label=clean_inline(w.text),
                    value="",
                    kind=VirtualItemKind.TEXT,
                    enabled=False,
                    checked=None,
                    focused=False,
                    section=sec,
                    target_point=None,
                    raw_path=w.container_path,
                    announce_value=False,
                    **clip_kwargs(w),
                )
            )

    title = tr("Chat Matchmaking", "Matchmaking Chat") if view_id == "matchmaking_chat_window" else tr("Chat", "Chat")
    present_sections = tuple(dict.fromkeys(it.section for it in items if it.section))
    return VirtualView(
        view_id=view_id,
        title=title,
        subtitle="",
        sections=present_sections,
        items=tuple(items),
        escape_closes=True,
        focus_key=view_id,
    )


__all__ = [
    "build_coop_sp_gamesetup_view",
    "build_hotjoin_country_selection_view",
    "build_ingame_mp_lobby_view",
    "build_mp_chat_view",
    "build_mp_country_password_view",
    "build_mp_country_settings_view",
    "build_mp_game_setup_view",
]
