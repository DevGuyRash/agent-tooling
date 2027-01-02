"""Every set-up by name, and what each is made of: a place for the camera, a light and a movement.

This is the one place for all of them. The three parts are independent, so any camera goes with any light and any movement, and a new
one of either kind is one entry here. Plain Python to read, without Blender or numpy, so that a command can list the names in its help.

Angles are in degrees. Those of a camera count round the model from its front toward its own left, and up from the floor. Those of a lamp
count round the model from the camera, toward the camera's right: 90 stands to the right of the picture and 180 straight behind the model.
"""
from __future__ import annotations

import math
from typing import NamedTuple, Union

Warmth = Union[float, str, tuple]  # kelvin, where a candle is 1900, a bulb 3000, daylight 5600 and shade 8000. Or a colour, as "#ff40c0" or as amounts of light


# --- where to look from ------------------------------------------------------------------------------------------------------------------


class View(NamedTuple):
    """A place for the camera. What it leaves open is found for the model in front of it."""

    name: str = ""
    around: "float | None" = None  # None is the angle that shows the model best
    up: "float | None" = None  # None is the height somebody would look at a thing of that size from
    height: "float | None" = None  # metres above the floor to hold the camera at, instead of an angle
    rise: "float | None" = None  # the same as a share of the model's own height, for a ring and a train alike
    least: float = 0.0  # never nearer than this many metres, as a player who doesn't press his nose against things
    far: "float | None" = None  # metres to the middle of it, instead of as near as shows all of it, so that two can be compared
    lens: "float | None" = None  # millimetres on a film 36 mm across. Short ones make a thing tower, long ones flatten it. None suits its size
    lean: "float | None" = None  # degrees to tilt the camera to its left. None is upright, and across the picture for what can't stand by itself
    on: str = "all"  # what fills the picture: all, face, feet, or detail 1, detail 2 and so on
    room: float = 0.08  # how much of the picture stays free on every side
    open: float = 0.0  # how much of what isn't in focus melts away, from 0, all sharp, to 1


# The sides of a thing, as degrees round from its front and up from the floor. A little above it, so that what stands there also casts its shade there.
SIDES = {
    "front": (0, 4), "front left": (45, 4), "left": (90, 4), "back left": (135, 4), "back": (180, 4), "back right": (225, 4), "right": (270, 4), "front right": (315, 4),
    "above": (0, 90), "below": (0, -90), "looking up": (35, -18), "looking down": (35, 48),
}

CAMERAS = {
    "best": (View("best side"),),
    "front": (View("front", 0),),
    "face": (View("face", lens=85, on="face", room=0.06, open=0.8),),
    "low": (View("from the floor", rise=0.05, lens=26, room=0.07),),
    "above": (View("from above", up=48, lens=35),),
    "level": (View("from its own height", up=6),),
    "side": (View("from its side", 90, 0, lens=200, room=0.1),),
    "distances": tuple(View(name, room=0.5 - 0.42 / part) for name, part in (("near", 1), ("half as large", 2), ("a quarter", 4), ("an eighth", 8), ("a sixteenth", 16))),
    "player": (View("as a player sees it", height=1.62, least=1.6, lens=28, room=0.16),),
    "feet": (View("where it stands", up=4, lens=70, on="feet", room=0.04, open=0.35),),
    "sides": tuple(View(name, *SIDES[name], lens=200) for name in ("front", "front left", "left", "back left", "back", "right", "above", "below")),
    "details": tuple(View(f"detail {i}", lens=85, on=f"detail {i}", room=0.0, open=0.6) for i in range(1, 7)),
}


# --- what's behind it --------------------------------------------------------------------------------------------------------------------


class Ground(NamedTuple):
    """What a model stands on and in front of in an empty studio: a floor that runs into its backdrop without an edge."""

    top: str  # the colour high up
    foot: str  # and at the floor
    pool: str = ""  # light on the backdrop behind the model, which follows the camera
    share: float = 0.7  # how strong that light is
    rough: "float | None" = 0.42  # the floor's finish, from a mirror at 0 to chalk at 1. None is no floor at all, only the backdrop
    rise: "tuple[float, float]" = (-0.3, 0.6)  # between which heights the foot turns into the top, as the sine of the angle up
    words: str = ""
    suits: "tuple[str, ...]" = ()  # what it's known to flatter, as choosing.traits() tells it


