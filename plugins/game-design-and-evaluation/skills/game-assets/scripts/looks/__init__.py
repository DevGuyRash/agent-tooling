"""What a page wears: the ground it stands on, the light that falls there, its colours and its letters. It dresses the page and leaves the models alone: what their surface looks like in a picture is what
the coats are for (--list skins), and a part of your own can draw a model any way there is (--new part). Plain Python.

    looks.dress(models)            the look that suits these models best, made from their own colours
    looks.named("dusk")            one of LOOKS
    looks.plain("#24403f")         a look on a colour of your own

A look is written down as little more than two colours, what the page is made of and what its name is painted in. Everything else follows from those two, so a new look is
one line in LOOKS and can't come out unreadable: words are moved lighter or darker until they stand out enough from what's under them.

A look can also be a file or a folder beside this one, which is found by lying here and named by its name, or a file of your own that --with brings. It holds LOOK = dict(ground=..., type=..., says="one line for the
menu") with whatever else a look in LOOKS can have, and these besides:
    letters   the name of a voice, or a voice(...) of its own, with faces out of paper/faces/
    colours   more colours by name, for its own parts
    parts     the parts its page begins with when nobody names any, some of its own among them. Whatever else there is to tell of the models follows, so nothing gets lost
    covers    what those tell already, as {"layers": "slices"}: the part that every look has on the left, and on the right the one of its own that says the same. Where that one is on the
              page, the other stays away unless somebody asks for it by name
Such a look can draw parts of the page its own way: see figure() in figures/. What it doesn't draw itself comes out as it does in every look, in its colours.
"""
from functools import lru_cache
import hashlib
import importlib
import math
import pkgutil
from typing import NamedTuple

from . import colour
from .colour import contrast, lch, make, readable


class Style(NamedTuple):
    face: str
    size: float
    leading: float  # from line to line, in sizes
    spread: float  # how much further apart letters stand than usual, in sizes
    colour: str


# How words are set. A voice is a pair of faces, one for what's large and one for what's to be read. Sizes are in units of a page 1600 wide.
def voice(large, middle, tight):
    return {
        "name": Style(large, 400, 0.90, tight, "type"),
        "title": Style(middle, 62, 1.08, tight * 0.35, "type"),
        "lead": Style(middle, 46, 1.20, tight * 0.25, "ink"),
        "number": Style(middle, 62, 1.05, tight * 0.35, "ink"),
        "figure": Style(middle, 40, 1.10, tight * 0.25, "ink"),
        "body": Style("text", 25, 1.42, 0.0, "ink"),
        "label": Style("strong", 25, 1.30, 0.0, "ink"),
        "note": Style("text", 22, 1.40, 0.0, "soft"),
        "code": Style("typed", 26, 1.50, 0.0, "ink"),
    }


VOICES = {
    "serif": voice("serif", "serif", -0.032),
    "bold": voice("black", "bold", -0.048),
}

# Grades from light work for a machine to heavy, for a dark ground and for a light one. Each stands out 4.5 times from it, which a test holds them to.
GRADES = {"dark": ("#6fe3a1", "#bfe070", "#f5d061", "#f59e57", "#ff8078"), "light": ("#17743f", "#4a7410", "#7a5b00", "#a84a08", "#b02222")}

SCALES = {"dark": GRADES["dark"], "light": ("#2c9c5a", "#9dbb3a", "#edbd3a", "#ec8636", "#d4453c")}  # the same as bars, which nobody has to read

