"""Proactive announcement verbosity profiles, 100-entry history, and content diff tracker."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum

from .i18n import is_english, tr
from .views.models import VirtualItem, VirtualView


class FeedVerbosity(str, Enum):
    """Automatic in-game announcement verbosity profile."""

    STANDARD = "standard"
    ESSENTIAL = "essential"
    SILENT = "silent"

    @property
    def label(self) -> str:
        if self == FeedVerbosity.ESSENTIAL:
            return tr("Essenziale", "Essential")
        if self == FeedVerbosity.SILENT:
            return tr("Silenzioso", "Silent")
        return "Standard"

    @property
    def label_it(self) -> str:
        return self.label

    def next_profile(self) -> "FeedVerbosity":
        if self == FeedVerbosity.STANDARD:
            return FeedVerbosity.ESSENTIAL
        if self == FeedVerbosity.ESSENTIAL:
            return FeedVerbosity.SILENT
        return FeedVerbosity.STANDARD

    def allows(self, category: str) -> bool:
        """Return True if an automatic announcement category should be spoken."""
        cat = category.lower()
        if cat == "event":
            return True
        if self == FeedVerbosity.SILENT:
            return False
        if self == FeedVerbosity.ESSENTIAL:
            return cat in ("combat", "alert")
        return True


@dataclass(frozen=True)
class AnnouncementEntry:
    """Immutable entry stored in the announcement history ring buffer."""

    timestamp: float
    category: str
    text: str


class AnnouncementHistory:
    """Bounded ring buffer keeping the latest 100 spoken proactive announcements."""

    def __init__(self, max_entries: int = 100) -> None:
        self._max_entries = max(1, int(max_entries))
        self._entries: deque[AnnouncementEntry] = deque(maxlen=self._max_entries)
        self._cursor: int = -1

    def __len__(self) -> int:
        return len(self._entries)

    def record(self, category: str, text: str, timestamp: float) -> None:
        cleaned = (text or "").strip()
        if not cleaned:
            return
        cat = (category or "info").strip().lower()
        if self._entries and self._entries[-1].category == cat and self._entries[-1].text == cleaned:
            return
        self._entries.append(AnnouncementEntry(timestamp=float(timestamp), category=cat, text=cleaned))
        self._cursor = len(self._entries) - 1

    def navigate(self, action: str) -> tuple[str, int, int] | None:
        """Navigate history: prev (older), next (newer), first (oldest), last (newest)."""
        total = len(self._entries)
        if total == 0:
            return None
        act = action.lower()
        if act == "first":
            self._cursor = 0
        elif act == "last":
            self._cursor = total - 1
        elif act == "prev":
            if self._cursor < 0:
                self._cursor = total - 1
            else:
                self._cursor = max(0, self._cursor - 1)
        elif act == "next":
            if self._cursor < 0:
                self._cursor = total - 1
            else:
                self._cursor = min(total - 1, self._cursor + 1)
        else:
            return None
        entry = self._entries[self._cursor]
        pos = self._cursor + 1
        if is_english():
            return (f"{entry.text}, announcement {pos} of {total}", pos, total)
        return (f"{entry.text}, annuncio {pos} di {total}", pos, total)


def _norm_label(label: str) -> str:
    return " ".join((label or "").strip().lower().split())


class FeedDiffTracker:
    """Detects new alerts and new or changed notifications by (item_id, normalized_label)."""

    def __init__(self) -> None:
        self._alert_sigs: set[tuple[str, str]] = set()
        self._msg_sigs: set[tuple[str, str]] = set()
        self._seeded: bool = False

    def reset(self) -> None:
        self._alert_sigs.clear()
        self._msg_sigs.clear()
        self._seeded = False

    def seed(self, hud_view: VirtualView) -> None:
        """Record initial HUD alerts and messages without triggering announcements."""
        self._alert_sigs = {
            (i.item_id, _norm_label(i.label))
            for i in hud_view.items
            if i.item_id.startswith("hud:alert:") and i.label.strip()
        }
        self._msg_sigs = {
            (i.item_id, _norm_label(i.label))
            for i in hud_view.items
            if i.item_id.startswith("hud:msg:") and i.label.strip()
        }
        self._seeded = True

    def diff(self, hud_view: VirtualView) -> tuple[list[VirtualItem], list[VirtualItem]]:
        """Return (new_alerts, new_messages) whose (item_id, label) was not previously seen."""
        if not self._seeded:
            self.seed(hud_view)
            return ([], [])
        alert_items = [
            i for i in hud_view.items if i.item_id.startswith("hud:alert:") and i.label.strip()
        ]
        msg_items = [
            i for i in hud_view.items if i.item_id.startswith("hud:msg:") and i.label.strip()
        ]
        cur_alert_sigs = {(i.item_id, _norm_label(i.label)) for i in alert_items}
        cur_msg_sigs = {(i.item_id, _norm_label(i.label)) for i in msg_items}
        new_alerts = [i for i in alert_items if (i.item_id, _norm_label(i.label)) not in self._alert_sigs]
        new_msgs = [i for i in msg_items if (i.item_id, _norm_label(i.label)) not in self._msg_sigs]
        self._alert_sigs = cur_alert_sigs
        self._msg_sigs = cur_msg_sigs
        return (new_alerts, new_msgs)
