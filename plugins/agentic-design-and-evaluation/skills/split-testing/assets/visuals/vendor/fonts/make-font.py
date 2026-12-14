#!/usr/bin/env python3
"""Rebuild vendor/fonts/av-sans.woff2, the typeface every report embeds.

The source is Adwaita Sans (the GNOME adwaita-fonts project,
https://gitlab.gnome.org/GNOME/adwaita-fonts), itself derived from Inter
(https://github.com/rsms/inter) and licensed under the SIL Open Font License
1.1 (LICENSE beside this script). This script keeps the roman variable font's
optical-size axis (14-32) and a 400-700 weight range, the glyphs Latin text and
report notation need, and the OpenType features the views use (tabular and
proportional figures, slashed zero, case-sensitive forms, fractions). Every
other character falls back to the reader's system fonts, so any script still
renders. The output is deterministic for a given source and fontTools version.

  python3 -I make-font.py SOURCE.ttf

Rebuilding needs fontTools with brotli. Producing a report never runs this script.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

HERE = Path(__file__).resolve().parent
UNICODES = (
    "U+0020-007E,U+00A0-00FF,U+0131,U+0152-0153,U+02C6,U+02DA,U+02DC,"
    "U+2009,U+200A,U+2010-2027,U+2030,U+2032-2033,U+2039-203A,U+2044,U+20AC,U+2122,"
    "U+2190-2193,U+2196-2199,U+21A9,U+2212,U+2215,U+2248,U+2260,U+2264-2265,"
    "U+2022,U+25CF,U+25CB,U+25B2,U+25BC,U+2713,U+2715,U+FFFD"
)
FEATURES = ["kern", "liga", "calt", "ccmp", "locl", "mark", "mkmk", "tnum", "pnum", "zero", "case", "frac", "numr", "dnom", "ss01", "cv11"]
AXES = {"opsz": (14, 32), "wght": (400, 700)}


def build(source: Path) -> bytes:
    font = TTFont(source, lazy=False, recalcTimestamp=False)
    modified = font["head"].modified
    options = subset.Options()
    options.layout_features = FEATURES
    options.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]  # keep the copyright and license records
    options.notdef_outline = True
    options.hinting = False
    subsetter = subset.Subsetter(options=options)
    subsetter.populate(unicodes=subset.parse_unicodes(UNICODES))
    subsetter.subset(font)
    font = instancer.instantiateVariableFont(font, AXES, updateFontNames=False)
    # The source's own timestamp, so the same source always gives the same bytes.
    font.recalcTimestamp = False
    font["head"].modified = modified
    buffer = io.BytesIO()
    font.flavor = "woff2"
    font.save(buffer, reorderTables=True)
    return buffer.getvalue()


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("source", type=Path, help="AdwaitaSans-Regular.ttf (roman variable font)")
    args = parser.parse_args()
    target = HERE / "av-sans.woff2"
    if target.exists() and target.samefile(args.source):
        parser.error("supply the original Adwaita Sans font")
    data = build(args.source)
    record = {
        "file": target.name,
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "source": {"name": args.source.name, "sha256": hashlib.sha256(args.source.read_bytes()).hexdigest()},
        "axes": {k: list(v) for k, v in AXES.items()},
        "unicodes": UNICODES,
        "features": FEATURES,
    }
    target.write_bytes(data)
    (HERE / "integrity.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {target} ({len(data)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
