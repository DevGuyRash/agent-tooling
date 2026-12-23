"""An old wood at night, and what has stood in it for as long as the trees."""
import math

import numpy as np

from .. import air, floor, moves, pack, paints, pieces, plants
from ..pieces.craft import sculpt, wood
from ..pieces.craft.moves import through
from ..shape import AROUND, Shape, ball, block, grid, joined, lathe, smooth, tube

ABOUT = {
    "title": "The old one in the wood",
    "says": "A tall wood at night, full of mist and moonlight, where something as old as the trees stoops under its antlers, with the moon in them, and holds out its hand to the model.",
    "light": "a cold moon behind the model, in shafts through the mist, and one warm lantern that swings at its side",
    "shows": ["a cold edge of light round an outline", "warm light against cold", "what glows on the model", "whether dark surfaces still read"],
    "words": ["forest", "wood", "trees", "night", "dark", "moon", "moonlight", "mist", "fog", "spooky", "horror", "lantern", "cold", "blue", "giant", "backlight", "rim", "god", "rays", "moss", "fern", "outdoors", "fantasy"],
    "sizes": (0.02, 400),
    "view": {"round": 32, "up": 0.5, "lens": 25, "fill": 0.42, "low": 0.155, "left": 0.09},
    "seconds": 30,
    "costs": {"memory": 2.6, "build": 40, "picture": 50},
    "pack": ["materials/forest_ground_04", "materials/brown_mud_leaves_01", "models/fern_02", "models/shrub_sorrel_01"],
    "hides": {
        "peeper": "something long and pale leans out from behind a trunk, looks, and draws back",
        "swing": "a swing hangs in the wood, and it's moving, with nobody on it",
        "lodger": "somebody small lives between the roots of a tree: there's light in a window, and smoke from a crooked pipe",
        "procession": "a row of lights goes by behind the farthest trees, as if people were carrying them",
        "eyes": "eyes open in the undergrowth, blink, and shut again",
        "moth": "a moth goes round and round the lantern",
    },
}

AWAY, ASIDE = 62.0, 17.0  # how far from us the old one stands, and how many degrees to the right of the model
FACES = -74  # how far it's turned from facing us, in degrees. Side on, its outline alone says what it is: a stooping back, a head under antlers, and a hand held out over the model
MOON = 9.8, 26.6  # how many degrees to the right of the model the moon stands, over that head, and how high its middle seems to hang there, in metres
BIG = 2.9 / 57.3  # half of how large the moon looks
BEAM = 21, 50  # how far to the right of the moon a beam of its light comes down on the model, and how steeply, in degrees


def vast(place):
    """How much larger than beside a person everything far off is, so that it looks as large beside a train."""
    return max(1.0, place.reach / 6) ** .9


def standing(place):
    """Where the old one stands and which way it lies from us in degrees, and where the moon is from us: how far round and how far up, in degrees."""
    eye, far = place.eye, AWAY * vast(place) * place.deep
    way = lambda aside: place.side + 180 - math.degrees(math.atan(math.tan(math.radians(aside)) / place.deep))
    a = math.radians(way(ASIDE))
    return np.array([eye[0] + math.sin(a) * far, eye[1] - math.cos(a) * far, 0.0]), way(ASIDE), (way(MOON[0]), math.degrees(math.atan2(MOON[1] * vast(place) - eye[2], far)))


def way_through(t, at):
    """How far aside each spot is from the path, which winds to the old one's feet. In the place's metres."""
    right, beyond = t.seen(at / vast(t.place))
    return t.abs(right - beyond * .17 - t.sin(beyond / 11) * 1.7 * t.step(beyond, 2, 14))


def height(t, at):
    v = vast(t.place)
    off = way_through(t, at)
    bank = t.step(off, 1.6, 9)
    p = at / v
    return ((t.noise(p, 9, detail=3) - .5) * 2.6 * bank + (t.noise(p, 2.1, detail=4, rough=.55) - .5) * .55 * t.step(off, .7, 3.0, .15, 1) + bank * .9 - t.step(off, 1.3, .1) * .10 * t.step(t.length(p), 3.0, 7.0)) * v