GROUNDS = {
    "ink": Ground("#05070c", "#080b10", "#2d3640", 0.85, 0.24, (-0.3, 0.6), "nearly black, for glass and bright metal", ("steel", "glass")),
    "midnight": Ground("#080c27", "#161330", "#344986", 0.85, 0.28, (-0.3, 0.6), "deep blue, for warm light and gold", ("warm glow", "gold")),
    "abyss": Ground("#00131c", "#001e22", "#00626a", 0.85, 0.28, (-0.3, 0.6), "deep teal, for warm light and wood", ("warm glow", "wood")),
    "forest": Ground("#00170e", "#0c2611", "#2b633d", 0.85, 0.4, (-0.3, 0.6), "deep green, for gold, leather and red", ("gold", "wood")),
    "wine": Ground("#26040a", "#410911", "#902634", 0.85, 0.3, (-0.3, 0.6), "deep red velvet, for gold and marble", ("gold", "pale")),
    "plum": Ground("#1d0828", "#3c1130", "#80357f", 0.85, 0.3, (-0.3, 0.6), "deep purple, for gold and cold light", ("gold", "cold glow")),
    "ember": Ground("#1a0705", "#3a0f00", "#ac5107", 0.85, 0.4, (-0.3, 0.6), "glowing coals, for steel and cold light", ("steel", "cold glow")),
    "aurora": Ground("#0e072c", "#002634", "#00a070", 0.85, 0.22, (-0.3, 0.6), "green light in a polar night, for snow and spirits", ("cold glow", "pale")),
    "lagoon": Ground("#005c76", "#008681", "#49c7c0", 0.8, 0.65, (-0.3, 0.6), "bright shallow water, for red and for wood", ("wood",)),
    "cobalt": Ground("#173485", "#005a9f", "#3b90e0", 0.8, 0.65, (-0.3, 0.6), "strong blue, for yellow, orange and anything drawn", ("drawn", "yellow")),
    "jade": Ground("#0b5441", "#397852", "#6bb888", 0.8, 0.65, (-0.3, 0.6), "soft green, for red and for creatures", ("living", "red")),
    "violet": Ground("#423182", "#7f4995", "#ad80dd", 0.8, 0.65, (-0.3, 0.6), "strong purple, for green, yellow and anything drawn", ("drawn", "yellow")),
    "coral": Ground("#b84c55", "#da7555", "#feae8b", 0.8, 0.65, (-0.3, 0.6), "warm pink, for blue, green and pale things", ("drawn", "pale")),
    "rust": Ground("#6b2d19", "#8d481a", "#d78a46", 0.8, 0.65, (-0.3, 0.6), "oxidised iron, for steel and blue", ("steel",)),
    "marigold": Ground("#ce7c22", "#e2aa2f", "#fadc7d", 0.8, 0.65, (-0.3, 0.6), "sunny yellow, for dark things and for fun", ("drawn", "dark")),
    "dusk": Ground("#342b63", "#c06143", "#f7ab64", 0.75, 0.85, (-0.16, 0.34), "purple into orange, for ships, towers and anything with a strong outline", ("huge", "dark", "wood")),
    "sunrise": Ground("#848fc1", "#efac8d", "#ffe4af", 0.75, 0.85, (-0.16, 0.34), "lilac into peach, for large and colourful things", ("huge", "colourful")),
    "storm": Ground("#323e4c", "#63717a", "#b1c1c5", 0.75, 0.8, (-0.16, 0.34), "a heavy grey sky, for steel, stone and pale things", ("huge", "pale", "steel")),
    "noon": Ground("#509acc", "#bdd6e0", "#e2f2f6", 0.75, 0.9, (-0.16, 0.34), "a clear sky, for large things by day", ("huge",)),
    "haze": Ground("#ae927d", "#d4b997", "#f7e6c3", 0.75, 0.9, (-0.16, 0.34), "warm dust in the air, for dark and rough things", ("huge", "dark", "living")),
    "bone": Ground("#c5bcae", "#dbd3c6", "#f5f1e9", 0.8, 0.6, (-0.3, 0.6), "warm white, for dark things and fine detail", ("dark", "living")),
    "fog": Ground("#a6b0b6", "#c0c9cd", "#e5edee", 0.8, 0.6, (-0.3, 0.6), "cool white, for dark machines and thin lines", ("dark", "steel")),
    "mint": Ground("#9ec9b7", "#b8dfca", "#daf7e6", 0.8, 0.6, (-0.3, 0.6), "pale green, for creatures and sweets", ("living", "colourful")),
    "rose": Ground("#deabb3", "#f2c4c3", "#ffe3de", 0.8, 0.6, (-0.3, 0.6), "pale pink, for green and dark things", ("colourful",)),
    "lilac": Ground("#b3a4d8", "#d2b9e3", "#eeddfc", 0.8, 0.6, (-0.3, 0.6), "pale purple, for yellow and green", ("colourful", "yellow")),
    "butter": Ground("#e6cf98", "#f3e1a8", "#fef6d0", 0.8, 0.6, (-0.3, 0.6), "pale yellow, for toys and drawings", ("drawn", "colourful")),
}


# --- light -------------------------------------------------------------------------------------------------------------------------------


