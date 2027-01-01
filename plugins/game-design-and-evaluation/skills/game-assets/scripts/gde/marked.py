"""The page of lines.py: a program's model in one colour for each line that made some of it, from both sides, and those lines as they stand in the program."""
import bisect
from functools import cached_property
import math
from pathlib import Path
import re

from mathutils import Vector
import numpy as np

from gde import made
from gde.nearest import Surface
import looks
from looks.drawing import dots as d
from looks.survey import AMONG, OTHERS, WASHES, gauge
from looks.survey.gauge import EDGE, FINER, GAP, INNER, WIDE, Window, fitted, told
from looks.survey.model import Plaster, dots_of, rimmed, washed
from paper import Page, paint, type as letters
import photo
import revisions
import ties

FRONT, BACK = (32, 22), (212, 22)  # where the model is seen from, as degrees around it and up
ELSEWHERE = [(around, up) for up in (22, 55, -25) for around in range(2, 362, 30)]  # and where from the second time, if more comes to light from there than from the back
THROUGH = 0.34  # how much of what --line shows comes through what stands before it
ASKED = 80  # places on what each line made that are looked for from there
LONG = 5  # lines that a call can go on for and still be shown in full
ROW, CODE, GUTTER, BAR = 41, 26, 168, 11  # a line of the program: how tall, its letters, what's left of them for colours and its number, and how wide each colour is
AROUND = {False: 1, True: 4}  # how many lines before and after one that's marked, and where only one is


def shortened(text, face, size, room):
    """A line of letters that fits, cut off wherever it has to be."""
    if letters.width(text, face, size) <= room:
        return text
    most = bisect.bisect_left(range(1, len(text)), True, key=lambda many: letters.width(text[:many] + "\u2026", face, size) > room)
    return text[:most] + "\u2026"


