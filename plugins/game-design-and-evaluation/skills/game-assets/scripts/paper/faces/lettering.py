#!/usr/bin/env python3
"""Draws the letters of hand.ttf, once, by whoever maintains them. Nothing here runs it. It needs fontTools, OpenCV and potrace.

    python3 lettering.py

Every letter is written down as the way a pen goes, in heights of a capital from the line it stands on. They're all capitals, as in a comic. A small letter is a capital that was
drawn a second time and came out a little different, so that two of a kind that meet don't look typed.
"""
from pathlib import Path
import random
import re
import subprocess
import tempfile
import unicodedata

import cv2
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import newTable
from fontTools.ttLib.tables._k_e_r_n import KernTable_format_0
import numpy as np

EM, CAPITAL = 1000, 700  # units of the font, and how many of them a capital is high
PEN = 0.134  # how thick a stroke is, in heights of a capital
BIG = 900  # dots that a capital is high while it's traced
LEAN = 0.075  # how far the top of a letter leans forward

# A stroke that begins with ~ is a curve through its places, one that ends with ~ closes. Any other goes straight from place to place.
LETTERS = {
    "A": ["0,0 .34,1 .42,1 .74,0", ".15,.33 .60,.35"],
    "B": [".05,.98 .04,0", "~.05,.98 .33,.99 .51,.80 .39,.58 .06,.54", "~.06,.54 .42,.55 .61,.30 .44,.05 .04,.01"],
    "C": ["~.63,.83 .47,.98 .24,.94 .06,.66 .05,.33 .20,.06 .43,.01 .64,.15"],
    "D": [".05,.98 .04,0", "~.05,.98 .34,.97 .60,.78 .67,.49 .55,.18 .32,.03 .04,.01"],
    "E": [".57,.98 .05,.99 .04,.01 .59,.02", ".05,.52 .47,.53"],
    "F": [".58,.98 .05,.99 .04,0", ".05,.51 .47,.52"],
    "G": ["~.64,.84 .47,.98 .24,.94 .06,.66 .05,.33 .20,.06 .43,.01 .62,.13", ".62,.13 .63,.43 .38,.43"],
    "H": [".05,1 .04,0", ".64,1 .63,0", ".05,.50 .63,.52"],
    "I": [".05,1 .04,0"],
    "J": ["~.48,1 .49,.55 .47,.22 .33,.02 .14,.04 .02,.22"],
    "K": [".05,1 .04,0", ".58,.99 .08,.46", ".21,.60 .62,.01"],
    "L": [".05,1 .04,.02 .54,.02"],
    "M": [".02,0 .13,.98 .43,.32 .73,.98 .85,0"],
    "N": [".04,0 .06,.98 .61,.03 .63,1"],
    "O": ["~.36,.99 .13,.86 .03,.50 .13,.13 .36,.01 .60,.13 .70,.50 .60,.86 ~"],
    "P": [".05,.98 .04,0", "~.05,.98 .38,.99 .56,.75 .42,.49 .05,.44"],
    "Q": ["~.36,.99 .13,.86 .03,.50 .13,.13 .36,.01 .60,.13 .70,.50 .60,.86 ~", ".43,.27 .74,-.07"],
    "R": [".05,.98 .04,0", "~.05,.98 .38,.99 .55,.76 .41,.52 .05,.47", ".28,.48 .62,.01"],
    "S": ["~.56,.86 .38,.99 .15,.93 .07,.74 .21,.57 .43,.46 .57,.26 .45,.05 .22,.01 .03,.14"],
    "T": [".01,.98 .66,.99", ".34,.98 .33,0"],
    "U": ["~.05,1 .04,.55 .07,.20 .23,.02 .43,.02 .59,.18 .64,.55 .65,1"],
    "V": [".01,1 .32,.02 .68,1"],
    "W": [".01,1 .22,.02 .47,.72 .72,.02 .95,1"],
    "X": [".03,1 .63,0", ".61,1 .01,0"],
    "Y": [".01,1 .32,.47 .65,1", ".32,.47 .31,0"],
    "Z": [".05,.98 .60,.98 .03,.02 .63,.02"],
    "0": ["~.31,.99 .11,.86 .03,.50 .11,.13 .31,.01 .51,.13 .60,.50 .51,.86 ~"],
    "1": [".03,.78 .23,.98 .22,0"],
    "2": ["~.05,.79 .17,.96 .38,.97 .51,.79 .43,.52 .03,.02", ".03,.02 .57,.02"],
    "3": ["~.07,.89 .26,.99 .46,.90 .47,.68 .21,.54", "~.21,.54 .49,.45 .55,.22 .40,.03 .19,.01 .02,.13"],
    "4": [".42,0 .43,.98 .02,.31 .61,.32"],
    "5": [".52,.98 .13,.98 .09,.57", "~.09,.57 .33,.63 .54,.47 .53,.19 .34,.02 .15,.02 .01,.13"],
    "6": ["~.49,.97 .22,.80 .06,.48 .06,.18 .23,.01 .44,.07 .53,.27 .43,.49 .23,.52 .06,.32"],
    "7": [".02,.98 .55,.98 .21,0"],
    "8": ["~.29,.55 .10,.69 .11,.90 .29,.99 .48,.90 .48,.69 .29,.55 .06,.39 .05,.14 .29,.01 .53,.14 .52,.39 ~"],
    "9": ["~.05,.03 .32,.20 .48,.52 .48,.82 .31,.99 .10,.93 .01,.73 .11,.51 .31,.48 .48,.68"],
    ".": [".04,.02 .05,.02"], ",": [".09,.05 .03,-.15"], ":": [".04,.16 .05,.16", ".05,.62 .06,.62"], ";": [".05,.62 .06,.62", ".09,.13 .03,-.08"],
    "!": [".08,1 .06,.33", ".05,.02 .06,.02"], "?": ["~.04,.82 .17,.98 .38,.97 .49,.79 .38,.60 .25,.48 .23,.31", ".22,.02 .23,.02"],
    "'": [".07,1.02 .04,.74"], '"': [".07,1.02 .04,.74", ".26,1.02 .23,.74"], "’": [".10,1.02 .03,.74"], "‘": [".03,1.02 .09,.74"], "”": [".10,1.02 .03,.74", ".29,1.02 .22,.74"],
    "“": [".03,1.02 .09,.74", ".22,1.02 .28,.74"], "‚": [".09,.05 .03,-.15"], "„": [".09,.05 .03,-.15", ".28,.05 .22,-.15"], "-": [".04,.45 .32,.46"], "–": [".04,.45 .52,.46"],
    "—": [".04,.45 .82,.46"], "−": [".04,.45 .50,.45"], "_": ["0,-.12 .62,-.12"], "(": ["~.25,1.06 .08,.75 .04,.42 .11,.08 .26,-.16"], ")": ["~.03,1.06 .20,.75 .24,.42 .17,.08 .02,-.16"],
    "[": [".24,1.04 .05,1.04 .04,-.12 .24,-.12"], "]": [".02,1.04 .21,1.04 .20,-.12 .01,-.12"], "/": ["0,-.08 .42,1.04"], "\\": ["0,1.04 .42,-.08"], "|": [".04,1.08 .04,-.16"],
    "+": [".04,.44 .54,.45", ".29,.70 .28,.19"], "=": [".04,.58 .50,.59", ".04,.31 .50,.32"], "×": [".06,.66 .46,.23", ".45,.67 .05,.22"], "÷": [".04,.44 .54,.45", ".28,.72 .29,.72", ".28,.16 .29,.16"],
    "<": [".50,.74 .05,.44 .50,.14"], ">": [".05,.74 .50,.44 .05,.14"], "≤": [".50,.80 .05,.53 .50,.27", ".05,.04 .50,.05"], "≥": [".05,.80 .50,.53 .05,.27", ".05,.04 .50,.05"],
    "≈": ["~.03,.54 .15,.63 .33,.52 .47,.61", "~.03,.29 .15,.38 .33,.27 .47,.36"], "≠": [".04,.58 .50,.59", ".04,.31 .50,.32", ".40,.80 .14,.10"], "~": ["~.03,.42 .15,.52 .33,.40 .47,.50"],
    "%": ["~.17,.98 .05,.90 .05,.72 .17,.63 .29,.72 .29,.90 ~", ".62,1 .16,0", "~.62,.37 .50,.28 .50,.10 .62,.01 .74,.10 .74,.28 ~"],
    "#": [".22,.92 .13,.08", ".50,.92 .41,.08", ".05,.65 .60,.66", ".02,.34 .57,.35"], "*": [".21,1 .20,.56", ".03,.90 .38,.66", ".38,.90 .03,.66"],
    "&": ["~.66,.02 .42,.32 .15,.72 .20,.95 .38,.97 .46,.80 .32,.60 .08,.38 .06,.13 .24,.01 .46,.10 .63,.42"], "·": [".04,.44 .05,.44"], "•": [".08,.44 .12,.44"], "…": [".04,.02 .05,.02", ".28,.02 .29,.02", ".52,.02 .53,.02"],
    "°": ["~.17,1.0 .06,.93 .06,.77 .17,.70 .28,.77 .28,.93 ~"], "€": ["~.62,.85 .46,.98 .25,.92 .12,.64 .12,.34 .25,.07 .46,.01 .62,.13", ".01,.59 .45,.60", ".01,.39 .42,.40"],
    "$": ["~.55,.82 .38,.93 .15,.88 .08,.71 .21,.57 .43,.45 .56,.28 .45,.10 .22,.06 .03,.17", ".33,1.08 .28,-.08"], "£": ["~.54,.82 .42,.98 .25,.93 .19,.72 .20,.40 .05,.03", ".05,.03 .57,.02", ".04,.46 .44,.47"],
    "¥": [".01,1 .32,.47 .65,1", ".32,.47 .31,0", ".08,.40 .56,.41", ".08,.20 .56,.21"], "@": ["~.55,.62 .40,.70 .27,.55 .28,.33 .42,.29 .56,.45 .58,.66 .57,.36 .70,.30 .82,.50 .74,.80 .48,.97 .18,.84 .03,.50 .14,.14 .44,-.02 .72,.08"],
    "→": [".02,.45 .74,.46", ".50,.70 .75,.46 .50,.21"], "←": [".74,.45 .02,.46", ".26,.70 .01,.46 .26,.21"], "↑": [".28,.02 .28,.92", ".03,.66 .28,.93 .53,.66"], "↓": [".28,.98 .28,.06", ".03,.32 .28,.05 .53,.32"],
    "Æ": [".62,.98 .92,.98", "0,0 .40,.98 .62,.98 .60,.02 .94,.02", ".18,.36 .60,.37", ".61,.53 .86,.54"], "Œ": ["~.62,.96 .36,.99 .12,.84 .03,.50 .13,.13 .36,.01 .60,.03", "1.08,.98 .62,.98 .60,.02 1.10,.02", ".61,.52 .98,.53"],
    "Ø": ["~.36,.99 .13,.86 .03,.50 .13,.13 .36,.01 .60,.13 .70,.50 .60,.86 ~", ".02,-.04 .72,1.04"], "ß": [".05,.0 .05,.70", "~.05,.70 .16,.97 .40,.97 .49,.76 .30,.55 .52,.38 .55,.14 .38,.0 .24,.05"],
    "Þ": [".05,1 .04,0", "~.05,.80 .38,.80 .55,.58 .41,.33 .05,.27"], "Ð": [".09,.98 .08,0", "~.09,.98 .38,.97 .64,.78 .71,.49 .59,.18 .36,.03 .08,.01", "0,.50 .34,.51"], "Ł": [".10,1 .09,.02 .59,.02", "0,.36 .34,.60"],
    "Đ": [".09,.98 .08,0", "~.09,.98 .38,.97 .64,.78 .71,.49 .59,.18 .36,.03 .08,.01", "0,.50 .34,.51"],
}
MARKS = {  # over a letter or under it, from the middle of its top or of its foot
    "̀": ["-.16,.26 .06,.12"], "́": [".16,.26 -.06,.12"], "̂": ["-.17,.12 0,.27 .17,.12"], "̃": ["~-.20,.14 -.08,.24 .08,.15 .20,.25"], "̈": ["-.13,.19 -.12,.19", ".13,.19 .14,.19"],
    "̊": ["~0,.33 -.10,.26 -.10,.16 0,.09 .10,.16 .10,.26 ~"], "̄": ["-.17,.18 .17,.19"], "̆": ["~-.17,.28 -.09,.15 .09,.15 .17,.28"], "̇": ["0,.19 .01,.19"], "̋": [".03,.27 -.12,.12", ".24,.27 .09,.12"],
    "̌": ["-.17,.27 0,.12 .17,.27"], "̧": ["~.03,-.06 .10,-.14 .03,-.24 -.08,-.22"], "̨": ["~.10,-.05 .02,-.14 .06,-.24 .16,-.22"], "̦": [".04,-.12 -.02,-.26"],
}
CLOSE = {"AT": -.13, "TA": -.13, "AV": -.12, "VA": -.12, "AY": -.12, "YA": -.12, "AW": -.07, "WA": -.07, "LT": -.14, "LY": -.14, "LV": -.12, "PA": -.12, "FA": -.12, "TO": -.05, "OT": -.05, "TJ": -.10, "RT": -.04,
         "RY": -.05, "KO": -.05, "TE": -.02, "LO": -.03, "YO": -.06, "OY": -.06, "OA": -.04, "AO": -.03, "DA": -.03, "T.": -.13, "Y.": -.13, "V.": -.13, "P.": -.15, "F.": -.13, "T,": -.13, "Y,": -.13, "L'": -.14, "L’": -.14}


