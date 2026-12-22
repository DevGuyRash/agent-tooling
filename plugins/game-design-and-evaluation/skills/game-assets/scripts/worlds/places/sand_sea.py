"""A desert that is a sea."""
import math

import numpy as np

from .. import air, floor, moves, paints, pieces
from ..pieces.craft import sculpt
from ..shape import AROUND, Shape, ball, grid, joined, lathe, smooth, tube

ABOUT = {
    "title": "The sand sea",
    "says": "A desert that behaves like an ocean, with a wave of sand as high as a cathedral breaking over the model.",
    "light": "one low, hot sun from the right, gold thrown back from the wave, and a clear blue sky",
    "shows": ["what hard light does to a form", "bright sand against deep shade", "how a model holds up in front of something far larger"],
    "words": ["desert", "sand", "dune", "sun", "sunset", "hot", "dry", "wave", "sea", "gold", "blue", "hard", "shadow", "day", "wind", "epic", "surreal", "outdoors", "wide", "whale"],
    "sizes": (0.02, 200),
    "view": {"round": 32, "up": 0.5, "lens": 24, "fill": 0.40, "low": 0.165, "left": -0.10},
    "seconds": 24,
    "costs": {"memory": 2.0, "build": 20, "picture": 40},
    "dusty": True,
    "hides": {
        "rider": "somebody in a striped bathing suit rides the wave on a board, along the edge of its shade, until it throws them",
        "ship": "a three-master climbs over a dune on the horizon and goes down behind it",
        "lighthouse": "a lighthouse stands on the last dune before the sky, and it's lit",
        "footsteps": "bare footprints lead toward the wave and end at a straw hat",
        "bottle": "a bottle with a letter in it has washed up in the sand",
        "gulls": "gulls wheel over the place where the whale comes up, a long way from any water",
    },
    "also": {
        "by-night": {
            "title": "The sand sea by night",
            "says": "The same desert under the stars, where the sand shines blue wherever it's thin or stirred, as some seas do. The wave is lit up from inside, and a dark whale crosses it.",
            "light": "blue light from the wave on one side and from the sand round the model\'s feet, a cold edge from behind, and one warm beam that sweeps the horizon",
            "shows": ["what a model looks like by moonlight", "coloured light from below and from one side", "what glows on the model"],
            "costs": {"memory": 3.0, "build": 25, "picture": 60},
            "words": ["desert", "sand", "dune", "night", "dark", "moon", "moonlight", "stars", "galaxy", "blue", "neon", "glow", "glowing", "cold", "wave", "sea", "epic", "surreal", "outdoors", "wide", "whale"],
        },
    },
}

SUN = 180 + 32 - 95, 17.0
MOON = 180 + 32 - 88, 33.0
BAND = np.cross(air.toward(180 + 32 + 10, 4), air.toward(180 + 32 - 42, 34))  # square to the band of stars, which rises behind the wave and leans over the whale
WIND = 9.0  # metres a second, from left to right in the picture

# The outline of a wave as it breaks, from the sand in front of it up its face, round its lip and down its back, and of one that's still only a dune. Heights and widths in wave heights.
BREAKING = [(2.6, -.03), (1.8, 0), (1.15, .03), (.62, .10), (.22, .22), (-.03, .39), (-.11, .57), (-.04, .74), (.14, .875), (.38, .95), (.62, .955), (.83, .91), (.99, .83), (1.09, .73),
            (1.150, .62), (1.140, .74), (1.05, .89), (.86, 1.01), (.58, 1.085), (.26, 1.10), (-.10, 1.05), (-.50, .93), (-.98, .74), (-1.55, .49), (-2.25, .23), (-3.2, .05), (-4.2, -.03)]
RISING = [(2.6, -.03), (2.1, .0), (1.65, .05), (1.30, .14), (1.02, .27), (.80, .40), (.60, .54), (.44, .67), (.30, .78), (.20, .87), (.12, .93), (.06, .972), (.02, .992), (0, 1.0), (-.03, .998), (-.08, .985),
          (-.17, .955), (-.32, .90), (-.52, .82), (-.80, .70), (-1.15, .55), (-1.6, .38), (-2.2, .20), (-2.8, .07), (-3.3, .02), (-4.2, -.03)]
NEARER = 11.0  # how far to the right the whole of it stands, in metres, so that it hangs over the model
LIP, TOP = 14, 19  # which of those is the tip of the lip, and which the highest


def vast(place):
    """How much larger than beside a person everything far off is, so that it looks as large beside a train."""
    return max(1.0, place.reach / 6) ** .9


