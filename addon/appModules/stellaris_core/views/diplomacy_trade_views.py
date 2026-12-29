"""AST-pure semantic NVDA views (Fascia A) for trade_view, diplomacy_incoming_view, and diplomacy_voting_view."""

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


def _dedup_sections(items: list[VirtualItem]) -> tuple[str, ...]:
    out: list[str] = []
    for it in items:
        if it.section not in out:
            out.append(it.section)
    return tuple(out)


def build_trade_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    """Build semantic NVDA view for trade_view.gui."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("trade_view", tr("Scambio Diplomatico", "Trade Deal"), "", (), (), escape_closes=True)
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    sec_tabs = tr("Schede", "Tabs")
    sec_sum = tr("Riepilogo Accordo", "Deal Summary")
    sec_items = tr("Termini e Risorse", "Terms and Resources")
    sec_act = tr("Conferma e Azioni", "Confirm and Actions")

    for tid, names, fb in (
        ("trade:tab:offer", ("offer_tab_active", "offer_tab"), tr("Offerta", "Offer")),
        ("trade:tab:demand", ("demand_tab_active", "demand_tab"), tr("Richiesta", "Demand")),
    ):
        tb = _btn(vis, names)
        if tb is not None:
            is_act = tb.name.lower().endswith("_active")
            items.append(
                VirtualItem(
                    item_id=tid,
                    label=clean_inline(tb.text) or fb,
                    value=tr("attiva", "active") if is_act else "",
                    kind=VirtualItemKind.TAB,
                    enabled=bool(tb.enabled),
                    checked=is_act,
                    focused=bool(tb.focused),
                    section=sec_tabs,
                    target_point=tb.rect.client_center if tb.rect else None,
                    raw_path=tb.container_path,
                    **clip_kwargs(tb),
                )
            )

    actor = _txt(vis, ("actor_name",))
    recip = _txt(vis, ("recipient_name",))
    will = _txt(vis, ("trade_willingness_value",))
    sat = _txt(vis, ("their_satisfaction",))
    length_val = _txt(vis, ("length_value",))
    if actor or recip:
        items.append(VirtualItem("trade:parties", tr("Parti", "Parties"), f"{actor} / {recip}".strip(" /"), VirtualItemKind.TEXT, True, None, False, sec_sum, None))
    if will:
        items.append(VirtualItem("trade:willingness", tr("Accettazione AI", "AI willingness"), will, VirtualItemKind.TEXT, True, None, False, sec_sum, None))
    if sat:
        items.append(VirtualItem("trade:satisfaction", tr("Valutazione accordo", "Deal evaluation"), sat, VirtualItemKind.TEXT, True, None, False, sec_sum, None))
    if length_val:
        items.append(VirtualItem("trade:length", tr("Durata", "Length"), length_val, VirtualItemKind.TEXT, True, None, False, sec_sum, None))

    handled = {
        "offer_tab", "offer_tab_active", "demand_tab", "demand_tab_active",
        "actor_name", "recipient_name", "trade_willingness_value", "their_satisfaction",
        "length_value", "trade_deal_length_label", "header",
        "confirm_button", "cancel_button", "close", "close_button",
    }
    items.extend(
        build_structured_items(
            vis,
            prefix="trade",
            exclude_names=handled,
            section_ctrl=sec_items,
            section_rows=sec_items,
            section_text=sec_sum,
            max_items=200,
        )
    )
    confirm = _btn(vis, ("confirm_button",))
    if confirm is not None:
        items.append(VirtualItem("trade:action:confirm", clean_inline(confirm.text) or tr("Conferma scambio", "Confirm deal"), "", VirtualItemKind.BUTTON, bool(confirm.enabled), None, bool(confirm.focused), sec_act, confirm.rect.client_center if confirm.rect else None, raw_path=confirm.container_path, **clip_kwargs(confirm)))
    cancel = _btn(vis, ("cancel_button", "close", "close_button"))
    if cancel is not None:
        items.append(VirtualItem("trade:action:close", clean_inline(cancel.text) or tr("Chiudi Scambio", "Close Trade"), "", VirtualItemKind.BUTTON, bool(cancel.enabled), None, bool(cancel.focused), sec_act, cancel.rect.client_center if cancel.rect else None, raw_path=cancel.container_path, **clip_kwargs(cancel)))

    items = enrich_generic_items_hints(items)
    sub = ", ".join(x for x in (recip, will, length_val) if x)[:100]
    return VirtualView(
        view_id="trade_view",
        title=tr("Scambio Diplomatico", "Trade Deal"),
        subtitle=sub,
        sections=_dedup_sections(items),
        items=tuple(items),
        escape_closes=True,
    )


def format_trade_summary(view: VirtualView) -> str:
    """Concise semantic summary for Ctrl+R on trade_view."""
    parts = [f"{i.label}: {i.value}" for i in view.items if i.item_id in ("trade:parties", "trade:willingness", "trade:satisfaction", "trade:length") and i.value]
    return f"{view.title}. " + ". ".join(parts) + "." if parts else view.title


def build_diplomacy_incoming_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    """Build semantic NVDA view for diplomacy_incoming_view.gui."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("diplomacy_incoming_view", tr("Proposta Diplomatica", "Incoming Diplomacy"), "", (), (), escape_closes=True)
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    sec_head = tr("Proposta", "Proposal")
    sec_terms = tr("Termini ed Effetti", "Terms and Effects")
    sec_act = tr("Decisione", "Decision")

    act_title = _txt(vis, ("action_title", "title", "heading", "header"))
    sender = _txt(vis, ("empire_name",))
    gov = _txt(vis, ("empire_government_type",))
    pers = _txt(vis, ("empire_personality_type",))
    msg = _txt(vis, ("alien_message", "offer_description", "text"))
    eff = _txt(vis, ("effects_text",))
    dec_cost = _txt(vis, ("decline_cost",))
    deal_len = _txt(vis, ("deal_length",))

    if act_title:
        items.append(VirtualItem("dipinc:title", tr("Tipo proposta", "Proposal type"), act_title, VirtualItemKind.TEXT, True, None, False, sec_head, None))
    if sender:
        sender_val = f"{sender} ({', '.join(x for x in (gov, pers) if x)})" if (gov or pers) else sender
        items.append(VirtualItem("dipinc:sender", tr("Mittente", "Sender"), sender_val, VirtualItemKind.TEXT, True, None, False, sec_head, None))
    if msg:
        items.append(VirtualItem("dipinc:message", tr("Messaggio", "Message"), msg, VirtualItemKind.TEXT, True, None, False, sec_head, None))
    if deal_len:
        items.append(VirtualItem("dipinc:length", tr("Durata", "Duration"), deal_len, VirtualItemKind.TEXT, True, None, False, sec_terms, None))
    if eff:
        items.append(VirtualItem("dipinc:effects", tr("Effetti", "Effects"), eff, VirtualItemKind.TEXT, True, None, False, sec_terms, None))
    if dec_cost:
        items.append(VirtualItem("dipinc:decline_cost", tr("Costo rifiuto", "Decline cost"), dec_cost, VirtualItemKind.TEXT, True, None, False, sec_terms, None))

    handled = {
        "action_title", "title", "heading", "header", "empire_name", "empire_government_type",
        "empire_personality_type", "alien_message", "offer_description", "text", "effects_text",
        "decline_cost", "deal_length", "confirm_button", "cancel_button", "close",
        "empire_flag", "flag_button", "tts_button", "focus_on",
    }
    items.extend(
        build_structured_items(
            vis,
            prefix="dipinc",
            exclude_names=handled,
            section_ctrl=sec_terms,
            section_rows=sec_terms,
            section_text=sec_terms,
            max_items=160,
        )
    )
    confirm = _btn(vis, ("confirm_button",))
    if confirm is not None:
        items.append(VirtualItem("dipinc:action:accept", clean_inline(confirm.text) or tr("Accetta proposta", "Accept proposal"), "", VirtualItemKind.BUTTON, bool(confirm.enabled), None, bool(confirm.focused), sec_act, confirm.rect.client_center if confirm.rect else None, raw_path=confirm.container_path, **clip_kwargs(confirm)))
    decline = _btn(vis, ("cancel_button",))
    if decline is not None:
        items.append(VirtualItem("dipinc:action:decline", clean_inline(decline.text) or tr("Rifiuta proposta", "Decline proposal"), "", VirtualItemKind.BUTTON, bool(decline.enabled), None, bool(decline.focused), sec_act, decline.rect.client_center if decline.rect else None, raw_path=decline.container_path, **clip_kwargs(decline)))
    focus_btn = _btn(vis, ("focus_on",))
    if focus_btn is not None:
        items.append(VirtualItem("dipinc:action:focus", tr("Centra sull'impero", "Focus empire"), "", VirtualItemKind.BUTTON, bool(focus_btn.enabled), None, bool(focus_btn.focused), sec_act, focus_btn.rect.client_center if focus_btn.rect else None, raw_path=focus_btn.container_path, **clip_kwargs(focus_btn)))
    tts = _btn(vis, ("tts_button",))
    if tts is not None:
        items.append(VirtualItem("dipinc:action:tts", tr("Leggi con sintesi nativa", "Read with native TTS"), "", VirtualItemKind.BUTTON, bool(tts.enabled), None, bool(tts.focused), sec_act, tts.rect.client_center if tts.rect else None, raw_path=tts.container_path, **clip_kwargs(tts)))
    close_btn = _btn(vis, ("close",))
    if close_btn is not None:
        items.append(VirtualItem("dipinc:action:close", clean_inline(close_btn.text) or tr("Chiudi", "Close"), "", VirtualItemKind.BUTTON, bool(close_btn.enabled), None, bool(close_btn.focused), sec_act, close_btn.rect.client_center if close_btn.rect else None, raw_path=close_btn.container_path, **clip_kwargs(close_btn)))

    items = enrich_generic_items_hints(items)
    sub = ", ".join(x for x in (sender, act_title) if x)[:100]
    return VirtualView(
        view_id="diplomacy_incoming_view",
        title=tr("Proposta Diplomatica", "Incoming Diplomacy"),
        subtitle=sub,
        sections=_dedup_sections(items),
        items=tuple(items),
        escape_closes=True,
    )