def earth(t):
    """Trodden mud with stones on the path, and everything green beside it."""
    at = t.here
    off = way_through(t, at)
    path = pack.mixed(t, "forest_ground_04", at, 2.2)
    wild = pack.mixed(t, "brown_mud_leaves_01", at, 2.6)
    if path is None or wild is None:
        path, wild = plain_path(t, at), plain_wild(t, at)
    side = t.step(off + (t.noise(at, 1.1, detail=5) - .5) * 2.2 + (path[2] - .5) * .5, .7, 1.7)
    colour, rough, high = (t.mix(side, a, b) for a, b in zip(path, wild))
    moss = t.step(t.noise(at + 5, 1.3, detail=6, rough=.62) + side * .10 + (high - .5) * .2, .56, .68)
    fuzz = t.noise(at, .012, detail=3)
    colour = t.mix(moss, t.mix(.35, colour, (.030, .022, .015)), t.mix(fuzz, "#141d06", "#4d5f1a"))
    wet = t.step(off + (t.noise(at + 9, 1.7, detail=3) - .5) * 1.8, .75, .20)
    pool = wet * t.step(high, .56, .40) * t.step(t.length(at), 1.1 * t.place.size, 2.0 * t.place.size)
    colour = t.mix(wet * .55, colour, t.mix(1.0, colour, (.35, .33, .30), how="MULTIPLY"))
    rough = t.mix(pool, t.mix(moss, t.mix(wet * .7, rough, .32), .95), .06)
    relief = t.mix(pool, high * .045 * (1 - moss) + moss * (.012 + fuzz * .012) + t.noise(at, .10, detail=4) * .02, 0.0)
    return t.surface(colour, rough, height=relief, Specular_IOR_Level=.45)


def plain_path(t, at):
    crumbs, stones = t.noise(at, .03, detail=7, rough=.72), t.cells(at + t.noise(at, .2, three=True) * .05, .16, feature="DISTANCE_TO_EDGE")
    stone = t.step(stones, .06, .20) * t.step(t.noise(at, .7), .5, .6)
    return t.mix(stone, t.mix(crumbs, "#1b130c", "#4d3a27"), "#5d564c"), t.mix(stone, .85, .6), crumbs * .5 + stone * .4


def plain_wild(t, at):
    leaves, edge = t.cells(at, .05, what="Color"), t.cells(at, .05, feature="DISTANCE_TO_EDGE")
    there = t.step(edge, 0, .08)
    return t.mix(there, "#0c0805", t.mix(leaves.x, "#3a2110", "#6b431b")), .55 + leaves.y * .3, leaves.z * there


def heaven(place):
    *_, moon = standing(place)
    ahead = air.toward(*moon)
    side = np.cross(ahead, [0, 0, 1.0])
    side /= np.linalg.norm(side)
    big = BIG / place.deep

    def draw(t, way):
        x, y, near = t.dot(way, tuple(side)) / big, t.dot(way, tuple(np.cross(side, ahead))) / big, t.dot(way, tuple(ahead))
        far, at = t.length(t.vec(x, y, 0)), t.vec(x, y, 0)
        seas = t.step(t.noise(at + (3, 1, 0), 1.0, detail=6, rough=.55), .46, .62)
        pits = t.cells(at + t.noise(at, .3, three=True) * .2, .20, soft=.2) * .22 + t.noise(at, .10, detail=5, rough=.6) * .30
        disc = t.mix(seas, (1.0, .97, .90), (.50, .51, .53)) * (.70 + pits) * t.step(far, 1.4, .1, .60, 1)
        halo = 2.718 ** (-t.max(far - 1, 0) * .85) * .13 + 2.718 ** (-far * .16) * .030
        clouds = t.noise(t.vec(way.x, way.y, way.z * 2.4), .34, detail=8, rough=.6, warp=.5)
        veil = t.step(clouds, .42, .74)
        sky = t.vec(.0025, .0055, .011) + t.vec(.50, .74, 1.0) * (halo * (.5 + veil * 1.1)) + air.stars(t, way, bright=.6) * (1 - veil)
        return t.mix(t.step(far, 1.0, .985) * (near > 0), sky, disc * 3.2 * (1 - veil * .25))

    return draw


def crowns(t):
    """What the crowns leave of the moonlight: holes that shift a little, and one wide gap from the model to the old one's head."""
    place, v = t.place, vast(t.place)
    p = t.own
    holes = t.boiling(p / v, 5.2, detail=4, rough=.55, pace=.22)
    spot, _, moon = standing(place)
    way = air.toward(*moon)
    high = 36 * v
    start = place.middle + way * (high / way[2])
    end = spot + [0, 0, 19 * v] + way * ((high - 19 * v) / way[2])
    along = end[:2] - start[:2]
    share = t.dot(p - (float(start[0]), float(start[1]), 0), (float(along[0]), float(along[1]), 0)) / float(along @ along)
    share = t.max(t.min(share, 1.0), 0.0)
    off = t.length(t.vec(p.x - start[0] - share * along[0], p.y - start[1] - share * along[1], 0))
    room = t.mix(share, 1.3 * place.size + .8, 8.0 * v)
    leaf = t.max(t.step(holes, .47, .52), t.step(off, room * 1.25, room * .8))
    return t.blend(leaf, t.surface((0, 0, 0), 1.0), t.clear())


def mist(t):
    """Mist that creeps along the ground. The moon shines through it, so it's brighter toward the moon."""
    x, y = t.note("across") * 2 - 1, t.note("high")
    seed = t.chance * 40
    slow = t.flowing(t.vec(x * 3.2, y * 1.6, seed), (.16, .0, 0), lambda p: t.noise(p + t.noise(p, .9, detail=2, three=True) * .35, .95, detail=6, rough=.52), every=12)
    shape = t.step(t.abs(x), 1, .35) * t.step(y, 0, .10) * t.step(y, 1, .12)
    *_, moon = standing(t.place)
    way = t.unit(t.here - tuple(t.place.eye))
    near = t.max(t.dot(way, tuple(air.toward(*moon))), 0) ** 7
    return t.veil(t.step(slow, .34, .74) * shape * .42, t.mix(near, (.022, .052, .075), (.20, .33, .42)), 1.0)


