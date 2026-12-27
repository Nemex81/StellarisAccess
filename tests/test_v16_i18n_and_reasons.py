"""v1.6.0 tests: dynamic localization discovery, reason translation, text cleaner, widget labels."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

_ADDON_MODS = Path(__file__).resolve().parent.parent / "addon" / "appModules"
if str(_ADDON_MODS) not in sys.path:
    sys.path.insert(0, str(_ADDON_MODS))

from stellaris_core.models import GuiRect, ProviderStatus, RawWidgetNode, ScreenPoint, WidgetKind
from stellaris_core.reason_labels import translate_reason_it, translate_status_it
from stellaris_core.text_cleaner import clean_stellaris_text
from stellaris_core.widget_labels import is_decorative_widget, resolve_widget_label
from stellaris_platform.localisation_loader import StellarisLocalisationResolver, discover_stellaris_localisation_dirs


def _w(name: str, kind: WidgetKind, text: str = "", path: str = "win/panel", sprite: str = "") -> RawWidgetNode:
    return RawWidgetNode(
        address=0x1000,
        name=name,
        kind=kind,
        text=text,
        visible=True,
        enabled=True,
        transparent=False,
        checked=False if kind == WidgetKind.CHECKBOX else None,
        focused=False,
        covered=False,
        z_index=10,
        rect=GuiRect(10.0, 20.0, 40.0, 30.0, ScreenPoint(30, 35)),
        container_path=f"{path}/{name}",
        sprite_name=sprite,
    )


class TestV16I18NAndReasons(unittest.TestCase):
    def test_translate_status_and_reasons_italian(self) -> None:
        self.assertEqual(translate_status_it(ProviderStatus.READY), "pronto")
        self.assertEqual(translate_status_it(ProviderStatus.DETACHED), "non agganciato")
        self.assertEqual(translate_status_it(ProviderStatus.SCHEMA_MISMATCH), "versione non compatibile")
        self.assertEqual(translate_status_it(ProviderStatus.READ_ERROR), "errore di lettura")
        self.assertEqual(translate_reason_it("ok"), "")
        self.assertEqual(translate_reason_it("target_window_not_foreground"), "finestra di Stellaris non in primo piano")
        self.assertEqual(
            translate_reason_it("client_point_out_of_bounds: (1600,200) outside (1536,864)"),
            "coordinate del controllo fuori dalla finestra",
        )
        self.assertEqual(translate_reason_it("unknown_internal_code_xyz"), "operazione non riuscita")

    def test_text_cleaner_extended_icons_no_raw_english(self) -> None:
        raw = "Potenza £military_power£ 120, £trigger_yes£ £trigger_no£, £ship_stats_hitpoints£ 300, £biomass£ 10, £job_miner£"
        cleaned = clean_stellaris_text(raw)
        self.assertIn("Potenza militare", cleaned)
        self.assertIn("Sì", cleaned)
        self.assertIn("No", cleaned)
        self.assertIn("Scafo", cleaned)
        self.assertIn("Biomassa", cleaned)
        self.assertNotIn("military power", cleaned)
        self.assertNotIn("trigger yes", cleaned)
        self.assertNotIn("job miner", cleaned)

    def test_widget_labels_never_leak_raw_english_and_keep_row_bg(self) -> None:
        self.assertFalse(is_decorative_widget(_w("bg", WidgetKind.BUTTON, "", path="win/list/row_0")))
        self.assertTrue(is_decorative_widget(_w("bg", WidgetKind.BUTTON, "", path="win")))
        self.assertTrue(is_decorative_widget(_w("stellarisita_logo", WidgetKind.BUTTON, "X", path="frontend")))
        self.assertEqual(
            resolve_widget_label(_w("toggle_weird_internal_flag", WidgetKind.BUTTON, ""), fallback_index=7),
            "Pulsante 7",
        )
        self.assertEqual(
            resolve_widget_label(_w("btn_x", WidgetKind.BUTTON, "", sprite="GFX_unknown_widget_xyz"), fallback_index=3),
            "Pulsante 3",
        )
        self.assertEqual(resolve_widget_label(_w("leader_pool_close", WidgetKind.BUTTON, "")), "Chiudi")

    def test_localisation_fallbacks_italian(self) -> None:
        loc = StellarisLocalisationResolver(entries={})
        self.assertEqual(loc.resolve("sc_black_hole"), "Buco nero")
        self.assertEqual(loc.resolve("pc_continental"), "Pianeta continentale")
        self.assertEqual(loc.resolve("pc_relic_world"), "Mondo reliquia")
        self.assertEqual(loc.resolve_alert("GFX_alert_no_research"), "Nessuna ricerca attiva")
        self.assertEqual(loc.resolve_alert("GFX_alert_custom_unknown"), "Avviso attivo")
        self.assertEqual(loc.resolve_message_key("MESSAGE_SURVEY_COMPLETE"), "Rilevamento completato")
        self.assertEqual(loc.resolve_message_key("UNKNOWN_RAW_KEY"), "Notifica di gioco")

    def test_discover_localisation_dirs_returns_tuple(self) -> None:
        dirs = discover_stellaris_localisation_dirs(None)
        self.assertIsInstance(dirs, tuple)
        self.assertGreaterEqual(len(dirs), 1)