class Lamp(NamedTuple):
    """One lamp, placed by where it stands and how large it looks from the model, so that it does the same for a ring and for a train."""

    side: float
    up: float
    power: float  # how bright it makes white paper that faces it. 1 is as bright as the screen goes
    soft: float  # how large it looks from the model, in degrees. The sun is half a degree across, a window across the room 40
    warm: Warmth = 5600
    tall: float = 1.0  # how many times as tall as it's wide
    floor: bool = False  # whether it also lights the floor and what's around. The others light the model alone and leave no patch of light
    away: float = 4.2  # how far it stands, in halves of the model's size. A near one falls off across the model
    beat: str = ""  # how it changes through a film, by a name from BEATS
    pool: float = 0.0  # how far round the model its light reaches, in halves of the model's size, for a spotlight. 0 is everywhere
    name: str = ""  # what somebody would call it who sees where it stands

    @property
    def stands(self):
        """Where it is for whoever looks through the camera: how far to the right of the model's middle, how far beyond it and how far above it, and how
        wide and how high it is itself. All in halves of the model's size."""
        a, e, wide = math.radians(self.side), math.radians(self.up), 2 * self.away * math.tan(math.radians(self.soft / 2))
        return math.sin(a) * math.cos(e) * self.away, -math.cos(a) * math.cos(e) * self.away, math.sin(e) * self.away, wide, wide * self.tall


class Card(NamedTuple):
    """A bright panel for metal, glass and wet eyes to mirror. On anything else it does little."""

    side: float
    up: float
    wide: float  # degrees
    high: float
    power: float
    warm: Warmth = 5600


class Prop(NamedTuple):
    """Something to see on the stage besides the model, in an empty studio. It's placed as a lamp is, and all its lengths are in halves of the
    model's size, so that it fits a ring and a train."""

    kind: str  # disc, ring, tubes, motes, embers, bokeh, beam, blind, balls or grid, which props.py makes
    side: float = 180
    up: float = 0
    away: float = 2.4
    size: float = 1.0  # how far a disc or a ring reaches from its middle, how high tubes are, how far out dust and sparks fly, how wide a beam is at the model, or how far apart slats are
    power: float = 1.0  # how bright it is itself. 1 is as bright as the screen goes, and more burns out in its middle
    warm: Warmth = 5600
    other: "Warmth | None" = None  # its colour at the other end, or that of every other one
    falls: bool = False  # whether it goes from one colour to the other downward, instead of from the left to the right
    count: int = 1
    flip: int = 1  # -1 where the light it goes with has been mirrored to suit a model


class Light(NamedTuple):
    words: str
    lamps: "tuple[Lamp, ...]"
    sky: "tuple[Warmth, Warmth, float]" = (7000, 6000, 0.16)  # the light that comes from everywhere: its colour from above, from below, and how strong
    ground: "Ground | None" = None  # None is chosen for the model
    night: bool = False  # whether only a dark one will do
    rough: "float | None" = None  # the finish its floor has on any ground, where that matters to it
    wall: float = 0.0  # how far behind the model the floor turns up into a wall that takes its shade, in halves of its size. 0 is no wall
    stand: float = 0.0  # how high a round stand there is under the model, in halves of its size
    cards: "tuple[Card, ...]" = ()
    props: "tuple[Prop, ...]" = ()
    level: float = 1.0  # how bright the model should come out beside a normal picture of it
    coat: str = ""  # what the model is dressed in while it's on: clay, mirror or black. Usually nothing
    own: bool = False  # whether the lamps inside the model are on
    stripes: int = 0  # how many bright stripes the room has instead, all the way round
    most: float = 8.0  # how many times stronger than written it may get for a dark model. 0 keeps it exactly as written
    burns: float = 1.15  # how bright the brightest parts of a model may come out, where 1 is white. Edges drawn with light may burn
    dome: tuple = ()  # instead of the sky, amounts of red, green and blue light for some heights, as ((the sine of the angle up, (red, green, blue)), ...)


AROUND = Lamp(-35, 45, 0.55, 70, 5600, floor=True), Lamp(40, 30, 0.40, 70, 5600), Lamp(180, 50, 0.45, 70, 5600)  # so that no side is darker than another

