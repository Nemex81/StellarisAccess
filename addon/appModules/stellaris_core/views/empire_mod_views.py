"""AST-pure semantic NVDA views (Fascia A) for economy, sectors, species/government mods, policies, and envoys."""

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


def _build_spec_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None,
    *,
    view_id: str,
    title: str,
    stat_specs: tuple[tuple[str, str, tuple[str, ...]], ...],
    primary_btns: tuple[tuple[str, str, tuple[str, ...], str], ...],
    close_names: tuple[str, ...],
    close_label: str,
    sec_stats: str,
    sec_body: str,
    sec_act: str,
    exclude_extra: frozenset[str] = frozenset(),
    prefix: str = "",
    force_close_label: bool = False,
    edit_labels: dict[str, str] | None = None,
) -> VirtualView:
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView(view_id, title, "", (), (), escape_closes=True)
    vis = [w for w in win.widgets if w.visible and not w.covered]
    pfx = prefix or view_id
    items: list[VirtualItem] = []
    handled: set[str] = set(exclude_extra) | {n.lower() for n in close_names}

    for iid, lbl, names in stat_specs:
        handled.update(n.lower() for n in names)
        val = _txt(vis, names)
        if val:
            items.append(VirtualItem(f"{pfx}:stat:{iid}", lbl, val, VirtualItemKind.TEXT, True, None, False, sec_stats, None))

    for iid, fb_lbl, names, hint in primary_btns:
        handled.update(n.lower() for n in names)
        b = _btn(vis, names)
        if b is not None:
            raw_btn_lbl = clean_inline(b.text)
            eff_lbl = fb_lbl if (not raw_btn_lbl or (fb_lbl and len(raw_btn_lbl) > 48)) else raw_btn_lbl
            items.append(
                VirtualItem(
                    item_id=f"{pfx}:action:{iid}",
                    label=eff_lbl,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(b.enabled),
                    checked=None,
                    focused=bool(b.focused),
                    section=sec_act,
                    target_point=b.rect.client_center if b.rect else None,
                    raw_path=b.container_path,
                    hint=hint if (b.enabled and not b.clipped) else "",
                    **clip_kwargs(b),
                )
            )

    items.extend(
        build_structured_items(
            vis,
            prefix=pfx,
            exclude_names=handled,
            section_edit=sec_stats,
            section_ctrl=sec_body,
            section_rows=sec_body,
            section_text=sec_stats,
            max_items=220,
        )
    )
    close_btn = _btn(vis, close_names)
    if close_btn is not None:
        items.append(
            VirtualItem(
                item_id=f"{pfx}:action:close",
                label=close_label if force_close_label else (clean_inline(close_btn.text) or close_label),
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
    if edit_labels:
        updated_items: list[VirtualItem] = []
        for it in items:
            if it.kind == VirtualItemKind.EDITBOX:
                raw_name = it.raw_path.rsplit("/", 1)[-1].lower() if it.raw_path else ""
                override = next((v for k, v in edit_labels.items() if k.lower() in raw_name or k.lower() in it.item_id.lower()), "")
                if override:
                    it = VirtualItem(
                        item_id=it.item_id, label=override, value=it.value, kind=it.kind,
                        enabled=it.enabled, checked=it.checked, focused=it.focused, section=it.section,
                        target_point=it.target_point, raw_path=it.raw_path, hint=it.hint,
                        clipped=it.clipped, shortcut=it.shortcut, announce_value=it.announce_value,
                    )
            updated_items.append(it)
        items = updated_items
    items = enrich_generic_items_hints(items)
    dd_sec_lbl = tr("Opzioni Menu a Tendina", "Dropdown Options")
    fk = f"{view_id}:dropdown" if any(i.section == dd_sec_lbl for i in items) else ""
    sub = ", ".join(i.value for i in items if i.item_id.startswith(f"{pfx}:stat:") and i.value)[:100]
    return VirtualView(
        view_id=view_id,
        title=title,
        subtitle=sub,
        sections=_dedup_sections(items),
        items=tuple(items),
        escape_closes=True,
        focus_key=fk,
    )


def format_semantic_summary(view: VirtualView, max_stats: int = 4) -> str:
    """Generic concise semantic summary for Ctrl+R on Fascia A structured views."""
    title_low = (view.title or "").strip().lower()
    stats: list[str] = []
    for i in view.items:
        if ":stat:" not in i.item_id or not i.value:
            continue
        val = i.value.strip().rstrip(".;:")
        lbl = (i.label or "").strip().rstrip(".;:")
        if not val or val.lower() == title_low:
            continue
        if lbl and val.lower().startswith(lbl.lower()):
            stats.append(val)
        elif lbl and lbl.lower() != title_low:
            stats.append(f"{lbl}: {val}")
        else:
            stats.append(val)
        if len(stats) >= max_stats:
            break
    btns = sum(1 for i in view.items if i.kind == VirtualItemKind.BUTTON and not i.item_id.endswith(":close"))
    parts = [f"{view.title.strip().rstrip('.')}."]
    if stats:
        parts.append(". ".join(stats) + ".")
    elif view.subtitle:
        sub_clean = view.subtitle.strip().rstrip(".;:")
        if sub_clean and sub_clean.lower() != title_low:
            parts.append(f"{sub_clean}.")
    if btns:
        ctrl_txt = tr("1 comando disponibile", "1 control available") if btns == 1 else tr(f"{btns} comandi disponibili", f"{btns} controls available")
        parts.append(f"{ctrl_txt}.")
    return " ".join(parts)


def build_manual_resettlement_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="manual_resettlement_view",
        title=tr("Reinsediamento Manuale", "Manual Resettlement"),
        stat_specs=(
            ("details", tr("Dettagli", "Details"), ("details", "header")),
            ("current", tr("Costo attuale", "Current cost"), ("current",)),
        ),
        primary_btns=(
            ("resettle", tr("Reinsedia popolazione", "Resettle population"), ("resettle",), tr("Invio conferma lo spostamento selezionato.", "Enter confirms the selected transfer.")),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Reinsediamento", "Close Resettlement"),
        sec_stats=tr("Riepilogo e Costi", "Summary and Costs"),
        sec_body=tr("Pianeti e Popolazione", "Planets and Population"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"pop_background"}),
        prefix="resettlement",
    )


def build_sector_edit_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="sector_edit_view",
        title=tr("Gestione Settore", "Sector Management"),
        stat_specs=(("title", tr("Settore", "Sector"), ("title",)),),
        primary_btns=(),
        close_names=("close_button", "close"),
        close_label=tr("Chiudi Gestione Settore", "Close Sector Management"),
        sec_stats=tr("Dettagli Settore", "Sector Details"),
        sec_body=tr("Sistemi e Opzioni", "Systems and Options"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"auto_expand_title"}),
        prefix="sector_edit",
    )


