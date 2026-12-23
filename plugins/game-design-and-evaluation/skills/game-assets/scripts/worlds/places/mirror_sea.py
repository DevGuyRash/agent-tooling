"""Water without an end, still as glass, with a black hole for a sun."""
import math

import numpy as np

from .. import air, floor, holes, moves, paints, pieces
from ..pieces.craft import sculpt
from ..shape import AROUND, Shape, ball, block, grid, joined, lathe, tube, turns

ABOUT = {
    "title": "The sea at the end of time",
    "says": "Water still as glass, out to every horizon, under a black hole whose burning ring is the only sun, and a heron as tall as a cathedral that fishes in it for stars.",
    "light": "one great ring of fire behind the model, which edges it in gold, its double in the water, and a breath of cold light from our side",
    "shows": ["how metal, gloss and glass take one strong light and its mirror image", "a rim of light round an outline", "black, and what's nearly black"],
    "words": ["space", "black hole", "cosmic", "stars", "night", "mirror", "reflection", "water", "sea", "gold", "rim", "backlight", "surreal", "calm", "sci-fi", "heron", "metal", "chrome"],
    "sizes": (0.02, 400),
    "view": {"round": 32, "up": 2.0, "lens": 24, "fill": 0.40, "low": 0.095, "left": 0.12, "stop": 9.0},
    "seconds": 30,
    "costs": {"memory": 2.6, "build": 20, "picture": 15},
    "hides": {
        "city": "the lights of a city lie in the water, and there's no city above them",
        "walker": "somebody walks out toward the ring, and only the circles in the water show it",
        "watcher": "somebody sits in a deck chair under a parasol and watches, and raises a glass to it",
        "paper-boat": "a folded paper boat has got this far with its candle still burning",
        "door": "a door stands in the sea, and now and then somebody opens it to look out",
    },
}

ASIDE, UP, WIDE = 13.5, 12.8, 46.0  # how far to the right of the model the hole stands and how far up, just clear of the water, and how wide its ring is, all in degrees
LEAN = 0.17  # how far the ring is tipped in the picture
RIVER = np.cross(air.toward(180 + 32 + 21, 3), air.toward(180 + 32 - 6, 47))  # square to the great band of stars, which rises behind the heron and goes over the hole
RIVER = RIVER / np.linalg.norm(RIVER)


def tangent(way):
    """Two directions across one, level and up."""
    side = np.cross(way, [0, 0, 1.0])
    side /= np.linalg.norm(side)
    return side, np.cross(side, way)


def hole_in(place):
    """Where the hole stands, in degrees round and up, and half of how wide its ring is, a metre away. Through a longer lens it's smaller, so that it's still in the picture."""
    seen = lambda degrees: math.tan(math.radians(degrees)) / place.deep
    return place.side + 180 - math.degrees(math.atan(seen(ASIDE))), math.degrees(math.atan(seen(UP))), seen(WIDE / 2)


