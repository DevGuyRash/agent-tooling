"""The light that cut-out pictures are taken in, as a browser needs it to draw the model itself in the place of its picture. It's worked out from the rigs' own set-up, which is the
one place where that light is written down. Runs inside Blender, for the sums."""
import math

import numpy as np

from rigs.colours import tint
from rigs.setups import LIGHTS

LONG = 0.325  # a long narrow lamp counts for this much of its height, where a round one counts for half its width


def cut_out(files=(), light="house"):
    """Lamps as [right, beyond, above, how far it reaches to each side], and [red, green, blue, how strong], all in halves of the model's size, those first that throw the darkest
    shadows. floor: how much of the light that falls on the floor comes from each. dome and soft: what comes from everywhere, as [how high, red, green, blue], and as [what every side gets, how much
    more the upper ones get]."""
    light = LIGHTS[light]
    lamps, hues = [], []
    falls = lambda lamp: lamp.power * max(math.sin(math.radians(lamp.up)), 0)
    for lamp in sorted(light.lamps, key=falls, reverse=True):
        right, beyond, above, wide, high = lamp.stands
        lamps.append([right, beyond, above, max(math.sqrt(wide * high) / 2, LONG * high)])
        hues.append([*tint(lamp.warm).tolist(), math.pi * lamp.power * lamp.away**2])
    heights, colours = zip(*light.dome)
    up = (np.arange(400) + 0.5) / 400
    above = np.array([(np.interp(up, heights, [colour[i] for colour in colours]) * 2 * up).mean() for i in range(3)])  # what a face that looks straight up gets of it
    below = np.array(colours[0])
    whole = sum(map(falls, light.lamps))
    return dict(lamps=lamps, hues=hues, floor=sorted((falls(lamp) / whole for lamp in light.lamps), reverse=True), dome=[[height, *colour] for height, colour in light.dome], soft=[((above + below) / 2).tolist(), ((above - below) / 2).tolist()])
