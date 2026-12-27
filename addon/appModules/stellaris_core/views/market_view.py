"""Virtualized NVDA-first view builders for market_view and monthly_trade_view."""

from __future__ import annotations

import re

from ..models import ProbeSnapshot, RawWidgetNode, WidgetKind, WindowSnapshot
from .generic_view_builder import build_structured_items, clip_kwargs
from .models import VirtualItem, VirtualItemKind, VirtualView

_WS_RE = re.compile(r"\s+")
_GRID_ROW_RE = re.compile(r"/(resources_grid|buy_resources_grid|sell_resources_grid|monthly_trades_grid|monthly_trade_resources_grid)/row_(\d+)/", re.IGNORECASE)
_ICON_KEY_RE = re.compile(r"\b([a-z_]+)\|\d+\b", re.IGNORECASE)

_RESOURCE_NAMES_IT: dict[str, str] = {
    "energy": "Crediti Energetici",
    "minerals": "Minerali",
    "food": "Cibo",
    "consumer_goods": "Beni di Consumo",
    "alloys": "Leghe",
    "trade": "Commercio",
    "influence": "Influenza",
    "unity": "Unità",
    "volatile_motes": "Particelle volatili",
    "exotic_gases": "Gas Esotici",
    "rare_crystals": "Cristalli Rari",
    "sr_living_metal": "Metallo Vivente",
    "sr_zro": "Zro",
    "sr_dark_matter": "Materia Oscura",
    "nanites": "Naniti",
    "minor_artifacts": "Manufatti minori",
    "astral_threads": "Fili astrali",
    "biomass": "Biomassa",
}

_DEFAULT_TRADABLE_ORDER: tuple[str, ...] = (
    "energy",
    "minerals",
    "food",
    "consumer_goods",
    "alloys",
)


def _clean(value: str) -> str:
    txt = (value or "").replace("\xa0", " ").strip()
    for key, label in _RESOURCE_NAMES_IT.items():
        txt = re.sub(rf"\b{re.escape(key)}\|\d+\s*", f"{label} ", txt, flags=re.IGNORECASE)
        txt = re.sub(rf"\b{re.escape(key)}\s+(?=[0-9+\-])", f"{label} ", txt, flags=re.IGNORECASE)
    return _WS_RE.sub(" ", txt).strip()


def _extract_resource_key(raw_text: str) -> str:
    m = _ICON_KEY_RE.search(raw_text or "")
    if m:
        return m.group(1).lower()
    return ""


def _resource_label(key: str, fallback_idx: int) -> str:
    return _RESOURCE_NAMES_IT.get(key.lower(), f"Risorsa {fallback_idx + 1}")


def _find_text(vis: list[RawWidgetNode], name_low: str, token: str = "") -> str:
    tok = token.lower()
    for w in vis:
        if w.kind == WidgetKind.TEXT and w.name.lower() == name_low:
            if tok and tok not in w.container_path.lower():
                continue
            txt = _clean(w.text)
            if txt:
                return txt
    return ""


def _find_btn(vis: list[RawWidgetNode], name_low: str, token: str = "") -> RawWidgetNode | None:
    tok = token.lower()
    for w in vis:
        if w.kind == WidgetKind.BUTTON and w.name.lower() == name_low:
            if tok and tok not in w.container_path.lower():
                continue
            return w
    return None


def _group_grid_rows(vis: list[RawWidgetNode], grid_name: str) -> dict[int, list[RawWidgetNode]]:
    rows: dict[int, list[RawWidgetNode]] = {}
    target = grid_name.lower()
    for w in vis:
        m = _GRID_ROW_RE.search(w.container_path)
        if m and m.group(1).lower() == target:
            rows.setdefault(int(m.group(2)), []).append(w)
    return rows


def _extract_market_resource_keys(snapshot: ProbeSnapshot) -> list[str]:
    mkt_win = next(
        (w for w in snapshot.windows if w.name == "market_view" or w.source == "market_view"),
        None,
    )
    if mkt_win is None:
        return list(_DEFAULT_TRADABLE_ORDER)
    rows = _group_grid_rows([w for w in mkt_win.widgets if w.visible], "resources_grid")
    keys: list[str] = []
    for ridx in sorted(rows):
        raw_amt = next((w.text for w in rows[ridx] if w.kind == WidgetKind.TEXT and w.name.lower() == "resource_amount"), "")
        key = _extract_resource_key(raw_amt)
        keys.append(key or (_DEFAULT_TRADABLE_ORDER[ridx] if ridx < len(_DEFAULT_TRADABLE_ORDER) else f"res_{ridx}"))
    return keys if keys else list(_DEFAULT_TRADABLE_ORDER)