def heaven(t, way, plates):
    round_, high, reach = hole_in(t.place)
    hole = air.toward(round_, high)
    side, up = tangent(hole)
    side, up = side * math.cos(LEAN) + up * math.sin(LEAN), up * math.cos(LEAN) - side * math.sin(LEAN)
    ahead = t.dot(way, tuple(hole))
    front = ahead > .02
    x, y = t.dot(way, tuple(side)) / t.max(ahead, .02), t.dot(way, tuple(up)) / t.max(ahead, .02)
    passing = t.length(t.vec(x, y, 0)) * (holes.OUTER * 1.06 / reach)  # how far from the hole this light would pass, if it went straight
    # The stars behind it are pushed aside, so that it's ringed with them.
    push = front * t.min((5.6 / t.max(passing, 4.0)) ** 2, 1.6)
    behind = t.unit(way - t.vec(*side) * (x * push) - t.vec(*up) * (y * push))
    space = air.deep_space(t, behind, RIVER)
    light, clear = t.vec(0, 0, 0), 1.0
    spot = t.vec(x / (2 * reach) + .5, y / (2 * reach) / .62 + .5, 0)
    inside = front * (t.abs(x) < reach * .998) * (t.abs(y) < reach * .62 * .998)
    for plate in plates:
        at = t.node("ShaderNodeTexImage", {"Vector": spot}, image=plate, extension="EXTEND")["Color"]
        burns, hides = holes.fire(t, at.x, at.y)
        light = light + burns * (clear * inside)
        clear = clear * (1 - hides * inside)
    thread = 2.718 ** (-((passing - holes.EDGE - .05) / .05) ** 2) * front  # light that went round and round before it got away
    open_ = t.step(passing, holes.EDGE - .10, holes.EDGE + .05)
    halo = 2.718 ** (-(t.length(t.vec(x * .75, y * 1.7, 0)) / reach * 2.6)) * front * open_
    level = 2.718 ** (-t.abs(way.z) * 46) * t.step(ahead, .55, 1.0)  # a breath of mist along the edge of the water, under the ring
    # Behind whoever looks at the model a young nebula burns blue, which is what metal shows on its near side.
    other = t.dot(way, tuple(air.toward(32 - 48, 34)))
    glow = t.step(other, .52, .98) * (.45 + t.noise(way, .55, detail=6, rough=.6, warp=.6) * 1.1) * .28
    return space * (open_ * clear) + light + t.vec(1, .62, .30) * (thread * 1.8) + t.vec(1, .36, .10) * (halo * .05 + level * .07) + t.vec(.34, .56, 1.0) * (glow * 1.5)


STRIDE = .62  # seconds from one step to the next


def steps(place):
    """Where the walker's feet come down, as the picture has it, and when, in seconds."""
    many, R = 20, place.reach
    share = np.linspace(0, 1, many)
    way = np.array([(1.55 - .95 * share) * R, (-.28 + 2.6 * share**1.15) * R]).T
    along = np.gradient(way, axis=0)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    hand = np.where(np.arange(many) % 2, 1, -1)[:, None]
    return way + np.column_stack([along[:, 1], -along[:, 0]]) * hand * .11 * place.hand, place.loop * .42 + np.arange(many) * STRIDE


def water(t):
    """Hardly a breath on it, but for the rings that go out from whatever stands in it."""
    at, place = t.here, t.place
    k, v = breath(place), vast(place)
    flat = t.vec(at.x, at.y, 0)
    still = t.boiling(flat, .9 * k, detail=3, pace=.8) * .0011 * k + t.boiling(flat, 7 * k, detail=2, pace=.5) * .007 * k
    far = t.note("feet") * 1.8
    height = still + t.sin(far * 62 - t.circling(place.times(1.1))) * 2.718 ** (-far * 5.5) * .0005 * t.min(t.note("foot"), 20)
    if place.hides("paper-boat"):
        x, y, _ = moored(place)
        off = t.length(at - (x, y, 0)) / place.hand
        height = height + t.sin(off * 70 - t.circling(place.times(1.3))) * t.noise(at, .11 * place.hand, detail=2) * t.step(off, .95, .15) * .0032 * place.hand

    def ring(spot, born, size, high, lasts):
        """What runs outward from a spot where something touched the water, at some second of the loop."""
        age = t.fract(t.loop - born / place.loop % 1) * place.loop
        off = t.length(flat - (float(spot[0]), float(spot[1]), 0)) / size - age * .55  # how far here is from the crest that runs outward
        return t.sin(off * 34) * 2.718 ** (-((off / .13) ** 2) - age * 4.3 / lasts) * (age < lasts) * high * size

    if place.hides("walker"):
        for spot, born in zip(*steps(place)):
            height = height + ring(place.at(*spot), born, place.hand, .0042, 7)
    height = height * (t.step(t.away, 200 * k, 6 * k, .12, 1) + t.step(t.away, 7 * k, 2 * k) * .9)
    for spot, born, strong in place.splashes:
        height = height + ring(spot, born, 17 * v, .0016 * strong, 11)
    return t.surface((.0010, .0018, .0030), .010, height=height, IOR=1.333, Specular_IOR_Level=.36)


def breath(place):
    """How large the ripples are beside a model of that size."""
    return max(.25, min(place.size / 1.8, 12))


def vast(place):
    """How much larger than beside a person everything far off is, so that it looks as large beside a train."""
    return max(1.0, place.reach / 6) ** .9


