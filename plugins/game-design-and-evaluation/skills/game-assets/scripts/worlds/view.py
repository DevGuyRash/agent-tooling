"""Views: where a camera stands, which way it looks and through what lens. A place is built for the views it will be seen through, and has one of its own for whoever brings none."""
import math
from typing import NamedTuple

import numpy as np

FILM = 36.0  # millimetres across the longer side of a picture, which is what a lens's length is told against


class View(NamedTuple):
    at: np.ndarray  # metres
    lens: float  # millimetres on a film 36 mm across
    turn: np.ndarray = None  # its right, its up and the way back from what it looks at, as columns. None: it looks at the model
    shift: tuple = (0.0, 0.0)  # how far the picture is slid sideways and up over what the lens sees, as shares of its longer side


def taken(view):
    """A view, from any of the ways to give one: a camera in Blender, anything that has `at` and `lens`, as the eyes of the rigs, or a position with a lens after it."""
    if hasattr(view, "matrix_world"):
        data, matrix = view.data, np.array(view.matrix_world)
        return View(matrix[:3, 3], data.lens * FILM / (data.sensor_height if data.sensor_fit == "VERTICAL" else data.sensor_width), matrix[:3, :3] / np.linalg.norm(matrix[:3, :3], axis=0),
                    (data.shift_x, data.shift_y))
    if isinstance(view, View):
        return view
    if hasattr(view, "at"):
        return View(np.asarray(view.at, float), float(view.lens), getattr(view, "turn", None), tuple(getattr(view, "shift", (0.0, 0.0))))
    at, lens, *_ = view
    return View(np.asarray(at, float), float(lens))


def best(about, low, high, shape=16 / 9, round=None, up=None, lens=None, fill=None):
    """The view that shows a place at its best with a model of that box in it, or one from so many degrees `round` and `up`, through a `lens`. fill: how much of the picture's
    height or width the model takes. shape: the picture's width over its height."""
    own = about["view"]
    lens, fill, up, round = lens or own["lens"], fill or own["fill"], own["up"] if up is None else within(own, up), own["round"] if round is None else round
    low, high = np.asarray(low, float), np.asarray(high, float)
    middle, size, shares = (low + high) / 2, float((high - low).max()), fill
    ways = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)])
    corners = middle + (high - low) / 2 * ways
    if "even" in own:  # the cube it counts as takes that share, and the model itself all of the picture at most
        size = even(own, low, high)
        corners, shares = np.concatenate([middle + size / 2 * ways, corners]), np.repeat([fill, 0.95], len(corners))
    a, e = math.radians(round), math.radians(up)
    back, right = np.array([math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)]), np.array([math.cos(a), math.sin(a), 0])
    wide = FILM / 2 / lens * min(1, shape)  # half of what it sees, a metre away
    tall, far = wide / shape, 3 * size
    above = np.cross(back, right)
    for _ in range(12):  # back off until the box takes its share of the picture
        off = corners - middle
        depth = far - off @ back
        far *= max((np.abs(off @ right / depth) / shares).max() / wide, (np.abs(off @ above / depth) / shares).max() / tall)
    at = middle + back * far
    if at[2] < (lowest := max(0.05 * size, 0.003)):  # not under the ground
        at[2] = lowest
        back = (at - middle) / np.linalg.norm(at - middle)
        above = np.cross(back, right)
    turn = np.stack([right, above, back], 1)
    off = (corners - at) @ turn
    spots = off[:, :2] / -off[:, 2:] * lens / FILM  # where the corners are, in shares of the picture's longer side from its middle
    return View(at, lens, turn, slid(spots, shape, own.get("left", 0.0), own.get("low", 0.0)))


def even(own, low, high):
    """The side of the cube that a model counts as in a place that has to be in the picture as a whole, so that the picture is the same round every model. It's as long as the model, but
    less for a thin one, which would be lost in the picture: down to the share of its length that own["even"] says."""
    second, longest = np.sort(np.asarray(high, float) - np.asarray(low, float))[1:]
    return float(longest * max((second / longest) ** 0.45, own["even"]))


def within(own, up):
    """How many degrees up a place can be seen from, where so many are asked for. One that's open to one side only, as its arc says, is no more open to the top."""
    return min(max(up, own["up"] - own["arc"] / 2), own["up"] + own["arc"] / 2) if "arc" in own else up


def slid(spots, shape, left, low, margin=0.014):
    """How far a picture is slid, which is as far as a place would like it unless that would push the model out of it. What has no room either way stays in the middle."""
    half = np.array([min(1, shape), min(1, 1 / shape)]) / 2 - margin
    first, last = spots.max(0) - half, spots.min(0) + half
    return tuple(float(np.clip(wish, a, b)) if a <= b else float((a + b) / 2) for wish, a, b in zip((left, low), first, last))


def camera(place, width=1600, height=900, view=None, name="camera"):
    """A camera in the scene for one of a place's views, the first unless it's told another. It's as open as a real lens while the model stays sharp from front to back."""
    import bpy
    from mathutils import Matrix

    view = place.views[0] if view is None else taken(view)
    low, high = place.box
    corners = np.array([[x, y, z] for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])])
    middle = (low + high) / 2
    turn = view.turn
    if turn is None:
        back = (view.at - middle) / np.linalg.norm(view.at - middle)
        right = np.cross([0, 0, 1.0], back)
        right /= max(np.linalg.norm(right), 1e-9)
        turn = np.stack([right, np.cross(back, right), back], 1)
    data = place.keep(bpy.data.cameras.new(name))
    ob = place.keep(bpy.data.objects.new(name, data))
    ob["stage"] = True
    place.collection.objects.link(ob)
    ob.matrix_world = Matrix(np.vstack([np.column_stack([turn, view.at]), [0, 0, 0, 1]]))
    depth = (view.at - corners) @ turn[:, 2]
    near, far = max(float(depth.min()), 0.02 * float(depth.max())), float(depth.max())
    data.sensor_width = data.sensor_height = FILM
    data.lens, data.sensor_fit = view.lens, "HORIZONTAL" if width >= height else "VERTICAL"
    data.shift_x, data.shift_y = view.shift
    data.clip_start, data.clip_end = near * 0.01, max(20000 * place.unit, far * 40)
    data.dof.use_dof = True
    data.dof.focus_distance = sharp = 2 * near * far / (near + far)  # where the near end and the far end blur alike
    blurred = max(1 / near - 1 / sharp, 1e-9)  # how fast a dot grows with the opening, a metre away
    dot = FILM / view.lens / 1000  # one part in a thousand of the picture
    data.dof.aperture_fstop = view.lens / 1000 / max(min(view.lens / 1000 / place.about["view"].get("stop", 2.0), dot / blurred), 1e-6)
    place.scene.camera = ob
    return ob
