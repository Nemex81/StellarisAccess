"""AST-pure dedicated NVDA views for exploration, anomalies, archaeology, astral rifts, and storms."""

from __future__ import annotations

from ..i18n import is_english, tr
from ..models import ProbeSnapshot, WidgetKind, WindowSnapshot
from .generic_view_builder import build_structured_items, clean_inline, enrich_generic_items_hints
from .models import VirtualItem, VirtualItemKind, VirtualView

_EXPLORATION_META: dict[str, tuple[str, str, str]] = {
    "anomaly_view": ("Anomalia", "Dettagli e Ricerca", "Azioni Anomalia"),
    "archaeology_view": ("Sito Archeologico", "Storia e Capitoli", "Scavo e Opzioni"),
    "astral_rift_view": ("Fenditura Astrale", "Storia e Fasi", "Esplorazione e Opzioni"),
    "cosmic_storm_visible_view": ("Tempesta Cosmica", "Dettagli Tempesta", "Azioni"),
    "ambient_object_view": ("Oggetto Spaziale", "Dettagli Oggetto", "Azioni"),
    "the_tempest_invocator_relic_view": ("Invocatore della Tempesta", "Stato Reliquia", "Azioni Reliquia"),
}


_EXPLORATION_META_EN: dict[str, tuple[str, str, str]] = {
    "anomaly_view": ("Anomaly", "Details and Research", "Anomaly Actions"),
    "archaeology_view": ("Archaeological Site", "Story and Chapters", "Excavation and Options"),
    "astral_rift_view": ("Astral Rift", "Story and Stages", "Exploration and Options"),
    "cosmic_storm_visible_view": ("Cosmic Storm", "Storm Details", "Actions"),
    "ambient_object_view": ("Space Object", "Object Details", "Actions"),
    "the_tempest_invocator_relic_view": ("Tempest Invocator", "Relic Status", "Relic Actions"),
}


def build_exploration_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a structured bilingual (IT/EN) view for exploration and discovery sub-windows."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("exploration_view", tr("Esplorazione", "Exploration"), "", (), (), escape_closes=True)
    vid = win.name or win.source or "exploration_view"
    meta = _EXPLORATION_META_EN if is_english() else _EXPLORATION_META
    default_meta = ("Exploration", "Details", "Actions") if is_english() else ("Esplorazione", "Dettagli", "Azioni")
    title, sec_info, sec_ctrl = meta.get(vid, meta.get(win.source, default_meta))
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    exclude = {"close", "close_button", "cancel", "cancel_button", "leave_button"}
    built = build_structured_items(
        vis,
        prefix=vid,
        exclude_names=exclude,
        section_edit=tr("Campi di Testo", "Text Fields"),
        section_ctrl=sec_ctrl,
        section_rows=sec_ctrl,
        section_text=sec_info,
        assign_generic_close=False,
        max_items=240,
        info_first=True,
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
                label=clean_inline(close_btn.text) or tr(f"Chiudi {title}", f"Close {title}"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=bool(close_btn.focused),
                section=tr("Azioni", "Actions"),
                target_point=close_btn.rect.client_center,
                raw_path=close_btn.container_path,
                clipped=bool(close_btn.clipped),
            )
        )

    items = enrich_generic_items_hints(items)
    dd_sec_lbl = tr("Opzioni Menu a Tendina", "Dropdown Options")
    fk = f"{vid}:dropdown" if any(i.section == dd_sec_lbl for i in items) else ""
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
        focus_key=fk,
    )