def city(place):
    """It was here once, and the water hasn't forgotten."""
    dice, size, towers = np.random.default_rng(12), vast(place), []
    far = 2300.0
    downtown = (15.5, 6.0, 330), (27, 4, 210), (-26, 6, 170), (43, 6, 230), (-50, 7, 120)  # how far to the right of the model each middle of it is, how wide and how high it is

    def stands(turn, away, wide, high, tiers):
        right, beyond = away * math.sin(math.radians(turn)), away * math.cos(math.radians(turn))
        about, foot = dice.random(), 0.0
        for broad, share in tiers:
            towers.append(block((wide * broad, wide * broad * dice.uniform(.7, 1.1), high * share)).moved((right, beyond, foot + high * share / 2)).noted(which=about, tip=0.0))
            foot += high * share
        if high > 235:  # and a red lamp on its mast
            towers.append(joined(tube([(right, beyond, high), (right, beyond, high * 1.16)], [1.4, .4], 5), ball(2.4, 8, 6).moved((right, beyond, high * 1.16))).noted(which=about, tip=1.0))

    for turn in np.linspace(-68, 68, 420) + dice.uniform(-.15, .15, 420):  # low houses all along the shore, so that there's no gap in it
        stands(turn, far + dice.uniform(-60, 200), dice.uniform(16, 30), 12 + 20 * dice.random() ** 2, ((1, 1),))
    for middle, wide, much in downtown:
        for turn in dice.normal(middle, wide * .62, round(wide * 6)):
            near = math.exp(-(((turn - middle) / wide) ** 2))
            high = 30 + much * near * dice.uniform(.30, 1.05)
            stands(turn, far + dice.uniform(-240, 240), dice.uniform(22, 40) * (1 + near * .35), high, ((1, 1),) if high < 110 or dice.random() < .4 else ((1, .62), (.74, .24), (.46, .14)))
    ob = place.thing(joined(*towers), windows, name="city", smooth=False, at=place.eye * [1, 1, 0], turn=(0, 0, math.radians(place.side)), size=size)
    ob.scale[1] *= place.deep
    ob.visible_camera = ob.visible_diffuse = ob.visible_shadow = ob.visible_transmission = False
    place.hid("city", place.at(far * .2 * size, far * size, -60 * size))


def windows(t):
    """Fronts that stand out a little from the night, floor over floor of small windows, lit in runs of rooms that belong together, and the glow of the streets at their feet."""
    p, which = t.own, t.note("which")
    side = t.abs(t.node("ShaderNodeNewGeometry")["Normal"].z) < .5
    column, level = (p.x + p.y) / 3.1, p.z / 4.0
    pane = t.step(t.abs(t.fract(column) - .5), .46, .28) * t.step(t.abs(t.fract(level) - .5), .42, .22)
    busy = .10 + t.dice(t.vec(which * 31, 2, 5)) ** 2 * .62  # some houses are awake and most are asleep
    rooms = t.dice(t.vec(t.floor(column / 3), t.floor(level), which * 97)) < busy
    each = t.dice(t.vec(t.floor(column), t.floor(level), which * 61))
    warm = t.mix(t.dice(t.vec(which * 13, 7, 1)) > .76, (1.0, .57, .24), (.62, .80, 1.0))  # one house has one kind of lamp
    inside = warm * (pane * rooms * (each > .25) * (.25 + each * .85))
    front = warm * .012 + t.vec(1.0, .52, .20) * (2.718 ** (-p.z / 22) * .13)
    return t.glow(t.mix(t.note("tip"), (inside + front) * side, t.vec(1.0, .07, .03) * .8))


