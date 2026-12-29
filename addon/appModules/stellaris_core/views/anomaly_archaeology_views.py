"""AST-pure semantic NVDA views (Fascia A) for anomaly_view and archaeology_view."""

from __future__ import annotations

from ..i18n import tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .generic_view_builder import build_structured_items, clean_inline, clip_kwargs, enrich_generic_items_hints
from .models import VirtualItem, VirtualItemKind, VirtualView


def _txt(vis: list[RawWidgetNode], names: tuple[str, ...]) -> str:
    low = {n.lower() for n in names}
    for w in vis:
        if w.kind == WidgetKind.TEXT and w.name.lower() in low:
            val = clean_inline(w.text)
            if val:
                return val
    return ""


def _btn(vis: list[RawWidgetNode], names: tuple[str, ...]) -> RawWidgetNode | None:
    low = {n.lower() for n in names}
    return next((w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() in low), None)


def _make_btn(item_id: str, w: RawWidgetNode, label: str, section: str, *, hint: str = "") -> VirtualItem:
    return VirtualItem(
        item_id=item_id,
        label=label,
        value="",
        kind=VirtualItemKind.BUTTON,
        enabled=bool(w.enabled),
        checked=None,
        focused=bool(w.focused),
        section=section,
        target_point=w.rect.client_center if w.rect is not None else None,
        raw_path=w.container_path,
        hint=hint if (w.enabled and not w.clipped) else "",
        **clip_kwargs(w),
    )


def _dedup_sections(items: list[VirtualItem]) -> tuple[str, ...]:
    out: list[str] = []
    for it in items:
        if it.section not in out:
            out.append(it.section)
    return tuple(out)