def format_diplomacy_incoming_summary(view: VirtualView) -> str:
    """Concise semantic summary for Ctrl+R on diplomacy_incoming_view."""
    parts = [f"{i.label}: {i.value}" for i in view.items if i.item_id in ("dipinc:title", "dipinc:sender", "dipinc:message", "dipinc:decline_cost") and i.value]
    return f"{view.title}. " + ". ".join(parts) + "." if parts else view.title


def build_diplomacy_voting_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    """Build semantic NVDA view for diplomacy_voting_view.gui."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("diplomacy_voting_view", tr("Votazione Diplomatica", "Diplomatic Vote"), "", (), (), escape_closes=True)
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    sec_info = tr("Oggetto Votazione", "Vote Subject")
    sec_allies = tr("Alleati e Partecipanti", "Allies and Participants")
    sec_act = tr("Voto", "Vote")

    v_title = _txt(vis, ("title", "vote_type_text"))
    v_name = _txt(vis, ("name",))
    v_desc = _txt(vis, ("description",))
    v_pow = _txt(vis, ("power",))
    v_timeout = _txt(vis, ("timeout",))
    wg_name = _txt(vis, ("war_goal_name",))
    wg_desc = _txt(vis, ("war_goal_desc",))

    if v_title:
        items.append(VirtualItem("dipvote:title", tr("Votazione", "Vote"), v_title, VirtualItemKind.TEXT, True, None, False, sec_info, None))
    if v_name:
        items.append(VirtualItem("dipvote:target", tr("Soggetto", "Subject"), v_name, VirtualItemKind.TEXT, True, None, False, sec_info, None))
    if v_timeout:
        items.append(VirtualItem("dipvote:timeout", tr("Scadenza", "Timeout"), v_timeout, VirtualItemKind.TEXT, True, None, False, sec_info, None))
    if v_pow:
        items.append(VirtualItem("dipvote:power", tr("Potenza", "Power"), v_pow, VirtualItemKind.TEXT, True, None, False, sec_info, None))
    if wg_name:
        items.append(VirtualItem("dipvote:wargoal", tr("Obiettivo di guerra", "War goal"), f"{wg_name} {wg_desc}".strip(), VirtualItemKind.TEXT, True, None, False, sec_info, None))
    if v_desc:
        items.append(VirtualItem("dipvote:desc", tr("Descrizione", "Description"), v_desc, VirtualItemKind.TEXT, True, None, False, sec_info, None))

    handled = {"title", "vote_type_text", "name", "description", "power", "timeout", "war_goal_name", "war_goal_desc", "vote_yes", "vote_no", "close", "flag"}
    items.extend(
        build_structured_items(
            vis,
            prefix="dipvote",
            exclude_names=handled,
            section_ctrl=sec_act,
            section_rows=sec_allies,
            section_text=sec_allies,
            max_items=120,
        )
    )
    yes_btn = _btn(vis, ("vote_yes",))
    if yes_btn is not None:
        items.append(VirtualItem("dipvote:action:yes", clean_inline(yes_btn.text) or tr("Vota Sì", "Vote Yes"), "", VirtualItemKind.BUTTON, bool(yes_btn.enabled), None, bool(yes_btn.focused), sec_act, yes_btn.rect.client_center if yes_btn.rect else None, raw_path=yes_btn.container_path, **clip_kwargs(yes_btn)))
    no_btn = _btn(vis, ("vote_no",))
    if no_btn is not None:
        items.append(VirtualItem("dipvote:action:no", clean_inline(no_btn.text) or tr("Vota No", "Vote No"), "", VirtualItemKind.BUTTON, bool(no_btn.enabled), None, bool(no_btn.focused), sec_act, no_btn.rect.client_center if no_btn.rect else None, raw_path=no_btn.container_path, **clip_kwargs(no_btn)))
    close_btn = _btn(vis, ("close",))
    if close_btn is not None:
        items.append(VirtualItem("dipvote:action:close", clean_inline(close_btn.text) or tr("Chiudi", "Close"), "", VirtualItemKind.BUTTON, bool(close_btn.enabled), None, bool(close_btn.focused), sec_act, close_btn.rect.client_center if close_btn.rect else None, raw_path=close_btn.container_path, **clip_kwargs(close_btn)))

    items = enrich_generic_items_hints(items)
    sub = ", ".join(x for x in (v_title, v_timeout) if x)[:100]
    return VirtualView(
        view_id="diplomacy_voting_view",
        title=tr("Votazione Diplomatica", "Diplomatic Vote"),
        subtitle=sub,
        sections=_dedup_sections(items),
        items=tuple(items),
        escape_closes=True,
    )


def format_diplomacy_voting_summary(view: VirtualView) -> str:
    """Concise semantic summary for Ctrl+R on diplomacy_voting_view."""
    parts = [f"{i.label}: {i.value}" for i in view.items if i.item_id in ("dipvote:title", "dipvote:target", "dipvote:timeout", "dipvote:wargoal") and i.value]
    return f"{view.title}. " + ". ".join(parts) + "." if parts else view.title


__all__ = [
    "build_diplomacy_incoming_view",
    "build_diplomacy_voting_view",
    "build_trade_view",
    "format_diplomacy_incoming_summary",
    "format_diplomacy_voting_summary",
    "format_trade_summary",
]