LIGHTS = {
    # To show it at its best.
    "house": Light(
        "a large warm window high on the left, a cool wall on the right and two lamps behind that draw its edges, always as strong, for pictures cut out for a page",
        (
            Lamp(-48.36646, 38.75656, 0.633719, 24.36264, (1.0, 0.965, 0.92), 1.3, True, 4.632494, name="a large warm window, high on the left"),
            Lamp(73.61046, 21.55565, 0.242597, 14.95083, (0.90, 0.95, 1.0), 3.4, True, 3.810512, name="a tall cool wall, on the right"),
            Lamp(149.03624, 35.54874, 0.866976, 21.07837, (1.0, 1.0, 1.0), 1.5, True, 4.3, name="a bright lamp behind it, high on the right"),
            Lamp(-143.74616, 19.26157, 0.355642, 11.59156, (1.0, 1.0, 1.0), 3.75, True, 3.940812, name="a narrow lamp behind it, on the left"),
        ),
        dome=((0.0, (0.225, 0.2175, 0.21)), (0.32, (0.255, 0.2625, 0.2775)), (1.0, (0.5625, 0.585, 0.615))),
        most=0,
    ),
    "studio": Light(
        "one large lamp from the side, a weak one across from it and two behind that draw its edges, balanced for the model",
        (Lamp(-48, 40, 1.5, 34, 5000, floor=True), Lamp(58, 14, 0.24, 60, 7200), Lamp(150, 34, 2.8, 14, 6800, 2.2), Lamp(-142, 20, 1.2, 12, 4600, 2.6)),
        cards=(Card(-62, 32, 34, 60, 2.2, 5200), Card(78, 20, 12, 90, 1.5, 7000), Card(180, 62, 120, 20, 0.8, 6500)),
    ),
    "soft": Light(
        "bright and even on white, with hardly a shadow, as in a shop's catalogue",
        (Lamp(-15, 72, 0.75, 75, 5600, floor=True), Lamp(-60, 28, 0.55, 55, 5400), Lamp(65, 24, 0.35, 55, 6000), Lamp(180, 40, 0.8, 40, 5800)),
        (5800, 5500, 0.5),
        Ground("#eeeeec", "#dedddb", "#ffffff", 0.55, 0.5),
        cards=(Card(-60, 40, 60, 60, 1.6), Card(70, 30, 30, 80, 1.2)),
        level=1.45,
    ),
    "edge": Light(
        "dark, with two bright lines of light round it from behind, so that its outline does the talking",
        (Lamp(-132, 24, 5.5, 16, 6200, 3), Lamp(132, 24, 5.5, 16, 7000, 3), Lamp(180, 74, 1.6, 34, 6000), Lamp(-30, 12, 0.10, 60, 7500)),
        (7500, 6500, 0.018),
        Ground("#040507", "#06070a", "#141a26", 0.75, 0.2),
        cards=(Card(-125, 20, 14, 120, 5, 6200), Card(125, 20, 14, 120, 5, 7000)),
        level=0.45,
    ),
    "window": Light(
        "one large window at its side and nothing else, as painters like it",
        (Lamp(-74, 26, 1.7, 72, 6200, 1.2, floor=True),),
        (6500, 4300, 0.075),
        Ground("#2f2a26", "#231f1b", "#6b6156", 0.7, 0.55),
        cards=(Card(-74, 26, 50, 70, 1.8, 6200),),
        level=0.85,
    ),
    "strips": Light(
        "long bright panels in a dark room, for whatever mirrors them: metal, glass, lacquer and blades",
        (Lamp(-70, 38, 1.0, 40, 5400, 1.6), Lamp(82, 26, 0.7, 26, 6800, 3), Lamp(180, 62, 1.6, 40, 6000), Lamp(148, 26, 2.2, 12, 6800, 3)),
        (7000, 6000, 0.04),
        cards=(Card(-68, 25, 26, 130, 3.4, 5400), Card(-28, 40, 5, 110, 1.6, 5600), Card(70, 15, 9, 140, 3.0, 6800), Card(0, 86, 80, 24, 1.4, 6000)),
        night=True,
        rough=0.14,
        level=0.9,
    ),
    "glow": Light(
        "low enough that whatever shines by itself is the brightest thing there, and still showing what the rest is made of",
        (Lamp(148, 38, 1.6, 18, 7800, 2), Lamp(-146, 24, 1.1, 14, 6800, 2.4), Lamp(-45, 48, 0.55, 40, 6200, floor=True), Lamp(60, 14, 0.16, 60, 7600)),
        (7500, 6500, 0.06),
        night=True,
        level=0.85,
        own=True,
        most=4,
    ),
    "jewel": Light(
        "on black glass among long bright panels, for whatever mirrors them",
        (Lamp(-70, 38, 1.0, 40, 5400, 1.6), Lamp(82, 26, 0.7, 26, 6800, 3), Lamp(180, 62, 1.6, 40, 6000), Lamp(148, 26, 2.2, 12, 6800, 3)),
        (7000, 6000, 0.04),
        Ground("#040507", "#06070a", "#1d2530", 0.8, 0.03),
        cards=(Card(-68, 25, 26, 130, 3.4, 5400), Card(-28, 40, 5, 110, 1.6, 5600), Card(70, 15, 9, 140, 3.0, 6800), Card(0, 86, 80, 24, 1.4, 6000)),
        level=0.9,
    ),
    # Outdoors, and by night.
    "sun": Light(
        "a high sun in a blue sky, which is how most games light a day",
        (Lamp(-42, 50, 2.6, 0.6, 5300, floor=True),),
        (10500, 5200, 0.42),
        Ground("#4d8ac8", "#c9d3d6", "#e6eef1", 0.35, 0.95, (-0.12, 0.30)),
        level=1.1,
    ),
    "golden": Light(
        "the last sun of the day from low behind it, with long shadows toward you",
        (Lamp(-146, 11, 5.0, 1.4, 2850, floor=True), Lamp(38, 24, 0.42, 70, 8800), Lamp(-40, 16, 0.28, 60, 3600)),
        ("#8a86c8", "#ff9e66", 0.17),
        Ground("#4a4272", "#b26a50", "#f7b487", 0.55, 0.95, (-0.14, 0.24)),
        level=0.85,
    ),
    "overcast": Light(
        "a grey day, with light from the whole sky and none from anywhere in particular",
        (Lamp(-10, 84, 0.45, 100, 6600, floor=True),),
        (7000, 6200, 0.62),
        Ground("#b9c0c6", "#8d9296", "", 0, 0.95, (-0.2, 0.3)),
        level=1.05,
    ),
    "moon": Light(
        "a cold moon from behind and hardly anything from the front",
        (Lamp(142, 40, 2.6, 2.0, "#b4ccff", floor=True), Lamp(-58, 14, 0.30, 44, "#7f97d6"), Lamp(-150, 24, 1.0, 12, "#9db8ff", 2.4)),
        ("#5a74b8", "#232c44", 0.075),
        Ground("#101a30", "#0c1220", "#2c3c5e", 0.8, 0.95),
        level=0.45,
    ),
    "neon": Light(
        "a ring of neon behind it, pink into cyan, on a wet black floor",
        (Lamp(-112, 20, 3.4, 30, "#ff2f9c", 2.4, floor=True), Lamp(108, 24, 3.0, 30, "#16c8ff", 2.4, floor=True), Lamp(-18, 30, 0.55, 60, "#cdbcff")),
        ("#4a2a8c", "#160a28", 0.05),
        Ground("#0a0712", "#07050d", "#2b1748", 0.85, 0.1),
        cards=(Card(-100, 20, 16, 120, 4, "#ff2f9c"), Card(100, 20, 16, 120, 4, "#16c8ff")),
        props=(Prop("ring", away=0.9, size=0.84, power=5, warm="#ff2f9c", other="#16c8ff"),),
        level=0.7,
    ),
    "halo": Light(
        "a great sun right behind it that burns round its edges",
        (Lamp(-155, 28, 5.0, 16, "#ffb04a", 2.4), Lamp(155, 28, 5.0, 16, "#ffb04a", 2.4), Lamp(180, 14, 0.4, 10, "#ff9a50", floor=True), Lamp(-38, 26, 0.85, 60, 4600)),
        ("#5a3a7a", "#ff8a50", 0.12),
        Ground("#241030", "#7a2a22", "#c2502c", 0.6, 0.30, (-0.1, 0.4)),
        props=(Prop("disc", up=11, away=2.6, size=1.4, power=1.15, warm="#ffe08a", other="#ff5430", falls=True),),
        level=0.7,
    ),
    "spotlight": Light(
        "one beam from above in the dark, with dust hanging in it",
        (Lamp(-24, 62, 3.0, 4, 4700, floor=True, away=3.6, pool=1.2), Lamp(150, 30, 1.6, 12, 7200, 2.4)),
        (7000, 5000, 0.015),
        Ground("#050506", "#0a0a0c", "#55514b", 0.12, 0.45),
        cards=(Card(-24, 62, 26, 26, 5, 4700), Card(110, 18, 10, 90, 1.2, 7000)),
        props=(Prop("beam", -24, 62, 3.6, 1.2, 0.13, 4700), Prop("motes", size=1.2, warm=4700, count=600)),
        level=0.85,
    ),
    "blinds": Light(
        "the sun through a blind, in stripes across it and the wall behind it",
        (Lamp(-52, 24, 3.2, 1.2, 4700, floor=True), Lamp(140, 30, 1.2, 20, 7000, 2)),
        (7000, 5500, 0.07),
        Ground("#141312", "#1e1b18", "#7a6f62", 0.5, 0.6),
        wall=1.7,
        props=(Prop("blind", -52, 24, 2.6, 0.26, count=26), Prop("motes", size=1.4, power=0.8, warm=4700, count=420)),
        level=0.7,
    ),
    "forge": Light(
        "over glowing coals that light one side of it, with sparks rising all round and cool daylight on the other, so that steel still looks like steel",
        (Lamp(124, 2, 4.2, 30, 1850, 1.6), Lamp(-138, 12, 1.8, 20, "#cfdcff", 2.2), Lamp(82, -26, 0.7, 40, 1900), Lamp(-36, 36, 1.2, 60, "#e6edff"), Lamp(180, 30, 0.2, 60, 1800, floor=True)),
        ("#59688f", "#ff4a14", 0.07),
        Ground("#050304", "#120503", "#4a1407", 0.75, 0.25, (-0.1, 0.35)),
        cards=(Card(-12, 14, 130, 90, 0.85, "#e6edff"), Card(112, -8, 50, 70, 2.0, 1900)),  # what a flat blade mirrors lies about where the camera is
        props=(Prop("embers", size=1.8, power=9, count=1200),),
        level=0.85,
    ),
    "corridor": Light(
        "two rows of white light tubes that lead away behind it, on a polished black floor",
        (Lamp(-92, 16, 2.4, 26, 6200, 3), Lamp(92, 16, 2.4, 26, 6800, 3), Lamp(180, 40, 1.4, 30, 7000), Lamp(-20, 40, 0.45, 60, 6000, floor=True)),
        (8000, 7000, 0.05),
        Ground("#06080b", "#07090c", "#18202a", 0.8, 0.08),
        cards=(Card(-90, 16, 8, 120, 5, 6400), Card(90, 16, 8, 120, 5, 6400), Card(-125, 16, 5, 100, 5, 6400), Card(125, 16, 5, 100, 5, 6400)),
        props=(Prop("tubes", away=1.25, size=1.9, power=4, warm=6800, count=10),),
        level=0.75,
    ),
    "city": Light(
        "at night before the lamps of a town, which melt into discs of light",
        (Lamp(-130, 26, 3.2, 20, 2600, 2), Lamp(128, 22, 3.2, 20, "#5fa8ff", 2), Lamp(-30, 30, 0.8, 50, 4400, floor=True)),
        ("#40508c", "#3a2a24", 0.06),
        Ground("#060813", "#080910", "#172038", 0.8, 0.16),
        props=(Prop("bokeh", away=4.5, size=0.17, power=0.9, warm="#ffb050", other="#4fa4ff", count=170),),
        level=0.75,
    ),
    "museum": Light(
        "on a stand in a dark room, in the light of one small lamp",
        (Lamp(-38, 52, 2.2, 9, 4300, floor=True, pool=1.5), Lamp(60, 20, 0.18, 60, 7500), Lamp(150, 36, 2.0, 14, 5000, 2)),
        (6500, 4500, 0.05),
        night=True,
        stand=1.1,
        level=0.85,
    ),
    "fire": Light(
        "a fire on the ground before it and the night behind it",
        (Lamp(-32, 2, 1.5, 26, 1950, floor=True, away=1.7, beat="flicker"), Lamp(30, 1, 0.7, 20, 2200, floor=True, away=1.9, beat="flicker"), Lamp(152, 42, 1.6, 10, "#9db8ff", 2)),
        (9500, 2400, 0.02),
        Ground("#050608", "#070504", "#1c100a", 0.8, 1.0),
        level=0.6,
    ),
    # To see what's wrong with it.
    "even": Light(
        "the same light from every side before the same plain grey, so that only the model's own shape and colours differ",
        AROUND,
        (5800, 5600, 0.42),
        Ground("#74797f", "#8b9096", "#a2a7ac", 0.7, 0.9),
        most=0,
    ),
    "open": Light(
        "the same light from every side and from below, as strong as the model needs, before a cool grey, so that nothing on it stays dark",
        (*AROUND, Lamp(-20, -50, 0.35, 80, 5600)),
        (5800, 5600, 0.42),
        Ground("#7f8c96", "#98a5ae", "#b3bec5", 0.7, 0.9),
        level=1.3,
        most=3.5,
        burns=0.95,
    ),
    "lamp": Light(
        "one lamp of plain white in soft daylight, beside a ball of the grey that photographers measure light by and a mirrored one",
        (Lamp(-45, 38, 1.5, 14, 5600, floor=True),),
        (6000, 6000, 0.28),
        Ground("#565a5f", "#4b4f54", "#7b8086", 0.7, 0.9),
        props=(Prop("balls"),),
        cards=(Card(60, 30, 40, 70, 0.9),),
        most=0,
    ),
    "marks": Light(
        "the same light from every side, before a wall with lines at even distances",
        AROUND,
        (5800, 5600, 0.42),
        Ground("#2c3a46", "#2c3a46", "#3d4f5e", 0.6, 0.9),
        props=(Prop("grid", away=0.15, power=0.42, warm="#a9d4ea"),),
        most=0,
    ),
    "clay": Light(
        "one lamp from the side on a copy of it in plain clay, so that nothing but its shape is left",
        (
            Lamp(-52, 42, 1.5, 24, 5200, floor=True, name="a warm lamp, high on the left"),
            Lamp(62, 16, 0.18, 60, 7600, name="a weak wide one, on the right"),
            Lamp(150, 34, 1.4, 16, 6800, 2.2, name="a cool lamp behind it, on the right"),
        ),
        (7600, 6200, 0.14),
        Ground("#1f3040", "#2a4150", "#5b7d8c", 0.8, 0.8),
        coat="clay",
        level=1.1,
    ),
    "dark": Light(
        "next to no light, so that whatever shines by itself is all there is to see",
        (Lamp(150, 36, 0.5, 18, 7800, 2), Lamp(-146, 24, 0.35, 14, 7200, 2.4)),
        (8000, 7000, 0.012),
        Ground("#030406", "#05060a", "#0d1119", 0.8, 0.12),
        own=True,
        most=0,
    ),
    "raking": Light(
        "one small lamp right beside it, so that it grazes the surface and every bump, dent and seam throws a shadow",
        (Lamp(-87, 7, 2.4, 2.5, 5400, floor=True, name="a small hard lamp, low beside it on the left"),),
        (6000, 6000, 0.05),
        Ground("#1d1f23", "#17181b", "#3a3e45", 0.7, 1.0),
        level=0.75,
    ),
    "through": Light(
        "a bright wall right behind it, which shows through every gap and every thin place",
        (Lamp(180, 10, 4.5, 70, 5600), Lamp(-40, 30, 0.12, 60, 6000)),
        (6000, 6000, 0.05),
        Ground("#dfe2e5", "#e6e8ea", "#ffffff", 1.0, None),
        level=0.4,
    ),
    "outline": Light(
        "black against white, which is all that's left of it from far away",
        (),
        (5600, 5600, 1.0),
        Ground("#f1f1f0", "#f1f1f0", "", 0, None),
        coat="black",
        most=0,
    ),
    "stripes": Light(
        "stripes of light mirrored in a polished copy of it. Where the surface is even they run smoothly, and where it isn't they jump",
        (),
        (5600, 5600, 1.2),
        Ground("#3c4048", "#2c2f35", "#565b65", 0.7, None),
        stripes=9,
        coat="mirror",
        most=0,
    ),
}


