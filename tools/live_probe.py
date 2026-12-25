"""Standalone read-only feasibility probe for Stellaris pdx_oldgui."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time
from typing import Callable, TextIO

_REPO_ROOT = Path(__file__).resolve().parent.parent
_APP_MODULES_DIR = _REPO_ROOT / "addon" / "appModules"
if str(_APP_MODULES_DIR) not in sys.path:
    sys.path.insert(0, str(_APP_MODULES_DIR))

from stellaris_core.models import ProbeSnapshot, ProviderStatus, RawWidgetNode, WidgetKind
from stellaris_platform.oldgui_reader import OldGuiMemoryProvider
from stellaris_platform.oldgui_structures import load_oldgui_schema
from stellaris_platform.win32_memory_backend import (
    Win32MemoryBackend,
    find_process_hwnd,
    get_client_rect_size,
    send_single_left_click,
)


def format_snapshot_linear(
    snapshot: ProbeSnapshot,
    include_hidden: bool = False,
    include_raw: bool = False,
) -> str:
    """Render a ProbeSnapshot as clean, NVDA-friendly linear text."""
    lines: list[str] = []
    lines.append(
        f"Stato: {snapshot.status.value}. Motivo: {snapshot.reason}. "
        f"Build: {snapshot.build_version}. PID: {snapshot.process_id}."
    )
    if snapshot.status != ProviderStatus.READY:
        return "\r\n".join(lines)

    lines.append(
        f"Finestra attiva: {snapshot.active_window_name or 'nessuna'}. "
        f"Lettura: {snapshot.read_duration_ms:.2f} ms."
    )
    if snapshot.viewport is not None:
        vp = snapshot.viewport
        lines.append(
            f"Viewport: client {vp.viewport_width} per {vp.viewport_height}, "
            f"logica {vp.logical_width} per {vp.logical_height}, "
            f"scala {vp.scale_x:.2f} per {vp.scale_y:.2f}."
        )
    stats = snapshot.stats
    lines.append(
        f"Statistiche: {stats.get('windows_count', 0)} finestre, "
        f"{stats.get('widgets_visible', 0)} controlli visibili su {stats.get('widgets_total', 0)}, "
        f"{stats.get('buttons_actionable', 0)} pulsanti attivabili."
    )

    for win in snapshot.windows:
        state_bits = [
            "attiva" if win.active else "non attiva",
            "visibile" if win.visible else "nascosta",
            "abilitata" if win.enabled else "disabilitata",
            f"livello Z {win.z_index}",
        ]
        lines.append(
            f"Finestra {win.name} (template {win.template_name or 'nessuno'}, sorgente {win.source}): "
            + ", ".join(state_bits)
            + "."
        )
        shown = 0
        for widget in win.widgets:
            if not widget.visible and not include_hidden:
                continue
            flags: list[str] = [widget.kind.value]
            flags.append("visibile" if widget.visible else "nascosto")
            flags.append("abilitato" if widget.enabled else "disabilitato")
            if widget.covered:
                flags.append("coperto")
            if widget.transparent:
                flags.append("trasparente")
            if widget.focused:
                flags.append("focus")
            if widget.checked is not None:
                flags.append("selezionato" if widget.checked else "non selezionato")
            label = widget.text if widget.text else "(senza testo)"
            coord = ""
            if widget.rect is not None and widget.rect.client_center is not None:
                pt = widget.rect.client_center
                coord = f" Centro client ({pt.x}, {pt.y})."
            pair_note = (
                f" Etichetta associata da {widget.paired_text_name}."
                if widget.paired_text_name
                else ""
            )
            lines.append(
                f"  - {widget.container_path}: {label}. Stato: {', '.join(flags)}.{coord}{pair_note}"
            )
            shown += 1
        if shown == 0:
            lines.append("  - Nessun controllo visibile in questa finestra.")

    if include_raw and snapshot.raw_debug is not None:
        raw = snapshot.raw_debug
        lines.append(
            f"Debug grezzo: base {raw.get('module_base')}, g_pGui {raw.get('g_pGui')}, "
            f"m_pGraphics {raw.get('m_pGraphics')}, g_pFrontEnd {raw.get('g_pFrontEnd')}, "
            f"voci Z-order {raw.get('zorder_entries')}."
        )
        for sample in raw.get("sample_nodes", [])[:6]:
            lines.append(
                f"  - Nodo {sample.get('container_path')}: raw ({sample.get('raw_x')}, {sample.get('raw_y')}), "
                f"ref ({sample.get('ref_w')}, {sample.get('ref_h')}), "
                f"size ({sample.get('size_w')}, {sample.get('size_h')})."
            )

    return "\r\n".join(lines)


def snapshot_signature(snapshot: ProbeSnapshot) -> tuple[object, ...]:
    """Build a comparable state signature so --watch prints only on meaningful changes."""
    if snapshot.status != ProviderStatus.READY:
        return (snapshot.status.value, snapshot.reason, snapshot.process_id)
    active = snapshot.active_window()
    if active is None:
        return (snapshot.status.value, snapshot.active_window_name, ())
    items: list[tuple[object, ...]] = []
    for w in active.widgets:
        if w.visible and w.kind in (
            WidgetKind.BUTTON,
            WidgetKind.TEXT,
            WidgetKind.CHECKBOX,
            WidgetKind.EDITBOX,
        ):
            items.append((w.container_path, w.text, w.enabled, w.covered, w.checked, w.focused))
    return (snapshot.status.value, snapshot.active_window_name, tuple(items))


def resolve_activation_target(
    snapshot: ProbeSnapshot,
    target_query: str,
) -> tuple[RawWidgetNode | None, str]:
    """Resolve a unique actionable widget matching target_query in the active window."""
    if snapshot.status != ProviderStatus.READY:
        return (None, f"lettura_non_pronta:{snapshot.status.value}:{snapshot.reason}")
    query = target_query.strip().lower()
    if not query:
        return (None, "target_vuoto")

    active = snapshot.active_window()
    if active is None:
        return (None, "nessuna_finestra_attiva")

    exact: list[RawWidgetNode] = []
    partial: list[RawWidgetNode] = []
    for widget in active.widgets:
        if widget.kind not in (WidgetKind.BUTTON, WidgetKind.CHECKBOX, WidgetKind.EDITBOX):
            continue
        hay_name = widget.name.lower()
        hay_path = widget.container_path.lower()
        hay_text = widget.text.lower()
        if query in (hay_name, hay_path, hay_text):
            exact.append(widget)
        elif query in hay_name or query in hay_path or query in hay_text:
            partial.append(widget)

    candidates = exact if exact else partial
    if not candidates:
        return (None, f"target_non_trovato:{target_query}")

    actionable = [w for w in candidates if w.actionable]
    if not actionable:
        first = candidates[0]
        reasons: list[str] = []
        if not first.visible:
            reasons.append("nascosto")
        if not first.enabled:
            reasons.append("disabilitato")
        if first.covered:
            reasons.append("coperto")
        if first.transparent:
            reasons.append("trasparente")
        if first.rect is None or first.rect.client_center is None:
            reasons.append("coordinate_assenti")
        return (None, f"target_non_attivabile:{first.container_path}:{','.join(reasons)}")

    if len(actionable) > 1:
        names = ", ".join(w.container_path for w in actionable[:5])
        return (None, f"target_ambiguo:{names}")
    return (actionable[0], "ok")


def save_snapshot_json(
    snapshot: ProbeSnapshot,
    output_path: Path,
    include_raw: bool = False,
) -> None:
    """Persist a snapshot strictly as RFC-8259 JSON (no NaN/Infinity)."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = snapshot.to_dict(include_raw=include_raw)
    with output_path.open("w", encoding="utf-8", newline="\r\n") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")


