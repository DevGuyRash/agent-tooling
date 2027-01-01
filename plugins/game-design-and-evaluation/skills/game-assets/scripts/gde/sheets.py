"""The page of cuts.py: the cut itself, where else the versions differ, and every such place up close, each through a cut of its own. Everything is in mm until it's laid on the page."""
from pathlib import Path

import numpy as np

from asking import said
from gde.changes import finer
import looks
from looks.drawing import dots as d
from looks.survey import WASHES, gauge
from looks.survey.gauge import Window, told
from looks.survey.model import Plaster, dots_of, toned
from paper import Page, paint, type as letters

WIDE, EDGE, GAP, FINER = 1600, 110, 58, 1.25
INNER = WIDE - 2 * EDGE
VIEWS = (("From the front", [[1, 0, 0], [0, 0, 1], [0, -1, 0]]), ("From the right", [[0, 1, 0], [0, 0, 1], [1, 0, 0]]), ("From above", [[1, 0, 0], [0, 1, 0], [0, 0, 1]]))
AWAY = 0.03  # of the model's size: what lies further than that from the new version is gone, and not just moved


class Drawer:
    """Draws one step between two versions, or one model by itself."""

    def __init__(self, folder, pair, step, peak, engine):
        self.folder, self.pair, self.step, self.peak, self.count = Path(folder), pair, step, peak, 0
        self.new = pair[-1]
        every = np.concatenate([one.points[np.unique(one.faces)] for one in pair])
        self.low, self.high = every.min(0), every.max(0)
        self.size = (self.high - self.low).max()
        points, faces, self.far = finer(self.new.points, self.new.faces, step.sides[1], self.size / 96) if step else (self.new.points, self.new.faces, None)
        self.room = Plaster(points, faces, engine)
        self.shown = []  # the parts of a single model that its cut goes through, largest first
        self.skins = False  # whether any line on a cut has nothing behind it
        self.unseen = False  # whether any place lies behind what a view shows

    def file(self, name):
        self.count += 1
        return str(self.folder / f"{self.count}-{name}.png")

    def _solid(self, lines, window):
        """What's solid on a cut, for each part by itself."""
        wide, tall = dots_of(window, FINER)
        found = {}
        for part in sorted({i for _, closes, i in lines if closes}):
            loops = [window.dots(line, FINER) for line, closes, i in lines if closes and i == part]
            loops = [one for one in loops if (one.max(0) > 0).all() and (one.min(0) < [wide, tall]).all()]
            if loops:
                found[part] = np.clip(abs(d.wound(np.concatenate([one[:-1] for one in loops]), np.concatenate([one[1:] for one in loops]), tall, wide)), 0, 1)
        return found

    def _strokes(self, lines, which, window, thick):
        wide, tall = dots_of(window, FINER)
        some = [(window.dots(line, FINER), one) for (line, _, _), one in zip(lines, which) if one.any()]
        if not some:
            return np.zeros((tall, wide), np.float32)
        return d.strokes(np.concatenate([line[:-1][one] for line, one in some]), np.concatenate([line[1:][one] for line, one in some]), thick, tall, wide)

    def section(self, axes, height, window, thick=2.3):
        """One cut as a picture, and how much of each of its dots something is drawn on."""
        from gde.sections import outlines

        colours = looks.named("survey").colours
        wide, tall = dots_of(window, FINER)
        rgb, cover = toned(paint.load(self.room.cut(self.file("beyond"), axes, window, height, FINER)), colours["new"])
        art = d.over(np.broadcast_to(d.tint(colours["field"]), (tall, wide, 3)).copy(), rgb, cover)
        lines = [[(line, closes, i) for line, closes, i in outlines(one, axes, height) if window.holds(line, window.step).any() or len(line) > 2] for one in self.pair]
        solid = [self._solid(one, window) for one in lines]
        self.skins |= any(not closes for one in lines for _, closes, _ in one)
        empty = np.zeros((tall, wide), np.float32)
        whole = [np.maximum.reduce([empty, *one.values()]) for one in solid]
        new = lines[-1]
        fine = 1 / (window.unit * FINER)  # mm in a dot
        if self.step:
            old, now = whole
            for name, much in ("kept", np.minimum(old, now)), ("gone", np.clip(old - now, 0, 1)), ("new", np.clip(now - old, 0, 1)):
                art = d.over(art, d.tint(colours[name]), much)
            least = max(self.step.threshold, 0.8 * fine)
            moved = []
            for side, some in zip(self.step.sides, lines):
                moved.append([np.array([window.holds(p, window.step) and side.nearest(p[0] * axes[0] + p[1] * axes[1] + height * axes[2])[1] > least for p in (line[:-1] + line[1:]) / 2])
                              for line, _, _ in some])
        else:
            self.shown = sorted((part for part, much in solid[-1].items() if much.sum() > much.size * 1e-4), key=lambda part: -solid[-1][part].sum())
            for part in reversed(self.shown):  # so that a small one inside a large one is seen
                art = d.over(art, d.tint(self.wash(part)), solid[-1][part])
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
        return WASHES[self.shown.index(part) % len(WASHES)]

    def view(self, axes, window, trace):
        """The whole model from one side: redder where it moved further, what's gone as yellow glass, and the line of the cut."""
        colours = looks.named("survey").colours
        wide, tall = dots_of(window, FINER)
        told_ = None
        if self.step:
            told_ = np.where(self.far > self.step.threshold, np.minimum(self.far / self.peak, 1) ** 0.4, 0)
        rgb, cover = toned(paint.load(self.room.whole(self.file("whole"), axes, window, FINER, told_)), colours["new"])
        if self.step:
            old, far = self.pair[0], self.step.sides[0].spread
            lost = (far[old.faces] > max(self.size * AWAY, self.step.threshold)).all(1)
            lost |= (np.bincount(old.part, lost, len(old.parts)) * 2 > np.bincount(old.part, minlength=len(old.parts)))[old.part]  # a part that's mostly gone is gone
            if lost.any():
                glass = paint.load(self.room.ghost(self.file("gone"), axes, window, FINER, old.points, old.faces[lost]))
                light = np.clip(glass[..., :3].max(-1) / np.maximum(glass[..., 3], 1e-3), 0, 1)
                much = glass[..., 3] * 0.72
                both = much + cover * (1 - much)
                rgb = d.over(rgb, d.tint(colours["gone"]) * (0.7 + 0.3 * light[..., None]), np.where(cover > 0.02, much, (much > 0) * 1.0))
                cover = both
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
        return one.parts[one.part[self.step.sides[1 - place.side].nearest(place.start)[2]]]

    def tip(self, place):
        """The end of a gap that lies on the newer version."""
        return place.start if place.side else place.end


