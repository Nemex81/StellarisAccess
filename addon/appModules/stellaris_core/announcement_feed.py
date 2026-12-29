"""Proactive announcement verbosity profiles, 100-entry history, and content diff tracker."""

from __future__ import annotations

from collections import OrderedDict, deque
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable

from .i18n import is_english, tr
from .speech_pipeline import SpeechPriority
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
    """Detects new alerts and new or meaningfully changed notifications with anti-flicker."""

    def __init__(self, *, max_recent_msgs: int = 64) -> None:
        self._alert_sigs: set[tuple[str, str]] = set()
        self._msg_sigs: set[tuple[str, str]] = set()
        self._recent_msg_labels: OrderedDict[str, str] = OrderedDict()
        self._max_recent_msgs: int = max(8, int(max_recent_msgs))
        self._seeded: bool = False

    def reset(self) -> None:
        self._alert_sigs.clear()
        self._msg_sigs.clear()
        self._recent_msg_labels.clear()
        self._seeded = False

    def _remember_msg(self, item_id: str, norm: str) -> None:
        prev = self._recent_msg_labels.get(item_id, "")
        # Keep the richest (longest) label if the new one is just a degraded prefix
        if prev and prev.startswith(norm):
            self._recent_msg_labels.move_to_end(item_id)
            return
        self._recent_msg_labels[item_id] = norm
        self._recent_msg_labels.move_to_end(item_id)
        while len(self._recent_msg_labels) > self._max_recent_msgs:
            self._recent_msg_labels.popitem(last=False)

    def seed(self, hud_view: VirtualView) -> None:
        """Record initial HUD alerts and messages without triggering announcements."""
        self._alert_sigs = {
            (i.item_id, _norm_label(i.label))
            for i in hud_view.items
            if i.item_id.startswith("hud:alert:") and i.label.strip()
        }
        self._msg_sigs = set()
        self._recent_msg_labels.clear()
        for i in hud_view.items:
            if i.item_id.startswith("hud:msg:") and i.label.strip():
                norm = _norm_label(i.label)
                self._msg_sigs.add((i.item_id, norm))
                self._remember_msg(i.item_id, norm)
        self._seeded = True

    def diff(self, hud_view: VirtualView) -> tuple[list[VirtualItem], list[VirtualItem]]:
        """Return (new_alerts, new_messages), suppressing Tier-1->Tier-2 teardown downgrades and flicker."""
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
        new_msgs: list[VirtualItem] = []
        for i in msg_items:
            norm = _norm_label(i.label)
            if (i.item_id, norm) in self._msg_sigs:
                continue
            prev = self._recent_msg_labels.get(i.item_id)
            if prev is not None and (prev == norm or prev.startswith(norm)):
                # Suppress 1-frame Z-order flicker and teardown Tier-1 -> Tier-2 title downgrade
                continue
            new_msgs.append(i)
            self._remember_msg(i.item_id, norm)
        self._alert_sigs = cur_alert_sigs
        self._msg_sigs = cur_msg_sigs
        return (new_alerts, new_msgs)


def process_hud_feed_tick(
    *,
    hud_view: VirtualView,
    last_hud_speed: str,
    extract_speed_fn: Callable[[VirtualView], str],
    feed_tracker: FeedDiffTracker,
    feed_history: AnnouncementHistory,
    feed_verbosity: FeedVerbosity,
    speech: Any,
    now_ts: float,
    max_spoken_msgs: int = 2,
) -> tuple[str, set[str]]:
    """Process one HUD poll tick for speed, alerts, and notifications without dropping history entries."""
    speed_now = extract_speed_fn(hud_view)
    updated_speed = last_hud_speed
    if speed_now and last_hud_speed and speed_now != last_hud_speed:
        updated_speed = speed_now
        feed_history.record("speed", speed_now, now_ts)
        if feed_verbosity.allows("speed"):
            speech.say(
                speed_now,
                priority=SpeechPriority.STATUS,
                interrupt=False,
                dedup_key=f"hud_speed:{speed_now}",
            )
    elif speed_now:
        updated_speed = speed_now

    new_alerts, new_msgs = feed_tracker.diff(hud_view)
    msg_ids = {i.item_id for i in hud_view.items if i.item_id.startswith("hud:msg:")}
    if new_alerts:
        alert_msg = tr(f"Nuovo avviso: {new_alerts[0].label}.", f"New alert: {new_alerts[0].label}.")
        feed_history.record("alert", alert_msg, now_ts)
        if feed_verbosity.allows("alert"):
            speech.say(
                alert_msg,
                priority=SpeechPriority.STATUS,
                interrupt=False,
                dedup_key=f"hud_alert:{new_alerts[0].item_id}:{new_alerts[0].label}",
            )
    if new_msgs:
        for idx, msg_item in enumerate(new_msgs):
            msg_txt = tr(f"Nuova notifica: {msg_item.label}.", f"New notification: {msg_item.label}.")
            feed_history.record("message", msg_txt, now_ts)
            if idx < max_spoken_msgs and feed_verbosity.allows("message"):
                speech.say(
                    msg_txt,
                    priority=SpeechPriority.STATUS,
                    interrupt=False,
                    dedup_key=f"hud_msg:{msg_item.item_id}:{msg_item.label}",
                )
    return (updated_speed, msg_ids)