def trees(place):
    dice, v = place.dice, vast(place)
    kinds = floor.kinds(place, pieces.kinds(place, "old-trunk", 4), name="old trunk")
    fixed = np.array([(-6.4, 3.9), (9.8, 7.0), (-6.6, 15.5), (14.2, 25.0), (-13.5, 24.0), (-4.4, 40.0), (22, 17.0)])  # those that make the picture
    which = np.array([0, 3, 1, 2, 3, 0, 1])  # which kind each of these is, and how far round it's turned as the picture has it
    turned = np.array([.6, .25, 2.2, 1.0, 3.9, 5.0, 2.0])
    spots = floor.apart(np.concatenate([fixed, np.column_stack([dice.uniform(-105, 105, 1100), dice.uniform(-60, 150, 1100)])]), 6.4)
    right, beyond = spots.T
    from_us = beyond + 5.6
    aside = right - np.maximum(from_us, 0) * math.tan(math.radians(ASIDE))
    clear = np.where(aside < 0, -aside / 2.5, aside) > np.maximum(2.6 + from_us * .115, 0)  # nothing stands between us and the old one, nor between it and the moon. To the left it holds out its hand
    clear &= (np.hypot(right, beyond) > 9) & ((beyond > 27) | (np.abs(right) > 12 + .55 * np.maximum(beyond, 0)))
    clear[: len(fixed)] = True
    at = place.at(right * v, beyond * v)
    size = np.clip(np.linalg.norm(at[:, :2] - place.eye[:2], axis=1) / (v * place.deep) * .70 / 34, 1, 2.3)  # those far off are so tall that nobody sees them end
    which = np.concatenate([which, dice.integers(0, 4, len(spots) - len(which))])[: len(spots)]
    turned = np.concatenate([turned, dice.uniform(0, AROUND, len(spots) - len(turned))]) + math.radians(place.side)
    at, size, which, turned = (some[clear & place.fits(at, 34 * size * v, 1.9 * v)] for some in (at, size, which, turned))
    feet = floor.on_floor(place, at, .12 * v)
    stand = floor.strew(place, kinds, feet, turned, size=size * v, which=which, name="trees")
    place.trunks = [(foot, kinds.objects[i], turn, much * v) for foot, i, turn, much in zip(feet, which, turned, size)]
    log = place.at(-9.5 * v, 11.5 * v)
    if place.fits(log[None], 1.6 * v, 7.5 * v)[0]:
        pieces.build(place, "fallen-trunk", at=floor.on_floor(place, log[None], .15 * v)[0], turn=math.radians(place.side) + 1.15, size=v)
    return [stand, *kinds.objects]


def undergrowth(place):
    """Ferns, sorrel and moss, scanned ones where there are any. Gives back all of it, for lamps that aren't meant for it."""
    dice, k, R, grown = place.dice, place.hand, place.reach, []
    off = lambda p: place.measure(way_through, p)

    def grows(kinds, at, sunk, name, high, wide, turn=None, size=(.6, 1.35)):
        """high, wide: how high one of them is, and how far it reaches to every side. Each is there where it's in nobody's way as large as it has grown."""
        much = dice.uniform(*size, len(at)) * k
        fits = place.fits(at, high * much, wide * much)
        grown.extend([floor.strew(place, kinds, floor.on_floor(place, at[fits], sunk * k), turn if turn is None else turn[fits], much[fits], name=name), *kinds.objects])

    ferns = floor.kinds(place, [plants.fern(dice, int(dice.integers(9, 14)), dice.uniform(.62, .95), 30) for _ in range(6)], frond, name="fern")
    grows(ferns, floor.about(place, 3600, .62 * place.size, 60 * vast(place), gap=.62 * k, within=lambda p: np.clip((off(p) - 1.0) / 1.4, 0, 1) * place.fits(p, .55 * k, .55 * k)), .03, "ferns", .55, .55)
    broad = pack.models(place, "fern_02")
    if broad is not None:
        grows(broad, floor.about(place, 1500, .62 * place.size, 22 * vast(place), gap=.5 * k, within=lambda p: np.clip((off(p) - .9) / 1.6, 0, 1) * place.fits(p, .3 * k, .42 * k)), .03, "broad ferns", .3, .42, size=(.5, 1.0))
    sorrel = pack.models(place, "shrub_sorrel_01")
    if sorrel is not None:
        grows(sorrel, floor.about(place, 7000, .5 * place.size, 14 * k, within=lambda p: np.clip((off(p) - .55) / .8, 0, 1) * (place.apart(p) > .10 * k)), .004, "sorrel", .05, .05, size=(.8, 1.6))
    fallen = floor.kinds(place, [plants.leaf(dice.uniform(.05, .10), dice.uniform(.03, .055), 5, dice.uniform(-.2, .3), dice.uniform(-.4, .9), dice.uniform(-.4, .5)) for _ in range(7)], dead_leaf, name="fallen leaf")
    at = floor.about(place, 11000, .02 * place.size, 9 * R / 5.6, within=lambda p: floor.round_feet(place, p, .05)[0] > np.minimum(.011 + .03 * k / place.size, .045))
    grows(fallen, at, -.006, "fallen leaves", .03, .05, floor.lying(place, at, .55), (.6, 1.25))
    return grown


