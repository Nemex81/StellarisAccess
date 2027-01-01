"""Tests for Fase 9 (Lotto 10A + 10B): multiplayer, co-op server browser, lobbies, and chat."""

from __future__ import annotations

import ast
import json
from pathlib import Path
import sys
import unittest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_ADDON_DIR = _REPO_ROOT / "addon"
_APP_MODULES = _ADDON_DIR / "appModules"
if str(_APP_MODULES) not in sys.path:
    sys.path.insert(0, str(_APP_MODULES))

from stellaris_core.controller import AccessibilityController  # noqa: E402
from stellaris_core.hud_readout_flow import format_view_summary  # noqa: E402
from stellaris_core.i18n import use_language  # noqa: E402
from stellaris_core.models import (  # noqa: E402
    GuiRect,
    ProbeSnapshot,
    ProviderStatus,
    RawWidgetNode,
    ScreenPoint,
    ViewportInfo,
    WidgetKind,
    WindowSnapshot,
)
from stellaris_core.overlay_flow import FRONTEND_RESET_VIEWS, is_in_game_snapshot  # noqa: E402
from stellaris_core.quicksave_flow import trigger_quicksave  # noqa: E402
from stellaris_core.shortcut_flow import (  # noqa: E402
    _find_primary_confirm_index,
    _is_destructive,
    trigger_in_window_search,
)
from stellaris_core.views.builder import build_virtual_view  # noqa: E402
from stellaris_core.views.models import VirtualItemKind  # noqa: E402
from stellaris_core.views.multiplayer_views import format_multiplayer_summary  # noqa: E402
from stellaris_platform.multiplayer_reader import (  # noqa: E402
    enrich_multiplayer_windows,
    is_mp_window_source,
)
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider  # noqa: E402
from stellaris_platform.oldgui_structures import load_oldgui_schema  # noqa: E402


def _w(
    addr: int,
    name: str,
    kind: WidgetKind,
    text: str = "",
    *,
    x: int = 200,
    y: int = 200,
    visible: bool = True,
    enabled: bool = True,
    checked: bool | None = None,
    focused: bool = False,
    z: int = 50,
    path: str = "",
    clipped: bool = False,
    scroll_pt: ScreenPoint | None = None,
    scroll_dir: int = 0,
) -> RawWidgetNode:
    return RawWidgetNode(
        address=addr,
        name=name,
        kind=kind,
        text=text,
        visible=visible,
        enabled=enabled,
        transparent=False,
        checked=checked,
        focused=focused,
        covered=False,
        z_index=z,
        rect=GuiRect(float(x), float(y), 120.0, 28.0, ScreenPoint(x, y)),
        container_path=path or f"win/{name}",
        clipped=clipped,
        scroll_container_point=scroll_pt,
        scroll_direction=scroll_dir,
    )


def _snap(win: WindowSnapshot, *extra: WindowSnapshot) -> ProbeSnapshot:
    vp = ViewportInfo(1536, 864, 1536, 864, 1.0, 1.0, 0, 0)
    return ProbeSnapshot(
        status=ProviderStatus.READY,
        reason="ok",
        timestamp=1.0,
        process_id=1234,
        build_version="4.6.2",
        active_window_name=win.name,
        focused_widget_addr=0,
        viewport=vp,
        windows=(win,) + extra,
        read_duration_ms=1.0,
        stats={},
    )


class _DummySpeech:
    def __init__(self) -> None:
        self.messages: list[str] = []

    def say(self, text: str, **_kwargs) -> None:
        self.messages.append(text)

    def beep(self, *_args, **_kwargs) -> None:
        pass

    def tone(self, *_args, **_kwargs) -> None:
        pass

    def cancel(self) -> None:
        pass

    def schedule_delayed(self, *_args, **_kwargs) -> None:
        pass

    def cancel_delayed(self) -> None:
        pass


class _DummyExecutor:
    def __init__(self) -> None:
        self.clicks: list[tuple[int, int]] = []
        self.keys: list[int] = []

    def click_client(self, x: int, y: int):
        self.clicks.append((x, y))
        return True, "ok"

    def hover_and_click_client(self, x: int, y: int):
        self.clicks.append((x, y))
        return True, "ok"

    def send_key_vk(self, vk: int):
        self.keys.append(vk)
        return True, "ok"

    def are_modifiers_down(self):
        return False

    def park_cursor(self, **_kwargs):
        return True, "ok"


class _DummyProvider:
    def __init__(self, snap: ProbeSnapshot) -> None:
        self._snap = snap

    def read_snapshot(self) -> ProbeSnapshot:
        return self._snap