def way(stroke):
    """The places a pen goes through, close together."""
    parts = stroke.split()
    curve, closed = parts[0].startswith("~"), parts[-1] == "~"
    at = np.array([[float(v) for v in part.lstrip("~").split(",")] for part in parts[: -1 if closed else None]])
    if not curve:
        return np.concatenate([a + (b - a) * np.linspace(0, 1, 160)[:, None] for a, b in zip(at, at[1:])])
    n, out = len(at), []
    pick = (lambda i: at[i % n]) if closed else (lambda i: at[min(max(i, 0), n - 1)])
    for i in range(n if closed else n - 1):
        a, b, c, d = (pick(i + k) for k in (-1, 0, 1, 2))
        t = np.linspace(0, 1, 90)[:, None]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3))
    return np.concatenate(out)


def shaken(stroke, much, make):
    """The same stroke by a hand that isn't a machine."""
    return re.sub(r"(-?[\d.]+),(-?[\d.]+)", lambda m: f"{float(m[1]) + make.uniform(-much, much):.4f},{float(m[2]) + make.uniform(-much, much):.4f}", stroke)


def inked(strokes):
    """The strokes in ink, as a black shape: rounder at its ends than in its middle, and a touch heavier on the way down."""
    left, foot, wide, tall = -0.4, -0.55, 2.2, 2.2
    sheet = np.zeros((int(tall * BIG), int(wide * BIG)), np.uint8)
    for stroke in strokes:
        path = way(stroke)
        path = path + np.stack([path[:, 1] * LEAN, 0 * path[:, 1]], 1)
        steps = np.gradient(path, axis=0)
        long = np.maximum(np.hypot(*steps.T), 1e-6)
        thick = PEN / 2 * (1 + 0.11 * np.abs(steps[:, 1] / long) - 0.04)
        for (x, y), r in zip(path, thick):
            cv2.circle(sheet, (round((x - left) * BIG * 16), round((tall + foot - y) * BIG * 16)), round(r * BIG * 16), 255, -1, cv2.LINE_8, 4)
    return (cv2.GaussianBlur(sheet, (0, 0), 9) > 127).astype(np.uint8), left, foot  # a dot more or less along an edge would be a corner in the outline