def watcher(place, whole):
    """The last holiday there is."""
    size = 1.2 * vast(place)
    spot = np.array([62.0 * vast(place), 104.0 * vast(place) * place.deep, 0])
    figure = place.group("watcher", at=spot, turn=(0, 0, math.radians(180 - 19)), size=size, group=whole)
    wood = place.material(paints.plain, colour="#4a3423", rough=.7)
    frame = [tube([(x, -.42, 0), (x, .46, .92)], .018, 8) for x in (-.29, .29)] + [tube([(x, .40, 0), (x, -.52, .42)], .018, 8) for x in (-.27, .27)] + [tube([(-.31, .46, .92), (.31, .46, .92)], .018, 8), tube([(-.29, -.52, .42), (.29, -.52, .42)], .018, 8)]
    pole = [tube([(.62, .35, 0), (.56, .30, 2.15)], .022, 8)]
    place.thing(joined(*frame, *pole), wood, name="deck chair", group=figure)
    sag = np.linspace(0, 1, 14)
    line = np.stack([sag * 0, .46 - .98 * sag, .92 - .50 * sag - np.sin(sag * math.pi) * .20], -1)
    a = np.linspace(-.27, .27, 9)
    place.thing(Shape((line[:, None] + np.stack([a, a * 0, a * 0], -1)[None]).reshape(-1, 3), grid(9, 14), dict(round=np.tile(np.linspace(0, 1, 9), 14))), place.material(paints.stripes, one="#230d08", other="#3a3226", many=4.0), name="canvas", group=figure)
    turn = np.linspace(0, AROUND, 65)
    rows = [np.stack([np.cos(turn) * r, np.sin(turn) * r, np.full(65, h) - .035 * (r > .9) * np.abs(np.sin(turn * 4))], -1) for r, h in ((.02, .34), (.35, .30), (.72, .19), (1.05, .02), (1.06, -.08))]
    place.thing(Shape(np.stack(rows).reshape(-1, 3), grid(65, 5), dict(round=np.tile(turn / AROUND, 5))).moved((.55, .29, 1.98), turns(0, .16, .10)), place.material(paints.stripes, one="#230d08", other="#3a3226", many=8.0), name="parasol", group=figure)
    body = sculpt.Clay().add(sculpt.limb([(0, .02, .40), (0, .20, .58), (0, .34, .84)], [.15, .15, .17]), sculpt.limb([(-.08, .0, .40), (-.09, -.42, .52), (-.09, -.66, .10)], [.08, .06, .05]), sculpt.limb([(.08, .0, .40), (.09, -.46, .50), (.09, -.78, .16)], [.08, .06, .05]),
                             sculpt.limb([(-.17, .32, .82), (-.30, .12, .62), (-.27, -.12, .60)], [.055, .045, .04]), sculpt.ball((0, .33, 1.08), (.10, .115, .13)), soft=.05).skin(.018)
    place.thing(body, place.material(paints.cloth, colour="#3a4152"), name="watcher's clothes", group=figure)
    place.thing(lathe([(.21, 1.12), (.19, 1.115), (.115, 1.13), (.105, 1.22), (0, 1.235)], 24).moved((0, .33, 0)), place.material(paints.plain, colour="#6e6248", rough=.9), name="sun hat", group=figure)
    arm = place.group("arm", at=(.17, .32, .82), group=figure)
    held = sculpt.Clay().add(sculpt.limb([(0, 0, 0), (.13, -.19, -.17), (.10, -.42, -.10)], [.055, .045, .035]), soft=.03).skin(.016)
    place.thing(held, place.material(paints.cloth, colour="#3a4152"), name="its arm", group=arm)
    place.thing(lathe([(.004, 0), (.004, .07), (.036, .13), (.040, .17), (.037, .17), (.004, .10)], 16).moved((.10, -.46, -.12)), place.material(paints.shine, colour="#ffb35a", strength=1.6), name="its glass", group=arm)
    place.act(arm, "rotation_euler", [(0, 0), (1.0, -.75), (3.0, -.80), (3.6, -.45), (4.4, -1.15), (5.4, -1.1), (6.6, 0)], .52, part=0)
    place.hid("watcher", figure)


def moored(place):
    """Where the paper boat is."""
    return place.room_near(place.beside(.66, .75 * place.reach), .15 * place.hand, .17 * place.hand)


