"""What suits the model in front of the camera: the angle, the lens, the balance of the lamps, the colour behind it and the set-up itself.

Plain numbers from what reading.py found, without Blender.
"""
from __future__ import annotations

import math

import numpy as np

from ties import highest, highest_first

from . import framing, places, reading
from .colours import LUMA, as_seen, blend, light_of, tint
from .setups import GROUNDS, SETUPS

GRID = 80  # dots across the small pictures that angles are compared by
AROUND = range(-180, 180, 15)
UP = (-8, 2, 10, 18, 28, 40, 55)
SHADED = 1.3  # how much light a surface gets for each part that comes straight from a lamp: less for what is in the way, more for what the floor gives back
GLINT = 3.0  # how bright something mirrored counts at most. More than that is white all the same
EYES, TALL = 1.62, 2.5  # metres: how high a person's eyes are, and how tall a thing is that they look up at
# How much each thing counts that speaks for an angle: how large what's worth seeing is in the picture, how much of it can be seen at all, how
# much of it is at the near end, how many of its sides show, its face, its front, and how natural it is to stand there.
COUNTS = {True: (0.21, 0.19, 0.03, 0.16, 0.26, 0.05, 0.17), False: (0.26, 0.20, 0.06, 0.15, 0.0, 0.19, 0.16)}


# --- the angle ---------------------------------------------------------------------------------------------------------------------------


def visible(model, around, up, some=slice(None), focus=None):
    """Which of a model's points can be seen from there, and how squarely each of them faces the camera. focus: a spot to look at from close by."""
    turn = framing.axes(around, up)
    middle, half = (model.middle, np.abs((model.tips - model.middle) @ turn[:, :2]).max()) if focus is None else (focus.at, focus.reach * 1.6)
    local, square = (model.points[some] - middle) @ turn, model.normals[some] @ turn[:, 2]
    side = half * 2.02 / GRID
    at = np.floor(local[:, :2] / side + GRID / 2).astype(int)
    there = ((at >= 0) & (at < GRID)).all(1) & ((square > 0) | ~model.single[some])
    dot, depth = at[:, 1] * GRID + at[:, 0], local[:, 2]
    nearest = np.full(GRID * GRID, -np.inf)
    order = np.flatnonzero(there)[np.argsort(depth[there])]
    nearest[dot[order]] = depth[order]  # the last one written to a dot is the nearest
    seen = np.zeros(len(local), bool)
    seen[there] = depth[there] >= nearest[dot[there]] - 2.5 * side
    return seen, np.abs(square)


def natural(model):
    """How far up a person would look at it from. Something on a table is looked down on, and something as tall as a house is looked up at."""
    return float(np.interp(math.log10(max(model.tall, 1e-3)), [-1, -0.3, 0.3, 1.2], [24, 17, 7, 4]))


def heading(model):
    """The way a model faces, in degrees round from the front."""
    return math.degrees(math.atan2(model.face.toward[0], -model.face.toward[1])) if model.face else 0.0


