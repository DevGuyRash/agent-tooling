"""How things go from one moment to the next, for every frame of a loop at once."""
import math

import numpy as np

AROUND = 2 * math.pi


def ramp(a, low, high):
    """From 0 to 1 as `a` goes from low to high, starting and ending gently. low may be the larger."""
    t = np.clip((a - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def through(now, *keys):
    """A number that goes from one key to the next, starting and ending gently at each. keys: pairs of (second, value). Before the first it's the first, and after the last the last."""
    at, values = np.array([key[0] for key in keys], float), np.array([key[1] for key in keys], float)
    i = np.clip(np.searchsorted(at, now, "right") - 1, 0, len(at) - 2)
    t = np.clip((now - at[i]) / np.maximum(at[i + 1] - at[i], 1e-9), 0, 1)
    return values[i] + (values[i + 1] - values[i]) * t * t * t * (t * (6 * t - 15) + 10)


def turned(spot, angle):
    """A place of (y, z), turned round x."""
    return np.stack([spot[0] * np.cos(angle) - spot[1] * np.sin(angle), spot[0] * np.sin(angle) + spot[1] * np.cos(angle)])


def between(before, after):
    """How far a direction of (y, z) has turned round x."""
    return np.arctan2(before[0] * after[1] - before[1] * after[0], before[0] * after[0] + before[1] * after[1])


def two_bones(start, end, upper, lower, front=1):
    """How far a thigh and the shin below it, or an arm and its other half, turn round x so that they reach from start to end. upper, lower: what each is at rest, as (y, z).
    front: 1 if they bend toward y minus where they meet, -1 for the other way."""
    a, b, way = np.hypot(*upper), np.hypot(*lower), end - start
    far = np.clip(np.hypot(*way), abs(a - b) * 1.001, (a + b) * 0.9995)
    bend = front * np.arccos(np.clip((a * a + far * far - b * b) / (2 * a * far), -1, 1))
    line = np.arctan2(way[1], way[0])
    joint = np.stack([np.cos(line - bend), np.sin(line - bend)]) * a
    return between(np.reshape(upper, (2, 1)), joint), between(np.reshape(lower, (2, 1)), way * (far / np.hypot(*way)) - joint)


def reach(shoulder, elbow, hand, at, to):
    """How an arm turns so that it reaches from one spot to another, as a 3 x 3 turn at every frame for its upper half and one for its lower half. shoulder, elbow, hand: where those are
    at rest. at, to: where the shoulder and the hand are at every frame. It bends to the same side as at rest."""
    unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
    across = lambda v, line: unit(v - line * np.sum(v * line, -1, keepdims=True))
    upper, lower = np.linalg.norm(elbow - shoulder), np.linalg.norm(hand - elbow)

    def halves(at, to, bend):
        line = unit(to - at)
        far = np.clip(np.linalg.norm(to - at, axis=-1, keepdims=True), abs(upper - lower) * 1.01, (upper + lower) * 0.9995)
        ahead = (upper**2 + far**2 - lower**2) / (2 * far)
        middle = at + line * ahead + across(bend, line) * np.sqrt(np.maximum(upper**2 - ahead**2, 0))
        one, two = unit(middle - at), unit(at + line * far - middle)
        side = unit(np.cross(one, two))
        return [np.stack([way, side, np.cross(way, side)], -1) for way in (one, two)]

    rest = shoulder[None], hand[None]
    bend = across(elbow - shoulder, unit(hand - shoulder))
    return [now @ np.swapaxes(before, -1, -2) for now, before in zip(halves(at, to, bend), halves(*rest, bend))]


def turned_by(angles):
    """The 3 x 3 turn for each row of three angles, as Blender puts them together: round x, then round y, then round z."""
    (cx, cy, cz), (sx, sy, sz) = np.cos(angles).T, np.sin(angles).T
    rows = [cy * cz, sx * sy * cz - cx * sz, cx * sy * cz + sx * sz, cy * sz, sx * sy * sz + cx * cz, cx * sy * sz - sx * cz, -sy, sx * cy, cx * cy]
    return np.stack(rows, -1).reshape(-1, 3, 3)


def angles_of(turns):
    """The three angles for each 3 x 3 turn, the other way round."""
    return np.stack([np.arctan2(turns[:, 2, 1], turns[:, 2, 2]), -np.arcsin(np.clip(turns[:, 2, 0], -1, 1)), np.arctan2(turns[:, 1, 0], turns[:, 0, 0])], -1)
