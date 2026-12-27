"""AST-pure dedicated NVDA views for exploration, anomalies, archaeology, astral rifts, and storms."""

from __future__ import annotations

from ..models import ProbeSnapshot, WidgetKind, WindowSnapshot
from .generic_view_builder import build_structured_items, clean_inline
from .models import VirtualItem, VirtualItemKind, VirtualView

_EXPLORATION_META: dict[str, tuple[str, str, str]] = {
    "anomaly_view": ("Anomalia", "Dettagli e Ricerca", "Azioni Anomalia"),
    "archaeology_view": ("Sito Archeologico", "Storia e Capitoli", "Scavo e Opzioni"),
    "astral_rift_view": ("Fenditura Astrale", "Storia e Fasi", "Esplorazione e Opzioni"),
    "cosmic_storm_visible_view": ("Tempesta Cosmica", "Dettagli Tempesta", "Azioni"),
    "ambient_object_view": ("Oggetto Spaziale", "Dettagli Oggetto", "Azioni"),
    "the_tempest_invocator_relic_view": ("Invocatore della Tempesta", "Stato Reliquia", "Azioni Reliquia"),
}


def build_exploration_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a structured Italian view for exploration and discovery sub-windows."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("exploration_view", "Esplorazione", "", (), (), escape_closes=True)
    vid = win.name or win.source or "exploration_view"
    title, sec_info, sec_ctrl = _EXPLORATION_META.get(
        vid, _EXPLORATION_META.get(win.source, ("Esplorazione", "Dettagli", "Azioni"))
    )
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    exclude = {"close", "close_button", "cancel", "cancel_button", "leave_button"}
    built = build_structured_items(
        vis,
        prefix=vid,
        exclude_names=exclude,
        section_edit="Campi di Testo",
        section_ctrl=sec_ctrl,
        section_rows=sec_ctrl,
        section_text=sec_info,
        assign_generic_close=False,
        max_items=240,
    )
    items.extend(built)

    close_btn = next(
        (w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() in exclude and w.rect and w.rect.client_center),
        None,
    )
    if close_btn is not None:
        items.append(
            VirtualItem(
                item_id=f"{vid}:action:close",
                label=clean_inline(close_btn.text) or f"Chiudi {title}",
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=bool(close_btn.focused),
                section="Azioni",
                target_point=close_btn.rect.client_center,
                raw_path=close_btn.container_path,
            )
        )

    sections: list[str] = []
    for it in items:
        if it.section not in sections:
            sections.append(it.section)
    sub = next((it.label for it in items if it.kind == VirtualItemKind.TEXT and it.label), "")[:80]
    return VirtualView(
        view_id=vid,
        title=title,
        subtitle=sub,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )
