"""How a claw takes hold of anything: where it comes down, how far each of its three prongs closes until it touches, and whether what it holds could fall out.

A prong is bent like a sickle and turns on a hinge under the claw's hub. For every spot of a thing that lies in its way there is one angle at which it gets there, so how far it can
close is the largest of those. Whether that holds is found out by letting the thing drop a little: what the prongs are in the way of is held. Nothing here opens Blender, and all
lengths are in one measure, whichever that is.
"""
import math
from typing import NamedTuple

import numpy as np

import ties
from .shape import AROUND, Shape, smooth, tube, turns

# A prong of a claw of size 1, from its hinge to its tip when all three tips meet: how far out from the middle, and how far below the hub.
BENT = np.array([(.15, 0), (.33, -.05), (.49, -.20), (.565, -.42), (.52, -.66), (.36, -.86), (.15, -.98), (.03, -1.03)])
THICK, BROAD, HUB = .024, .085, .20  # half of how thick a prong is, how broad, and how far the hub reaches from the middle
OPEN = math.radians(52)  # as far as a prong turns outward
DROPS = np.array([.015, .03, .05, .08, .12, .17, .23, .30, .40])  # how far a thing is let drop to see whether it's held
SIZES = np.array([.38, .46, .54, .63, .73, .84, .96, 1.10])  # of claws to try, as shares of the thing's longest side

_bent = smooth(np.column_stack([BENT, 0 * BENT[:, 0]]), 90)[:, :2]
_reach = np.hypot(_bent[:, 0] - BENT[0, 0], _bent[:, 1])  # how far each spot of it is from its hinge, which grows all the way to its tip
_angle = np.arctan2(_bent[:, 0] - BENT[0, 0], -_bent[:, 1])  # and which way that lies, from straight down outward


class Grip(NamedTuple):
    """How a claw holds a thing."""

    size: float  # how large the claw is
    at: np.ndarray  # where the middle of the underside of its hub is
    yaw: float  # which way its first prong points, round from x toward y, in radians
    angles: np.ndarray  # how far each prong is turned outward, in radians
    turn: np.ndarray  # how the thing is turned for that, 3 x 3. What lies flat hangs from its edge, with its upper side toward whoever looks
    drops: float  # how far the thing falls before two prongs stop it. Infinite where it's only pinched
    score: float


def closes(near, below, size):
    """How far a prong of a claw of that size has to stay open for what lies in its plane. near, below: how far each spot is from the claw's middle, and how far below its hub. With rows
    of `below`, one answer for each."""
    out = near - BENT[0, 0] * size
    far = np.hypot(out, below) / size
    way = np.arctan2(out, below) - np.interp(far, _reach, _angle) + THICK / np.maximum(far, .05)
    return np.where((far < _reach[-1] + THICK) & (near > 0), way, -9.0).max(-1, initial=-9.0)


def ways(yaw):
    """The three directions that prongs point in."""
    turn = np.asarray(yaw) + np.arange(3) / 3 * AROUND
    return np.stack([np.cos(turn), np.sin(turn)], -1)


def before(cloud, at, way, broad):
    """The part of a thing that lies in the way of one prong: how far from the claw's middle each of its spots is, and how high."""
    off = cloud[:, :2] - at
    some = np.abs(off @ [-way[1], way[0]]) < broad
    near = off[some] @ way
    ahead = near > 0
    return near[ahead], cloud[some, 2][ahead]


def clear(near, below, size, opened):
    """Whether an open prong comes down past a thing without touching it."""
    lies = _angle + opened
    out, down = (BENT[0, 0] + _reach * np.sin(lies)) * size, _reach * np.cos(lies) * size
    widest = int(out.argmax())
    tip = out[-1] - THICK * size
    under = np.interp(near, out[widest:][::-1], down[widest:][::-1])  # how deep the prong is there, from its tip out to where it's widest
    return not np.any((near > tip) & (near < out[widest] + THICK * size) & (below < under))


def closed(cloud, size, at, yaw, opened=OPEN):
    """How far each prong stays open round a thing, which is never more than `opened`."""
    angles = []
    for way in ways(yaw):
        near, high = before(cloud, at[:2], way, BROAD / 2 * size)
        angles.append(min(max(closes(near, at[2] - high, size), 0.0), opened))
    return np.array(angles)


