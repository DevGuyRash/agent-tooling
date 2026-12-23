"""NAME: a yard under a grey sky, where somebody has tied a red balloon.

A background for show.py that works as it stands. Change one thing after another, and look each time:

    python3 show.py fox.glb --with FILE --world NAME --parts photo --quality draft      a model in it
    python3 show.py --check FILE                                                        whether it fulfils all that a background has to
    python3 show.py --new place                                                         what may stand in here, and what there is to build with
"""
import math

from worlds import air, floor
from worlds.shape import ball, tube

ABOUT = {
    "title": "The yard",
    "says": "An empty yard under a grey sky, where somebody has tied a red balloon.",
    "light": "an even grey sky, a little brighter on the left",
    "shows": ["its shape and its own colours, since this light favours none"],
    "words": ["yard", "plain", "grey", "overcast", "balloon"],
    "sizes": (0.2, 8.0),
    "view": {"round": -30, "up": 8, "lens": 50, "fill": 0.6},
    "seconds": 12,
    "costs": {"memory": 1, "build": 3, "picture": 10},
    "hides": {},
}


def build(place):
    floor.ground(place, uneven, gravel)
    air.sky(place, overcast)
    air.develop(place)
    size = 1.6 * place.hand  # smaller beside a watch than beside a person
    spot = place.room_near(place.at(0.9 * place.size, 0.5 * place.size), 1.3 * size, 0.2 * size)  # where it's in nobody's way
    tied = place.group("balloon", at=(spot[0], spot[1], place.floor_at(spot)), size=size)
    place.thing(tube([(0, 0, 0), (0, 0, 1)], 0.002), string, name="string", group=tied)
    place.thing(ball((0.13, 0.13, 0.16)), rubber, name="rubber", group=tied, at=(0, 0, 1.15))
    place.play(tied, "rotation_euler", [math.radians(lean) for lean in (0, 6, 1, -4)], part=0, how="BEZIER")


def uneven(t, at):
    """How high the ground lies, in metres. It's level under the model by itself."""
    return t.noise(at, 6, detail=4) * 0.25 + t.noise(at, 0.3, detail=2) * 0.01


def gravel(t):
    stones = t.cells(t.here, 0.03)
    return t.surface(t.mix(t.noise(t.here, 1.5), "#6d675e", "#918a7e"), rough=0.9, height=stones * -0.006)


def overcast(t, way):
    """The colour of the sky in a direction, which has z up."""
    return t.mix(t.step(way.z, -0.1, 0.9), "#d9dcdf", "#9aa3ad")


def string(t):
    return t.surface("#efe8d8", rough=0.8)


def rubber(t):
    return t.surface("#c8261e", rough=0.25, Coat_Weight=0.5)
