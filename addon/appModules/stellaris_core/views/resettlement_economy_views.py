"""AST-pure dedicated NVDA views for resettlement, sectors, synaptic lathe, savegame, and outliner options."""

from __future__ import annotations

from dataclasses import replace
import re

from ..i18n import is_english, tr
from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .generic_view_builder import build_structured_items, clean_inline, clip_kwargs
from .models import VirtualItem, VirtualItemKind, VirtualView

_OPT_ROW_RE = re.compile(r"/row_(\d+)(?:/|$)", re.IGNORECASE)

_ECON_META: dict[str, tuple[str, str, str]] = {
    "manual_resettlement_view": ("Reinsediamento Manuale", "Riepilogo Pianeti", "Selezione e Spostamento"),
    "slave_pool_view": ("Mercato Schiavi", "Riepilogo", "Popolazione e Filtri"),
    "sector_edit_view": ("Gestione Settore", "Dettagli Settore", "Sistemi e Opzioni"),
    "sector_resources_transfer_view": ("Trasferimento Risorse Settore", "Risorse", "Trasferimenti"),
    "synaptic_lathe_view": ("Tornio Sinaptico", "Stato Struttura", "Distretti, Edifici e Coda"),
    "savegame_view": ("Salva Partita", "Informazioni Salvataggio", "Salvataggio ed Elenco"),
    "outliner_options": ("Opzioni Outliner", "Categorie", "Visibilità e Ordine"),
}


_ECON_META_EN: dict[str, tuple[str, str, str]] = {
    "manual_resettlement_view": ("Manual Resettlement", "Planet Summary", "Selection and Transfer"),
    "slave_pool_view": ("Slave Market", "Summary", "Pops and Filters"),
    "sector_edit_view": ("Sector Management", "Sector Details", "Systems and Options"),
    "sector_resources_transfer_view": ("Sector Resource Transfer", "Resources", "Transfers"),
    "synaptic_lathe_view": ("Synaptic Lathe", "Facility Status", "Districts, Buildings, and Queue"),
    "savegame_view": ("Save Game", "Save Details", "Saving and List"),
    "outliner_options": ("Outliner Options", "Categories", "Visibility and Order"),
}