def frond(t):
    tone = t.mix(t.note("tip"), "#131e10", "#334a2a")
    return t.leaf(t.mix(t.chance * .5, tone, "#4c4a28"), "#566b3a", share=.28, rough=.6, Specular_IOR_Level=.35)


def dead_leaf(t):
    tone = t.mix(t.dice(t.vec(t.chance * 91, 3, 1)), "#2c2118", "#6e5a40")
    return t.leaf(t.mix(t.note("edge") * .5, tone, "#1d1610"), tone, share=.2, rough=.7)


def lantern(place, low):
    """It hangs from somewhere up in the dark, and it swings. low: what lies and grows on the ground."""
    size = place.size
    k = .17 * size
    aside, _ = place.spread
    spot = place.beside(-.82, -.14 * place.reach)
    high = min(1.02 * place.tall + .12 * size, 1.25 * size)
    top = 7.5 * size
    swing = place.group("swing", at=spot + [0, 0, high + top])
    brass, dark = place.material(paints.brass, worn=.35), place.material(paints.iron, rust=.35)
    turned = [lathe([(.36, 0), (.38, .02), (.38, .16), (.33, .20), (.17, .22), (.15, .27), (0, .27)], 40), lathe([(.17, .80), (.31, .82), (.33, .86), (.22, .94), (.20, 1.02), (.10, 1.06), (0, 1.07)], 40)]
    frame = [tube(smooth([(s * .36, 0, .10), (s * .44, 0, .22), (s * .44, 0, .74), (s * .24, 0, .92)], 20), .028, 10) for s in (-1, 1)] + [tube(np.stack([np.cos(a := np.linspace(0, math.pi, 25)) * .40, a * 0, .80 + np.sin(a) * .62], -1), .012, 8)]
    guard = [tube(np.stack([np.cos(a := np.linspace(0, AROUND, 41)) * r, np.sin(a) * r, a * 0 + z], -1), .010, 6) for r, z in ((.265, .36), (.275, .50), (.255, .66))]
    glass = lathe([(.16, .27), (.21, .32), (.245, .44), (.245, .55), (.20, .70), (.165, .80)], 40)
    figure = place.group("lantern", at=(0, 0, -top - .55 * k), size=k, group=swing)
    place.thing(joined(*turned), brass, name="lantern", group=figure)
    place.thing(joined(*frame, *guard), dark, name="lantern frame", group=figure)
    pane = place.thing(glass, place.material(paints.clear_glass, tint=(1.0, .97, .90)), name="lantern glass", group=figure)
    flame = place.thing(ball((.045, .045, .12), 16, 12).moved((0, 0, .44)), place.material(paints.shine, colour="#ffb765", strength=5.0), name="flame", group=figure)
    pane.visible_shadow = flame.visible_shadow = False
    links = np.arange(int(top / (.085 * k)) + 1) * .085 * k
    ring = tube(np.stack([np.cos(a := np.linspace(0, AROUND, 17)) * .022, a * 0, np.sin(a) * .036], -1) * k, .007 * k, 6)
    place.thing(ring.copies(np.stack([links * 0, links * 0, -top + 1.42 * k - .55 * k + links], -1), np.array([np.eye(3) if i % 2 else [[0, -1, 0], [1, 0, 0], [0, 0, 1]] for i in range(len(links))])), dark, name="chain", group=swing)
    lamps = [air.lamp(place, "POINT", 4.5 * size * size, 2500, "lantern light", at=(0, 0, .47), group=figure, shadow_soft_size=.05 * size)]
    # What it does for the model it does from nearer to us than it hangs, as a photographer would have it. Little of that falls on the leaves, or it would look like a flash.
    for name, much, spares in ("lantern light", 7, ()), ("lantern light on the model", 25, low):
        lamp = air.lamp(place, "AREA", much * size * size, 3100, name, at=place.at(-(aside + .85 * size), -.80 * size / place.deep, .85 * place.tall + .25 * size), to=place.middle, shape="DISK", size=.34 * size)
        lamps.append(air.spared(place, lamp, spares))
    for part, far, every in (0, .016, 5.0), (1, .022, 5.0):
        times = place.times(every)
        steps = np.arange(times * 16) / (times * 16) * AROUND
        place.play(swing, "rotation_euler", far * np.sin(steps * times + part * 1.2) * (1 + .35 * np.sin(steps)), part=part, how="BEZIER")
    flicker = 1 + dice_walk(place, place.times(.35)) * .09
    for lamp in lamps:
        place.play(lamp.data, "energy", lamp.data.energy * flicker)
    if place.hides("moth"):
        wings = np.array([(0, -.20, 0), (.62, -.55, .30), (.80, .10, .42), (.40, .55, .22), (0, .25, 0)])
        moth = floor.kinds(place, [joined(*(Shape(wings * [s, 1, 1], np.array([[0, 1, 2, 3, 4]])) for s in (-1, 1)), ball((.10, .42, .10), 8, 6))], place.material(paints.plain, colour="#cbb892", rough=.9), name="moth")
        middle = spot + [0, 0, high - .1 * k]

        def path(t, when):
            a, b = t.circling(1), when * AROUND
            return t.vec(*middle) + t.vec(t.sin(b * place.times(2.1)) * .62 + t.sin(b * place.times(.9)) * .22, t.cos(b * place.times(2.1)) * .5 + t.sin(b * place.times(1.3)) * .25, t.sin(b * place.times(1.7)) * .4 + t.sin(b * place.times(.7) + a * 0) * .16) * k

        moves.swarm(place, moth, path, 1, .13 * k, name="moth", grows=lambda t, when: .75 + t.abs(t.sin(when * AROUND * place.times(.16) / 2)) * .5)
        place.hid("moth", middle)


