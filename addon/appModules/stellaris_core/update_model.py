"""AST-pure boot grace tracker and GitHub Releases update model for StellarisAccess."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Mapping
from urllib.parse import urlparse

from .i18n import tr
from .models import ProviderStatus

DEFAULT_UPDATE_REPO = "Nemex81/StellarisAccess"
ALLOWED_DOWNLOAD_HOSTS: frozenset[str] = frozenset(
    {
        "github.com",
        "objects.githubusercontent.com",
        "release-assets.githubusercontent.com",
    }
)
MAX_ADDON_DOWNLOAD_BYTES = 25 * 1024 * 1024
_SEMVER_RE = re.compile(r"\d+")
_SHA256_HEX_RE = re.compile(r"\b([0-9a-fA-F]{64})\b")


def format_startup_banner(version: str) -> str:
    """Return concise bilingual startup announcement containing name and version."""
    ver = str(version or "").strip().lstrip("vV") or "0.0.0"
    return tr(f"StellarisAccess versione {ver}.", f"StellarisAccess version {ver}.")


def parse_semver(raw: str) -> tuple[int, ...]:
    """Parse version text like 'v1.9.1' into a normalized integer tuple."""
    nums = [int(x) for x in _SEMVER_RE.findall(str(raw or ""))[:4]]
    return tuple(nums) if nums else (0,)


def _normalize_semver_pair(a: tuple[int, ...], b: tuple[int, ...]) -> tuple[tuple[int, ...], tuple[int, ...]]:
    n = max(len(a), len(b))
    return (a + (0,) * (n - len(a)), b + (0,) * (n - len(b)))


def is_newer_version(remote: str, current: str) -> bool:
    """Return True strictly when remote semantic version is greater than current."""
    r, c = _normalize_semver_pair(parse_semver(remote), parse_semver(current))
    return r > c


def is_allowed_https_url(url: str) -> bool:
    """Allow only HTTPS URLs hosted on approved GitHub release domains."""
    raw = str(url or "").strip()
    if not raw:
        return False
    try:
        parsed = urlparse(raw)
    except Exception:
        return False
    if parsed.scheme.lower() != "https":
        return False
    host = (parsed.hostname or "").lower()
    return host in ALLOWED_DOWNLOAD_HOSTS


@dataclass(frozen=True)
class ReleaseInfo:
    """Validated GitHub Release metadata for an installable NVDA add-on package."""

    version: str
    tag_name: str
    download_url: str
    asset_name: str
    sha256_url: str = ""
    release_notes: str = ""
    html_url: str = ""


def parse_github_release_payload(
    payload: Mapping[str, object] | None,
    current_version: str,
) -> ReleaseInfo | None:
    """Parse GitHub /releases/latest JSON and return ReleaseInfo only if strictly newer."""
    if not isinstance(payload, Mapping):
        return None
    if bool(payload.get("draft")) or bool(payload.get("prerelease")):
        return None
    tag = str(payload.get("tag_name") or "").strip()
    version = tag.lstrip("vV").strip()
    if not version or not _SEMVER_RE.search(version):
        return None
    if not is_newer_version(version, current_version):
        return None
    assets = payload.get("assets")
    if not isinstance(assets, list):
        return None

    addon_url = ""
    addon_name = ""
    sha_url = ""
    for entry in assets:
        if not isinstance(entry, Mapping):
            continue
        name = str(entry.get("name") or "").strip()
        low = name.lower()
        dl = str(entry.get("browser_download_url") or "").strip()
        if not dl or not is_allowed_https_url(dl):
            continue
        if low.endswith(".nvda-addon") and "stellaris" in low and not addon_url:
            addon_url = dl
            addon_name = name
        elif (low.endswith(".sha256") or "sha256sums" in low) and not sha_url:
            sha_url = dl

    if not addon_url or not addon_name:
        return None

    notes_raw = str(payload.get("body") or "").strip().replace("\r\n", "\n")
    notes_lines = [ln.strip() for ln in notes_raw.splitlines() if ln.strip()][:6]
    notes_clean = "\n".join(notes_lines)[:600]
    html_url = str(payload.get("html_url") or "").strip()
    if html_url and not is_allowed_https_url(html_url):
        html_url = ""
    return ReleaseInfo(
        version=version,
        tag_name=tag or f"v{version}",
        download_url=addon_url,
        asset_name=addon_name,
        sha256_url=sha_url,
        release_notes=notes_clean,
        html_url=html_url,
    )


def parse_sha256_for_asset(text: str, asset_name: str) -> str:
    """Extract lowercase 64-hex SHA-256 matching asset_name (or sole hash line)."""
    raw = str(text or "").strip()
    if not raw:
        return ""
    target = str(asset_name or "").strip().lower()
    fallback_hex = ""
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    for ln in lines:
        m = _SHA256_HEX_RE.search(ln)
        if not m:
            continue
        hx = m.group(1).lower()
        if not fallback_hex:
            fallback_hex = hx
        if target and target in ln.lower():
            return hx
    return fallback_hex if len(lines) == 1 else ""


def validate_addon_manifest_text(manifest_text: str, expected_version: str) -> tuple[bool, str]:
    """Verify downloaded add-on manifest.ini targets 'stellaris' and matches expected version."""
    fields: dict[str, str] = {}
    for ln in str(manifest_text or "").splitlines():
        s = ln.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        fields[k.strip().lower()] = v.strip().strip('"').strip("'")
    if fields.get("name", "").lower() != "stellaris":
        return (False, "wrong_addon_name")
    m_ver = fields.get("version", "")
    if not m_ver:
        return (False, "missing_version")
    exp_t = parse_semver(expected_version)
    got_t = parse_semver(m_ver)
    a, b = _normalize_semver_pair(got_t, exp_t)
    if a != b:
        return (False, f"version_mismatch:{m_ver}!={expected_version}")
    return (True, "ok")


class BootGraceTracker:
    """Suppress transient invalid_g_pGui READ_ERROR messages while Stellaris initializes."""

    def __init__(self, grace_sec: float = 60.0) -> None:
        self._grace_sec = max(0.0, float(grace_sec))
        self._started_ts: float | None = None
        self._ever_ready: bool = False

    @property
    def ever_ready(self) -> bool:
        return self._ever_ready

    def mark_ready(self) -> None:
        self._ever_ready = True

    def should_suppress_read_error(
        self,
        status: ProviderStatus,
        reason: str,
        now_ts: float,
    ) -> bool:
        """Return True when READ_ERROR is expected initial startup before g_pGui exists."""
        if self._ever_ready or status != ProviderStatus.READ_ERROR:
            return False
        if str(reason or "").strip().lower() != "invalid_g_pGui".lower():
            return False
        now = float(now_ts)
        if self._started_ts is None:
            self._started_ts = now
        return (now - self._started_ts) < self._grace_sec


__all__ = [
    "ALLOWED_DOWNLOAD_HOSTS",
    "BootGraceTracker",
    "DEFAULT_UPDATE_REPO",
    "MAX_ADDON_DOWNLOAD_BYTES",
    "ReleaseInfo",
    "format_startup_banner",
    "is_allowed_https_url",
    "is_newer_version",
    "parse_github_release_payload",
    "parse_semver",
    "parse_sha256_for_asset",
    "validate_addon_manifest_text",
]
