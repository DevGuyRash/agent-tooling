"""Pictures of models: what each one shows, and where the camera stands for it. Plain Python, so that a page can be planned from what was read of the models before a
single picture is taken.

Everything here counts the same way as rigs and worlds do. A model stands on the floor at the middle of the scene, in metres, with its front toward Blender's front view.
Degrees go round it from its front toward its own left, so 90 looks at its left side, and up from the floor, so 90 looks straight down on it.
"""
import json
import math
from typing import NamedTuple

from . import coats, drawing

SAID = "::"  # what the lines begin with that a Blender at work means for whoever started it


def say(kind, **what):
    """Such a line."""
    print("\n" + SAID + json.dumps(dict(kind=kind, **what)), flush=True)  # by itself, since Blender may have left one open




class Shot(NamedTuple):
    """One picture of one model. How many dots it has is settled by the page it's for, which never asks for more than it shows."""

    model: str  # the file
    around: float = 0.0
    up: float = 0.0
    frame: tuple = ()  # what the picture holds, as (left, foot, right, top) in metres on the plane through the middle of the floor that faces the camera
    far: float = 0.0  # how many metres the camera stands from that plane, or 0 for so far that nothing is foreshortened
    skin: str = "own"  # what the model is shown in, a coat or a shape or both: see coats.py
    clip: str = ""  # which of its movements it's in
    at: float = 0.0  # and how far through that, from 0 to 1
    floor: str = "shade"  # what it stands on: "shade" gives its shadow as a second picture, "mirror" gives shadow and a soft reflection in the same one, "" is no floor
    much: float = 0.0  # how far a skin goes that has a way to go, such as how far apart the pieces are pulled
    made: str = ""  # how it's drawn where that isn't simply as well as it can be, for what the stages of drawing look like

    @property
    def shape(self):
        """How wide it is for each unit it's tall."""
        left, foot, right, top = self.frame
        return (right - left) / (top - foot)


class Shade(NamedTuple):
    """The shadow and the glow that the model of a shot throws on its floor, as a picture to lay over any ground."""

    of: Shot


def shade(shot):
    """The Shade of a shot. It's the same for all that only changes how the model looks or how well it's drawn, and another one for every light."""
    return Shade(shot._replace(skin=coats.shade_of(shot.skin), made=", ".join(one for one in drawing.each(shot.made) if one.startswith(("light ", "lamp ", "lamps ")))))


class Art(tuple):
    """A picture that isn't photographed: a function of somebody's own draws it, inside Blender.

    by: "looks.atlas:island", which is a module and the function in it. It's called as island(opened, path, dots, quality, engine, **told), and writes a PNG of so many dots across
    and down to that path, see-through where it likes. engine is "gpu", "quick" or "cpu", as photo.taking says what draws. It may do to the scene whatever it wants.
    model: the file that's opened for it, as a photo.reading.Opened, or nothing where it shows no model, and then opened is None. told: plain values."""

    __slots__ = ()

    def __new__(cls, by, model="", told=None):
        return super().__new__(cls, (by, model, json.dumps(told or {}, sort_keys=True)))

    by, model = (property(lambda self, i=i: self[i]) for i in (0, 1))

    @property
    def told(self):
        return json.loads(self[2])


class Scene(NamedTuple):
    """A picture of a model with everything around it: in a background, or in the light and on the ground of a set-up. Each of those knows from where it's seen best."""

    model: str
    world: str = ""  # a background by its name in worlds
    light: "str | None" = ""  # a set-up by its name in rigs, or "" for one that suits it. None is a background as it is, which sees every model from the same place and in the same light
    around: "float | None" = None  # where the camera stands, if somebody said so
    up: "float | None" = None
    box: tuple = ()  # the corners that hold every model this place will be seen with, low and high, so that all of them stand in the same one
    clip: str = ""
    at: float = 0.0
    when: "float | None" = None  # how many seconds into what goes on in the background, or its best moment
    hidden: bool = True  # whether the things that a background hides are there
    others: tuple = ()  # more models for a background that does something with them, each as (its name, its file)
    among: tuple = ()  # the files of all the models it's held against, itself included, which all get the same set-up then


# --- where things land in a picture ------------------------------------------------------------------------------------------------------


def axes(around, up):
    """The right, the up and the way back of a camera that looks from there."""
    a, e = math.radians(around), math.radians(up)
    right = (math.cos(a), math.sin(a), 0.0)
    back = (math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))
    over = (-math.sin(a) * math.sin(e), math.cos(a) * math.sin(e), math.cos(e))
    return right, over, back


def landed(points, around, up, far=0.0):
    """Where points of a model land in a picture, as (right, up) in metres on the plane through the middle of the floor that faces the camera."""
    right, over, back = axes(around, up)
    out = []
    for x, y, z in points:
        grow = far / max(far - (x * back[0] + y * back[1] + z * back[2]), far * 0.02) if far else 1.0
        out.append(((x * right[0] + y * right[1]) * grow, (x * over[0] + y * over[1] + z * over[2]) * grow))
    return out


def bounds(points, around, up, far=0.0):
    """The box a model fills in a picture: left, foot, right, top."""
    across, high = zip(*landed(points, around, up, far))
    return min(across), min(high), max(across), max(high)


def around_it(box, left=0.0, foot=0.0, right=0.0, top=0.0):
    """That box with room around it, as shares of its larger side."""
    side = max(box[2] - box[0], box[3] - box[1])
    return box[0] - left * side, box[1] - foot * side, box[2] + right * side, box[3] + top * side


def standing(size, feel=5.2):
    """How far a camera stands from a model that is so many metres from corner to corner. feel: in halves of that. Near ones make a thing loom, far ones flatten it."""
    return size / 2 * feel


def outer(points):
    """The corners of the shape that points span on a picture, going round."""
    points = sorted(set(points))
    if len(points) < 3:
        return points
    turn = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    halves = []
    for some in (points, points[::-1]):
        half = []
        for point in some:
            while len(half) > 1 and turn(half[-2], half[-1], point) <= 0:
                half.pop()
            half.append(point)
        halves.append(half[:-1])
    return halves[0] + halves[1]
