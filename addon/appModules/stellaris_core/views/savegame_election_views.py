"""AST-pure semantic NVDA views (Fascia A) for savegame_view, election views, and leader_view."""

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
    nxt = _txt(vis, ("next_election",))
    cost = _txt(vis, ("election_cost",))

    if el_title:
        items.append(VirtualItem("election:title", tr("Titolo", "Title"), el_title, VirtualItemKind.TEXT, True, None, False, sec_info, None))
    if nxt:
        items.append(VirtualItem("election:next", tr("Prossima elezione", "Next election"), nxt, VirtualItemKind.TEXT, True, None, False, sec_info, None))
    if cost:
        items.append(VirtualItem("election:cost", tr("Costo", "Cost"), cost, VirtualItemKind.TEXT, True, None, False, sec_info, None))
    if el_desc:
        items.append(VirtualItem("election:desc", tr("Descrizione", "Description"), el_desc, VirtualItemKind.TEXT, True, None, False, sec_info, None))

    handled = {"title", "description", "next_election", "election_cost", "elect", "abstain", "close", "candidate_entries_background"}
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
    cands = sum(1 for i in view.items if i.section == tr("Candidati", "Candidates") and i.kind == VirtualItemKind.BUTTON)
    if cands:
        parts.append(tr(f"{cands} opzioni candidato", f"{cands} candidate options"))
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