def dice_walk(place, many):
    """So many numbers from about -1 to 1 that go up and down by chance."""
    return place.dice.uniform(-1, 1, max(many, 4))


def the_old_one(place):
    """It has noticed the model. It stoops, looks and holds out its hand."""
    spot, way, _ = standing(place)
    size, start, long = vast(place), .06, 26.0
    spot[2] = place.floor_at(spot) + .1 * size
    who = pieces.build(place, "old-one", at=spot, turn=math.radians(way - 180 + FACES), size=size)
    looks = who.bow(start=start, seconds=long, glow=5.0, sees=who.spot([0, -22, .5])).looks
    # From the side its hand has to come farther forward to be seen, and its back has to bend more.
    now = who.since(start, long)[0] * 30 / long
    follows = lambda first, there, much: through(now, (first, 0), (there, much), (20.5, much * .96), (27.2, 0))
    for axis, (far, turn) in enumerate(((-4.7, -.53), (-6.0, 0), (4.0, -1.15))):
        who.add("left hand", "goes", axis, follows(5.5, 13.0, far))
        who.add("left hand", "turns", axis, follows(6.5, 13.6, turn))
    who.turn("waist", follows(2.6, 10.5, .09))
    who.turn("chest", follows(3.1, 11.0, .06))
    who.play()
    place.best = looks[0] + .3 * ((looks[1] - looks[0]) % place.loop)


def nearest_trunk(place, right, beyond):
    """The trunk that stands nearest to a spot of the picture."""
    v = vast(place)
    return min(place.trunks, key=lambda trunk: np.linalg.norm(trunk[0][:2] - place.at(right * v, beyond * v)[:2]))


def bark_at(trunk, way, low, high, wide=9.0):
    """How far a trunk reaches that way from its middle between two heights, not counting what lies more than `wide` to either side."""
    _, ob, turn, size = trunk
    points = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.vertices.foreach_get("co", points)
    points = points.reshape(-1, 3) * size
    c, s = math.cos(turn), math.sin(turn)
    x, y = points[:, 0] * c - points[:, 1] * s, points[:, 0] * s + points[:, 1] * c
    there = (points[:, 2] > low) & (points[:, 2] < high) & (np.abs(x * -way[1] + y * way[0]) < wide)
    return float((x * way[0] + y * way[1])[there].max())


