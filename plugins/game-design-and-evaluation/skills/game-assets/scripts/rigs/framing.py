"""Where a camera has to stand to hold something in its picture. Plain numbers in metres and degrees, without Blender.

Everything here counts degrees the same way: around a model from its front toward its own left, so 0 is the front and 90 its left side, and up
from the floor, so 90 looks straight down on it.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import NamedTuple

import numpy as np

FILM = 36.0  # millimetres across the longer side of the picture, which is what a lens's length is told against


class Eye(NamedTuple):
    """A camera in its place."""

    at: np.ndarray  # metres
    turn: np.ndarray  # its right, its up and the way back from what it looks at, as columns
    lens: float  # millimetres on a film 36 mm across
    far: float  # metres to the middle of what it looks at, straight ahead
    shift: "tuple[float, float]" = (0.0, 0.0)  # how far the picture is slid to the right and up over what the lens sees, as shares of its longer side
    wide: float = 0.0  # metres across its longer side, where the camera is so far off that nothing gets smaller with distance. 0 is a lens


@dataclass
class Shot:
    """A view worked out for the model in front of it: the camera's place, and what it takes to move it about."""

    name: str
    eye: Eye
    around: float
    up: float
    focus: float
    open: float
    lean: float = 0.0
    near: float = 0.0  # it never comes nearer than this many metres
    part: str = ""  # the part of the model it's on, or nothing for the whole of it
    follows: "np.ndarray | None" = None  # how far that part has moved in every picture of a film,
    swings: "np.ndarray | None" = None  # and how many degrees round and up the camera has to go to see it as it did

    @property
    def aim(self):
        """What the camera looks at, straight ahead."""
        return self.eye.at - self.eye.turn[:, 2] * self.eye.far


def toward(around, up):
    """The way from a model to a camera at these angles."""
    a, e = math.radians(around), math.radians(up)
    return np.array([math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)])


def axes(around, up, lean=0.0):
    """The right, the up and the way back of a camera that looks from there, as columns. lean: how many degrees it's tilted to its left, which
    lays what stands upright toward the right of the picture."""
    back = toward(around, up)
    right = np.array([math.cos(math.radians(around)), math.sin(math.radians(around)), 0.0])
    high = np.cross(back, right)
    c, s = math.cos(math.radians(lean)), math.sin(math.radians(lean))
    return np.stack([right * c + high * s, high * c - right * s, back], 1)


def half(lens, shape):
    """How far a picture reaches to the side and up for every metre away from the camera."""
    wide, high = shape
    longer = FILM / 2 / lens
    return longer * min(1.0, wide / high), longer * min(1.0, high / wide)


def fit(points, around, up, lens, shape, room=(0.09, 0.09, 0.09, 0.09), lean=0.0):
    """The nearest a camera can stand, looking from there, with all of these points in its picture and in the middle of it.
    room: how much of the picture to leave free at the left, the right, the top and the foot."""
    turn = axes(around, up, lean)
    x, y, z = (np.asarray(points, float) @ turn).T
    side, high = half(lens, shape)
    left, right, top, foot = side * (1 - 2 * room[0]), side * (1 - 2 * room[1]), high * (1 - 2 * room[2]), high * (1 - 2 * room[3])
    # A point is inside an edge if it's no farther to that side than the edge has got at its distance. So each edge tells how far back the
    # camera has to be for every place it could stand sideways, and the nearest place of all is where two opposite edges agree.
    near = max(
        ((x + right * z).max() - (x - left * z).min()) / (right + left),
        ((y + top * z).max() - (y - foot * z).min()) / (top + foot),
    )

    def between(v, one, other):
        """Where it stands sideways that far back, so that what's free on either side is as it was asked for. one, other: how far the edges reach."""
        low, high = sorted((float((v + other * z).max() - other * near), float((v - one * z).min() + one * near)))  # beyond these something is cut off
        for _ in range(50):
            middle = (low + high) / 2
            seen = (v - middle) / (near - z)
            low, high = (middle, high) if seen.max() * one + seen.min() * other > 0 else (low, middle)
        return (low + high) / 2

    return Eye(turn @ np.array([between(x, left, right), between(y, foot, top), near]), turn, lens, float(near - (z.max() + z.min()) / 2))


def framed(around, up, frame, far, foot, least=0.0):
    """A camera whose picture holds exactly this frame: its left, foot, right and top in metres on the plane through a point on the floor that faces
    the camera. far: metres from that plane, or 0 for so far that nothing gets smaller with distance. The height of the picture follows from its shape.
    least: how far off it stands at least where nothing gets smaller, since a small frame may lie on a button that's well in front of that plane."""
    turn = axes(around, up)
    left, low, right, top = frame
    wide, across, high = max(right - left, top - low), (left + right) / 2, (low + top) / 2
    if far:
        return Eye(np.asarray(foot) + turn[:, 2] * far, turn, FILM * far / wide, far, (across / wide, high / wide))
    far = max(5 * wide, least)
    return Eye(np.asarray(foot) + turn @ np.array([across, high, far]), turn, FILM, far, wide=wide)


def stand(points, around, up, lens, shape, room, floor=0.0, height=None, least=0.0, lean=0.0, far=None):
    """fit(), for a camera that can't go below the floor, and the angle up that it took. height: how many metres above the floor to hold it,
    instead of an angle. least: the nearest it may come to the middle of what it looks at. far: how far to stand from that whatever fits, so that
    two pictures have one scale. No floor is None."""
    lowest = -math.inf if floor is None else floor + 0.012 * float(np.linalg.norm(np.ptp(points, axis=0)))

    def from_there(up):
        eye = fit(points, around, up, lens, shape, room, lean)
        away = max(eye.far, least) if far is None else far
        return eye._replace(at=eye.at + eye.turn[:, 2] * (away - eye.far), far=away)

    if height is None:
        eye = from_there(up)
        if eye.at[2] >= lowest or up < -75:  # looked at from right below, it stands on glass
            return eye, up
    goal = lowest if height is None else max(floor + height, lowest)
    low, high = -60.0, 89.0
    for _ in range(24):  # the higher the angle the higher the camera, so the angle can be closed in on
        up = (low + high) / 2
        low, high = (up, high) if from_there(up).at[2] < goal else (low, up)
    return from_there(up), up


def seen(eye, points, shape):
    """Where points land in the picture, from 0 to 1 across and down, and how far away they are."""
    local = (np.asarray(points, float) - eye.at) @ eye.turn
    side, high = half(eye.lens, shape)
    far, slid = np.maximum(-local[:, 2], 1e-9), np.array(eye.shift) * max(shape) / shape
    return np.stack([0.5 - slid[0] + local[:, 0] / far / side / 2, 0.5 + slid[1] - local[:, 1] / far / high / 2], 1), -local[:, 2]


def slid(eye, points, shape, by, edge=0.03):
    """The same camera with its picture slid that far to the right and up, but only as far as all of these points stay in it."""
    at, _ = seen(eye, points, shape)
    (left, top), (right, foot), unit = at.min(0), at.max(0), np.array(shape) / max(shape)
    room = lambda wanted, one, other: min(wanted, max(one, 0.0)) if wanted > 0 else max(wanted, -max(other, 0.0))
    return eye._replace(shift=(float(room(by[0], (left - edge) * unit[0], (1 - edge - right) * unit[0])), float(room(by[1], (1 - edge - foot) * unit[1], (top - edge) * unit[1]))))