# --- movement ----------------------------------------------------------------------------------------------------------------------------


class Move(NamedTuple):
    words: str
    seconds: float  # how long once through takes where nobody asks for a length
    each: bool = False  # whether that's for every view or light it goes through, instead of all of them together
    guided: str = ""  # whether it finds its own way through the model, and which way: inspection or cinematic. How long that takes depends on what it finds
    swing: float = 0.0  # how many degrees to either side the model turns or is gone round, and has to stay in the picture for


MOVES = {
    "still": Move("nothing moves but the model itself", 6),
    "turn": Move("the model turns all the way round while the camera and the light stay", 12, swing=180),
    "orbit": Move("the camera goes all the way round while the model and the light stay, so it's seen lit from every side", 16, swing=180),
    "sway": Move("the camera swings a little to either side and back, which shows at once what's solid and what's flat", 7, swing=24),
    "drift": Move("the camera hardly moves, only enough that the picture is alive", 14, swing=13),
    "show": Move("all the way round once, then up to its face, or to what tells most about it, and back", 18, swing=180),
    "push": Move("from the whole of it to its face, or to what tells most about it, and back", 14, swing=4),
    "rise": Move("from the floor up along it to look down on it, and back", 16, swing=26),
    "tour": Move("to every view in turn, with a stop at each", 4.5, each=True),
    "walk": Move("round it on foot, close by, at the height of somebody's eyes", 24),
    "sweep": Move("the light goes round it while the camera and the model stay", 10),
    "reveal": Move("out of the dark, one lamp after another, and back into it", 12, swing=13),
    "change": Move("from one light to the next, with time to look at it in each", 4.5, each=True, swing=13),
    "inspect": Move("always the same way: round it from afar and from near by, up to whatever is worth a look on this very model, then through its own movements", 30, guided="inspection"),
    "cinematic": Move("slowly round it through one lens after another, and suddenly right up to something", 38, guided="cinematic"),
}


