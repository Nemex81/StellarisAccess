"""AST-pure semantic NVDA views (Fascia A) for ship/design/army/home-base/fleet-action subviews."""

from __future__ import annotations

from ..i18n import tr
from ..models import ProbeSnapshot, WindowSnapshot
from .empire_mod_views import _build_spec_view
from .models import VirtualView


def build_ship_designer_role_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="ship_designer_role_selection",
        title=tr("Selezione Ruolo Nave", "Ship Role Selection"),
        stat_specs=(("header", tr("Ruolo", "Role"), ("header",)),),
        primary_btns=(),
        close_names=("close_button", "close"),
        close_label=tr("Chiudi", "Close"),
        sec_stats=tr("Dettagli Ruolo", "Role Details"),
        sec_body=tr("Ruoli Disponibili", "Available Roles"),
        sec_act=tr("Azioni", "Actions"),
        prefix="ship_role",
    )


def build_ship_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="ship_view",
        title=tr("Scheda Nave", "Ship View"),
        stat_specs=(
            ("name", tr("Nome", "Name"), ("name",)),
            ("type", tr("Classe", "Class"), ("type",)),
            ("rank", tr("Grado", "Rank"), ("rank_value", "rank")),
            ("hull", tr("Scafo", "Hull"), ("hitpoints_value", "hitpoints")),
            ("armor", tr("Corazza", "Armor"), ("armor_value", "armor")),
            ("shields", tr("Scudi", "Shields"), ("shields_value", "shields")),
            ("damage", tr("Danno", "Damage"), ("damage_value", "damage")),
            ("evasion", tr("Evasione", "Evasion"), ("evasion_value", "evasion")),
            ("speed", tr("Velocità", "Speed"), ("speed_value", "speed")),
            ("cloaking", tr("Occultamento", "Cloaking"), ("cloaking",)),
            ("growth", tr("Tempo crescita", "Growth time"), ("growth_time",)),
        ),
        primary_btns=(
            ("designer", tr("Apri Progettista Navi", "Open Ship Designer"), ("open_designer",), ""),
            ("fleet_manager", tr("Apri Gestore Flotte", "Open Fleet Manager"), ("open_fleet_manager",), ""),
            ("rename", tr("Rinomina nave", "Rename ship"), ("rename_button",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Scheda Nave", "Close Ship View"),
        sec_stats=tr("Statistiche Nave", "Ship Stats"),
        sec_body=tr("Armamenti e Componenti", "Weapons and Components"),
        sec_act=tr("Azioni Nave", "Ship Actions"),
        exclude_extra=frozenset({"3d_icon", "bg", "growth_label"}),
        prefix="ship_view",
    )


def build_ship_design_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="ship_design_view",
        title=tr("Progetto Nave", "Ship Design"),
        stat_specs=(
            ("name", tr("Nome progetto", "Design name"), ("name",)),
            ("type", tr("Classe", "Class"), ("type",)),
            ("hull", tr("Scafo", "Hull"), ("hitpoints_value", "hitpoints")),
            ("armor", tr("Corazza", "Armor"), ("armor_value", "armor")),
            ("shields", tr("Scudi", "Shields"), ("shields_value", "shields")),
            ("damage", tr("Danno", "Damage"), ("damage_value", "damage")),
            ("evasion", tr("Evasione", "Evasion"), ("evasion_value", "evasion")),
            ("speed", tr("Velocità", "Speed"), ("speed_value", "speed")),
            ("cloaking", tr("Occultamento", "Cloaking"), ("cloaking",)),
        ),
        primary_btns=(),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Progetto Nave", "Close Ship Design"),
        sec_stats=tr("Statistiche Progetto", "Design Stats"),
        sec_body=tr("Componenti", "Components"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"3d_icon", "bg"}),
        prefix="ship_design",
    )


def build_army_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="army_view",
        title=tr("Scheda Armata", "Army View"),
        stat_specs=(
            ("name", tr("Nome", "Name"), ("name",)),
            ("type", tr("Tipo", "Type"), ("type",)),
            ("species", tr("Specie", "Species"), ("species",)),
            ("leader", tr("Comandante", "Leader"), ("leader_name",)),
            ("rank", tr("Grado", "Rank"), ("rank",)),
            ("health", tr("Salute", "Health"), ("health",)),
            ("morale", tr("Morale", "Morale"), ("morale",)),
            ("damage", tr("Danno", "Damage"), ("damage",)),
            ("morale_dmg", tr("Danno morale", "Morale damage"), ("morale_damage",)),
            ("collateral", tr("Danno collaterale", "Collateral damage"), ("collateral_damage",)),
            ("upkeep", tr("Mantenimento", "Upkeep"), ("maintenance",)),
        ),
        primary_btns=(
            ("rename", tr("Rinomina armata", "Rename army"), ("army_rename_button",), ""),
            ("disband", tr("Sciogli armata", "Disband army"), ("disband",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Scheda Armata", "Close Army View"),
        sec_stats=tr("Statistiche Armata", "Army Stats"),
        sec_body=tr("Dettagli", "Details"),
        sec_act=tr("Azioni Armata", "Army Actions"),
        exclude_extra=frozenset({"collateral_damage_label", "damage_label", "health_label", "leader_name_label", "maintenance_label", "morale_damage_label", "morale_label", "rank_label", "species_label"}),
        prefix="army_view",
    )


def build_home_base_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="home_base_view",
        title=tr("Base Natale", "Home Base"),
        stat_specs=(("header", tr("Selezione", "Selection"), ("header",)),),
        primary_btns=(
            ("assign", tr("Assegna base natale", "Assign home base"), ("assign",), ""),
        ),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Base Natale", "Close Home Base"),
        sec_stats=tr("Informazioni", "Information"),
        sec_body=tr("Basi Stellari Disponibili", "Available Starbases"),
        sec_act=tr("Azioni", "Actions"),
        prefix="home_base",
        force_close_label=True,
    )


def build_fleet_action_view(snapshot: ProbeSnapshot, window: WindowSnapshot | None = None) -> VirtualView:
    return _build_spec_view(
        snapshot, window,
        view_id="fleet_action_view",
        title=tr("Azioni Flotta", "Fleet Actions"),
        stat_specs=(("title", tr("Flotta", "Fleet"), ("title",)),),
        primary_btns=(),
        close_names=("close", "close_button"),
        close_label=tr("Chiudi Azioni Flotta", "Close Fleet Actions"),
        sec_stats=tr("Informazioni", "Information"),
        sec_body=tr("Ordini Disponibili", "Available Orders"),
        sec_act=tr("Azioni", "Actions"),
        exclude_extra=frozenset({"button_animation"}),
        prefix="fleet_action",
    )


__all__ = [
    "build_army_view",
    "build_fleet_action_view",
    "build_home_base_view",
    "build_ship_design_view",
    "build_ship_designer_role_view",
    "build_ship_view",
]