def traced(sheet, left, foot, folder):
    """The outline of a black shape as curves, in units of the font."""
    picture = Path(folder, "letter.pbm")
    tall, wide = sheet.shape
    picture.write_bytes(b"P4\n%d %d\n" % (wide, tall) + np.packbits(sheet > 0, axis=1).tobytes())
    subprocess.run(["potrace", "-s", "--flat", "-a", "1.3", "-O", "5", "-t", "50", "-o", picture.with_suffix(".svg"), picture], check=True)
    text = picture.with_suffix(".svg").read_text(encoding="utf-8")
    scale = [float(v) for v in re.search(r"scale\(([-\d.]+),([-\d.]+)\)", text).groups()]
    size = CAPITAL / BIG
    put = lambda x, y: ((x * scale[0] + left * BIG) * size, (y * -scale[1] + foot * BIG) * size)
    pen = TTGlyphPen(None)
    curves = Cu2QuPen(pen, 3.0, reverse_direction=True)
    for path in re.findall(r' d="([^"]+)"', text):
        x = y = 0.0
        for order, values in re.findall(r"([MmLlCcz])([^MmLlCcz]*)", path):
            v = [float(one) for one in re.findall(r"-?[\d.]+", values)]
            if order in "Mm":
                x, y = (v[0], v[1]) if order == "M" else (x + v[0], y + v[1])
                curves.moveTo(put(x, y))
                order, v = "Ll"[order == "m"], v[2:]
            if order in "Ll":
                for i in range(0, len(v), 2):
                    x, y = (v[i], v[i + 1]) if order == "L" else (x + v[i], y + v[i + 1])
                    curves.lineTo(put(x, y))
            elif order in "Cc":
                for i in range(0, len(v), 6):
                    six = [(v[i + k] + (x if order == "c" else 0), v[i + k + 1] + (y if order == "c" else 0)) for k in (0, 2, 4)]
                    curves.curveTo(*(put(*one) for one in six))
                    x, y = six[2]
            elif order == "z":
                curves.closePath()
    return pen.glyph()