# --- films that find their own way -------------------------------------------------------------------------------------------------------

PARTS = "circles", "places", "moves"
WHOLE, MOVING = "all of it", "how it moves"  # what the reason for a view begins with that shows the whole model, or one of its movements


class Told(NamedTuple):
    """What can be said about such a film. Whatever isn't said is found."""

    visit: tuple = ()  # where to go besides, or instead with most=0: names of its parts, whoever gave them, or spots as (x, y, z) or (x, y, z, how far round)
    skip: tuple = ()  # what to leave out: kinds of places, or words that are in their names
    only: "str | tuple | None" = None  # a part by its name or a spot as (x, y, z, how far round), and nothing but that
    most: "int | None" = None  # how many places to go near, besides those of the movements. 12 to judge it and 6 to enjoy it
    close: float = 1.0  # how many times nearer than usual
    each: float = 1.1  # seconds at each place
    every: bool = False  # whether to keep the views that show nothing the others don't
    circles: "tuple[float, float]" = (6.0, 10.0)  # seconds for going round from afar and from near by. 0 leaves that out
    clips: "tuple | None" = None  # which of its movements, by their names. None is all of them
    pose: "tuple | None" = None  # how it stands while nothing moves, as (a movement, how far through it from 0 to 1). None is as its calmest one begins
    order: tuple = PARTS

    def checked(self):
        """The same, with one name or one spot taken for a list of one, or an error that says what's possible."""
        listed = lambda value: () if value is None else (value,) if isinstance(value, str) or len(value) and isinstance(value[0], (int, float)) else tuple(value)
        told = self._replace(visit=listed(self.visit), skip=listed(self.skip), order=listed(self.order), clips=None if self.clips is None else listed(self.clips))
        if wrong := [part for part in told.order if part not in PARTS]:
            raise ValueError(f"order: no part called {wrong[0]!r}. There are: {', '.join(PARTS)}")
        if len(told.circles) != 2:
            raise ValueError("circles: two lengths in seconds, one for going round from afar and one for from near by")
        if not told.close > 0 or not told.each > 0:
            raise ValueError("close and each have to be more than 0")
        for spot in told.visit + (() if told.only is None else (told.only,)):
            if not isinstance(spot, str) and len(spot) not in (3, 4):
                raise ValueError("a spot is (x, y, z) in metres, or (x, y, z, how many metres round it)")
        return told


