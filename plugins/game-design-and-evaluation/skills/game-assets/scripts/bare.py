"""A model without its paint, beside what it should look like from the same side. Paint hides what was never built."""

import math
from pathlib import Path
import re

import numpy as np

from facts import limits
from looks.survey.plates import Plate
import measure
from measure import Problem
import picture
import studio
from studio import shown
import wants

VIEWS = ("front", 0), ("left side", 90), ("back", 180)
ENDS = {0: ("its right", "its left"), 90: ("its front", "its back")}  # from the back the outline is the front's, the other way round
HEAD = re.compile(r"(?<![a-z])(head|face|facial|skull)(?![a-z])")
EYES = re.compile(r"(?<![a-z])(eye(?!let)|iris|pupil|lash|brow(?!n))")
FEATURES = re.compile(EYES.pattern + r"|(?<![a-z])(nose|nostril|mouth|lips?(?![a-z])|muzzle|snout|beak)")


class Drawn:
    """What was drawn of a model: its front, left side and back at one scale, and some of it up close."""

    def __init__(self, paths, only):
        self.sides, self.close, self.path = None, [], None
        for path in paths:
            try:
                figures, three = picture.sides(picture.artwork(path))
            except Problem:
                if only:
                    raise
                continue  # it only lies here, nobody named it
            if three is None:
                if only:
                    raise Problem(f"{Path(path).name} doesn't show three equally tall figures in one row or column, the front, the left side and the back, on a plain background with room between them. --sides none goes on without it")
            elif not self.sides:
                figures = [(rgb, ink, box) for box, rgb, ink in figures]
                self.sides, self.path = [figures[i][:2] for i in three], path
                tall, full = len(self.sides[0][0]), colour(self.sides[0])
                # Grey ones are close-ups of its shape. Where the whole sheet is grey, the larger ones are.
                self.close = [f for f in figures if (len(f[0]) > tall * 1.08 if full < 0.07 else len(f[0]) > tall / 2 and colour(f) < full / 3)][:2]
                if len(self.close) == 2 and evenness(self.close[1][1]) > evenness(self.close[0][1]):
                    self.close.reverse()  # the front first


class Sheet:
    """The front, the left side and the back of a thing as somebody drew them, laid over the model at one scale."""

    def __init__(self, figures, tall):
        self.figures = [rgb for rgb, _ in figures]
        self.inks = [ink.astype(np.float32) for _, ink in figures]
        # Seen level, a thing is as tall from every side, so their heights give the one scale all three share.
        self.dots = float(np.median([len(figure) for figure in self.figures])) / tall
        self.middle, self.mirrored = [0.0] * 3, [False] * 3

    def at(self, i, across, up, drawn):
        """What's drawn at these places, in metres from the middle of the model and up from the ground, and NaN beside the drawing."""
        h, w = drawn.shape[:2]
        x = (across - self.middle[i]) * self.dots * (-1 if self.mirrored[i] else 1) + w / 2 - 0.5
        y = h - up * self.dots - 0.5
        inside = (x > -1) & (x < w) & (y > -1) & (y < h)
        return np.where(inside[..., None], picture.sample(np.atleast_3d(drawn), np.stack([x, y], 2)), np.nan)

    def ink(self, i, across, up):
        return np.nan_to_num(self.at(i, across, up, self.inks[i])[..., 0]) > 0.5

    def tile(self, i, across, up):
        found = self.at(i, across, up, self.figures[i])
        return shown(np.where(np.isnan(found), np.median(picture.rim(self.figures[i]), 0), found))

    def line_up(self, i, solid, across, up):
        """Slide one figure along the ground to where most of it lies on the model, and say how much of the two is the same."""
        step, best = across[0, 1] - across[0, 0], (-1.0, 0.0, False)
        more = int(self.inks[i].shape[1] / self.dots / step) + 1  # room beside the model for all of the drawing, wherever it comes to lie
        solid = np.pad(solid, ((0, 0), (more, more)))
        n = solid.shape[1]
        across, up = np.broadcast_to(across[0, 0] + step * (np.arange(n) - more), solid.shape), np.broadcast_to(up[:, :1], solid.shape)
        for mirrored in (False, True)[: 1 + (i == 1)]:  # a side may well have been drawn from the other one
            self.mirrored[i], self.middle[i] = mirrored, 0.0
            drawn = self.ink(i, across, up)
            agree = np.fft.irfft((np.fft.rfft(solid, 2 * n) * np.conj(np.fft.rfft(drawn, 2 * n))).sum(0), 2 * n)
            shift = int(agree.argmax())
            same = agree[shift] / max(drawn.sum() + solid.sum() - agree[shift], 1)
            if same > best[0] + 0.02:
                best = same, (shift - 2 * n * (shift > n)) * step, mirrored
        same, self.middle[i], self.mirrored[i] = best
        return float(same)

    def reach(self):
        """How far the drawn sides come from the middle of the model, once they're lined up."""
        return max(abs(middle) + ink.shape[1] / self.dots / 2 for middle, ink in zip(self.middle, self.inks))


class Places:
    """Where the dots of a square view lie, in metres across from the middle of the model and up from the ground."""

    def __init__(self, subject, size):
        self.middle, self.size = (subject.low + subject.high) / 2, size
        self.ground = float(subject.low[2])

    def __call__(self, center, radius, turn):
        right = np.array([math.cos(math.radians(turn)), math.sin(math.radians(turn)), 0])
        step = radius * studio.SPARE / self.size
        x, y = np.meshgrid((np.arange(self.size) + 0.5 - self.size / 2) * step, (self.size / 2 - np.arange(self.size) - 0.5) * step)
        return x + (center - self.middle) @ right, y + center[2] - self.ground


def head(parts, size):
    """Where its head is and how far round that, by what somebody called its bones, parts and materials, or None. Last how far off somebody else's begins to be in the way."""
    names = [g.name for p in parts if p.owner.type == "MESH" for g in p.owner.vertex_groups] + [p.name for p in parts] + [m.name for p in parts for m in p.materials if m]

    def places(called):
        found = []
        for name in called:
            try:
                found.append(measure.positions(parts, measure.select(parts, name)))
            except Problem:  # it moves nothing by itself
                continue
        return found

    plain = {name: re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name).lower() for name in names}
    for named, grown in (HEAD, 1), (FEATURES, 1.7):
        if named is FEATURES and not any(EYES.search(name) for name in plain.values()):  # a mouth alone doesn't say how big a head is
            break
        called = sorted(filter(lambda name: named.search(plain[name]), plain), key=len)
        ways = [called]  # all its features together
        if named is HEAD and called:
            # The shortest is the head itself or, as in "Face | Brow" and "Face | Ear", one of its pieces, which all begin with its name. Otherwise it's the next that has a place.
            short = plain[called[0]]
            begins = re.compile(re.escape(short[: named.search(short).end()]) + "(?![a-z])")
            ways = [[name for name in called if begins.match(plain[name])]] * (begins.fullmatch(short) is None) + [[name] for name in called]
        found = next(filter(None, map(places, ways)), None)
        before = None
        if found and named is HEAD:
            found, before = together(found)
        if found:
            points = np.concatenate(found)
            low, high = points.min(0), points.max(0)
            low[2] = max(low[2], high[2] - 1.3 * max((high - low)[:2]))  # long hair hangs from a head, and isn't what people look at
            return (low + high) / 2, max(max(high - low) * 0.54 * grown, size * 0.01), before
    return None


def together(pieces):
    """The first and all that lie close around it, because a file can hold more than one figure, and half the way to the next one."""
    boxes = [(points.min(0), points.max(0)) for points in pieces]
    (low, high), taken = boxes[0], {0}
    while more := [i for i, box in enumerate(boxes) if i not in taken and np.maximum(box[0] - high, low - box[1]).max() <= 0.2 * max(*(high - low), *(box[1] - box[0]))]:
        taken.update(more)
        low, high = np.min([low, *(boxes[i][0] for i in more)], 0), np.max([high, *(boxes[i][1] for i in more)], 0)
    away = [np.linalg.norm((box[0] + box[1] - low - high) / 2) for i, box in enumerate(boxes) if i not in taken]
    return [pieces[i] for i in sorted(taken)], min(away) / 2 if away else None


