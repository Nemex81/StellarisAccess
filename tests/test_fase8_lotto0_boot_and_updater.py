"""Unit tests for Fase 8 Lotto 0: BootGraceTracker, startup banner, and GitHub Releases updater."""

from __future__ import annotations

import hashlib
import io
import pathlib
import sys
import tempfile
import unittest
import zipfile

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "addon" / "appModules"))

from stellaris_core import i18n
from stellaris_core.controller import AccessibilityController
from stellaris_core.models import ProbeSnapshot, ProviderStatus
from stellaris_core.settings_model import AddonSettings, coerce_settings
from stellaris_core.speech_pipeline import SpeechPipeline
from stellaris_core.update_model import (
    BootGraceTracker,
    format_startup_banner,
    is_allowed_https_url,
    is_newer_version,
    parse_github_release_payload,
    parse_semver,
    parse_sha256_for_asset,
    validate_addon_manifest_text,
)
from stellaris_platform.update_manager import verify_downloaded_addon_zip


class _Sink:
    def __init__(self) -> None:
        self.spoken: list[str] = []

    def speak(self, text: str, *, interrupt: bool = True, braille: bool = True) -> None:
        self.spoken.append(text)

    def tone(self, *_a, **_kw) -> None:
        pass

    def cancel(self) -> None:
        pass


class _SeqProvider:
    def __init__(self, snaps: list[ProbeSnapshot]) -> None:
        self._snaps = list(snaps)
        self._idx = 0

    def read_snapshot(self) -> ProbeSnapshot:
        s = self._snaps[min(self._idx, len(self._snaps) - 1)]
        self._idx += 1
        return s


class _NoopExec:
    def click_client(self, *_a, **_kw):
        return (True, "ok")

    def send_key_vk(self, *_a, **_kw):
        return (True, "ok")


