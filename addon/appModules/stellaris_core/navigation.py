"""Safe-loop cursor navigation with per-view focus memory."""

from __future__ import annotations

import re

from .views.models import VirtualItem, VirtualItemKind, VirtualView

_DATE_RE = re.compile(r"\b\d{4}\.\d{2}\.\d{2}\b")
_PCT_RE = re.compile(r"(?<!\w)[+-]?\d+(?:[.,]\d+)?%")
_RATIO_RE = re.compile(r"\b\d+(?:[.,]\d+)?\s*/\s*\d+(?:[.,]\d+)?\b")
_SIGNED_NUM_RE = re.compile(r"(?<!\w)[+-]\d+(?:[.,]\d+)?(?![\w/])")
_PAREN_NUM_RE = re.compile(r"\(\s*\d+(?:[.,]\d+)?\s*\)")
_UNIT_NUM_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?(?=\s+(?:pop|pops|distrett[oi]|districts?|edific[io]|buildings?|"
    r"giorn[oi]|days?|mes[ei]|months?|ann[oi]|years?|nav[ei]|ships?|voc[ei]|items?|"
    r"controll[oi]|controls?|risorse|resources?)\b)",
    re.IGNORECASE,
)


def normalize_volatile_label(text: str) -> str:
    """Replace dates, percentages, ratios, signed deltas, and unit counters with '#' without mangling entity names."""
    if not text:
        return ""
    out = _DATE_RE.sub("#", text)
    out = _PCT_RE.sub("#", out)
    out = _RATIO_RE.sub("#", out)
    out = _SIGNED_NUM_RE.sub("#", out)
    out = _PAREN_NUM_RE.sub("(#)", out)
    out = _UNIT_NUM_RE.sub("#", out)
    return " ".join(out.split())


class NavigationState:
    """Maintains current virtual view, cursor index, and per-view focus memory."""

    def __init__(self) -> None:
        self._current_view: VirtualView | None = None
        self._current_index: int = 0
        self._memory_by_view: dict[str, str] = {}
        self._memory_meta_by_view: dict[str, tuple[str, VirtualItemKind]] = {}
        self._last_change_kind: str = ""

    @property
    def last_change_kind(self) -> str:
        return self._last_change_kind

    @property
    def current_view(self) -> VirtualView | None:
        return self._current_view

    @property
    def current_index(self) -> int:
        return self._current_index

    def current_item(self) -> VirtualItem | None:
        if self._current_view is None or not self._current_view.items:
            return None
        if 0 <= self._current_index < len(self._current_view.items):
            return self._current_view.items[self._current_index]
        return None

    def _remember_current(self) -> None:
        view = self._current_view
        item = self.current_item()
        if view is not None and item is not None:
            self._memory_by_view[view.memory_key] = item.item_id
            self._memory_meta_by_view[view.memory_key] = (item.section, item.kind)

    def apply_view(self, view: VirtualView) -> tuple[bool, bool]:
        """Update active view while preserving focus by item_id per memory_key (Zero Focus Drop)."""
        prev_view = self._current_view
        prev_item = self.current_item()
        view_changed = prev_view is None or prev_view.view_id != view.view_id
        subview_changed = (
            prev_view is not None
            and not view_changed
            and prev_view.memory_key != view.memory_key
        )
        # Do not treat daily date/counter changes on the HUD or volatile counters as full window changes.
        if prev_view is not None and not view_changed and not subview_changed and view.view_id != "maingui":
            if view.view_id in ("event_window", "gotobox"):
                title_changed = prev_view.title != view.title
                subtitle_changed = prev_view.subtitle != view.subtitle
            else:
                title_changed = normalize_volatile_label(prev_view.title) != normalize_volatile_label(view.title)
                subtitle_changed = normalize_volatile_label(prev_view.subtitle) != normalize_volatile_label(view.subtitle)
        else:
            title_changed = False
            subtitle_changed = False

        if view_changed:
            self._last_change_kind = "view"
        elif subview_changed:
            self._last_change_kind = "subview"
        elif title_changed:
            self._last_change_kind = "title"
        elif subtitle_changed:
            self._last_change_kind = "subtitle"
        else:
            self._last_change_kind = ""

        if (view_changed or subview_changed) and prev_view is not None:
            self._remember_current()

        self._current_view = view
        if not view.items:
            self._current_index = 0
            return (view_changed or subview_changed or title_changed or subtitle_changed, prev_item is not None)

        preferred_id = (
            self._memory_by_view.get(view.memory_key, "")
            if (view_changed or subview_changed)
            else (prev_item.item_id if prev_item is not None else self._memory_by_view.get(view.memory_key, ""))
        )

        new_index = 0
        matched = False
        if preferred_id:
            for idx, item in enumerate(view.items):
                if item.item_id == preferred_id:
                    new_index = idx
                    matched = True
                    break
            if not matched and view.view_id not in ("event_window", "popup_dialog"):
                meta = self._memory_meta_by_view.get(view.memory_key)
                if meta is not None:
                    sec, kind = meta
                    for idx, item in enumerate(view.items):
                        if item.section == sec and item.kind == kind:
                            new_index = idx
                            matched = True
                            break
                    if not matched:
                        for idx, item in enumerate(view.items):
                            if item.section == sec:
                                new_index = idx
                                break
        elif not view_changed and not subview_changed and prev_view is not None:
            new_index = min(self._current_index, len(view.items) - 1)

        self._current_index = new_index
        self._remember_current()
        new_item = self.current_item()
        item_changed = prev_item is None or new_item is None or prev_item.item_id != new_item.item_id
        return (view_changed or subview_changed or title_changed or subtitle_changed, item_changed)

    def move(self, delta: int) -> tuple[VirtualItem | None, bool]:
        """Move cursor by delta using Safe Loop wrap-around."""
        view = self._current_view
        if view is None or not view.items:
            return (None, False)
        count = len(view.items)
        raw_next = self._current_index + int(delta)
        wrapped = raw_next < 0 or raw_next >= count
        self._current_index = raw_next % count
        self._remember_current()
        return (view.items[self._current_index], wrapped)

    def jump_section(self, delta: int) -> VirtualItem | None:
        """Jump to the first item of the next or previous section (Safe Loop)."""
        view = self._current_view
        if view is None or not view.items:
            return None
        starts = view.section_start_indices()
        if not starts:
            return None
        current_item = self.current_item()
        cur_sec = current_item.section if current_item is not None else starts[0][0]
        cur_pos = 0
        for idx, (sec_name, _start_idx) in enumerate(starts):
            if sec_name == cur_sec:
                cur_pos = idx
                break
        target_pos = (cur_pos + (1 if delta >= 0 else -1)) % len(starts)
        self._current_index = starts[target_pos][1]
        self._remember_current()
        return view.items[self._current_index]

    def move_to_edge(self, *, first: bool) -> VirtualItem | None:
        """Jump cursor directly to the first (Home) or last (End) item in the view."""
        view = self._current_view
        if view is None or not view.items:
            return None
        self._current_index = 0 if first else len(view.items) - 1
        self._remember_current()
        return view.items[self._current_index]

    def jump_to_index(self, index: int) -> VirtualItem | None:
        """Jump cursor directly to a clamped item index in the active view."""
        view = self._current_view
        if view is None or not view.items:
            return None
        self._current_index = max(0, min(int(index), len(view.items) - 1))
        self._remember_current()
        return view.items[self._current_index]

    def clear(self) -> None:
        self._remember_current()
        self._current_view = None
        self._current_index = 0
        self._last_change_kind = ""


def filter_view_items(view: VirtualView, query: str) -> list[tuple[int, VirtualItem]]:
    """Return (original_index, item) pairs matching query across label, value, and section."""
    q = (query or "").strip().lower()
    if not q:
        return list(enumerate(view.items))
    out: list[tuple[int, VirtualItem]] = []
    for idx, item in enumerate(view.items):
        hay = f"{item.label} {item.value} {item.section}".lower()
        if q in hay:
            out.append((idx, item))
    return out
