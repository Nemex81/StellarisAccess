"""Persistent per-campaign galaxy bookmark store (UTF-8 without BOM, CRLF)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

MAX_SLOT = 9


def resolve_bookmarks_path() -> Path:
    """Return the default persistent bookmarks JSON path under %LOCALAPPDATA%."""
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or str(Path.home())
    return Path(base) / "StellarisAccess" / "bookmarks.json"


class JsonBookmarkStore:
    """Stores per-campaign system bookmarks mapped to slots 1..9."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = Path(path) if path is not None else resolve_bookmarks_path()

    @property
    def path(self) -> Path:
        return self._path

    def _read_root(self) -> dict[str, Any]:
        if not self._path.is_file():
            return {"version": 1, "campaigns": {}}
        try:
            data = json.loads(self._path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError, TypeError):
            return {"version": 1, "campaigns": {}}
        if not isinstance(data, dict):
            return {"version": 1, "campaigns": {}}
        campaigns = data.get("campaigns")
        if not isinstance(campaigns, dict):
            data["campaigns"] = {}
        data.setdefault("version", 1)
        return data

    def _write_root(self, data: dict[str, Any]) -> bool:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("w", encoding="utf-8", newline="\r\n") as handle:
                json.dump(data, handle, indent=2, ensure_ascii=False)
                handle.write("\n")
            return True
        except OSError:
            return False

    def load_campaign(self, campaign_key: str) -> dict[int, tuple[int, str]]:
        """Return {slot (1..9): (system_id, system_name)} for the given campaign key."""
        if not campaign_key:
            return {}
        root = self._read_root()
        camp = root.get("campaigns", {}).get(campaign_key)
        if not isinstance(camp, dict):
            return {}
        slots_raw = camp.get("slots")
        if not isinstance(slots_raw, dict):
            return {}
        result: dict[int, tuple[int, str]] = {}
        for k, entry in slots_raw.items():
            try:
                slot = int(k)
            except (TypeError, ValueError):
                continue
            if not (1 <= slot <= MAX_SLOT) or not isinstance(entry, dict):
                continue
            try:
                sys_id = int(entry["system_id"])
            except (KeyError, TypeError, ValueError):
                continue
            sys_name = str(entry.get("system_name", "") or "").strip() or f"Sistema {sys_id}"
            result[slot] = (sys_id, sys_name)
        return dict(sorted(result.items()))

    def set_slot(self, campaign_key: str, slot: int, system_id: int, system_name: str) -> bool:
        """Assign a system to bookmark slot 1..9 for the given campaign key."""
        if not campaign_key or not (1 <= int(slot) <= MAX_SLOT):
            return False
        root = self._read_root()
        campaigns = root.setdefault("campaigns", {})
        camp = campaigns.setdefault(campaign_key, {"slots": {}})
        if not isinstance(camp, dict):
            camp = {"slots": {}}
            campaigns[campaign_key] = camp
        slots = camp.setdefault("slots", {})
        if not isinstance(slots, dict):
            slots = {}
            camp["slots"] = slots
        slots[str(int(slot))] = {
            "system_id": int(system_id),
            "system_name": str(system_name or "").strip() or f"Sistema {int(system_id)}",
            "note": "",
        }
        return self._write_root(root)

    def remove_slot(self, campaign_key: str, slot: int) -> bool:
        """Remove a bookmark slot for the given campaign key."""
        if not campaign_key or not (1 <= int(slot) <= MAX_SLOT):
            return False
        root = self._read_root()
        camp = root.get("campaigns", {}).get(campaign_key)
        if not isinstance(camp, dict):
            return False
        slots = camp.get("slots")
        if not isinstance(slots, dict) or str(int(slot)) not in slots:
            return False
        del slots[str(int(slot))]
        return self._write_root(root)

    def find_slot_for_system(self, campaign_key: str, system_id: int) -> int | None:
        """Return the slot number storing system_id, or None if not bookmarked."""
        target = int(system_id)
        for slot, (sid, _name) in self.load_campaign(campaign_key).items():
            if sid == target:
                return slot
        return None

    def toggle_system(
        self, campaign_key: str, system_id: int, system_name: str
    ) -> tuple[bool, int | None]:
        """Remove system if already bookmarked, else assign it to the first free slot 1..9."""
        if not campaign_key:
            return (False, None)
        current = self.load_campaign(campaign_key)
        for slot, (sid, _name) in current.items():
            if sid == int(system_id):
                self.remove_slot(campaign_key, slot)
                return (False, slot)
        for slot in range(1, MAX_SLOT + 1):
            if slot not in current:
                if self.set_slot(campaign_key, slot, system_id, system_name):
                    return (True, slot)
                return (False, None)
        return (False, None)