def everything():
    """{character: its strokes}, and {accented character: (the letter, the mark, how far that goes across and up)}."""
    make, out, joined = random.Random(11), dict(LETTERS), {}
    for one in LETTERS:
        small = one.lower()
        if small != one and len(small) == 1 and small not in out:
            out[small] = [shaken(stroke, 0.017, make) for stroke in LETTERS[one]]
    out["ı"], out["ẞ"] = out["i"], out["ß"]
    for one in map(chr, [*range(0xC0, 0x180), 0x218, 0x219, 0x21A, 0x21B]):
        parts = unicodedata.normalize("NFD", one)
        if one not in out and len(parts) == 2 and parts[0] in out and parts[1] in MARKS:
            across = np.concatenate([way(stroke) for stroke in out[parts[0]]])[:, 0]
            over = parts[1] < "\u0320"
            joined[one] = parts[0], parts[1], (across.min() + across.max()) / 2 + LEAN * over, float(over)
    return out, joined


def main():
    strokes, joined = everything()
    name = lambda one: f"uni{ord(one):04X}"
    glyphs, wide = {".notdef": TTGlyphPen(None).glyph(), "space": TTGlyphPen(None).glyph()}, {".notdef": 400, "space": 270}
    with tempfile.TemporaryDirectory() as folder:
        for one, some in {**strokes, **MARKS}.items():
            glyph = traced(*inked(some), folder)
            glyphs[name(one)] = glyph
            across = np.concatenate([way(stroke) for stroke in some])[:, 0]
            wide[name(one)] = 0 if one in MARKS else round((max(across.max(), 0.1) + PEN * 1.42) * CAPITAL)
    shift = round(PEN * 0.71 * CAPITAL)
    for glyph in glyphs.values():
        if glyph.numberOfContours > 0:
            glyph.coordinates.translate((shift, 0))
            glyph.coordinates.toInt()
    for one, (letter, mark, across, up) in joined.items():
        pen = TTGlyphPen(glyphs)
        pen.addComponent(name(letter), (1, 0, 0, 1, 0, 0))
        pen.addComponent(name(mark), (1, 0, 0, 1, round(across * CAPITAL), round(up * CAPITAL)))
        glyphs[name(one)], wide[name(one)] = pen.glyph(), wide[name(letter)]
    font = FontBuilder(EM, isTTF=True)
    font.setupGlyphOrder(list(glyphs))
    font.setupCharacterMap({32: "space", 0xA0: "space", 0x2009: "space", 0x202F: "space", **{ord(one): name(one) for one in [*strokes, *joined]}})
    font.setupGlyf(glyphs)
    font.setupHorizontalMetrics({one: (width, getattr(font.font["glyf"][one], "xMin", 0)) for one, width in wide.items()})
    font.setupHorizontalHeader(ascent=880, descent=-220)
    font.setupNameTable(dict(familyName="Show Hand", styleName="Regular", copyright="Drawn for show.py. The same license as the rest of these commands"))
    font.setupOS2(sTypoAscender=880, sTypoDescender=-220, usWinAscent=1000, usWinDescent=300, sCapHeight=CAPITAL)
    font.setupPost()
    near = {}
    for pair, by in CLOSE.items():
        for a in {pair[0], pair[0].lower()}:
            for b in {pair[1], pair[1].lower()}:
                near[name(a), name(b)] = round(by * CAPITAL)
    plain = KernTable_format_0()
    plain.version, plain.coverage, plain.tupleIndex, plain.kernTable, plain.apple = 0, 1, None, near, False
    font.font["kern"] = newTable("kern")
    font.font["kern"].version, font.font["kern"].kernTables = 0, [plain]
    out = Path(__file__).with_name("hand.ttf")
    font.save(out)
    print(out.name, out.stat().st_size, "bytes,", len(strokes) + len(joined), "letters")


if __name__ == "__main__":
    main()
