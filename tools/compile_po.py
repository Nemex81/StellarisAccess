"""Pure-Python GNU gettext .po to .mo compiler (zero external msgfmt dependency)."""

from __future__ import annotations

import ast
import pathlib
import struct
import sys


def _parse_po_string(raw: str) -> str:
    raw = raw.strip()
    if not raw.startswith('"'):
        return ""
    return ast.literal_eval(raw)


def parse_po(text: str) -> dict[str, str]:
    """Parse standard UTF-8 gettext .po entries into {msgid: msgstr}."""
    messages: dict[str, str] = {}
    msgid_parts: list[str] | None = None
    msgstr_parts: list[str] | None = None
    state = ""

    def _flush() -> None:
        nonlocal msgid_parts, msgstr_parts, state
        if msgid_parts is not None and msgstr_parts is not None:
            key = "".join(msgid_parts)
            val = "".join(msgstr_parts)
            if key == "" or val:
                messages[key] = val
        msgid_parts = None
        msgstr_parts = None
        state = ""

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            _flush()
            continue
        if stripped.startswith("#"):
            continue
        if stripped.startswith("msgid "):
            _flush()
            msgid_parts = [_parse_po_string(stripped[6:])]
            state = "id"
        elif stripped.startswith("msgstr "):
            msgstr_parts = [_parse_po_string(stripped[7:])]
            state = "str"
        elif stripped.startswith('"'):
            piece = _parse_po_string(stripped)
            if state == "id" and msgid_parts is not None:
                msgid_parts.append(piece)
            elif state == "str" and msgstr_parts is not None:
                msgstr_parts.append(piece)
    _flush()
    return messages


def build_mo_bytes(messages: dict[str, str]) -> bytes:
    """Serialize {msgid: msgstr} into little-endian GNU gettext .mo binary format."""
    keys = sorted(messages.keys(), key=lambda k: k.encode("utf-8"))
    k_bytes = [k.encode("utf-8") for k in keys]
    v_bytes = [messages[k].encode("utf-8") for k in keys]
    n = len(keys)
    header_size = 28
    orig_table_off = header_size
    trans_table_off = orig_table_off + n * 8
    hash_off = trans_table_off + n * 8
    strings_off = hash_off

    orig_entries: list[tuple[int, int]] = []
    trans_entries: list[tuple[int, int]] = []
    data = bytearray()
    for kb in k_bytes:
        orig_entries.append((len(kb), strings_off + len(data)))
        data.extend(kb)
        data.append(0)
    for vb in v_bytes:
        trans_entries.append((len(vb), strings_off + len(data)))
        data.extend(vb)
        data.append(0)

    out = bytearray()
    out.extend(struct.pack("<Iiiiiii", 0x950412DE, 0, n, orig_table_off, trans_table_off, 0, hash_off))
    for length, offset in orig_entries:
        out.extend(struct.pack("<ii", length, offset))
    for length, offset in trans_entries:
        out.extend(struct.pack("<ii", length, offset))
    out.extend(data)
    return bytes(out)


def compile_po_file(po_path: pathlib.Path, mo_path: pathlib.Path | None = None) -> pathlib.Path:
    """Compile a single .po file into its binary .mo sibling (or explicit output path)."""
    target = mo_path if mo_path is not None else po_path.with_suffix(".mo")
    text = po_path.read_text(encoding="utf-8")
    messages = parse_po(text)
    if "" not in messages:
        messages[""] = "Content-Type: text/plain; charset=UTF-8\n"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(build_mo_bytes(messages))
    return target


def main(argv: list[str] | None = None) -> int:
    repo_root = pathlib.Path(__file__).resolve().parent.parent
    args = argv if argv is not None else sys.argv[1:]
    if args:
        po_files = [pathlib.Path(a) for a in args]
    else:
        locale_dir = repo_root / "addon" / "locale"
        po_files = sorted(locale_dir.rglob("*.po")) if locale_dir.is_dir() else []
    for po_path in po_files:
        mo_path = compile_po_file(po_path)
        print(f"Compiled {po_path} -> {mo_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
