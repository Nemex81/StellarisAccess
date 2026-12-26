"""Safe-loop cursor navigation with per-view focus memory."""

from __future__ import annotations

from .views.models import VirtualItem, VirtualView


class NavigationState:
    """Maintains current virtual view, cursor index, and per-view focus memory."""

    def __init__(self) -> None:
        self._current_view: VirtualView | None = None
        self._current_index: int = 0
        self._memory_by_view: dict[str, str] = {}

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
            self._memory_by_view[view.view_id] = item.item_id

    def apply_view(self, view: VirtualView) -> tuple[bool, bool]:
        """Update active view while preserving focus by item_id (Zero Focus Drop)."""
        prev_view = self._current_view
        prev_item = self.current_item()
        view_changed = prev_view is None or prev_view.view_id != view.view_id
        # Do not treat daily date subtitle changes on the in-game HUD as a full window change.
        subtitle_changed = (
            prev_view is not None
            and prev_view.subtitle != view.subtitle
            and view.view_id != "maingui"
        )

        if view_changed and prev_view is not None:
            self._remember_current()

        self._current_view = view
        if not view.items:
            self._current_index = 0
            return (view_changed or subtitle_changed, prev_item is not None)

        preferred_id = (
            self._memory_by_view.get(view.view_id, "")
            if view_changed
            else (prev_item.item_id if prev_item is not None else self._memory_by_view.get(view.view_id, ""))
        )

        new_index = 0
        if preferred_id:
            for idx, item in enumerate(view.items):
                if item.item_id == preferred_id:
                    new_index = idx
                    break
        elif not view_changed and prev_view is not None:
            new_index = min(self._current_index, len(view.items) - 1)

        self._current_index = new_index
        self._remember_current()
        new_item = self.current_item()
        item_changed = prev_item is None or new_item is None or prev_item.item_id != new_item.item_id
        return (view_changed or subtitle_changed, item_changed)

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
