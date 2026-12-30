"""Unit tests for Fase 8 Lotto 9: OBS-F8-09 anti-flicker, feed extraction, idle tutorial guard, and UX polish."""

from __future__ import annotations

import pathlib
import re
import sys
import unittest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

from stellaris_core import i18n, quicksave_flow
from stellaris_core.announcement_feed import (
    AnnouncementHistory,
    FeedDiffTracker,
    FeedVerbosity,
    process_hud_feed_tick,
)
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
from stellaris_core.views.diplomacy_view import build_contacts_view
from stellaris_core.views.empire_mod_views import format_semantic_summary
from stellaris_core.views.fleet_extra_views import build_home_base_view
from stellaris_core.views.ingame_hud_view import format_alerts_summary
from stellaris_core.views.models import VirtualItem, VirtualItemKind, VirtualView
from stellaris_core.views.system_meta_views import build_credits_view, build_databank_view
from stellaris_platform.localisation_loader import _RELEVANT_SUFFIXES, StellarisLocalisationResolver
from stellaris_platform.message_reader import format_hud_message_text
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider


class _StubMem:
    def read_bytes(self, _addr: int, _size: int) -> bytes | None:
        return None


class _RecSpeech:
    def __init__(self) -> None:
        self.messages: list[str] = []

    def say(self, text: str, **_kwargs) -> None:
        self.messages.append(text)


def _snap(win: WindowSnapshot) -> ProbeSnapshot:
    vp = ViewportInfo(1280, 720, 1.0, 1.0, 1280, 720, 0, 0)
    return ProbeSnapshot(ProviderStatus.READY, "ok", 1.0, 1, "4.6.2", win.name, 0, vp, (win,), 0.5, {})


def _hud(items: tuple[VirtualItem, ...]) -> VirtualView:
    return VirtualView("maingui", "HUD", "2267.01.01, Velocissima", ("Avvisi",), items, False)


