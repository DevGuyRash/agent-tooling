#!/usr/bin/env python3
"""Makes the faces in this folder smaller from the originals, once, by whoever maintains them. Nothing here runs it, and it needs fontTools.

    python3 subset.py serif=NotoSerifDisplay-Medium.ttf black=RedHatDisplay-Black.woff2 bold=RedHatDisplay-Bold.woff2 text=RedHatText-Regular.woff2 strong=RedHatText-Medium.woff2
    python3 subset.py map=texgyrepagella-regular.otf mapitalic=texgyrepagella-italic.otf mapbold=texgyrepagella-bold.otf lead=texgyreadventor-bold.otf typed=lmmonolt10-regular.otf
    python3 subset.py cast=Cairo-ExtraBlack.ttf box=Cairo-SemiBold.ttf

Each keeps the letters of the languages that write in Latin, and serif the Greek and Cyrillic ones too, which stand in for the others. A face that only one look wears keeps fewer. How letters close up to each
other is written a second time, as the plain table that type.py reads. Browsers go on reading the original one.
"""
from pathlib import Path
import sys

from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables._k_e_r_n import KernTable_format_0

LATIN = [*range(0x20, 0x7F), *range(0xA0, 0x180), 0x18F, 0x259, *range(0x218, 0x21C), 0x237, *range(0x2B0, 0x2DE), *range(0x1E80, 0x1E86), 0x1E9E, *range(0x1EA0, 0x1EFA)]
SIGNS = [0x2009, 0x200A, 0x2010, 0x2011, 0x2012, 0x2013, 0x2014, 0x2018, 0x2019, 0x201A, 0x201C, 0x201D, 0x201E, 0x2020, 0x2022, 0x2026, 0x202F, 0x2030, 0x2032, 0x2033, 0x2039, 0x203A, 0x2044,
         0x20A9, 0x20AC, 0x20B9, 0x20BD, 0x2116, 0x2122, 0x2190, 0x2191, 0x2192, 0x2193, 0x2212, 0x2215, 0x221E, 0x2248, 0x2260, 0x2264, 0x2265]
EVERYWHERE = "serif", "black", "bold", "text", "strong"  # what most looks are set in
FEWER = [code for code in LATIN if code < 0x180]
OTHERS = [*range(0x370, 0x400), *range(0x400, 0x460), 0x490, 0x491]
CLOSE_UP = [*range(0x21, 0x7F), *range(0xC0, 0x100), 0x2013, 0x2018, 0x2019, 0x201C, 0x201D]  # the pairs worth writing down twice


def pairs(font, names):
    """How far each pair of letters closes up, out of the table browsers read."""
    table, found = font["GPOS"].table, {}
    wanted = {i for record in table.FeatureList.FeatureRecord if record.FeatureTag == "kern" for i in record.Feature.LookupListIndex}
    for i in sorted(wanted):
        for sub in table.LookupList.Lookup[i].SubTable:
            sub = getattr(sub, "ExtSubTable", sub)
            if sub.LookupType != 2:
                continue
            covered = [name for name in sub.Coverage.glyphs if name in names]
            if sub.Format == 1:
                rows = dict(zip(sub.Coverage.glyphs, sub.PairSet))
                here = {(left, one.SecondGlyph): one.Value1 for left in covered for one in rows[left].PairValueRecord if one.SecondGlyph in names}
            else:
                first, second = sub.ClassDef1.classDefs, sub.ClassDef2.classDefs
                here = {(left, right): sub.Class1Record[first.get(left, 0)].Class2Record[second.get(right, 0)].Value1 for left in covered for right in names}
            for pair, value in here.items():
                found.setdefault(pair, getattr(value, "XAdvance", 0) or 0)  # the first table that knows a pair decides
    return {pair: by for pair, by in found.items() if by}


def turned(font):
    """The curves of a PostScript font as the ones a TrueType font has, which type.py reads. They come out within a thousandth of the size."""
    drawn, shapes, order = font.getGlyphSet(), {}, font.getGlyphOrder()
    for one in order:
        pen = TTGlyphPen(drawn)
        drawn[one].draw(Cu2QuPen(pen, font["head"].unitsPerEm / 1000, reverse_direction=True))
        shapes[one] = pen.glyph()
    font["loca"], font["glyf"] = newTable("loca"), newTable("glyf")
    font["glyf"].glyphOrder, font["glyf"].glyphs = order, shapes
    font["maxp"].tableVersion, font.sfntVersion = 0x00010000, "\0\1\0\0"
    for value in ("maxZones", "maxTwilightPoints", "maxStorage", "maxFunctionDefs", "maxInstructionDefs", "maxStackElements", "maxSizeOfInstructions", "maxComponentElements"):
        setattr(font["maxp"], value, int(value == "maxZones"))
    font["post"].formatType, font["post"].extraNames, font["post"].mapping = 2.0, [], {}
    del font["CFF "]


def renamed(font, name):
    """Gives a font of the TeX users groups a name of its own, as their licence asks once it's changed, and has it say what was changed and where the original is, as it demands."""
    names = font["name"]
    whose, was, version = names.getDebugName(0).split(" This work")[0], names.getDebugName(16), names.getDebugName(5).split(";")[0].removeprefix("Version ")
    where = "lm" if was.startswith("Latin") else "tex-gyre"
    own = f"Show {name.title()}"
    names.names = []
    for i, text in {0: f"{whose} Changed from {was} {version}, which is at https://ctan.org/pkg/{where}: fewer letters, their curves in another form, and a plain table of how pairs of letters close up. "
                       "Those who made the original have nothing to do with this one.",
                    1: own, 2: "Regular", 3: f"{own} {version}", 4: own, 5: f"Version {version}", 6: own.replace(" ", ""), 13: "GUST Font License 1.0, which is the LaTeX Project Public License 1.3c or later",
                    14: "https://ctan.org/license/gfl"}.items():
        names.setName(text, i, 3, 1, 0x409)


for given in sys.argv[1:]:
    name, source = given.split("=", 1)
    font = TTFont(source)
    options = Options(layout_features=["kern", "liga", "locl", "ccmp", "mark"], hinting=False, notdef_outline=True, name_IDs=["*"], drop_tables=["DSIG", "GDEF"] * 0)
    options.flavor = None
    cut = Subsetter(options)
    cut.populate(unicodes=(LATIN if name in EVERYWHERE else FEWER) + SIGNS + (OTHERS if name == "serif" else []))
    cut.subset(font)
    if "glyf" not in font:
        turned(font)
    letters = font.getBestCmap()
    near = pairs(font, {letters[code] for code in CLOSE_UP if code in letters})
    kept = dict(sorted(near.items(), key=lambda item: -abs(item[1]))[:10000])
    plain = KernTable_format_0()
    plain.version, plain.coverage, plain.tupleIndex, plain.kernTable, plain.apple = 0, 1, None, kept, False
    font["kern"] = newTable("kern")
    font["kern"].version, font["kern"].kernTables = 0, [plain]
    if "TeX" in (font["name"].getDebugName(0) or ""):
        renamed(font, name)
    if name not in EVERYWHERE and kept:
        del font["GPOS"]  # a browser reads the plain table where there's no other
    font.flavor = None
    out = Path(__file__).with_name(f"{name}.ttf")
    font.save(out)
    print(out.name, out.stat().st_size, "bytes,", len(letters), "letters,", len(kept), "of", len(near), "pairs")