class TestFase8Lotto0BootAndUpdater(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("it")

    def test_boot_grace_suppresses_initial_invalid_gpgui_then_alerts(self) -> None:
        tracker = BootGraceTracker(grace_sec=60.0)
        self.assertTrue(tracker.should_suppress_read_error(ProviderStatus.READ_ERROR, "invalid_g_pGui", 100.0))
        self.assertTrue(tracker.should_suppress_read_error(ProviderStatus.READ_ERROR, "invalid_g_pGui", 159.0))
        self.assertFalse(tracker.should_suppress_read_error(ProviderStatus.READ_ERROR, "other_err", 120.0))
        self.assertFalse(tracker.should_suppress_read_error(ProviderStatus.READ_ERROR, "invalid_g_pGui", 160.0))
        tracker.mark_ready()
        self.assertFalse(tracker.should_suppress_read_error(ProviderStatus.READ_ERROR, "invalid_g_pGui", 101.0))

    def test_controller_suppresses_boot_read_error_and_speaks_after_grace(self) -> None:
        now = [100.0]
        err_snap = ProbeSnapshot(ProviderStatus.READ_ERROR, "invalid_g_pGui", 100.0, 123, "4.6.2", "", 0, None, (), 0.1, {})
        ready_snap = ProbeSnapshot(ProviderStatus.READY, "ok", 110.0, 123, "4.6.2", "", 0, None, (), 0.1, {})
        sink = _Sink()
        ctrl = AccessibilityController(
            provider=_SeqProvider([err_snap, err_snap, ready_snap, err_snap]),
            executor=_NoopExec(),
            speech=SpeechPipeline(sink=sink, clock=lambda: now[0]),
            clock=lambda: now[0],
        )
        ctrl.poll_once()
        self.assertEqual(sink.spoken, [])
        now[0] = 170.0
        ctrl.poll_once()
        self.assertEqual(len(sink.spoken), 1)
        self.assertIn("Lettura memoria", sink.spoken[0])
        ctrl.poll_once()  # READY
        sink.spoken.clear()
        now[0] = 180.0
        ctrl.poll_once()  # READ_ERROR after READY -> immediately announced
        self.assertEqual(len(sink.spoken), 1)

    def test_startup_banner_and_semver(self) -> None:
        i18n.set_language("it")
        self.assertEqual(format_startup_banner("v1.9.1"), "StellarisAccess versione 1.9.1.")
        i18n.set_language("en")
        self.assertEqual(format_startup_banner("1.9.1"), "StellarisAccess version 1.9.1.")
        self.assertEqual(parse_semver("v1.10.2"), (1, 10, 2))
        self.assertTrue(is_newer_version("1.10.0", "1.9.9"))
        self.assertFalse(is_newer_version("1.9.0", "1.9.0"))
        self.assertFalse(is_newer_version("1.8.6", "1.9.0"))

    def test_url_allowlist_and_release_payload_parsing(self) -> None:
        self.assertTrue(is_allowed_https_url("https://github.com/Nemex81/StellarisAccess/releases/download/v2.0.0/stellaris-2.0.0.nvda-addon"))
        self.assertFalse(is_allowed_https_url("http://github.com/evil.nvda-addon"))
        self.assertFalse(is_allowed_https_url("https://evil.example.com/stellaris-2.0.0.nvda-addon"))

        payload = {
            "tag_name": "v2.0.0",
            "draft": False,
            "prerelease": False,
            "body": "Linea 1\nLinea 2",
            "html_url": "https://github.com/Nemex81/StellarisAccess/releases/tag/v2.0.0",
            "assets": [
                {
                    "name": "stellaris-2.0.0.nvda-addon",
                    "browser_download_url": "https://github.com/Nemex81/StellarisAccess/releases/download/v2.0.0/stellaris-2.0.0.nvda-addon",
                },
                {
                    "name": "stellaris-2.0.0.nvda-addon.sha256",
                    "browser_download_url": "https://github.com/Nemex81/StellarisAccess/releases/download/v2.0.0/stellaris-2.0.0.nvda-addon.sha256",
                },
            ],
        }
        rel = parse_github_release_payload(payload, "1.9.1")
        self.assertIsNotNone(rel)
        self.assertEqual(rel.version, "2.0.0")
        self.assertTrue(rel.sha256_url.endswith(".sha256"))
        self.assertIsNone(parse_github_release_payload(payload, "2.0.0"))
        self.assertIsNone(parse_github_release_payload({**payload, "prerelease": True}, "1.9.1"))

    def test_sha256_manifest_and_zip_verification(self) -> None:
        digest = "a" * 64
        self.assertEqual(
            parse_sha256_for_asset(f"{digest}  stellaris-2.0.0.nvda-addon\n", "stellaris-2.0.0.nvda-addon"),
            digest,
        )
        ok, reason = validate_addon_manifest_text("name = stellaris\nversion = 2.0.0\n", "2.0.0")
        self.assertTrue(ok, reason)
        self.assertFalse(validate_addon_manifest_text("name = other\nversion = 2.0.0\n", "2.0.0")[0])

        with tempfile.TemporaryDirectory() as tmp:
            zp = pathlib.Path(tmp) / "stellaris-2.0.0.nvda-addon"
            with zipfile.ZipFile(zp, "w") as zf:
                zf.writestr("manifest.ini", "name = stellaris\nversion = 2.0.0\n")
            real_sha = hashlib.sha256(zp.read_bytes()).hexdigest()
            self.assertTrue(verify_downloaded_addon_zip(zp, "2.0.0", real_sha)[0])
            self.assertFalse(verify_downloaded_addon_zip(zp, "2.0.0", "0" * 64)[0])

    def test_settings_update_fields_coerce(self) -> None:
        cfg = coerce_settings({"check_updates_on_startup": False, "ignored_update_version": "2.0.0"})
        self.assertFalse(cfg.check_updates_on_startup)
        self.assertEqual(cfg.ignored_update_version, "2.0.0")
        self.assertTrue(AddonSettings().check_updates_on_startup)


if __name__ == "__main__":
    unittest.main()