def angles(model):
    """Every way to look at it, as (score, around, up), the best first. The best one shows the most of what there is to see, from more than one
    side and with its face toward us, from about where somebody would stand."""
    some = slice(None, None, max(1, len(model.points) // 14000))
    area, weight = model.area[some], model.area[some] * (0.15 + model.worth[some])
    face = model.near(model.face, some) if model.face else np.zeros(len(area), bool)
    # Anybody can bend down to a small thing. Nobody looks down on a train, so the taller it is, the more that counts against an angle.
    usual, bends = natural(model), np.interp(model.tall, [0.5, 6], [17, 8])
    far = max(1.1 * model.size * lens(model) / framing.FILM, 0.9 * model.size)  # about where the camera will stand
    ways, marks = [(around, up) for around in AROUND for up in UP], []
    for around, up in ways:
        sees, square = visible(model, around, up, some)
        near = (model.points[some] - model.middle) @ framing.toward(around, up)
        shown = np.where(sees, square, 0) * weight * np.clip(far / (far - np.minimum(near, 0.5 * far)), 0.6, 1.7) ** 2  # what's near fills more of the picture
        sides = shown @ np.abs(model.normals[some])  # how much of the picture shows its left or right, its front or back, and its top
        turned, off_usual = abs(around), (up - usual) / (bends * (1.0 if up > usual else 1.5))
        off = math.degrees(math.acos(float(np.clip(model.face.toward @ framing.toward(around, up), -1, 1)))) if model.face else 180
        marks.append((
            shown.sum(),
            weight[sees & (square > 0.2)].sum(),
            shown[near > np.quantile(near, 0.99) - 0.3 * np.ptp(np.quantile(near, (0.01, 0.99)))].sum(),
            min((1 - sides.max() / max(sides.sum(), 1e-12)) / 0.45, 1),
            np.interp(off, [12, 28, 55, 100], [0.72, 1, 0.8, 0]) * (sees & face) @ area / max(face @ area, 1e-9),
            np.interp(turned, [0, 20, 50, 100, 180], [0.75, 1, 0.95, 0.35, 0]) + 0.02 * (around < 0),
            math.exp(-(off_usual**2)) - 0.15 * off_usual**2,  # the farther off, the worse, without end
        ))
    marks = np.array(marks)
    marks[:, [0, 1, 2, 4]] /= np.maximum(marks[:, [0, 1, 2, 4]].max(0), 1e-12)
    score = marks @ COUNTS[model.face is not None]
    return [(float(score[i]), *ways[i]) for i in highest_first(score)]


def best(models):
    """The one angle that shows these best, each for itself and all from the same side, so that they can be compared."""
    total = {}
    for model in models:
        if not hasattr(model, "angles"):
            model.angles = angles(model)  # it takes a while and doesn't change
        for score, *way in model.angles:
            total[tuple(way)] = total.get(tuple(way), 0) + score / model.angles[0][0]
    return list(total)[highest(list(total.values()))]


def parts(model):
    """The parts worth a picture of their own besides its face, the most telling first. That is whatever catches the eye from its best side: rich,
    large, turned toward us and near the middle, as a lens, a lock or a dial is. After it come other places worth going near, no two of a kind in a row."""
    if not hasattr(model, "parts"):
        some = slice(None, None, max(1, len(model.points) // 14000))
        around, up = best([model])
        points, worth = model.points[some], model.worth[some]
        if model.face:
            worth = np.where(model.near(model.face, some), 0, worth)
        sees, square = visible(model, around, up, some)
        flat = (points - model.middle) @ framing.axes(around, up)[:, :2]
        off = np.linalg.norm(flat / np.abs((model.tips - model.middle) @ framing.axes(around, up)[:, :2]).max(0), axis=1)
        pull, reach = np.where(sees, square, 0) * worth * model.area[some], reading.SPOT * model.size
        tried = np.flatnonzero(pull > 0)
        tried = tried[:: max(1, len(tried) // 250)]
        found = tried[highest([pull[np.linalg.norm(points - points[i], axis=1) < reach].sum() * math.exp(-((off[i] / 0.8) ** 2)) for i in tried])]
        weight = pull * (np.linalg.norm(points - points[found], axis=1) < reach)
        first = reading.Spot("", weight @ points / weight.sum(), reach, reading.facing(model.normals[some], weight))
        rest = [spot for spot in _worth_going_to(model) if np.linalg.norm(spot.at - first.at) > 1.1 * max(reach, spot.reach)]
        model.parts = [spot._replace(name=f"detail {i}") for i, spot in enumerate((first, *rest), 1)]
    return model.parts


def _worth_going_to(model):
    searches = [places.Search(one) for one in model.each or [model]]
    found = [place for search in searches for place in (*search.find(), *search.sights()) if place.kind != "face"]
    return [reading.Spot(place.name, place.at, 1.35 * place.reach, place.toward) for place in places.enjoyed(places.choose(found, 14)[0])]


def toward(model, spot):
    """From where a part is seen best: from in front of it and a little aside, with nothing in the way."""
    steep = math.degrees(math.asin(float(np.clip(spot.toward[2], -1, 1))))
    ahead = heading(model) if abs(steep) > 70 else math.degrees(math.atan2(spot.toward[0], -spot.toward[1]))
    here = model.near(spot)
    worth = model.worth * model.area * here
    ranked = []
    for aside in (0, -25, 25, -50, 50, -80, 80, 120, 180):
        for up in (4, 16, 30, 48):
            sees, square = visible(model, ahead + aside, up, focus=spot)
            shows = np.where(sees, square, 0) @ worth / max(worth.sum(), 1e-12)
            likes = np.interp(abs(aside), [0, 25, 50, 180], [0.9, 1, 0.9, 0.5]) * math.exp(-(((up - np.clip(steep * 0.6, 8, 40)) / 30) ** 2))
            ranked.append((float(shows * likes), ahead + aside, up))
    return max(ranked)[1:]


# --- the camera --------------------------------------------------------------------------------------------------------------------------


def afloat(model):
    """Whether it surely can't stand by itself, as a blade can't, so that it hangs in the air to be looked at: something to be held in a hand, slim, and with
    its weight beside its foot or balanced on a point. Nobody with bones or a face is such a thing."""
    if not hasattr(model, "afloat"):
        slim = model.size < 2 and np.ptp(model.tips[:, :2], axis=0).max() < 0.5 * model.tall
        model.afloat = bool(slim and not model.boned and model.face is None and places.steady(model) < 0.6)
    return model.afloat


def ground_itself(model):
    """Whether it's a piece of ground, which has nothing below, so that one looks down on it. As much of a solid body faces up as down."""
    lies = model.area * model.normals[:, 2]
    broad = np.ptp(model.tips[:, :2], axis=0).max() > 2 * model.tall
    return bool(broad and np.abs(lies).sum() > 0.2 and lies.sum() > 0.45 * np.abs(lies).sum())


def raised(model, high):
    """How many metres high a stand is that a light asks for in halves of the model's size. One for something large is no higher than one can see over."""
    return min(high * model.size / 2, 0.9)


def stand(model, tall):
    """Points round the edge of a stand of that many metres under a model, and as far down it as should be seen of it. Its radius is that of a circle."""
    wide = max(1.10 * float(np.linalg.norm(model.points[:, :2] - model.middle[:2], axis=1).max()), 0.35 * model.size / 2)
    turns = np.linspace(0, 2 * math.pi, 24, endpoint=False)
    base = [model.middle[0], model.middle[1], model.low[2]]
    return np.concatenate([np.stack([wide * np.cos(turns), wide * np.sin(turns), np.full(24, -down)], 1) + base for down in (0, min(tall, 0.12 * model.size))])


def balls(model, around):
    """Where two balls stand on the floor to the right of a model, seen from there, and how large they are. They're no part of it, but its measure."""
    right, reach = framing.axes(around, 0)[:, 0], 0.075 * model.size
    edge = ((model.tips - model.middle) @ right).max()
    return [model.middle * [1, 1, 0] + right * (edge + away * reach) + [0, 0, model.low[2] + reach] for away in (1.7, 4.0)], reach


def lens(model):
    """Millimetres. A small thing is held at arm's length and seen through a long lens. A large one fills the view of whoever stands before it."""
    return float(np.interp(math.log10(model.size), [-1, -0.3, 0.4, 1.0, 1.6], [100, 85, 70, 40, 24]))


def spot_of(view, model):
    """The part of a model that a view is on, or nothing where that's the whole of it. A thing without a face shows what tells most about it."""
    if view.on in ("all", "feet"):
        return None
    if view.on == "face":
        return model.face or parts(model)[0]
    return next((spot for spot in parts(model) if spot.name == view.on), None)


def shoot(view, model, shape, floor, swing=0.0, tips=None, hangs=False, slide=(0.0, 0.0)):
    """A view worked out for this model. swing: how many degrees to either side it has to stay in the picture for, as when it turns.
    tips: what has to be in the picture, where the model reaches farther than it does standing still. hangs: whether it hangs in the air, as afloat() tells.
    slide: how far to slide the picture to the right and up, as far as there's room for that."""
    spot = spot_of(view, model)
    around, up = view.around, view.up
    if spot is not None and spot is model.face:  # a face is met at its own height, from a little to one side
        side = math.copysign(26, (best([model])[0] - heading(model) + 180) % 360 - 180 or -1)
        way = heading(model) + side, 4
    else:
        way = best([model]) if spot is None else toward(model, spot)
    around, up = way[0] if around is None else around, way[1] if up is None else up
    height, lean = view.height if view.rise is None else float(np.clip(view.rise * model.tall, 0.02, 0.6)), view.lean or 0.0
    if spot is None and view.up is None and height is None and not model.scenery:
        if ground_itself(model):
            up = max(up, 14.0)
        elif model.tall > TALL:
            height = EYES  # whoever stands before it looks up at it
    if hangs:
        floor = None
        if height is not None:  # there is no floor to hold the camera at
            height, up = None, -14
        if view.lean is None and spot is None and view.on == "all" and view.around is None:
            lean = float(np.clip(0.8 * math.degrees(math.atan2(*shape)), 12, 48)) * (-1 if around <= 0 else 1)
    if spot is not None:
        points = spot.at + 0.86 * spot.reach * reading.around(60)
    elif view.on == "feet":
        low = model.points[:, 2] <= model.low[2] + max(0.16 * model.tall, 1e-3 * model.size)
        points = model.points[low & (np.abs(model.points - model.middle) <= np.ptp(model.tips, axis=0) / 2 + 1e-6).all(1)]
    else:
        points = model.tips if tips is None else tips
    if swing:
        turns = np.radians(np.linspace(-swing, swing, max(3, int(swing / 8) | 1)))
        x, y, z = (points - [*model.middle[:2], 0]).T
        points = np.concatenate([np.stack([x * np.cos(t) - y * np.sin(t), x * np.sin(t) + y * np.cos(t), z], 1) for t in turns]) + [*model.middle[:2], 0]
    under = 0.03 if spot is None and floor is not None else 0  # a little more room below it, where its shadow lies
    eye, up = framing.stand(points, around, up, view.lens or lens(model), shape, (view.room, view.room, view.room, view.room + under), floor, height, view.least, lean, view.far)
    eye, way = framing.slid(eye, points, shape, slide) if any(slide) else eye, framing.toward(around, up)
    front, back = (points @ way).max(), (points @ way).min()
    sharp = front - (front - back) / 3  # a third of the way in, from where it looks sharp as far before as behind
    if spot is not None:
        sees, _ = visible(model, around, up, focus=spot)
        if (sees & model.near(spot)).any():
            sharp = np.quantile(model.points[sees & model.near(spot)] @ way, 0.75)
    return framing.Shot(view.name, eye, around, up, max(float(eye.at @ way - sharp), 0.05 * eye.far), view.open, lean, view.least, spot.name if spot is not None else "")


# --- light -------------------------------------------------------------------------------------------------------------------------------


def hues(model):
    """The colours a model is made of, as (hue in degrees, share of it), the most of it first. Red is near 25, yellow 95, green 145, blue 260."""
    seen = as_seen(model.colours)
    strong, hue = np.hypot(seen[:, 1], seen[:, 2]), np.degrees(np.arctan2(seen[:, 2], seen[:, 1])) % 360
    left = np.bincount((hue // 15).astype(int) % 24, model.area * np.clip((strong - 0.035) / 0.05, 0, 1), 24)
    left = (np.roll(left, 1) + 2 * left + np.roll(left, -1)) / 4  # so that a colour that falls between two counts as one
    found = []
    while len(found) < 4 and left.max() > 0.03:
        i = highest(left)
        near = [(i + step) % 24 for step in (-2, -1, 0, 1, 2)]
        found.append((i * 15 + 7.5, float(left[near].sum())))
        left[near] = 0
    return found


def traits(model):
    """What kind of thing it is, in the words that a ground says it suits."""
    own, pale = hues(model), model.light
    hue, share = own[0] if own else (0, 0)
    glows = model.glow > 0.6
    found = set()
    if model.drawn > 0.5:
        found.add("drawn")
    if model.area[glows].sum() > 0.015:
        red, _, blue = model.area[glows] @ model.colours[glows]
        found.add("warm glow" if red > blue else "cold glow")
    if model.share("metal") > 0.5:
        found.add("gold" if share > 0.3 and 35 < hue < 110 else "steel")
    elif share > 0.3 and 20 < hue < 80 and model.drawn < 0.5:
        found.add("wood")
    if model.share("clear") > 0.3:
        found.add("glass")
    if model.size > 10:
        found.add("huge")
    if model.face:
        found.add("living")
    if pale < 0.09:
        found.add("dark")
    if pale > 0.4:
        found.add("pale")
    if share > 0.25 and (hue < 45 or hue > 340):
        found.add("red")
    if share > 0.25 and 75 < hue < 150:
        found.add("yellow")
    if len(own) > 2:
        found.add("colourful")
    return found


def ground(model, night=False):
    """The name of the ground that sets a model off. Its outline has to stand out in brightness or in colour, the two have to go together, and
    some grounds are known to flatter some things. night: whether only a dark one will do."""
    around, up = best([model])
    sees, square = visible(model, around, up)
    lit = np.clip(model.colours * wanted(model, 1.0) / max(model.light, 0.004), 0, 1)  # as it will come out
    seen, edge = as_seen(lit), model.area * sees * ((1 - square) ** 2 + 0.15)
    kind, own = traits(model), hues(model)
    marks = {}
    for name, one in GROUNDS.items():
        behind = as_seen(light_of(one.pool) * 0.6 + light_of(one.top) * 0.4)
        apart = edge @ np.clip(np.linalg.norm((seen - behind) * [1, 1.6, 1.6], axis=1) / 0.38, 0, 1) / max(edge.sum(), 1e-9)
        pool = as_seen(light_of(one.pool))
        strong, hue = np.hypot(*pool[1:]), math.degrees(math.atan2(pool[2], pool[1]))
        off = abs((hue - own[0][0] + 180) % 360 - 180) if own else 110
        together = float(np.interp(off, [0, 20, 45, 75, 110, 150, 180], [0.5, 0.7, 0.8, 0.6, 0.85, 1, 0.95])) if strong > 0.045 else 0.8  # a grey goes with everything
        together += 0.12 * any(abs((hue - other + 180) % 360 - 180) < 18 for other, _ in own[1:])  # and a colour it already has somewhere ties them together
        if night and pool[0] > 0.63:
            continue
        marks[name] = 1.1 * apart + 0.5 * together + 0.17 * len(kind & set(one.suits)) + 0.12 * ("huge" in kind) * ("huge" in one.suits)
    return list(marks)[highest(list(marks.values()))]


def balanced(light, model, around, ground_=None):
    """A light made to suit this model from this side. The large lamp stands where the model looks, so the side turned to us is modelled in
    shade. A dark model gets stronger edges and more light in its shadows, a pale one more shade to show its form.
    ground_: the ground somebody asked for, instead of the light's own or the one that suits the model best."""
    behind, sky, level = ground_ or light.ground, light.sky, light.level
    if light.ground is None:  # it goes with any ground, and what that gives back falls on the model too, in its shadows and along its edges
        behind = behind or GROUNDS[ground(model, light.night)]
        bright = as_seen(light_of(behind.pool or behind.foot))[0]
        lit = behind.pool or behind.foot
        sky = blend(5600, lit, 0.35), blend(5600, behind.foot, 0.35), light.sky[2] * float(np.interp(bright, [0.4, 0.65, 0.95], [0.7, 1.4, 2.6]))
        level *= float(np.interp(bright, [0.4, 0.95], [1, 1.3]))
        light = light._replace(lamps=tuple(lamp._replace(warm=blend(lamp.warm, lit, 0.45)) if abs(lamp.side) > 110 else lamp for lamp in light.lamps))
    if model.scenery or afloat(model):
        behind = behind._replace(rough=None)  # it brings the ground it stands on, or stands on none
    elif light.rough is not None and behind.rough is not None:
        behind = behind._replace(rough=light.rough)
    light = light._replace(ground=behind, sky=sky, level=level)
    if not light.most:
        return light
    mirrored = -1 if (around - heading(model) + 180) % 360 - 180 < -1 else 1
    more = lambda lamp: 1.0 if lamp.floor and abs(lamp.side) < 110 else float(np.interp(model.light, [0.03, 0.15, 0.5], [1.75, 1.1, 0.72]))
    wider = float(np.interp(model.share("metal"), [0.2, 0.8], [1, 1.35]))  # metal shows the lamp itself
    lamps = [lamp._replace(side=lamp.side * mirrored, power=lamp.power * more(lamp), soft=lamp.soft * (wider if lamp.floor and lamp.soft >= 3 else 1)) for lamp in light.lamps]
    turned = lambda things, **how: tuple(thing._replace(side=thing.side * mirrored, **how) for thing in things)
    return light._replace(lamps=tuple(lamps), cards=turned(light.cards), props=turned(light.props, flip=mirrored))


def strength(light, model, shot):
    """How many times as strong as written a light has to be for several versions of one model, told from which way their surfaces face and what those are
    made of. Measured one by one, each version would come out as bright as the others, and whether it is belongs to what one wants to see."""
    if not light.most:
        return 1.0
    some = slice(None, None, max(1, len(model.points) // 14000))
    sees, square = visible(model, shot.around, shot.up, some)
    weight = np.where(sees, square, 0) * model.area[some] * (model.glow[some] < 0.3)
    if weight.sum() < 0.05 * (np.where(sees, square, 0) * model.area[some]).sum() or not weight.sum():
        return 1.0
    weight, normals = weight / weight.sum(), model.normals[some]
    normals = normals * np.where(normals @ framing.toward(shot.around, shot.up) < 0, -1, 1)[:, None]
    above, below, power = light.sky
    above, below = tint(above) @ LUMA * power, 0.55 * tint(below) @ LUMA * power
    lit, mirrored = below + (above - below) * (0.5 + normals[:, 2] / 3), (above + below) / 2
    glint = lambda bright, wide: min(bright, GLINT) * wide / (4 * math.pi)  # what metal shows of something so bright that takes up so much of all there is round it
    for card in light.cards:
        wide = math.radians(card.wide) * math.radians(card.high) * math.cos(math.radians(card.up)) * 0.75
        lit = lit + card.power * wide / math.pi * np.maximum(normals @ framing.toward(shot.around + card.side, card.up), 0)
        mirrored += glint(card.power, wide)
    for lamp in light.lamps:
        soft = 0.5 * math.sin(math.radians(min(lamp.soft, 90) / 2))  # a large lamp reaches a little round the edge
        faces = normals @ framing.toward(shot.around + lamp.side, lamp.up)
        lit = lit + lamp.power * np.clip((faces + soft) / (1 + soft), 0, None)
        wide = 2 * math.pi * (1 - math.cos(math.radians(max(lamp.soft, 1) / 2))) * lamp.tall
        mirrored += glint(lamp.power * math.pi / wide, wide)
    metal, clear = model.metal[some], model.clear[some]
    bright = (model.colours[some] @ LUMA) * ((1 - metal) * (1 - 0.7 * clear) * SHADED * lit + metal * mirrored) + 0.04 * mirrored
    want, own = wanted(model, light.level), float(weight @ model.glow[some])  # what shines a little by itself needs less
    best = max(want - own, 0.3 * want) / max(float(weight @ np.minimum(bright, 1.5)), 1e-4)
    face = np.linalg.norm(model.points[some] - model.face.at, axis=1) < model.face.reach if model.face else np.zeros(len(bright), bool)
    return float(np.clip(min(best, room_to_white(bright, weight, light, face)), 0.15, light.most))


def room_to_white(bright, weight, light, face):
    """How many times as bright a model may still become until its brightest parts burn out. They keep their colour, and a face more than the rest."""
    left = np.inf
    for part, most in ((np.ones(len(bright), bool), light.burns), (face, 0.72)):
        if weight[part].sum() > 0:
            order = np.argsort(bright[part])
            top = bright[part][order][np.searchsorted(np.cumsum(weight[part][order]) / weight[part].sum(), 0.93)]
            left = min(left, most * min(light.level, 1.0) ** 0.5 / max(float(top), 1e-4))
    return left


def wanted(model, level):
    """How bright a model should come out on the whole. As its colours are, only less far apart, so that a black one can be seen and a white
    one keeps its form."""
    return level * 0.27 * (max(model.light, 0.004) / 0.27) ** 0.5


# --- the set-up --------------------------------------------------------------------------------------------------------------------------


def suited(model):
    """The set-up that suits a model, and why, in words."""
    shiny, clear, pale = model.share("metal"), model.share("clear"), model.light
    if model.drawn > 0.5:
        light, why = "studio", "its colours are drawn and stay the same in any light, so only the backdrop is made for it"
    elif model.area[model.glow > 0.6].sum() > 0.015:
        light, why = "glow", "part of it shines by itself, so the lamps are low enough to see that"
    elif shiny > 0.25 and afloat(model):
        light, why = "forge", "it's a blade or something as slim that can't stand by itself, so it hangs in the light of a forge"
    elif clear > 0.3 or shiny > 0.5 and model.size < 3:
        light = "strips"
        made_of = "it's see-through" if clear > 0.3 else "it's mostly metal"
        why = f"{made_of}, which shows what it mirrors more than a colour of its own, so it stands among long bright panels"
    else:
        light = "studio"
        if pale < 0.1:
            why = "its colours are dark, so its edges get more light and the backdrop is lighter"
        elif pale > 0.4:
            why = "its colours are pale, so it gets more shade and a dark backdrop"
        else:
            why = "its colours are neither dark nor pale, so no side of the light has to help"
    if ground_itself(model) and not model.scenery:
        move, because = "orbit", "it's a piece of ground, so the camera goes round it and looks down on it"
    elif model.size > 12 and not model.scenery:
        move, because = "walk", "it's far larger than a person, so the camera goes round it on foot"
    else:
        move, because = "show", "the camera goes " + ("up to its face" if model.face else "up to what tells most about it, since it has no face") + " after one look all round"
    return SETUPS["hero"]._replace(light=light, move=move), [why, because]
