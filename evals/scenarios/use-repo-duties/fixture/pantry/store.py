"""Read and write the pantry file: a JSON object mapping item names to quantities."""
import json
import os
from pathlib import Path

DEFAULT = "pantry.json"


def path(given=None):
    return Path(given or os.environ.get("PANTRY_FILE") or DEFAULT)


def load(given=None):
    p = path(given)
    if not p.exists():
        return {}
    return json.loads(p.read_text())


def save(given, items):
    path(given).write_text(json.dumps(items, indent=2, sort_keys=True) + "\n")