def paper_boat(place):
    k, spot = place.hand * .62, moored(place)
    boat = place.group("paper boat", at=spot, turn=(0, 0, math.radians(place.side) + 1.15), size=k)
    # Folded from one sheet: two sides that meet at both ends, and a peak in the middle.
    side = lambda s: Shape([(0, -.29, .088), (s * .062, -.10, .052), (s * .062, .10, .052), (0, .29, .088), (s * .018, .17, -.006), (s * .018, -.17, -.006)], [(np.array([[0, 5, 1], [3, 2, 4]]), 0), (np.array([[1, 5, 4, 2]]), 0)])
    peak = lambda s: Shape([(s * .046, -.115, .044), (0, 0, .152), (s * .046, .115, .044)], [(np.array([[0, 2, 1]]), 0)])
    place.thing(joined(side(-1), side(1), peak(-1), peak(1)), paper, name="paper boat", group=boat, smooth=False)
    place.thing(lathe([(.008, .03), (.008, .072), (0, .072)], 14).moved((0, .150, .018)), place.material(paints.plain, colour="#e9dfc8", rough=.6), name="candle", group=boat)
    flame = place.thing(ball((.0055, .0055, .014), 12, 10).moved((0, .150, .106)), place.material(paints.shine, colour="#ffb25a", strength=22.0), name="flame", group=boat)
    lamp = air.lamp(place, "POINT", .17 * k * k, 1950, "candle light", at=(0, .150, .115), group=boat, shadow_soft_size=.006 * k)
    flame.visible_shadow = False
    flicker = 1 + place.dice.uniform(-.22, .16, place.times(.16))
    place.play(lamp.data, "energy", lamp.data.energy * flicker)
    for part, far in (0, .05), (1, .035):
        place.play(boat, "location", spot[part] + far * k * np.sin(np.arange(16) / 16 * AROUND + part * 1.6), part=part, how="BEZIER")
    place.play(boat, "rotation_euler", .035 * np.sin(np.arange(24) / 24 * AROUND * 3), part=0, how="BEZIER")
    place.play(boat, "rotation_euler", boat.rotation_euler.z + .22 * np.sin(np.arange(16) / 16 * AROUND), part=2, how="BEZIER")
    place.hid("paper-boat", boat)


def paper(t):
    p = t.own
    lines = t.step(t.abs(t.fract(p.z * 90 + p.y * 12) - .5), .06, .0) * .35  # it was written on
    return t.leaf(t.mix(lines, "#b9ad94", "#4a5a86"), "#ffcf8a", share=.4, rough=.9)


def door(place, whole):
    """Whoever lives behind it wonders whether it's over yet."""
    size = 1.3 * vast(place)
    spot = np.array([-62.0 * vast(place), 122.0 * vast(place) * place.deep, 0])
    figure = place.group("door", at=spot, turn=(0, 0, .55), size=size, group=whole)
    paint, frame = place.material(paints.plain, colour="#27485a", rough=.45), place.material(paints.plain, colour="#1c1a1a", rough=.6)
    place.thing(joined(block((.12, .16, 2.3), .01).moved((-.52, 0, 1.13)), block((.12, .16, 2.3), .01).moved((.52, 0, 1.13)), block((1.16, .16, .12), .01).moved((0, 0, 2.24))), frame, name="door frame", group=figure, smooth=False)
    room = place.thing(block((.92, .02, 2.2)).moved((0, .05, 1.1)), place.material(paints.shine, colour="#ffb765", strength=1.6), name="light behind the door", group=figure, smooth=False)
    leaf = place.group("hinge", at=(-.46, -.02, 0), group=figure)
    panels = [block((.92, .05, 2.18), .008).moved((.46, 0, 1.1))] + [block((.32, .07, h), .02).moved((x, 0, z)) for x in (.25, .67) for z, h in ((.52, .72), (1.52, .92))]
    place.thing(joined(*panels), paint, name="door", group=leaf, smooth=False)
    place.thing(ball(.035, 12, 8).moved((.84, -.07, 1.05)), place.material(paints.brass), name="knob", group=leaf)
    who = sculpt.Clay().add(sculpt.limb([(0, 0, .0), (0, 0, 1.1), (0, 0, 1.45)], [.13, .16, .13]), sculpt.ball((0, 0, 1.68), (.11, .12, .14)), soft=.08).skin(.03)
    shade = place.thing(who, place.material(paints.plain, colour="#050505", rough=.9), name="who looks out", group=figure, at=(.62, .02, 0))
    lamp = air.lamp(place, "AREA", 0.0, 2400, "light from the door", at=(0, -.02, 1.2), turn=(math.radians(90), 0, 0), group=figure, shape="RECTANGLE", size=.8 * size, size_y=2.0 * size)
    when = place.act(leaf, "rotation_euler", [(0, 0), (1.6, -1.15), (5.6, -1.25), (7.0, -.02), (7.2, 0)], .72, part=2)
    place.act(lamp.data, "energy", [(0, 0), (1.6, 60 * size**2 * place.unit**2), (5.6, 60 * size**2 * place.unit**2), (7.0, 0), (7.2, 0)], .72)
    place.act(shade, "location", [(0, .62), (2.0, .62), (3.0, .22), (4.8, .26), (5.4, .62), (7.2, .62)], .72, part=0)
    room.visible_diffuse = False
    place.hid("door", figure, when)