# Looks to ask for by name. ground: what the page is made of. type: what its name and headings are painted in. letters: a voice. lit: the lights that fall on the ground, as
# (how far across, how far down, how wide, how tall, colour, how strong), all in page widths. Without any there's one soft light from the upper left.
LOOKS = {
    "night": dict(ground="#1a2236", type="#e8c170", letters="serif"),
    "ember": dict(ground="#2a1512", type="#ff9d5c", letters="serif", lit=[(0.5, 0.42, 0.75, 0.55, "#b8431f", 0.62), (0.2, 0.05, 0.8, 0.5, "#6b2a1e", 0.55)]),
    "abyss": dict(ground="#07202b", type="#7fe3e6", letters="serif", lit=[(0.45, 0.2, 0.8, 0.6, "#17697a", 0.7), (0.95, 0.6, 0.6, 0.6, "#2b3f8f", 0.4)]),
    "aurora": dict(ground="#101a33", type="#a5f3d0", letters="serif", lit=[(0.2, 0.15, 0.7, 0.5, "#1c9c86", 0.62), (0.85, 0.3, 0.6, 0.6, "#8a3fb8", 0.55), (0.5, 0.75, 0.7, 0.4, "#2553a8", 0.35)]),
    "dusk": dict(ground="#3a1f45", type="#ffb27a", letters="serif", lit=[(0.5, 0.72, 0.9, 0.42, "#e8674a", 0.72), (0.25, 0.1, 0.8, 0.5, "#6a3f97", 0.6)]),
    "moss": dict(ground="#1d2f22", type="#d6e59a", letters="serif", lit=[(0.35, 0.18, 0.8, 0.6, "#4d7a45", 0.62)]),
    "plum": dict(ground="#4b1838", type="#ff9a86", letters="serif"),
    "teal": dict(ground="#0f4650", type="#f3b765", letters="serif"),
    "cobalt": dict(ground="#16327f", type="#ffcf5e", letters="bold"),
    "graphite": dict(ground="#22262e", type="#ff6a3d", letters="bold"),
    "porcelain": dict(ground="#e9e6df", type="#a5502a", letters="serif"),
    "bone": dict(ground="#dcd3c4", type="#8f3420", letters="serif"),
    "peach": dict(ground="#f6c9ab", type="#1f6f7d", letters="serif"),
    "apricot": dict(ground="#f2b388", type="#c93f2b", letters="bold"),
    "butter": dict(ground="#ffdd86", type="#e0338c", letters="bold"),
    "sky": dict(ground="#b9dcf0", type="#d9482b", letters="bold", lit=[(0.3, 0.1, 0.9, 0.6, "#e9f7ff", 0.8), (0.9, 0.75, 0.8, 0.5, "#f7d9d0", 0.6)]),
    "mint": dict(ground="#bfe3cf", type="#20594d", letters="serif"),
    "blush": dict(ground="#f3c6cd", type="#8a1f4c", letters="serif"),
    "white": dict(ground="#f4f4f2", type="#22262e", letters="serif"),
}
AUTO = "auto"  # the look that dress() makes


@lru_cache(maxsize=None)
def known():
    """Every look that can be asked for, as {its name: what it's made from}."""
    found = dict(LOOKS)
    for one in pkgutil.iter_modules(__path__):
        told = getattr(importlib.import_module(f"{__name__}.{one.name}"), "LOOK", None)
        if told:
            found[one.name.replace("_", "-")] = told
    return found


class Wears:
    """What one page, or one sheet on it, wears."""

    def __init__(self, ground, colours, styles, sheets=None):
        self.ground, self.colours, self.styles, self.sheets = ground, colours, styles, sheets or {}

    def on(self, sheet):
        return self.sheets[sheet]


def deep(under):
    """Whether a ground takes light words."""
    return contrast(under, "#ffffff") > contrast(under, "#14161a")


def inks(under, kind):
    """The colours of words and lines on a ground. kind: what headings are painted in."""
    dark, (l, c, h) = deep(under), lch(under)
    tint = lch(kind)[2]
    ink = readable(make(0.95 if dark else 0.26, 0.018 if dark else 0.035, tint if dark else h), under, 9 if dark else 8)
    soft = readable(make(0.80 if dark else 0.44, min(c, 0.035) + 0.01, h), under, 5.2)
    colours = dict(ink=ink, soft=soft, line=colour.between(under, ink, 0.24), type=readable(kind, under, 3.2), ground=under, clay=make(0.93, 0.012, h))
    for name, tints in ("grade", GRADES), ("scale", SCALES):
        colours.update((f"{name}{i}", one) for i, one in enumerate(tints["dark" if dark else "light"]))
    return colours


def lights(under, lit=None):
    """The layers of a ground: a sweep of colour from top to foot, and the lights over it. Each light is (across, down, wide, tall, colour, how strong)."""
    l, c, h = lch(under)
    dark = deep(under)
    sweep = [(0.0, make(l + (0.02 if dark else 0.015), c, h)), (0.4, under), (1.0, make(l - (0.075 if dark else 0.06), c, h - 4))]
    if lit is None:
        lit = [(0.27, 0.13, 0.95, 0.72, make(l + (0.155 if l < 0.4 else 0.085), c * (1.12 if dark else 0.62), h + 4), 0.85)]
    layers = dict(sweep=sweep, lights=[tuple(one) for one in lit])
    while dark and contrast("#ffffff", brightest(layers)) < 4.55 and max(one[-1] for one in layers["lights"]) > 0.05:  # white words have to stay readable where it's brightest
        layers["lights"] = [(*one[:-1], one[-1] * 0.92) for one in layers["lights"]]
    return layers


