#!/usr/bin/env python3
"""Lint Espanso YAML for dynamic-form contract and anti-patterns."""

from __future__ import annotations

import argparse
import pathlib
import re
from collections.abc import Iterator

REQUIRED_KEYS = (
    "ESPANSO_FORM_OPERATION=",
    "ESPANSO_FORM_PROVIDER=",
)

WARN_PATTERNS = (
    "Copied to clipboard",
    "copied result to clipboard",
)

_BLOCK_MAPPING_ENTRY = re.compile(r"""(?:[\w.-]+|'[^']+'|"[^"]+"):(?:[ \t]|$)""")
_BLOCK_HEADER_VALUE = re.compile(r"(?:&[^\s,\[\]{}]+(?:[ \t]+|$))?(?:#.*)?")


def _list_item(line: str) -> str | None:
    if line == "-" or line.startswith(("- ", "-\t")):
        return line[1:].lstrip()
    return None


def _strip_start_quote(item: str) -> str:
    return item[1:] if item.startswith(("'", '"')) else item


def _iter_yaml_list_items(text: str) -> list[str]:
    return [
        _strip_start_quote(item)
        for line in text.splitlines()
        if (item := _list_item(line.lstrip()))
    ]


def _mapping_value(line: str, key: str) -> str | None:
    match = re.fullmatch(rf"""(?:{key}|'{key}'|"{key}"):(?:[ \t]+(.*))?""", line)
    return (match[1] or "") if match else None


def _block_header(line: str, key: str) -> bool:
    value = _mapping_value(line, key)
    # An anchor can label a block without turning it into an inline value.
    return value is not None and _BLOCK_HEADER_VALUE.fullmatch(value) is not None


def _read_args(
    lines: list[tuple[int, str]], start: int, key_indent: int
) -> list[str]:
    items: list[str] = []
    item_indent: int | None = None
    for index in range(start, len(lines)):
        indent, line = lines[index]
        # Block sequence dashes may align with the args key or be indented.
        if indent < key_indent or (item_indent is not None and indent < item_indent):
            break
        if item_indent is not None and indent > item_indent:
            continue
        item = _list_item(line)
        if item is None:
            break
        item_indent = indent
        if item:
            items.append(_strip_start_quote(item))
    return items


def _layout_generator_args(
    lines: list[tuple[int, str]], var_key_indent: int
) -> list[str]:
    in_params = False
    params_key_indent: int | None = None
    for index, (indent, line) in enumerate(lines):
        if indent == var_key_indent:
            if in_params:
                break
            in_params = _block_header(line, "params")
        elif in_params:
            if params_key_indent is None:
                params_key_indent = indent
            if indent == params_key_indent and _block_header(line, "args"):
                return _read_args(lines, index + 1, indent)
    return []


def _is_layout_generator_var(
    fields: list[tuple[int, str]], var_key_indent: int
) -> bool:
    for indent, line in fields:
        if indent != var_key_indent:
            continue
        value = _mapping_value(line, "name")
        if value is not None:
            name = re.split(r"[ \t]+#", value, maxsplit=1)[0].rstrip()
            return name in ("layout_generator", "'layout_generator'", '"layout_generator"')
    return False


def _iter_sequence_mappings(
    lines: list[tuple[int, str]], start: int, key_indent: int
) -> Iterator[tuple[int, list[tuple[int, str]]]]:
    if start >= len(lines) or lines[start][0] < key_indent:
        return
    item_indent = lines[start][0]
    index = start
    while index < len(lines):
        indent, line = lines[index]
        item = _list_item(line)
        if indent != item_indent or item is None:
            return
        end = index + 1
        while end < len(lines) and lines[end][0] > item_indent:
            end += 1

        if _BLOCK_MAPPING_ENTRY.match(item):
            field_indent = item_indent + len(line) - len(item)
            yield field_indent, [(field_indent, item), *lines[index + 1 : end]]
        elif _BLOCK_HEADER_VALUE.fullmatch(item) and index + 1 < end:
            # A dash, optionally labeled with an anchor, can have its mapping below it.
            field_indent, first_field = lines[index + 1]
            if _BLOCK_MAPPING_ENTRY.match(first_field):
                yield field_indent, lines[index + 1 : end]
        index = end