def run_watch_loop(
    provider: OldGuiMemoryProvider,
    stream: TextIO,
    interval_sec: float = 0.25,
    max_ticks: int | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    include_hidden: bool = False,
    include_raw: bool = False,
) -> int:
    """Passively poll pdx_oldgui and emit linear updates only on state transitions."""
    last_sig: tuple[object, ...] | None = None
    ticks = 0
    while max_ticks is None or ticks < max_ticks:
        snapshot = provider.read_snapshot()
        sig = snapshot_signature(snapshot)
        if sig != last_sig:
            stream.write(
                format_snapshot_linear(
                    snapshot,
                    include_hidden=include_hidden,
                    include_raw=include_raw,
                )
                + "\r\n\r\n"
            )
            stream.flush()
            last_sig = sig
        ticks += 1
        if max_ticks is not None and ticks >= max_ticks:
            break
        sleep_fn(interval_sec)
    return 0


def run_activate_command(
    provider: OldGuiMemoryProvider,
    target_query: str,
    stream: TextIO,
    find_hwnd_fn: Callable[[int], int | None] = find_process_hwnd,
    get_rect_fn: Callable[[int], tuple[int, int] | None] = get_client_rect_size,
    click_fn: Callable[[int, int, int, int | None], tuple[bool, str]] = send_single_left_click,
    verify_timeout_sec: float = 2.0,
    poll_interval_sec: float = 0.1,
    sleep_fn: Callable[[float], None] = time.sleep,
    clock_fn: Callable[[], float] = time.monotonic,
) -> int:
    """Explicit single-click activation of a RAM-verified control (zero memory writes)."""
    before = provider.read_snapshot()
    target, reason = resolve_activation_target(before, target_query)
    if target is None or target.rect is None or target.rect.client_center is None:
        stream.write(f"Attivazione rifiutata: {reason}.\r\n")
        stream.flush()
        return 2

    hwnd = find_hwnd_fn(before.process_id)
    if hwnd is None:
        stream.write("Attivazione rifiutata: finestra visibile di stellaris.exe non trovata.\r\n")
        stream.flush()
        return 3

    rect_size = get_rect_fn(hwnd)
    if rect_size is None:
        stream.write("Attivazione rifiutata: area client non leggibile.\r\n")
        stream.flush()
        return 3

    pt = target.rect.client_center
    if not (0 <= pt.x < rect_size[0] and 0 <= pt.y < rect_size[1]):
        stream.write(
            f"Attivazione rifiutata: punto ({pt.x}, {pt.y}) fuori area client "
            f"({rect_size[0]}, {rect_size[1]}).\r\n"
        )
        stream.flush()
        return 4

    ok, click_msg = click_fn(hwnd, pt.x, pt.y, before.process_id)
    if not ok:
        stream.write(f"Attivazione fallita: {click_msg}.\r\n")
        stream.flush()
        return 5

    stream.write(
        f"Click singolo inviato su {target.container_path} ({target.text or 'senza testo'}) "
        f"al punto client ({pt.x}, {pt.y}). In attesa di verifica della transizione.\r\n"
    )
    stream.flush()

    deadline = clock_fn() + max(0.0, verify_timeout_sec)
    after = provider.read_snapshot()
    while after.active_window_name == before.active_window_name and clock_fn() < deadline:
        sleep_fn(poll_interval_sec)
        after = provider.read_snapshot()

    if after.status == ProviderStatus.READY and after.active_window_name != before.active_window_name:
        stream.write(
            f"Transizione confermata: da {before.active_window_name} a {after.active_window_name}. "
            "Puoi premere Escape per tornare al menu precedente.\r\n"
        )
        stream.flush()
        return 0

    stream.write(
        f"Nessuna transizione di finestra rilevata entro {verify_timeout_sec:.1f} secondi. "
        f"Finestra attiva attuale: {after.active_window_name or 'nessuna'}.\r\n"
    )
    stream.flush()
    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Sonda diagnostica standalone in sola lettura per Stellaris pdx_oldgui."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="Esegue una sola lettura.")
    mode.add_argument(
        "--watch",
        action="store_true",
        help="Osserva passivamente e stampa solo quando cambia lo stato.",
    )
    mode.add_argument(
        "--activate",
        metavar="TARGET",
        help="Invia un singolo click esplicito su un controllo verificato in RAM.",
    )
    parser.add_argument("--interval", type=float, default=0.25, help="Intervallo polling in secondi.")
    parser.add_argument("--max-ticks", type=int, default=None, help="Numero massimo di cicli in --watch.")
    parser.add_argument("--save-snapshot", type=Path, default=None, help="Salva lo snapshot JSON.")
    parser.add_argument("--include-hidden", action="store_true", help="Mostra anche controlli nascosti.")
    parser.add_argument("--dump-raw", action="store_true", help="Include campi grezzi di geometria.")
    parser.add_argument("--verify-timeout", type=float, default=2.0, help="Attesa verifica post-click.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    schema = load_oldgui_schema()
    backend = Win32MemoryBackend(process_name=str(schema["process_name"]))
    provider = OldGuiMemoryProvider(
        reader=backend,
        schema=schema,
        include_raw=bool(args.dump_raw),
        skip_hidden_subtrees=not bool(args.include_hidden),
    )
    try:
        if args.activate is not None:
            return run_activate_command(
                provider=provider,
                target_query=args.activate,
                stream=sys.stdout,
                verify_timeout_sec=float(args.verify_timeout),
            )
        if args.watch:
            return run_watch_loop(
                provider=provider,
                stream=sys.stdout,
                interval_sec=float(args.interval),
                max_ticks=args.max_ticks,
                include_hidden=bool(args.include_hidden),
                include_raw=bool(args.dump_raw),
            )
        snapshot = provider.read_snapshot()
        sys.stdout.write(
            format_snapshot_linear(
                snapshot,
                include_hidden=bool(args.include_hidden),
                include_raw=bool(args.dump_raw),
            )
            + "\r\n"
        )
        if args.save_snapshot is not None:
            save_snapshot_json(snapshot, args.save_snapshot, include_raw=bool(args.dump_raw))
            sys.stdout.write(f"Snapshot salvato in: {args.save_snapshot}\r\n")
        return 0 if snapshot.status == ProviderStatus.READY else 1
    finally:
        backend.close()


if __name__ == "__main__":
    raise SystemExit(main())
