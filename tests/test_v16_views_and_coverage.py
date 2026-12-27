"""v1.6.0 tests: full window routing coverage, event variants, popup editbox, empire creation fix."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

_ADDON_MODS = Path(__file__).resolve().parent.parent / "addon" / "appModules"
if str(_ADDON_MODS) not in sys.path:
    sys.path.insert(0, str(_ADDON_MODS))

from stellaris_core.models import (
    GuiRect,
    ProbeSnapshot,
    ProviderStatus,
    RawWidgetNode,
    ScreenPoint,
    ViewportInfo,
    WidgetKind,
    WindowSnapshot,
)
from stellaris_core.views.builder import build_virtual_view
from stellaris_core.views.empire_creation_view import build_empire_creation_view
from stellaris_core.views.models import VirtualItemKind


def _w(addr: int, name: str, kind: WidgetKind, text: str = "", path: str = "win", x: int = 100, y: int = 100) -> RawWidgetNode:
    return RawWidgetNode(
        address=addr,
        name=name,
        kind=kind,
        text=text,
        visible=True,
        enabled=True,
        transparent=False,
        checked=False if kind == WidgetKind.CHECKBOX else None,
        focused=False,
        covered=False,
        z_index=20,
        rect=GuiRect(float(x), float(y), 60.0, 28.0, ScreenPoint(x + 30, y + 14)),
        container_path=f"{path}/{name}",
    )


def _snap(win: WindowSnapshot) -> ProbeSnapshot:
    return ProbeSnapshot(
        status=ProviderStatus.READY,
        reason="ok",
        timestamp=1.0,
        process_id=1,
        build_version="4.6.2",
        active_window_name=win.name,
        focused_widget_addr=0,
        viewport=ViewportInfo(1536, 864, 1.0, 1.0, 1536, 864, 0, 0),
        windows=(win,),
        read_duration_ms=1.0,
    )


class TestV16ViewsAndCoverage(unittest.TestCase):
    def test_all_new_dedicated_routes_return_italian_titles(self) -> None:
        expected = {
            "anomaly_view": "Anomalia",
            "archaeology_view": "Sito Archeologico",
            "astral_rift_view": "Fenditura Astrale",
            "ship_designer_view": "Progettista Navi",
            "ship_designer_creatures": "Progettista Creature",
            "manual_resettlement_view": "Reinsediamento Manuale",
            "synaptic_lathe_view": "Tornio Sinaptico",
            "outliner_options": "Opzioni Outliner",
            "ideologies_view": "Ideologie",
            "trade_view": "Scambio Diplomatico",
            "diplomacy_incoming_view": "Proposta Diplomatica",
            "category_policies_view": "Politiche",
            "megastructure_view": "Megastruttura",
            "waystation_view": "Stazione di Transito",
            "databank_window": "Banca Dati",
            "endscreen": "Fine Partita",
            "musicplayer": "Lettore Musicale",
            "additional_content": "Contenuti Aggiuntivi",
            "credits": "Crediti",
            "startup_info_view": "Informazioni Iniziali",
            "proxy_war_view": "Guerra per Procura",
            "the_shroud": "Il Sudario",
        }
        for name, expected_title in expected.items():
            win = WindowSnapshot(
                name=name,
                template_name=f"interface/{name}.gui",
                address=0x1000,
                source=name,
                visible=True,
                enabled=True,
                active=True,
                z_index=50,
                widgets=(_w(1, "close", WidgetKind.BUTTON, "", path=name),),
            )
            view = build_virtual_view(_snap(win))
            assert view is not None
            self.assertEqual(view.title, expected_title, f"Mismatch for {name}")
            self.assertTrue(any(i.item_id.endswith(":action:close") for i in view.items), f"Missing close for {name}")

    def test_event_view_handles_diplomatic_enclave_and_leader_variants(self) -> None:
        win = WindowSnapshot(
            name="event_window",
            template_name="interface/diplomacy_curator_event_view.gui",
            address=0x2000,
            source="event_window",
            visible=True,
            enabled=True,
            active=True,
            z_index=100,
            widgets=(
                _w(1, "heading", WidgetKind.TEXT, "Ordine dei Curatori", path="event"),
                _w(2, "alien_message", WidgetKind.TEXT, "Come possiamo aiutarvi?", path="event"),
                _w(3, "option_button", WidgetKind.BUTTON, "Acquista dati stellari", path="event/option_list/row_0"),
                _w(4, "hire_leader_button", WidgetKind.BUTTON, "", path="event"),
                _w(5, "speech_mute_checkbox", WidgetKind.CHECKBOX, "", path="event"),
            ),
        )
        view = build_virtual_view(_snap(win))
        assert view is not None
        self.assertEqual(view.subtitle, "Ordine dei Curatori")
        self.assertTrue(any(i.label == "Acquista dati stellari" for i in view.items))
        self.assertTrue(any(i.label == "Ingaggia leader" for i in view.items))
        self.assertTrue(any(i.kind == VirtualItemKind.CHECKBOX for i in view.items))

    def test_popup_dialog_preserves_editbox_and_extra_buttons(self) -> None:
        win = WindowSnapshot(
            name="popup_dialog",
            template_name="popup_dialog_zorder",
            address=0x3000,
            source="popup_dialog",
            visible=True,
            enabled=True,
            active=True,
            z_index=120,
            widgets=(
                _w(1, "title", WidgetKind.TEXT, "Rinomina Sistema", path="popup_dialog"),
                _w(2, "name_edit", WidgetKind.EDITBOX, "Sole", path="popup_dialog"),
                _w(3, "RandomizeButton", WidgetKind.BUTTON, "", path="popup_dialog"),
                _w(4, "AgreeAll", WidgetKind.BUTTON, "", path="popup_dialog"),
                _w(5, "DeclineButton", WidgetKind.BUTTON, "Annulla", path="popup_dialog"),
                _w(6, "AgreeButton", WidgetKind.BUTTON, "Conferma", path="popup_dialog"),
            ),
        )
        view = build_virtual_view(_snap(win))
        assert view is not None
        self.assertTrue(any(i.kind == VirtualItemKind.EDITBOX and i.value == "Sole" for i in view.items))
        self.assertTrue(any(i.label == "Casuale" for i in view.items))
        self.assertTrue(any(i.label == "Accetta tutto" for i in view.items))
        btns = [i.item_id for i in view.items if i.kind == VirtualItemKind.BUTTON]
        self.assertEqual(btns[0], "popup:decline")

    def test_empire_creation_spinner_does_not_crash(self) -> None:
        win = WindowSnapshot(
            name="customize_species_view",
            template_name="interface/customize_species_editors.gui",
            address=0x4000,
            source="customize_species_view",
            visible=True,
            enabled=True,
            active=True,
            z_index=40,
            widgets=(
                _w(1, "name_edit", WidgetKind.EDITBOX, "Umani", path="win"),
                _w(2, "my_spinner", WidgetKind.SPINNER, "", path="win"),
                _w(3, "back", WidgetKind.BUTTON, "Indietro", path="win"),
            ),
        )
        view = build_empire_creation_view(_snap(win), win)
        self.assertTrue(any(i.kind == VirtualItemKind.SPIN_OPTION for i in view.items))
