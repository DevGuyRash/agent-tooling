"""The page of cuts.py: the cut itself, where else the versions differ, and every such place up close, each through a cut of its own. Everything is in mm until it's laid on the page."""
from functools import cached_property
import math
from pathlib import Path

import numpy as np

from asking import listed
from gde.changes import finer
import looks
from looks.drawing import dots as d
from looks.survey import OTHERS, WASHES, gauge
from looks.survey.gauge import EDGE, FINER, GAP, INNER, WIDE, Window, fitted, told
from looks.survey.model import Plaster, dots_of, toned
from paper import Page, paint, type as letters

VIEWS = (("From the front", [[1, 0, 0], [0, 0, 1], [0, -1, 0]]), ("From the right", [[0, 1, 0], [0, 0, 1], [1, 0, 0]]), ("From above", [[1, 0, 0], [0, 1, 0], [0, 0, 1]]))
AWAY = 0.03  # of the model's size: what lies further than that from the new version is gone, and not just moved


def stepped(line, most):
    """A line with more corners on it, so that none of its stretches is longer than that."""
    along = np.diff(line, axis=0)
    many = np.clip(np.ceil(np.linalg.norm(along, axis=1) / most), 1, 2000).astype(int)
    which = np.repeat(np.arange(len(along)), many)
    share = (np.arange(len(which)) - np.repeat(np.cumsum(many) - many, many)) / many[which]
    return np.concatenate([line[which] + along[which] * share[:, None], line[-1:]])


def straight(line, which):
    """The stretches of a line that are wanted, as their starts and ends. What runs straight on is one of them, or each place where two meet would show as a dot."""
    along = np.diff(line, axis=0)
    along /= np.maximum(np.linalg.norm(along, axis=1), 1e-300)[:, None]
    a, b = along[:-1], along[1:]
    turn = np.append(0, a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])
    same = np.append(False, (a * b).sum(1) > 0) & (abs(turn) < 1e-4) & (np.diff(np.floor(turn.cumsum() * 1e3), prepend=0) == 0)
    first = which & ~(same & np.append(False, which[:-1]))
    last = which & np.append(~(same[1:] & which[1:]), True)
    return line[:-1][first], line[1:][last]


