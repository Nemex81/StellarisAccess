"""AST-pure semantic NVDA views (Fascia A) for savegame_view, election views, and leader_view."""

from __future__ import annotations

import re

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


def build_savegame_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    """Build semantic NVDA view for savegame_view.gui preserving section and close-ID contracts."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("savegame_view", tr("Salva Partita", "Save Game"), "", (), (), escape_closes=True)
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    sec_edit = tr("Campi di Testo", "Text Fields")
    sec_list = tr("Salvataggio ed Elenco", "Save and List")
    sec_info = tr("Informazioni Salvataggio", "Save Information")
    sec_act = tr("Azioni", "Actions")

    edit = next((w for w in vis if w.kind == WidgetKind.EDITBOX), None)
    if edit is not None:
        items.append(
            VirtualItem(
                item_id="savegame:edit:filename",
                label=tr("Nome Salvataggio", "Save Name"),
                value=clean_inline(edit.text),
                kind=VirtualItemKind.EDITBOX,
                enabled=bool(edit.enabled),
                checked=None,
                focused=bool(edit.focused),
                section=sec_edit,
                target_point=edit.rect.client_center if edit.rect else None,
                raw_path=edit.container_path,
                hint=tr("Invio entra in modifica nome; Ctrl Invio salva la partita.", "Enter edits the save name; Ctrl Enter saves the game."),
                **clip_kwargs(edit),
            )
        )
    cloud_chk = next((w for w in vis if w.kind == WidgetKind.CHECKBOX and "cloud" in w.name.lower()), None)
    if cloud_chk is not None:
        items.append(
            VirtualItem(
                item_id="savegame:chk:cloud_save",
                label=clean_inline(cloud_chk.text) or tr("Salvataggio Cloud", "Cloud Save"),
                value="",
                kind=VirtualItemKind.CHECKBOX,
                enabled=bool(cloud_chk.enabled),
                checked=cloud_chk.checked,
                focused=bool(cloud_chk.focused),
                section=sec_list,
                target_point=cloud_chk.rect.client_center if cloud_chk.rect else None,
                raw_path=cloud_chk.container_path,
                **clip_kwargs(cloud_chk),
            )
        )
    handled = {"header", "cloud_save_label", "filename_editbox_bg", "hide", "close", "close_button", "cancel"}
    if edit is not None:
        handled.add(edit.name.lower())
    if cloud_chk is not None:
        handled.add(cloud_chk.name.lower())
    items.extend(
        build_structured_items(
            vis,
            prefix="savegame",
            exclude_names=handled,
            section_edit=sec_edit,
            section_ctrl=sec_list,
            section_rows=sec_list,
            section_text=sec_info,
            max_items=180,
        )
    )
    hide_btn = _btn(vis, ("hide", "close", "close_button", "cancel"))
    if hide_btn is not None:
        items.append(
            VirtualItem(
                item_id="savegame_view:action:close",
                label=clean_inline(hide_btn.text) or tr("Chiudi Salva Partita", "Close Save Game"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(hide_btn.enabled),
                checked=None,
                focused=bool(hide_btn.focused),
                section=sec_act,
                target_point=hide_btn.rect.client_center if hide_btn.rect else None,
                raw_path=hide_btn.container_path,
                **clip_kwargs(hide_btn),
            )
        )
    items = enrich_generic_items_hints(items)
    rows_cnt = sum(1 for i in items if i.section == sec_list and i.kind == VirtualItemKind.BUTTON and "delete" not in i.item_id)
    if rows_cnt == 1:
        sub = tr("1 controllo salvataggio", "1 save control")
    elif rows_cnt > 1:
        sub = tr(f"{rows_cnt} controlli salvataggio", f"{rows_cnt} save controls")
    else:
        sub = clean_inline(edit.text) if edit else ""
    return VirtualView(
        view_id="savegame_view",
        title=tr("Salva Partita", "Save Game"),
        subtitle=sub,
        sections=_dedup_sections(items),
        items=tuple(items),
        escape_closes=True,
    )


def format_savegame_summary(view: VirtualView) -> str:
    """Concise semantic summary for Ctrl+R on savegame_view."""
    name_it = next((i for i in view.items if i.item_id == "savegame:edit:filename"), None)
    del_cnt = sum(1 for i in view.items if "delete" in i.item_id)
    parts = [view.title + "."]
    if name_it and name_it.value:
        parts.append(tr(f"Nome: {name_it.value}.", f"Name: {name_it.value}."))
    if view.subtitle:
        parts.append(f"{view.subtitle}.")
    if del_cnt:
        parts.append(tr("Attenzione: pulsanti Elimina irreversibili presenti.", "Warning: irreversible Delete buttons present."))
    return " ".join(parts)


_CAND_ROW_RE = re.compile(r"/candidate_entries/(row_\d+)(?:/|$)", re.I)


def _strip_redundant_prefix(text: str, prefixes: tuple[str, ...]) -> str:
    val = clean_inline(text)
    low = val.lower()
    for pfx in prefixes:
        p_low = pfx.lower()
        if low.startswith(p_low):
            stripped = val[len(pfx) :].lstrip(" :-–—").strip()
            if stripped:
                return stripped
    return val


def _build_election_candidate_items(
    vis: list[RawWidgetNode],
    sec_cand: str,
) -> tuple[list[VirtualItem], set[int]]:
    """Aggregate nested candidate_entries/row_<N> widgets into readable NVDA candidate items."""
    rows: dict[str, list[RawWidgetNode]] = {}
    consumed: set[int] = set()
    for w in vis:
        m = _CAND_ROW_RE.search(w.container_path or "")
        if m:
            rows.setdefault(m.group(1).lower(), []).append(w)
            consumed.add(w.address)
    if not rows:
        return ([], set())

    ordered_keys = sorted(rows.keys(), key=lambda k: int(k.split("_", 1)[1]))
    items: list[VirtualItem] = []
    for idx, rkey in enumerate(ordered_keys, start=1):
        rws = rows[rkey]
        by_name: dict[str, RawWidgetNode] = {rw.name.lower(): rw for rw in rws}
        sel_btn: RawWidgetNode | None = None
        is_selected = False
        if "selected" in by_name and by_name["selected"].kind == WidgetKind.BUTTON:
            sel_btn = by_name["selected"]
            is_selected = True
        elif "not_selected" in by_name and by_name["not_selected"].kind == WidgetKind.BUTTON:
            sel_btn = by_name["not_selected"]
            is_selected = False
        else:
            sel_btn = next(
                (
                    rw
                    for rw in rws
                    if rw.kind == WidgetKind.BUTTON
                    and rw.name.lower() not in ("rename_leader", "assign_character_button")
                ),
                None,
            )

        name_txt = (
            clean_inline(by_name["name_without_title_text"].text)
            if "name_without_title_text" in by_name and by_name["name_without_title_text"].text.strip()
            else (
                clean_inline(by_name["rename_leader"].text)
                if "rename_leader" in by_name and by_name["rename_leader"].text.strip()
                else (
                    clean_inline(by_name["leader_name"].text)
                    if "leader_name" in by_name and by_name["leader_name"].text.strip()
                    else (clean_inline(by_name["name"].text) if "name" in by_name else "")
                )
            )
        )
        role_txt = (
            clean_inline(by_name["councilor_title"].text)
            if "councilor_title" in by_name and by_name["councilor_title"].text.strip()
            else (clean_inline(by_name["leader_title"].text) if "leader_title" in by_name else "")
        )
        support_txt = (
            clean_inline(by_name["vote_share_label"].text)
            if "vote_share_label" in by_name and by_name["vote_share_label"].text.strip()
            else ""
        )
        sup_cnt_txt = (
            clean_inline(by_name["support_count"].text)
            if "support_count" in by_name and by_name["support_count"].text.strip()
            else ""
        )
        traits: list[str] = []
        seen_traits: set[str] = set()
        for rw in rws:
            if rw.kind == WidgetKind.TEXT and "/traits_overlapping_box/" in (rw.container_path or "").lower():
                tval = clean_inline(rw.text)
                if tval and tval.lower() not in seen_traits:
                    seen_traits.add(tval.lower())
                    traits.append(tval)

        parts: list[str] = [name_txt or tr(f"Candidato {idx}", f"Candidate {idx}")]
        if role_txt:
            parts.append(role_txt)
        if support_txt:
            parts.append(tr(f"Supporto {support_txt}", f"Support {support_txt}"))
        if sup_cnt_txt:
            parts.append(tr(f"voti {sup_cnt_txt}", f"votes {sup_cnt_txt}"))
        if is_selected:
            parts.append(tr("selezionato", "selected"))
        if traits:
            parts.append(tr("tratti: ", "traits: ") + ", ".join(traits))

        items.append(
            VirtualItem(
                item_id=f"election:candidate:{idx}",
                label=", ".join(parts),
                value=support_txt,
                kind=VirtualItemKind.BUTTON,
                enabled=bool(sel_btn.enabled) if sel_btn is not None else False,
                checked=True if is_selected else None,
                focused=bool(sel_btn.focused) if sel_btn is not None else False,
                section=sec_cand,
                target_point=sel_btn.rect.client_center if (sel_btn is not None and sel_btn.rect is not None) else None,
                raw_path=sel_btn.container_path if sel_btn is not None else f"candidate_entries/{rkey}",
                announce_value=False,
                **clip_kwargs(sel_btn),
            )
        )
    return (items, consumed)


def build_election_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    """Build semantic NVDA view for election_view.gui and democratic_election_view.gui."""
    win = window if window is not None else snapshot.active_window()
    vid = (win.name or win.source) if win else "election_view"
    is_dem = vid == "democratic_election_view"
    title = tr("Elezione Democratica", "Democratic Election") if is_dem else tr("Elezione", "Election")
    if win is None:
        return VirtualView(vid, title, "", (), (), escape_closes=True)
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    sec_info = tr("Dettagli Elezione", "Election Details")
    sec_cand = tr("Candidati", "Candidates")
    sec_act = tr("Azioni Elezione", "Election Actions")

    el_title = _txt(vis, ("title",))
    el_desc = _txt(vis, ("description",))
    nxt = _strip_redundant_prefix(
        _txt(vis, ("next_election",)),
        ("Prossima Elezione:", "Prossima elezione:", "Next Election:", "Next election:"),
    )
    cost = _strip_redundant_prefix(
        _txt(vis, ("election_cost",)),
        ("Costo:", "Cost:"),
    )

    if el_title:
        items.append(VirtualItem("election:title", tr("Titolo", "Title"), el_title, VirtualItemKind.TEXT, True, None, False, sec_info, None))
    if nxt:
        items.append(VirtualItem("election:next", tr("Prossima elezione", "Next election"), nxt, VirtualItemKind.TEXT, True, None, False, sec_info, None))
    if cost:
        items.append(VirtualItem("election:cost", tr("Costo", "Cost"), cost, VirtualItemKind.TEXT, True, None, False, sec_info, None))
    if el_desc:
        items.append(VirtualItem("election:desc", tr("Descrizione", "Description"), el_desc, VirtualItemKind.TEXT, True, None, False, sec_info, None))

    handled = {"title", "description", "next_election", "election_cost", "elect", "abstain", "close", "candidate_entries_background"}
    cand_items, consumed_addrs = _build_election_candidate_items(vis, sec_cand)
    if cand_items:
        items.extend(cand_items)
        rem_vis = [w for w in vis if w.address not in consumed_addrs and w.name.lower() != "candidate_entries"]
        if rem_vis:
            items.extend(
                build_structured_items(
                    rem_vis,
                    prefix="election",
                    exclude_names=handled,
                    section_ctrl=sec_act,
                    section_rows=sec_cand,
                    section_text=sec_cand,
                    max_items=160,
                )
            )
    else:
        items.extend(
            build_structured_items(
                vis,
                prefix="election",
                exclude_names=handled,
                section_ctrl=sec_act,
                section_rows=sec_cand,
                section_text=sec_cand,
                max_items=160,
            )
        )
    elect_btn = _btn(vis, ("elect",))
    if elect_btn is not None:
        elect_hint = (
            tr("Conferma il supporto per il candidato selezionato.", "Confirm support for the selected candidate.")
            if elect_btn.enabled
            else tr("Seleziona prima un candidato nella sezione Candidati.", "Select a candidate in the Candidates section first.")
        )
        items.append(
            VirtualItem(
                item_id="election:action:elect",
                label=clean_inline(elect_btn.text) or tr("Eleggi / Supporta", "Elect / Support"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(elect_btn.enabled),
                checked=None,
                focused=bool(elect_btn.focused),
                section=sec_act,
                target_point=elect_btn.rect.client_center if elect_btn.rect else None,
                raw_path=elect_btn.container_path,
                hint=elect_hint,
                **clip_kwargs(elect_btn),
            )
        )
    abstain_btn = _btn(vis, ("abstain",))
    if abstain_btn is not None:
        items.append(
            VirtualItem(
                item_id="election:action:abstain",
                label=clean_inline(abstain_btn.text) or tr("Astieniti", "Abstain"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(abstain_btn.enabled),
                checked=None,
                focused=bool(abstain_btn.focused),
                section=sec_act,
                target_point=abstain_btn.rect.client_center if abstain_btn.rect else None,
                raw_path=abstain_btn.container_path,
                **clip_kwargs(abstain_btn),
            )
        )
    close_btn = _btn(vis, ("close", "close_button"))
    if close_btn is not None:
        items.append(
            VirtualItem(
                item_id="election:action:close",
                label=clean_inline(close_btn.text) or tr("Chiudi Elezione", "Close Election"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=bool(close_btn.focused),
                section=sec_act,
                target_point=close_btn.rect.client_center if close_btn.rect else None,
                raw_path=close_btn.container_path,
                **clip_kwargs(close_btn),
            )
        )
    items = enrich_generic_items_hints(items)
    sub = ", ".join(x for x in (nxt, cost) if x)[:100]
    return VirtualView(
        view_id=vid,
        title=title,
        subtitle=sub,
        sections=_dedup_sections(items),
        items=tuple(items),
        escape_closes=True,
    )


def format_election_summary(view: VirtualView) -> str:
    """Concise semantic summary for Ctrl+R on election views."""
    parts = [f"{i.label}: {i.value}" for i in view.items if i.item_id in ("election:title", "election:next", "election:cost") and i.value]
    cands = [i for i in view.items if i.item_id.startswith("election:candidate:") or (i.section == tr("Candidati", "Candidates") and i.kind == VirtualItemKind.BUTTON)]
    if cands:
        parts.append(tr(f"{len(cands)} candidati", f"{len(cands)} candidates"))
        best: tuple[int, VirtualItem] | None = None
        for c in cands:
            m = re.search(r"-?\d+", c.value or "")
            if m:
                score = int(m.group(0))
                if best is None or score > best[0]:
                    best = (score, c)
        if best is not None:
            leader_name = best[1].label.split(",", 1)[0].strip()
            parts.append(tr(f"In testa: {leader_name}, supporto {best[0]}", f"Leading: {leader_name}, support {best[0]}"))
    return f"{view.title}. " + ". ".join(parts) + "." if parts else view.title


def build_leader_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    """Build semantic NVDA view for leader_view.gui."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("leader_view", tr("Scheda Leader", "Leader View"), "", (), (), escape_closes=True)
    vis = [w for w in win.widgets if w.visible and not w.covered]
    items: list[VirtualItem] = []

    sec_id = tr("Identità Leader", "Leader Identity")
    sec_tr = tr("Tratti e Dettagli", "Traits and Details")
    sec_act = tr("Azioni", "Actions")

    l_name = _txt(vis, ("ruler_name", "name"))
    l_title = _txt(vis, ("ruler_title",))
    l_species = _txt(vis, ("ruler_species",))
    if l_name:
        items.append(VirtualItem("leader:name", tr("Nome", "Name"), l_name, VirtualItemKind.TEXT, True, None, False, sec_id, None))
    if l_title:
        items.append(VirtualItem("leader:role", tr("Incarico", "Role"), l_title, VirtualItemKind.TEXT, True, None, False, sec_id, None))
    if l_species:
        items.append(VirtualItem("leader:species", tr("Specie", "Species"), l_species, VirtualItemKind.TEXT, True, None, False, sec_id, None))

    handled = {"title", "ruler_name", "name", "ruler_title", "ruler_species", "traits_label", "ok", "close"}
    items.extend(
        build_structured_items(
            vis,
            prefix="leader",
            exclude_names=handled,
            section_ctrl=sec_act,
            section_rows=sec_tr,
            section_text=sec_tr,
            max_items=100,
        )
    )
    ok_btn = _btn(vis, ("ok",))
    if ok_btn is not None:
        items.append(
            VirtualItem(
                item_id="leader:action:ok",
                label=clean_inline(ok_btn.text) or tr("Conferma", "OK"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(ok_btn.enabled),
                checked=None,
                focused=bool(ok_btn.focused),
                section=sec_act,
                target_point=ok_btn.rect.client_center if ok_btn.rect else None,
                raw_path=ok_btn.container_path,
                **clip_kwargs(ok_btn),
            )
        )
    close_btn = _btn(vis, ("close", "close_button"))
    if close_btn is not None:
        items.append(
            VirtualItem(
                item_id="leader:action:close",
                label=clean_inline(close_btn.text) or tr("Chiudi Scheda Leader", "Close Leader View"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=bool(close_btn.focused),
                section=sec_act,
                target_point=close_btn.rect.client_center if close_btn.rect else None,
                raw_path=close_btn.container_path,
                **clip_kwargs(close_btn),
            )
        )
    items = enrich_generic_items_hints(items)
    sub = ", ".join(x for x in (l_name, l_title) if x)[:100]
    return VirtualView(
        view_id="leader_view",
        title=tr("Scheda Leader", "Leader View"),
        subtitle=sub,
        sections=_dedup_sections(items),
        items=tuple(items),
        escape_closes=True,
    )


def format_leader_summary(view: VirtualView) -> str:
    """Concise semantic summary for Ctrl+R on leader_view."""
    parts = [f"{i.label}: {i.value}" for i in view.items if i.item_id in ("leader:name", "leader:role", "leader:species") and i.value]
    return f"{view.title}. " + ". ".join(parts) + "." if parts else view.title


__all__ = [
    "build_election_view",
    "build_leader_view",
    "build_savegame_view",
    "format_election_summary",
    "format_leader_summary",
    "format_savegame_summary",
]
