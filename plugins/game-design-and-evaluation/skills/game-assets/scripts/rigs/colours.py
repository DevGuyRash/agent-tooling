"""Colours as light, as the eye takes them and as people write them. Plain numbers."""
from __future__ import annotations

import numpy as np

LUMA = np.array([0.2126, 0.7152, 0.0722])  # how much of what the eye calls brightness red, green and blue carry
_CONES = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]])
_OPPOSED = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]])


def light_of(colour):
    """'#1a2b3c' as amounts of light, which is what a renderer mixes. Amounts of light stay as they are."""
    if not isinstance(colour, str):
        return np.array(colour, float)
    text = colour.lstrip("#")
    shares = (int(text[i : i + 2], 16) / 255 for i in (0, 2, 4))
    return np.array([c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in shares])


def name_of(light):
    """Amounts of light as '#1a2b3c'."""
    shares = (c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055 for c in (min(max(float(c), 0.0), 1.0) for c in light))
    return "#" + "".join(f"{round(c * 255):02x}" for c in shares)


def as_seen(light):
    """Amounts of light as the eye takes them (Oklab): how bright, how far toward red from green, and how far toward yellow from blue."""
    return np.cbrt(np.maximum(np.asarray(light, float) @ _CONES.T, 0)) @ _OPPOSED.T


def tint(warm):
    """The colour of a lamp from its kelvin, seen by somebody used to daylight, or from any other way to tell a colour. It says nothing about how bright it is."""
    colour = _glowing(warm) / _glowing(5600) if isinstance(warm, (int, float)) else light_of(warm)
    return colour / max(colour @ LUMA, 1e-6)


def blend(one, other, share):
    """The name of a lamp's colour that lies so far from one toward another, whatever way they're told."""
    colour = tint(one) * (1 - share) + tint(other) * share
    return name_of(colour / colour.max())


def _glowing(k):
    """Red, green and blue of something that glows at so many kelvin (Kim and others' fit to Planck's curve, 1667 K to 25000 K)."""
    k = min(max(float(k), 1667.0), 25000.0)
    powers = np.array([1e9 / k**3, 1e6 / k**2, 1e3 / k, 1])
    x = powers @ ([-0.2661239, -0.2343589, 0.8776956, 0.179910] if k <= 4000 else [-3.0258469, 2.1070379, 0.2226347, 0.240390])
    cubes = np.array([x**3, x**2, x, 1])
    if k <= 2222:
        y = cubes @ [-1.1063814, -1.34811020, 2.18555832, -0.20219683]
    else:
        y = cubes @ ([-0.9549476, -1.37418593, 2.09137015, -0.16748867] if k <= 4000 else [3.0817580, -5.87338670, 3.75112997, -0.37001483])
    return np.maximum([[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]] @ np.array([x / y, 1, (1 - x - y) / y]), 0.0)
