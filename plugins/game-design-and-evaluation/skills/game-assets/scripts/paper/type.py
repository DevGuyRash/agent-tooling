"""Letters: how wide words are, where their lines break and what shape each letter has. Plain Python, so a page can be laid out before Blender starts.

A face is one of the .ttf files in faces/, or any other .ttf by its path. What a face has no letter for comes from the next one, and what none of them has is left to
Blender's own fonts, which hold nearly every script there is. Those are drawn when the page is painted, and until then a letter counts as wide as it usually is.
"""
from functools import lru_cache
from itertools import groupby
from pathlib import Path
import struct
import unicodedata

FACES = Path(__file__).with_name("faces")
NEXT = "serif"  # the face with the most letters


class Face:
    """One font file. Every length is in parts of the size it's set at."""

    def __init__(self, path):
        self.data = data = Path(path).read_bytes()
        many = struct.unpack_from(">H", data, 4)[0]
        self.tables = {}
        for i in range(many):
            tag, _, at, length = struct.unpack_from(">4sIII", data, 12 + 16 * i)
            self.tables[tag.decode("latin-1")] = at, length
        for need in ("head", "hhea", "hmtx", "maxp", "cmap", "loca", "glyf"):
            if need not in self.tables:
                raise ValueError(f"{path}: give a TrueType font (.ttf). This one has no {need} table")
        head, hhea = self.tables["head"][0], self.tables["hhea"][0]
        self.em, self.long = struct.unpack_from(">H", data, head + 18)[0], struct.unpack_from(">h", data, head + 50)[0]
        self.up, self.down = (value / self.em for value in struct.unpack_from(">hh", data, hhea + 4))
        self.wide = struct.unpack_from(">H", data, hhea + 34)[0]
        self.many = struct.unpack_from(">H", data, self.tables["maxp"][0] + 4)[0]
        self.letters, self.close = self._letters(), self._close()
        self.kept = {}
        self.capital = max((y for ring in self.shape(self.letters.get(72, 0)) for _, y, _ in ring), default=0.7)

    def _letters(self):
        """Which shape each character has."""
        data, start = self.data, self.tables["cmap"][0]
        found, best = {}, None
        for i in range(struct.unpack_from(">H", data, start + 2)[0]):
            at = start + struct.unpack_from(">HHI", data, start + 4 + 8 * i)[2]
            kind = struct.unpack_from(">H", data, at)[0]
            if kind in (4, 12) and (best is None or kind > best[0]):
                best = kind, at
        kind, at = best
        if kind == 12:
            for i in range(struct.unpack_from(">I", data, at + 12)[0]):
                first, last, shape = struct.unpack_from(">III", data, at + 16 + 12 * i)
                found.update((code, shape + code - first) for code in range(first, last + 1))
            return found
        half = struct.unpack_from(">H", data, at + 6)[0] // 2
        ends, begins, shifts = (struct.unpack_from(f">{half}H", data, at + 14 + extra) for extra in (0, 2 * half + 2, 4 * half + 2))
        table = at + 16 + 6 * half
        for i, (first, last, shift) in enumerate(zip(begins, ends, shifts)):
            far = struct.unpack_from(">H", data, table + 2 * i)[0]
            for code in range(first, min(last, 0xFFFE) + 1):
                shape = code if not far else struct.unpack_from(">H", data, table + 2 * i + far + 2 * (code - first))[0]
                if shape or not far:
                    found[code] = (shape + shift) & 0xFFFF
        return {code: shape for code, shape in found.items() if shape}

    def _close(self):
        """How much nearer two shapes stand than their widths say."""
        if "kern" not in self.tables:
            return {}
        data, at = self.data, self.tables["kern"][0] + 4
        many = struct.unpack_from(">H", data, at + 6)[0]
        return {(left, right): by / self.em for left, right, by in struct.iter_unpack(">HHh", data[at + 14 : at + 14 + 6 * many])}

    def advance(self, shape):
        at = self.tables["hmtx"][0] + 4 * min(shape, self.wide - 1)
        return struct.unpack_from(">H", self.data, at)[0] / self.em

    def shape(self, number):
        """The rings a letter is drawn with, each a list of (x, y, whether it lies on the line). Between two that don't, there's one halfway that does."""
        if number not in self.kept:
            self.kept[number] = self._shape(number)
        return self.kept[number]

    def _shape(self, number, deep=0):
        data, loca, glyf = self.data, self.tables["loca"][0], self.tables["glyf"][0]
        size = 4 if self.long else 2
        start, end = struct.unpack_from(">II" if self.long else ">HH", data, loca + size * number)
        start, end = (start, end) if self.long else (2 * start, 2 * end)
        if start == end or deep > 5:
            return []
        at = glyf + start
        rings = struct.unpack_from(">h", data, at)[0]
        at += 10
        if rings < 0:
            return self._joined(at, deep)
        ends = struct.unpack_from(f">{rings}H", data, at)
        at += 2 * rings
        at += 2 + struct.unpack_from(">H", data, at)[0]
        points = ends[-1] + 1 if ends else 0
        flags = []
        while len(flags) < points:
            flag = data[at]
            at += 1
            again = 1
            if flag & 8:
                again += data[at]
                at += 1
            flags += [flag] * again
        axes = []
        for short, same in ((2, 16), (4, 32)):
            values, value = [], 0
            for flag in flags[:points]:
                if flag & short:
                    value += data[at] if flag & same else -data[at]
                    at += 1
                elif not flag & same:
                    value += struct.unpack_from(">h", data, at)[0]
                    at += 2
                values.append(value / self.em)
            axes.append(values)
        dots = [(x, y, bool(flag & 1)) for x, y, flag in zip(*axes, flags)]
        return [dots[first:last] for first, last in zip([0, *(end + 1 for end in ends)], [end + 1 for end in ends])]

    def _joined(self, at, deep):
        """A letter put together from others, such as one with an accent."""
        data, rings = self.data, []
        while True:
            flags, number = struct.unpack_from(">HH", data, at)
            at += 4
            across, up = struct.unpack_from(">hh" if flags & 1 else ">bb", data, at)
            at += 4 if flags & 1 else 2
            a, b, c, d = 1.0, 0.0, 0.0, 1.0
            many = 1 if flags & 8 else 2 if flags & 64 else 4 if flags & 128 else 0
            if many:
                by = [value / 16384 for value in struct.unpack_from(f">{many}h", data, at)]
                at += 2 * many
                a, b, c, d = (by[0], 0.0, 0.0, by[0]) if many == 1 else (by[0], 0.0, 0.0, by[1]) if many == 2 else by
            across, up = (across / self.em, up / self.em) if flags & 2 else (0.0, 0.0)
            rings += [[(a * x + c * y + across, b * x + d * y + up, on) for x, y, on in ring] for ring in self._shape(number, deep + 1)]
            if not flags & 32:
                return rings


