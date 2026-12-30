"""Virtualized NVDA-first view builders for market_view and monthly_trade_view."""

from __future__ import annotations

import re

from ..i18n import is_english, tr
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

_RESOURCE_NAMES_EN: dict[str, str] = {
    "energy": "Energy Credits",
    "minerals": "Minerals",
    "food": "Food",
    "consumer_goods": "Consumer Goods",
    "alloys": "Alloys",
    "trade": "Trade",
    "influence": "Influence",
    "unity": "Unity",
    "volatile_motes": "Volatile Motes",
    "exotic_gases": "Exotic Gases",
    "rare_crystals": "Rare Crystals",
    "sr_living_metal": "Living Metal",
    "sr_zro": "Zro",
    "sr_dark_matter": "Dark Matter",
    "nanites": "Nanites",
    "minor_artifacts": "Minor Artifacts",
    "astral_threads": "Astral Threads",
    "biomass": "Biomass",
}

_DEFAULT_TRADABLE_ORDER: tuple[str, ...] = (
    "energy",
    "minerals",
    "food",
    "consumer_goods",
    "alloys",
)


def _resource_names() -> dict[str, str]:
    return _RESOURCE_NAMES_EN if is_english() else _RESOURCE_NAMES_IT


def _clean(value: str) -> str:
    txt = (value or "").replace("\xa0", " ").strip()
    for key, label in _resource_names().items():
        txt = re.sub(rf"\b{re.escape(key)}\|\d+\s*", f"{label} ", txt, flags=re.IGNORECASE)
        txt = re.sub(rf"\b{re.escape(key)}\s+(?=[0-9+\-])", f"{label} ", txt, flags=re.IGNORECASE)
    return _WS_RE.sub(" ", txt).strip()


_NAME_TO_KEY: tuple[tuple[str, str], ...] = tuple(
    sorted(
        {(label.lower(), key) for key, label in _RESOURCE_NAMES_IT.items()}
        | {(label.lower(), key) for key, label in _RESOURCE_NAMES_EN.items()},
        key=lambda pair: len(pair[0]),
        reverse=True,
    )
)


def _extract_resource_key(raw_text: str) -> str:
    txt = raw_text or ""
    m = _ICON_KEY_RE.search(txt)
    if m:
        return m.group(1).lower()
    low = txt.lower()
    for name_low, key in _NAME_TO_KEY:
        if name_low in low:
            return key
    return ""


_TOTAL_PREFIX_RE = re.compile(
    r"^(?:totale\s+acquistato|totale\s+venduto|total\s+bought|total\s+sold)\s*:?\s*",
    re.IGNORECASE,
)
_TOTAL_SPLIT_RE = re.compile(
    r"^(.*?)\s*-\s*(?:totale\s+acquistato|totale\s+venduto|total\s+bought|total\s+sold)\s*:?\s*(.+)$",
    re.IGNORECASE,
)


def _clean_total_value(value: str) -> str:
    txt = _clean(value)
    if not txt:
        return ""
    m = _TOTAL_SPLIT_RE.match(txt)
    if m:
        res_part, rest = m.group(1).strip(), m.group(2).strip()
        if res_part and res_part.lower() not in rest.lower():
            return f"{res_part} {rest}"
        return rest
    return _TOTAL_PREFIX_RE.sub("", txt).strip()


def _resource_label(key: str, fallback_idx: int) -> str:
    return _resource_names().get(key.lower(), tr(f"Risorsa {fallback_idx + 1}", f"Resource {fallback_idx + 1}"))