def peeper(place):
    """It's shy. It stands behind the trunk and leans out past its edge."""
    v = vast(place)
    trunk = nearest_trunk(place, -6.6, 15.5)
    way = trunk[0][:2] - place.eye[:2]
    a = math.atan2(-way[0], way[1])  # it faces us from there
    aside, toward_us = np.array([math.cos(a), math.sin(a), 0]), np.array([math.sin(a), -math.cos(a), 0])
    edge = bark_at(trunk, aside, 3.0 * v, 4.0 * v) / v - .22
    figure = place.group("peeper", at=trunk[0], turn=(0, 0, a), size=v)
    lean = place.group("peeper leans", at=(edge, .55, .6), group=figure)
    body = sculpt.Clay().add(sculpt.limb([(-.55, .1, -.6), (-.45, .1, .9), (-.32, .05, 1.75), (-.16, 0, 2.28)], [.16, .19, .23, .11]), sculpt.limb([(-.16, 0, 2.28), (-.04, -.03, 2.55), (.02, -.08, 2.72)], [.075, .06, .07]),
                             sculpt.limb([(-.36, -.05, 2.02), (-.10, -.52, 1.62), (-.06, -.96, 1.92)], [.075, .05, .042]), soft=.12)
    body.add(sculpt.ball((.04, -.13, 2.93), (.155, .175, .30)), soft=.06)  # a long head like a seed
    body.cut(*(sculpt.ball((.04 + s * .068, -.285, 2.95), (.036, .05, .052)) for s in (-1, 1)), soft=.03)
    body.cut(sculpt.limb([(-.02, -.275, 2.78), (.04, -.29, 2.765), (.10, -.275, 2.78)], [.010, .014, .010]), soft=.012)
    for i, (up, out) in enumerate(((.26, -.03), (.30, .03), (.28, .10), (.18, .17))):  # fingers that lie round the edge of the bark
        root = np.array([-.06, -.98, 1.94])
        body.add(sculpt.limb([root, root + [-.10, -.05, up * .45 + out * .2], root + [-.24, -.02, up * .8 + out], root + [-.42, .10, up * .85 + out * 1.4]], [.026, .021, .018, .010]), soft=.02)
    place.thing(body.skin(.022), birch, name="peeper", group=lean)
    when = place.act(lean, "location", [(0, edge - 1.2), (3.2, edge + .12), (8.0, edge + .12), (9.0, edge + .2), (11.5, edge + .2), (12.6, edge - 1.2)], .50, part=0)
    place.act(lean, "rotation_euler", [(0, -.10), (3.2, .10), (5.0, .10), (6.4, .22), (9.0, .22), (10.2, .08), (12.6, -.10)], .50, part=1)
    place.act(lean, "rotation_euler", [(0, 0), (4.0, 0), (5.2, .30), (8.4, .30), (9.4, -.12), (12.6, 0)], .50, part=2)
    place.hid("peeper", trunk[0] + [0, 0, 3.4 * v] + aside * edge * v - toward_us * .5 * v, (when[0] + 1.2, when[1] - .6))


def birch(t):
    marks = t.step(t.noise(t.own * (1, 1, 6), .16, detail=3), .60, .68)
    tone = t.mix(t.noise(t.own, .4, detail=4), "#b9b6a6", "#7f7d70")
    return t.surface(t.mix(marks * .75, tone, "#23211d"), .7, height=t.noise(t.own, .05, detail=4) * .006, Subsurface_Weight=.15, Subsurface_Scale=.03 * t.place.unit)


def childs_swing(place):
    v = vast(place)
    spot = place.at(12.7 * v, 19.0 * v)
    spot[2] = place.floor_at(spot)
    long = 11.0
    pivot = place.group("swing by itself", at=spot + [0, 0, (long + .75) * v], turn=(0, 0, math.radians(place.side) + .75), size=v)
    ropes = [tube([(s * .30, 0, -long + .02), (s * .33, 0, 0)], .016, 6) for s in (-1, 1)]
    place.thing(joined(*ropes, block((.78, .24, .045), .008).moved((0, 0, -long))), place.material(paints.plain, colour="#4b3a28", rough=.9), name="swing", group=pivot)
    chance, boughs, twigs = np.random.default_rng(4), [], []
    path = smooth(np.array([(9.8, 7.0, 15.6), (10.7, 10.2, 14.7), (11.6, 13.6, 13.4), (12.35, 17.0, 12.25), (12.7, 19.0, 11.9), (12.95, 20.8, 11.95), (12.9, 22.6, 12.5)]), 40) + [0, 0, spot[2] / v]  # out of the trunk beside us
    for start, way in (15, (-.5, .3, .4)), (20, (-.8, .3, -.1)), (24, (.7, .3, .3)), (30, (-.7, .2, .3)), (34, (.6, .3, -.2)), (37, (-.6, .3, .1)):
        wood.bough(boughs, twigs, path[start], way, chance.uniform(1.4, 2.8), .07, chance, "bough", level=2, last=4)
    grown = joined(*wood.bare([tube(path, np.linspace(.42, .07, 40) * (1 + .10 * np.sin(np.arange(40) * 1.9)), 12), *boughs, *twigs]))
    grown.points = np.asarray(place.at(grown.points[:, 0] * v, grown.points[:, 1] * v, grown.points[:, 2] * v), np.float32)
    place.thing(grown, wood.bark, name="bough with the swing")
    times = place.times(6.7)
    steps = np.arange(times * 16) / (times * 16) * AROUND
    place.play(pivot, "rotation_euler", .105 * np.sin(steps * times) * (1 - .35 * np.cos(steps)), part=0, how="BEZIER")
    place.hid("swing", spot + [0, 0, .75 * v])