class Sheet:
    def __init__(self, model, groups, args):
        self.model, self.args, self.wears = model, args, looks.named("survey")
        self.page = Page(WIDE, self.wears)
        self.finer = 1 if args.bare else FINER
        self.named = [one for one in groups[:made.MOST] if one.call]  # those with a colour of their own
        self.others = [one for one in groups if one not in self.named]
        self.colours = [self.wears.colours["new"]] if args.line else [*WASHES[1:], WASHES[0]]  # the one that's nearly grey last, since grey is what has no colour of its own
        self.top = 60 if args.bare else 340

    @cached_property
    def sides(self):
        """From the front, and from wherever most of what can't be seen from there is in sight."""
        model, places = self.model, []
        surface = Surface(model.points, model.faces)
        for one in self.named:
            which = np.flatnonzero(one.which)
            far = np.cumsum(model.areas[which])
            places.append(model.points[model.faces[which[np.searchsorted(far, (np.arange(ASKED) + 0.5) / ASKED * far[-1]).clip(0, len(which) - 1)]]].mean(1) - surface.origin)

        def seen(side):
            eye = Vector(photo.axes(*side)[2])
            return np.array([[surface.tree.ray_cast(Vector(place) + eye * surface.size * 1e-4, eye)[0] is None for place in some] for some in places])

        front = seen(FRONT)
        # Each line counts the same, however little it made.
        return FRONT, ties.best([BACK, *ELSEWHERE], lambda side: (front | seen(side)).mean() + (0.03 if side == BACK else 0))

    @cached_property
    def windows(self):
        """Where both pictures of the model lie, the front one larger. Everything that says where something is on the page comes from here."""
        some = self.model.points[np.unique(self.model.faces)]
        edge = 60 if self.args.bare else EDGE
        inner = WIDE - 2 * edge
        wide = (inner - GAP) * 0.63, (inner - GAP) * 0.37
        found, x, most = [], edge, 0
        for (around, up), room in zip(self.sides, wide):
            axes = np.array(photo.axes(around, up))
            flat = some @ axes[:2].T
            low, high = flat.min(0), flat.max(0)
            across, down = high - low + 1e-9
            tall = room * float(np.clip(1.06 * down / across, 0.34, 1.2))
            most = most or tall
            half = np.array([room, tall]) / 2 * max(across / room, down / tall) * 1.13
            found.append((axes, Window((low + high) / 2 - half, (low + high) / 2 + half, x, self.top + max(0, most - tall) * 0.5, room, exact=True)))
            x += room + GAP
        return found

    def hit(self, dot):
        """The triangle that a dot of the picture shows and the place on it, or nothing."""
        spot = np.array(dot) / self.finer
        for axes, window in self.windows:
            if (spot < [window.x, window.y]).any() or (spot > [window.x + window.wide, window.y + window.tall]).any():
                continue
            at = window.low + [(spot[0] - window.x) / window.unit, (window.y + window.tall - spot[1]) / window.unit]
            corners = self.model.points[self.model.faces]
            a, b, c = (corners @ axes[:2].T - at).transpose(1, 0, 2)
            turns = np.stack([b[:, 0] * c[:, 1] - b[:, 1] * c[:, 0], c[:, 0] * a[:, 1] - c[:, 1] * a[:, 0], a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]], 1)
            whole = turns.sum(1)
            over = np.flatnonzero(((turns >= 0).all(1) | (turns <= 0).all(1)) & (abs(whole) > 1e-300))
            if len(over):
                places = ((turns[over] / whole[over, None])[:, :, None] * corners[over]).sum(1)
                best = ties.highest(places @ axes[2])
                return over[best], places[best]
        return None

    def views(self, folder):
        """The model from both sides, with the number of each line on what it made, wherever that can be seen."""
        washes = np.tile(d.tint(OTHERS), (len(self.model.faces), 1))
        for i, one in enumerate(self.others):
            washes[one.which] = d.tint(AMONG[i % len(AMONG)])
        for one, colour in zip(self.named, self.colours):
            washes[one.which] = d.tint(colour)
        room = Plaster(self.model.points, self.model.faces, self.args.engine)
        shots = [(paint.load(room.whole(folder / f"light{i}.png", axes, window, FINER)), paint.load(room.washed(folder / f"flat{i}.png", axes, window, FINER, washes))) for i, (axes, window) in enumerate(self.windows)]
        self.notes, inner = room.notes, None
        if self.args.line:  # by itself too, for where something stands before it
            inner = Plaster(self.model.points, self.model.faces[self.named[0].which], self.args.engine)
        self.unseen, self.behind = set(range(len(self.named))), False
        for i, (axes, window) in enumerate(self.windows):
            light, flat = shots[i]
            flat = flat[..., :3] / np.maximum(flat[..., 3], 1e-3)[..., None]
            art, cover = washed(light, flat)
            solid = cover > 0.98
            if inner:
                alone = paint.load(inner.whole(folder / f"inner{i}.png", axes, window, FINER))
                red, there = washed(alone, np.full_like(flat, d.tint(self.colours[0])))
                hidden = np.where(abs(flat - d.tint(self.colours[0])).max(-1) < 0.02, 0, there)
                self.behind = self.behind or (hidden > 0.5).sum() > hidden.size / 4000
                edge = np.clip(d.softened(there, 3) - d.softened(there, 7), 0, 1) * 2
                art = d.over(art, red, hidden * (THROUGH + edge))
            art, cover = rimmed(art, cover, self.wears.colours["soft"])
            path = str(folder / f"view{i}.png")
            d.save(path, art, cover)
            self.page.picture(path, window.x, window.y, window.wide, window.tall, z=2)
            full, taken = d.softened((cover > 0.05).astype(np.float32), 5), []
            for k, colour in enumerate(self.colours[:len(self.named)]):
                mine = solid & (abs(flat - d.tint(colour)).max(-1) < 0.02)
                if mine.sum() < 4:
                    continue
                self.unseen.discard(k)
                if self.args.line:  # which red says already
                    continue
                less = mine[::3, ::3]
                deep = d.away(~np.pad(less, 1))[1:-1, 1:-1] * less
                row, column = np.unravel_index(deep.argmax() if deep.any() else less.argmax(), less.shape)
                tip = np.array([window.x + (column * 3 + 1.5) / FINER, window.y + (row * 3 + 1.5) / FINER])
                size = 27 if i == 0 else 22
                spot = gauge.free(tip, taken, gauge.busy(full, window), (window.x, window.y), (window.x + window.wide, window.y + window.tall), size=size * 1.7, least=size * 1.7)
                taken.append(spot)
                self.page.line([tip, spot], 5, "paper", z=3)
                self.page.line([tip, spot], 2.2, "ink", z=3)
                self.page.disc(*tip, 8, "ink", z=3)
                gauge.number(self.page, spot, k + 1, size)
        return max(window.y + window.tall for _, window in self.windows)

    def program(self, y):
        """The lines that are marked as they stand in the program, with a few around them."""
        marks = {}
        for k, one in enumerate(self.named):
            marks.setdefault(one.call[0], {}).setdefault(one.call[1], []).append((k, True))
            if one.work != one.call:
                marks.setdefault(one.work[0], {}).setdefault(one.work[1], []).append((k, False))
        page = self.page
        for file in sorted(marks, key=lambda file: (file != str(self.model.path), file)):
            text = made.code(file)
            name = self.model.called(file) if file != str(self.model.path) else "In the program" if len(marks) == 1 else revisions.name(file)
            page.words(shortened(name[::-1], "serif", 54, INNER)[::-1], EDGE, y, "title", size=54)
            y += 40
            around = AROUND[bool(self.args.line)]
            ends = {line: min(made.until((file, line)), line + LONG) for line in marks[file]}
            shown = sorted({n for line in marks[file] for n in range(line - around, ends[line] + around + 1) if 1 <= n <= len(text)})
            while shown and not text[shown[0] - 1].strip():
                del shown[0]
            while shown and not text[shown[-1] - 1].strip():
                del shown[-1]
            rows = []  # of each line its number, whose it is, and the rows that its letters take
            for n in shown:
                line = next((line for line in marks[file] if line <= n <= ends[line]), None)
                rows.append((n, line, self.rows(text[n - 1], line is not None)))
            tall = sum(ROW * (len(some) + (0.7 if n - before > 1 else 0)) for before, (n, _, some) in zip([shown[0] - 1, *shown], rows)) if shown else 0
            page.panel(EDGE, y, INNER, tall + 36, "paper", z=0)
            y += 18
            for before, (n, line, some) in zip([shown[0] - 1, *shown] if shown else [], rows):
                if n - before > 1:
                    for dot in range(3):
                        page.disc(EDGE + GUTTER - 30, y + ROW * (0.2 + 0.15 * dot), 4, "soft")
                    y += ROW * 0.7
                self.line(y, n, some, marks[file].get(line, []), n == line)
                y += ROW * len(some)
            y += 18 + 84
        return y - 84

    def rows(self, text, marked):
        """The letters of a line as [where they begin, those], in a second row too if it's one that's marked and they'd be cut off otherwise."""
        code, room = text.strip(), INNER - GUTTER - (130 if marked else 24)
        start = min(letters.width("0", "typed", CODE) * (len(text) - len(text.lstrip())), room * 0.4)
        if marked and letters.width(code, "typed", CODE) > room - start:
            first = shortened(code, "typed", CODE, room - start)[:-1]
            at = max((one.end() for one in re.finditer(r"[ ,;(]|\.(?=[^\W\d])", first)), default=0)  # a place to part them that doesn't split a word, if there's one near
            at = at if at > len(first) * 0.6 else len(first)
            return [(start, code[:at]), (start + 52, shortened(code[at:].strip(), "typed", CODE, room - start - 52))]
        return [(start, shortened(code, "typed", CODE, room - start))]

    def line(self, y, number, rows, marks, begins):
        """One line of the program. begins: whether what's marked begins here, and isn't a call that goes on from the line before."""
        page, colours, tall = self.page, self.colours, ROW * len(rows)
        called = [k for k, here in marks if here]
        for i, k in enumerate(called):
            page.panel(EDGE, y + tall * i / len(called), INNER, tall / len(called), colours[k], fade=0.2, z=1)
        for i, (k, _) in enumerate(marks):
            page.panel(EDGE + BAR * i, y, BAR, tall, colours[k], z=1.5)
        ink = "ink" if marks else "soft"
        page.words(str(number), EDGE + GUTTER - 24, y + ROW * 0.69, "note", ink, 22, "right")
        for i, (start, code) in enumerate(rows):
            if code:
                page.words(code, EDGE + GUTTER + start, y + ROW * (i + 0.69), "code", ink)
        if called and begins:
            if not self.args.line:
                for i, k in enumerate(called[1::-1]):
                    gauge.number(page, (EDGE - 30 - 48 * i, y + ROW / 2), k + 1, 22)
            page.words(f"{told(sum(self.named[k].share for k in called))} %", WIDE - EDGE - 18, y + ROW * 0.69, "label", size=24, align="right")

    def key(self, y):
        """What the marks mean, as far as there are any."""
        entries = []
        if not self.args.line:
            entries.append((None, "A line in colour", "is where that colour comes from", lambda x, y: self.sample(x, y, True)))
        if any(one.work != one.call for one in self.named):
            entries.append((None, "Colour at its edge", "called from there, makes it here", lambda x, y: self.sample(x, y, False)))
        if self.args.line:
            entries.append((self.colours[0], "This line", "had a hand in it", None))
            if self.behind:
                entries.append((None, "Paler", "behind something else", lambda x, y: self.page.panel(x, y, 66, 66, self.colours[0], fade=THROUGH)))
        if self.others or self.args.line:
            much = told(max(0, 100 - sum(one.share for one in self.named)))
            what = "All the rest" if self.args.line else f"{len(self.others)} more line{'s' * (len(self.others) != 1)}" if all(one.call for one in self.others) else "Others"
            entries.append((OTHERS, what, f"{much} % of the surface", self.greys if len(self.others) > 1 else None))
        wide = (INNER - 2 * GAP) / 3
        for i, (colour, name, says, draw) in enumerate(entries):
            gauge.swatch(self.page, EDGE + i % 3 * (wide + GAP), y + i // 3 * 104, colour, name, says, draw)
        return y + (len(entries) + 2) // 3 * 104 - 38

    def greys(self, x, y):
        for i, colour in enumerate(AMONG[:len(self.others)]):
            self.page.panel(x + 66 * i / min(len(AMONG), len(self.others)), y, 66 / min(len(AMONG), len(self.others)), 66, colour)

    def sample(self, x, y, full):
        colour = self.colours[0]
        self.page.panel(x, y + 15, 66, 36, "paper")
        if full:
            self.page.panel(x, y + 15, 66, 36, colour, fade=0.2)
        self.page.panel(x, y + 15, BAR, 36, colour)
        self.page.line([(x + 20, y + 33), (x + 58, y + 33)], 3, "ink")

    def draw(self, path):
        """Gives what there is to say about how it was drawn."""
        page, model, args = self.page, self.model, self.args
        foot = self.views(Path(path).parent)
        if args.bare:
            foot += 40
        else:
            name, size = fitted(args.near or revisions.name(model.path), "serif", 150, INNER)
            page.words(name, EDGE - size * 0.04, 196, "name", size=size)
            low, high = (f(model.points[np.unique(model.faces)], axis=0) for f in (np.min, np.max))
            total = len({step[:2] for i in np.flatnonzero(model.count) for step in model.ways[i]})
            says = f"{revisions.name(self.named[0].call[0])}, line {self.named[0].call[1]}, had a hand in {told(self.named[0].share)} % of the surface." if args.line else f"{total} line{'s' * (total != 1)} of code had a hand in it."
            says += f" {len(model.faces):,} triangles, {' × '.join(told(float(one)) for one in high - low)} m."
            says, small = fitted(says, "text", 30, INNER)
            page.words(says, EDGE + 2, 270, "body", "soft", small)
            foot = self.key(self.program(foot + 110) + 60) + 90
        foot = math.ceil(foot / 4) * 4  # whole dots, however fine it's painted
        page.panel(0, 0, WIDE, foot, self.wears.colours["ground"], z=-9)
        paint.paint(page.marks, WIDE, foot, self.finer, path)
        hidden = [str(k + 1) for k in sorted(self.unseen)]
        return [*self.notes, *([f"what {', '.join(hidden)} made can't be seen from either side. --line shows where it is"] if hidden and not args.line else [])]