def _format_trade_amt(amt_txt: str, res_label: str) -> str:
    """Append selected resource name to buy/sell quantity unless already present."""
    amt = (amt_txt or "").strip()
    lbl = (res_label or "").strip()
    if lbl and lbl.lower() not in amt.lower():
        return f"{amt} {lbl}".strip()
    return amt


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
        return VirtualView("market_view", tr("Mercato Interno", "Internal Market"), "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    title = _find_text(vis, "windows_title") or tr("Mercato", "Market")
    state_txt = _find_text(vis, "market_state") or tr("Mercato Interno", "Internal Market")
    fee_val = _find_text(vis, "trade_fee_value")
    stock_val = _find_text(vis, "trade_stockpile_value")
    items: list[VirtualItem] = []

    sec_status = tr("Stato Mercato", "Market Status")
    sec_res = tr("Risorse", "Resources")
    sec_buy = tr("Acquista", "Buy")
    sec_sell = tr("Vendi", "Sell")
    sec_monthly = tr("Scambi Mensili Automatici", "Automatic Monthly Trades")
    sec_slave = tr("Mercato degli Schiavi", "Slave Market")
    sec_actions = tr("Azioni Mercato", "Market Actions")

    # 1. Market status
    status_parts = [state_txt]
    if fee_val:
        status_parts.append(tr(f"imposta {fee_val}", f"fee {fee_val}"))
    if stock_val:
        status_parts.append(tr(f"scorta {stock_val}", f"stockpile {stock_val}"))
    items.append(
        VirtualItem(
            item_id="market:status",
            label=tr("Stato mercato", "Market status"),
            value=", ".join(status_parts),
            kind=VirtualItemKind.TEXT,
            enabled=True,
            checked=None,
            focused=False,
            section=sec_status,
            target_point=None,
        )
    )

    # 2. Tradable resources
    res_rows = _group_grid_rows(vis, "resources_grid")
    selected_label = ""
    for ridx in sorted(res_rows):
        nodes = res_rows[ridx]
        amt_node = next((w for w in nodes if w.kind == WidgetKind.TEXT and w.name.lower() == "resource_amount"), None)
        tile_node = next((w for w in nodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "tile"), None)
        key = _extract_resource_key(amt_node.text if amt_node else "")
        if not key and ridx < len(_DEFAULT_TRADABLE_ORDER):
            key = _DEFAULT_TRADABLE_ORDER[ridx]
        res_name = _resource_label(key, ridx)
        raw_clean = _clean(amt_node.text) if amt_node else ""
        stock = raw_clean
        if stock:
            stock = re.sub(re.escape(res_name), "", stock, flags=re.IGNORECASE).strip()
            for alt_lbl, alt_key in _NAME_TO_KEY:
                if alt_key == key:
                    stock = re.sub(re.escape(alt_lbl), "", stock, flags=re.IGNORECASE).strip()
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
                label=tr(f"{res_name}, selezionata", f"{res_name}, selected") if is_sel else res_name,
                value=stock,
                kind=VirtualItemKind.BUTTON,
                enabled=bool(pt is not None and (tile_node.enabled if tile_node is not None else True)),
                checked=is_sel,
                focused=is_sel,
                section=sec_res,
                target_point=pt,
                raw_path=(tile_node or amt_node).container_path if (tile_node or amt_node) else "",
                announce_value=bool(stock),
                hint=tr("Invio seleziona questa risorsa per acquisto o vendita.", "Enter selects this resource for buying or selling."),
            )
        )

    if not selected_label:
        for field_name in ("total_bought_text", "total_sold_text", "selected_resource", "resource_name"):
            cand = _find_text(vis, field_name)
            sel_key = _extract_resource_key(cand) if cand else ""
            if sel_key:
                selected_label = _resource_label(sel_key, 0)
                break

    # 3. Buy
    buy_unit = _find_text(vis, "unit_price_buy")
    if buy_unit:
        items.append(
            VirtualItem(
                item_id="market:buy:unit_price",
                label=tr("Prezzo unitario acquisto", "Buy unit price"),
                value=buy_unit,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_buy,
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
        amt_disp = _format_trade_amt(amt_txt, selected_label)
        pt = (
            tile_node.rect.client_center
            if (tile_node is not None and tile_node.rect is not None and tile_node.rect.client_center is not None)
            else (amt_node.rect.client_center if (amt_node is not None and amt_node.rect is not None) else None)
        )
        items.append(
            VirtualItem(
                item_id=f"market:buy:{ridx}",
                label=tr(f"Acquista {amt_disp}, costo {price_txt}", f"Buy {amt_disp}, cost {price_txt}") if price_txt else tr(f"Acquista {amt_disp}", f"Buy {amt_disp}"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(pt is not None and (tile_node.enabled if tile_node is not None else True)),
                checked=None,
                focused=False,
                section=sec_buy,
                target_point=pt,
                raw_path=(tile_node or amt_node).container_path if (tile_node or amt_node) else "",
                hint=tr("Esegue immediatamente questo acquisto sul mercato.", "Immediately executes this market purchase."),
            )
        )
    total_bought = _clean_total_value(_find_text(vis, "total_bought_text"))
    if total_bought:
        items.append(
            VirtualItem(
                item_id="market:buy:total",
                label=tr("Totale acquistato", "Total bought"),
                value=total_bought,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_buy,
                target_point=None,
            )
        )

    # 4. Sell
    sell_unit = _find_text(vis, "unit_price_sell")
    if sell_unit:
        items.append(
            VirtualItem(
                item_id="market:sell:unit_price",
                label=tr("Prezzo unitario vendita", "Sell unit price"),
                value=sell_unit,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_sell,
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
        amt_disp = _format_trade_amt(amt_txt, selected_label)
        pt = (
            tile_node.rect.client_center
            if (tile_node is not None and tile_node.rect is not None and tile_node.rect.client_center is not None)
            else (amt_node.rect.client_center if (amt_node is not None and amt_node.rect is not None) else None)
        )
        items.append(
            VirtualItem(
                item_id=f"market:sell:{ridx}",
                label=tr(f"Vendi {amt_disp}, ricavo {price_txt}", f"Sell {amt_disp}, gain {price_txt}") if price_txt else tr(f"Vendi {amt_disp}", f"Sell {amt_disp}"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(pt is not None and (tile_node.enabled if tile_node is not None else True)),
                checked=None,
                focused=False,
                section=sec_sell,
                target_point=pt,
                raw_path=(tile_node or amt_node).container_path if (tile_node or amt_node) else "",
                hint=tr("Esegue immediatamente questa vendita sul mercato.", "Immediately executes this market sale."),
            )
        )
    total_sold = _clean_total_value(_find_text(vis, "total_sold_text"))
    if total_sold:
        items.append(
            VirtualItem(
                item_id="market:sell:total",
                label=tr("Totale venduto", "Total sold"),
                value=total_sold,
                kind=VirtualItemKind.TEXT,
                enabled=True,
                checked=None,
                focused=False,
                section=sec_sell,
                target_point=None,
            )
        )

    # 5. Automatic monthly trades
    new_trade_btn = _find_btn(vis, "new_trade_button", "/automatic_trades_box/")
    if new_trade_btn is not None:
        items.append(
            VirtualItem(
                item_id="market:monthly:new",
                label=_clean(new_trade_btn.text) or tr("Aggiungi un nuovo scambio mensile", "Add new monthly trade"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(new_trade_btn.enabled and new_trade_btn.rect and new_trade_btn.rect.client_center),
                checked=None,
                focused=bool(new_trade_btn.focused),
                section=sec_monthly,
                target_point=new_trade_btn.rect.client_center if new_trade_btn.rect is not None else None,
                raw_path=new_trade_btn.container_path,
                hint=tr("Apre il dialogo per configurare uno scambio mensile automatico.", "Opens the dialog to configure an automatic monthly trade."),
            )
        )
    mt_rows = _group_grid_rows(vis, "monthly_trades_grid")
    for ridx in sorted(mt_rows):
        nodes = mt_rows[ridx]
        t_type = _find_text(nodes, "trade_type")
        t_amt = _find_text(nodes, "amount")
        t_price = _find_text(nodes, "price_value")
        entry_btn = next((w for w in nodes if w.kind == WidgetKind.BUTTON and w.name.lower() == "trade_entry"), None)
        parts = [p for p in (t_type, t_amt, tr(f"limite {t_price}", f"limit {t_price}") if t_price and t_price != "-" else "") if p]
        lbl = ", ".join(parts) if parts else tr(f"Scambio mensile {ridx + 1}", f"Monthly trade {ridx + 1}")
        items.append(
            VirtualItem(
                item_id=f"market:monthly:row:{ridx}",
                label=lbl,
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(entry_btn and entry_btn.enabled and entry_btn.rect and entry_btn.rect.client_center),
                checked=None,
                focused=bool(entry_btn.focused if entry_btn else False),
                section=sec_monthly,
                target_point=entry_btn.rect.client_center if (entry_btn and entry_btn.rect) else None,
                raw_path=entry_btn.container_path if entry_btn else "",
                hint=tr("Invio modifica o rimuove questo scambio mensile.", "Enter edits or removes this monthly trade."),
            )
        )

    # 5b. Slave market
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
                section_edit=sec_slave,
                section_ctrl=sec_slave,
                section_rows=sec_slave,
                section_text=sec_slave,
                assign_generic_close=False,
                max_items=120,
            )
        )

    # 6. Market actions
    for tab_key, names, fallback in (
        ("market", ("tab_market", "tab_market_active"), tr("Mercato", "Market")),
        ("slave_market", ("tab_slave_market", "tab_slave_market_active"), sec_slave),
    ):
        btn = next((w for w in vis if w.kind == WidgetKind.BUTTON and w.name.lower() in names), None)
        if btn is not None:
            is_active = btn.name.lower().endswith("_active")
            base_lbl = _clean(btn.text) or fallback
            items.append(
                VirtualItem(
                    item_id=f"market:tab:{tab_key}",
                    label=tr(f"{base_lbl}, attiva", f"{base_lbl}, active") if is_active else base_lbl,
                    value="",
                    kind=VirtualItemKind.TAB,
                    enabled=bool(btn.enabled),
                    checked=is_active,
                    focused=is_active,
                    section=sec_actions,
                    target_point=btn.rect.client_center if btn.rect is not None else None,
                    raw_path=btn.container_path,
                    hint=tr("Invio apre questa scheda del mercato.", "Enter opens this market tab."),
                )
            )
    close_btn = _find_btn(vis, "close", "market_view/close")
    if close_btn is not None:
        items.append(
            VirtualItem(
                item_id="market:close",
                label=tr("Chiudi Mercato", "Close Market"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(close_btn.enabled),
                checked=None,
                focused=bool(close_btn.focused),
                section=sec_actions,
                target_point=close_btn.rect.client_center if close_btn.rect is not None else None,
                raw_path=close_btn.container_path,
                hint=tr("Chiude la finestra mercato (Escape).", "Closes the market window (Escape)."),
            )
        )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    sub = f"{state_txt}, {selected_label}" if selected_label else state_txt
    return VirtualView(
        view_id="market_view",
        title=title if title else tr("Mercato Interno", "Internal Market"),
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
        return VirtualView("monthly_trade_view", tr("Scambio Mensile Automatico", "Automatic Monthly Trade"), "", (), (), escape_closes=True)

    vis = [w for w in win.widgets if w.visible and not w.covered]
    header = _find_text(vis, "monthly_trade_header") or tr("Scambio Mensile Automatico", "Automatic Monthly Trade")
    res_keys = _extract_market_resource_keys(snapshot)
    items: list[VirtualItem] = []

    sec_type = tr("Tipo Scambio", "Trade Type")
    sec_res = tr("Risorsa", "Resource")
    sec_qty = tr("Quantità e Prezzo", "Quantity and Price")
    sec_actions = tr("Azioni", "Actions")

    # 1. Trade type
    for item_id, name, label in (
        ("monthly_trade:buy", "buy", tr("Acquista mensilmente", "Buy monthly")),
        ("monthly_trade:sell", "sell", tr("Vendi mensilmente", "Sell monthly")),
    ):
        btn = _find_btn(vis, name)
        if btn is not None:
            base_lbl = _clean(btn.text) or label
            eff_lbl = tr(f"{base_lbl}, selezionata", f"{base_lbl}, selected") if btn.checked is True else base_lbl
            items.append(
                VirtualItem(
                    item_id=item_id,
                    label=eff_lbl,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=bool(btn.enabled),
                    checked=btn.checked,
                    focused=bool(btn.focused),
                    section=sec_type,
                    target_point=btn.rect.client_center if btn.rect is not None else None,
                    raw_path=btn.container_path,
                    hint=tr("Invio imposta questa direzione per lo scambio mensile.", "Enter sets this direction for the monthly trade.") if btn.enabled else "",
                )
            )

    # 2. Resource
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
                label=tr(f"{rname}, selezionata", f"{rname}, selected") if is_sel else rname,
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(tile.enabled and tile.rect and tile.rect.client_center),
                checked=is_sel,
                focused=is_sel,
                section=sec_res,
                target_point=tile.rect.client_center if tile.rect is not None else None,
                raw_path=tile.container_path,
                hint=tr("Invio seleziona questa risorsa per lo scambio mensile.", "Enter selects this resource for the monthly trade."),
            )
        )

    # 3. Quantity and price
    amt_val = _find_text(vis, "amount", "/editable_amount/") or "-"
    amt_dec = _find_btn(vis, "decrease_amount", "/editable_amount/")
    amt_inc = _find_btn(vis, "increase_amount", "/editable_amount/")
    items.append(
        VirtualItem(
            item_id="monthly_trade:amount",
            label=tr("Quantità mensile", "Monthly quantity"),
            value=amt_val,
            kind=VirtualItemKind.SPIN_OPTION,
            enabled=bool((amt_dec and amt_dec.enabled) or (amt_inc and amt_inc.enabled)),
            checked=None,
            focused=False,
            section=sec_qty,
            target_point=None,
            prev_point=amt_dec.rect.client_center if (amt_dec and amt_dec.rect) else None,
            next_point=amt_inc.rect.client_center if (amt_inc and amt_inc.rect) else None,
            prev_enabled=bool(amt_dec and amt_dec.enabled and amt_dec.rect and amt_dec.rect.client_center),
            next_enabled=bool(amt_inc and amt_inc.enabled and amt_inc.rect and amt_inc.rect.client_center),
            hint=tr("Freccia Sinistra diminuisce, Freccia Destra aumenta la quantità mensile.", "Left Arrow decreases, Right Arrow increases monthly quantity."),
        )
    )
    price_val = _find_text(vis, "price", "/editable_price/") or "-"
    price_dec = _find_btn(vis, "decrease_price", "/editable_price/")
    price_inc = _find_btn(vis, "increase_price", "/editable_price/")
    items.append(
        VirtualItem(
            item_id="monthly_trade:price",
            label=tr("Prezzo limite unitario", "Unit limit price"),
            value=tr("nessun limite", "no limit") if price_val == "-" else price_val,
            kind=VirtualItemKind.SPIN_OPTION,
            enabled=bool((price_dec and price_dec.enabled) or (price_inc and price_inc.enabled)),
            checked=None,
            focused=False,
            section=sec_qty,
            target_point=None,
            prev_point=price_dec.rect.client_center if (price_dec and price_dec.rect) else None,
            next_point=price_inc.rect.client_center if (price_inc and price_inc.rect) else None,
            prev_enabled=bool(price_dec and price_dec.enabled and price_dec.rect and price_dec.rect.client_center),
            next_enabled=bool(price_inc and price_inc.enabled and price_inc.rect and price_inc.rect.client_center),
            hint=tr("Freccia Sinistra diminuisce, Freccia Destra aumenta il prezzo limite.", "Left Arrow decreases, Right Arrow increases the limit price."),
        )
    )
    total_val = _find_text(vis, "amount", "/total_price_amount/") or "-"
    items.append(
        VirtualItem(
            item_id="monthly_trade:total",
            label=tr("Totale stimato", "Estimated total"),
            value=total_val,
            kind=VirtualItemKind.TEXT,
            enabled=True,
            checked=None,
            focused=False,
            section=sec_qty,
            target_point=None,
        )
    )

    # 4. Actions
    add_btn = _find_btn(vis, "add")
    if add_btn is not None:
        items.append(
            VirtualItem(
                item_id="monthly_trade:add",
                label=_clean(add_btn.text) or tr("Conferma scambio mensile", "Confirm monthly trade"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(add_btn.enabled),
                checked=None,
                focused=bool(add_btn.focused),
                section=sec_actions,
                target_point=add_btn.rect.client_center if add_btn.rect is not None else None,
                raw_path=add_btn.container_path,
                hint=tr("Salva questo scambio mensile automatico (Ctrl Invio).", "Saves this automatic monthly trade (Ctrl Enter)."),
            )
        )
    cancel_btn = _find_btn(vis, "cancel")
    if cancel_btn is not None:
        items.append(
            VirtualItem(
                item_id="monthly_trade:cancel",
                label=_clean(cancel_btn.text) or tr("Annulla o Rimuovi", "Cancel or Remove"),
                value="",
                kind=VirtualItemKind.BUTTON,
                enabled=bool(cancel_btn.enabled),
                checked=None,
                focused=bool(cancel_btn.focused),
                section=sec_actions,
                target_point=cancel_btn.rect.client_center if cancel_btn.rect is not None else None,
                raw_path=cancel_btn.container_path,
                hint=tr("Chiude senza salvare oppure rimuove lo scambio (Escape).", "Closes without saving or removes the trade (Escape)."),
            )
        )

    sections: list[str] = []
    for item in items:
        if item.section not in sections:
            sections.append(item.section)
    sub = selected_res if selected_res else tr("seleziona tipo e risorsa", "select type and resource")
    return VirtualView(
        view_id="monthly_trade_view",
        title=header,
        subtitle=sub,
        sections=tuple(sections),
        items=tuple(items),
        escape_closes=True,
    )


def format_market_summary(view: VirtualView) -> str:
    """Format concise bilingual readout of Market state, prices, and monthly trades (Numpad /)."""
    parts: list[str] = []
    status = next((i.value for i in view.items if i.item_id == "market:status" and i.value), "")
    if status:
        parts.append(f"{view.title}: {status}.")
    buy_u = next((i.value for i in view.items if i.item_id == "market:buy:unit_price" and i.value), "")
    sell_u = next((i.value for i in view.items if i.item_id == "market:sell:unit_price" and i.value), "")
    if buy_u or sell_u:
        p = []
        if buy_u:
            p.append(tr(f"acquisto {buy_u}", f"buy {buy_u}"))
        if sell_u:
            p.append(tr(f"vendita {sell_u}", f"sell {sell_u}"))
        parts.append(tr("Prezzi unitari: ", "Unit prices: ") + ", ".join(p) + ".")
    n_monthly = sum(1 for i in view.items if i.item_id.startswith("market:monthly:row:"))
    parts.append(tr(f"Scambi mensili attivi: {n_monthly}.", f"Active monthly trades: {n_monthly}."))
    return " ".join(parts) if parts else tr("Stato mercato non disponibile.", "Market status unavailable.")


def format_monthly_trade_summary(view: VirtualView) -> str:
    """Format concise bilingual readout of the active monthly trade dialog (Numpad /)."""
    amt = next((i.value for i in view.items if i.item_id == "monthly_trade:amount"), "-")
    price = next((i.value for i in view.items if i.item_id == "monthly_trade:price"), "-")
    return tr(
        f"{view.title}: risorsa {view.subtitle}, quantità {amt}, prezzo limite {price}.",
        f"{view.title}: resource {view.subtitle}, quantity {amt}, limit price {price}.",
    )