def lodger(place):
    v = vast(place)
    trunk = nearest_trunk(place, 9.8, 7.0)
    way = place.eye[:2] - trunk[0][:2]
    a = math.atan2(way[0], -way[1]) - .28
    out = np.array([math.sin(a), -math.cos(a), 0])
    k = .62 * v
    spot = trunk[0] + out * bark_at(trunk, out, .3 * v, .8 * v, .35 * v)
    spot[2] = place.floor_at(spot)
    home = place.group("lodger", at=spot, turn=(-.10, 0, a), size=k)
    arch = lambda w, h, n=14: np.array([(-w, 0), (w, 0)] + [(w * math.cos(b), h - w + w * math.sin(b)) for b in np.linspace(0, math.pi, n)])
    upright = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])
    from ..shape import plate

    timber, dark = place.material(paints.wood, light="#7b5a37", dark="#2e1d10", along="y", grain=.03), place.material(paints.iron, rust=.5)
    place.thing(joined(plate(arch(.31, .92), .10, .02).moved((0, .02, -.02), upright), *(block((.05, .24, .10), .012).moved((.36 * math.cos(b), -.02, .60 + .36 * math.sin(b)), turn_y(-b)) for b in np.linspace(0, math.pi, 9))), timber, name="its door", group=home, smooth=False)
    place.thing(joined(*(block((.40, .02, .035), .004).moved((-.06, -.09, h)) for h in (.24, .62)), ball(.026, 12, 8).moved((.21, -.11, .44))), dark, name="hinges", group=home)
    pane = plate(arch(.17, .40), .02).moved((-.72, .10, .48), upright)
    place.thing(pane, place.material(lit_room), name="its window", group=home, smooth=False)
    place.thing(joined(block((.025, .06, .40)).moved((-.72, .05, .68)), block((.34, .06, .025)).moved((-.72, .05, .66)), *(block((.05, .14, .07), .01).moved((-.72 + .20 * math.cos(b), .06, .71 + .20 * math.sin(b)), turn_y(-b)) for b in np.linspace(0, math.pi, 7)), block((.48, .20, .05), .01).moved((-.72, .02, .46))), timber, name="window frame", group=home, smooth=False)
    air.lamp(place, "POINT", 13 * k * k, 2200, "light from its window", at=(-.70, -.34, .70), group=home, shadow_soft_size=.10 * k)
    pipe = smooth([(.52, .30, .95), (.52, .02, 1.12), (.54, -.06, 1.40), (.62, -.06, 1.62), (.58, -.07, 1.90)], 24)
    place.thing(joined(tube(pipe, .055, 12), lathe([(.11, 1.95), (.02, 2.06), (0, 2.06)], 14).moved((.58, -.07, 0))), dark, name="its chimney", group=home)
    x_, y_ = np.meshgrid(np.linspace(-1, 1, 7), np.linspace(0, 1, 20))
    place.thing(Shape(np.stack([x_ * (.05 + .34 * y_) + .30 * y_**1.5, x_ * 0, 1.98 + y_ * 3.2], -1).reshape(-1, 3) + [.58, -.07, 0], grid(7, 20), dict(across=x_.ravel(), high=y_.ravel())), smoke, name="smoke", group=home, airy=True)
    place.hid("lodger", home)


def lit_room(t):
    """A window with a candle somewhere behind its old glass."""
    p = t.own
    near = t.length(t.vec(p.x + .67, 0, p.z - .60)) / .30
    return t.glow(t.mix(t.min(near, 1), "#ffc46e", "#c8571a"), (1.9 - t.min(near, 1) * 1.35) * (.72 + t.noise(p, .09, detail=3) * .5))


def turn_y(angle):
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def smoke(t):
    x, y = t.note("across"), t.note("high")
    puffs = t.flowing(t.vec(x * .5, y * 3.2, 0), (0, .42, 0), lambda p: t.noise(p + t.noise(p, .5, detail=2, three=True) * .22, .42, detail=5, rough=.55), every=5)
    return t.veil(t.step(puffs, .36, .72) * t.step(t.abs(x), 1, .2) * t.step(y, 0, .04) * (1 - y) * .55, (.10, .15, .19), 1.0)


def procession(place):
    v, n = vast(place), 9
    light_ = floor.kinds(place, [ball(.16, 10, 8)], place.material(paints.shine, colour="#ffb45a", strength=26.0), name="carried light")
    dice = place.dice
    a = math.radians(place.side)

    def path(t, when):
        gone = t.fract(when + .10) * 1.6 - .3 - t.note("late")
        right = 44 - gone * 100
        beyond = 98 + t.sin(gone * 9) * 3
        up = t.note("held") + t.abs(t.sin(gone * 190 + t.note("held") * 20)) * .10
        return t.vec(right * math.cos(a) - beyond * place.deep * math.sin(a), right * math.sin(a) + beyond * place.deep * math.cos(a), up) * v

    ground = float(np.median(floor.floor(place, place.at(np.linspace(-50, 45, 30) * v, 98 * v)))) / v
    moves.swarm(place, light_, path, n, size=v * dice.uniform(.8, 1.2, n), heads=None, name="procession", late=np.arange(n) * .034 + dice.uniform(-.008, .008, n), held=ground + dice.uniform(1.0, 1.9, n))
    place.hid("procession", place.at(0, 98 * v, (ground + 1.5) * v))