# --- set-ups -----------------------------------------------------------------------------------------------------------------------------


class Setup(NamedTuple):
    """A camera, a light and a movement that belong together, by their names above."""

    words: str  # what it shows, or what it finds
    camera: str = "best"
    light: "str | tuple[str, ...]" = "studio"  # several are gone through one after the other, and none is the one that suits the model
    move: str = "drift"
    stages: "tuple[str, ...]" = ()  # the stages of making a model in which it finds what's wrong, by the names that facts has for them. None is for showing it


SETUPS = {
    # To show it.
    "hero": Setup("its best side in light and on a ground chosen for it, then all round and up to its face", move="show"),
    "portrait": Setup("its face up close, or whatever tells most about it, by the light of a window as painters like it", "face", "window", "sway"),
    "giant": Setup("from the floor, looking up at it under a clear sky, so that it towers", "low", "sun", "rise"),
    "catalogue": Setup("bright on white and turning, as in a shop", "best", "soft", "turn"),
    "jewel": Setup("turning on black glass among long bright panels, for metal, glass and blades", "best", "jewel", "turn"),
    "museum": Setup("on a stand in a dark room, as something precious", "best", "museum", "orbit"),
    "edges": Setup("out of the dark, with no more than two bright edges", "best", "edge", "reveal"),
    "spotlight": Setup("in one beam of light, as on a dark stage", "best", "spotlight", "turn"),
    "noir": Setup("in stripes of sun through a blind, as in an old detective film", "best", "blinds", "drift"),
    "halo": Setup("before a great sun, as on a poster", "low", "halo"),
    "neon": Setup("before a ring of neon, on a wet black floor", "best", "neon", "sway"),
    "corridor": Setup("between two rows of light tubes, for cars, robots and anything sleek", "low", "corridor", "push"),
    "city": Setup("at night, with the lamps of a town melting away behind it", "level", "city"),
    "forge": Setup("over glowing coals with sparks rising round it, for weapons, armour and machines", "best", "forge", "sway"),
    "campfire": Setup("by a fire on the ground that flickers", "best", "fire"),
    "sunset": Setup("in the last sun of the day, with long shadows", "best", "golden"),
    "moonlit": Setup("by a cold moon from behind", "best", "moon"),
    "cinematic": Setup("as the camera of a great game does it by itself: slow sweeps round it, one lens after another, and suddenly right up to something", light="", move="cinematic"),
    # To find what's wrong with it.
    "inspection": Setup(
        "always the same way round it, up to whatever is worth a look on this very model, through its movements, and why. Finds nearly everything", "sides", "open", "inspect",
        stages=("testing", "likeness", "modelling", "texturing", "skinning", "animation"),
    ),
    "sides": Setup("every side at one scale in the same light. Finds what was only built from the front", "sides", "open", "turn", stages=("blocking", "modelling")),
    "solid": Setup("in plain clay, swinging a little to and fro. Finds what's flat and only looks deep because it's painted that way", "best", "clay", "sway", stages=("blocking", "sculpting")),
    "outline": Setup("black on white, turning. Finds shapes that can't be told apart from far away", "best", "outline", "turn", stages=("blocking", "lods")),
    "through": Setup("against a bright wall, turning. Finds gaps, holes and walls that are too thin", "best", "through", "turn", stages=("modelling", "opacity")),
    "raking": Setup("light that grazes it from the side and goes round. Finds lumps, dents, seams and relief that's too flat", "best", "raking", "sweep", stages=("sculpting", "normal", "height", "baking")),
    "stripes": Setup("stripes mirrored in a polished copy of it. Finds where a smooth surface isn't", "best", "stripes", "sway", stages=("retopology", "modelling")),
    "details": Setup("its most telling parts up close, one after another. Finds what falls apart when somebody comes near", "details", "studio", "tour", stages=("texturing", "uv", "material")),
    "footing": Setup("low down where it meets the ground, in hard sun. Finds feet that float, sink or slide", "feet", "sun", "sway", stages=("rigging", "animation", "placing")),
    "weathers": Setup("the same view at noon, on a grey day, at sunset, under the moon and in neon. Finds colours that only work in one light", "best", ("sun", "overcast", "golden", "moon", "neon"), "change", stages=("colour", "material", "lighting")),
    "glow": Setup("in the dark, lit by nothing but its own lamps and whatever shines on it. Finds glow that doesn't", "best", "dark", "push", stages=("glow", "lighting")),
    "player": Setup("from a player's eyes, no nearer than one would come, by day. Finds what can't be made out in the game", "player", "sun", "walk", stages=("placing", "camera")),
    "balls": Setup("light going round it beside a grey ball and a mirrored one. Finds surfaces that are too dull, too shiny or no metal", light="lamp", move="sweep", stages=("roughness", "metal", "material", "reflections")),
    "gait": Setup("from its side through a long lens, before marks on the ground, while it moves. Finds feet that slide and steps that don't match", "side", "marks", "still", stages=("animation", "rigging", "skinning")),
    "distances": Setup("as large as it is in the game from nearer and farther away. Finds what gets lost there, and when a lighter copy will do", "distances", "overcast", "tour", stages=("lods", "performance")),
}
