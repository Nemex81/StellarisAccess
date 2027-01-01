"""Anti-drift verification tests for bilingual EN/IT repository documentation."""

from __future__ import annotations

import importlib
import pathlib
import re
import sys
import unittest

_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
_APPMODULES = _REPO_ROOT / "addon" / "appModules"
if str(_APPMODULES) not in sys.path:
    sys.path.insert(0, str(_APPMODULES))

_DOC_PAIRS: tuple[tuple[str, str], ...] = (
    ("README.md", "README_ita.md"),
    ("CHANGELOG.md", "CHANGELOG_ita.md"),
    ("docs/ARCHITECTURE.md", "docs/ARCHITECTURE_ita.md"),
    ("docs/API.md", "docs/API_ita.md"),
)

_FORBIDDEN_LOCAL_PATTERNS: tuple[str, ...] = (
    r"C:\\Users\\nemex",
    r"D:\\RE\b",
    r"C:\\RE\b",
    r"ghp_[A-Za-z0-9]{10,}",
    r"github_pat_[A-Za-z0-9_]{10,}",
)

_BACKTICK_PATH_RE = re.compile(r"`((?:addon|scripts|tools|docs)/[A-Za-z0-9_./\-]+)`")

_DOCUMENTED_SYMBOLS: tuple[tuple[str, str], ...] = (
    ("stellaris_core.models", "ProviderStatus"),
    ("stellaris_core.models", "WidgetKind"),
    ("stellaris_core.models", "ScreenPoint"),
    ("stellaris_core.models", "GuiRect"),
    ("stellaris_core.models", "RawWidgetNode"),
    ("stellaris_core.models", "ViewportInfo"),
    ("stellaris_core.models", "WindowSnapshot"),
    ("stellaris_core.models", "ProbeSnapshot"),
    ("stellaris_core.models", "BodyDeposit"),
    ("stellaris_core.models", "SystemBodyMapIcon"),
    ("stellaris_core.views.models", "VirtualItemKind"),
    ("stellaris_core.views.models", "VirtualItem"),
    ("stellaris_core.views.models", "VirtualView"),
    ("stellaris_core.speech_priority", "SpeechPriority"),
    ("stellaris_core.speech_priority", "SpeechItem"),
    ("stellaris_core.speech_pipeline", "SpeechPipeline"),
    ("stellaris_core.speech_pipeline", "SpeechSink"),
    ("stellaris_core.announcement_feed", "FeedVerbosity"),
    ("stellaris_core.announcement_feed", "AnnouncementEntry"),
    ("stellaris_core.announcement_feed", "AnnouncementHistory"),
    ("stellaris_core.announcement_feed", "FeedDiffTracker"),
    ("stellaris_core.announcement_feed", "process_hud_feed_tick"),
    ("stellaris_core.settings_model", "AddonSettings"),
    ("stellaris_core.settings_model", "coerce_settings"),
    ("stellaris_core.settings_model", "normalize_language_code"),
    ("stellaris_core.settings_model", "reset_settings"),
    ("stellaris_core.update_model", "ReleaseInfo"),
    ("stellaris_core.update_model", "BootGraceTracker"),
    ("stellaris_core.update_model", "parse_github_release_payload"),
    ("stellaris_core.update_model", "parse_sha256_for_asset"),
    ("stellaris_core.update_model", "validate_addon_manifest_text"),
    ("stellaris_core.quicksave_flow", "QuicksaveState"),
    ("stellaris_core.quicksave_flow", "trigger_quicksave"),
    ("stellaris_core.quicksave_flow", "tick_quicksave"),
    ("stellaris_core.quicksave_flow", "is_quicksave_silencing"),
    ("stellaris_core.navigation", "NavigationState"),
    ("stellaris_core.navigation", "normalize_volatile_label"),
    ("stellaris_core.telemetry", "TelemetryLogger"),
    ("stellaris_core.telemetry", "TelemetryRecorder"),
    ("stellaris_core.controller", "AccessibilityController"),
    ("stellaris_core.views.builder", "build_virtual_view"),
    ("stellaris_platform.oldgui_reader", "OldGuiMemoryProvider"),
    ("stellaris_platform.galaxy_reader", "GalaxyMemoryProvider"),
    ("stellaris_platform.action_executor", "Win32ActionExecutor"),
    ("stellaris_platform.nvda_speech", "NvdaSpeechSink"),
    ("stellaris_platform.bookmark_store", "JsonBookmarkStore"),
    ("stellaris_platform.localisation_loader", "StellarisLocalisationResolver"),
    ("stellaris_platform.update_manager", "UpdateManager"),
    ("stellaris_platform.runtime_logger", "RuntimeFileLogger"),
    ("stellaris_platform.message_reader", "HudMessageData"),
    ("stellaris_platform.message_reader", "format_hud_message_text"),
    ("stellaris_platform.numpad_keymap", "is_numlock_on"),
    ("stellaris_platform.numpad_keymap", "is_numpad_gesture"),
    ("stellaris_platform.multiplayer_reader", "enrich_multiplayer_windows"),
    ("stellaris_core.views.multiplayer_views", "build_multiplayer_browser_view"),
    ("stellaris_core.views.multiplayer_views", "format_multiplayer_summary"),
)