@lru_cache(maxsize=None)
def face(name):
    """A face by the name of its file in faces/, or by the path of another one."""
    path = FACES / f"{name}.ttf"
    return Face(path if path.is_file() else name)


class Letter:
    """One letter where it stands in a line: which face it comes from, or None where only Blender has it, and how far along it begins, in parts of the size."""

    __slots__ = "text", "face", "shape", "at", "wide"

    def __init__(self, text, face, shape, at, wide):
        self.text, self.face, self.shape, self.at, self.wide = text, face, shape, at, wide


def usual(text):
    """About how wide a letter is that none of these faces has."""
    if unicodedata.combining(text) or unicodedata.category(text) in ("Cf", "Mn", "Me"):
        return 0.0
    return 1.0 if unicodedata.east_asian_width(text) in "WF" else 0.46 if unicodedata.bidirectional(text) == "AL" else 0.6


@lru_cache(maxsize=4096)
def line(text, name, spread=0.0):
    """The letters of one line and how wide it is, in parts of the size. spread: how much further apart they stand than usual. Letters that only Blender has stay together as
    far as they follow each other, so that it can set them with their own spacing."""
    letters, at, before = [], 0.0, None
    for one in visual(text):
        code = ord(one)
        for called in (name, NEXT):
            this = face(called)
            shape = this.letters.get(code)
            if shape is not None:
                break
        else:
            this = called = None
        if before and this and before[0] == called:
            at += this.close.get((before[1], shape), 0.0)
        wide = this.advance(shape) if this else usual(one)
        if not this and letters and not letters[-1].face:
            letters[-1].text, letters[-1].wide = letters[-1].text + one, letters[-1].wide + wide
            at += wide
        else:
            letters.append(Letter(one, called, shape, at, wide))
            at += wide + (spread if wide else 0.0)
        before = (called, shape) if this else None
    return tuple(letters), max(at - spread, 0.0) if letters else 0.0


# --- from right to left ------------------------------------------------------------------------------------------------------------------


@lru_cache(maxsize=1)
def joins():
    """How the letters of Arabic look where they join others, as {letter: {"initial" and so on: the shape}}. Unicode has every shape, and says of each what it stands for."""
    found = {}
    for code in (*range(0xFB50, 0xFC00), *range(0xFE80, 0xFEFD)):
        kind, *stands_for = unicodedata.decomposition(chr(code)).split() or [""]
        if stands_for and (len(stands_for) == 1 or code >= 0xFE80):  # of the shapes that hold two letters only lam and alef has to be used
            found.setdefault("".join(chr(int(one, 16)) for one in stands_for), {})[kind[1:-1]] = chr(code)
    return found


