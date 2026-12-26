"""Dispatcher mapping ProbeSnapshot active windows to virtual views."""

from __future__ import annotations

from ..models import ProbeSnapshot, ProviderStatus, WidgetKind, WindowSnapshot
from .combat_view import build_combat_stats_view, build_combat_view
from .event_view import build_event_view
from .expansion_planner_view import build_colonize_planet_view, build_expansion_planner_view
from .fleet_manager_view import build_fleet_manager_view
from .fleet_view import build_fleet_view
from .frontend_view import build_frontend_view
from .game_setup_view import build_game_setup_view
from .gotobox_view import build_gotobox_view
from .ingame_hud_view import build_ingame_hud_view, build_start_screen_view
from .loadgame_view import build_loadgame_view
from .market_view import build_market_view, build_monthly_trade_view
from .models import VirtualItem, VirtualItemKind, VirtualView
from .outliner_view import build_outliner_view
from .pause_menu_view import build_pause_menu_view
from .planet_view import build_planet_view
from .settings_view import build_settings_view
from .starbase_view import build_starbase_view
from .technology_view import build_technology_view

_WINDOW_TITLES_IT: dict[str, str] = {
    "planet_view": "Scheda Pianeta",
    "market_view": "Mercato Interno",
    "monthly_trade_view": "Scambio Mensile Automatico",
    "fleet_view": "Scheda Flotta",
    "fleet_action_view": "Menu Ordini Flotta",
    "context_orders": "Menu Ordini",
    "event_window": "Evento",
    "technology_view": "Ricerca Scientifica",
    "starbase_view": "Base Stellare e Cantiere",
    "fleet_manager_view": "Gestore Flotte",
    "expansion_planner_view": "Pianificatore Espansione",
    "colonize_planet_view": "Colonizzazione Pianeta",
    "combat_view": "Combattimento Spaziale",
    "combat_stats_view": "Rapporto Battaglia",
    "savegame_view": "Salva Partita",
}


def _build_generic_view(win: WindowSnapshot) -> VirtualView:
    items: list[VirtualItem] = []
    for idx, w in enumerate(win.widgets):
        if not w.visible or w.covered:
            continue
        if w.kind == WidgetKind.BUTTON and w.text:
            items.append(
                VirtualItem(
                    item_id=f"{win.name}:{idx}:{w.name}",
                    label=w.text,
                    value="",
                    kind=VirtualItemKind.BUTTON,
                    enabled=w.enabled,
                    checked=None,
                    focused=w.focused,
                    section="Controlli",
                    target_point=w.rect.client_center if w.rect is not None else None,
                    raw_path=w.container_path,
                )
            )
        elif w.kind == WidgetKind.TEXT and w.text:
            items.append(
                VirtualItem(
                    item_id=f"{win.name}:{idx}:{w.name}",
                    label=w.text,
                    value="",
                    kind=VirtualItemKind.TEXT,
                    enabled=True,
                    checked=None,
                    focused=False,
                    section="Controlli",
                    target_point=None,
                    raw_path=w.container_path,
                )
            )
    sections = ("Controlli",) if items else ()
    title = _WINDOW_TITLES_IT.get(win.name) or _WINDOW_TITLES_IT.get(win.source) or win.name or "Finestra"
    return VirtualView(
        view_id=win.name or "generic",
        title=title,
        subtitle="",
        sections=sections,
        items=tuple(items),
        escape_closes=True,
    )


def build_virtual_view(
    snapshot: ProbeSnapshot,
    *,
    prefer_outliner: bool = False,
) -> VirtualView | None:
    """Return the virtualized view matching the active window, or None if unavailable."""
    if snapshot.status != ProviderStatus.READY:
        return None
    active = snapshot.active_window()
    if active is None:
        return None
    if prefer_outliner and (active.name == "maingui" or active.source == "maingui"):
        if any((w.name == "outliner" or w.source == "outliner") and w.visible for w in snapshot.windows):
            return build_outliner_view(snapshot)
    if active.name == "outliner" or active.source == "outliner":
        return build_outliner_view(snapshot, active)
    if active.name == "frontendgui" or active.source == "frontendgui":
        return build_frontend_view(snapshot, active)
    if active.name == "settings_view" or active.source == "settings_view":
        return build_settings_view(snapshot, active)
    if active.name == "game_setup" or active.source == "game_setup":
        return build_game_setup_view(snapshot, active)
    if active.name == "loadgame_view" or active.source == "loadgame_view":
        return build_loadgame_view(snapshot, active)
    if active.name == "maingui" or active.source == "maingui":
        return build_ingame_hud_view(snapshot, active)
    if active.name == "event_window" or active.source == "event_window":
        return build_event_view(snapshot, active)
    if active.name == "technology_view" or active.source == "technology_view":
        return build_technology_view(snapshot, active)
    if active.name == "planet_view" or active.source == "planet_view":
        return build_planet_view(snapshot, active)
    if active.name == "market_view" or active.source == "market_view":
        return build_market_view(snapshot, active)
    if active.name == "monthly_trade_view" or active.source == "monthly_trade_view":
        return build_monthly_trade_view(snapshot, active)
    if active.name == "gotobox" or active.source == "gotobox":
        return build_gotobox_view(snapshot, active)
    if active.name == "fleet_view" or active.source == "fleet_view":
        return build_fleet_view(snapshot, active)
    if active.name == "starbase_view" or active.source == "starbase_view":
        return build_starbase_view(snapshot, active)
    if active.name == "fleet_manager_view" or active.source == "fleet_manager_view":
        return build_fleet_manager_view(snapshot, active)
    if active.name == "expansion_planner_view" or active.source == "expansion_planner_view":
        return build_expansion_planner_view(snapshot, active)
    if active.name == "colonize_planet_view" or active.source == "colonize_planet_view":
        return build_colonize_planet_view(snapshot, active)
    if active.name == "combat_view" or active.source == "combat_view":
        return build_combat_view(snapshot, active)
    if active.name == "combat_stats_view" or active.source == "combat_stats_view":
        return build_combat_stats_view(snapshot, active)
    if active.name == "start_screen" or active.source == "start_screen":
        return build_start_screen_view(snapshot, active)
    if active.name == "pause_menu" or active.source == "pause_menu":
        return build_pause_menu_view(snapshot, active)
    return _build_generic_view(active)