def build_anomaly_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    """Build semantic NVDA view for anomaly_view.gui."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("anomaly_view", tr("Anomalia", "Anomaly"), "", (), (), escape_closes=True)
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    sec_info = tr("Stato Anomalia", "Anomaly Status")
    sec_lead = tr("Scienziato e Ricerca", "Scientist and Research")
    sec_act = tr("Azioni Anomalia", "Anomaly Actions")

    title_txt = _txt(vis, ("title", "header")) or tr("Anomalia", "Anomaly")
    desc_txt = _txt(vis, ("desc", "description"))
    lvl = _txt(vis, ("level",))
    lvl_lbl = _txt(vis, ("level_label",)) or tr("Livello", "Level")
    dur = _txt(vis, ("level_duration",))
    dur_lbl = _txt(vis, ("level_duration_label",)) or tr("Durata stimata", "Estimated duration")
    prog = _txt(vis, ("progress_value",))
    prog_lbl = _txt(vis, ("progress_label",)) or tr("Avanzamento", "Progress")
    no_lead = _txt(vis, ("no_leader",))

    items.append(VirtualItem("anomaly:title", tr("Anomalia", "Anomaly"), title_txt, VirtualItemKind.TEXT, True, None, False, sec_info, None))
    if lvl:
        items.append(VirtualItem("anomaly:level", lvl_lbl, lvl, VirtualItemKind.TEXT, True, None, False, sec_info, None))
    if dur:
        items.append(VirtualItem("anomaly:duration", dur_lbl, dur, VirtualItemKind.TEXT, True, None, False, sec_info, None))
    if prog:
        items.append(VirtualItem("anomaly:progress", prog_lbl, prog, VirtualItemKind.TEXT, True, None, False, sec_info, None))
    if desc_txt:
        items.append(VirtualItem("anomaly:desc", tr("Descrizione", "Description"), desc_txt, VirtualItemKind.TEXT, True, None, False, sec_info, None))
    if no_lead:
        items.append(VirtualItem("anomaly:no_leader", tr("Scienziato", "Scientist"), no_lead, VirtualItemKind.TEXT, True, None, False, sec_lead, None))

    assign_btn = _btn(vis, ("large_assign_leader_button", "scientist"))
    if assign_btn is not None:
        items.append(_make_btn("anomaly:action:scientist", assign_btn, clean_inline(assign_btn.text) or tr("Assegna scienziato", "Assign scientist"), sec_lead, hint=tr("Invio apre la selezione dello scienziato.", "Enter opens scientist selection.")))

    research_btn = _btn(vis, ("research",))
    if research_btn is not None:
        items.append(_make_btn("anomaly:action:research", research_btn, clean_inline(research_btn.text) or tr("Ricerca anomalia", "Research anomaly"), sec_act, hint=tr("Invio o Ctrl Invio avvia la ricerca dell'anomalia.", "Enter or Ctrl Enter starts researching the anomaly.")))
    ok_btn = _btn(vis, ("ok",))
    if ok_btn is not None:
        items.append(_make_btn("anomaly:action:ok", ok_btn, clean_inline(ok_btn.text) or tr("Conferma", "Confirm"), sec_act, hint=tr("Invio conferma.", "Enter confirms.")))
    goto_btn = _btn(vis, ("goto",))
    if goto_btn is not None:
        items.append(_make_btn("anomaly:action:goto", goto_btn, clean_inline(goto_btn.text) or tr("Centra sul corpo", "Go to body"), sec_act, hint=tr("Centra la mappa sull'anomalia.", "Centers the map on the anomaly.")))
    tts_btn = _btn(vis, ("tts_button",))
    if tts_btn is not None:
        items.append(_make_btn("anomaly:action:tts", tts_btn, tr("Leggi con sintesi nativa", "Read with native TTS"), sec_act))

    handled = {"header", "title", "desc", "description", "level", "level_label", "level_duration", "level_duration_label", "progress_value", "progress_label", "no_leader", "large_assign_leader_button", "scientist", "research", "ok", "goto", "tts_button", "close", "desc_background", "level_background", "level_duration_background", "picture_background", "portrait"}
    extra = build_structured_items(vis, prefix="anomaly", exclude_names=handled, section_ctrl=sec_act, section_rows=sec_act, section_text=sec_info, max_items=80)
    items.extend(extra)

    close_btn = _btn(vis, ("close", "close_button", "cancel"))
    if close_btn is not None:
        items.append(_make_btn("anomaly:action:close", close_btn, clean_inline(close_btn.text) or tr("Chiudi Anomalia", "Close Anomaly"), sec_act, hint=tr("Chiude la finestra Anomalia (Escape).", "Closes the Anomaly window (Escape).")))

    items = enrich_generic_items_hints(items)
    sub_parts = [title_txt]
    if lvl:
        sub_parts.append(f"{lvl_lbl} {lvl}")
    if dur:
        sub_parts.append(dur)
    return VirtualView(
        view_id="anomaly_view",
        title=tr("Anomalia", "Anomaly"),
        subtitle=", ".join(sub_parts)[:100],
        sections=_dedup_sections(items),
        items=tuple(items),
        escape_closes=True,
    )


def format_anomaly_summary(view: VirtualView) -> str:
    """Concise semantic summary for Ctrl+R on anomaly_view."""
    parts = [f"{it.label}: {it.value}" for it in view.items if it.item_id in ("anomaly:title", "anomaly:level", "anomaly:duration", "anomaly:progress", "anomaly:no_leader") and it.value]
    return f"{view.title}. " + ". ".join(parts) + "." if parts else view.title


def build_archaeology_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    """Build semantic NVDA view for archaeology_view.gui."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("archaeology_view", tr("Sito Archeologico", "Archaeological Site"), "", (), (), escape_closes=True)
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    sec_status = tr("Stato Scavo", "Excavation Status")
    sec_story = tr("Storia e Indizi", "Story and Clues")
    sec_opts = tr("Scelte e Azioni", "Choices and Actions")

    site_name = _txt(vis, ("site_name", "name"))
    chap_sub = _txt(vis, ("chapter_subtitle", "title_text"))
    diff = _txt(vis, ("difficulty_type_value",))
    diff_lbl = _txt(vis, ("difficulty_type_text",)) or tr("Difficoltà", "Difficulty")
    clues = _txt(vis, ("clues_value",))
    clues_lbl = _txt(vis, ("clues_text",)) or tr("Indizi", "Clues")
    bonus = _txt(vis, ("leader_bonus_value",))
    bonus_lbl = _txt(vis, ("leader_bonus_text",)) or tr("Bonus leader", "Leader bonus")
    roll_chance = _txt(vis, ("roll_chance_text",))
    roll_lbl = _txt(vis, ("roll_chance_label",)) or tr("Probabilità successo", "Roll chance")
    roll_txt = _txt(vis, ("roll_text",))
    prog = _txt(vis, ("progress_text",))
    no_rep = _txt(vis, ("no_report_text",))

    if site_name:
        items.append(VirtualItem("arch:site", tr("Sito", "Site"), site_name, VirtualItemKind.TEXT, True, None, False, sec_status, None))
    if chap_sub:
        items.append(VirtualItem("arch:chapter", tr("Capitolo", "Chapter"), chap_sub, VirtualItemKind.TEXT, True, None, False, sec_status, None))
    if diff:
        items.append(VirtualItem("arch:diff", diff_lbl, diff, VirtualItemKind.TEXT, True, None, False, sec_status, None))
    if clues:
        items.append(VirtualItem("arch:clues", clues_lbl, clues, VirtualItemKind.TEXT, True, None, False, sec_status, None))
    if bonus:
        items.append(VirtualItem("arch:bonus", bonus_lbl, bonus, VirtualItemKind.TEXT, True, None, False, sec_status, None))
    if roll_chance:
        items.append(VirtualItem("arch:chance", roll_lbl, roll_chance, VirtualItemKind.TEXT, True, None, False, sec_status, None))
    if roll_txt:
        items.append(VirtualItem("arch:roll", tr("Ultimo tiro", "Last roll"), roll_txt, VirtualItemKind.TEXT, True, None, False, sec_status, None))
    if prog:
        items.append(VirtualItem("arch:progress", tr("Avanzamento", "Progress"), prog, VirtualItemKind.TEXT, True, None, False, sec_status, None))
    if no_rep:
        items.append(VirtualItem("arch:no_report", tr("Stato rapporto", "Report status"), no_rep, VirtualItemKind.TEXT, True, None, False, sec_status, None))

    handled = {
        "site_name", "name", "chapter_subtitle", "title_text",
        "difficulty_type_text", "difficulty_type_value",
        "clues_text", "clues_value", "leader_bonus_text", "leader_bonus_value",
        "roll_chance_label", "roll_chance_text", "roll_text", "progress_text", "no_report_text",
        "close", "close_button", "leave_button", "goto_site_button", "tts_button", "chapters_button",
    }
    structured = build_structured_items(
        vis,
        prefix="arch",
        exclude_names=handled,
        section_ctrl=sec_opts,
        section_rows=sec_opts,
        section_text=sec_story,
        max_items=180,
        info_first=True,
    )
    items.extend(structured)

    goto_btn = _btn(vis, ("goto_site_button",))
    if goto_btn is not None:
        items.append(_make_btn("arch:action:goto", goto_btn, tr("Vai al sito archeologico", "Go to archaeological site"), sec_opts))
    chap_btn = _btn(vis, ("chapters_button",))
    if chap_btn is not None:
        items.append(_make_btn("arch:action:chapters", chap_btn, clean_inline(chap_btn.text) or tr("Capitoli", "Chapters"), sec_opts))
    tts_btn = _btn(vis, ("tts_button",))
    if tts_btn is not None:
        items.append(_make_btn("arch:action:tts", tts_btn, tr("Leggi con sintesi nativa", "Read with native TTS"), sec_opts))
    close_btn = _btn(vis, ("close", "close_button", "leave_button"))
    if close_btn is not None:
        items.append(_make_btn("arch:action:close", close_btn, clean_inline(close_btn.text) or tr("Chiudi Sito Archeologico", "Close Archaeological Site"), sec_opts, hint=tr("Chiude la finestra (Escape).", "Closes the window (Escape).")))

    items = enrich_generic_items_hints(items)
    sub = ", ".join(x for x in (site_name, chap_sub) if x)[:100]
    return VirtualView(
        view_id="archaeology_view",
        title=tr("Sito Archeologico", "Archaeological Site"),
        subtitle=sub,
        sections=_dedup_sections(items),
        items=tuple(items),
        escape_closes=True,
    )


def format_archaeology_summary(view: VirtualView) -> str:
    """Concise semantic summary for Ctrl+R on archaeology_view."""
    parts = [f"{it.label}: {it.value}" for it in view.items if it.item_id in ("arch:site", "arch:chapter", "arch:diff", "arch:clues", "arch:chance", "arch:progress") and it.value]
    return f"{view.title}. " + ". ".join(parts) + "." if parts else view.title


__all__ = [
    "build_anomaly_view",
    "build_archaeology_view",
    "format_anomaly_summary",
    "format_archaeology_summary",
]