class TestDocsArchitectureApi(unittest.TestCase):
    def test_bilingual_doc_pairs_encoding_and_reciprocal_links(self) -> None:
        for en_rel, it_rel in _DOC_PAIRS:
            en_path = _REPO_ROOT / en_rel
            it_path = _REPO_ROOT / it_rel
            self.assertTrue(en_path.is_file(), f"Missing {en_rel}")
            self.assertTrue(it_path.is_file(), f"Missing {it_rel}")

            en_raw = en_path.read_bytes()
            it_raw = it_path.read_bytes()
            self.assertFalse(en_raw.startswith(b"\xef\xbb\xbf"), f"BOM in {en_rel}")
            self.assertFalse(it_raw.startswith(b"\xef\xbb\xbf"), f"BOM in {it_rel}")
            self.assertNotIn(b"\n", en_raw.replace(b"\r\n", b""), f"Non-CRLF in {en_rel}")
            self.assertNotIn(b"\n", it_raw.replace(b"\r\n", b""), f"Non-CRLF in {it_rel}")

            en_txt = en_raw.decode("utf-8")
            it_txt = it_raw.decode("utf-8")
            self.assertIn(it_path.name, en_txt, f"{en_rel} missing link to {it_path.name}")
            self.assertIn(en_path.name, it_txt, f"{it_rel} missing link to {en_path.name}")

            for pat in _FORBIDDEN_LOCAL_PATTERNS:
                self.assertIsNone(re.search(pat, en_txt, re.I), f"Private leak '{pat}' in {en_rel}")
                self.assertIsNone(re.search(pat, it_txt, re.I), f"Private leak '{pat}' in {it_rel}")

            for arrow in ("->", "<-", "\u2192", "\u2190", "\u21d2", "\u21d0"):
                self.assertNotIn(arrow, it_txt, f"Visual arrow {arrow!r} found in {it_rel}")

    def test_no_ascii_box_tables_in_architecture_and_api_docs(self) -> None:
        for rel in ("docs/ARCHITECTURE.md", "docs/ARCHITECTURE_ita.md", "docs/API.md", "docs/API_ita.md"):
            txt = (_REPO_ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("+---+", txt, f"ASCII 2D table found in {rel}")

    def test_concrete_repo_paths_in_architecture_and_api_exist(self) -> None:
        checked = 0
        for rel in ("docs/ARCHITECTURE.md", "docs/API.md"):
            txt = (_REPO_ROOT / rel).read_text(encoding="utf-8")
            for m in _BACKTICK_PATH_RE.finditer(txt):
                candidate = m.group(1)
                if "*" in candidate or "<" in candidate or ">" in candidate:
                    continue
                target = _REPO_ROOT / candidate
                self.assertTrue(target.exists(), f"Missing path `{candidate}` referenced in {rel}")
                checked += 1
        self.assertGreaterEqual(checked, 40)

    def test_documented_public_symbols_exist_and_appear_in_api_doc(self) -> None:
        api_txt = (_REPO_ROOT / "docs" / "API.md").read_text(encoding="utf-8")
        for mod_name, sym_name in _DOCUMENTED_SYMBOLS:
            mod = importlib.import_module(mod_name)
            self.assertTrue(hasattr(mod, sym_name), f"Symbol {mod_name}.{sym_name} missing in code")
            self.assertIn(sym_name, api_txt, f"Symbol {sym_name} missing from docs/API.md")


if __name__ == "__main__":
    unittest.main()