def brightest(layers):
    """The brightest colour on a ground that's three times as tall as it's wide."""
    return _brightest(tuple(map(tuple, layers["sweep"])), tuple(map(tuple, layers["lights"])))


@lru_cache(maxsize=128)  # a wall uses the same grounds over and over
def _brightest(sweep, lights):
    layers = dict(sweep=sweep, lights=lights)
    return max((at(layers, i / 12, j / 12, 1, 3) for i in range(13) for j in range(37)), key=colour.light)


def fall(far):
    """How much of a light is left on its way from its middle, at 0, to its edge, at 1. Every painter goes by this one."""
    return (1 - far * far) ** 2


def at(layers, across, down, wide, tall):
    """The colour of a ground at one place on it. All of it in one unit, whichever that is."""
    sweep = layers["sweep"]
    share = min(max(down / tall, sweep[0][0]), sweep[-1][0])
    (first, one), (last, other) = next(pair for pair in zip(sweep, sweep[1:]) if share <= pair[1][0])
    here = colour.rgb(colour.between(one, other, (share - first) / max(last - first, 1e-9)))
    for x, y, reach, high, tint, strong in layers["lights"]:
        far = math.hypot((across - x * wide) / (reach * wide), (down - y * wide) / (high * wide))
        if far < 1:
            here = tuple(a + (b - a) * strong * fall(far) for a, b in zip(here, colour.rgb(tint)))
    return colour.written(here)


def look(ground, type, letters="serif", lit=None, colours=None):
    """Everything a page wears, from what it's made of and what its name is painted in. letters: the name of a voice, or a voice. colours: more of them by name."""
    styles, dark = VOICES[letters] if isinstance(letters, str) else letters, deep(ground)
    l, c, h = lch(ground)
    accent = lch(type)
    # The sheet the numbers lie on is as light as the page is dark, or the other way round, so they are the second thing anybody sees.
    under = make(0.955, 0.022, accent[2]) if dark else make(0.29, min(0.055, c + 0.02), h)
    kind = make(0.46, max(accent[1], 0.09), accent[2]) if dark else make(0.82, min(max(accent[1], 0.09), 0.14), accent[2])
    flat = dict(sweep=[(0.0, under), (1.0, under)], lights=[])
    sheet = Wears(flat, inks(under, kind), styles)
    # And one that's darker than either, for pictures that are to stand out of the dark.
    low = make(min(0.17, l * 0.55), min(0.05, c * 0.6), h)
    dim = Wears(lights(low, [(0.5, 0.45, 0.62, 0.62, make(0.36, min(0.11, c + 0.03), h), 0.9)]), inks(low, make(0.84, min(max(accent[1], 0.09), 0.14), accent[2])), styles)
    return Wears(lights(ground, lit), {**inks(ground, type), **(colours or {})}, styles, {"numbers": sheet, "deep": dim})


def named(name, letters=None):
    told = known()[name]
    own = told.get("letters", "serif")
    if letters and not isinstance(own, str):  # one that draws its pages has words of kinds that no voice knows
        letters = {**own, **VOICES[letters]}
    return look(told["ground"], told["type"], letters or own, told.get("lit"), told.get("colours"))


def is_colour(text):
    return len(text) == 7 and text[0] == "#" and all(c in "0123456789abcdefABCDEF" for c in text[1:])


def plain(ground, letters=None):
    """A look on a colour of somebody's own, with its headings in the colour across from it."""
    l, c, h = lch(ground)
    dark = deep(ground)
    return look(ground, make(0.83 if dark else 0.46, 0.13, h + 180 if c > 0.02 else 70), letters or "serif")


# --- a look out of the models' own colours -----------------------------------------------------------------------------------------------

# What a page can be made of when nobody names a look: colours that were chosen by eye, from deep to light, right round the wheel.
GROUNDS = (
    "#4b1838", "#50161f", "#5a2411", "#45301a", "#33381a", "#173d2c", "#0f4650", "#0f3a56", "#172c5c", "#2c2560", "#3f1d52", "#23272f",  # deep
    "#ab3926", "#9f4221", "#476742", "#136a67", "#34638f", "#5258ab", "#804f7c", "#9a4459",  # between, and still dark enough for white words where light falls on them
    "#f5c4a3", "#f8d199", "#ffda7a", "#d3dfa0", "#b9dfc9", "#b7d9ea", "#cdc9ee", "#f2bfc8", "#e1d8c9", "#d5dbde",  # light
)


