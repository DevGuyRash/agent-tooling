"""How it's lit and drawn, one stage after the other: every lamp by itself, its shadows, what it mirrors, light followed from surface to surface, the lens, and how a picture comes out of
noise."""
import math

from facts.say import length
from looks import colour
from photo import axes, drawing, outer
import rigs

from .dressed import UNLIT, Glass, Seen, Strip, Tiles, by_model, drawn, figure, several, toward
from .kit import HERO, Box, Gap, Row, Stack, Words, heading

LAMPS = rigs.LIGHTS["house"].lamps  # the light every picture on a page has
BROUGHT = ("photo.stages:lamps", "photo.stages:maps")
DAY = ("Noon", "a high, small sun", "light sun, exposure -1"), ("A grey day", "light from the whole sky", "light overcast"), ("The last sun", "low and from behind", "light golden"), ("Moonlight", "cold and pale", "light moon")


def lit(models, own=False):
    """Whose light it's in. A page lights every model alike, and somebody who looks at it has to know that this light didn't come with the model. own: whether it wears what in_light() says,
    which has to be told as well where that isn't its own colours."""
    brings, clay = any(model.told["lamps"] for model in models), own and any(map(drawn, models))
    return Words("In this page's light" + (", with the lamps it brings turned off." if brings else ". It brings no lamps of its own." if len(models) == 1 else ". None of them brings a lamp of its own.")
                 + (f" {UNLIT.capitalize()}, so it's in clay here." if clay and len(models) == 1 else " What has drawn colours, which no light changes, is in clay here." if clay else ""), "note")


def in_light(model):
    """What a model wears to show what light does to it: its own colours, or clay where those are drawn."""
    return "clay" if drawn(model) else "own"


@figure("lamps", "Lamp by lamp", "the lamps it brings, each by itself in the dark, then this page's own the same way with where they stand, and the model in the light of a whole day", stages=("lighting",), reads=BROUGHT)
def lamps(ask, models):
    def brought(model):
        some = model.told["lamps"]
        each = [Seen(ask, model, in_light(model), one["name"], one["says"], made=f"own {i}, exposure 1", shade=False) for i, one in enumerate(some[:4])] if len(some) > 1 else []
        return [Seen(ask, model, in_light(model), "All that it brings" if each else some[0]["name"], f"{len(some)} lamps, in the dark" if each else f"{some[0]['says']}, in the dark", made="own all, exposure 1", shade=False), *each] if some else []

    names = [*(lamp.name for lamp in LAMPS), "the light from everywhere"]
    own = [model for model in models if model.told["lamps"]]
    mine = own and [Words("Its own lamps" if len(models) == 1 else "The lamps they bring", "label", "type"), Gap(6), by_model(own, lambda model: Strip(brought(model), 300, 130, 20)), Gap(26), Words("This page's lamps", "label", "type"), Gap(6)] or []
    if len(models) > 1:
        return Stack(heading("Lamp by lamp"), Gap(8), *mine, several(models, lambda model: [Seen(ask, model, in_light(model), "All of them together"), *(Seen(ask, model, in_light(model), names[i], made=f"lamp {i}") for i in (0, 1))], 340), Gap(6), lit(models, own=True))
    model, coat = models[0], in_light(models[0])
    each = [Seen(ask, model, coat, f"{i + 1}", name, made=f"lamp {i}") for i, name in enumerate(names)]
    day = [Seen(ask, model, coat, words, note, made=made) for words, note, made in DAY]
    return Stack(heading("Lamp by lamp"), Gap(8), *mine, Strip(each, 300, 130, 20, below=54), Gap(8), lit(models, own=True), Gap(20), Row(Strip([Seen(ask, model, coat, "All of them together")], 430), Plan(ask, model), gap=40, shares=[1, 1], down="middle"),
                 Gap(20), Words("Through a day", "label", "type"), Gap(6), Strip(day, 340, below=54))