def look(view, album, subject, args, drawn):
    """What puts pairs on the page, what it should look like and then the model from the same side, mostly bare. Then what they say, and the studio that draws it bare unless its sides are among the pairs.
    view can't draw it painted any more afterwards."""
    size = album.side(4)
    places = Places(subject, size)
    middle, radius = places.middle, float(max(subject.high - subject.low)) / 2 * 1.06
    sheet, first, notes = None, 0, []
    tall = float(subject.high[2] - subject.low[2])
    if drawn.sides and tall > 0.02 * subject.size:
        sheet = Sheet(drawn.sides, tall)
        turns = (0, 90, 180, 270)
        tiles = view.series([(middle, radius, turn, 0, size) for turn in turns])
        first, same = turned(sheet, {turn: tile[..., 3] > 0.5 for turn, tile in zip(turns, tiles)}, places, middle, radius)
        radius = max(radius, sheet.reach())
        if not args.sides and min(same[:2]) < 0.5:
            notes.append(wants.OTHER.format(sheet=Path(drawn.path).name, front=same[0], side=same[1], file=wants.typed(drawn.path)))
            sheet, first, drawn.close = None, 0, []
            if args.found == drawn.path:
                args.beside = args.found = None
    elif args.sides and drawn.sides:
        raise Problem("it lies flat on the ground, so there's no height to lay its drawn sides over. --view above shows it --beside a drawing")

    def whole(turn, up=0):
        return middle, radius, turn + first, up

    def pair(how, says, side=size, before=None):
        return [Plate(view.shoot(*how, side, before), says), (*how, side, before)]

    # A pair is a picture and either another one or how to take one of the bare model.
    before = None
    if args.near:
        focus, named = studio.frame(subject, args.near), args.near if isinstance(args.near, str) else "that place"
    else:
        focus, named = head(subject.parts, subject.size), "its head"
        if focus:
            *focus, before = focus
    close = [] if args.near else drawn.close
    two = focus or len(close) > 1
    near = []
    for i, (turn, says, side) in enumerate(zip((0, 90), (named[:1].upper() + named[1:] if focus else "All of it", "From its left"), album.pair() if two else [album.side(2)])):
        how = (*focus, turn + first, 0) if focus else whole(turn)
        # One alone is the front if its two halves match. More than one start there.
        at = i - (len(close) == 1 and evenness(close[0][1]) < 0.85)
        if at in range(len(close)):
            near.append([Plate(alone(close[at][0], side), says), (*how, side, before)])
        elif two or sheet:
            near.append(pair(how, says, side, before))
        else:  # over the whole page, in the shape of the model
            long = subject.high - subject.low
            turn, up = 320, 12 if long[2] > 0.15 * max(long) else 40  # a flat thing shows itself from above
            center, wide, high = studio.shown_from(studio.every_point(subject), turn, up)
            shape = min(1, high / wide)
            near.append(pair((center, max(wide, high) / studio.SPARE, turn, up), says, [side, int(side * shape)]))
    design = Path(args.beside) if args.beside and (args.beside != drawn.path or args.crop) else None
    pairs, told = [], [f"{named} from its left"] if two else []
    if design:
        left, art, same, right = studio.study(view, subject, args, size)
        pairs.append([art, same])
        told.append(f"the design, {design.name}{' (the oldest picture here, --beside names another or none)' * bool(args.found)}, and the model {args.seen}")
        if not sheet:
            pairs.append([left, right])
            told.append("the model turned 20 degrees either way")
    if args.near:
        pairs += [pair((*focus, 40 + first, 5), "Between front and left"), pair((*focus, 270 + first, 0), "From its right")]
        told.append("between the two; from its right")
    elif sheet and len(pairs) % 2 == 0:  # with the three that were drawn that fills the row
        pairs.append(pair(whole(40, 5), "Between front and left"))
        told.append("between front and left")
    bare = studio.Studio(view.scratch, subject.size, type(args)(**{**vars(args), "style": "clay", "view": None}), view.notes)
    bare.fixed = view.fixed  # the person added for scale has modifiers of its own
    if sheet and not args.near:
        same, gaps = [], []
        facing = {turn: next(name for name, at in studio.TURNS if at == (turn + first) % 360) for _, turn in VIEWS}
        if first:
            notes.append(wants.FACES.format(side=facing[0]))
        tiles = bare.series([(*whole(turn), size) for _, turn in VIEWS])
        for i, (name, turn) in enumerate(VIEWS):
            across, up = places(middle, radius, turn)
            tile = tiles[i]
            solid = tile[..., 3] > 0.5
            share = sheet.line_up(i, solid, across, up)
            ink = sheet.ink(i, across, up)
            if turn in ENDS:
                same.append(f"{name} {share:.0%}")
                gaps += differences(ink, solid, up[:, 0], float(across[0, 1] - across[0, 0]), name, ENDS[turn])
            pairs.append([Plate(sheet.tile(i, across, up), f"{name.capitalize()}, as drawn"), Plate(outlined(tile, ink), f"As built, {facing[turn]} in the file" if first else "As built, with that outline").of(name.capitalize())])
        told.append("its front, left side and back as drawn")
        if sheet.mirrored[1] and len(drawn.close) > 1:  # its head was drawn from that other side too
            near[1][0] = near[1][0]._replace(dots=near[1][0].dots[:, ::-1])
        notes.append(wants.OUTLINE.format(sheet=Path(drawn.path).name, same=", ".join(same)) + "".join(f"\n- {text}" for _, text in sorted(gaps, reverse=True)[:4]))

    def taken(one):
        for plate in one:
            yield plate if isinstance(plate, Plate) else Plate(bare.shoot(*plate), "Without its paint", f"{one[0].says}, without its paint")

    closer, rest = ([plate for one in some for plate in taken(one)] for some in (near, pairs))
    notes.insert(0, f"top rows: {named if focus else 'all of it'}, large" + "".join(f"; {one}" for one in told) + (f". {wants.TURNED}" if design and not sheet else ""))
    if not focus:
        notes.append(wants.CLOSER)
    if design and args.found and not sheet and limits.guess(subject.high - subject.low, 0) != "place":
        notes.append(wants.SIDES.format(art=design.name, folder=wants.typed(design.parent)))
    return [lambda: (album.close if two else album.row)(closer), lambda: studio.in_rows(album, rest)], notes, None if sheet or args.near else bare