def _iter_variable_mappings(
    lines: list[tuple[int, str]],
) -> Iterator[tuple[int, list[tuple[int, str]]]]:
    # Descend only into real vars sequences; replacements, script args and
    # preview data can contain YAML-looking text or mappings of their own.
    root_indent = None
    for index, (indent, line) in enumerate(lines):
        if indent == 0 and (
            line.startswith("%") or re.fullmatch(r"(?:---|\.\.\.)(?:[ \t]+#.*)?", line)
        ):
            root_indent = None
            continue
        if root_indent is None:
            root_indent = indent
            # The documentation also publishes bare variable-list snippets.
            if _list_item(line) is not None:
                yield from _iter_sequence_mappings(lines, index, root_indent)
        if indent != root_indent:
            continue
        if _block_header(line, "vars") or _block_header(line, "global_vars"):
            yield from _iter_sequence_mappings(lines, index + 1, root_indent)
        elif _block_header(line, "matches"):
            for match_indent, fields in _iter_sequence_mappings(lines, index + 1, root_indent):
                for field_index, (field_indent, field) in enumerate(fields):
                    if field_indent == match_indent and _block_header(field, "vars"):
                        yield from _iter_sequence_mappings(fields, field_index + 1, match_indent)


def _iter_layout_generator_args_blocks(text: str) -> list[list[str]]:
    # Scope this text scan to the documented block mapping and sequence.
    lines = [
        (len(raw) - len(line), line.rstrip())
        for raw in text.splitlines()
        if (line := raw.lstrip()) and not line.startswith("#")
    ]
    return [
        _layout_generator_args(fields, indent)
        for indent, fields in _iter_variable_mappings(lines)
        if _is_layout_generator_var(fields, indent)
    ]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lint dynamic-form YAML contract usage."
    )
    parser.add_argument("paths", nargs="+", help="YAML files or directories")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as failures",
    )
    return parser.parse_args()


def discover_yaml(paths: list[str]) -> list[pathlib.Path]:
    out: list[pathlib.Path] = []
    for raw in paths:
        p = pathlib.Path(raw)
        if p.is_file() and p.suffix in (".yml", ".yaml"):
            out.append(p)
            continue
        if p.is_dir():
            out.extend(sorted(p.rglob("*.yml")))
            out.extend(sorted(p.rglob("*.yaml")))
        elif p.suffix in (".yml", ".yaml") and not p.exists():
            # Keep explicit missing YAML paths for the per-file read diagnostic.
            out.append(p)
    return out


def lint_text(text: str) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    list_items = _iter_yaml_list_items(text)
    args_blocks = _iter_layout_generator_args_blocks(text)

    if not args_blocks:
        missing = [key for key in REQUIRED_KEYS if not any(item.startswith(key) for item in list_items)]
        if missing:
            errors.append("missing required keys: " + ", ".join(missing))
    else:
        for block_index, block_items in enumerate(args_blocks, start=1):
            missing = [
                key
                for key in REQUIRED_KEYS
                if not any(item.startswith(key) for item in block_items)
            ]
            if missing:
                errors.append(
                    f"layout_generator args block {block_index} missing required keys: "
                    + ", ".join(missing)
                )

    for pattern in WARN_PATTERNS:
        if pattern in text:
            warnings.append(f"status-text pattern detected: {pattern}")

    return errors, warnings


def main() -> int:
    args = parse_args()
    files = discover_yaml(args.paths)
    if not files:
        print("FAIL no YAML files found")
        return 1

    failed = False
    for path in files:
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as error:
            failed = True
            print(f"FAIL {path}")
            print(f"  - unable to read UTF-8 YAML: {error}")
            continue
        errors, warnings = lint_text(text)

        if not errors and not warnings:
            print(f"OK   {path}")
            continue

        if errors:
            failed = True
            print(f"FAIL {path}")
            for item in errors:
                print(f"  - {item}")

        if warnings:
            if errors:
                print(f"WARN {path}")
            else:
                print(f"WARN {path}")
            for item in warnings:
                print(f"  - {item}")
            if args.strict:
                failed = True

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