class Plan(Box):
    """Where the lamps stand, seen from above, with the camera at the foot."""

    def __init__(self, ask, model):
        self.model, self.around = model, (ask.view or HERO)[0]

    def tall(self, page, wide):
        return min(wide * 0.86, 430)

    def put(self, page, x, y, wide):
        tall = self.tall(page, wide)
        half = self.model.reach / 2
        far = max(math.hypot(lamp.stands[0], lamp.stands[1]) for lamp in LAMPS) * 1.18
        unit = min(wide, tall) / 2 / far
        middle, down = x + wide / 2, y + tall * 0.47
        for ring in (0.34, 0.67, 1.0):
            page.line([(middle + ring * far * unit * math.cos(i / 90 * math.tau), down + ring * far * unit * math.sin(i / 90 * math.tau)) for i in range(90)], 1.2, "line", fade=0.7, closed=True, z=0.4)
        turn = math.radians(self.around)
        spots = [((a * math.cos(turn) + b * math.sin(turn)) / half, (b * math.cos(turn) - a * math.sin(turn)) / half) for a, b, _ in self.model.outline]
        page.shape([[(middle + a * unit, down - b * unit) for a, b in outer(spots)]], "ink", fade=0.9, z=1)
        for i, lamp in enumerate(LAMPS):
            across, beyond, _, broad, _ = lamp.stands
            at, long = (middle + across * unit, down - beyond * unit), math.hypot(across, beyond)
            side = (beyond / long, across / long)  # along the lamp, square to the way it shines
            ends = [(at[0] + s * side[0] * broad / 2 * unit, at[1] + s * side[1] * broad / 2 * unit) for s in (-1, 1)]
            tint = shone(lamp.warm)
            page.shape([[*ends, (middle + (across * 0.22) * unit, down - (beyond * 0.22) * unit)]], tint, fade=0.16, z=0.6)
            page.line(ends, 9, tint, z=1.2)
            out = (at[0] + across / long * 26, at[1] - beyond / long * 26)
            page.words(str(i + 1), out[0], out[1] + 8, "label", align="middle")
        foot = down + far * unit * 0.80
        page.shape([[(middle - 15, foot), (middle + 15, foot), (middle + 15, foot + 20), (middle - 15, foot + 20)], [(middle - 9, foot), (middle, foot - 14), (middle + 9, foot)]], "soft", z=1)
        page.words("the camera", middle + 28, foot + 18, "note")


def shone(light):
    """The colour of a lamp for a drawing. light: its amounts of red, green and blue."""
    return colour.written(colour.on_screen(tuple(value / max(light) for value in light)))


@figure("shadows", "Hard and soft shadows", "the same shape by a small lamp, a large one and light from everywhere", stages=("shadows",), reads=BROUGHT)
def shadows(ask, models):
    def of(model):
        return [Seen(ask, model, "clay", "By a small sun", "hard edges, however far they fall", made="light sun, exposure -1.6"),
                Seen(ask, model, "clay", "By a large window", "sharp where it touches, softer farther away", made="lamp 0, exposure 0.7"),
                Seen(ask, model, "clay", "By light from everywhere", "only where hardly any gets in", made=f"lamp {len(LAMPS)}, exposure 1")]

    return Stack(heading("Hard and soft shadows"), Gap(8), several(models, of, 420, only=1), Gap(6), lit(models))


@figure("mirror", "What shows up in it", "a polished copy of it, stripes that show where its surface isn't smooth, and itself among bright panels", stages=("reflections",), reads=BROUGHT)
def mirror(ask, models):
    def of(model):
        return [Seen(ask, model, "stripes", "Stripes mirrored in it", "they run smoothly wherever its surface does"), Seen(ask, model, "mirror", "If it were polished metal"),
                not drawn(model) and Seen(ask, model, "own", "Itself among bright panels", "what's glossy shows them", made="light strips")]

    return Stack(heading("What shows up in it"), Gap(8), several(models, of, 420, only=1), Gap(6), lit(models))


@figure("rays", "Bounce by bounce", "straight from the lamps, after one bounce, after two, and until hardly any is left", stages=("ray_tracing",), reads=BROUGHT)
def rays(ask, models):
    def of(model):
        return [Seen(ask, model, "clay", words, note, made=f"bounces {many}") for many, words, note in
                ((0, "Straight from the lamps", "what faces away stays black"), (1, "After one bounce", "the floor lights it from below"), (2, "After two", "some gets into the folds"), (8, "After eight", "the last corners fill up"))]

    if len(models) > 1:
        return Stack(heading("Bounce by bounce"), Gap(8), several(models, of, 420, only=2), Gap(6), lit(models))
    apart = [Seen(ask, models[0], "without-glow", "Only matte light", "what a surface spreads in every direction", made="only matte"),
             Seen(ask, models[0], "without-glow", "Only what's mirrored", "lamps, sky and floor on whatever shines", made="only mirrored"),
             Seen(ask, models[0], "glow", "Only its own glow", "black where nothing shines by itself"), Seen(ask, models[0], "own", "All of it together")]
    return Stack(heading("Bounce by bounce"), Gap(8), several(models, of, 420), *([] if drawn(models[0]) else [Gap(26), Strip(apart, 420)]), Gap(6), lit(models))