def joined(text):
    """Arabic with each letter in the shape that its neighbours give it."""
    shapes, out, held = joins(), [], False  # held: whether the letter before reaches out to this one
    at = 0
    while at < len(text):
        pair = text[at : at + 2]
        one = pair if len(pair) == 2 and pair[0] == "\u0644" and pair in shapes else text[at]  # lam and alef are one letter
        at += len(one)
        known = shapes.get(one)
        if not known:
            out.append(one)
            held = held and unicodedata.combining(one) > 0
            continue
        after = next((other for other in text[at:] if not unicodedata.combining(other)), "")
        reaches = "initial" in known and "final" in shapes.get(after, {})
        kind = ("medial" if reaches else "final") if held and "final" in known else "initial" if reaches else "isolated"
        out.append(known.get(kind) or known.get("final" if held else "isolated") or one)
        held = reaches
    return "".join(out)


TURNED = str.maketrans("()[]{}<>«»‹›", ")(][}{><»«›‹")


def visual(text):
    """The letters of one line from left to right as they stand on paper. What's written from right to left is turned round, with its numbers and foreign words left as they are."""
    kinds = [unicodedata.bidirectional(one) for one in text]
    if not {"R", "AL"} & set(kinds):
        return text
    base = next(int(kind != "L") for kind in kinds if kind in ("L", "R", "AL"))
    # Which way each letter goes, 1 for from right to left, and how deep it lies: 0 in a line that goes to the right, 1 for what's turned round in it, 2 for what isn't in that.
    ways, deep, last = [None] * len(text), [base] * len(text), base
    for i, kind in enumerate(kinds):
        if kind in ("L", "R", "AL"):
            last = ways[i] = int(kind != "L")
            deep[i] = 1 if last else 2 * base
        elif kind in ("EN", "AN"):
            ways[i], deep[i] = last, 2 if last or base else 0
        elif kind == "NSM" and i:
            ways[i], deep[i] = ways[i - 1], deep[i - 1]
    for i in [i for i, way in enumerate(ways) if way is None]:  # what stands between two that go the same way goes with them, and anything else with the line
        left, right = (next((ways[k] for k in some if ways[k] is not None), base) for some in (range(i, -1, -1), range(i, len(text))))
        deep[i] = base if left != right else 1 if left else 2 * base
    letters = []
    for level, some in groupby(range(len(text)), key=deep.__getitem__):  # joining goes by the order of reading, so it comes before anything is turned
        part = "".join(text[i] for i in some)
        letters += [(level, one) for one in (joined(part) if level == 1 else part)]
    for level in 2, 1:
        turned = []
        for inside, some in groupby(letters, key=lambda pair: pair[0] >= level):
            turned += list(some)[:: -1 if inside else 1]
        letters = turned
    return "".join(one.translate(TURNED) if level == 1 else one for level, one in letters)


def width(text, name, size, spread=0.0):
    return line(text, name, spread)[1] * size


def pieces(text):
    """The words of a text, with the places inside them where a line may break too: after a hyphen or a slash unless a number follows, as in GPT-5 and -12, and between letters of a script
    without spaces."""
    for word in text.split():
        part = ""
        for one, after in zip(word, word[1:] + " "):
            part += one
            if one in "-/–—‐" and not after.isdigit() or unicodedata.east_asian_width(one) in "WF":
                yield part, False
                part = ""
        yield part, True


def lines(text, name, size, room, spread=0.0, most=None):
    """A text in lines that fit a width. A word that is too long for a line by itself is cut. most: how many lines there may be, after which it ends in dots."""
    out = []
    for paragraph in text.split("\n"):
        row = ""
        for part, ends in pieces(paragraph):
            while width(row + part, name, size, spread) > room:
                if row.strip():
                    out.append(row.rstrip())
                    row = ""
                elif len(part) > 1:
                    keep = next((n for n in range(len(part) - 1, 0, -1) if width(part[:n], name, size, spread) <= room), 1)
                    out.append(part[:keep])
                    part = part[keep:]
                else:
                    break
            row += part + (" " if ends else "")
        out.append(row.rstrip())
    if most and len(out) > most:
        last = out[most - 1]
        while last and width(last + "…", name, size, spread) > room:
            last = last[:-1]
        out = [*out[: most - 1], last.rstrip(" ,.;:") + "…"]
    return out


def balanced(text, name, size, room, spread=0.0, most=None):
    """The same, with its lines about equally long, for a heading or a quotation."""
    best = lines(text, name, size, room, spread, most)
    if len(best) < 2 or "\n" in text:
        return best
    whole = max(width(part, name, size, spread) for part, _ in pieces(text))  # no word that fits is broken to make the lines even
    low, high = max(room / len(best) * 0.6, min(whole, room)), room
    for _ in range(12):
        middle = (low + high) / 2
        if len(lines(text, name, size, middle, spread, most)) > len(best) or lines(text, name, size, middle, spread, most)[-1:] != lines(text, name, size, middle, spread)[-1:]:
            low = middle
        else:
            high = middle
    return lines(text, name, size, high, spread, most)
