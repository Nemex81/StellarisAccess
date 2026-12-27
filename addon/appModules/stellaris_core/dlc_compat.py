"""Declared DLC, mod, and checksum compatibility matrix for StellarisAccess v1.0.0."""

from __future__ import annotations

from dataclasses import dataclass

from .i18n import is_english, tr

SUPPORTED_GAME_VERSION = "4.6.2 (9281) Corona Borealis"
SUPPORTED_STEAM_BUILD = "27144646"

CHECKSUM_GUARANTEE_IT = (
    "StellarisAccess opera esclusivamente in sola lettura esterna (PROCESS_VM_READ). "
    "Non modifica alcun file del gioco, non altera checksum_manifest.txt ed e' "
    "pienamente compatibile con Ironman, Obiettivi Steam e Multiplayer."
)


@dataclass(frozen=True)
class DlcCompatibilityEntry:
    """Compatibility entry for base game or an official Paradox DLC."""

    dlc_id: str
    name: str
    tier: str
    scope_it: str


@dataclass(frozen=True)
class ModCompatibilityEntry:
    """Compatibility entry for relevant Steam Workshop mods."""

    workshop_id: str
    name: str
    status: str
    notes_it: str


DLC_COMPATIBILITY_MATRIX: tuple[DlcCompatibilityEntry, ...] = (
    DlcCompatibilityEntry(
        dlc_id="base_4_6_2",
        name="Stellaris Base 4.6.2 (9281)",
        tier="full",
        scope_it="Copertura completa con viste dedicate NVDA, Atlante Galattico e monitor RAM read-only.",
    ),
    DlcCompatibilityEntry(
        dlc_id="dlc014_utopia",
        name="Utopia",
        tier="full",
        scope_it="Verificato su macchina di riferimento: tradizioni, benefici di ascensione, specie e megastrutture base.",
    ),
    DlcCompatibilityEntry(
        dlc_id="dlc016_synthetic_dawn",
        name="Synthetic Dawn",
        tier="full",
        scope_it="Verificato su macchina di riferimento: imperi macchina, voci consigliere e tratti dedicati.",
    ),
    DlcCompatibilityEntry(
        dlc_id="dlc013_horizon_signal",
        name="Horizon Signal",
        tier="full",
        scope_it="Verificato su macchina di riferimento: eventi narrativi e decisioni planetarie.",
    ),
    DlcCompatibilityEntry(
        dlc_id="dlc002_arachnoid",
        name="Arachnoid Portrait Pack",
        tier="full",
        scope_it="Verificato su macchina di riferimento: ritratti specie in creazione impero.",
    ),
    DlcCompatibilityEntry(
        dlc_id="federations",
        name="Federations",
        tier="core_compatible",
        scope_it="Viste dedicate per Federazione e Comunità Galattica tramite scansione dinamica pdx_oldgui.",
    ),
    DlcCompatibilityEntry(
        dlc_id="nemesis",
        name="Nemesis",
        tier="core_compatible",
        scope_it="Viste dedicate per Spionaggio, Operazioni e Crisi Galattica tramite scansione dinamica.",
    ),
    DlcCompatibilityEntry(
        dlc_id="overlord",
        name="Overlord",
        tier="core_compatible",
        scope_it="Vista dedicata per Negoziazione Accordi e vassalli; pannelli extra navigabili con vista generica.",
    ),
    DlcCompatibilityEntry(
        dlc_id="galactic_paragons",
        name="Galactic Paragons",
        tier="core_compatible",
        scope_it="Viste dedicate per Consiglio di Governo, Leader e tratti; compatibilità dinamica sui nodi extra.",
    ),
    DlcCompatibilityEntry(
        dlc_id="first_contact",
        name="First Contact",
        tier="core_compatible",
        scope_it="Vista dedicata per Primo Contatto; eventi e opzioni lette dinamicamente.",
    ),
    DlcCompatibilityEntry(
        dlc_id="the_machine_age",
        name="The Machine Age",
        tier="core_compatible",
        scope_it="Compatibile via lettore dinamico pdx_oldgui su tradizioni, ascensione e situazione impero.",
    ),
    DlcCompatibilityEntry(
        dlc_id="astral_planes",
        name="Astral Planes",
        tier="core_compatible",
        scope_it="Compatibile via lettore dinamico pdx_oldgui e vista generica sui pannelli dedicati.",
    ),
    DlcCompatibilityEntry(
        dlc_id="cosmic_storms",
        name="Cosmic Storms",
        tier="core_compatible",
        scope_it="Compatibile via lettore dinamico pdx_oldgui su avvisi, eventi e mappa.",
    ),
    DlcCompatibilityEntry(
        dlc_id="grand_archive",
        name="Grand Archive",
        tier="core_compatible",
        scope_it="Compatibile via lettore dinamico pdx_oldgui e vista generica sui pannelli espositivi.",
    ),
    DlcCompatibilityEntry(
        dlc_id="biogenesis",
        name="BioGenesis",
        tier="core_compatible",
        scope_it="Compatibile via lettore dinamico pdx_oldgui su specie, tradizioni ed eventi biologici.",
    ),
)

MOD_COMPATIBILITY_MATRIX: tuple[ModCompatibilityEntry, ...] = (
    ModCompatibilityEntry(
        workshop_id="2611194666",
        name="Stellaris Traduzione Italiana",
        status="verified_recommended",
        notes_it="Verificata dal vivo: usata per localizzazione italiana GUI e Atlante Galattico.",
    ),
    ModCompatibilityEntry(
        workshop_id="2184749828",
        name="Screen reader friendly UI",
        status="not_needed_obsolete",
        notes_it="Non necessaria: sostituita interamente dalle viste virtualizzate native di StellarisAccess.",
    ),
)


def format_compatibility_summary() -> str:
    """Return a concise linear bilingual (IT/EN) summary of DLC, mod, and checksum support."""
    full_count = sum(1 for e in DLC_COMPATIBILITY_MATRIX if e.tier == "full")
    core_count = sum(1 for e in DLC_COMPATIBILITY_MATRIX if e.tier == "core_compatible")
    if is_english():
        guarantee_en = (
            "StellarisAccess operates strictly in read-only external memory mode (PROCESS_VM_READ). "
            "It does not modify any game files, does not alter checksum_manifest.txt, and is "
            "fully compatible with Ironman, Steam Achievements, and Multiplayer."
        )
        return (
            f"Supported version: {SUPPORTED_GAME_VERSION}, Steam Build {SUPPORTED_STEAM_BUILD}. "
            f"Fully verified entries: {full_count}. "
            f"Dynamically compatible expansions: {core_count}. "
            f"Verified recommended mod: Stellaris Traduzione Italiana (2611194666). "
            f"{guarantee_en}"
        )
    return (
        f"Versione supportata: {SUPPORTED_GAME_VERSION}, Build Steam {SUPPORTED_STEAM_BUILD}. "
        f"Voci a copertura completa verificate: {full_count}. "
        f"Espansioni compatibili dinamicamente: {core_count}. "
        f"Mod verificata consigliata: Stellaris Traduzione Italiana (2611194666). "
        f"{CHECKSUM_GUARANTEE_IT}"
    )