class Wave:
    """Where the wave stands. It's seen as painters like to see one: from in front of its shoulder, so that its hollow opens towards us and its lip hangs out over the model against
    the sky. at[i, j] is a spot on it, i along its crest and j up its face, over the lip and down its back."""

    def __init__(self, place, steps=640, rows=340):
        far = vast(place)
        line = (smooth(np.array([(-34, -30, 0), (-42, 2, 0), (-48, 36, 0), (-46, 68, 0), (-33, 100, 0), (-6, 132, 0), (36, 164, 0)]), steps)[:, :2] + [NEARER, 0]) * [far, far * place.deep]
        s = np.linspace(0, 1, steps)
        even = lambda values: np.convolve(np.pad(values, 32, mode="edge"), np.hanning(65) / np.hanning(65).sum(), "valid")
        self.high = even(np.interp(s, [0, .14, .28, .40, .52, .66, .82, 1], [2.3, 9.5, 21, 32, 37, 32, 15, 3.5])) * far
        self.broken = even(np.interp(s, [0, .18, .32, .42, .60, .74, .88, 1], [0, 0, .6, 1, 1, .6, .05, 0]))
        ahead = np.gradient(line, axis=0)
        ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
        self.ahead, self.out = ahead, np.stack([ahead[:, 1], -ahead[:, 0]], -1)  # along its crest, and the way it breaks
        curl, plain = (smooth(np.column_stack([profile, np.zeros(len(profile))]), rows)[:, :2] for profile in (BREAKING, RISING))
        self.lip, self.top = (round(i / (len(BREAKING) - 1) * (rows - 1)) for i in (LIP, TOP))
        shape = curl[None] * self.broken[:, None, None] + plain[None] * (1 - self.broken[:, None, None])

        # The lip breaks up into claws, which reach out and hang.
        crest = np.column_stack([line, self.high])
        reaches = place.measure(lambda t, at: t.noise(at, 15 * far, detail=1, rough=.4), crest) - .5
        reaches = np.clip(reaches * 3.2 + .1, -.5, 1.0) * self.broken
        hangs = np.exp(-((np.arange(rows) - self.lip) / (rows * .11)) ** 2)
        shape[..., 0] += reaches[:, None] * hangs * .15
        shape[..., 1] -= np.maximum(reaches, 0)[:, None] * hangs * .05

        flat = line[:, None] + self.out[:, None] * (shape[..., :1] * (self.high * (1 + .05 * np.sin(s * 23) + .03 * np.sin(s * 57 + 1)))[:, None, None])
        self.at = np.concatenate([flat, shape[..., 1:] * self.high[:, None, None]], -1)
        across = np.gradient(self.at, axis=1)
        normal = np.cross(np.gradient(self.at, axis=0), across)
        self.normal = normal / np.maximum(np.linalg.norm(normal, axis=-1, keepdims=True), 1e-9)
        self.up_it = np.cumsum(np.linalg.norm(across, axis=-1), axis=1) / far  # how far a grain has gone from the foot
        spots, grown = self.at.reshape(-1, 3), self.at.shape[:2]
        noise = lambda size, detail=2, rough=.5, flat=(1, 1, 1): place.measure(lambda t, at: t.noise(at * flat, size * far, detail=detail, rough=rough), spots).reshape(grown) - .5
        past = np.arange(rows) - self.lip  # how many rows from the tip of the lip, over it and up its back
        lumps, ragged = noise(20, 5, .52, (1, 1, .5)), noise(2.2, 5, .62)
        # Behind the lip the sand has slipped down towards it, one slab after the other, each with a steep edge that the next has left.
        slid = ((self.up_it - self.up_it[:, self.lip, None]) / 7.5 + noise(16, 4, .55) * 3.4) % 1
        slipping = np.interp(past, [3, 16, 60, 120], [0, 1, .55, 0])[None] * self.broken[:, None] * np.clip(noise(12) * 3.2 + .75, 0, 1)
        self.edge = slipping * np.clip(1 - (1 - slid) / .10, 0, 1)
        rough = np.interp(past, [-30, -9, 6, 20, 50], [0, .4, .25, 1, .3])[None] * self.broken[:, None]
        self.at = self.at + self.normal * ((lumps * .10 + ragged * rough * .030) * self.high[:, None] + slipping * (slid**.8 - .55) * 1.15 * far)[..., None]
        # The lip itself is torn: tongues of sand hang from it, some long, some short, each as wide as chance has it.
        torn = place.measure(lambda t, at: (t.noise(at, 6.5 * far, detail=1) - .5) * 2.6 + (t.noise(at + 70, 2.6 * far, detail=2) - .5) * 1.9 + (t.noise(at + 140, 1.1 * far, detail=1) - .5) * .9, crest) * self.broken
        hung = np.exp(-(past / 7.0) ** 2)
        self.at = self.at + (np.column_stack([self.out * .30, np.full(steps, -.95)]) * (torn * 3.2 * far)[:, None])[:, None] * hung[None, :, None]
        self.reaches, self.far = reaches, far
        self.at[..., 2] = np.minimum(self.at[..., 2], place.sight(place.at(self.at[..., 0], self.at[..., 1] / place.deep)))  # it goes flat wherever a camera looks through it

    def on(self, along, up):
        """Spots on it, the way along its crest there and the way out of it. along, up: from 0 to 1, as many of one as of the other."""
        steps, rows = self.at.shape[:2]
        i, j = np.clip(np.asarray(along) * (steps - 1), 0, steps - 1.001), np.clip(np.asarray(up) * (rows - 1), 0, rows - 1.001)
        a, b = i.astype(int), j.astype(int)
        p, q = (i - a)[:, None], (j - b)[:, None]
        spots = (self.at[a, b] * (1 - q) + self.at[a, b + 1] * q) * (1 - p) + (self.at[a + 1, b] * (1 - q) + self.at[a + 1, b + 1] * q) * p
        return spots, np.column_stack([self.ahead[a], np.zeros(len(a))]), self.normal[a, b]

    def shape(self):
        steps, rows = self.at.shape[:2]
        along = np.cumsum(np.concatenate([[0], np.linalg.norm(np.diff(self.at[:, self.top], axis=0), axis=1)])) / self.far
        hung = np.exp(-((np.arange(rows) - self.lip) / (rows * .05)) ** 2)
        back = np.clip((np.arange(rows) - self.lip) / (rows * .10), 0, 1)
        thin = np.interp(np.arange(rows) / self.lip, [.08, .30, .58, .86, 1, 1.05, 1.30], [0, .16, .62, 1, .95, .55, 0])  # by night light comes through its wall, most of all under the lip
        return Shape(self.at.reshape(-1, 3), grid(rows, steps), dict(run=self.up_it.ravel(), along=np.repeat(along, rows), wave=np.repeat(self.high / self.high.max(), rows), lip=np.outer(self.broken, hung).ravel(),
                                                                       back=np.tile(back, steps), cracked=self.edge.ravel(), thin=np.outer(.25 + .75 * self.broken, thin).ravel()))


def swell(t, at):
    """Rows of waves out to the horizon, each higher than the one before it, and only a gentle rise and fall close by. As the picture has it, so they're as wide as they're high through any
    lens and round any model."""
    v = vast(t.place)
    right, beyond = t.seen(at)
    q = t.vec(right, beyond, 0) / v
    far = t.length(q)
    bend = t.noise(q, 170, detail=2) * 1.5 + t.noise(q + 90, 60, detail=1) * .25
    row = t.fract(q.y / 150 + q.x / 420 + bend)
    rise = -t.melt(-((row / .76) ** 1.7), -(((1 - row) / .24) ** .8), .05)
    high = t.noise(q + 300, 130, detail=1) * 1.5 - .2
    dunes = rise * high * (t.min(far, 900) * .085) * t.step(far, 90, 330)
    near = (t.noise(q + 40, 27, detail=2, rough=.42) - .36) * 9.5 * t.step(far, 20, 75) * t.step(far, 420, 130) + t.noise(q, 21, detail=2, rough=.42) * 1.6 * t.step(far, 7, 70)
    return (dunes + near + t.noise(q, 3.5, detail=1) * .15 * t.step(far, 220, 60)) * v


def ripples(t, at, size, seed=0.0):
    """What the wind writes: crests that wander, fork and die away, no two alike, each steep on the side away from the wind."""
    right, beyond = t.seen(at + seed)
    bend = t.noise(at + seed, size * 11, detail=3) * 7 + t.noise(at - seed, size * 3, detail=1) * .9
    row = t.fract(right / size + bend + t.noise(at, size * 26, detail=2) * 9)
    return -t.melt(-(row / .72), -((1 - row) / .28), .22) * (.55 + t.noise(t.vec(right / size, beyond / (size * 5), 0), 1.6, detail=1) * .9)


def foam(t, at):
    """The lace that a wave leaves behind it, in paler sand."""
    at = at / vast(t.place)
    right, beyond = t.seen(at)
    p = t.vec(right, beyond * .55, 0) + (t.noise(at, 3.5, detail=3, three=True) - .5) * 3.2
    lace = t.step(t.cells(p, 1.7, feature="DISTANCE_TO_EDGE", flat=True), .16, .02) + t.step(t.cells(p + 7, .62, feature="DISTANCE_TO_EDGE", flat=True), .13, .0) * .6
    where = t.step(t.noise(t.vec(right, beyond * .35, 3), 9, detail=4), .47, .66)
    return t.min(lace, 1.0) * where * t.step(t.noise(at, .35, detail=3), .28, .55)


def footsteps(t, at):
    """How deep a barefoot walker trod at each spot, in metres, on a way that bends a little and then ends."""
    place, k = t.place, t.place.hand
    right, beyond = t.seen(at)
    (x, y), far, first, last = walk(place)
    out = t.turned(t.vec(right - x, beyond - y, 0), -first)
    along, off = t.angle(out.y, out.x) * (math.copysign(far, last) / k), (t.length(out) - far) / k
    count = t.floor(along / .74)
    hand = (count % 2) * 2 - 1
    u, v = along - (count + .5) * .74 + t.dice(t.vec(count, 1, 0)) * .08, (off - hand * .10 - (t.dice(t.vec(count, 2, 0)) - .5) * .04) * hand
    pressed = 0.0
    for du, dv, long, wide in ((.055, 0, .058, .046), (-.075, .006, .040, .032), (-.012, .020, .070, .022), (.135, -.028, .017, .015), (.140, -.006, .013, .011), (.135, .012, .012, .010), (.126, .027, .011, .009), (.112, .041, .010, .008)):
        pressed = t.max(pressed, t.step(t.length(t.vec((u - du) / long, (v - dv) / wide, 0)), 1.25, .55))
    rim = t.step(t.length(t.vec(u / .20, v / .10, 0)), 1.35, .75) * (1 - pressed)
    there = (along > 0) * (along < abs(last) * far / k)
    return (pressed * .030 - rim * .007) * k * there