@figure("lenses", "Through three lenses", "from close by, from farther off and from far away, and with the lens wide open", stages=("camera",), reads=("photo.stages:closeup",),
        settings=dict(near=(0.26, "how far off the first camera stands, beside the one in the middle"), far=(7.0, "and the last one")))
def lenses(ask, models):
    near, away = ask.of("lenses").near, ask.of("lenses").far

    def of(model):
        out = []
        for far, words, note in ((near, "From close by", "what's near looms"), (1.0, "From farther off", "as people know it"), (away, "From far away", "flat, like a drawing")):
            one = Seen(ask, model, "own", words, note, far=far)
            one.note = f"{round_lens(36 * one.far / max(one.wide, one.top - one.foot))} mm from {length(one.far, model.imperial)}, {note}"
            one.unit = 1 / (one.top - one.foot)
            one.left, one.foot, one.right, one.top = (value * one.unit for value in one.box)
            out.append(one)
        return out

    def near_and_open(model):
        out = []
        for spot in model.told["closeup"][:2]:
            around, up = toward(ask, spot)
            sharp = round(sum((a + spot["front"] * c) * b for a, b, c in zip(spot["at"], axes(around, up)[2], spot["toward"])), 4)
            out += [Glass(ask, model, spot, "own", "All of it sharp", view=(around, up)), Glass(ask, model, spot, "own", "With the lens wide open", "sharp at one distance only", made=f"sharp {sharp}", view=(around, up))]
        return Tiles(out, 260, 150)

    return Stack(heading("Through three lenses"), Gap(8), several(models, of, 420, only=1), len(models) == 1 and Gap(22), len(models) == 1 and near_and_open(models[0]))


def round_lens(value):
    """A focal length as people say it."""
    return int(round(value, -1)) if value > 60 else int(round(value))


@figure("noise", "A picture out of noise", "the same place after one look at every dot, after four, sixteen and more, and smoothed at the end", stages=("rendering",), reads=("photo.stages:closeup",))
def noise(ask, models):
    steps = (1, "One look at each dot"), (4, "Four"), (16, "Sixteen"), (64, "Sixty-four")

    def of(model):
        spot = model.told["closeup"][0]
        view = toward(ask, spot)
        return Tiles([*(Glass(ask, model, spot, "own", words, made=f"samples {many}", view=view) for many, words in steps), Glass(ask, model, spot, "own", "Finished", "the noise that's left is smoothed away", view=view)], 260, 130, 22)

    return Stack(heading("A picture out of noise"), Gap(8), by_model(models, of))


@figure("exposure", "How it comes out on a screen", "two stops darker to two stops brighter, how bright each spot is in false colours, and the same light brought onto a screen in other ways, warmer and cooler",
        stages=("grading",), reads=("photo.stages:screens", *BROUGHT))
def exposure(ask, models):
    def of(model):
        return [Seen(ask, model, "bright", "How bright each spot is"),
                *(Seen(ask, model, "own", words, made=f"exposure {stops}" if stops else "") for stops, words in ((-2, "Two stops darker"), (-1, "One darker"), (0, "As it is"), (1, "One brighter"), (2, "Two brighter")))]

    whose = None if all(map(drawn, models)) else lit(models)
    if len(models) > 1:
        return Stack(heading("How it comes out on a screen"), Gap(8), several(models, of, 380, only=1), Gap(6), whose)
    (false, *stops), model = of(models[0]), models[0]
    others = [Seen(ask, model, "own", "Khronos neutral", "keeps its colours as they're painted"), *(Seen(ask, model, "own", name, drawing.SCREENS[name], made=f"screen {name}") for name in model.told["screens"]),
              Seen(ask, model, "own", "Warmer", "9,000 K taken for white", made="kelvin 9000"), Seen(ask, model, "own", "Cooler", "4,500 K taken for white", made="kelvin 4500")]
    return Stack(heading("How it comes out on a screen"), Gap(8), Strip([*stops, false], 340, 120, 16), Gap(24), Strip(others, 340, 120, 16), Gap(6), whose)