class Drawer:
    """Draws one step between two versions, or one model by itself."""

    def __init__(self, folder, pair, step, peak, engine):
        self.folder, self.pair, self.step, self.peak, self.count = Path(folder), pair, step, peak, 0
        self.new = pair[-1]
        every = np.concatenate([one.points[np.unique(one.faces)] for one in pair])
        self.low, self.high = every.min(0), every.max(0)
        self.size = (self.high - self.low).max()
        points, faces, self.far, _ = finer(self.new.points, self.new.faces, step.sides[1], self.size / 96) if step else (self.new.points, self.new.faces, None, None)
        self.room = Plaster(points, faces, engine)
        self.shown = []  # the parts of a single model that its cut goes through, largest first
        self.skins = False  # whether any line on a cut has nothing behind it
        self.unseen = False  # whether any place lies behind what a view shows
        self.opened = {}  # for each version whose surface has an opening on a cut, how wide that is

    def file(self, name):
        self.count += 1
        return str(self.folder / f"{self.count}-{name}.png")

    @cached_property
    def lost(self):
        """What the older version has and the newer one doesn't, as points and triangles."""
        old, side = self.pair[0], self.step.sides[0]
        points, faces, far, of = finer(old.points, old.faces, side, self.size / 96)
        gone = far[faces].mean(1) > max(self.size * AWAY, self.step.threshold)
        moved = far[faces].max(1) > self.step.threshold
        a, b, c = points[faces].transpose(1, 0, 2)
        area = np.linalg.norm(np.cross(b - a, c - a), axis=1)

        def has(share, of, which, count):
            return (np.bincount(of, area * which, count) > share * np.bincount(of, area, count))[of]

        # A face goes as far as its edge, however near that is to what's left. And however thin a part is, it's gone if nothing bears its name any more and most of it is somewhere else or nowhere.
        gone |= moved & has(0.25, of, gone, len(old.faces))
        nameless = np.array([name not in self.new.parts for name in old.parts])
        part = old.part[of]
        return points, faces[gone | (nameless[part] & has(0.5, part, moved, len(old.parts)))]

    def _solid(self, lines, window, name, whole):
        """What's solid on a cut, for each part by itself: where on the picture that is, and how much of each dot there. whole: the parts that count as solid even where something of their surface is missing."""
        size = np.array(dots_of(window, FINER))
        from gde.sections import bridged

        loops, open_ = {}, {}
        for line, closes, part in lines:
            (loops if closes else open_).setdefault(part, []).append(line)
        for part, some in open_.items():
            if part in whole:
                for line, gap in bridged(some):
                    loops.setdefault(part, []).append(line)
                    self.opened[name] = max(gap, self.opened.get(name, 0))
        loops = {part: [window.dots(line, FINER) for line in some] for part, some in loops.items()}
        for part in sorted(loops):
            every = np.concatenate(loops[part])
            low, high = np.clip(np.floor(every.min(0)) - 1, 0, size).astype(int), np.clip(np.ceil(every.max(0)) + 1, 0, size).astype(int)
            if (high > low).all():
                wide, tall = high - low
                much = d.wound(np.concatenate([one[:-1] for one in loops[part]]) - low, np.concatenate([one[1:] for one in loops[part]]) - low, tall, wide)
                yield part, np.s_[low[1]:high[1], low[0]:high[0]], np.clip(abs(much), 0, 1)

    def _strokes(self, lines, which, window, thick):
        wide, tall = dots_of(window, FINER)
        some = [straight(window.dots(line, FINER), one) for (line, _, _), one in zip(lines, which) if one.any()]
        if not some:
            return np.zeros((tall, wide), np.float32)
        return d.strokes(*(np.concatenate(one) for one in zip(*some)), thick, tall, wide)

    def section(self, axes, height, window, thick=2.3):
        """One cut as a picture, and how much of each of its dots something is drawn on."""
        from gde.sections import outlines

        colours = looks.named("survey").colours
        wide, tall = dots_of(window, FINER)
        rgb, cover = toned(paint.load(self.room.cut(self.file("beyond"), axes, window, height, FINER)), colours["new"])
        art = d.over(np.broadcast_to(d.tint(colours["field"]), (tall, wide, 3)).copy(), rgb, cover)
        lines = [[(line, closes, i) for line, closes, i in outlines(one, axes, height) if (line.max(0) > window.low - window.step).all() and (line.min(0) < window.high + window.step).all()]
                 for one in self.pair]
        if self.step:  # in short pieces, or a long one would have the colour of its middle all the way
            lines = [[(stepped(line, 6 / window.unit), closes, i) for line, closes, i in one] for one in lines]
        whole, parts = [np.zeros((tall, wide), np.float32) for _ in self.pair], {}
        filled = [set() for _ in self.pair]
        # A face that's missing in one version would leave all of it empty. A boot is open in both, and hollow.
        closed = [{version.parts[i] for _, _, i in one} - {version.parts[i] for _, closes, i in one if not closes} for one, version in zip(lines, self.pair)]
        for one, sum_, done, version, other in zip(lines, whole, filled, self.pair, closed[::-1]):
            for part, where, much in self._solid(one, window, version.name, {i for i, part in enumerate(version.parts) if part in other} if self.step else set()):
                done.add(part)
                np.maximum(sum_[where], much, sum_[where])
                if not self.step:
                    parts[part] = where, much
        self.skins |= any(not closes and part not in done for one, done in zip(lines, filled) for _, closes, part in one)
        new = lines[-1]
        fine = 1 / (window.unit * FINER)  # mm in a dot
        if self.step:
            old, now = whole
            for name, much in ("kept", np.minimum(old, now)), ("gone", np.clip(old - now, 0, 1)), ("new", np.clip(now - old, 0, 1)):
                art = d.over(art, d.tint(colours[name]), much)
            least = max(self.step.threshold, 0.8 * fine)
            moved = []
            for side, some in zip(self.step.sides, lines):
                here, middles = (np.concatenate(one) for one in zip(*(window.within(line) for line, _, _ in some))) if some else (np.zeros(0, bool), np.zeros((0, 2)))
                here &= bool(len(side.points))  # whether anything of it is that far off
                here[here] = side.other.far(middles[here] @ axes[:2] + height * axes[2]) > least
                moved.append(np.split(here, np.cumsum([len(line) - 1 for line, _, _ in some])[:-1]))
        else:
            much = {part: one.sum() for part, (_, one) in parts.items()}
            self.shown = sorted((part for part in parts if much[part] > wide * tall * 1e-4), key=lambda part: -much[part])
            for part in reversed(self.shown):  # so that a small one inside a large one is seen
                where, one = parts[part]
                art[where] = d.over(art[where], d.tint(self.wash(part)), one)
            moved = [[np.zeros(len(line) - 1, bool) for line, _, _ in new]]
        # A shape of a few dots gets its line from its own edge, or the lines of a rope's fibres would run together into a blot.
        small = [closes and np.ptp(line, axis=0).max() < 24 * fine for line, closes, _ in new]
        ink = np.maximum(self._strokes(new, [~one & (not tiny) for one, tiny in zip(moved[-1], small)], window, thick), np.clip(d.slope(d.softened(whole[-1], 0.8)) * 2.2, 0, 1) * 0.8 * any(small))
        art = d.over(art, d.tint(colours["ink"]), ink)
        if self.step:
            art = d.over(art, d.tint(colours["goneline"]), self._strokes(lines[0], moved[0], window, thick * 1.15))
            art = d.over(art, d.tint(colours["newline"]), self._strokes(new, moved[1], window, thick * 1.15))
        path = self.file("cut")
        d.save(path, art)
        return path, d.softened((np.maximum.reduce([cover, *whole, ink]) > 0.05).astype(np.float32), 6)

    def wash(self, part):
        """The colour of a part of a single model. The smallest share one if there are more than that."""
        return (*WASHES, OTHERS)[min(self.shown.index(part), len(WASHES))]

    def view(self, axes, window, trace):
        """The whole model from one side: redder where it moved further, what's gone as yellow glass, and the line of the cut."""
        colours = looks.named("survey").colours
        wide, tall = dots_of(window, FINER)
        told_ = None
        if self.step:
            told_ = np.where(self.far > self.step.threshold, np.minimum(self.far / (self.peak or 1), 1) ** 0.4, 0)
        rgb, cover = toned(paint.load(self.room.whole(self.file("whole"), axes, window, FINER, told_)), colours["new"])
        if self.step:
            points, lost = self.lost
            if len(lost):
                glass = paint.load(self.room.ghost(self.file("gone"), axes, window, FINER, points, lost))
                light = np.clip(glass[..., :3].max(-1) / np.maximum(glass[..., 3], 1e-3), 0, 1)
                much = glass[..., 3] * 0.72
                both = much + cover * (1 - much)
                rgb = d.over(rgb, d.tint(colours["gone"]) * (0.7 + 0.3 * light[..., None]), np.where(cover > 0.02, much, (much > 0) * 1.0))
                cover = both
        rim = np.clip(d.slope(d.softened(cover, 0.8)) * 2.4, 0, 1) * 0.8  # so that white plaster stands out from white paper
        rgb = d.over(rgb, d.tint(colours["soft"]), np.where(cover > 0.02, rim, (rim > 0) * 1.0))
        cover = np.maximum(cover, rim)
        line = [window.dots((one @ axes[:2].T), FINER) for one in trace]
        if line:
            a, b = np.concatenate([one[:-1] for one in line]), np.concatenate([one[1:] for one in line])
            for tone, thick, much in ("paper", 4, 0.8), ("ink", 1.5, 1):
                on = d.strokes(a, b, thick, tall, wide) * much
                rgb, cover = d.over(rgb, d.tint(colours[tone]), np.where(cover > 0.02, on, (on > 0) * 1.0)), np.maximum(cover, on)
        path = self.file("view")
        d.save(path, rgb, cover)
        return path, d.softened((cover > 0.05).astype(np.float32), 5)

    def named(self, place):
        """What the part is called that a place is on, where there are several."""
        one = self.pair[place.side]
        if len(one.parts) < 2:
            return ""
        return one.parts[one.part[self.step.sides[1 - place.side].other.nearest(place.start)[2]]]

    def tip(self, place):
        """The end of a gap that a view shows: the one on the newer version, or on what's gone where that's drawn."""
        return place.start if place.side or place.far > max(self.size * AWAY, self.step.threshold) else place.end