def fitted(text, face, size, room):
    """A line of words that fits, smaller if that does it and shortened if it has to be."""
    size = max(size * 0.5, min(size, size * room / max(letters.width(text, face, size), 1e-9)))
    return letters.lines(text, face, size, room, most=1)[0], size


class Sheet:
    def __init__(self, drawer, page, y, edge=EDGE, gap=GAP):
        self.by, self.page, self.y, self.edge, self.gap, self.inner = drawer, page, y, edge, gap, WIDE - 2 * edge

    def busy(self, full, window):
        def much(x, y):
            j, i = ((np.array([x, y]) - [window.x, window.y]) * FINER).astype(int)
            one = full[max(i - 26, 0):i + 26, max(j - 26, 0):j + 26]
            return float(one.max()) if one.size else 1.0
        return much

    def main(self, axes, height, low, high, places):
        """The cut, in a frame that is its ruler."""
        size = high - low
        tall = float(np.clip(self.inner * size[1] / size[0], self.inner * 0.42, self.inner * 0.94))
        wanted = np.maximum(size, size[::-1] * [self.inner / tall, tall / self.inner])
        centre = (low + high) / 2
        window = Window(centre - wanted / 2, centre + wanted / 2, self.edge, self.y, self.inner)
        path, full = self.by.section(axes, height, window)
        gauge.frame(self.page, window)
        self.page.picture(path, window.x, window.y, window.wide, window.tall, z=2)
        taken = []
        for k, place in places:
            at = (place.start + place.end) / 2
            if abs(at @ axes[2] - height) > max(place.far, self.by.size * 0.004) or not window.holds(at @ axes[:2].T):
                continue
            tip = window.put(at @ axes[:2].T)
            spot = gauge.free(tip, taken, self.busy(full, window), window.put([window.low[0], window.high[1]]), window.put([window.high[0], window.low[1]]))
            taken.append(spot)
            way = (spot - tip) / max(np.linalg.norm(spot - tip), 1e-9)
            if place.far * window.unit > 30:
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
                hidden = self.by.step.sides[0].hides(at, axes[2])
                self.page.line([tip, spot], 4.5, "paper", z=3)
                self.page.line([tip, spot], 2, "ink", z=3)
                self.page.disc(*tip, 7, "ink", z=3)
                gauge.number(self.page, spot, k + 1, 22, hidden)
                self.by.unseen |= hidden
            self.page.words(name, window.x + wide / 2, self.y + window.tall + 34, "note", size=25, align="middle")
        self.y += tall + 34

    def plates(self, places):
        """Every place up close, each on a cut of its own that shows its gap in full."""
        from gde.sections import across, seen_from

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
                centre = middle @ axes[:2].T
                window = Window(centre - half, centre + half, x, top + 96, wide, exact=True, most=40)
                path, _ = self.by.section(axes, middle @ axes[2], window, 2.6)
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

    def key(self, entries):
        wide = (self.inner - 2 * self.gap) / 3
        for i, (colour, name, says, draw) in enumerate(entries):
            gauge.swatch(self.page, self.edge + (i % 3) * (wide + self.gap), self.y + (i // 3) * 104, colour, name, says, draw)
        self.y += (len(entries) + 2) // 3 * 104 - 38


def draw(path, args, pair, step, steps, models, axes, at, low, high):
    from gde.sections import outlines, seen_from

    wears = looks.named("survey")
    page = Page(WIDE, wears)
    folder = Path(path).parent
    peak = max((one.sides[1].spread.max() for one in steps), default=0) or 1  # what's only gone shows in yellow, and would leave everything else pale
    height = at @ axes[2]
    drawer = Drawer(folder, pair, step, peak, args.engine)
    names = [said(name + ".") if name == path.stem else name for name, path in args.models]
    newest = names[step.first + 1 if step else -1]
    places = list(enumerate(step.places[:args.places])) if step else []
    if args.bare:
        sheet = Sheet(drawer, page, 24, 90, 40)
        sheet.main(axes, height, low, high, places)
        sheet.y += 30
        sheet.plates(places)
        page.panel(0, 0, WIDE, sheet.y, wears.colours["ground"], z=-9)
        paint.paint(page.marks, WIDE, sheet.y, 1, path)
        return
    title, size = fitted(args.part or newest, "serif", 150, INNER)
    sheet = Sheet(drawer, page, 100)
    page.words(title, EDGE - size * 0.04, 100 + 96, "name", size=size)
    through = "through the largest change" if step and not (args.plane or args.mark or args.part) else "open"
    says = f"Cut {through}, seen from {seen_from(axes)}." + (f" {newest} is drawn over {names[step.first]}." if step else "")
    says, small = fitted(says, "text", 30, INNER)
    page.words(says, EDGE + 2, 270, "body", "soft", small)
    sheet.y = 332
    sheet.main(axes, height, low, high, places)
    sheet.y += 128
    trace = [line @ axes[:2] + height * axes[2] for line, _, _ in outlines(pair[-1], axes, height) if np.ptp(line, axis=0).max() > drawer.size * 0.04]

    def chapter(sheet, trace, heading):
        one = sheet.by.step
        many = list(enumerate(one.places[:args.places]))
        side = one.sides[1]
        page.words(heading, EDGE, sheet.y, "title", size=54)
        counted = f"{one.count} place{'' if one.count == 1 else 's'}, {told(100 * side.areas.sum() / side.total)} % of its surface"
        page.words(counted, WIDE - EDGE, sheet.y, "body", "soft", 30, "right")
        sheet.y += 44
        sheet.views(trace, many)
        sheet.y += 78
        sheet.plates(many)

    if step:
        chapter(sheet, trace, "Where it changed")
        for other in steps:
            if other is step or not other.places:
                continue
            two = models[other.first:other.first + 2]
            more = Sheet(Drawer(folder / f"step{other.first}", two, other, peak, args.engine), page, sheet.y + 40)
            more.by.folder.mkdir()
            chapter(more, [], f"{names[other.first]} to {names[other.first + 1]}")
            drawer.skins |= more.by.skins
            drawer.unseen |= more.by.unseen
            sheet.y = more.y

        def gap(x, y):
            gauge.gap(page, (x + 2, y + 33), (x + 64, y + 33))

        def skin(x, y):
            page.line([(x, y + 50), (x + 20, y + 22), (x + 44, y + 30), (x + 66, y + 10)], 3, "ink")

        def redder(x, y):
            page.panel(x, y, 66, 66, "ink")
            page.panel(x + 2.4, y + 2.4, 61.2, 61.2, "new", blend=[(0, "#f6dcd9"), (1, "new")])

        entries = [("kept", "Stayed", "solid in both versions", None), ("new", "New", f"only in {newest}", None), ("gone", "Gone", f"only in {names[step.first]}", None),
                   (None, f"{told(peak)} mm", "redder is further, up to that", redder), (None, "A gap", "to the nearest surface", gap)]
        if drawer.skins:
            entries.append((None, "A line alone", "a skin with nothing behind it", skin))
        if drawer.unseen:
            entries.append((None, "An open number", "the place is out of sight there", lambda x, y: gauge.number(page, (x + 33, y + 33), 1, 22, True)))
    else:
        entries = [(drawer.wash(part), fitted(pair[-1].parts[part], "strong", 30, 330)[0], "", None) for part in drawer.shown[:len(WASHES)]] if len(pair[-1].parts) > 1 else []
    sheet.key(entries)
    page.panel(0, 0, WIDE, sheet.y + 90, wears.colours["ground"], z=-9)
    paint.paint(page.marks, WIDE, sheet.y + 90, FINER, path)