class TestLotto9HardeningAndUx(unittest.TestCase):
    def setUp(self) -> None:
        i18n.set_language("it")

    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_feed_diff_suppresses_obs_f8_09_downgrade_and_flicker(self) -> None:
        tracker = FeedDiffTracker()
        full = VirtualItem("hud:msg:message_aaa", "Nuovo Tratto Negativo: Dolores Muwanga Ha preso un tratto negativo", "", VirtualItemKind.BUTTON, True, None, False, "Avvisi", None)
        short = VirtualItem("hud:msg:message_aaa", "Nuovo Tratto Negativo", "", VirtualItemKind.BUTTON, True, None, False, "Avvisi", None)
        emb = VirtualItem("hud:msg:message_bbb", "Stabilire un'Ambasciata", "", VirtualItemKind.BUTTON, True, None, False, "Avvisi", None)
        tracker.seed(_hud((full, emb)))

        # OBS-F8-09: Tier-1 -> Tier-2 title downgrade on teardown must NOT re-announce
        self.assertEqual(tracker.diff(_hud((short, emb))), ([], []))

        # 1-frame Z-order flicker: item disappears for 1 poll then reappears with same ID & label
        self.assertEqual(tracker.diff(_hud((short,))), ([], []))
        self.assertEqual(tracker.diff(_hud((short, emb))), ([], []))

        # Completely different label on same ID MUST still be detected (compat with test_lotto12a)
        changed = VirtualItem("hud:msg:message_aaa", "Guerra dichiarata", "", VirtualItemKind.BUTTON, True, None, False, "Avvisi", None)
        _alerts, new_msgs = tracker.diff(_hud((changed, emb)))
        self.assertEqual([i.label for i in new_msgs], ["Guerra dichiarata"])

        # After reset, re-seeding allows fresh notifications
        tracker.reset()
        self.assertEqual(tracker.diff(_hud((emb,))), ([], []))

    def test_process_hud_feed_tick_records_all_simultaneous_messages(self) -> None:
        tracker = FeedDiffTracker()
        hist = AnnouncementHistory(max_entries=100)
        sp = _RecSpeech()
        tracker.seed(_hud(()))
        m1 = VirtualItem("hud:msg:message_1", "Ricerca fisica completata", "", VirtualItemKind.BUTTON, True, None, False, "Avvisi", None)
        m2 = VirtualItem("hud:msg:message_2", "Costruzione completata", "", VirtualItemKind.BUTTON, True, None, False, "Avvisi", None)
        m3 = VirtualItem("hud:msg:message_3", "Leader salito di livello", "", VirtualItemKind.BUTTON, True, None, False, "Avvisi", None)

        spd, ids = process_hud_feed_tick(
            hud_view=_hud((m1, m2, m3)),
            last_hud_speed="Normale",
            extract_speed_fn=lambda _v: "Velocissima",
            feed_tracker=tracker,
            feed_history=hist,
            feed_verbosity=FeedVerbosity.STANDARD,
            speech=sp,
            now_ts=100.0,
            max_spoken_msgs=2,
        )
        self.assertEqual(spd, "Velocissima")
        self.assertEqual(ids, {"hud:msg:message_1", "hud:msg:message_2", "hud:msg:message_3"})
        # All 3 notifications recorded in history (+ speed change = 4)
        self.assertEqual(len(hist), 4)
        # Only up to 2 notifications spoken to avoid flooding (+ speed change = 3)
        self.assertEqual(len(sp.messages), 3)

    def test_idle_tutorial_docked_guard(self) -> None:
        provider = OldGuiMemoryProvider(reader=_StubMem(), localisation=StellarisLocalisationResolver(entries={}))
        rect = GuiRect(10, 10, 80, 30, ScreenPoint(50, 25))
        main_win = WindowSnapshot("maingui", "interface/main.gui", 0x1000, "maingui", True, True, False, 1, (RawWidgetNode(1, "time", WidgetKind.TEXT, "2267.01.01", True, True, False, None, False, False, 1, rect, "main/time"),))
        tut_empty = WindowSnapshot("tutorial_mission_window_docked", "interface/hud_tutorial.gui", 0x2000, "tutorial_mission_window_docked", True, True, False, 5, (RawWidgetNode(2, "close", WidgetKind.BUTTON, "", True, True, False, None, False, False, 5, rect, "tut/close"),))
        active, _ = provider._apply_active_and_coverage([main_win, tut_empty])
        self.assertEqual(active, "maingui")

        tut_active = WindowSnapshot(
            "tutorial_mission_window_docked",
            "interface/hud_tutorial.gui",
            0x2000,
            "tutorial_mission_window_docked",
            True, True, False, 5,
            (
                RawWidgetNode(2, "title", WidgetKind.TEXT, "Esplora la galassia", True, True, False, None, False, False, 5, rect, "tut/title"),
                RawWidgetNode(3, "next", WidgetKind.BUTTON, "Avanti", True, True, False, None, False, False, 5, rect, "tut/next"),
                RawWidgetNode(4, "close", WidgetKind.BUTTON, "Chiudi", True, True, False, None, False, False, 5, rect, "tut/close"),
            ),
        )
        active2, _ = provider._apply_active_and_coverage([main_win, tut_active])
        self.assertEqual(active2, "tutorial_mission_window_docked")

    def test_ux_polish_obs_f8_01_03_04_05(self) -> None:
        rect = GuiRect(10, 10, 80, 30, ScreenPoint(50, 25))
        # OBS-F8-03: databank_window tts_button long native text + filter_edit override
        db_win = WindowSnapshot(
            "databank_window", "interface/databank.gui", 0x1000, "databank_window", True, True, True, 1,
            (
                RawWidgetNode(1, "tts_button", WidgetKind.BUTTON, "Questa è una descrizione lunghissima del pulsante di lettura con sintesi vocale nativa del gioco", True, True, False, None, False, False, 1, rect, "db/tts_button"),
                RawWidgetNode(2, "filter_edit", WidgetKind.EDITBOX, "", True, True, False, None, False, False, 1, rect, "db/filter_edit"),
                RawWidgetNode(3, "close", WidgetKind.BUTTON, "Chiudi", True, True, False, None, False, False, 1, rect, "db/close"),
            ),
        )
        db_view = build_databank_view(_snap(db_win), db_win)
        by_id = {i.item_id: i for i in db_view.items}
        self.assertEqual(by_id["databank:action:tts"].label, "Leggi con sintesi nativa")
        edit_items = [i for i in db_view.items if i.kind == VirtualItemKind.EDITBOX]
        self.assertTrue(edit_items)
        self.assertEqual(edit_items[0].label, "Cerca nella Banca Dati")

        # OBS-F8-04: home_base_view close button forced label
        hb_win = WindowSnapshot(
            "home_base_view", "interface/home_base.gui", 0x2000, "home_base_view", True, True, True, 1,
            (RawWidgetNode(1, "close", WidgetKind.BUTTON, "Seleziona Casa Base", True, True, False, None, False, False, 1, rect, "hb/close"),),
        )
        hb_view = build_home_base_view(_snap(hb_win), hb_win)
        hb_close = next(i for i in hb_view.items if i.item_id == "home_base:action:close")
        self.assertEqual(hb_close.label, "Chiudi Base Natale")

        # OBS-F8-05: credits summary omits duplicated "Crediti:" prefix
        cr_win = WindowSnapshot(
            "credits", "interface/credits.gui", 0x3000, "credits", True, True, True, 1,
            (RawWidgetNode(1, "text", WidgetKind.TEXT, "Stellaris Traduzione Italiana", True, True, False, None, False, False, 1, rect, "cr/text"),),
        )
        cr_sum = format_semantic_summary(build_credits_view(_snap(cr_win), cr_win))
        self.assertNotIn("Crediti: ", cr_sum)
        self.assertIn("Stellaris Traduzione Italiana", cr_sum)

        # OBS-F8-01: galaxy_view excludes non-clickable flag buttons with target_point=None
        gv_win = WindowSnapshot(
            "galaxy_view", "interface/galaxy.gui", 0x4000, "galaxy_view", True, True, True, 1,
            (
                RawWidgetNode(1, "selected_empire_flag", WidgetKind.BUTTON, "", True, True, False, None, False, False, 1, None, "gv/selected_empire_flag"),
                RawWidgetNode(2, "flag", WidgetKind.BUTTON, "", True, True, False, None, False, False, 1, None, "gv/row_0/flag"),
                RawWidgetNode(3, "open_diplo", WidgetKind.BUTTON, "Apri Diplomazia", True, True, False, None, False, False, 1, rect, "gv/open_diplo"),
            ),
        )
        gv_view = build_contacts_view(_snap(gv_win), gv_win)
        names = [i.raw_path for i in gv_view.items]
        self.assertNotIn("gv/selected_empire_flag", names)
        self.assertNotIn("gv/row_0/flag", names)
        self.assertIn("gv/open_diplo", names)

    def test_format_hud_message_suppresses_lowercase_raw_loc_key(self) -> None:
        loc = StellarisLocalisationResolver(entries={"MESSAGE_ETHIC_SHIFT_TITLE": "Etica Totalitaria Adottata"})
        var_re = re.compile(r"\$([A-Za-z0-9_.\-]+)(?:\|[^$]*)?\$")
        out = format_hud_message_text(
            loc=loc,
            title_keys=("MESSAGE_ETHIC_SHIFT_TITLE",),
            desc_key="factions.2000.desc_type",
            var_pairs=(),
            extra_text="",
            icon_sprite="",
            fallback_map={},
            var_pattern=var_re,
        )
        self.assertEqual(out, "Etica Totalitaria Adottata")

    def test_format_hud_message_strips_click_hint_and_suppresses_unresolved_scope(self) -> None:
        loc = StellarisLocalisationResolver(
            entries={
                "MESSAGE_ETHIC_SHIFT_TITLE": "Etica Totalitaria Adottata",
                "factions.2000.desc_type": "[TargetFaction.Owner.GetName] ha abbracciato una nuova etica. $LEFT_CLICK_TO_OPEN_DIPLOMACY$",
                "MESSAGE_CLEAN_DESC": "Proposta diplomatica in scadenza. $LEFT_CLICK_TO_OPEN_DIPLOMACY$",
            }
        )
        var_re = re.compile(r"\$([A-Za-z0-9_.\-]+)(?:\|[^$]*)?\$")
        # Unresolved [Scope.GetX] fails closed to clean title only
        unresolved = format_hud_message_text(
            loc=loc,
            title_keys=("MESSAGE_ETHIC_SHIFT_TITLE",),
            desc_key="factions.2000.desc_type",
            var_pairs=(),
            extra_text="",
            icon_sprite="",
            fallback_map={},
            var_pattern=var_re,
        )
        self.assertEqual(unresolved, "Etica Totalitaria Adottata")

        # Valid description keeps text and strips only $LEFT_CLICK_...$
        clean = format_hud_message_text(
            loc=loc,
            title_keys=("MESSAGE_ETHIC_SHIFT_TITLE",),
            desc_key="MESSAGE_CLEAN_DESC",
            var_pairs=(),
            extra_text="",
            icon_sprite="",
            fallback_map={},
            var_pattern=var_re,
        )
        self.assertEqual(clean, "Etica Totalitaria Adottata: Proposta diplomatica in scadenza")

    def test_format_alerts_summary_no_double_period_or_period_comma(self) -> None:
        a1 = VirtualItem("hud:alert:1", "Ricerca Ingegneristica: pronta.", "", VirtualItemKind.BUTTON, True, None, False, "Avvisi", None)
        a2 = VirtualItem("hud:alert:2", "Attesa risposta...", "", VirtualItemKind.BUTTON, True, None, False, "Avvisi", None)
        a3 = VirtualItem("hud:alert:3", "Percorso disponibile!", "", VirtualItemKind.BUTTON, True, None, False, "Avvisi", None)
        a4 = VirtualItem("hud:msg:1", "Leader Morto: servizio terminato.", "", VirtualItemKind.BUTTON, True, None, False, "Avvisi", None)
        out = format_alerts_summary(_hud((a1, a2, a3, a4)))
        self.assertNotIn(".,", out.replace("...,", ""))
        self.assertNotIn("..", out.replace("...", ""))
        self.assertIn("Attesa risposta...", out)
        self.assertIn("Percorso disponibile!", out)
        self.assertTrue(out.endswith("servizio terminato."))

    def test_resolve_alert_suppresses_unresolved_scope_in_instant(self) -> None:
        loc = StellarisLocalisationResolver(
            entries={
                "alert_breach_title": "Violazione delle Leggi Galattiche",
                "alert_breach_instant": "Al momento siamo in violazione delle Leggi Galattiche del Consiglio [global_event_country.GetGalCommunityOrGalImperium]!",
            }
        )
        self.assertEqual(loc.resolve_alert("GFX_alert_breach"), "Violazione delle Leggi Galattiche")

    def test_localisation_loader_loads_cap_suffix_keys(self) -> None:
        self.assertIn("_cap", _RELEVANT_SUFFIXES)
        loc = StellarisLocalisationResolver(
            entries={
                "spiritualism_cap": "Spiritualismo",
                "MESSAGE_ETHIC_RISE_TITLE": "Ascesa dello $spiritualism_cap$",
            }
        )
        self.assertEqual(loc.resolve("MESSAGE_ETHIC_RISE_TITLE"), "Ascesa dello Spiritualismo")

    def test_quicksave_wait_pause_retries_escape_once_after_delay(self) -> None:
        now = [10.0]
        esc_calls: list[int] = []
        clicks: list[tuple[int, int]] = []

        class _Ex:
            def send_key_vk(self, vk: int) -> tuple[bool, str]:
                esc_calls.append(vk)
                return (True, "ok")

            def click_client(self, x: int, y: int) -> tuple[bool, str]:
                clicks.append((x, y))
                return (True, "ok")

        class _Sp:
            def say(self, *_a, **_kw) -> None:
                pass

            def beep(self, *_a, **_kw) -> None:
                pass

        class _Tel:
            def record_event(self, *_a, **_kw) -> None:
                pass

        class _Ctrl:
            def __init__(self) -> None:
                self._clock = lambda: now[0]
                self._executor = _Ex()
                self._speech = _Sp()
                self._telemetry = _Tel()
                self._qs_state = quicksave_flow.QuicksaveState(
                    stage="wait_pause",
                    stage_started_at=10.0,
                    action_sent_at=10.0,
                    opened_pause=True,
                )

        ctrl = _Ctrl()
        hud = _hud(())
        # Too early: no retry
        now[0] = 11.0
        quicksave_flow.tick_quicksave(ctrl, hud)
        self.assertEqual(esc_calls, [])
        # After >= 1.6s: retry Escape exactly once
        now[0] = 11.8
        quicksave_flow.tick_quicksave(ctrl, hud)
        self.assertEqual(esc_calls, [0x1B])
        # Second delay: must NOT retry again
        now[0] = 13.6
        quicksave_flow.tick_quicksave(ctrl, hud)
        self.assertEqual(esc_calls, [0x1B])
        # Once pause_menu arrives, click Save Game normally
        pause_save = VirtualItem("pause:save", "Salva Partita", "", VirtualItemKind.BUTTON, True, None, False, "Menu", ScreenPoint(500, 200))
        pause_v = VirtualView("pause_menu", "Menu di Pausa", "", ("Menu",), (pause_save,), True)
        quicksave_flow.tick_quicksave(ctrl, pause_v)
        self.assertEqual(clicks, [(500, 200)])
        self.assertEqual(ctrl._qs_state.stage, "wait_save_view")


if __name__ == "__main__":
    unittest.main()