def eyes(place):
    dice, k = place.dice, place.hand
    for i, (share, beyond, start, wide, colour) in enumerate(((-.42, .55, .18, .052, "#ffc24a"), (.62, .75, .55, .038, "#a8e06a"), (.80, .35, .80, .030, "#ffc24a"))):
        spot = place.room_near(place.beside(share, beyond * place.reach), .3 * k, .3 * k)
        spot[2] = place.floor_at(spot) + dice.uniform(.24, .34) * k
        way = place.eye - spot
        figure = place.group("eyes", at=spot, turn=(0, 0, math.atan2(way[0], -way[1]) + dice.normal(0, .15)), size=k)
        pair = [ball((wide * .5, wide * .2, wide * .5), 16, 10).moved((s * wide * 1.15, 0, 0)) for s in (-1, 1)]
        ob = place.thing(joined(*pair), place.material(gaze, colour=colour, wide=wide), name="eyes", group=figure)
        when = place.act(ob, "scale", [(0, .02), (.25, 1), (2.6, 1), (2.72, .02), (2.86, 1), (5.2, 1), (5.4, .02)], start, part=2)
        if i == 0:
            place.hid("eyes", figure, when)


def gaze(t, colour="#ffc24a", wide=.05):
    p = t.own
    slit = t.step(t.abs(t.abs(p.x) - wide * 1.15) + t.abs(p.z) * .18, wide * .10, wide * .16)
    return t.glow(colour, slit * 1.6 + .01)


def motes(place):
    """Spores and dust that hang in the light."""
    kind = floor.kinds(place, [ball(1, 8, 6)], place.material(paints.shine, colour="#b9d3dc", strength=.45), name="mote")
    R, size, many = place.reach, place.size, 260
    moves.drift(place, kind, many, (3.2 * R, 2.4 * R, 1.3 * R), (.045, .02, .03), middle=place.at(0, .85 * R, .62 * R), sway=.05 * size, every=9, vary=.9, size=place.dice.uniform(.0008, .0017, max(1, round(many * place.detail))) * size, name="motes")


def build(place):
    dice, v = place.dice, vast(place)
    *_, moon = standing(place)
    place.keep_lit(*moon)
    place.keep_lit(moon[0] - BEAM[0], BEAM[1])
    low = [floor.ground(place, height, earth, far=700 * v, soft=.004)]
    trunks = trees(place)
    low += undergrowth(place)
    the_old_one(place)
    for name, make in (("peeper", peeper), ("swing", childs_swing), ("lodger", lodger), ("procession", procession), ("eyes", eyes)):
        if place.hides(name):
            make(place)
    x, y = np.meshgrid(np.linspace(0, 1, 14), np.linspace(0, 1, 7))
    bank = floor.kinds(place, [Shape(np.stack([(x - .5) * 34, x * 0, y * 7.5 - .8], -1).reshape(-1, 3), grid(14, 7), dict(across=x.ravel(), high=y.ravel()))], mist, name="mist")
    n = 46
    beyond = 9 + 85 * dice.random(n) ** 1.4
    at = place.at(dice.uniform(-1, 1, n) * (8 + beyond * .8) * v, beyond * v)
    floor.strew(place, bank, floor.on_floor(place, at), np.full(n, math.radians(place.side)) + dice.normal(0, .25, n), dice.uniform(.6, 1.2, n) * v, name="creeping mist", airy=True)
    roof = place.thing(Shape(np.array([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)]) * 420 * v * [1, 1, 0], np.array([[0, 1, 2, 3]])), crowns, name="crowns", at=(0, 0, 36 * v), airy=True)
    for seen in "camera", "diffuse", "glossy", "transmission", "volume_scatter":
        setattr(roof, f"visible_{seen}", False)
    air.spared(place, air.sun(place, *moon, 1.4, (.62, .80, 1.0), soft=.9, name="moon"), low)  # the wet ground mirrors the moon itself, and this would burn a hole in it
    air.spared(place, air.sun(place, *moon, 3.1, (.62, .80, 1.0), soft=.9, name="moon in the mist"), trunks + low)  # it would draw a white line down every trunk too
    beam = moon[0] - BEAM[0], BEAM[1]
    air.lamp(place, "SPOT", 88 * (12 * place.size) ** 2, (.62, .80, 1.0), "moonbeam", at=place.middle + air.toward(*beam) * 12 * place.size, to=place.middle, spot_size=2 * math.atan(1.5 / 12), spot_blend=.6, shadow_soft_size=.12 * place.size)
    air.sky(place, heaven(place), fill=2.2)
    lantern(place, low)
    motes(place)
    air.air(place, lambda t: t.haze(.0062 / v, (.60, .83, 1.0), forward=.62), np.array([420, 420, 60]) * v, at=np.array([0, 0, -6]) * v, name="haze")
    air.develop(place, .7, "AgX - Medium High Contrast", bloom=.40, over=1.4)