def found(cloud, most=7000):
    """The best way to take hold of a thing from above and to show it to somebody who looks from y minus. cloud: spots all over its surface, as cloud() strews them, with its front toward
    y minus. Gives back a Grip, whose `turn` says how it hangs. What offers no hold from below, as a cube, is only pinched."""
    some, grips = cloud[:: max(1, len(cloud) // most)], []
    ways_ = shown(np.ptp(some, axis=0))
    for turns_ in ways_:  # the way that shows it best comes first, and the others only where that one can't be held
        grips += [one for turn in turns_ if (one := _searched(some @ turn.T, turn)) is not None]
        if grips and max(one.score for one in grips) > .30:
            break
    if grips:
        best = ties.best(grips, key=lambda one: one.score)
    else:  # a claw as large as it takes, which comes down on its middle and closes as far as it can
        turn = ways_[0][0]
        seen = some @ turn.T
        low, high = seen.min(0), seen.max(0)
        size, middle = 1.05 * float(np.linalg.norm((high - low)[:2])), (low + high) / 2
        under = np.linalg.norm(seen[:, :2] - middle[:2], axis=1) < HUB * size
        best = Grip(size, np.array([*middle[:2], float(seen[under, 2].max(initial=low[2])) + .02 * size]), AROUND / 4, None, turn, np.inf, 0.0)
    return best._replace(angles=closed(cloud @ best.turn.T, best.size, best.at, best.yaw, 1.4))


def shown(sides):
    """The ways to hang a thing with these three sides, as groups of 3 x 3 turns, the best first. What's long hangs from either end with its broad side toward us, like a fish that somebody has
    caught. What lies flat hangs from its edge with its upper side toward us, like a picture. Everything else stays upright. All of them are turned a little, so that they have depth."""
    x, y, z = np.eye(3)
    order = np.argsort(sides)
    long, middling, short = (np.eye(3)[i] for i in order[::-1])

    def seen(up, toward_us, yaw):
        """Turned so that the direction `up` of its own is up, and that one looks at us, but for so many degrees round."""
        return turns(math.radians(yaw))[0].astype(float) @ np.stack([np.cross(z, -y), -y, z], 1) @ np.stack([np.cross(up, toward_us), toward_us, up], 1).T

    aside = 22 + 38 * float(np.clip((sides[1] / sides[0] - 1.2) / 1.6, 0, 1))  # what's longer than it's wide is seen more from its side
    upright, by_an_end = [seen(z, -y, -aside)], [seen(end, short, -18) for end in (long, -long)]
    from_its_edge = [seen(y, z, -14)]
    if order[2] != 2 and sides[order[2]] > 3.6 * sides[order[1]]:
        return [by_an_end, upright]
    if order[0] == 2 and sides[2] < .16 * sides[order[1]]:
        return [from_its_edge, upright]
    return [upright, from_its_edge, by_an_end]


def _searched(cloud, turn):
    """The best grip on a thing that is turned like that: first in large steps, then in small ones round the best few."""
    middle, low, high = cloud.mean(0), cloud.min(0), cloud.max(0)
    span = float((high - low).max())
    grips = []
    for far in (0.0, .06, .14):
        for a in np.arange(8 if far else 1) / 8 * AROUND:
            grips += _tried(cloud, middle, low, span, turn, middle[:2] + far * span * np.array([math.cos(a), math.sin(a)]), np.arange(8) / 8 * AROUND / 3, SIZES)
    for step in (1.0, .35):
        for one in [grips[i] for i in ties.highest_first([one.score for one in grips])[:3]] if grips else ():
            for x, y in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                grips += _tried(cloud, middle, low, span, turn, one.at[:2] + .03 * step * span * np.array([x, y]), one.yaw + np.array([-1, 0, 1]) * .13 * step, one.size / span * (1 + np.array([-1, 0, 1]) * .06 * step))
    return ties.best(grips, key=lambda one: one.score) if grips else None


def _tried(cloud, middle, low, span, turn, spot, yaws, sizes):
    """What comes of a claw that comes down at one spot, turned like each of these and of each of these sizes."""
    grips, off = [], np.linalg.norm(cloud[:, :2] - spot, axis=1)
    top_ = float(cloud[:, 2].max())
    askew = math.degrees(math.atan2(float(np.linalg.norm(spot - middle[:2])), max(top_ - float(middle[2]), .15 * span)))  # how far it swings aside when it's taken there
    for yaw in yaws:
        rows, before_it = [before(cloud, spot, way, BROAD * .35 * span) for way in ways(yaw)], float(-ways(yaw)[:, 1].min())  # 1 where a prong stands right before it
        for size in np.asarray(sizes) * span:
            under = off < HUB * size
            if not under.any():
                continue
            top = float(cloud[under, 2].max()) + .012 * span
            lies = [(near, top - high) for near, high in rows]
            opened = next((angle for angle in (OPEN, OPEN * .8, OPEN * .6) if all(clear(near, below, size, angle) for near, below in lies)), None)
            if opened is None:
                continue
            angles = np.array([closes(near, below, size) for near, below in lies])
            if angles.max() > opened - .02:
                continue  # it's too wide for this claw
            touches, angles = angles > 0, np.maximum(angles, 0)
            falls = float(np.sort([_stops(near, below, size, angle) for (near, below), angle in zip(lies, angles)])[1])
            held = math.exp(-falls / .10) if np.isfinite(falls) else touches.all() * (.42 if angles.max() < math.radians(20) else .10)  # three tips can pinch what's thin, and the rest just so
            if held < .05:
                continue
            tips = top - _reach[-1] * np.cos(_angle[-1] + angles) * size
            hangs = float(np.clip((tips.mean() - low[2]) / span, -.3, .45))  # how much of it hangs out below
            score = held - .30 * size / span + .35 * hangs - .012 * askew - .28 * max(before_it - .5, 0) - .15 * float(np.ptp(angles)) / OPEN
            grips.append(Grip(size, np.array([*spot, top]), float(yaw), angles, turn, falls, score))
    return grips


def _stops(near, below, size, angle):
    """How far a thing drops until this prong, which stays where it is, is in its way."""
    needs = closes(near[None], below[None] + DROPS[:, None] * size, size)
    stopped = np.flatnonzero(needs > angle + .03)
    return float(DROPS[stopped[0]]) if len(stopped) else np.inf


def cloud(points, faces, many, dice):
    """Spots strewn evenly over a surface of triangles, and with them the farthest of its corners, so that nothing that sticks out is missed."""
    a, b, c = (points[faces[:, i]] for i in range(3))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    which = np.searchsorted(np.cumsum(area), dice.random(many) * area.sum()).clip(0, len(area) - 1)
    u, v = dice.random((2, many, 1))
    over = (u + v > 1)
    u, v = np.where(over, 1 - u, u), np.where(over, 1 - v, v)
    spots = a[which] + u * (b[which] - a[which]) + v * (c[which] - a[which])
    seen = points[np.unique(faces)]  # and not those that no triangle has
    return np.concatenate([spots, seen[np.unique([seen[:, axis].argmin() for axis in range(3)] + [seen[:, axis].argmax() for axis in range(3)])]])


def prong(sides=10):
    """One prong of a claw of size 1 that points along x, closed, with its hinge where it hangs. Notes: 'along' from its hinge to its tip, and 'tip' for the rubber on that."""
    path = np.column_stack([_bent[:, 0], 0 * _bent[:, 0], _bent[:, 1]])
    along = np.linspace(0, 1, len(path))
    bar = tube(path, 1.0, sides)
    ring = np.repeat(np.arange(len(path)), sides)
    off = bar.points - path[ring]
    wide = BROAD / 2 * (1 - .30 * along) * np.sqrt(np.clip((1 - along) / .02, .05, 1))
    thick = THICK * np.sqrt(np.clip((1 - along) / .02, .05, 1))
    across = off[:, 1:2] * [[0, 1, 0]]
    points = path[ring] + across * wide[ring][:, None] + (off - across) * thick[ring][:, None]
    return Shape(points, bar.faces, dict(along=np.repeat(along, sides), tip=np.repeat((along > .90).astype(float), sides)))