def build_sector_transfer_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="sector_resources_transfer_view",
        title=tr("Trasferimento Risorse Settore", "Sector Resource Transfer"),
        stat_specs=(
            ("sector", tr("Settore", "Sector"), ("sector_name",)),
            ("stored", tr("Scorta settore", "Sector stockpile"), ("stored", "current_amount")),
            ("amount", tr("Quantità trasferimento", "Transfer amount"), ("transfer_amount", "amount")),
        ),
        primary_btns=(
            ("decrease", tr("Diminuisci quantità", "Decrease amount"), ("decrease",), ""),
            ("increase", tr("Aumenta quantità", "Increase amount"), ("increase",), ""),
            ("transfer", tr("Trasferisci risorse", "Transfer resources"), ("transfer",), tr("Invio esegue il trasferimento.", "Enter executes the transfer.")),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Trasferimento", "Close Transfer"),
        sec_stats=tr("Riepilogo Scorte", "Stockpile Summary"),
        sec_body=tr("Risorse", "Resources"),
        sec_act=tr("Azioni Trasferimento", "Transfer Actions"),
        exclude_extra=frozenset({"empire_label", "stockpile_label", "transfer_label"}),
        prefix="sector_transfer",
    )


def build_species_mod_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="species_mod_window",
        title=tr("Modifica Specie", "Modify Species"),
        stat_specs=(
            ("title", tr("Specie", "Species"), ("title",)),
            ("points", tr("Punti tratto", "Trait points"), ("points",)),
            ("picks", tr("Scelte disponibili", "Trait picks"), ("picks",)),
            ("cost", tr("Costo progetto", "Project cost"), ("cost",)),
        ),
        primary_btns=(
            ("create", tr("Crea nuovo modello", "Create new template"), ("create_new_template",), ""),
            ("update", tr("Aggiorna modello", "Update template"), ("update_template",), ""),
            ("apply", tr("Applica modello", "Apply template"), ("apply_new_template",), ""),
            ("delete", tr("Elimina modello", "Delete template"), ("delete_template",), ""),
            ("randomize", tr("Nome casuale", "Randomize name"), ("randomize",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Modifica Specie", "Close Modify Species"),
        sec_stats=tr("Punti, Costi e Nome", "Points, Costs, and Name"),
        sec_body=tr("Tratti Specie", "Species Traits"),
        sec_act=tr("Azioni Modello", "Template Actions"),
        exclude_extra=frozenset({"positive_traits_header", "negative_traits_header", "planet_traits_header"}),
        prefix="species_mod",
    )


def build_species_mod_apply_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="species_mod_apply_window",
        title=tr("Applica Modifica Specie", "Apply Species Modification"),
        stat_specs=(
            ("title", tr("Modello", "Template"), ("title", "template_label")),
            ("pops", tr("Popolazione coinvolta", "Affected pops"), ("affected_pops",)),
            ("cost", tr("Costo progetto", "Project cost"), ("cost",)),
        ),
        primary_btns=(
            ("apply", tr("Applica modifica", "Apply modification"), ("apply_template",), tr("Invio avvia il progetto speciale.", "Enter starts the special project.")),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi", "Close"),
        sec_stats=tr("Riepilogo Progetto", "Project Summary"),
        sec_body=tr("Pianeti Bersaglio", "Target Planets"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"background"}),
        prefix="species_apply",
    )


def build_government_mod_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="government_mod_window",
        title=tr("Riforma Governo", "Reform Government"),
        stat_specs=(
            ("title", tr("Governo", "Government"), ("title",)),
            ("points", tr("Punti civiche rimanenti", "Civic points left"), ("points_left",)),
            ("cost", tr("Costo Unità", "Unity cost"), ("unity_cost",)),
            ("desc", tr("Dettagli riforma", "Reform details"), ("reform_desc",)),
        ),
        primary_btns=(
            ("ok", tr("Conferma riforma", "Confirm reform"), ("ok",), tr("Invio o Ctrl Invio applica la riforma.", "Enter or Ctrl Enter applies the reform.")),
        ),
        close_names=("cancel", "close", "close_button"),
        close_label=tr("Annulla Riforma", "Cancel Reform"),
        sec_stats=tr("Riepilogo e Costi", "Summary and Costs"),
        sec_body=tr("Autorità e Civiche", "Authority and Civics"),
        sec_act=tr("Conferma", "Confirm"),
        exclude_extra=frozenset({"background", "icon", "authority_label", "civics_label"}),
        prefix="gov_mod",
    )