def walk(place):
    """The arc that the walker went: its middle, how far out it is, the angle it begins at and how far round it goes. As the picture has it."""
    start, end = np.array([-.62, -.55]) * place.reach, np.array([-1.40, 2.7]) * place.reach
    half, middle = np.linalg.norm(end - start) / 2, (start + end) / 2
    way = (end - start) / (2 * half)
    far = half * 2.4
    centre = middle + np.array([way[1], -way[0]]) * math.sqrt(far**2 - half**2)
    first, last = (math.atan2(*(spot - centre)[::-1]) for spot in (start, end))
    return centre, far, first, (last - first + math.pi) % AROUND - math.pi


def grains(t, wave=False, loose=False):
    """Sand. On the wave it runs in streams, up the face and over the lip, as water does. By night it shines where it's stirred. loose: a lump or a heap of it, away from the model's feet."""
    at = t.here
    near, close = t.step(t.away, 90, 14), t.step(t.away, 9, 1)
    broad = t.step(t.noise(at + 3, 3.4, detail=4), .36, .66) + .12
    fine = t.step(t.noise(at + 11, 2.4, detail=3), .34, .62)
    relief = (ripples(t, at, .115) * broad * .0105 + ripples(t, at, .052, 5.0) * fine * .0045 * t.step(t.away, 20, 5)) * near
    relief = relief + t.noise(at, .55, detail=6, rough=.58) * .030 + t.noise(at, .035, detail=3, rough=.6) * .0034 * t.step(t.away, 30, 6) + t.noise(at, .0045, detail=2) * .0011 * close + t.noise(at, .0009, detail=1) * .00035 * t.step(t.away, 1.2, .2)
    tone = t.mix(t.noise(at, 17, detail=6, rough=.55), "#bf8f5c", "#e2bd88")
    tone = t.mix(t.noise(at, .9, detail=5, rough=.6) * .30, tone, "#99693d")
    stirred = 0.0
    if wave:
        run, along = t.note("run"), t.note("along")
        there, over, back = t.step(t.note("wave"), .02, .20), t.note("lip"), t.note("back")
        streams = t.flowing(t.vec(along, run, 0), (0, 1.5, 0), lambda p: t.noise(p * (1, .085, 1) + t.vec(t.noise(p, 26, detail=3) * 5, 0, 0), 1.5, detail=9, rough=.66), every=6)
        broadly = t.noise(t.vec(along + t.noise(at, 40, detail=2) * 14, run * .06, 0), 8, detail=3)
        layers = t.noise(t.vec(run + t.noise(at, 30, detail=4) * 9, 0, 0), 2.6, detail=5, rough=.7)  # older sand, laid down in bands
        across = t.noise(t.vec(along * .16, run + t.noise(t.vec(along, run, 0), 3.5, detail=3) * 2.4, 0), .34, detail=2, rough=.5) * t.step(t.noise(t.vec(along, run * .4, 5), 7, detail=3), .40, .62)
        blown = t.noise(t.vec(along * .22 + t.noise(at, 6, detail=2) * 1.6, run + t.noise(at, 9, detail=3) * 5, 0), .85, detail=5, rough=.55)  # the wind's own ripples, on its back
        grit, gravel = t.noise(at, .24, detail=6, rough=.78), t.noise(at, 1.1, detail=7, rough=.74)
        face = streams * (.55 - over * .32) + broadly * (1.25 - over * .6) + layers * .30 + across * .10
        top = blown * .34 + broadly * .55 + gravel * .42 + streams * .10
        relief = relief * (1 - there * .5) + (t.mix(back, face, top) + grit * .085 - t.note("cracked") * .30) * there
        tone = t.mix(there * t.step(streams, .36, .70) * (.38 - over * .22) * (1 - back * .8), tone, "#99693d")
        tone = t.mix(there * t.step(layers, .52, .66) * .32 * (1 - back * .6), tone, "#875530")
        tone = t.mix(there * back * t.step(gravel, .42, .66) * .40, tone, "#a8763f")
        tone = t.mix(t.note("cracked") * .55, tone, "#8a5a30")
        spills = over * t.step(t.noise(t.vec(along, run * .2, 0), 1.6, detail=6, rough=.7), .40, .62)
        tone = t.mix(spills * .25, tone, "#f0dcb8")
        stirred = there * (over * (.35 + spills * .65) + t.note("cracked") * .30)
        inside = there * t.note("thin") * t.step(broadly, .20, .72, .22, 1.0) * t.step(streams, .22, .74, .62, 1.0) * t.step(layers, .40, .70, 1.0, .62)
    else:
        feet = 0.0 if loose else 2.718 ** (-t.note("feet") / .055)
        if t.place.hides("footsteps"):
            pressed = footsteps(t, at)
            relief = relief - pressed
            stirred = t.max(pressed, 0) * (14 / t.place.hand)
        lace = foam(t, at)
        stirred = stirred + lace * .55 + feet * t.step(t.noise(at, .05 * t.place.models[0].size, detail=3), .25, .65) * .8
        tone = t.mix(lace * .75, tone, "#f6e6c6")
        relief = relief + lace * .012
    shine = {}
    if t.place.light == "by-night":  # moonlight takes the colour out of things
        tone, shine = t.mix(.80, tone, "#5f7596"), dict(Emission_Color=SHINE, Emission_Strength=stirred)
        if wave:
            shine = dict(Emission_Color=t.mix(t.step(inside, .15, .95), SHINE, (.022, .40, 1.0)), Emission_Strength=stirred + inside * 1.5)
    return t.surface(tone, .82, height=relief, Diffuse_Roughness=.7, Specular_IOR_Level=.22, **shine)


def sand(t):
    return grains(t)


def loose_sand(t):
    return grains(t, loose=True)


def wave_sand(t):
    return grains(t, wave=True)


def night(t, way):
    low = 2.718 ** (-t.max(way.z, 0) * 7)
    stars = air.deep_space(t, way, BAND, crowd=.55) * (.50, .74, 1.12)
    return stars * (1.35 * (1 - low * .8)) + t.vec(.0018, .0058, .016) + t.vec(.004, .020, .042) * low


def heaven(t, way):
    """Clear, with a few high clouds that the wind has combed out."""
    toward = t.dot(way, tuple(air.toward(*SUN)))
    sky = air.daylight(t, way, *SUN, dust=1.0) * .135
    level = way.z + .07
    p = t.turned(t.vec(way.x / level, way.y / level, 0), -.9)
    bend = t.noise(p, 1.6, detail=4, three=True)
    combed = t.noise(p * (.22, 1.5, 1) + bend * (.35, 1.0, 0), .42, detail=9, rough=.66)
    where = t.step(t.noise(p + 5, 1.9, detail=3), .42, .66)
    cloud = t.step(combed, .44, .82) * where * t.step(way.z, .015, .16)
    lit = t.mix(t.step(toward, -.2, 1.0), (.95, .92, .92), (3.0, 2.3, 1.55))
    return t.mix(cloud * .85, sky, lit) + t.vec(1, .74, .45) * (t.step(toward, .82, 1.0) ** 3 * .8)


