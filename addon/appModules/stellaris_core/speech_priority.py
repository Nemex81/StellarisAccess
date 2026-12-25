"""Speech priority tiers and immutable queue item definitions."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum


class SpeechPriority(IntEnum):
    """Relative urgency of spoken announcements."""

    CRITICAL = 100
    USER_ACTION = 80
    NAVIGATION = 60
    WINDOW_CHANGE = 50
    STATUS = 30
    AMBIENT = 10


@dataclass(frozen=True)
class SpeechItem:
    """Single announcement processed by the SpeechPipeline."""

    text: str
    priority: SpeechPriority
    interrupt: bool
    dedup_key: str
    timestamp: float