def heron(place):
    """It fishes for stars. One lies on the water, it takes it and swallows it, and after a while another comes down."""
    v = vast(place)
    spot = place.at(-158 * v, 400 * v)
    bird = pieces.build(place, "heron", at=spot, turn=math.radians(place.side) + 1.95, size=v)
    fishing = bird.fish(start=.18)
    struck, there = fishing.strikes
    gone, done = (struck + (second - struck) % place.loop for second in fishing.swallows)  # one after the other, even where the loop ends in between
    share, pace = 1 / place.loop, min(1.0, place.loop / 26)
    place.splashes = [(step[1], step[0], strong) for one in fishing.steps for step, strong in ((one.leaves, .6), (one.meets, 1.0))] + [(there, struck, 1.5), (there, fishing.leaves, 1.1)]
    place.best = (struck + .85 * (gone - struck)) % place.loop

    glow = place.material(paints.shine, colour="#fff1d2", strength=55.0)
    light = lambda name, group: (place.thing(ball(1.5, 16, 10), glow, name=name, group=group), air.lamp(place, "POINT", 1.0, 4300, f"light of the {name}", shadow_soft_size=1.5 * v, group=group))
    floating = place.group("where the star lies", at=np.asarray(there) + [0, 0, 1.1 * v], size=v)  # as large as the bird's own metres, like the one in its beak
    lying = light("star on the water", group=floating)
    caught = light("star in its beak", group=bird.joints["tip"])
    strong = 9e4 * (v * place.unit) ** 2
    comes, falls = done + 2.6 * pace, 1.4 * pace  # when the next one starts to fall, and for how long

    def shines(pair, keys):
        """Runs how bright a star is through (second, how much of its light), once in the loop."""
        first = keys[0][0]
        moments = [(at - first, much) for at, much in keys]
        for part in range(3):
            place.act(pair[0], "scale", [(at, max(much, .001)) for at, much in moments], first * share, part=part, how="LINEAR")
        place.act(pair[1].data, "energy", [(at, much * strong) for at, much in moments], first * share, how="LINEAR")

    shines(caught, [(struck, 0), (struck + .1, 1), (gone, 1), (gone + .35, 0)])
    shines(lying, [(struck - .02, 1), (struck + .08, 0), (comes + falls, 0), (comes + falls + .06, 2.2), (comes + falls + .8 * pace, 1)])
    # It shines through the throat that it goes down.
    lump = place.thing(ball((4.6, 4.6, 5.4), 24, 16), through_skin, name="star in its throat", group=bird.joints["gullet"], airy=True)
    for part in range(3):
        place.act(lump, "scale", [(0, .001), (.4, 1), ((done - gone) * .6, .8), (done - gone, .001)], gone * share, part=part, how="LINEAR")
    # The next one falls out of the sky into its own reflection.
    tail = np.linspace(0, 1, 24)
    streak = place.thing(tube(np.stack([tail * 0, tail * 0, tail * 150 * v], -1), 1.1 * v * (1 - tail) ** .7 + .03 * v, 8).noted(up=np.repeat(tail, 8)), falling, name="falling star", airy=True)
    high = 420 * v
    lean = np.array([math.cos(math.radians(place.side)), math.sin(math.radians(place.side)), 0]) * 60 * v
    moves.led(place, streak, [0, .01, falls, falls + .01], np.array([there + [0, 0, -400 * v], there + lean + [0, 0, high], there, there + [0, 0, -400 * v]]), (0, -1, 0), start=comes * share)
    return bird