class _FakeMem:
    """Minimal read-only byte store supporting std::string SSO and integer reads."""

    def __init__(self) -> None:
        self.data: dict[int, bytes] = {}
        self.next_addr = 0x10000000

    def alloc(self, size: int) -> int:
        addr = self.next_addr
        self.next_addr += ((size + 15) // 16) * 16 + 16
        self.data[addr] = b"\x00" * size
        return addr

    def write(self, addr: int, raw: bytes) -> None:
        for base, buf in list(self.data.items()):
            if base <= addr < base + len(buf):
                off = addr - base
                end = off + len(raw)
                if end <= len(buf):
                    self.data[base] = buf[:off] + raw + buf[end:]
                    return
        self.data[addr] = raw

    def put_u64(self, addr: int, val: int) -> None:
        self.write(addr, int(val).to_bytes(8, "little", signed=False))

    def put_u8(self, addr: int, val: int) -> None:
        self.write(addr, int(val).to_bytes(1, "little", signed=False))

    def put_std_string(self, addr: int, text: str) -> None:
        enc = text.encode("utf-8")
        if len(enc) <= 15:
            self.write(addr, enc.ljust(16, b"\x00"))
            self.put_u64(addr + 0x10, len(enc))
            self.put_u64(addr + 0x18, 15)
        else:
            buf_addr = self.alloc(len(enc) + 1)
            self.write(buf_addr, enc + b"\x00")
            self.put_u64(addr, buf_addr)
            self.put_u64(addr + 0x10, len(enc))
            self.put_u64(addr + 0x18, len(enc) + 1)

    def read_bytes(self, addr: int, size: int) -> bytes | None:
        for base, buf in self.data.items():
            if base <= addr and addr + size <= base + len(buf):
                off = addr - base
                return buf[off : off + size]
        return None


class _StubGuiProvider:
    def __init__(self, mem: _FakeMem, schema: dict, nodes_by_ptr: dict[int, RawWidgetNode], lb_rows: dict[int, list[RawWidgetNode]] | None = None) -> None:
        self._reader = mem
        self._schema = schema
        self._nodes_by_ptr = nodes_by_ptr
        self._lb_rows = lb_rows or {}

    def _read_widget_entry(self, widget_ptr: int, widget_name: str, kind: WidgetKind, **kwargs) -> RawWidgetNode | None:
        node = self._nodes_by_ptr.get(widget_ptr)
        if node is None:
            return None
        return RawWidgetNode(
            address=node.address,
            name=widget_name,
            kind=kind,
            text=node.text,
            visible=node.visible,
            enabled=node.enabled,
            transparent=node.transparent,
            checked=node.checked,
            focused=node.focused,
            covered=node.covered,
            z_index=node.z_index,
            rect=node.rect,
            container_path=kwargs.get("container_path", node.container_path),
        )

    def _traverse_smooth_listbox_rows(self, list_ptr: int, list_path: str, out_widgets: list[RawWidgetNode], **kwargs) -> None:
        for rw in self._lb_rows.get(list_ptr, []):
            out_widgets.append(
                RawWidgetNode(
                    address=rw.address,
                    name=rw.name,
                    kind=rw.kind,
                    text=rw.text,
                    visible=rw.visible,
                    enabled=rw.enabled,
                    transparent=rw.transparent,
                    checked=rw.checked,
                    focused=rw.focused,
                    covered=rw.covered,
                    z_index=rw.z_index,
                    rect=rw.rect,
                    container_path=f"{list_path}/{rw.container_path}",
                )
            )


class TestFase9MultiplayerAndCoop(unittest.TestCase):
    def setUp(self) -> None:
        self.schema = load_oldgui_schema()
        self.base = 0x140000000

    def _make_obj(self, mem: _FakeMem, vt_rva: str, tname: str, tfile: str, *, vis: int = 1, extra_off: int = 0) -> int:
        obj = mem.alloc(0x100)
        owner = obj + extra_off
        tp = mem.alloc(0x100)
        mem.put_std_string(tp + 0x48, tname)
        mem.put_std_string(tp + 0x78, tfile)
        mem.put_u64(owner, self.base + int(vt_rva, 16))
        mem.put_u8(owner + 0x09, vis)
        mem.put_u64(owner + 0x38, tp)
        return obj

    def test_schema_has_listbox_vtable_and_mp_known_indices(self) -> None:
        self.assertEqual(self.schema["vtables_rva"]["CListBox_gui_object"], "0x278CC58")
        self.assertEqual(self.schema["vtables_rva"]["CSmoothListBox_gui_object"], "0x278D748")
        known = self.schema["cfrontend"]["known_view_indices"]
        expected = {
            "1": "multiplayer_view",
            "2": "multiplayer_coop_view",
            "3": "coop_sp_gamesetup",
            "5": "mp_game_setup",
            "6": "mp_game_setup_coop",
            "7": "hotjoin_view",
            "8": "mp_country_settings_view",
            "9": "mp_country_password_view",
            "10": "hotjoin_country_selection_view",
        }
        for k, v in expected.items():
            self.assertEqual(known.get(k), v)
            self.assertTrue(is_mp_window_source(v))

    def test_multiplayer_reader_merges_coop_browser_filters_offscreen_and_dedupes_listbox(self) -> None:
        mem = _FakeMem()
        nodes: dict[int, RawWidgetNode] = {}
        zowners: list[int] = []

        def add_w(vt_rva: str, tname: str, tfile: str, node: RawWidgetNode, extra_off: int = 0) -> int:
            obj = self._make_obj(mem, vt_rva, tname, tfile, vis=1 if node.visible else 0, extra_off=extra_off)
            nodes[obj] = node
            zowners.append(obj + extra_off)
            return obj

        vts = self.schema["vtables_rva"]
        add_w(vts["CCheckBox_gui_object"], "filter_no_password", "interface/matchmaking_coop.gui", _w(101, "filter_no_password", WidgetKind.CHECKBOX, "", x=169, y=238, checked=False), extra_off=0x08)
        add_w(vts["CInstantTextBox"], "filter_no_password_title", "interface/matchmaking_coop.gui", _w(102, "filter_no_password_title", WidgetKind.TEXT, "Senza password", x=261, y=99))
        add_w(vts["CButton"], "filter_tags_search", "interface/matchmaking_coop.gui", _w(103, "filter_tags_search", WidgetKind.BUTTON, "Applica Filtri", x=-9746, y=161))
        add_w(vts["CButton"], "refresh_servers", "interface/matchmaking_coop.gui", _w(104, "refresh_servers", WidgetKind.BUTTON, "Scansiona Server", x=460, y=753, z=71))
        add_w(vts["CButton"], "back", "interface/matchmaking_coop.gui", _w(105, "back", WidgetKind.BUTTON, "Indietro", x=250, y=756, z=84))
        add_w(vts["CInstantTextBox"], "matchmaking_title", "interface/matchmaking_coop.gui", _w(106, "matchmaking_title", WidgetKind.TEXT, "Cerca Partite Cooperativa", x=389, y=103, z=83))

        # CListBox `servers` with one row whose address also appears flat (must be deduped).
        lb_obj = self._make_obj(mem, vts["CListBox_gui_object"], "servers", "interface/matchmaking_coop.gui", vis=1, extra_off=0x08)
        zowners.append(lb_obj + 0x08)
        row_btn = _w(9001, "select", WidgetKind.BUTTON, "", x=400, y=300, path="row_0/select")
        row_name = _w(9002, "name", WidgetKind.TEXT, "Galassia Alpha", x=420, y=300, path="row_0/name")
        row_slots = _w(9003, "slots", WidgetKind.TEXT, "2/4", x=520, y=300, path="row_0/slots")
        # Duplicate flat node sharing row_btn.address (9001)
        dup_flat = _w(9001, "select", WidgetKind.BUTTON, "", x=400, y=300)
        add_w(vts["CButton"], "select", "interface/matchmaking_coop.gui", dup_flat)

        base_win = WindowSnapshot(
            name="multiplayer_view",
            template_name="interface/multiplayer_view.gui",
            address=0x5000,
            source="multiplayer_coop_view",
            visible=True,
            enabled=True,
            active=False,
            z_index=87,
            widgets=(
                _w(201, "player_name_label", WidgetKind.TEXT, "Nome Giocatore:", x=293, y=117),
                _w(202, "playername", WidgetKind.EDITBOX, "Nemex1981", x=313, y=193),
                _w(203, "version", WidgetKind.TEXT, "Versione: 4.6.2", x=318, y=117),
                _w(204, "version_button", WidgetKind.BUTTON, "Nome Giocatore:", x=918, y=442, visible=False),
            ),
        )
        stub = _StubGuiProvider(mem, self.schema, nodes, lb_rows={lb_obj: [row_btn, row_name, row_slots]})
        enriched = enrich_multiplayer_windows(
            stub,
            windows=[base_win],
            ordered_z_owners=zowners,
            owner_vtables=None,
            gui_ptr=0x1000,
            module_base=self.base,
            viewport=ViewportInfo(1536, 864, 1536, 864, 1.0, 1.0, 0, 0),
            focused_addr=0,
            zmap={},
        )
        self.assertEqual(len(enriched), 1)
        win = enriched[0]
        self.assertEqual(win.source, "multiplayer_coop_view")
        names = {w.name for w in win.widgets}
        self.assertNotIn("filter_tags_search", names)
        self.assertNotIn("version_button", names)
        self.assertIn("refresh_servers", names)
        self.assertIn("playername", names)
        chk = next(w for w in win.widgets if w.name == "filter_no_password")
        self.assertEqual(chk.text, "Senza password")
        self.assertEqual(chk.paired_text_name, "filter_no_password_title")
        # Address 9001 appears strictly once.
        self.assertEqual(sum(1 for w in win.widgets if w.address == 9001), 1)

    def test_reader_detects_host_connect_connecting_and_priority(self) -> None:
        vts = self.schema["vtables_rva"]
        mem = _FakeMem()
        nodes: dict[int, RawWidgetNode] = {}
        zowners: list[int] = []

        def add_mp(vt_rva: str, tname: str, node: RawWidgetNode) -> None:
            obj = self._make_obj(mem, vt_rva, tname, "interface/multiplayer_view.gui", vis=1)
            nodes[obj] = node
            zowners.append(obj)

        add_mp(vts["CButton"], "ok_host_button", _w(301, "ok_host_button", WidgetKind.BUTTON, "Ospita", x=500, y=500, z=95))
        add_mp(vts["CButton"], "back_button", _w(302, "back_button", WidgetKind.BUTTON, "Annulla", x=350, y=500, z=95))
        add_mp(vts["CEditBox"], "password", _w(303, "password", WidgetKind.EDITBOX, "Secret123", x=400, y=300, z=94))
        add_mp(vts["CInstantTextBox"], "player_name_label", _w(304, "player_name_label", WidgetKind.TEXT, "Nome:", x=200, y=100, z=85))

        stub = _StubGuiProvider(mem, self.schema, nodes)
        enriched = enrich_multiplayer_windows(
            stub,
            windows=[],
            ordered_z_owners=zowners,
            owner_vtables=None,
            gui_ptr=0x1000,
            module_base=self.base,
            viewport=ViewportInfo(1536, 864, 1536, 864, 1.0, 1.0, 0, 0),
            focused_addr=0,
            zmap={},
        )
        host_win = next(w for w in enriched if w.source == "mp_host_window")
        self.assertNotIn("player_name_label", {w.name for w in host_win.widgets})
        self.assertIn("ok_host_button", {w.name for w in host_win.widgets})

        # Priority: popup_dialog (tier 4) > mp_host_window (tier 3) > multiplayer_coop_view (tier 2) > frontendgui (tier 0)
        provider = OldGuiMemoryProvider(reader=mem, schema=self.schema)
        fe = WindowSnapshot("frontendgui", "frontend.gui", 1, "frontendgui", True, True, False, 10, ())
        mp = WindowSnapshot("multiplayer_coop_view", "matchmaking_coop.gui", 2, "multiplayer_coop_view", True, True, False, 87, ())
        host = WindowSnapshot("mp_host_window", "multiplayer_view.gui", 3, "mp_host_window", True, True, False, 95, ())
        pop = WindowSnapshot("popup_dialog", "popup.gui", 4, "popup_dialog", True, True, False, 100, ())
        act1, _ = provider._apply_active_and_coverage([fe, mp, host])
        self.assertEqual(act1, "mp_host_window")
        act2, _ = provider._apply_active_and_coverage([fe, mp, host, pop])
        self.assertEqual(act2, "popup_dialog")

    def test_reader_ingame_mp_lobby_drops_offscreen_settings_tab(self) -> None:
        vts = self.schema["vtables_rva"]
        mem = _FakeMem()
        nodes: dict[int, RawWidgetNode] = {}
        zowners: list[int] = []
        for idx, (tname, kind, x, y, txt) in enumerate([
            ("heading", WidgetKind.TEXT, 100, 100, "Lobby di Partita"),
            ("chat_tab_active", WidgetKind.BUTTON, 120, 600, "Chat"),
            ("settings_tab", WidgetKind.BUTTON, 220, -9999, "Impostazioni"),
            ("settings_tab_active", WidgetKind.BUTTON, 220, -9999, "Impostazioni"),
        ], start=1):
            vt = vts["CButton"] if kind == WidgetKind.BUTTON else vts["CInstantTextBox"]
            obj = self._make_obj(mem, vt, tname, "interface/ingame_mp_lobby.gui", vis=1)
            nodes[obj] = _w(500 + idx, tname, kind, txt, x=x, y=y, z=40)
            zowners.append(obj)
        stub = _StubGuiProvider(mem, self.schema, nodes)
        enriched = enrich_multiplayer_windows(
            stub, windows=[], ordered_z_owners=zowners, owner_vtables=None,
            gui_ptr=0x1000, module_base=self.base,
            viewport=ViewportInfo(1536, 864, 1536, 864, 1.0, 1.0, 0, 0),
            focused_addr=0, zmap={},
        )
        lob = next(w for w in enriched if w.source == "ingame_mp_lobby")
        names = {w.name for w in lob.widgets}
        self.assertIn("chat_tab_active", names)
        self.assertNotIn("settings_tab", names)
        self.assertNotIn("settings_tab_active", names)

    def test_lotto10a_views_it_en_password_masking_and_shortcuts(self) -> None:
        coop_win = WindowSnapshot(
            name="multiplayer_coop_view",
            template_name="interface/matchmaking_coop.gui",
            address=10,
            source="multiplayer_coop_view",
            visible=True,
            enabled=True,
            active=True,
            z_index=87,
            widgets=(
                _w(1, "matchmaking_title", WidgetKind.TEXT, "Cerca Partite Cooperativa"),
                _w(2, "player_name_label", WidgetKind.TEXT, "Nome Giocatore:"),
                _w(3, "playername", WidgetKind.EDITBOX, "Nemex1981"),
                _w(4, "version", WidgetKind.TEXT, "Versione: 4.6.2"),
                _w(5, "filter_name", WidgetKind.EDITBOX, ""),
                _w(6, "filter_tags", WidgetKind.EDITBOX, "Ricerca Tag..."),
                _w(7, "filter_tags_search", WidgetKind.BUTTON, "Applica Filtri", x=-9746, y=161),
                _w(8, "refresh_servers", WidgetKind.BUTTON, "Scansiona Server"),
                _w(9, "host", WidgetKind.BUTTON, "Ospita Nuova Partita"),
                _w(10, "join", WidgetKind.BUTTON, "Unisciti", enabled=False),
                _w(11, "back", WidgetKind.BUTTON, "Indietro"),
                _w(12, "filter_mod", WidgetKind.CHECKBOX, "Stessa MOD", checked=True),
                _w(13, "sort_by_name", WidgetKind.BUTTON, "Nome Server"),
                _w(14, "select", WidgetKind.BUTTON, "", path="multiplayer_coop_view/servers/row_0/select", clipped=True, scroll_pt=ScreenPoint(700, 400), scroll_dir=1),
                _w(15, "name", WidgetKind.TEXT, "Coop Italia", path="multiplayer_coop_view/servers/row_0/name"),
                _w(16, "slots", WidgetKind.TEXT, "1/4", path="multiplayer_coop_view/servers/row_0/slots"),
            ),
        )
        host_win = WindowSnapshot(
            name="mp_host_window",
            template_name="interface/multiplayer_view.gui",
            address=11,
            source="mp_host_window",
            visible=True,
            enabled=True,
            active=True,
            z_index=95,
            widgets=(
                _w(21, "title", WidgetKind.TEXT, "Ospita Partita"),
                _w(22, "edit", WidgetKind.EDITBOX, "Partita Test"),
                _w(23, "password", WidgetKind.EDITBOX, "SuperSecretPwd"),
                _w(24, "value", WidgetKind.TEXT, "Solo Amici"),
                _w(25, "visibility_prev_button", WidgetKind.BUTTON, "", x=100, y=340),
                _w(26, "visibility_next_button", WidgetKind.BUTTON, "", x=366, y=340),
                _w(27, "allow_coop_checkbox", WidgetKind.CHECKBOX, "Co-op", checked=True),
                _w(28, "ok_host_button", WidgetKind.BUTTON, "Ospita"),
                _w(29, "back_button", WidgetKind.BUTTON, "Annulla"),
            ),
        )
        conn_win = WindowSnapshot(
            name="mp_connect_window",
            template_name="interface/multiplayer_view.gui",
            address=12,
            source="mp_connect_window",
            visible=True,
            enabled=True,
            active=True,
            z_index=96,
            widgets=(
                _w(31, "edit", WidgetKind.EDITBOX, "90123456"),
                _w(32, "password", WidgetKind.EDITBOX, "JoinSecret"),
                _w(33, "ok_join_button", WidgetKind.BUTTON, "Unisciti"),
                _w(34, "back_button", WidgetKind.BUTTON, "Annulla"),
            ),
        )
        connecting_win = WindowSnapshot(
            name="mp_connecting_window",
            template_name="interface/multiplayer_view.gui",
            address=13,
            source="mp_connecting_window",
            visible=True,
            enabled=True,
            active=True,
            z_index=97,
            widgets=(
                _w(41, "hot_join_label", WidgetKind.TEXT, "Connessione in corso..."),
                _w(42, "back", WidgetKind.BUTTON, "Indietro"),
            ),
        )

        for lang in ("it", "en"):
            with use_language(lang):
                bv = build_virtual_view(_snap(coop_win))
                self.assertIsNotNone(bv)
                self.assertEqual(bv.view_id, "multiplayer_coop_view")
                self.assertEqual(len(bv.sections), 5)
                ids = [it.item_id for it in bv.items]
                self.assertIn("mp:server:1", ids)
                srv = next(it for it in bv.items if it.item_id == "mp:server:1")
                self.assertTrue(srv.clipped)
                self.assertEqual(srv.scroll_direction, 1)
                self.assertFalse(any("filter_tags_search" in it.raw_path for it in bv.items))

                hv = build_virtual_view(_snap(host_win))
                self.assertIsNotNone(hv)
                vis_item = next(it for it in hv.items if it.item_id == "mp_host:spin:visibility")
                self.assertEqual(vis_item.kind, VirtualItemKind.SPIN_OPTION)
                self.assertIsNotNone(vis_item.prev_point)
                self.assertIsNotNone(vis_item.next_point)
                self.assertIsNotNone(_find_primary_confirm_index(hv))
                h_sum = format_view_summary(None, hv)
                self.assertNotIn("SuperSecretPwd", h_sum)

                cv = build_virtual_view(_snap(conn_win))
                self.assertIsNotNone(cv)
                self.assertIsNotNone(_find_primary_confirm_index(cv))
                c_sum = format_multiplayer_summary(cv)
                self.assertNotIn("JoinSecret", c_sum)

                ing = build_virtual_view(_snap(connecting_win))
                self.assertIsNotNone(ing)
                self.assertEqual(ing.view_id, "mp_connecting_window")

        # Ctrl+F focuses mp:edit:filter_name, NOT playername.
        with use_language("it"):
            bv = build_virtual_view(_snap(coop_win))
            speech = _DummySpeech()
            exe = _DummyExecutor()
            ctrl = AccessibilityController(
                provider=_DummyProvider(_snap(coop_win)),
                executor=exe,
                speech=speech,
            )
            ctrl._nav.apply_view(bv)
            trigger_in_window_search(ctrl)
            self.assertEqual(ctrl._nav.current_item().item_id, "mp:edit:filter_name")

    def test_lotto10b_lobby_hotjoin_chat_views_and_destructive_tokens(self) -> None:
        lobby_win = WindowSnapshot(
            name="mp_game_setup",
            template_name="interface/mp_gamesetup.gui",
            address=20,
            source="mp_game_setup",
            visible=True,
            enabled=True,
            active=True,
            z_index=60,
            widgets=(
                _w(1, "title", WidgetKind.TEXT, "Lobby Multiplayer"),
                _w(2, "general_settings_tab", WidgetKind.BUTTON, "Generali"),
                _w(3, "advanced_settings_tab", WidgetKind.BUTTON, "Avanzate"),
                _w(4, "kick", WidgetKind.BUTTON, "", path="mp_game_setup/humans_list/row_0/kick"),
                _w(5, "ban", WidgetKind.BUTTON, "", path="mp_game_setup/humans_list/row_0/ban"),
                _w(6, "chat_input", WidgetKind.EDITBOX, "", path="mp_game_setup/chat/chat_input"),
                _w(7, "send", WidgetKind.BUTTON, "Invia", path="mp_game_setup/chat/send"),
                _w(8, "copy_id", WidgetKind.BUTTON, ""),
                _w(9, "start", WidgetKind.BUTTON, "Avvia"),
                _w(10, "back", WidgetKind.BUTTON, "Indietro"),
            ),
        )
        hotjoin_win = WindowSnapshot(
            name="hotjoin_country_selection_view",
            template_name="interface/hotjoin_view.gui",
            address=21,
            source="hotjoin_country_selection_view",
            visible=True,
            enabled=True,
            active=True,
            z_index=70,
            widgets=(
                _w(11, "country_select_title", WidgetKind.TEXT, "Seleziona Impero"),
                _w(12, "background", WidgetKind.BUTTON, "", path="hotjoin/selectable_countries/row_0/background"),
                _w(13, "country_name", WidgetKind.TEXT, "Terra Unita", path="hotjoin/selectable_countries/row_0/country_name"),
                _w(14, "quit", WidgetKind.BUTTON, "Esci"),
            ),
        )
        cs_win = WindowSnapshot(
            name="mp_country_settings_view",
            template_name="interface/mp_country_settings_view.gui",
            address=22,
            source="mp_country_settings_view",
            visible=True,
            enabled=True,
            active=True,
            z_index=80,
            widgets=(
                _w(21, "is_coop_checkbox", WidgetKind.CHECKBOX, "Co-op", checked=False),
                _w(22, "password", WidgetKind.EDITBOX, "EmpirePwd"),
                _w(23, "ok_button", WidgetKind.BUTTON, "OK"),
                _w(24, "cancel_button", WidgetKind.BUTTON, "Annulla"),
            ),
        )
        cp_win = WindowSnapshot(
            name="mp_country_password_view",
            template_name="interface/mp_country_password_view.gui",
            address=23,
            source="mp_country_password_view",
            visible=True,
            enabled=True,
            active=True,
            z_index=81,
            widgets=(
                _w(31, "password", WidgetKind.EDITBOX, "SecretCoop"),
                _w(32, "join_button", WidgetKind.BUTTON, "Unisciti"),
                _w(33, "cancel_button", WidgetKind.BUTTON, "Annulla"),
            ),
        )
        ig_lobby = WindowSnapshot(
            name="ingame_lobby_window",
            template_name="interface/ingamelobby.gui",
            address=24,
            source="ingame_lobby_window",
            visible=True,
            enabled=True,
            active=True,
            z_index=85,
            widgets=(
                _w(41, "customize_appearance_label", WidgetKind.TEXT, "Attesa Giocatori"),
                _w(42, "lobby_chat_edit", WidgetKind.EDITBOX, ""),
                _w(43, "back_button", WidgetKind.BUTTON, "Abbandona Partita"),
                _w(44, "start_button", WidgetKind.BUTTON, "Avvia"),
            ),
        )
        chat_win = WindowSnapshot(
            name="chat_window",
            template_name="interface/chat.gui",
            address=25,
            source="chat_window",
            visible=True,
            enabled=True,
            active=True,
            z_index=86,
            widgets=(
                _w(51, "chat_input", WidgetKind.EDITBOX, ""),
                _w(52, "text", WidgetKind.TEXT, "Ciao a tutti", path="chat_window/chat/row_0/text"),
                _w(53, "close", WidgetKind.BUTTON, ""),
            ),
        )
        coop_sp = WindowSnapshot("coop_sp_gamesetup", "interface/coop_sp_gamesetup.gui", 26, "coop_sp_gamesetup", True, True, True, 40, ())

        for lang in ("it", "en"):
            with use_language(lang):
                lv = build_virtual_view(_snap(lobby_win))
                self.assertEqual(lv.view_id, "mp_game_setup")
                kick_it = next(it for it in lv.items if "kick" in it.item_id)
                ban_it = next(it for it in lv.items if "ban" in it.item_id)
                self.assertTrue(_is_destructive(kick_it))
                self.assertTrue(_is_destructive(ban_it))

                hj = build_virtual_view(_snap(hotjoin_win))
                self.assertIn("Terra Unita", next(it for it in hj.items if it.item_id.endswith(":country:1")).label)

                csv = build_virtual_view(_snap(cs_win))
                self.assertNotIn("EmpirePwd", format_view_summary(None, csv))
                self.assertIsNotNone(_find_primary_confirm_index(csv))

                cpv = build_virtual_view(_snap(cp_win))
                self.assertNotIn("SecretCoop", format_view_summary(None, cpv))
                self.assertIsNotNone(_find_primary_confirm_index(cpv))

                igl = build_virtual_view(_snap(ig_lobby))
                abandon_it = next(it for it in igl.items if "abandon" in it.item_id)
                self.assertTrue(_is_destructive(abandon_it))

                cv = build_virtual_view(_snap(chat_win))
                self.assertEqual(cv.view_id, "chat_window")
                self.assertEqual(build_virtual_view(_snap(coop_sp)).view_id, "coop_sp_gamesetup")

    def test_frontend_and_quicksave_guards_and_repo_invariants(self) -> None:
        coop_win = WindowSnapshot("multiplayer_coop_view", "interface/matchmaking_coop.gui", 1, "multiplayer_coop_view", True, True, True, 50, ())
        self.assertFalse(is_in_game_snapshot(_snap(coop_win)))
        self.assertIn("multiplayer_coop_view", FRONTEND_RESET_VIEWS)
        self.assertIn("mp_host_window", FRONTEND_RESET_VIEWS)

        for blocked_name in ("multiplayer_coop_view", "ingame_mp_lobby"):
            w = WindowSnapshot(blocked_name, f"interface/{blocked_name}.gui", 2, blocked_name, True, True, True, 50, ())
            speech = _DummySpeech()
            exe = _DummyExecutor()
            ctrl = AccessibilityController(provider=_DummyProvider(_snap(w)), executor=exe, speech=speech)
            ctrl.poll_once()
            trigger_quicksave(ctrl)
            self.assertEqual(exe.keys, [])
            self.assertTrue(speech.messages)

        # AST purity for both new view modules.
        forbidden = {"ctypes", "wx", "api", "gui", "win32", "stellaris_platform"}
        for rel in (
            "addon/appModules/stellaris_core/views/multiplayer_views.py",
            "addon/appModules/stellaris_core/views/multiplayer_lobby_views.py",
        ):
            p = _REPO_ROOT / rel
            tree = ast.parse(p.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotIn(alias.name.split(".")[0], forbidden, rel)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotIn(node.module.split(".")[0], forbidden, rel)

        # Line caps and WriteProcessMemory ban.
        self.assertLessEqual(len((_APP_MODULES / "stellaris.py").read_text(encoding="utf-8").splitlines()), 250)
        self.assertLess(len((_APP_MODULES / "stellaris_core" / "controller.py").read_text(encoding="utf-8").splitlines()), 1500)
        self.assertLess(len((_APP_MODULES / "stellaris_core" / "locales" / "help_it.py").read_text(encoding="utf-8").splitlines()), 800)
        self.assertLess(len((_APP_MODULES / "stellaris_core" / "locales" / "help_en.py").read_text(encoding="utf-8").splitlines()), 800)
        for py in (_ADDON_DIR).rglob("*.py"):
            self.assertNotIn("WriteProcessMemory", py.read_text(encoding="utf-8"), str(py))

    def test_envoy_selection_zorder_fallback_and_view_rows(self) -> None:
        vts = self.schema["vtables_rva"]
        mem = _FakeMem()
        nodes: dict[int, RawWidgetNode] = {}
        zowners: list[int] = []

        def add_e(vt_rva: str, tname: str, node: RawWidgetNode, extra_off: int = 0) -> int:
            obj = self._make_obj(mem, vt_rva, tname, "interface/envoy_selection_view.gui", vis=1, extra_off=extra_off)
            nodes[obj] = node
            zowners.append(obj + extra_off)
            return obj

        add_e(vts["CInstantTextBox"], "ui_title", _w(701, "ui_title", WidgetKind.TEXT, "Incarichi Emissario", z=230))
        add_e(vts["CInstantTextBox"], "title", _w(702, "title", WidgetKind.TEXT, "Primo Contatto", z=232))
        add_e(vts["CInstantTextBox"], "desc", _w(703, "desc", WidgetKind.TEXT, "Indaga sugli alieni.", z=233))
        add_e(vts["CButton"], "cancel", _w(704, "cancel", WidgetKind.BUTTON, "Annulla", z=256))
        add_e(vts["CButton"], "accept", _w(705, "accept", WidgetKind.BUTTON, "Accetta", enabled=False, z=257))
        slb_obj = self._make_obj(mem, vts["CSmoothListBox_gui_object"], "envoys_list", "interface/envoy_selection_view.gui", vis=1, extra_off=0x08)
        zowners.append(slb_obj + 0x08)
        row_widgets: list[RawWidgetNode] = []
        for idx, nm in enumerate(("Natsuki Yamaguchi", "Tariq al-Asiri", "Xia Pan")):
            base_id = 800 + idx * 10
            row_widgets.append(_w(base_id, "envoy_button", WidgetKind.BUTTON, "", y=393 + idx * 85, path=f"row_{idx}/envoy_button", z=236 + idx))
            row_widgets.append(_w(base_id + 1, "leader_name", WidgetKind.TEXT, nm, y=373 + idx * 85, path=f"row_{idx}/leader_name", z=239 + idx))
            row_widgets.append(_w(base_id + 2, "current_available_assignment", WidgetKind.TEXT, "In attesa di assegnazione.", y=373 + idx * 85, path=f"row_{idx}/current_available_assignment", z=240 + idx))
        # Duplicate flat button sharing row_0 envoy_button address (800).
        add_e(vts["CButton"], "envoy_button", _w(800, "envoy_button", WidgetKind.BUTTON, "", y=393, z=236))

        stub = _StubGuiProvider(mem, self.schema, nodes, lb_rows={slb_obj: row_widgets})
        # Call real OldGuiMemoryProvider._read_envoy_selection_zorder_window bound to stub.
        ev_win = OldGuiMemoryProvider._read_envoy_selection_zorder_window(
            stub,
            ordered_z_owners=zowners,
            gui_ptr=0x1000,
            module_base=self.base,
            viewport=ViewportInfo(1536, 864, 1536, 864, 1.0, 1.0, 0, 0),
            focused_addr=0,
            zmap={},
        )
        self.assertIsNotNone(ev_win)
        self.assertEqual(ev_win.source, "envoy_selection_view")
        self.assertEqual(sum(1 for w in ev_win.widgets if w.address == 800), 1)

        # Priority: envoy_selection_view (tier 3) > maingui (tier 0)
        provider = OldGuiMemoryProvider(reader=mem, schema=self.schema)
        main = WindowSnapshot("maingui", "interface/main.gui", 1, "maingui", True, True, False, 313, ())
        active, updated = provider._apply_active_and_coverage([main, ev_win])
        self.assertEqual(active, "envoy_selection_view")

        with use_language("it"):
            v = build_virtual_view(_snap(updated[1]))
            self.assertEqual(v.view_id, "envoy_selection_view")
            self.assertTrue(any(it.item_id == "envoy_sel:stat:assignment" and it.value == "Primo Contatto" for it in v.items))
            envoy_btns = [it for it in v.items if it.kind == VirtualItemKind.BUTTON and "envoy_button" in it.item_id]
            self.assertEqual(len(envoy_btns), 3)
            for nm, btn in zip(("Natsuki Yamaguchi", "Tariq al-Asiri", "Xia Pan"), envoy_btns):
                self.assertIn(nm, btn.label)
                self.assertIn("In attesa di assegnazione.", btn.label)

    def test_research_completed_zorder_and_view_it_en(self) -> None:
        vts = self.schema["vtables_rva"]
        mem = _FakeMem()
        nodes: dict[int, RawWidgetNode] = {}
        zowners: list[int] = []

        def add_t(vt_rva: str, tname: str, node: RawWidgetNode) -> None:
            obj = self._make_obj(mem, vt_rva, tname, "interface/technology_view.gui", vis=1)
            nodes[obj] = node
            zowners.append(obj)

        add_t(vts["CInstantTextBox"], "header", _w(901, "header", WidgetKind.TEXT, "Ricerca Completata!", z=170))
        add_t(vts["CInstantTextBox"], "name", _w(902, "name", WidgetKind.TEXT, "Raffinerie Zero-G", z=176))
        add_t(vts["CInstantTextBox"], "cost", _w(903, "cost", WidgetKind.TEXT, "1000", z=177))
        add_t(vts["CInstantTextBox"], "desc", _w(904, "desc", WidgetKind.TEXT, "Stazioni Minerarie: +10%", z=179))
        add_t(vts["CInstantTextBox"], "desc", _w(905, "desc", WidgetKind.TEXT, "Sblocca Raffineria di Nebulose", z=180))
        add_t(vts["CInstantTextBox"], "researched_desc", _w(906, "researched_desc", WidgetKind.TEXT, "Aumenta produzione minerali.", z=181))
        add_t(vts["CButton"], "close_button", _w(907, "close_button", WidgetKind.BUTTON, "Chiudi", z=182))
        add_t(vts["CButton"], "new_research", _w(908, "new_research", WidgetKind.BUTTON, "Nuova Ricerca", z=183))

        stub = _StubGuiProvider(mem, self.schema, nodes)
        rc_win = OldGuiMemoryProvider._read_research_completed_zorder_window(
            stub,
            ordered_z_owners=zowners,
            gui_ptr=0x1000,
            module_base=self.base,
            viewport=ViewportInfo(1536, 864, 1536, 864, 1.0, 1.0, 0, 0),
            focused_addr=0,
            zmap={},
        )
        self.assertIsNotNone(rc_win)
        self.assertEqual(rc_win.source, "research_completed_view")

        provider = OldGuiMemoryProvider(reader=mem, schema=self.schema)
        main = WindowSnapshot("maingui", "interface/main.gui", 1, "maingui", True, True, False, 239, ())
        ev = WindowSnapshot("event_window", "interface/eventwindow.gui", 2, "event_window", True, True, False, 307, ())
        act_with_ev, _ = provider._apply_active_and_coverage([main, rc_win, ev])
        self.assertEqual(act_with_ev, "event_window")
        act_no_ev, upd = provider._apply_active_and_coverage([main, rc_win])
        self.assertEqual(act_no_ev, "research_completed_view")

        for lang in ("it", "en"):
            with use_language(lang):
                v = build_virtual_view(_snap(upd[1]))
                self.assertIsNotNone(v)
                self.assertEqual(v.view_id, "research_completed_view")
                self.assertIsNotNone(_find_primary_confirm_index(v))
                s = format_view_summary(None, v)
                self.assertNotIn("!.", s)
                self.assertIn("Raffinerie Zero-G", s)
                self.assertIn("Stazioni Minerarie: +10%", s)

        # Quicksave blocked while research_completed_view modal is active.
        speech = _DummySpeech()
        exe = _DummyExecutor()
        ctrl = AccessibilityController(provider=_DummyProvider(_snap(upd[1])), executor=exe, speech=speech)
        ctrl.poll_once()
        trigger_quicksave(ctrl)
        self.assertEqual(exe.keys, [])

    def test_democratic_election_view_candidates_traits_and_summary(self) -> None:
        base_p = "democratic_election_view/candidate_entries"
        widgets = [
            _w(1, "title", WidgetKind.TEXT, "Elezione Democratica del Sovrano", y=155),
            _w(2, "next_election", WidgetKind.TEXT, "Prossima Elezione: 2220.07.01 (tra 118 mesi)", y=115),
            _w(3, "election_cost", WidgetKind.TEXT, "Costo: Unità 200", y=113),
            _w(4, "description", WidgetKind.TEXT, "Il candidato con il maggior Supporto sarà eletto.", y=155),
            _w(5, "elect", WidgetKind.BUTTON, "Aumenta il Supporto", y=729, enabled=False),
            _w(6, "close", WidgetKind.BUTTON, "", y=138),
        ]
        cands = [
            ("Dolores Muwanga", "Presidente", "67", ("Spia Segreta II", "Occhio per il Talento"), False),
            ("Meng Zhang", "Ministro di Stato", "60", ("Spia Segreta", "Spirito di Frontiera"), True),
            ("Catalina Perez", "Ministro della Ricerca", "57", ("Scienziato",), False),
            ("Sabine Schäfer", "Ministro della Difesa", "57", ("Organizzatore", "Cauto"), False),
        ]
        aid = 100
        for idx, (nm, role, sup, traits, is_sel) in enumerate(cands):
            rp = f"{base_p}/row_{idx}"
            btn_name = "selected" if is_sel else "not_selected"
            widgets.append(_w(aid, btn_name, WidgetKind.BUTTON, "", x=760, y=265 + idx * 120, path=f"{rp}/{btn_name}")); aid += 1
            widgets.append(_w(aid, "name_without_title_text", WidgetKind.TEXT, nm, x=518, y=224 + idx * 120, path=f"{rp}/leader_container/p/leader_container/name_without_title_text")); aid += 1
            widgets.append(_w(aid, "councilor_title", WidgetKind.TEXT, role, x=521, y=226 + idx * 120, path=f"{rp}/leader_container/p/leader_container/councilor_title")); aid += 1
            widgets.append(_w(aid, "vote_share_label", WidgetKind.TEXT, sup, x=1013, y=265 + idx * 120, path=f"{rp}/vote_share/vote_share_label")); aid += 1
            for tidx, tr_txt in enumerate(traits):
                widgets.append(_w(aid, f"trait_{tidx}", WidgetKind.TEXT, tr_txt, x=569 + tidx * 35, y=295 + idx * 120, path=f"{rp}/leader_container/p/leader_container/traits_overlapping_box/trait_{tidx}")); aid += 1

        win = WindowSnapshot("democratic_election_view", "interface/democratic_election_view.gui", 50, "democratic_election_view", True, True, True, 225, tuple(widgets))
        for lang in ("it", "en"):
            with use_language(lang):
                v = build_virtual_view(_snap(win))
                self.assertIsNotNone(v)
                cand_items = [it for it in v.items if it.item_id.startswith("election:candidate:")]
                self.assertEqual(len(cand_items), 4)
                self.assertIn("Dolores Muwanga", cand_items[0].label)
                self.assertIn("Presidente", cand_items[0].label)
                self.assertIn("67", cand_items[0].label)
                self.assertIn("Spia Segreta II", cand_items[0].label)
                self.assertNotIn("Pulsante 1", cand_items[0].label)
                self.assertNotIn("Button 1", cand_items[0].label)
                self.assertTrue(cand_items[1].checked is True)
                nxt_it = next(it for it in v.items if it.item_id == "election:next")
                cost_it = next(it for it in v.items if it.item_id == "election:cost")
                self.assertFalse(nxt_it.value.lower().startswith("prossima elezione:"))
                self.assertFalse(cost_it.value.lower().startswith("costo:"))
                s = format_view_summary(None, v)
                self.assertIn("Dolores Muwanga", s)
                self.assertIn("67", s)
                self.assertNotIn("Prossima elezione: Prossima Elezione:", s)
                self.assertNotIn("Costo: Costo:", s)
                # Enable elect button -> Ctrl+Enter targets election:action:elect.
                win_en = WindowSnapshot(
                    "democratic_election_view", "interface/democratic_election_view.gui", 50, "democratic_election_view", True, True, True, 225,
                    tuple(RawWidgetNode(**{**w.__dict__, "enabled": True}) if w.name == "elect" else w for w in widgets),
                )
                v_en = build_virtual_view(_snap(win_en))
                cidx = _find_primary_confirm_index(v_en)
                self.assertIsNotNone(cidx)
                self.assertEqual(v_en.items[cidx].item_id, "election:action:elect")


if __name__ == "__main__":
    unittest.main()
