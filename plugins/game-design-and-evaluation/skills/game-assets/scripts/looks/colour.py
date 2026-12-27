"""Colours by how light, how strong and which hue an eye finds them, rather than by red, green and blue. Plain Python.

(light, strong, hue) here is Björn Ottosson's Oklch: light from 0 to 1, strong from 0 for a grey to about 0.3, hue in degrees, with red near 30, yellow 100, green 145 and
blue 260. https://bottosson.github.io/posts/oklab/
"""
from functools import lru_cache
import math


def rgb(text):
    """'#1a2b3c' as three numbers from 0 to 1."""
    text = text.lstrip("#")
    return tuple(int(text[i : i + 2], 16) / 255 for i in (0, 2, 4))


def written(colour):
    """Three shares of red, green and blue as a colour's name."""
    return "#" + "".join(f"{round(min(max(c, 0), 1) * 255):02x}" for c in colour)


def in_light(text):
    """A colour as the amounts of light a renderer mixes, where rgb() gives it as a screen shows it."""
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb(text))


def on_screen(light):
    return tuple(12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055 for c in (max(c, 0) for c in light))


@lru_cache(maxsize=4096)  # choosing a look for many models asks for the same few colours a million times
def lab(text):
    r, g, b = in_light(text)
    long, middle, short = (
        (x * r + y * g + z * b) ** (1 / 3)
        for x, y, z in ((0.4122214708, 0.5363325363, 0.0514459929), (0.2119034982, 0.6806995451, 0.1073969566), (0.0883024619, 0.2817188376, 0.6299787005))
    )
    return (
        0.2104542553 * long + 0.7936177850 * middle - 0.0040720468 * short,
        1.9779984951 * long - 2.4285922050 * middle + 0.4505937099 * short,
        0.0259040371 * long + 0.7827717662 * middle - 0.8086757660 * short,
    )


def _light(l, a, b):
    long, middle, short = (
        (l + x * a + y * b) ** 3 for x, y in ((0.3963377774, 0.2158037573), (-0.1055613458, -0.0638541728), (-0.0894841775, -1.2914855480))
    )
    return (
        4.0767416621 * long - 3.3077115913 * middle + 0.2309699292 * short,
        -1.2684380046 * long + 2.6097574011 * middle - 0.3413193965 * short,
        -0.0041960863 * long - 0.7034186147 * middle + 1.7076147010 * short,
    )


@lru_cache(maxsize=4096)
def lch(text):
    """How light, how strong and which hue."""
    l, a, b = lab(text)
    return l, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360


def make(light, strong, hue):
    """The colour with that lightness and hue, as strong as asked or else as strong as a screen can show it."""
    light = min(max(light, 0.0), 1.0)
    a, b = math.cos(math.radians(hue)), math.sin(math.radians(hue))
    low, high = 0.0, strong
    fits = lambda much: all(-1e-4 <= c <= 1.0001 for c in _light(light, much * a, much * b))
    if not fits(high):
        for _ in range(18):
            middle = (low + high) / 2
            low, high = (middle, high) if fits(middle) else (low, middle)
        strong = low
    return written(on_screen(_light(light, strong * a, strong * b)))


def light(text):
    """How much light a colour gives, as a share of white."""
    return sum(weight * amount for weight, amount in zip((0.2126, 0.7152, 0.0722), in_light(text)))


def contrast(one, other):
    """How far apart in light two colours are, from 1 to 21. Small words need 4.5, large ones 3."""
    a, b = sorted((light(one), light(other)))
    return (b + 0.05) / (a + 0.05)


def apart(one, other):
    """How different two colours look. Neighbours at 0.02 are hard to tell apart, and 0.2 is another colour."""
    return math.dist(lab(one), lab(other))


def between(one, other, share):
    """Some of the way from one colour to another."""
    return written(a + (b - a) * share for a, b in zip(rgb(one), rgb(other)))


def turned(one, other):
    """How far round from one hue to another, from 0 to 180 degrees."""
    return abs((one - other + 180) % 360 - 180)


def readable(colour, under, least=4.5):
    """The same hue, as much lighter or darker as it takes to be read on what lies under it. It goes the way it leans already, as far as that gets it there."""
    if contrast(colour, under) >= least:
        return colour
    l, c, h = lch(colour)
    lighter = light(colour) > light(under)
    if contrast("#ffffff" if lighter else "#000000", under) < least:
        lighter = light(under) < 0.18
    while 0 < l < 1 and contrast(make(l, c, h), under) < least:
        l += 0.01 if lighter else -0.01
    return make(l, c, h)