GLOW, SHINE = (2.0, 1.22, .66), (.006, .17, 1.0)  # sand in the air with the sun behind it, and sand that shines by night


def in_air(t, share, strength):
    """Sand that's blown or falls or is flung up."""
    if t.place.light == "by-night":
        return t.veil(share * .75, SHINE, strength * (.22 + 2.6 * share * share))
    return t.veil(share, GLOW, strength)


def pouring(t):
    """Sand that falls from the lip. It's drawn by the second and not by the metre, so it falls faster and faster."""
    across, second = t.note("across"), t.note("second")
    seed = t.note("which") * 40
    threads = t.flowing(t.vec(across, second * 3.2 + seed, seed), (0, 3.2, 0), lambda p: t.noise(p * (1, .30, 1), .85, detail=7, rough=.64), every=2.6)
    gusts = t.boiling(t.vec(seed * 3, second * .5, 0), .8, detail=2, pace=1.4)
    share = t.note("share")
    edge = t.step(t.note("side"), 1, .25)
    body = t.step(threads, .30, .78) * .55 + t.step(threads, .52, .70) * .45
    falls = body * (1 - share * .30) * t.step(share, 1, .96) * t.step(gusts, .22, .60)
    tears = t.step(threads, .22 + share * .42, .50 + share * .42) * (1 - share) ** .8 * 1.25  # a fringe that frays out below the lip
    return in_air(t, t.min(t.mix(t.note("torn"), falls, tears) * edge * t.step(share, 0, .02) * .92, 1.0), .60)


def spray(t):
    """Sand that the wind tears off the crest: thick where it leaves, thin where it ends."""
    x, y = t.note("down"), t.note("side")
    seed = t.chance * 40
    streaks = t.flowing(t.vec(x * 24, y * 5, seed), (WIND, 0, 0), lambda p: t.noise(p * (.30, 1, 1), 1.9, detail=6, rough=.60), every=2.7)
    gusts = t.step(t.sin(t.circling(t.place.times(8), t.chance * 3)), -.6, .7, .45, 1)
    shape = t.step(t.abs(y), 1, .1) * t.step(x, 0, .03) * (1 - x) ** 1.9
    return in_air(t, t.step(streaks, .28, .66) * shape * gusts * .92, .95)


def dust(t):
    """What hangs about where it lands."""
    x, y = t.note("across") * 2 - 1, t.note("high")
    seed = t.chance * 40
    cloud = t.flowing(t.vec(x * 6, y * 3.4, seed), (.7, .8, 0), lambda p: t.noise(p + t.noise(p, 1.4, detail=2, three=True) * .5, 1.7, detail=6, rough=.56), every=5)
    shape = t.step(t.length(t.vec(x, y * 1.05, 0)), 1, .10) * t.step(y, 0, .08)
    return in_air(t, t.step(cloud, .30, .76) * shape * .55, .58)


