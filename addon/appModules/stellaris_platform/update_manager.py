"""Async GitHub Releases updater and startup version announcer for StellarisAccess."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import urllib.error
import urllib.request
import zipfile

try:
    from ..stellaris_core import i18n as _i18n
    from ..stellaris_core.speech_priority import SpeechPriority
    from ..stellaris_core.update_model import (
        DEFAULT_UPDATE_REPO,
        MAX_ADDON_DOWNLOAD_BYTES,
        ReleaseInfo,
        format_startup_banner,
        is_allowed_https_url,
        parse_github_release_payload,
        parse_sha256_for_asset,
        validate_addon_manifest_text,
    )
    from ..stellaris_core.version import ADDON_VERSION
except ImportError:
    from stellaris_core import i18n as _i18n
    from stellaris_core.speech_priority import SpeechPriority
    from stellaris_core.update_model import (
        DEFAULT_UPDATE_REPO,
        MAX_ADDON_DOWNLOAD_BYTES,
        ReleaseInfo,
        format_startup_banner,
        is_allowed_https_url,
        parse_github_release_payload,
        parse_sha256_for_asset,
        validate_addon_manifest_text,
    )
    from stellaris_core.version import ADDON_VERSION

_USER_AGENT = f"StellarisAccess/{ADDON_VERSION} (NVDA Add-on Updater)"
_ACTIVE_UPDATE_DIALOG = None


def _log_info(app, msg: str) -> None:
    logger = getattr(app, "_logger", None)
    if logger is not None and hasattr(logger, "log_info"):
        logger.log_info("updater", msg)


def _log_warn(app, msg: str) -> None:
    logger = getattr(app, "_logger", None)
    if logger is not None and hasattr(logger, "log_warning"):
        logger.log_warning("updater", msg)


def _say(app, msg: str, *, priority=SpeechPriority.STATUS, interrupt: bool = False) -> None:
    sp = getattr(app, "_speech", None)
    if sp is None or not hasattr(sp, "say"):
        return
    try:
        import wx

        if hasattr(wx, "IsMainThread") and hasattr(wx, "CallAfter") and not wx.IsMainThread():
            wx.CallAfter(sp.say, msg, priority=priority, interrupt=interrupt)
            return
    except Exception:
        pass
    sp.say(msg, priority=priority, interrupt=interrupt)


def close_update_dialog() -> None:
    """Safely close any open update prompt dialog during AppModule termination."""
    global _ACTIVE_UPDATE_DIALOG
    dlg = _ACTIVE_UPDATE_DIALOG
    _ACTIVE_UPDATE_DIALOG = None
    if dlg is None:
        return
    try:
        import wx

        if hasattr(dlg, "IsModal") and dlg.IsModal():
            dlg.EndModal(wx.ID_NO)
        elif hasattr(dlg, "Close"):
            dlg.Close()
    except Exception:
        pass


def show_update_dialog(parent, current_version: str, release: ReleaseInfo, on_decision) -> None:
    """Show accessible Yes / No / Ignore wx.Dialog on the main wx thread."""
    global _ACTIVE_UPDATE_DIALOG
    if _ACTIVE_UPDATE_DIALOG is not None:
        try:
            _ACTIVE_UPDATE_DIALOG.Raise()
        except Exception:
            pass
        return
    try:
        import wx
    except Exception:
        return
    t = _i18n.t
    title = t("update.dialog.title")
    dlg = wx.Dialog(parent, title=title, style=wx.DEFAULT_DIALOG_STYLE | wx.STAY_ON_TOP)
    _ACTIVE_UPDATE_DIALOG = dlg
    sizer = wx.BoxSizer(wx.VERTICAL)
    summary = _i18n.tr(
        f"È disponibile StellarisAccess versione {release.version} (versione attuale: {current_version}). "
        "Vuoi scaricare e installare l'aggiornamento ora? NVDA verrà riavviato automaticamente senza chiudere Stellaris.",
        f"StellarisAccess version {release.version} is available (current version: {current_version}). "
        "Would you like to download and install the update now? NVDA will restart automatically without closing Stellaris.",
    )
    txt = wx.StaticText(dlg, label=summary)
    txt.Wrap(460)
    sizer.Add(txt, 0, wx.ALL, 12)
    if release.release_notes:
        notes_lbl = wx.StaticText(dlg, label=_i18n.tr("Note di rilascio:", "Release notes:"))
        sizer.Add(notes_lbl, 0, wx.LEFT | wx.RIGHT, 12)
        notes_ctrl = wx.TextCtrl(
            dlg,
            value=release.release_notes,
            style=wx.TE_MULTILINE | wx.TE_READONLY,
            size=(460, 120),
        )
        sizer.Add(notes_ctrl, 0, wx.ALL | wx.EXPAND, 12)

    btn_row = wx.BoxSizer(wx.HORIZONTAL)
    yes_btn = wx.Button(dlg, wx.ID_YES, label=t("update.btn.yes"))
    no_btn = wx.Button(dlg, wx.ID_NO, label=t("update.btn.no"))
    ign_btn = wx.Button(dlg, wx.ID_IGNORE, label=t("update.btn.ignore"))
    yes_btn.SetDefault()
    btn_row.Add(yes_btn, 0, wx.RIGHT, 8)
    btn_row.Add(no_btn, 0, wx.RIGHT, 8)
    btn_row.Add(ign_btn, 0)
    sizer.Add(btn_row, 0, wx.ALL | wx.ALIGN_RIGHT, 12)
    dlg.SetSizerAndFit(sizer)

    choice = ["no"]

    def _finish(result: str, code: int) -> None:
        choice[0] = result
        dlg.EndModal(code)

    yes_btn.Bind(wx.EVT_BUTTON, lambda _e: _finish("yes", wx.ID_YES))
    no_btn.Bind(wx.EVT_BUTTON, lambda _e: _finish("no", wx.ID_NO))
    ign_btn.Bind(wx.EVT_BUTTON, lambda _e: _finish("ignore", wx.ID_IGNORE))
    dlg.Bind(
        wx.EVT_CHAR_HOOK,
        lambda evt: _finish("no", wx.ID_NO) if evt.GetKeyCode() == wx.WXK_ESCAPE else evt.Skip(),
    )
    yes_btn.SetFocus()
    try:
        dlg.CentreOnScreen()
        dlg.Raise()
        dlg.ShowModal()
    finally:
        if _ACTIVE_UPDATE_DIALOG is dlg:
            _ACTIVE_UPDATE_DIALOG = None
        dlg.Destroy()
    on_decision(choice[0])


def _http_get_bytes(url: str, *, timeout_sec: float, max_bytes: int, accept: str = "*/*") -> bytes:
    if not is_allowed_https_url(url) and not url.startswith("https://api.github.com/"):
        raise ValueError("disallowed_url")
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT, "Accept": accept})
    with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
        final_url = str(resp.geturl() or url)
        if not is_allowed_https_url(final_url) and not final_url.startswith("https://api.github.com/"):
            raise ValueError("disallowed_redirect")
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise ValueError("payload_too_large")
            chunks.append(chunk)
    return b"".join(chunks)


def verify_downloaded_addon_zip(zip_path: Path, expected_version: str, expected_sha256: str = "") -> tuple[bool, str]:
    """Verify SHA-256 (if provided) and manifest.ini integrity inside the downloaded bundle."""
    if not zip_path.exists():
        return (False, "missing_file")
    if expected_sha256:
        actual = hashlib.sha256(zip_path.read_bytes()).hexdigest().lower()
        if actual != expected_sha256.lower():
            return (False, "sha256_mismatch")
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            names = zf.namelist()
            if "manifest.ini" not in names:
                return (False, "missing_manifest")
            manifest_txt = zf.read("manifest.ini").decode("utf-8", errors="replace")
    except Exception as exc:
        return (False, f"bad_zip:{exc}")
    return validate_addon_manifest_text(manifest_txt, expected_version)


class UpdateManager:
    """Coordinates startup version banner, async GitHub release check, and atomic NVDA install."""

    def __init__(
        self,
        app,
        *,
        repo: str = DEFAULT_UPDATE_REPO,
        current_version: str = ADDON_VERSION,
        timeout_sec: float = 4.5,
    ) -> None:
        self._app = app
        self._repo = repo
        self._current_version = current_version
        self._timeout_sec = float(timeout_sec)
        self._cancelled = False
        self._started = False
        self._lock = threading.Lock()

    def _is_active(self) -> bool:
        return not self._cancelled and not bool(getattr(self._app, "_terminated", False))

    def start_startup_flow(self, *, check_updates: bool, ignored_version: str = "") -> None:
        """Announce addon version once and optionally launch non-blocking GitHub release check."""
        with self._lock:
            if self._started or not self._is_active():
                return
            self._started = True
        if "unittest" in sys.modules:
            return
        banner = format_startup_banner(self._current_version)
        _say(self._app, banner, priority=SpeechPriority.STATUS, interrupt=False)
        _log_info(self._app, f"startup_banner={banner}")
        if not check_updates:
            return
        t = threading.Thread(
            target=self._check_worker,
            args=(str(ignored_version or "").strip(),),
            name="StellarisAccessUpdateCheck",
            daemon=True,
        )
        t.start()

    def _check_worker(self, ignored_version: str) -> None:
        api_url = f"https://api.github.com/repos/{self._repo}/releases/latest"
        try:
            raw = _http_get_bytes(
                api_url,
                timeout_sec=self._timeout_sec,
                max_bytes=512 * 1024,
                accept="application/vnd.github+json",
            )
            payload = json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            _log_warn(self._app, f"check_http_error code={exc.code}")
            return
        except Exception as exc:
            _log_warn(self._app, f"check_failed reason={exc}")
            return
        if not self._is_active():
            return
        release = parse_github_release_payload(payload, self._current_version)
        if release is None:
            _log_info(self._app, f"up_to_date current={self._current_version}")
            return
        if ignored_version and release.version == ignored_version:
            _log_info(self._app, f"ignored_release={release.version}")
            return
        _log_info(self._app, f"update_available version={release.version} asset={release.asset_name}")
        self._schedule_prompt(release)

    def _schedule_prompt(self, release: ReleaseInfo) -> None:
        try:
            import gui as _gui
            import wx

            parent = getattr(_gui, "mainFrame", None)
            if parent is None:
                return

            def _present() -> None:
                if not self._is_active():
                    return
                _say(
                    self._app,
                    _i18n.tr(
                        f"Nuovo aggiornamento disponibile: StellarisAccess {release.version}.",
                        f"New update available: StellarisAccess {release.version}.",
                    ),
                    priority=SpeechPriority.STATUS,
                    interrupt=False,
                )
                show_update_dialog(
                    parent,
                    self._current_version,
                    release,
                    lambda action: self._handle_decision(action, release),
                )

            wx.CallAfter(_present)
        except Exception as exc:
            _log_warn(self._app, f"prompt_failed reason={exc}")

    def _handle_decision(self, action: str, release: ReleaseInfo) -> None:
        if not self._is_active():
            return
        if action == "ignore":
            mgr = getattr(self._app, "_settings_mgr", None)
            if mgr is not None and hasattr(mgr, "update_field"):
                mgr.update_field("ignored_update_version", release.version)
            _say(self._app, _i18n.tr(f"Versione {release.version} ignorata.", f"Version {release.version} ignored."))
            return
        if action != "yes":
            return
        _say(
            self._app,
            _i18n.tr(
                f"Download di StellarisAccess {release.version} in corso.",
                f"Downloading StellarisAccess {release.version}.",
            ),
            priority=SpeechPriority.USER_ACTION,
            interrupt=True,
        )
        t = threading.Thread(
            target=self._download_and_install_worker,
            args=(release,),
            name="StellarisAccessUpdateInstall",
            daemon=True,
        )
        t.start()

    def _download_and_install_worker(self, release: ReleaseInfo) -> None:
        temp_path = Path(tempfile.gettempdir()) / f"stellaris_update_{release.version}.nvda-addon"
        try:
            expected_sha = ""
            if release.sha256_url:
                sha_raw = _http_get_bytes(release.sha256_url, timeout_sec=10.0, max_bytes=64 * 1024)
                expected_sha = parse_sha256_for_asset(sha_raw.decode("utf-8", errors="replace"), release.asset_name)
            data = _http_get_bytes(release.download_url, timeout_sec=30.0, max_bytes=MAX_ADDON_DOWNLOAD_BYTES)
            temp_path.write_bytes(data)
            ok, reason = verify_downloaded_addon_zip(temp_path, release.version, expected_sha)
            if not ok:
                raise ValueError(reason)
        except Exception as exc:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass
            _log_warn(self._app, f"download_failed reason={exc}")
            _say(
                self._app,
                _i18n.tr(
                    "Aggiornamento non riuscito. Versione attuale mantenuta.",
                    "Update failed. Current version kept.",
                ),
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )
            return
        if not self._is_active():
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass
            return
        try:
            import wx

            wx.CallAfter(self._install_bundle_on_main_thread, temp_path, release.version)
        except Exception as exc:
            _log_warn(self._app, f"install_schedule_failed reason={exc}")

    def _install_bundle_on_main_thread(self, bundle_path: Path, version: str) -> None:
        try:
            import addonHandler
            import core

            bundle = addonHandler.AddonBundle(str(bundle_path))
            for addon in addonHandler.getAvailableAddons():
                if getattr(addon, "name", "").lower() == "stellaris":
                    addon.requestRemove()
            addonHandler.installAddonBundle(bundle)
            try:
                bundle_path.unlink(missing_ok=True)
            except OSError:
                pass
            _log_info(self._app, f"installed_version={version} restarting_nvda=True")
            _say(
                self._app,
                _i18n.tr(
                    f"StellarisAccess {version} installato. Riavvio di NVDA in corso.",
                    f"StellarisAccess {version} installed. Restarting NVDA now.",
                ),
                priority=SpeechPriority.CRITICAL,
                interrupt=True,
            )
            core.restart()
        except Exception as exc:
            try:
                bundle_path.unlink(missing_ok=True)
            except OSError:
                pass
            _log_warn(self._app, f"install_failed reason={exc}")
            _say(
                self._app,
                _i18n.tr(
                    "Installazione aggiornamento non riuscita. Versione attuale mantenuta.",
                    "Update installation failed. Current version kept.",
                ),
                priority=SpeechPriority.USER_ACTION,
                interrupt=True,
            )

    def close(self) -> None:
        self._cancelled = True
        close_update_dialog()


__all__ = [
    "UpdateManager",
    "close_update_dialog",
    "show_update_dialog",
    "verify_downloaded_addon_zip",
]