def build_category_policies_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="category_policies_view",
        title=tr("Politiche", "Policies"),
        stat_specs=(
            ("header", tr("Categoria", "Category"), ("header",)),
            ("policy", tr("Politica", "Policy"), ("policy_name",)),
            ("selected", tr("Opzione attiva", "Active option"), ("selected_option_name",)),
        ),
        primary_btns=(),
        close_names=("close_button", "close"),
        close_label=tr("Chiudi Politiche", "Close Policies"),
        sec_stats=tr("Politica Selezionata", "Selected Policy"),
        sec_body=tr("Opzioni Disponibili", "Available Options"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"background"}),
        prefix="cat_policies",
    )


def build_envoy_selection_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="envoy_selection_view",
        title=tr("Selezione Inviati", "Envoy Selection"),
        stat_specs=(
            ("title", tr("Incarico", "Assignment"), ("ui_title", "title")),
            ("current", tr("Incarico attuale", "Current assignment"), ("current_assignment", "current_available_assignment")),
            ("cooldown", tr("Tempo di ricarica", "Cooldown"), ("cooldown_timer",)),
            ("desc", tr("Dettagli", "Details"), ("desc",)),
        ),
        primary_btns=(
            ("accept", tr("Assegna inviato", "Assign envoy"), ("accept",), ""),
        ),
        close_names=("cancel", "close", "close_button"),
        close_label=tr("Annulla", "Cancel"),
        sec_stats=tr("Riepilogo Incarico", "Assignment Summary"),
        sec_body=tr("Inviati Disponibili", "Available Envoys"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"flag"}),
        prefix="envoy_sel",
    )


__all__ = [
    "build_category_policies_view",
    "build_envoy_selection_view",
    "build_government_mod_view",
    "build_manual_resettlement_view",
    "build_sector_edit_view",
    "build_sector_transfer_view",
    "build_species_mod_apply_view",
    "build_species_mod_view",
    "format_semantic_summary",
]