def blown(place, wave, whole):
    """All the sand that's in the air."""
    dice, half, far = place.dice, len(wave.high), wave.far
    open_ = np.flatnonzero(wave.broken > .5)[4:-4]
    claws = np.exp(wave.reaches[open_] * 2.2)
    strips, fringe = [], []

    def curtain(i, wide, first, fall, torn):
        """Sand that falls so far from one spot of the lip, as wide as that."""
        tip = wave.at[i, wave.lip]
        seconds, side = np.linspace(0, math.sqrt(2 * fall / 9.8), 12 if torn else 36), np.linspace(-1, 1, 9)
        drop = tip + np.outer(seconds * first, [*wave.out[i], 0]) - np.outer(4.9 * seconds**2, [0, 0, 1]) + [0, 0, .25 * far]
        spread = wide * (1 + seconds * .30)
        points = drop[:, None] + np.array([*wave.ahead[i], 0])[None, None] * (side[None, :] * spread[:, None])[..., None]
        n = len(seconds)
        return Shape(points.reshape(-1, 3), grid(9, n), dict(across=(side[None] * spread[:, None]).ravel(), side=np.tile(np.abs(side), n), second=np.repeat(seconds, 9), share=np.repeat(seconds / seconds[-1], 9))).noted(which=dice.random(), torn=torn)

    for _ in range(round(74 * max(.4, place.detail))):
        i = int(dice.choice(open_, p=claws / claws.sum()))
        strips.append(curtain(i, dice.lognormal(.55, .80) * (wave.high[i] / 40) ** .5, dice.uniform(1.0, 3.4) * far**.5, wave.at[i, wave.lip, 2] + .5, 0.0))
    for i in dice.choice(open_, round(320 * max(.4, place.detail))):
        fringe.append(curtain(int(i), dice.uniform(.8, 3.2) * far, dice.uniform(.6, 2.8) * far**.5, dice.uniform(3, 15) * far, 1.0))
    place.thing(joined(*strips, *fringe), pouring, name="sand that pours off the lip", group=whole, airy=True)

    ends = np.array([strip.points[-5] for strip in strips])  # and heaps up where it lands
    ring, turn = np.meshgrid(np.linspace(0, 1, 14), np.arange(28) / 28 * AROUND, indexing="ij")
    heap = Shape(np.stack([ring * np.cos(turn) * 5.4, ring * np.sin(turn) * 5.4, 1.9 * np.maximum(1 - ring, 0) ** 1.25 - .35 * ring], -1).reshape(-1, 3) * far, grid(28, 14, closed=True)[:, ::-1])
    heap.points += (place.measure(lambda t, at: t.noise(at, 2.2 * far, detail=4, three=True), heap.points) - .5) * 1.1 * far
    floor.strew(place, floor.kinds(place, [heap], loose_sand, name="heap"), ends + [0, 0, -.5 * far], size=dice.uniform(.45, 1.35, len(ends)), name="heaps of fallen sand").parent = whole
    many = round(420 * max(place.detail, .3))  # lumps of it break off
    i = dice.choice(open_, many, p=claws / claws.sum())
    tips, fall = wave.at[i, wave.lip], wave.at[i, wave.lip, 2] + .3
    lump = [ball((1, dice.uniform(.6, 1), dice.uniform(.5, .9)), 9, 6) for _ in range(5)]
    for one in lump:
        one.points += dice.normal(0, .13, one.points.shape).astype(np.float32)
    born = dice.uniform(0, place.loop, many)
    moves.thrown(place, floor.kinds(place, lump, loose_sand, name="lump"), tips, np.column_stack([wave.out[i] * dice.uniform(.6, 3.2, (many, 1)), dice.uniform(-.5, .4, many)]) * far**.5, born, np.sqrt(2 * fall / 9.8), size=dice.lognormal(-1.75, .55, many) * far,
                 way=lambda t, now: t.vec(t.note("roll") + t.fract(now - t.note("born")) * 60, t.note("roll") * 3, 0), roll=dice.random(many) * AROUND, name="lumps that break off").parent = whole

    x, y = np.meshgrid(np.linspace(0, 1, 26), np.linspace(-1, 1, 7))
    tongue = np.stack([x * 30, x * 0, y * (.7 + 4.4 * x**.7) + 9.0 * x - 4.5 * x**2], -1) * far
    kind = floor.kinds(place, [Shape(tongue.reshape(-1, 3), grid(26, 7), dict(down=x.ravel(), side=y.ravel()))], spray, name="spray")
    at = np.concatenate([np.linspace(half * .26, half * .84, 46).astype(int), dice.integers(half // 3, half * 4 // 5, 34)])
    spots = wave.at[at, wave.top + dice.integers(-6, 34, len(at))]
    floor.strew(place, kind, spots, dice.normal(-.10, .16, len(at)), dice.uniform(.5, 1.9, len(at)) * (wave.high[at] / wave.high.max()), name="spray off the crest", airy=True).parent = whole

    x, y = np.meshgrid(np.linspace(0, 1, 12), np.linspace(0, 1, 9))
    puff = floor.kinds(place, [Shape(np.stack([(x - .5) * 20, x * 0, y * 9], -1).reshape(-1, 3) * far, grid(12, 9), dict(across=x.ravel(), high=y.ravel()))], dust, name="dust")
    at = dice.choice(open_, 44)
    lands = wave.at[at, wave.lip] * [1, 1, 0] + np.column_stack([wave.out[at] * dice.uniform(0, 11, (44, 1)) * far, np.full(44, -.6 * far)])
    floor.strew(place, puff, lands, dice.normal(0, .3, 44), dice.uniform(.5, 1.35, 44), name="dust where it lands", airy=True).parent = whole
    at = dice.choice(open_, 40)
    floor.strew(place, puff, wave.at[at, wave.lip + 6] - [0, 0, 3.4 * far], dice.normal(0, .3, 40), dice.uniform(.35, .85, 40), name="dust off the lip", airy=True).parent = whole


WHALE = 46.0, 113.0, math.radians(-46)  # how far to the right and how far beyond it breaks through, and which way it heads
LEAP = 7.0  # seconds from the first swelling of the sand until it has closed again


def cloud(t, falling=False, bright=1.0):
    """Sand flung into the air, which thins as it falls. falling: it runs down in sheets. bright: less in the shade."""
    x, y, life = t.note("across") * 2 - 1, t.note("high") * 2 - 1, t.note("life", copy=True)
    seed = t.chance * 40
    p = t.vec(x * (3 if falling else 2), y * (.5 if falling else 2), seed)
    lumps = t.noise(p + t.noise(p, 1.2, detail=2, three=True) * (.25 if falling else .6), .7 if falling else 1.3, detail=7, rough=.60)
    shape = t.length(t.vec(x, y, 0))
    thick = t.step(lumps - shape * .55 - life * .34, -.12, .30) * t.step(life, 0, .05) * t.step(life, 1, .45)
    return in_air(t, thick * (.40 if falling else .62), (.55 + .40 * t.step(lumps, .4, .7)) * bright)


def whale(place):
    """It leaps out of the sand as others do out of the sea."""
    dice, v = place.dice, vast(place)
    size, a = 3.0 * v, math.radians(place.side)
    long = 16 * size
    spot = place.at(WHALE[0] * v, WHALE[1] * v)
    spot[2] = place.floor_at(spot)
    beast = pieces.build(place, "whale", at=spot, turn=WHALE[2] + a, size=size, dusted="#d8ae7c")
    leap = beast.breach(start=.30, seconds=LEAP)
    through, highest, hits = (leap.through + (second - leap.through) % place.loop for second in (leap.through, leap.highest, leap.hits))  # one after the other, even where the loop ends in between
    place.best = (through + .6 * (highest - through)) % place.loop
    up = np.array([0, 0, 1.0])
    ahead = np.array([math.sin(WHALE[2] + a), -math.cos(WHALE[2] + a), 0])
    aside = np.cross(up, ahead)

    # What it throws up, on cards that face us.
    x, y = np.meshgrid(np.linspace(0, 1, 9), np.linspace(0, 1, 9))
    card = lambda wide: Shape(np.stack([(x - .5) * wide, x * 0, y - .5], -1).reshape(-1, 3), grid(9, 9), dict(across=x.ravel(), high=y.ravel()))
    puff, sheet = floor.kinds(place, [card(1)], cloud, name="flung sand"), floor.kinds(place, [card(.35)], place.material(cloud, falling=True), name="falling sand")

    def fling(kind, at, goes, born, lasts, large, pull, name, **more):
        roll = dice.random(len(at)) * AROUND if kind == puff else dice.normal(0, .12, len(at))
        moves.thrown(place, kind, at, goes, born, lasts, pull=pull * v**.5, size=large * v, way=lambda t, now: t.vec(0, t.note("roll"), a), roll=roll, name=name, airy=True, **more)

    def crown(many, seconds, along, far, rise, out, lasts, large):
        """Sand that bursts up all round its body where that goes through the ground."""
        many = round(many * max(place.detail, .3))
        born = dice.uniform(*seconds, many)
        middle, way = leap.at(born)
        on = np.clip((spot[2] - middle[:, 2]) / np.maximum(np.abs(way[:, 2]), .2) * np.sign(way[:, 2]), -.45 * long, .45 * long) + dice.uniform(-along, along, many) * long
        turn, share = dice.random(many) * AROUND, dice.random(many) ** .5
        round_ = np.cos(turn)[:, None] * ahead + np.sin(turn)[:, None] * aside
        at = middle + way * on[:, None] + round_ * (share * far * long)[:, None]
        at[:, 2] = spot[2] - .5 * v
        goes = round_ * dice.uniform(.2, 1, (many, 1)) * out + up * (dice.uniform(*rise, many) * (1.15 - share * .6))[:, None]
        fling(puff, at, goes * v**.75, born, dice.uniform(*lasts, many), dice.uniform(*large, many), 6.5, "sand it throws up", swells=1.9, slows=.12)

    crown(330, (through - .1, through + 1.6), .03, .13, (7, 23), 7.0, (2.0, 4.2), (4, 12))
    crown(280, (hits - .75, hits + .35), .40, .10, (7, 24), 11, (2.2, 4.6), (4, 12))
    born = dice.uniform(through, hits - .4, round(900 * max(place.detail, .3)))  # what runs off its body
    middle, way = leap.at(born)
    at = middle + way * (dice.uniform(-.46, .42, len(born)) * long)[:, None] + aside * (dice.normal(0, .06, len(born)) * long)[:, None] - up * .05 * long
    out = at[:, 2] > spot[2] + .02 * long
    at, born = at[out], born[out]
    goes = ahead * .42 * long / LEAP + dice.normal(0, 1, (len(at), 3)) * [1, 1, 1.5]
    fling(sheet, at, goes, born, dice.uniform(1.4, 3.0, len(at)), dice.uniform(3, 11, len(at)), 7.5, "sand that runs off it", swells=1.8, slows=.1)
    return leap.at(highest)[0], (through, highest, hits)


def rider(place, wave, whole):
    """Somebody has come for the waves."""
    body = sculpt.Clay().add(sculpt.limb([(.05, .12, .60), (.08, .06, .85), (.12, .0, 1.12)], [.15, .13, .16]), sculpt.limb([(.05, .12, .62), (.20, -.20, .52)], [.12, .085]), sculpt.limb([(.05, .12, .62), (.22, .34, .48)], [.12, .085]), soft=.06).skin(.02)
    skin = sculpt.Clay().add(
        sculpt.limb([(.20, -.20, .52), (.24, -.34, .42), (.10, -.40, .20), (.02, -.42, .09)], [.075, .065, .05, .045]), sculpt.limb([(.22, .34, .48), (.25, .42, .40), (.10, .48, .20), (.02, .50, .09)], [.075, .065, .05, .045]),
        sculpt.limb([(.12, -.16, 1.14), (.22, -.44, 1.08), (.20, -.76, 1.18)], [.06, .045, .035]), sculpt.limb([(.12, .14, 1.14), (.12, .44, 1.24), (.06, .72, 1.40)], [.06, .045, .035]), sculpt.ball((.13, -.07, 1.40), (.095, .105, .125)),
        sculpt.limb([(.12, -.02, 1.14), (.13, -.05, 1.32)], [.06, .055]), soft=.05).skin(.016)
    y = np.linspace(-1.15, 1.15, 40)
    wide = .27 * np.sqrt(np.clip(1 - np.abs(y / 1.16) ** 2.6, 0, 1))
    board = joined(*(Shape(np.stack([wide * a, y, .045 + .10 * (y / 1.15) ** 4 * (y < 0) + z], -1), []) for a, z in ((-1, 0), (-.6, .035), (.6, .035), (1, 0), (.6, -.03), (-.6, -.03))))
    board = Shape(board.points.reshape(6, 40, 3).transpose(1, 0, 2).reshape(-1, 3), grid(6, 40, closed=True))
    size = 1.5 * wave.far
    figure = place.group("rider", size=size, group=whole)
    place.thing(board, place.material(board_paint), name="board", group=figure)
    place.thing(body, place.material(suit), name="suit", group=figure)
    place.thing(skin, place.material(paints.plain, colour="#a8623c", rough=.6), name="rider's skin", group=figure)
    seconds = np.linspace(0, 15.5, 90)
    share = seconds / 15.5
    along, up = .665 - .295 * share - .012 * np.sin(share * 19), .150 + .035 * np.sin(share * 21 + 1) + .02 * np.sin(share * 9)
    spots, _, out = wave.on(along, up)
    deep = np.interp(seconds, [0, .7, 14.6, 15.5], [2.4, 0, 0, 2.6])[:, None] * size
    ahead = np.gradient(spots, axis=0)
    turn = np.gradient(np.unwrap(np.arctan2(ahead[:, 1], ahead[:, 0])))[:, None]
    lean = out + np.cross(ahead / np.linalg.norm(ahead, axis=1, keepdims=True), out) * np.clip(turn * 9, -.6, .6) + [0, 0, .35]
    when = moves.led(place, figure, seconds, spots - out * deep, ahead, lean, .13)
    place.hid("rider", figure, (when[0] + .6, when[1] - .8))
    many = round(150 * max(place.detail, .4))
    born, pace = np.sort(place.dice.uniform(.5, 15.2, many)), (when[1] - when[0]) / seconds[-1]  # in a short loop the rider hurries, and so does what flies up behind
    which = np.searchsorted(seconds, born) - 1
    x, y = np.meshgrid(np.linspace(0, 1, 7), np.linspace(0, 1, 7))
    puff = floor.kinds(place, [Shape(np.stack([x - .5, x * 0, y - .35], -1).reshape(-1, 3), grid(7, 7), dict(across=x.ravel(), high=y.ravel()))], place.material(cloud, bright=.30), name="kicked up sand")
    thrown = np.where(born[:, None] > 14.4, 3.0, 1.0) * wave.far**.5
    goes = out[which] * place.dice.uniform(.8, 2.6, (many, 1)) * thrown + place.dice.normal(0, .5, (many, 3)) * thrown
    moves.thrown(place, puff, spots[which] + out[which] * .1 * size, goes, when[0] + born * pace, place.dice.uniform(.8, 2.4, many) * min(1, pace * 1.5), pull=3.0, swells=2.6, size=place.dice.uniform(1.2, 3.4, many) * size / 1.5, name="sand off the board", airy=True).parent = whole


def suit(t):
    return t.surface(t.mix(t.fract(t.own.z * 9) > .5, "#f2ead8", "#1d3f7a"), .85)


def board_paint(t):
    return t.surface(t.mix(t.abs(t.own.x) < .035, "#f3ead0", "#c2312a"), .25, Coat_Weight=.6)


def ship(place, whole):
    """It rides the far dunes as if they were what they look like."""
    y = np.linspace(-1, 1, 22)
    beam = 4.6 * np.clip(1 - np.abs(y) ** 2.8, 0, 1) ** .6
    rows = [np.stack([side * beam * part, y * 21 - 2.5 * (y < 0) * (-y) ** 6 * high / 6, high + 1.9 * np.abs(y) ** 2.4 * (high > 0)], -1) for side, part, high in ((-1, 1, 5.2), (-1, .96, 2.2), (-1, .55, -1.8), (1, .55, -1.8), (1, .96, 2.2), (1, 1, 5.2))]
    hull = Shape(np.stack(rows, 1).reshape(-1, 3), grid(6, 22, closed=True))
    timber, sails = [hull, tube([(0, -20, 7), (0, -31, 12)], [.35, .15], 6)], []
    for mast, high in ((-11.5, 34), (1, 39), (13, 30)):
        timber.append(tube([(0, mast, 2), (0, mast + .6, high)], [.45, .15], 7))
        for low, tall, broad in ((.20, .24, .44), (.47, .20, .38), (.70, .15, .29), (.87, .10, .20)):
            a, b = np.meshgrid(np.linspace(-1, 1, 9), np.linspace(0, 1, 7))
            half = broad * high * .5 * (1 - b * .18)
            sails.append(Shape(np.stack([a * half, mast - .8 - np.sin(b * math.pi) * .13 * high * .5 * (1 - a**2 * .6), (low + tall * b) * high + 2], -1).reshape(-1, 3), grid(9, 7)))
            timber.append(tube([(-half[0, -1] * 1.05, mast - .5, (low + tall) * high + 2), (half[0, -1] * 1.05, mast - .5, (low + tall) * high + 2)], .14, 5))
    for i in range(3):  # the three-cornered ones at the bow
        a, b = np.meshgrid(np.linspace(0, 1, 6), np.linspace(0, 1, 6))
        foot, head, tack = np.array([0, -13.5 - i * 1.2, 7 + i]), np.array([0, -12.0 - i * .8, 27 - i * 2]), np.array([0, -21 - i * 4, 8.5 + i * 1.6])
        sails.append(Shape((tack + (foot - tack) * a[..., None] * (1 - b[..., None]) + (head - tack) * b[..., None] + np.array([1.4, 0, 0]) * np.sin(a * 3)[..., None] * (1 - b[..., None])).reshape(-1, 3), grid(6, 6)))
    size = vast(place)
    figure = place.group("ship", size=size, group=whole)
    place.thing(joined(*timber), place.material(paints.plain, colour="#3a2618", rough=.8), name="ship", group=figure)
    place.thing(joined(*sails), canvas, name="sails", group=figure)
    heading = math.radians(-52)
    ahead = np.array([math.sin(heading), -math.cos(heading), 0])
    crest = place.skyline(13.5, (300 * size, 800 * size))[0]
    a = math.radians(place.side)
    share = np.linspace(-1, 1, 60)
    along, up = share * 42 * size, -15 * size - 34 * size * np.abs(share) ** 2.6
    middle = np.array([crest[0] * math.cos(a) + crest[1] * math.sin(a), crest[1] * math.cos(a) - crest[0] * math.sin(a), crest[2]]) - ahead * 6 * size
    when = moves.led(place, figure, (share + 1) * 8.5, middle + along[:, None] * ahead + up[:, None] * [0, 0, 1], ahead + np.array([0, 0, 1]) * (-.42 * share[:, None]), start=.12)
    place.hid("ship", crest + [0, 0, 15 * size], (when[0] + 3, when[1] - 3))


def canvas(t):
    return t.leaf(t.mix(t.noise(t.own, 3, detail=3), "#efe2c4", "#d9c49c"), "#ffe9bd", share=.45, rough=.9)


def lighthouse(place):
    size = vast(place)
    spot = place.skyline(29.7, (500 * size, 1100 * size))[0] - [0, 0, 1.5 * size]
    tower = lathe([(4.6, 0), (3.4, 12), (2.7, 24), (2.5, 28), (3.6, 28.2), (3.6, 29), (1.9, 29.1), (1.9, 32.5), (2.5, 32.6), (.2, 35.5), (0, 36.5)], 24)
    figure = place.group("lighthouse", at=spot, size=size)
    place.thing(tower, bands, name="lighthouse", group=figure)
    flame = place.thing(ball(1.5, 12, 8).moved((0, 0, 30.8)), place.material(paints.shine, colour="#fff0c0", strength=60.0), name="its light", group=figure)
    times = place.times(6)
    place.keyed(flame, "scale", [(place.frames * (i + share) / times, value) for i in range(times) for share, value in ((0, .02), (.10, 1.9), (.20, .02), (.30, 1.9), (.42, .02))], 0, "LINEAR")
    place.keyed(flame, "scale", [(place.frames * (i + share) / times, value) for i in range(times) for share, value in ((0, .02), (.10, 1.9), (.20, .02), (.30, 1.9), (.42, .02))], 1, "LINEAR")
    if place.light == "by-night":
        turns_ = place.group("its beams", at=(0, 0, 30.8), group=figure)
        reach = np.linspace(0, 260, 24)
        place.thing(joined(*(tube([(s * far, 0, 0) for far in reach], .9 + reach * .024, 24, ends=False) for s in (-1, 1))), beam, name="its beams", group=turns_, airy=True)
        rounds, shown = place.times(12) * AROUND, (SWIMS[0] + .46 * SWIMS[1]) % 1  # when the whale is seen best, one of them sweeps over the dunes in the picture
        begins = math.radians(place.side + 22) - rounds * shown
        last = place.frames - .05  # it's back at the first angle between two pictures, whole turns later
        place.keyed(turns_, "rotation_euler", [(0, begins), (last, begins + rounds * last / place.frames)], 2, "LINEAR")
    place.hid("lighthouse", figure)


def bands(t):
    high = t.own.z
    return t.surface(t.mix((t.fract(high / 14) > .5) * (high < 27), "#efe6d2", "#b4372a"), .7)


def bottle(place):
    """Somebody wrote from here, once."""
    k = place.hand * .55
    spot = place.room_near(place.beside(-.72, .30 * place.reach), .06 * k, .16 * k)
    spot[2] = place.floor_at(spot)
    line = smooth(np.array([(.010, .016, 0), (.034, .004, 0), (.041, .012, 0), (.042, .05, 0), (.042, .17, 0), (.036, .205, 0), (.019, .235, 0), (.0155, .26, 0), (.0155, .298, 0), (.0175, .30, 0), (.0175, .312, 0), (.0145, .314, 0)]), 60)[:, :2]
    inner = np.column_stack([np.maximum(line[:, 0] - .0028, 0), line[:, 1] + np.linspace(.004, 0, 60)])
    glass = lathe(np.concatenate([[(0, .016)], line, inner[::-1], [(0, .020)]]), 56)
    wound = np.linspace(0, 5 * AROUND, 120)
    round_ = .012 + .0008 * wound / AROUND
    paper = np.stack([np.repeat(round_ * np.cos(wound), 2), np.repeat(round_ * np.sin(wound), 2), np.tile([.035, .19], 120)], -1)
    figure = place.group("bottle", at=spot - [0, 0, .008 * k], turn=(math.radians(70), math.radians(9), math.radians(place.side - 58)), size=k)
    place.thing(glass, place.material(paints.clear_glass, tint=(.93, .95, .93)), name="bottle", group=figure)
    place.thing(Shape(paper, grid(2, 120)).moved((.004, 0, 0)), place.material(paints.cloth, colour="#e8d6a8", share=.3), name="letter", group=figure)
    place.thing(lathe([(0, .284), (.0125, .284), (.0148, .325), (.013, .328), (0, .328)], 20), place.material(paints.plain, colour="#b08455", rough=.9), name="cork", group=figure)
    place.hid("bottle", figure)


def hat(place):
    """The last that was seen of the walker."""
    k = place.hand
    centre, far, first, last = walk(place)
    spot = place.at(*(centre + far * np.array([math.cos(first + last), math.sin(first + last)])) + np.array([.30, .1]) * k)
    spot[2] = place.floor_at(spot)
    shape = lathe([(.215, .012), (.205, .004), (.12, .010), (.094, .016), (.090, .05), (.082, .10), (.055, .118), (0, .121)], 40)
    figure = place.group("hat", at=spot + [0, 0, .01 * k], turn=(.12, .22, 0), size=k)
    place.thing(shape, straw, name="hat", group=figure)
    place.hid("footsteps", figure)


def straw(t):
    p = t.own
    plait = t.sin(t.length(t.vec(p.x, p.y, 0)) * 700) * .5 + t.sin(t.angle(p.y, p.x) * 60) * .5
    ribbon = (p.z > .022) * (p.z < .046)
    return t.surface(t.mix(ribbon, t.mix(plait * .5 + .5, "#c79a52", "#ead08c"), "#a5281f"), .8, height=plait * .0009)


def gulls(place, whole):
    """They follow the whale as they'd follow a boat."""
    a, b = np.meshgrid(np.linspace(-1, 1, 15), np.linspace(-.5, .5, 4))
    bent = np.abs(a)
    wings = np.stack([a * .72, -(bent**1.6) * .16 + b * (.20 - bent * .13), .10 * np.sin(bent * 2.4) + .05 * bent], -1)
    bird = joined(Shape(wings.reshape(-1, 3), grid(15, 4), dict(tip=bent.ravel())), ball((.062, .24, .062), 10, 8).noted(tip=0), Shape([(-.03, -.2, .01), (.03, -.2, .01), (.07, -.36, .01), (-.07, -.36, .01)], np.array([[0, 1, 2, 3]]), dict(tip=np.zeros(4))))
    size, many = vast(place), 7
    dice = place.dice
    kind = floor.kinds(place, [bird], feathers, name="gull")
    middle = np.array([WHALE[0] * .62, WHALE[1] * .72, 31.0]) * size

    def path(t, when):
        turn = (when * t.note("times") + t.note("first")) * AROUND
        return t.vec(*middle) + t.vec(t.cos(turn) * t.note("far"), t.sin(turn) * t.note("far") * .8, t.note("rise") + t.sin(turn * 2 + t.note("first") * 9) * 1.6 * size) + t.note("off", three=True)

    flock = moves.swarm(place, kind, path, many, dice.uniform(1.7, 2.3, many) * size, times=np.round(place.loop / dice.uniform(8, 14, many)).clip(1) * np.where(dice.random(many) < .8, 1, -1), first=dice.random(many), far=dice.uniform(9, 24, many) * size,
                        rise=dice.uniform(-9, 12, many) * size, off=dice.normal(0, 7, (many, 3)) * [1, 1, 0] * size, name="gulls")
    flock.parent = whole
    place.hid("gulls", place.at(middle[0], middle[1], middle[2]))


def feathers(t):
    return t.leaf(t.mix(t.step(t.note("tip"), .80, .90), "#f1efe9", "#2d2d30"), "#ffffff", share=.35, rough=.8)


SWIMS = .56, .68  # when the whale in the wave sets out by night and how long it takes, as shares of the loop


def swimmer(place, wave, whole):
    """By night the wave is lit up from inside, and a dark whale swims along in its wall. It leaves by the far end before it leaps out of the dunes."""
    v, dice, (start, long) = vast(place), place.dice, SWIMS
    long = long * place.loop
    beast = pieces.build(place, "whale", size=2.9 * v, detail=.5, group=whole, seed=3)
    beast.swim(place.times(5.2))
    for side, hand in ("left", 1), ("right", -1):  # with its flippers laid back, as they glide
        beast.turn(f"{side} flipper", hand * .95, 2)
    beast.play()
    share = np.linspace(0, 1, 70)
    along, up = .335 + .335 * share, .262 + .022 * np.sin(share * 7.5)
    spots, _, out = wave.on(along, up)
    spots = smooth(spots[::3], 70) + out * 10.5 * v
    face = wave.on(along, up + .02)[0] - wave.on(along, up - .02)[0]
    first, last = moves.led(place, beast.root, share * long, spots, np.gradient(spots, axis=0), face + out * .3, start)[:2]
    seen = [(0, 0), (.12 * long, 1), (.80 * long, 1), (.97 * long, 0), (long + .1, 0)]
    for ob in beast.parts.values():
        for slot in ob.material_slots:
            slot.link, slot.material = "OBJECT", place.material(in_its_light)
        ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = False
        ob["air"] = True
        place.act(ob, "color", seen, start, part=3, how="LINEAR")
    many = round(700 * max(place.detail, .3))  # sparks that it leaves behind it
    born = dice.uniform(.06, .92, many)
    at = np.stack([np.interp(born, share, spots[:, k]) for k in range(3)], -1) + dice.normal(0, 2.6, (many, 3)) * v
    x, y = np.meshgrid(np.linspace(0, 1, 5), np.linspace(0, 1, 5))
    spark = floor.kinds(place, [Shape(np.stack([x - .5, x * 0, y - .5], -1).reshape(-1, 3), grid(5, 5), dict(across=x.ravel(), high=y.ravel()))], cloud, name="spark")
    moves.thrown(place, spark, at, dice.normal(0, .35, (many, 3)) * v, first + born * long, dice.uniform(2.5, 7, many), pull=.05 * v, size=dice.uniform(.07, .34, many) * v, swells=1.8, name="light that it stirs up", airy=True).parent = whole
    place.best = (first + .46 * (last - first)) % place.loop


def in_its_light(t):
    """Something dark in a lit wall: the light that's behind it doesn't come through, but round its edges more and more of it does."""
    lit = t.node("ShaderNodeObjectInfo")["Alpha"]
    return t.veil(lit * t.step(t.grazing, 1.0, .30) * .86, (.0004, .0045, .020), 1.0)


def beam(t):
    """A lamp that shines out into the night: brightest near by, and with no edge."""
    far = t.note("along")
    return t.veil(t.step(t.grazing, .98, .0) ** 1.6 * (2.718 ** (-far / 26) * .55 + 2.718 ** (-far / 90) * .30) * t.step(far, 0, 4) * t.step(far, 250, 60), (1.0, .60, .24), 1.5)


SEEN = .20, .48, 1.0  # the same blue as it looks on things. If it were as pure as the sand's own, yellow paint would stay black in it


def lit_from(place):
    """Where the sun or the moon stands. It comes more from our side where several stand in a row, or each would be in the next one's shade."""
    round_, up = MOON if place.light == "by-night" else SUN
    return (round_ - 48, up + 12) if len(place.models) > 1 else (round_, up)


def by_day(place, ground):
    v = vast(place)
    air.sun(place, *lit_from(place), 8.5, (1.0, .74, .47), soft=.55)
    air.on_model(place, place.side - 112, 16, 1.7, (1, .60, .30), wide=2.2, spares=ground, name="gold from the wave")
    air.sky(place, heaven, fill=1.35)
    air.air(place, lambda t: t.haze(.00042 / v, (.98, .92, .84), forward=.6), np.array([4200, 4200, 150]) * v, at=np.array([0, 0, -20]) * v, name="dust in the air")
    air.develop(place, -.25, "AgX - High Contrast", bloom=.3)


def by_night(place, ground, wave, whole, top, leap):
    """What shines throws its light on what's round it: the wave on the sand in front of it, the leap on the dunes, and all of it on the model."""
    v = vast(place)
    air.sun(place, *lit_from(place), .16, (.40, .62, 1.0), soft=.6, name="moon")
    air.sky(place, night, fill=2.0)
    for share in (.38, .50, .62):
        i = int(share * len(wave.high))
        out = np.array([*wave.out[i], 0])
        air.lamp(place, "AREA", 11000 * v * v, SHINE, "light of the wave", at=wave.at[i, wave.lip] * [1, 1, .62] + out * 3 * v, to=wave.at[i, wave.lip] * [1, 1, 0] + out * 34 * v, group=whole, shape="RECTANGLE", size=26 * v, size_y=16 * v).visible_camera = False
    air.on_model(place, place.side - 100, 24, 12.0, (.12, .42, 1.0), wide=2.6, spares=ground, name="light of the wave on the model")
    air.on_model(place, place.side + 180 + 10, 44, 2.4, (.42, .66, 1.0), wide=1.2, spares=ground, name="cold edge")
    for one in place.models:  # what's stirred round its feet shines up at each
        for turn in np.arange(5) / 5 * AROUND + .4:
            at = one.middle * [1, 1, 0] + np.array([math.cos(turn), math.sin(turn), 0]) * (one.wide + .12 * one.size) + [0, 0, .05 * one.size]
            lamp = air.lamp(place, "AREA", 2.6 * one.size**2, SEEN, "light of the stirred sand", at=at, to=one.middle, shape="DISK", size=.40 * one.size)
            lamp.visible_camera = False
            air.spared(place, lamp, ground)
    burst = air.lamp(place, "POINT", 0.0, SHINE, "light of the leap", at=top * [1, 1, 0] + [0, 0, 9 * v], shadow_soft_size=8 * v)
    through, highest, hits = leap
    much, first = 1.6e4 * (v * place.unit) ** 2, through - .4
    after = [through + .5, highest, hits - .3, hits + .5, hits + 3.5]
    place.act(burst.data, "energy", [(0, 0)] + [(second - first, share * much) for second, share in zip(after, (1.0, .45, .4, 1.6, 0))], first / place.loop)
    swimmer(place, wave, whole)
    air.air(place, lambda t: t.haze(.00030 / v, (.62, .82, 1.0), forward=.6), np.array([4200, 4200, 150]) * v, at=np.array([0, 0, -20]) * v, name="haze")
    air.develop(place, 1.0, "AgX - Medium High Contrast", bloom=.55, over=1.0)


def build(place):
    dark = place.light == "by-night"
    place.keep_lit(*lit_from(place))
    ground = [floor.ground(place, swell, sand, far=2500 * vast(place), soft=.012, told=lambda points: dict(feet=floor.round_feet(place, points, .5)[0]))]
    whole = place.group("wave", turn=(0, 0, math.radians(place.side)))
    wave = Wave(place)
    ground.append(place.thing(wave.shape(), wave_sand, name="wave", group=whole))
    blown(place, wave, whole)
    top, leap = whale(place)
    for name, make in (("rider", lambda: rider(place, wave, whole)), ("ship", lambda: ship(place, whole)), ("lighthouse", lambda: lighthouse(place)), ("bottle", lambda: bottle(place)), ("footsteps", lambda: hat(place)), ("gulls", lambda: gulls(place, whole))):
        if place.hides(name):
            make()
    if dark:
        by_night(place, ground, wave, whole, top, leap)
    else:
        by_day(place, ground)