def dress(palettes, letters=None, taste=""):
    """The look that sets these models off best. palettes: for each model its colours as (colour, how much of it that is). taste: any text. Of looks that suit nearly equally
    well it settles which one is taken, always the same for the same text, so that a wall of many models doesn't come out all alike."""
    seen = [(one, share / len(palettes)) for palette in palettes for one, share in palette]
    leaning = lambda ground: int(hashlib.sha256((taste + ground).encode()).hexdigest()[:4], 16) / 0xFFFF * 0.09 if taste else 0.0
    ground, type = max(((ground, type) for ground in GROUNDS for type in types(seen, ground)), key=lambda pair: suits(seen, *pair) + leaning(pair[0]))
    return look(ground, type, letters or "serif")


def hues(seen):
    """The hues in a model that anybody would name, as (hue, how strong, how much of it), the ones that catch the eye first."""
    found = []
    for one, share in sorted(seen, key=lambda pair: -pair[1] * lch(pair[0])[1]):
        l, c, h = lch(one)
        near = next((i for i, (other, _, _) in enumerate(found) if colour.turned(h, other) < 24), None)
        if near is not None:
            found[near] = (found[near][0], max(found[near][1], c), found[near][2] + share)
        elif c > 0.045 and share > 0.006:
            found.append((h, c, share))
    return found


def types(seen, ground):
    """Colours to paint a name in on that ground: the models' own hues as light or as dark as the ground needs, and near white or near black."""
    l, c, h = lch(ground)
    own = hues(seen)[:5] or [(38, 0.2, 1.0), (75, 0.15, 1.0)]
    for hue, strong, _ in own:
        if l < 0.5:
            yield make(0.81, min(max(strong * 1.2, 0.11), 0.16), hue)
        elif l < 0.75:
            yield make(0.24, min(max(strong, 0.06), 0.09), hue)
            yield make(0.95, 0.055, hue)
        else:
            yield make(0.52, min(max(strong * 1.3, 0.13), 0.21), hue)


def agree(one, other):
    """How well two hues go together: across from each other best, then alike, and least when they only just miss each other."""
    far = colour.turned(one, other)
    steps = (0, 0.75), (18, 0.55), (45, 0.10), (80, 0.35), (120, 0.75), (165, 1.0), (180, 1.0)
    for (a, x), (b, y) in zip(steps, steps[1:]):
        if far <= b:
            return x + (y - x) * (far - a) / (b - a)
    return 1.0


def suits(seen, ground, type):
    """How well a pair suits the models. Most of all they have to stand out from the ground, and then from the name behind them."""
    whole = sum(share for _, share in seen) or 1
    off = sum(share * min(colour.apart(one, ground), 0.32) for one, share in seen) / whole
    lost = sum(share * max(0.0, 1 - colour.apart(one, ground) / 0.17) for one, share in seen) / whole
    before = sum(share * min(colour.apart(one, type), 0.22) for one, share in seen) / whole
    own, (gl, gc, gh), (tl, tc, th) = hues(seen), lch(ground), lch(type)
    weight = sum(c * share for _, c, share in own) or 1
    goes = sum(c * share * agree(h, gh) for h, c, share in own) / weight if own else 0.5
    leads = max((min(c * share / weight, 0.6) for h, c, share in own if colour.turned(h, th) < 14), default=0.0)
    lively = sum(share * lch(one)[1] for one, share in seen) / whole
    strong = 0.125 if lively < 0.03 else min(0.045 + lively * 0.55, 0.11)  # what has hardly a colour of its own gets a page with plenty
    pale = 0.10 if tl > 0.9 else 0.0  # near white is kinder to a page than near black
    muddy = 0.14 if 45 < th < 115 and 0.4 < tl < 0.7 else 0.0  # orange and yellow turn brown where they have to be dark enough to read
    return (
        2.6 * off - 2.6 * lost + 0.9 * before + 0.34 * goes * min(gc / 0.05, 1) + 0.28 * leads + pale - muddy
        + 0.16 * min(contrast(type, ground), 5) / 5 + 0.12 * agree(gh, th) - 1.2 * abs(min(gc, 0.13) - strong)
    )