def build_market_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build linear NVDA view for Stellaris Internal/Galactic Market (market_view.gui)."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("market_view", "Mercato Interno", "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    title = _find_text(vis, "windows_title") or "Mercato"
    state_txt = _find_text(vis, "market_state") or "Mercato Interno"
    fee_val = _find_text(vis, "trade_fee_value")
    stock_val = _find_text(vis, "trade_stockpile_value")
    items: list[VirtualItem] = []

    # 1. Stato Mercato
    status_parts = [state_txt]
    if fee_val:
        status_parts.append(f"imposta {fee_val}")
    if stock_val:
        status_parts.append(f"scorta {stock_val}")
    items.append(
        VirtualItem(
            item_id="market:status",
            label="Stato mercato",
            value=", ".join(status_parts),
            kind=VirtualItemKind.TEXT,
            enabled=True,
            checked=None,
            focused=False,
            section="Stato Mercato",
            target_point=None,
        )
    )

    # 2. Risorse negoziabili
    res_rows = _group_grid_rows(vis, "resources_grid")
    selected_label = ""
    for ridx in sorted(res_rows):
        nodes = res_rows[ridx]
        amt_node = next((w for w in nodes if w.kind == WidgetKind.TEXT and w.name.lower() == "resource_amount"), None)
        tile_node = next((w for w in nodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "tile"), None)
        key = _extract_resource_key(amt_node.text if amt_node else "")
        res_name = _resource_label(key, ridx)
        raw_clean = _clean(amt_node.text) if amt_node else ""
        stock = raw_clean.replace(res_name, "").strip() if raw_clean else ""
        is_sel = bool(tile_node and tile_node.checked)
        if is_sel:
            selected_label = res_name
        pt = (
            tile_node.rect.client_center
            if (tile_node is not None and tile_node.rect is not None and tile_node.rect.client_center is not None)
            else (amt_node.rect.client_center if (amt_node is not None and amt_node.rect is not None) else None)
        )
        items.append(
            VirtualItem(
                item_id=f"market:res:{key or ridx}",
                label=f"{res_name}, selezionata" if is_sel else res_name,
                value=stock,
                kind=VirtualItemKind.BUTTON,
                enabled=bool(pt is not None and (tile_node.enabled if tile_node is not None else True)),
                checked=is_sel,
                focused=is_sel,
                section="Risorse",
                target_point=pt,
                raw_path=(tile_node or amt_node).container_path if (tile_node or amt_node) else "",
            )
        )

    # 3. Acquista
    buy_unit = _find_text(vis, "unit_price_buy")
    if buy_unit:
        items.append(
            VirtualItem(
                item_id="market:buy:unit_price",
                label="Prezzo unitario acquisto",
                value=buy_unit,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Acquista",
                target_point=None,
            )
        )
    for ridx, nodes in sorted(_group_grid_rows(vis, "buy_resources_grid").items()):
        amt_node = next((w for w in nodes if w.kind == WidgetKind.TEXT and w.name.lower() == "resource_amount"), None)
        price_node = next((w for w in nodes if w.kind == WidgetKind.TEXT and w.name.lower() == "price"), None)
        tile_node = next((w for w in nodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "tile"), None)
        amt_txt = _clean(amt_node.text) if amt_node else ""
        price_txt = _clean(price_node.text) if price_node else ""
        if not amt_txt:
            continue
        pt = (
            tile_node.rect.client_center
            if (tile_node is not None and tile_node.rect is not None and tile_node.rect.client_center is not None)
            else (amt_node.rect.client_center if (amt_node is not None and amt_node.rect is not None) else None)
        )
        items.append(
            VirtualItem(
                item_id=f"market:buy:{ridx}",
                label=f"Acquista {amt_txt}, costo {price_txt}" if price_txt else f"Acquista {amt_txt}",
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(pt is not None and (tile_node.enabled if tile_node is not None else True)),
                checked=None,
                focused=False,
                section="Acquista",
                target_point=pt,
                raw_path=(tile_node or amt_node).container_path if (tile_node or amt_node) else "",
            )
        )
    total_bought = _find_text(vis, "total_bought_text")
    if total_bought:
        items.append(
            VirtualItem(
                item_id="market:buy:total",
                label="Totale acquistato",
                value=total_bought,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Acquista",
                target_point=None,
            )
        )

    # 4. Vendi
    sell_unit = _find_text(vis, "unit_price_sell")
    if sell_unit:
        items.append(
            VirtualItem(
                item_id="market:sell:unit_price",
                label="Prezzo unitario vendita",
                value=sell_unit,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Vendi",
                target_point=None,
            )
        )
    for ridx, nodes in sorted(_group_grid_rows(vis, "sell_resources_grid").items()):
        amt_node = next((w for w in nodes if w.kind == WidgetKind.TEXT and w.name.lower() == "resource_amount"), None)
        price_node = next((w for w in nodes if w.kind == WidgetKind.TEXT and w.name.lower() == "price"), None)
        tile_node = next((w for w in nodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "tile"), None)
        amt_txt = _clean(amt_node.text) if amt_node else ""
        price_txt = _clean(price_node.text) if price_node else ""
        if not amt_txt:
            continue
        pt = (
            tile_node.rect.client_center
            if (tile_node is not None and tile_node.rect is not None and tile_node.rect.client_center is not None)
            else (amt_node.rect.client_center if (amt_node is not None and amt_node.rect is not None) else None)
        )
        items.append(
            VirtualItem(
                item_id=f"market:sell:{ridx}",
                label=f"Vendi {amt_txt}, ricavo {price_txt}" if price_txt else f"Vendi {amt_txt}",
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(pt is not None and (tile_node.enabled if tile_node is not None else True)),
                checked=None,
                focused=False,
                section="Vendi",
                target_point=pt,
                raw_path=(tile_node or amt_node).container_path if (tile_node or amt_node) else "",
            )
        )
    total_sold = _find_text(vis, "total_sold_text")
    if total_sold:
        items.append(
            VirtualItem(
                item_id="market:sell:total",
                label="Totale venduto",
                value=total_sold,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section="Vendi",
                target_point=None,
            )
        )

    # 5. Scambi Mensili Automatici
    new_trade_btn = _find_btn(vis, "new_trade_button", "/automatic_trades_box/")
    if new_trade_btn is not None:
        items.append(
            VirtualItem(
                item_id="market:monthly:new",
                label=_clean(new_trade_btn.text) or "Aggiungi un nuovo scambio mensile",
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(new_trade_btn.enabled and new_trade_btn.rect and new_trade_btn.rect.client_center),
                checked=None,
                focused=bool(new_trade_btn.focused),
                section="Scambi Mensili Automatici",
                target_point=new_trade_btn.rect.client_center if new_trade_btn.rect is not None else None,
                raw_path=new_trade_btn.container_path,
            )
        )
    mt_rows = _group_grid_rows(vis, "monthly_trades_grid")
    for ridx in sorted(mt_rows):
        nodes = mt_rows[ridx]
        t_type = _find_text(nodes, "trade_type")
        t_amt = _find_text(nodes, "amount")
        t_price = _find_text(nodes, "price_value")
        entry_btn = next((w for w in nodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "trade_entry"), None)
        parts = [p for p in (t_type, t_amt, f"limite {t_price}" if t_price and t_price != "-" else "") if p]
        lbl = ", ".join(parts) if parts else f"Scambio mensile {ridx + 1}"
        items.append(
            VirtualItem(
                item_id=f"market:monthly:row:{ridx}",
                label=lbl,
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(entry_btn and entry_btn.enabled and entry_btn.rect and entry_btn.rect.client_center),
                checked=None,
                focused=bool(entry_btn.focused if entry_btn else False),
                section="Scambi Mensili Automatici",
                target_point=entry_btn.rect.client_center if (entry_btn and entry_btn.rect) else None,
                raw_path=entry_btn.container_path if entry_btn else "",
            )
        )

    # 5b. Mercato degli Schiavi (se la scheda è attiva o ci sono widget slave_market visibili)
    slave_nodes = [
        w
        for w in vis
        if any(tok in w.container_path.lower() for tok in ("slave_market", "slaves_list", "slave_entry", "planets_list"))
    ]
    if slave_nodes:
        items.extend(
            build_structured_items(
                slave_nodes,
                prefix="market:slave",
                section_edit="Mercato degli Schiavi",
                section_ctrl="Mercato degli Schiavi",
                section_rows="Mercato degli Schiavi",
                section_text="Mercato degli Schiavi",
                assign_generic_close=False,
                max_items=120,
            )
        )

    # 6. Azioni Mercato
    for tab_key, names, fallback in (
        ("market", ("tab_market", "tab_market_active"), "Mercato"),
        ("slave_market", ("tab_slave_market", "tab_slave_market_active"), "Mercato degli Schiavi"),
    ):
        btn = next((w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() in names), None)
        if btn is not None:
            is_active = btn.name.lower().endswith("_active")
            items.append(
                VirtualItem(
                    item_id=f"market:tab:{tab_key}",
                    label=f"{_clean(btn.text) or fallback}, attiva" if is_active else (_clean(btn.text) or fallback),
                    value="",
                    kind=VirtualItemKind.TAB,
                    enabled=bool(btn.enabled),
                    checked=is_active,
                    focused=is_active,
                    section="Azioni Mercato",
                    target_point=btn.rect.client_center if btn.rect is not None else None,
                    raw_path=btn.container_path,
                )
            )
    close_btn = _find_btn(vis, "close", "market_view/close")
    if close_btn is not None:
        items.append(
            VirtualItem(
                item_id="market:close",
                label="Chiudi Mercato",
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=bool(close_btn.focused),
                section="Azioni Mercato",
                target_point=close_btn.rect.client_center if close_btn.rect is not None else None,
                raw_path=close_btn.container_path,
            )
        )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    sub = f"{state_txt}, {selected_label}" if selected_label else state_txt
    return VirtualView(
        view_id="market_view",
        title=title if title else "Mercato Interno",
        subtitle=sub,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def build_monthly_trade_view(
    snapshot: ProbeSnapshot,
    window: WindowSnapshot | None = None,
) -> VirtualView:
    """Build linear NVDA view for adding or editing an automatic monthly trade."""
    win = window if window is not None else snapshot.active_window()
    if win is None:
        return VirtualView("monthly_trade_view", "Scambio Mensile Automatico", "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    header = _find_text(vis, "monthly_trade_header") or "Scambio Mensile Automatico"
    res_keys = _extract_market_resource_keys(snapshot)
    items: list[VirtualItem] = []

    # 1. Tipo Scambio
    for item_id, name, label in (
        ("monthly_trade:buy", "buy", "Acquista mensilmente"),
        ("monthly_trade:sell", "sell", "Vendi mensilmente"),
    ):
        btn = _find_btn(vis, name)
        if btn is not None:
            items.append(
                VirtualItem(
                    item_id=item_id,
                    label=_clean(btn.text) or label,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(btn.enabled),
                    checked=None,
                    focused=bool(btn.focused),
                    section="Tipo Scambio",
                    target_point=btn.rect.client_center if btn.rect is not None else None,
                    raw_path=btn.container_path,
                )
            )

    # 2. Risorsa
    res_rows = _group_grid_rows(vis, "monthly_trade_resources_grid")
    selected_res = ""
    for ridx in sorted(res_rows):
        nodes = res_rows[ridx]
        tile = next((w for w in nodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "tile"), None)
        if tile is None:
            continue
        rkey = res_keys[ridx] if ridx < len(res_keys) else f"res_{ridx}"
        rname = _resource_label(rkey, ridx)
        is_sel = bool(tile.checked)
        if is_sel:
            selected_res = rname
        items.append(
            VirtualItem(
                item_id=f"monthly_trade:res:{rkey}",
                label=f"{rname}, selezionata" if is_sel else rname,
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(tile.enabled and tile.rect and tile.rect.client_center),
                checked=is_sel,
                focused=is_sel,
                section="Risorsa",
                target_point=tile.rect.client_center if tile.rect is not None else None,
                raw_path=tile.container_path,
            )
        )

    # 3. Quantità e Prezzo (native SPIN_OPTION adjustable with Left/Right & Shift+Left/Right)
    amt_val = _find_text(vis, "amount", "/editable_amount/") or "-"
    amt_dec = _find_btn(vis, "decrease_amount", "/editable_amount/")
    amt_inc = _find_btn(vis, "increase_amount", "/editable_amount/")
    items.append(
        VirtualItem(
            item_id="monthly_trade:amount",
            label="Quantità mensile",
            value=amt_val,
            kind=VirtualItemKind.SPIN_OPTION,
            enabled=bool((amt_dec and amt_dec.enabled) or (amt_inc and amt_inc.enabled)),
            checked=None,
            focused=False,
            section="Quantità e Prezzo",
            target_point=None,
            prev_point=amt_dec.rect.client_center if (amt_dec and amt_dec.rect) else None,
            next_point=amt_inc.rect.client_center if (amt_inc and amt_inc.rect) else None,
            prev_enabled=bool(amt_dec and amt_dec.enabled and amt_dec.rect and amt_dec.rect.client_center),
            next_enabled=bool(amt_inc and amt_inc.enabled and amt_inc.rect and amt_inc.rect.client_center),
        )
    )
    price_val = _find_text(vis, "price", "/editable_price/") or "-"
    price_dec = _find_btn(vis, "decrease_price", "/editable_price/")
    price_inc = _find_btn(vis, "increase_price", "/editable_price/")
    items.append(
        VirtualItem(
            item_id="monthly_trade:price",
            label="Prezzo limite unitario",
            value="nessun limite" if price_val == "-" else price_val,
            kind=VirtualItemKind.SPIN_OPTION,
            enabled=bool((price_dec and price_dec.enabled) or (price_inc and price_inc.enabled)),
            checked=None,
            focused=False,
            section="Quantità e Prezzo",
            target_point=None,
            prev_point=price_dec.rect.client_center if (price_dec and price_dec.rect) else None,
            next_point=price_inc.rect.client_center if (price_inc and price_inc.rect) else None,
            prev_enabled=bool(price_dec and price_dec.enabled and price_dec.rect and price_dec.rect.client_center),
            next_enabled=bool(price_inc and price_inc.enabled and price_inc.rect and price_inc.rect.client_center),
        )
    )
    total_val = _find_text(vis, "amount", "/total_price_amount/") or "-"
    items.append(
        VirtualItem(
            item_id="monthly_trade:total",
            label="Totale stimato",
            value=total_val,
            kind=VirtualItemKind.TEXT,
            enabled=True,
            checked=None,
            focused=False,
            section="Quantità e Prezzo",
            target_point=None,
        )
    )

    # 4. Azioni
    add_btn = _find_btn(vis, "add")
    if add_btn is not None:
        items.append(
            VirtualItem(
                item_id="monthly_trade:add",
                label=_clean(add_btn.text) or "Conferma scambio mensile",
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(add_btn.enabled),
                checked=None,
                focused=bool(add_btn.focused),
                section="Azioni",
                target_point=add_btn.rect.client_center if add_btn.rect is not None else None,
                raw_path=add_btn.container_path,
            )
        )
    cancel_btn = _find_btn(vis, "cancel")
    if cancel_btn is not None:
        items.append(
            VirtualItem(
                item_id="monthly_trade:cancel",
                label=_clean(cancel_btn.text) or "Annulla o Rimuovi",
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(cancel_btn.enabled),
                checked=None,
                focused=bool(cancel_btn.focused),
                section="Azioni",
                target_point=cancel_btn.rect.client_center if cancel_btn.rect is not None else None,
                raw_path=cancel_btn.container_path,
            )
        )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    sub = selected_res if selected_res else "seleziona tipo e risorsa"
    return VirtualView(
        view_id="monthly_trade_view",
        title=header,
        subtitle=sub,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def format_market_summary(view: VirtualView) -> str:
    """Format concise Italian readout of Market state, prices, and monthly trades (Numpad /)."""
    parts: list[str] = []
    status = next((i.value for i in view.items if i.item_id == "market:status" and i.value), "")
    if status:
        parts.append(f"{view.title}: {status}.")
    buy_u = next((i.value for i in view.items if i.item_id == "market:buy:unit_price" and i.value), "")
    sell_u = next((i.value for i in view.items if i.item_id == "market:sell:unit_price" and i.value), "")
    if buy_u or sell_u:
        p = []
        if buy_u:
            p.append(f"acquisto {buy_u}")
        if sell_u:
            p.append(f"vendita {sell_u}")
        parts.append("Prezzi unitari: " + ", ".join(p) + ".")
    n_monthly = sum(1 for i in view.items if i.item_id.startswith("market:monthly:row:"))
    parts.append(f"Scambi mensili attivi: {n_monthly}.")
    return " ".join(parts) if parts else "Stato mercato non disponibile."


def format_monthly_trade_summary(view: VirtualView) -> str:
    """Format concise Italian readout of the active monthly trade dialog (Numpad /)."""
    amt = next((i.value for i in view.items if i.item_id == "monthly_trade:amount"), "-")
    price = next((i.value for i in view.items if i.item_id == "monthly_trade:price"), "-")
    return f"{view.title}: risorsa {view.subtitle}, quantità {amt}, prezzo limite {price}."
