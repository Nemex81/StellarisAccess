"""Immutable, platform-independent snapshot models for StellarisAccess."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import math
from typing import Any


class ProviderStatus(str, Enum):
    """Lifecycle status of the read-only pdx_oldgui memory provider."""

    READY = "ready"
    DETACHED = "detached"
    SCHEMA_MISMATCH = "schema_mismatch"
    READ_ERROR = "read_error"


class WidgetKind(str, Enum):
    """Canonical widget categories recognized in pdx_oldgui containers."""

    CONTAINER = "container"
    BUTTON = "button"
    TEXT = "text"
    CHECKBOX = "checkbox"
    EDITBOX = "editbox"
    LIST = "list"
    DROPDOWN = "dropdown"
    SPINNER = "spinner"
    SCROLLBAR = "scrollbar"
    ICON = "icon"
    UNKNOWN = "unknown"


def _safe_float(value: float) -> float:
    if not math.isfinite(value):
        return 0.0
    return float(value)


@dataclass(frozen=True)
class ScreenPoint:
    """Integer client-space pixel coordinate."""

    x: int
    y: int

    def to_dict(self) -> dict[str, int]:
        return {"x": int(self.x), "y": int(self.y)}


@dataclass(frozen=True)
class GuiRect:
    """GUI-space rectangle and projected client-space center point."""

    x: float
    y: float
    width: float
    height: float
    client_center: ScreenPoint | None = None

    def contains_gui_point(self, px: float, py: float) -> bool:
        if self.width <= 0.0 or self.height <= 0.0:
            return False
        return (
            self.x <= px <= self.x + self.width
            and self.y <= py <= self.y + self.height
        )

    def gui_center(self) -> tuple[float, float]:
        return (self.x + self.width * 0.5, self.y + self.height * 0.5)

    def to_dict(self) -> dict[str, Any]:
        return {
            "x": round(_safe_float(self.x), 2),
            "y": round(_safe_float(self.y), 2),
            "width": round(_safe_float(self.width), 2),
            "height": round(_safe_float(self.height), 2),
            "client_center": (
                self.client_center.to_dict() if self.client_center is not None else None
            ),
        }


@dataclass(frozen=True)
class RawWidgetNode:
    """Normalized representation of a single pdx_oldgui widget."""

    address: int
    name: str
    kind: WidgetKind
    text: str
    visible: bool
    enabled: bool
    transparent: bool
    checked: bool | None
    focused: bool
    covered: bool
    z_index: int
    rect: GuiRect | None
    container_path: str
    paired_text_name: str | None = None
    sprite_name: str = ""
    clipped: bool = False
    scroll_container_point: ScreenPoint | None = None
    scroll_direction: int = 0

    @property
    def actionable(self) -> bool:
        """True when a widget can be safely targeted and activated."""
        return (
            self.kind in (WidgetKind.BUTTON, WidgetKind.CHECKBOX, WidgetKind.EDITBOX)
            and self.visible
            and self.enabled
            and not self.transparent
            and not self.covered
            and self.rect is not None
            and self.rect.client_center is not None
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "address": f"0x{self.address:X}",
            "name": self.name,
            "kind": self.kind.value,
            "text": self.text,
            "visible": bool(self.visible),
            "enabled": bool(self.enabled),
            "transparent": bool(self.transparent),
            "checked": self.checked,
            "focused": bool(self.focused),
            "covered": bool(self.covered),
            "z_index": int(self.z_index),
            "actionable": self.actionable,
            "rect": self.rect.to_dict() if self.rect is not None else None,
            "container_path": self.container_path,
            "paired_text_name": self.paired_text_name,
            "sprite_name": self.sprite_name,
        }


@dataclass(frozen=True)
class WindowSnapshot:
    """Snapshot of a top-level pdx_oldgui container window."""

    name: str
    template_name: str
    address: int
    source: str
    visible: bool
    enabled: bool
    active: bool
    z_index: int
    widgets: tuple[RawWidgetNode, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "template_name": self.template_name,
            "address": f"0x{self.address:X}",
            "source": self.source,
            "visible": bool(self.visible),
            "enabled": bool(self.enabled),
            "active": bool(self.active),
            "z_index": int(self.z_index),
            "widgets": [widget.to_dict() for widget in self.widgets],
        }


@dataclass(frozen=True)
class ViewportInfo:
    """Logical GUI dimensions and physical client viewport parameters."""

    logical_width: int
    logical_height: int
    scale_x: float
    scale_y: float
    viewport_width: int
    viewport_height: int
    viewport_offset_x: int
    viewport_offset_y: int

    def project_gui_point(self, gui_x: float, gui_y: float) -> ScreenPoint | None:
        """Project GUI coordinates into client-space pixel coordinates."""
        if (
            self.logical_width <= 0
            or self.logical_height <= 0
            or self.viewport_width <= 0
            or self.viewport_height <= 0
            or not math.isfinite(gui_x)
            or not math.isfinite(gui_y)
            or not math.isfinite(self.scale_x)
            or not math.isfinite(self.scale_y)
        ):
            return None
        px = ((gui_x * self.scale_x) / float(self.logical_width)) * float(
            self.viewport_width
        )
        py = ((gui_y * self.scale_y) / float(self.logical_height)) * float(
            self.viewport_height
        )
        if not math.isfinite(px) or not math.isfinite(py):
            return None
        return ScreenPoint(x=int(round(px)), y=int(round(py)))

    def to_dict(self) -> dict[str, Any]:
        return {
            "logical_width": int(self.logical_width),
            "logical_height": int(self.logical_height),
            "scale_x": round(_safe_float(self.scale_x), 4),
            "scale_y": round(_safe_float(self.scale_y), 4),
            "viewport_width": int(self.viewport_width),
            "viewport_height": int(self.viewport_height),
            "viewport_offset_x": int(self.viewport_offset_x),
            "viewport_offset_y": int(self.viewport_offset_y),
        }


@dataclass(frozen=True)
class ProbeSnapshot:
    """Complete immutable snapshot produced by one read pass."""

    status: ProviderStatus
    reason: str
    timestamp: float
    process_id: int
    build_version: str
    active_window_name: str
    focused_widget_addr: int
    viewport: ViewportInfo | None
    windows: tuple[WindowSnapshot, ...]
    read_duration_ms: float
    stats: dict[str, int] = field(default_factory=dict)
    raw_debug: dict[str, Any] | None = None
    console_open: bool = False

    def active_window(self) -> WindowSnapshot | None:
        for window in self.windows:
            if window.active:
                return window
        return None

    def to_dict(self, include_raw: bool = False) -> dict[str, Any]:
        data: dict[str, Any] = {
            "status": self.status.value,
            "reason": self.reason,
            "timestamp": round(_safe_float(self.timestamp), 6),
            "process_id": int(self.process_id),
            "build_version": self.build_version,
            "active_window_name": self.active_window_name,
            "focused_widget_addr": (
                f"0x{self.focused_widget_addr:X}" if self.focused_widget_addr else "0x0"
            ),
            "viewport": self.viewport.to_dict() if self.viewport is not None else None,
            "windows": [window.to_dict() for window in self.windows],
            "read_duration_ms": round(_safe_float(self.read_duration_ms), 3),
            "stats": {str(k): int(v) for k, v in self.stats.items()},
            "console_open": bool(self.console_open),
        }
        if include_raw and self.raw_debug is not None:
            data["raw_debug"] = self.raw_debug
        return data


@dataclass(frozen=True)
class BodyDeposit:
    """Single orbital resource deposit icon attached to a celestial body map icon."""

    resource_key: str
    resource_label: str
    amount: str
    exploited: bool


@dataclass(frozen=True)
class SystemBodyMapIcon:
    """Live screen-space map icon for a celestial body inside the active system view."""

    name: str
    target_point: ScreenPoint | None
    on_screen: bool
    is_capital: bool = False
    deposits: tuple[BodyDeposit, ...] = ()
    anomaly_point: ScreenPoint | None = None
    arch_site_point: ScreenPoint | None = None
    special_project_point: ScreenPoint | None = None
