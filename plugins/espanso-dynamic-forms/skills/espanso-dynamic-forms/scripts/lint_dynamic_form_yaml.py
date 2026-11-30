#!/usr/bin/env python3
"""Lint Espanso YAML for dynamic-form contract and anti-patterns."""

from __future__ import annotations

import argparse
import pathlib
import re

REQUIRED_KEYS = (
    "ESPANSO_FORM_OPERATION=",
    "ESPANSO_FORM_PROVIDER=",
)

WARN_PATTERNS = (
    "Copied to clipboard",
    "copied result to clipboard",
)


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
    return value is not None and re.fullmatch(
        r"(?:&[^\s,\[\]{}]+(?:[ \t]+|$))?(?:#.*)?", value
    ) is not None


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


def _iter_layout_generator_args_blocks(text: str) -> list[list[str]]:
    # Scope this text scan to the documented block mapping and sequence.
    lines = [
        (len(raw) - len(line), line.rstrip())
        for raw in text.splitlines()
        if (line := raw.lstrip()) and not line.startswith("#")
    ]
    blocks: list[list[str]] = []
    index = 0
    while index < len(lines):
        indent, line = lines[index]
        index += 1
        item = _list_item(line)
        if not item:
            continue
        value = _mapping_value(item, "name")
        if value is not None:
            name = re.split(r"[ \t]+#", value, maxsplit=1)[0].rstrip()
            if name in ("layout_generator", "'layout_generator'", '"layout_generator"'):
                var_key_indent = indent + len(line) - len(item)
                end = index
                while end < len(lines) and lines[end][0] >= var_key_indent:
                    end += 1
                blocks.append(_layout_generator_args(lines[index:end], var_key_indent))
                index = end
    return blocks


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

    if not any(item.startswith("ESPANSO_FORM_FIELD_") for item in list_items):
        warnings.append("no ESPANSO_FORM_FIELD_<name> keys found")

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
        text = path.read_text(encoding="utf-8")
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