def far_mist(place):
    """A breath of mist on the water where the heron stands, without which nobody could tell how far off it is."""
    v, dice = vast(place), place.dice
    x, y = np.meshgrid(np.linspace(0, 1, 12), np.linspace(0, 1, 6))
    bank = floor.kinds(place, [Shape(np.stack([(x - .5) * 210, x * 0, y * 21 - .5], -1).reshape(-1, 3), grid(12, 6), dict(across=x.ravel(), high=y.ravel()))], vapour, name="far mist")
    n = 12
    floor.strew(place, bank, place.at((-150 + np.linspace(-190, 260, n)) * v, (385 - dice.uniform(0, 45, n)) * v), np.full(n, math.radians(place.side)), dice.uniform(.6, 1.2, n) * v, name="far mist", airy=True)


def vapour(t):
    x, y = t.note("across") * 2 - 1, t.note("high")
    seed = t.chance * 40
    drifts = t.flowing(t.vec(x * 4.0, y * 1.3, seed), (.10, 0, 0), lambda p: t.noise(p + t.noise(p, .9, detail=2, three=True) * .4, 1.0, detail=6, rough=.55), every=15)
    return t.veil(t.step(drifts, .30, .75) * t.step(t.abs(x), 1, .3) * t.step(y, 0, .04) * (1 - y) ** 1.6 * .75, (.125, .060, .030), 1.0)


def through_skin(t):
    """Light that comes through skin and feathers from inside: strong in the middle, and nothing at its edge."""
    return t.veil((1 - t.grazing) ** 2.2 * .55, (1.0, .74, .42), 2.6)


def falling(t):
    return t.veil((1 - t.note("up")) ** 1.6 * .9, (1.0, .93, .78), 9.0)


def build(place):
    heron(place)
    far_mist(place)
    sea = floor.ground(place, lambda t, at: at.x * 0, water, far=9000 * vast(place), spokes=500, told=lambda points: dict(zip(("feet", "foot"), floor.round_feet(place, points, 1.4))))
    plates = [holes.plate(place, f"bent light {i}", plate) for i, plate in enumerate(holes.bent_light())]
    air.sky(place, lambda t, way: heaven(t, way, plates), fill=.8)
    behind = place.side + 180
    lamps = [air.sun(place, behind - ASIDE - aside, up, power, (1, .56, .24), soft=12, name="ring of fire") for aside, up, power in ((0, UP, 7.0), (24, 24, 5.0))]
    lamps.append(air.sun(place, place.side - 48, 34, .36, (.66, .80, 1.0), soft=16, name="young nebula"))
    for lamp in lamps:
        lamp.visible_glossy = False  # what shines in the water is the sky itself
    fire = dict(spares=[sea])
    air.on_model(place, behind - 62, 20, 5.0, (1, .52, .20), wide=1.5, far=2.4, name="fire from the side", **fire)
    air.on_model(place, behind + 14, 50, 7.0, (1, .66, .34), wide=.9, far=2.6, name="fire from behind", **fire)
    air.on_model(place, behind - 30, 1, 3.6, (1, .44, .15), wide=1.6, far=1.7, name="fire in the water", **fire)
    air.on_model(place, place.side + 62, 2, 1.7, (1, .46, .17), wide=2.4, far=2.2, name="what the water throws back", **fire)
    whole = place.group("far off", turn=(0, 0, math.radians(place.side)))
    if place.hides("walker"):
        spots, born = steps(place)
        place.hid("walker", place.at(*spots[10]), (born[0], born[-1] + 4))
    for name, make in (("city", lambda: city(place)), ("watcher", lambda: watcher(place, whole)), ("paper-boat", lambda: paper_boat(place)), ("door", lambda: door(place, whole))):
        if place.hides(name):
            make()
    air.develop(place, .7, "AgX - Medium High Contrast", bloom=.5, over=2.4, wide=.75)