def _build_outliner_options_view(vis: list[RawWidgetNode]) -> VirtualView:
    """Dedicated bilingual view for outliner_options_window (categories + spinner + checkboxes)."""
    title = tr("Opzioni Outliner", "Outliner Options")
    sec_cat = tr("Categorie Outliner", "Outliner Categories")
    sec_extra = tr("Opzioni Aggiuntive", "Additional Options")
    sec_act = tr("Azioni", "Actions")
    items: list[VirtualItem] = []

    rows: dict[int, list[RawWidgetNode]] = {}
    for w in vis:
        m = _OPT_ROW_RE.search(w.container_path)
        if m:
            rows.setdefault(int(m.group(1)), []).append(w)

    for ridx in sorted(rows):
        rnodes = rows[ridx]
        title_nd = next((w for w in rnodes if w.kind == WidgetKind.TEXT and w.name.lower() == "title" and clean_inline(w.text)), None)
        chk_nd = next((w for w in rnodes if w.kind == WidgetKind.CHECKBOX and w.name.lower() == "disable"), None)
        up_nd = next((w for w in rnodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "up"), None)
        dn_nd = next((w for w in rnodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "down"), None)
        row_title = clean_inline(title_nd.text) if title_nd is not None else tr(f"Categoria {ridx + 1}", f"Category {ridx + 1}")
        clip_ref = chk_nd or title_nd or up_nd or dn_nd
        if chk_nd is not None:
            items.append(
                VirtualItem(
                    item_id=f"outliner_options:cat:{ridx}:toggle",
                    label=row_title,
                    value="",
                    kind=VirtualItemKind.CHECKBOX,
                    enabled=bool(chk_nd.enabled),
                    checked=chk_nd.checked,
                    focused=bool(chk_nd.focused),
                    section=sec_cat,
                    target_point=chk_nd.rect.client_center if chk_nd.rect else None,
                    raw_path=chk_nd.container_path,
                    hint=tr("Invio o Spazio mostra o nasconde questa categoria nell'Outliner.", "Enter or Space shows or hides this Outliner category."),
                    **clip_kwargs(clip_ref),
                )
            )
        elif title_nd is not None:
            items.append(
                VirtualItem(
                    item_id=f"outliner_options:cat:{ridx}:title",
                    label=row_title,
                    value="",
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section=sec_cat,
                    target_point=None,
                    raw_path=title_nd.container_path,
                    **clip_kwargs(clip_ref),
                )
            )
        if up_nd is not None:
            items.append(
                VirtualItem(
                    item_id=f"outliner_options:cat:{ridx}:up",
                    label=tr(f"{row_title}: Sposta su", f"{row_title}: Move up"),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(up_nd.enabled),
                    checked=None,
                    focused=bool(up_nd.focused),
                    section=sec_cat,
                    target_point=up_nd.rect.client_center if up_nd.rect else None,
                    raw_path=up_nd.container_path,
                    hint=tr("Sposta la categoria una posizione più in alto.", "Moves this category one position up."),
                    **clip_kwargs(up_nd),
                )
            )
        if dn_nd is not None:
            items.append(
                VirtualItem(
                    item_id=f"outliner_options:cat:{ridx}:down",
                    label=tr(f"{row_title}: Sposta giù", f"{row_title}: Move down"),
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(dn_nd.enabled),
                    checked=None,
                    focused=bool(dn_nd.focused),
                    section=sec_cat,
                    target_point=dn_nd.rect.client_center if dn_nd.rect else None,
                    raw_path=dn_nd.container_path,
                    hint=tr("Sposta la categoria una posizione più in basso.", "Moves this category one position down."),
                    **clip_kwargs(dn_nd),
                )
            )

    # Spinner: supports both container traversal (SPINNER + _prev/_next) and Z-order fallback (spinner_upButton/spinner_downButton).
    sp_title_nd = next((w for w in vis if w.kind == WidgetKind.TEXT and w.name.lower() == "planet_display_mode_spinner_title" and clean_inline(w.text)), None)
    sp_val_nd = next((w for w in vis if w.kind == WidgetKind.TEXT and w.name.lower() == "planet_display_mode_spinner_value" and clean_inline(w.text)), None)
    sp_nd = next((w for w in vis if w.kind == WidgetKind.SPINNER and "planet_display_mode_spinner" in w.name.lower()), None)
    prev_nd = next(
        (w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() in ("planet_display_mode_spinner_prev", "spinner_upbutton")),
        None,
    )
    next_nd = next(
        (w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() in ("planet_display_mode_spinner_next", "spinner_downbutton")),
        None,
    )
    if any(x is not None for x in (sp_nd, prev_nd, next_nd, sp_val_nd)):
        sp_lbl = clean_inline(sp_title_nd.text) if sp_title_nd is not None else tr("Modalità visualizzazione pianeti", "Planet display mode")
        sp_val = clean_inline(sp_val_nd.text) if sp_val_nd is not None else ""
        prev_pt = prev_nd.rect.client_center if (prev_nd is not None and prev_nd.rect is not None) else None
        next_pt = next_nd.rect.client_center if (next_nd is not None and next_nd.rect is not None) else None
        tgt_pt = next_pt or prev_pt or (sp_nd.rect.client_center if (sp_nd is not None and sp_nd.rect is not None) else None)
        items.append(
            VirtualItem(
                item_id="outliner_options:opt:planet_display_mode",
                label=sp_lbl,
                value=sp_val,
                kind=VirtualItemKind.SPIN_OPTION,
                enabled=bool((sp_nd.enabled if sp_nd is not None else True) and (prev_nd is not None or next_nd is not None)),
                checked=None,
                focused=bool(sp_nd.focused if sp_nd is not None else False),
                section=sec_extra,
                target_point=tgt_pt,
                prev_point=prev_pt,
                next_point=next_pt,
                prev_enabled=bool(prev_nd is not None and prev_nd.enabled and prev_pt is not None),
                next_enabled=bool(next_nd is not None and next_nd.enabled and next_pt is not None),
                raw_path=(sp_nd or prev_nd or next_nd or sp_val_nd).container_path,
            )
        )

    extra_checkboxes = (
        ("notification_checkbox", "notification_checkbox_text", tr("Notifiche messaggi", "Message notifications")),
        ("custom_tab_checkbox", "custom_tab_checkbox_text", tr("Scheda personalizzata Outliner", "Custom Outliner tab")),
    )
    for chk_name, txt_name, fb_lbl in extra_checkboxes:
        chk_nd = next((w for w in vis if w.kind == WidgetKind.CHECKBOX and w.name.lower() == chk_name), None)
        if chk_nd is None:
            continue
        txt_nd = next((w for w in vis if w.kind == WidgetKind.TEXT and w.name.lower() == txt_name and clean_inline(w.text)), None)
        lbl = clean_inline(txt_nd.text) if txt_nd is not None else fb_lbl
        items.append(
            VirtualItem(
                item_id=f"outliner_options:opt:{chk_name}",
                label=lbl,
                value="",
                kind=VirtualItemKind.CHECKBOX,
                enabled=bool(chk_nd.enabled),
                checked=chk_nd.checked,
                focused=bool(chk_nd.focused),
                section=sec_extra,
                target_point=chk_nd.rect.client_center if chk_nd.rect else None,
                raw_path=chk_nd.container_path,
                **clip_kwargs(chk_nd),
            )
        )

    close_btn = next(
        (w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() in ("close", "close_button") and w.rect and w.rect.client_center),
        None,
    )
    if close_btn is not None:
        items.append(
            VirtualItem(
                item_id="outliner_options:action:close",
                label=clean_inline(close_btn.text) or tr("Chiudi Opzioni Outliner", "Close Outliner Options"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=bool(close_btn.focused),
                section=sec_act,
                target_point=close_btn.rect.client_center,
                raw_path=close_btn.container_path,
            )
        )

    sections: list[str] = []
    for it in items:
        if it.section not in sections:
            sections.append(it.section)
    cat_count = len(rows)
    sub = tr(f"{cat_count} categorie", f"{cat_count} categories") if cat_count else ""
    return VirtualView(
        view_id="outliner_options",
        title=title,
        subtitle=sub,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def build_resettlement_economy_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build a structured bilingual (IT/EN) view for economy, resettlement, sector, savegame, and outliner options."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("savegame_view", tr("Gestione", "Management"), "", (), (), escape_closes=True)
    vid = win.name or win.source or "savegame_view"
    vis = [w for w in win.widgets if w.visible and not w.covered]
    if vid == "outliner_options" or win.source == "outliner_options":
        return _build_outliner_options_view(vis)

    meta = _ECON_META_EN if is_english() else _ECON_META
    default_meta = ("Management", "Information", "Controls") if is_english() else ("Gestione", "Informazioni", "Controlli")
    title, sec_info, sec_ctrl = meta.get(vid, meta.get(win.source, default_meta))
    items: list[VirtualItem] = []

    close_names = {"close", "close_button", "hide", "cancel", "cancel_button"}
    items.extend(
        build_structured_items(
            vis,
            prefix=vid,
            exclude_names=close_names,
            section_edit=tr("Campi di Testo", "Text Fields"),
            section_ctrl=sec_ctrl,
            section_rows=sec_ctrl,
            section_text=sec_info,
            assign_generic_close=False,
            max_items=240,
        )
    )

    close_btn = next(
        (w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() in close_names and w.rect and w.rect.client_center),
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
                hint=tr(f"Chiude {title} (Escape).", f"Closes {title} (Escape)."),
            )
        )

    enriched: list[VirtualItem] = []
    _destr_tokens = ("elimina", "delete", "distruggi", "destroy", "sciogli", "disband", "cancella")
    for it in items:
        upd: dict[str, object] = {}
        is_dd_hint = it.kind == VirtualItemKind.BUTTON and (
            ":dd:" in it.item_id or (":row:" in it.item_id and "dropdown" in (it.raw_path or "").lower())
        )
        is_dd = it.kind == VirtualItemKind.BUTTON and (is_dd_hint or bool(it.value))
        if is_dd and it.value and not it.announce_value:
            upd["announce_value"] = True
        low_l = it.label.lower()
        is_destr = any(k in low_l for k in _destr_tokens)
        if not it.hint and it.enabled and not it.clipped and not is_destr:
            if is_dd_hint:
                upd["hint"] = tr("Invio apre o seleziona un valore dall'elenco.", "Enter opens or selects a value from this list.")
            elif it.kind == VirtualItemKind.CHECKBOX:
                upd["hint"] = tr("Invio o Spazio attiva o disattiva questa opzione.", "Enter or Space toggles this option.")
            elif it.kind == VirtualItemKind.EDITBOX:
                upd["hint"] = tr("Campo modificabile: Invio entra in modifica testo.", "Editable field: Enter starts text editing.")
            elif it.kind == VirtualItemKind.BUTTON and not it.item_id.endswith(":action:close"):
                if vid == "savegame_view" and any(k in low_l for k in ("salva", "save")):
                    upd["hint"] = tr("Salva la partita corrente (Ctrl Invio).", "Saves the current game (Ctrl Enter).")
                elif any(k in low_l for k in ("salva", "save", "conferma", "confirm", "applica", "apply", "trasferisci", "transfer")):
                    upd["hint"] = tr("Invio applica questa azione.", "Enter applies this action.")
                else:
                    upd["hint"] = tr("Invio attiva questo controllo.", "Enter activates this control.")
        enriched.append(replace(it, **upd) if upd else it)

    sections: list[str] = []
    for it in enriched:
        if it.section not in sections:
            sections.append(it.section)
    sub = next((it.label for it in enriched if it.kind == VirtualItemKind.TEXT and it.label), "")[:80]
    return VirtualView(
        view_id=vid,
        title=title,
        subtitle=sub,
        sections=tuple(sections),
        items=tuple(enriched),
        escape_closes=True,
    )