def colour(figure):
    """How far a figure is from grey."""
    rgb, ink = figure[:2]
    return np.ptp(rgb, 2)[ink].mean()


def evenness(ink):
    """How much of a figure's outline its left half shares with its right, up to 1."""
    return (ink & ink[:, ::-1]).sum() / (ink | ink[:, ::-1]).sum()


def alone(figure, size):
    """One figure off a sheet, in the middle of a square of its own background."""
    left, top, right, bottom = picture.box(~picture.paper(figure), 0.03)
    tile = np.ones((size, size, 3), np.float32) * np.median(picture.rim(figure), 0)
    figure = figure[top:bottom, left:right]
    scale = size / max(figure.shape[:2])
    tall, wide = (max(1, round(side * scale)) for side in figure.shape[:2])
    y, x = (size - tall) // 2, (size - wide) // 2
    tile[y : y + tall, x : x + wide] = studio.scaled(figure, wide, tall)
    return shown(tile)


def turned(sheet, solids, places, middle, radius):
    """How far round the model has to be seen for its sides to be the drawn ones, 0 unless another way is plainly better, and how much of each is the same then. Leaves them lined up that way."""

    def lined_up(way):
        return [sheet.line_up(i, solids[(turn + way) % 360], *places(middle, radius, turn)) for i, (_, turn) in enumerate(VIEWS)]

    scores = {way: sum(lined_up(way)) for way in (0, 90, 270)}
    best = next(way for way, score in scores.items() if score > max(scores.values()) - 0.02)  # many things look the same from both their sides, and no rounding is to choose then
    way = best if scores[best] > 1.25 * scores[0] else 0
    return way, lined_up(way)


def outlined(tile, ink):
    """The drawn outline in red over a picture of the model."""
    tile = tile.copy()
    tile[picture.spread(ink, 1) & ~ink] = (1, 0.1, 0.05, 1)
    return tile


def differences(drawn, built, up, step, view, ends):
    """(how much, where) for every stretch where one outline lies well inside or outside the other."""
    out, tall = [], float(up[drawn.any(1)].max(initial=step))
    for from_right, end in enumerate(ends):
        reach = []
        for mask in (drawn, built):
            mask = mask[:, ::-1] if from_right else mask
            reach.append(np.where(mask.any(1), mask.argmax(1), np.nan) * step)
        gap = np.nan_to_num(reach[0] - reach[1])  # above nothing where the model reaches further out
        off = np.where(np.abs(gap) > 0.03 * tall, np.sign(gap), 0)
        starts = np.flatnonzero(np.diff(off, prepend=0))
        for start, stop in zip(starts, [*starts[1:], len(off)]):
            long = (stop - start) * step
            if off[start] and long > 0.04 * tall:
                far = float(np.median(np.abs(gap[start:stop])))
                out.append((far * min(1, long / tall / 0.1), f"from the {view}, {measure.length(far)} too {'wide' if off[start] > 0 else 'narrow'} toward {end}, {max(up[stop - 1], 0) / tall:.0%} to {min(up[start] / tall, 1):.0%} of the way up"))
    return out