class Sheet:
    def __init__(self, drawer, page, y, edge=EDGE, gap=GAP):
        self.by, self.page, self.y, self.edge, self.gap, self.inner = drawer, page, y, edge, gap, WIDE - 2 * edge

    def busy(self, full, window):
        def much(x, y):
            j, i = ((np.array([x, y]) - [window.x, window.y]) * FINER).astype(int)
            one = full[max(i - 26, 0):i + 26, max(j - 26, 0):j + 26]
            return float(one.max()) if one.size else 1.0
        return much

    def main(self, axes, height, low, high, places, cross=None):
        """The cut, in a frame that is its ruler. cross: where the lines go through that the crossings are counted on, if it's to be marked."""
        size = high - low
        tall = float(np.clip(self.inner * size[1] / size[0], self.inner * 0.42, self.inner * 0.94))
        wanted = np.maximum(size, size[::-1] * [self.inner / tall, tall / self.inner])
        centre = (low + high) / 2
        window = Window(centre - wanted / 2, centre + wanted / 2, self.edge, self.y, self.inner)
        path, full = self.by.section(axes, height, window)
        gauge.frame(self.page, window)
        self.page.picture(path, window.x, window.y, window.wide, window.tall, z=2)
        taken = []
        if cross is not None and window.holds(cross):
            x, y = window.put(cross)
            taken.append(np.array([x, y]))
            gauge.cross(self.page, x, y)
        for k, place in places:
            at = (place.start + place.end) / 2
            if max(abs(one @ axes[2] - height) for one in (place.start, place.end)) > self.by.size * 0.004 or not window.holds(at @ axes[:2].T):
                continue
            tip = window.put(at @ axes[:2].T)
            spot = gauge.free(tip, taken, self.busy(full, window), window.put([window.low[0], window.high[1]]), window.put([window.high[0], window.low[1]]))
            taken.append(spot)
            way = (spot - tip) / max(np.linalg.norm(spot - tip), 1e-9)
            if place.far * window.unit > 30 and window.holds(np.stack([place.start, place.end]) @ axes[:2].T).all():
                gauge.gap(self.page, *(window.put(p @ axes[:2].T) for p in (place.start, place.end)))
                start = 0
            else:
                start, turn = 17, np.linspace(0, 2 * np.pi, 48)
                self.page.line(tip + start * np.stack([np.cos(turn), np.sin(turn)], 1), 2.4, "ink", z=3)
            self.page.line([tip + way * start, spot], 5, "paper", z=2.9)
            self.page.line([tip + way * start, spot], 2.2, "ink", z=3)
            gauge.number(self.page, spot, k + 1)
        self.y = window.y + window.tall + 14 + 42

    def views(self, trace, places):
        """The whole model from three sides, all at one scale."""
        wide = (self.inner - 2 * self.gap) / 3
        sizes = [(np.ptp([self.by.low @ np.abs(np.array(axes)[:2]).T, self.by.high @ np.abs(np.array(axes)[:2]).T], axis=0)) for _, axes in VIEWS]
        tall = float(np.clip(max(s[1] for s in sizes) / max(s[0] for s in sizes), 0.6, 1.15)) * wide
        scale = max(max(s[0] / wide, s[1] / tall) for s in sizes) * 1.14
        middle = (self.by.low + self.by.high) / 2
        for i, (name, axes) in enumerate(VIEWS):
            axes = np.array(axes, float)
            centre, half = middle @ axes[:2].T, np.array([wide, tall]) * scale / 2
            window = Window(centre - half, centre + half, self.edge + i * (wide + self.gap), self.y, wide, exact=True)
            path, full = self.by.view(axes, window, trace)
            self.page.picture(path, window.x, window.y, window.wide, window.tall, z=2)
            taken = []
            for k, place in places:
                at = self.by.tip(place)
                tip = window.put(at @ axes[:2].T)
                spot = gauge.free(tip, taken, self.busy(full, window), (window.x, window.y), (window.x + wide, window.y + window.tall), size=36, least=40, most=300)
                taken.append(spot)
                hidden = place.far > 0 and self.by.step.sides[0].other.hides(at, axes[2])  # the middle of a cut lies inside anyway
                self.page.line([tip, spot], 4.5, "paper", z=3)
                self.page.line([tip, spot], 2, "ink", z=3)
                self.page.disc(*tip, 7, "ink", z=3)
                gauge.number(self.page, spot, k + 1, 22, hidden)
                self.by.unseen |= hidden
            self.page.words(name, window.x + wide / 2, self.y + window.tall + 34, "note", size=25, align="middle")
        self.y += tall + 34

    def plates(self, places):
        """Every place up close, each on a cut of its own that shows its gap in full."""
        from gde.sections import across, beside, seen_from

        n = len(places)
        each = {1: 1, 2: 2, 4: 2}.get(n, 3)
        wide = (self.inner - (each - 1) * self.gap) / each
        tall = wide * {1: 0.42, 2: 0.62, 3: 0.86}[each]
        for start in range(0, n, each):
            for i, (k, place) in enumerate(places[start:start + each]):
                x, top = self.edge + i * (wide + self.gap), self.y
                axes = across(place, self.by.pair[place.side].points[self.by.pair[place.side].faces])
                middle = (place.start + place.end) / 2
                half = np.clip(place.far * 3.4, self.by.size * 2e-4, self.by.size * 0.3) * np.array([1, tall / wide]) * (1.8 if each == 1 else 1)
                half *= max(1, (abs((place.end - place.start) @ axes[:2].T) * 0.65 / half).max())  # both its ends, however far apart they are
                centre = middle @ axes[:2].T
                window = Window(centre - half, centre + half, x, top + 96, wide, exact=True, most=40)
                path, _ = self.by.section(axes, beside(self.by.pair, axes, middle) @ axes[2], window, 2.6)
                gauge.number(self.page, (x + 21, top + 21), k + 1)
                much = told(place.far) + " mm"
                room = wide - 58 - letters.width(much, "strong", 31) - 20
                name = self.by.named(place)
                if name:
                    name, size = fitted(name, "text", 31, room)
                    self.page.words(name, x + 58, top + 31, "body", size=size)
                self.page.words(much, x + wide, top + 31, "label", size=31, align="right")
                says, size = fitted(f"from {seen_from(axes)}, bars of {told(window.step)} mm", "text", 23, wide - 58)
                self.page.words(says, x + 58, top + 66, "note", size=size)
                gauge.frame(self.page, window, 8, 0)
                self.page.picture(path, window.x, window.y, window.wide, window.tall, z=2)
                gauge.gap(self.page, *(window.put(p @ axes[:2].T) for p in (place.start, place.end)))
            self.y += 96 + tall + 8 + 70

    def row(self, stations, half, plain=False):
        """Cuts along a way, all at one scale and each with its number, how far along it lies and how far apart the versions are on it."""
        each = len(stations) if len(stations) <= 4 else 4 if len(stations) <= 12 else 5 if len(stations) <= 20 else 6
        gap = self.gap * 0.7
        wide = (self.inner - (each - 1) * gap) / each
        for start in range(0, len(stations), each):
            for i, one in enumerate(stations[start:start + each]):
                x, top, centre = self.edge + i * (wide + gap), self.y, one.at @ one.axes[:2].T
                window = Window(centre - half, centre + half, x, top + 86, wide, exact=True, most=24)
                path, _ = self.by.section(one.axes, one.at @ one.axes[2], window, 2.6)
                gauge.number(self.page, (x + 17, top + 17), start + i + 1, 21)
                says, size = fitted(one.says, "strong", 27, wide - 50)
                self.page.words(says, x + wide, top + 27, "label", size=size, align="right")
                says, size = fitted(f"{told(one.gone)} mm along, at " + ", ".join(told(at) for at in one.at), "text", 22, wide)
                self.page.words(says, x, top + 66, "note", size=size)
                gauge.frame(self.page, window, 7, 0)
                self.page.picture(path, window.x, window.y, window.wide, window.tall, z=2)
                if one.far and one.far > self.by.step.threshold and one.far * window.unit > 9 and window.holds(np.stack([one.start, one.end]) @ one.axes[:2].T).all():
                    gauge.gap(self.page, *(window.put(p @ one.axes[:2].T) for p in (one.start, one.end)), thick=2.2)
            self.y += 86 + wide + 7 + (34 if plain else 52)

    def profile(self, stations, long):
        """How far apart the versions are all along a way, as a bar for each cut that can tell."""
        tall, most = 190, max(one.far or 0 for one in stations)
        foot, each = self.y + tall, self.inner / len(stations)
        few = math.ceil(18 / (each * 0.3))  # where there are many, only some have room for their numbers
        for k, one in enumerate(stations):
            x = self.edge + self.inner * one.gone / long
            up = tall * (one.far or 0) / most
            if up > 0.5:
                self.page.panel(x - each * 0.32, foot - up, each * 0.64, up, "new")
            if k % few == 0:
                self.page.words("–" if one.far is None else told(one.far), x, foot - up - 12, "note", size=min(23, each * few * 0.3), align="middle")
                self.page.words(str(k + 1), x, foot + 34, "label", size=min(23, each * few * 0.4), align="middle")
        self.page.line([(self.edge, foot), (self.edge + self.inner, foot)], 2.5, "ink")
        self.y = foot + 34

    def key(self, entries):
        wide = (self.inner - 2 * self.gap) / 3
        for i, (colour, name, says, draw) in enumerate(entries):
            gauge.swatch(self.page, self.edge + (i % 3) * (wide + self.gap), self.y + (i // 3) * 104, colour, name, says, draw)
        self.y += (len(entries) + 2) // 3 * 104 - 38


def draw(path, args, pair, step, steps, models, axes=None, at=None, low=None, high=None, along=None):
    """Gives what there is to say about how it was drawn. Either one large cut, by its axes, a place on it and its frame, or some along a way, as what sections.row gives, of which the first is this pair and step."""
    from gde.sections import outlines, seen_from

    wears = looks.named("survey")
    page, folder = Page(WIDE, wears), Path(path).parent
    peak = max((max(one.sides[1].spread.max(), one.sides[1].peak[0]) for one in steps), default=0)  # what's only gone shows in yellow, and would leave everything else pale
    height = None if along else at @ axes[2]
    names = [name for name, _ in args.models]
    drawer = Drawer(folder, pair, step, peak, args.engine)
    newest = names[step.first + 1 if step else next(i for i, one in enumerate(models) if one is pair[-1])]
    places = step.chosen(args.places) if step else []
    others = [one for one in steps if one is not step and one.places]
    asked = args.plane or args.mark or args.part  # where to cut
    cross = at @ axes[:2].T if asked and not along else None
    drawers = [drawer]

    def another(one):
        """What draws a step that the large cut doesn't show."""
        made = Drawer(folder / f"step{one.first}", models[one.first:one.first + 2], one, peak, args.engine)
        made.folder.mkdir()
        drawers.append(made)
        return made

    def notes():
        opened = {name: wide for one in drawers for name, wide in one.opened.items()}
        return [*dict.fromkeys(note for one in drawers for note in one.room.notes), *(f"{name} isn't closed on a cut. It's filled as if its opening, {told(wide)} mm wide, were" for name, wide in opened.items())]

    def between(one):
        return f"{names[one.first]} to {names[one.first + 1]}"

    if args.bare:
        sheet = Sheet(drawer, page, 24, 90, 40)

        def label(text):
            text, size = fitted(text, "strong", 30, WIDE - 180)
            page.words(text, 90, sheet.y + 26, "label", size=size)
            sheet.y += 58

        label(between(step) if step else newest)
        if along:
            rows, _, half = along
            sheet.row(rows[0][2], half, True)
            for one, _, stations in rows[1:]:
                label(between(one))
                more = Sheet(another(one), page, sheet.y, 90, 40)
                more.row(stations, half, True)
                sheet.y = more.y
            page.panel(0, 0, WIDE, sheet.y, wears.colours["ground"], z=-9)
            paint.paint(page.marks, WIDE, sheet.y, 1, path)
            return notes()
        sheet.main(axes, height, low, high, places, cross)
        sheet.y += 30
        sheet.plates(places)
        for one in others if args.places else ():
            label(between(one))
            more = Sheet(another(one), page, sheet.y, 90, 40)
            more.plates(one.chosen(args.places))
            sheet.y = more.y
        page.panel(0, 0, WIDE, sheet.y, wears.colours["ground"], z=-9)
        paint.paint(page.marks, WIDE, sheet.y, 1, path)
        return notes()
    title, size = fitted(args.part or newest, "serif", 150, INNER)
    sheet = Sheet(drawer, page, 100)
    page.words(title, EDGE - size * 0.04, 100 + 96, "name", size=size)
    if along:
        rows, long, half = along
        stations = rows[0][2]
        says = f"{len(stations)} cuts straight across it, {told(long / len(stations))} mm apart." if args.part else f"{len(stations)} cuts straight across a way {told(long)} mm long."
        says += f" {newest} is drawn over {names[step.first]}." if len(rows) == 1 and step else " One step after the other." if step else f" Nothing differs between {listed(names)}." if len(names) > 1 else ""
    else:
        says = f"Cut {'open' if asked or not step else 'through the largest change'}, seen from {seen_from(axes)}." + (f" {newest} is drawn over {names[step.first]}." if step else "" if others or len(names) < 2 else f" Nothing differs between {listed(names)}.")
    says, small = fitted(says, "text", 30, INNER)
    page.words(says, EDGE + 2, 270, "body", "soft", small)
    sheet.y = 332
    if along:
        from gde.changes import Place

        def cuts(sheet, one, some):
            if len(rows) > 1:
                heading, size = fitted(between(one), "serif", 54, INNER)
                page.words(heading, EDGE, sheet.y + 50, "title", size=size)
                sheet.y += 96
            sheet.row(some, half)
            if one and any(place.far for place in some):
                sheet.y += 62
                page.words("How far apart, all along", EDGE, sheet.y, "title", size=54)
                page.words("mm, at the widest place on each cut", WIDE - EDGE, sheet.y, "body", "soft", 30, "right")
                sheet.y += 78
                sheet.profile(some, long)

        cuts(sheet, step, stations)
        sheet.y += 128
        page.words("Where they run", EDGE, sheet.y, "title", size=54)
        sheet.y += 44
        corners = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1], [-1, -1]]) * half
        some = sorted({round(i) for i in np.linspace(0, len(stations) - 1, 3)})  # enough to tell which way they count
        sheet.views([np.stack([one.at for one in stations]), *(one.at + corners @ one.axes[:2] for one in stations)], [(k, Place(0, stations[k].at, stations[k].at, [], 1)) for k in some])
        for one, _, some in rows[1:]:  # each takes over what's on show in Blender, so the one before has to be done
            more = Sheet(another(one), page, sheet.y + 110)
            cuts(more, one, some)
            sheet.y = more.y
        sheet.y += 78
        others = []
    else:
        sheet.main(axes, height, low, high, places, cross)
        sheet.y += 128
    trace = [] if along else [line @ axes[:2] + height * axes[2] for line, _, _ in outlines(pair[-1], axes, height) if np.ptp(line, axis=0).max() > drawer.size * 0.04]

    def chapter(sheet, trace, heading):
        one = sheet.by.step
        many = one.chosen(args.places)
        shares = [100 * side.areas.sum() / side.total for side in one.sides]
        which = int(shares[1] >= shares[0])  # where something is only gone, the newer one has nothing to show for it
        counted = f"{one.count} place{'' if one.count == 1 else 's'}{'' if args.above is None else f' above {told(args.above)} mm'}, {told(shares[which])} % of the {('older', 'newer')[which]} surface"
        heading, size = fitted(heading, "serif", 54, INNER - letters.width(counted, "text", 30) - 40)
        page.words(heading, EDGE, sheet.y, "title", size=size)
        page.words(counted, WIDE - EDGE, sheet.y, "body", "soft", 30, "right")
        sheet.y += 44
        sheet.views(trace, many)
        sheet.y += 78
        sheet.plates(many)

    if step and not along:
        chapter(sheet, trace, between(step) if others else "Where it changed")
    for one in others:
        more = Sheet(another(one), page, sheet.y + 40 * bool(step))
        chapter(more, [], between(one))
        sheet.y = more.y

    def gap(x, y):
        gauge.gap(page, (x + 2, y + 33), (x + 64, y + 33))

    def skin(x, y):
        page.line([(x, y + 50), (x + 20, y + 22), (x + 44, y + 30), (x + 66, y + 10)], 3, "ink")

    def redder(x, y):
        page.panel(x, y, 66, 66, "ink")
        page.panel(x + 2.4, y + 2.4, 61.2, 61.2, "new", blend=[(0, "#f6dcd9"), (1, "new")])

    entries = []
    if step or others:
        one = step or others[0]
        old, new = (names[one.first], names[one.first + 1]) if len(steps) == 1 or (len(along[0]) if along else bool(step) + len(others)) == 1 else ("the older of the two", "the newer of the two")
        entries = [("kept", "Stayed", "solid in both versions", None), ("new", "New", f"only in {new}", None), ("gone", "Gone", f"only in {old}", None)]
        if peak > 0:
            entries.append((None, f"{told(peak)} mm", "redder is further, up to that" if args.above is None else f"redder is further, from {told(args.above)} mm on", redder))
        entries.append((None, "A gap", "to the other's nearest line" if along else "to the nearest surface", gap))
        if any(one.unseen for one in drawers):
            entries.append((None, "An open number", "the place is out of sight there", lambda x, y: gauge.number(page, (x + 33, y + 33), 1, 22, True)))
    if not step and len(pair[-1].parts) > 1:
        entries += [(drawer.wash(part), fitted(pair[-1].parts[part], "strong", 30, 330)[0], "", None) for part in drawer.shown[:len(WASHES)]]
        if (more := len(drawer.shown) - len(WASHES)) > 0:
            entries.append((OTHERS, f"{more} smaller part{'s' * (more > 1)}", "", None))
    if any(one.skins for one in drawers):
        entries.append((None, "A line alone", "a skin with nothing behind it", skin))
    if cross is not None:
        entries.append((None, "The cross", "the printed crossings go through it", lambda x, y: gauge.cross(page, x + 33, y + 33)))
    sheet.key(entries)
    page.panel(0, 0, WIDE, sheet.y + 90, wears.colours["ground"], z=-9)
    paint.paint(page.marks, WIDE, sheet.y + 90, FINER, path)
    return notes()
