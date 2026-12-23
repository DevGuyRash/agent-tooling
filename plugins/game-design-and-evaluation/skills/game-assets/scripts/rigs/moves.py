"""Where the camera, the lamps and the model are at every moment of a film. Plain numbers, without Blender.

Every movement is a loop. It's worked out from how far round the loop each picture is, and the end of the way round is its beginning, so it
closes without a jump whatever length it's given. How often it goes round follows from the length, which keeps its pace.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import math
from typing import Callable

import numpy as np

from ties import even, highest_first

from . import framing
from .framing import Shot
from .repertoire import times


@dataclass
class Track:
    """One entry for every picture of a film."""

    at: np.ndarray  # where the camera is, in metres
    turn: np.ndarray  # its right, its up and the way back from what it looks at, as columns
    lens: np.ndarray  # millimetres
    focus: np.ndarray  # metres to what's sharp
    open: np.ndarray  # how much of the rest melts away, 0 to 1
    model: np.ndarray  # degrees the model has turned on the spot, toward its own left
    lamps: np.ndarray  # degrees the lamps have gone round it
    power: np.ndarray  # a factor for every lamp
    lights: np.ndarray  # how much of each light is on, where a set-up goes through several
    shift: np.ndarray  # how far the picture is slid to the right and up, as shares of its longer side
    torch: np.ndarray  # how many metres away a lamp that the camera carries makes white paper about white. 0 where it carries none
    seconds: float = 0.0  # how long all of it takes
    cuts: tuple = ()  # the pictures, counted from 0, before which the camera jumps from one place to the next
    lanterns: "np.ndarray | None" = None  # lamps inside the model, as viewing.lanterns() gives them. They're on while the camera carries its own

    @classmethod
    def blank(cls, n, lamps, lights, seconds=0.0, cuts=()):
        """So many pictures with every lamp as it is and the first light on, and nothing else told yet."""
        wide = dict(at=(3,), turn=(3, 3), power=(lamps,), lights=(lights,), shift=(2,))
        track = cls(**{name: np.zeros((n, *wide.get(name, ()))) for name in PICTURES}, seconds=seconds, cuts=cuts)
        track.power[:], track.lights[:, 0] = 1, 1
        return track

    def __len__(self):
        return len(self.at)

    def with_cuts(self):
        """The same with two pictures more at every cut, half way between those on either side, where each would go on. And when each picture is, counted
        from the first. So what moves is blurred as anywhere else there, and nothing is seen of the jump."""
        if not self.cuts:
            return self, list(range(len(self)))
        when = np.arange(len(self), dtype=float)
        edges, extra, ats = (0, *self.cuts, len(self)), {name: [] for name in PICTURES}, []
        for before, cut, after in zip(edges, edges[1:], edges[2:]):
            for here, other, at in ((cut - 1, max(cut - 2, before), cut - 0.5 - 1 / 64), (cut, min(cut + 1, after - 1), cut - 0.5 + 1 / 64)):
                ats.append(at)
                for name in PICTURES:
                    values = getattr(self, name)
                    extra[name].append(values[here] + 0.5 * (values[here] - values[other]))
        order = np.argsort(np.concatenate([when, ats]), kind="stable")
        whole = {name: np.concatenate([getattr(self, name), extra[name]])[order] for name in PICTURES}
        for i in np.flatnonzero(order >= len(self)):
            whole["turn"][i] = np.linalg.qr(whole["turn"][i])[0] * np.sign(np.diag(np.linalg.qr(whole["turn"][i])[1]))
        whole["power"], whole["lights"], whole["open"] = (np.clip(whole[name], 0, None) for name in ("power", "lights", "open"))
        return replace(self, **whole), np.concatenate([when, ats])[order].tolist()

    @property
    def eyes(self):
        """The camera in every picture."""
        return [framing.Eye(*one) for one in zip(self.at, self.turn, self.lens.tolist(), self.focus.tolist(), map(tuple, self.shift.tolist()))]


PICTURES = "at", "turn", "lens", "focus", "open", "model", "lamps", "power", "lights", "shift", "torch"  # what a track tells of every picture


@dataclass
class Stage:
    """What a movement has to know about what it moves round."""

    points: np.ndarray  # some of the model's surface, to keep the camera off it
    middle: np.ndarray
    floor: float
    lamps: tuple  # of the set-up, by all its lights one after the other
    lights: int
    arc: float  # how many degrees a camera may go round the model, all of them in an empty room and fewer where something stands behind it
    ring: float  # and how many the lamps may, which take what stands on the stage with them
    shape: tuple  # of the picture
    shoot: Callable[[str], Shot]  # the first view of a camera by its name, for a movement that needs one the set-up doesn't have

    @property
    def size(self):
        return float(np.linalg.norm(np.ptp(self.points, axis=0)))

    @property
    def lowest(self):
        """The nearest a camera may come to the floor."""
        return self.floor + 0.012 * self.size


def shares(n, times=1):
    """How far round each picture is, in turns of a circle. After the last one comes the first again."""
    return times * np.arange(n) / n


def ease(t):
    """From 0 to 1, starting and stopping so gently that neither can be seen."""
    t = np.clip(t, 0, 1)
    return t * t * t * (t * (6 * t - 15) + 10)


def glide(t, soft=0.15):
    """The same at an even pace, which only the first and the last part of the way is given up for, so that nothing on the way is rushed past."""
    t = np.clip(t, 0, 1)
    return np.where(t < soft, t * t / (2 * soft), np.where(t > 1 - soft, 1 - soft - (1 - t) ** 2 / (2 * soft), t - soft / 2)) / (1 - soft)


# --- the pieces movements are made of ----------------------------------------------------------------------------------------------------


def held(shot, n, stage):
    """The camera of one view for so many pictures, with every lamp as it is and the first light on."""
    track = Track.blank(n, len(stage.lamps), stage.lights)
    track.at[:] = shot.eye.at + (0 if shot.follows is None else shot.follows)
    track.turn[:], track.lens[:], track.shift[:], track.focus[:], track.open[:] = shot.eye.turn, shot.eye.lens, shot.eye.shift, shot.focus, shot.open
    return track


def flown(stops, place, stage, around=0.0, up=0.0, near=1.0):
    """A camera on its way between views. place: where it is at each picture, as 0 at the first stop, 1.5 half way from the second to the third
    and, past the last one, back toward the first. around, up and near swing it off its way and change how far it stays.
    On a way with several stops the lamps come along, so that each of them is lit as well as the first."""
    n, many = len(place), len(stops)
    around, up, near = (np.broadcast_to(np.asarray(value, float), n) for value in (around, up, near))
    here = np.floor(place).astype(int) % many
    k, after = place - np.floor(place), (here + 1) % many

    def mix(values, share=k):
        values = np.asarray(values, float)
        share = share.reshape(-1, *[1] * (values.ndim - 1))
        return values[here] * (1 - share) + values[after] * share

    # It comes nearer by the same share in every moment, so most of the way is behind it early on. What it looks at has to keep up with that, or
    # it would arrive before it has turned to what it's there for.
    straight, lenses = (np.exp(mix(np.log(values))) for values in ([stop.eye.far for stop in stops], [stop.eye.lens for stop in stops]))
    sees = np.array([stop.eye.far / stop.eye.lens for stop in stops])  # as wide as its picture is there, but for a factor
    gone = sees[after] - sees[here]
    come = np.where(np.abs(gone) > 1e-6 * sees[here], (straight / lenses - sees[here]) / np.where(gone == 0, 1, gone), k)

    turns = np.array([stop.around for stop in stops])
    step = (turns[after] - turns[here] + 180) % 360 - 180  # the short way round
    swung = np.stack([np.zeros((n, 2)) if stop.swings is None else stop.swings for stop in stops])  # a part that turns away takes the camera round with it
    swung = swung[here, np.arange(n)] * (1 - k[:, None]) + swung[after, np.arange(n)] * k[:, None]
    arounds, ups = turns[here] + step * k + around + swung[:, 0], np.clip(mix([stop.up for stop in stops]) + up + swung[:, 1], -89, 89)
    ways = np.array([framing.toward(a, e) for a, e in zip(arounds, ups)])
    aim = np.stack([stop.aim + (np.zeros((n, 3)) if stop.follows is None else stop.follows) for stop in stops])  # where each stop looks in every picture
    aims = aim[here, np.arange(n)] * (1 - come[:, None]) + aim[after, np.arange(n)] * come[:, None]
    if many == 1 and not stops[0].part:  # a view that isn't aimed at the middle of the model keeps its aim as it swings round it
        c, s = np.cos(np.radians(around)), np.sin(np.radians(around))
        x, y = (aims - stage.middle)[:, 0], (aims - stage.middle)[:, 1]
        aims = np.stack([stage.middle[0] + c * x - s * y, stage.middle[1] + s * x + c * y, aims[:, 2]], 1)
    far = straight * near
    if many > 1:
        far = _clear(aims, ways, far, stage)
    track = held(stops[0], n, stage)
    track.at = aims + ways * far[:, None]
    track.at[:, 2] = np.maximum(track.at[:, 2], np.minimum(stage.lowest, mix([stop.eye.at[2] for stop in stops])))
    track.turn = np.array([framing.axes(a, e, lean) for a, e, lean in zip(arounds, ups, mix([stop.lean for stop in stops]))])
    track.lens = lenses
    track.focus = far - mix([stop.eye.far - stop.focus for stop in stops], come)  # what's sharp lies about where it looks
    track.open, track.shift = mix([stop.open for stop in stops]), mix([stop.eye.shift for stop in stops], come)
    if many > 1:
        track.lamps = np.degrees(np.unwrap(np.radians(turns[here] + step * k - turns[0])))
    return track


def _clear(aims, ways, far, stage, side=0.07, gap=0.14):
    """How far away to stay so that nothing of the model comes between the camera and what it looks at."""
    size = stage.size
    need = np.zeros(len(far))
    for i, (aim, way) in enumerate(zip(aims, ways)):
        local = stage.points - aim
        along = local @ way
        beside = np.linalg.norm(local - along[:, None] * way, axis=1) < side * size
        need[i] = along[beside].max(initial=0.0) + gap * size
    wide = max(3, len(far) // 24)
    need = np.stack([np.roll(need, i) for i in range(-wide, wide + 1)]).max(0)  # it begins to step back before it has to
    need = smoothed(need, wide)
    soft = 0.03 * size
    return np.where(need < far - 8 * soft, far, np.logaddexp(far / soft, need / soft) * soft)  # the larger of the two, without a corner where they cross


def smoothed(values, wide):
    """Values round a loop, averaged with their neighbours on either side."""
    bell = np.hanning(2 * wide + 3)[1:-1]
    return sum(weight * np.roll(values, i, 0) for weight, i in zip(bell, range(-wide, wide + 1))) / bell.sum()


def stopping(n, many, hold):
    """Where a camera is that goes round so many stops and stays at each for this share of the time."""
    u = shares(n, many)
    return np.floor(u) + ease((u % 1 - hold) / (1 - hold))


# --- the movements -----------------------------------------------------------------------------------------------------------------------
# Each takes the views of its set-up, how many pictures to make, the stage and how many seconds they last.


def still(shots, n, stage, seconds):
    return held(shots[0], n, stage)


def turn(shots, n, stage, seconds):
    track = held(shots[0], n, stage)
    track.model = 360 * shares(n, times(seconds, 12))
    return track


def orbit(shots, n, stage, seconds):
    t = shares(n, times(seconds, 16))
    return flown(shots[:1], np.zeros(n), stage, around=360 * t if stage.arc >= 360 else 0.45 * stage.arc * np.sin(2 * np.pi * t))


def sway(shots, n, stage, seconds):
    t = 2 * np.pi * shares(n, times(seconds, 7))
    return flown(shots[:1], np.zeros(n), stage, around=24 * np.sin(t), up=2.5 * np.sin(2 * t + 0.6))


def drift(shots, n, stage, seconds):
    t = 2 * np.pi * shares(n, times(seconds, 14))
    return flown(shots[:1], np.zeros(n), stage, around=13 * np.sin(t), up=2.5 * np.sin(t + 1.1), near=1 - 0.045 * (1 - np.cos(t)))


def show(shots, n, stage, seconds):
    again = times(seconds, 18)
    t = shares(n, again) % 1
    there = ease((t - 0.52) / 0.14) * (1 - ease((t - 0.83) / 0.16))  # one look all round, then up to it, and back in time for the next
    track = flown([shots[0], stage.shoot("face")], np.minimum(there, 1 - 1e-9), stage, around=4 * np.sin(2 * np.pi * shares(n, again)))
    track.model = 360 * (np.floor(shares(n, again)) + glide(t / 0.54))
    return track


def push(shots, n, stage, seconds):
    again = times(seconds, 14)
    t = 2 * np.pi * shares(n, again)
    return flown([shots[0], stage.shoot("face")], stopping(n, 2 * again, 0.25) % 2, stage, around=4 * np.sin(t))


def rise(shots, n, stage, seconds):
    t = 2 * np.pi * shares(n, times(seconds, 16))
    return flown([shots[0], stage.shoot("above")], (1 - np.cos(t)) / 2 * (1 - 1e-9), stage, around=26 * np.sin(t))


def tour(shots, n, stage, seconds):
    t = 2 * np.pi * shares(n, times(seconds, 9))
    shots = shots[: max(2, int(seconds / 2.8))]  # as many stops as there's time to look at
    if len(shots) == 1:
        return sway(shots, n, stage, seconds)
    return flown(shots, stopping(n, len(shots), 0.4), stage, around=3 * np.sin(t), up=0.8 * np.sin(t + 1))


def walk(shots, n, stage, seconds):
    """Round it on foot, as near as shows its height, along whatever outline it has. A view that keeps away from things, as a player does, does so here."""
    shot, track = shots[0], held(shots[0], n, stage)
    flat = stage.points[:, :2] - stage.middle[:2]
    tall = float(np.ptp(stage.points[:, 2]))
    lens = shot.eye.lens if shot.near else 24
    away = max(0.7 * tall / framing.half(lens, stage.shape)[1], 0.10 * stage.size, shot.near)  # it looks at the middle of that, so half of it and a little more has to fit in
    round_ = np.linspace(0, 2 * np.pi, 720, endpoint=False) + math.radians(shot.around - 90)
    out = np.stack([np.cos(round_), np.sin(round_)], 1)
    ring = flat[even(flat @ out.T).argmax(0)] + out * away
    ring = np.concatenate([ring, ring[:1]])
    gone = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(ring, axis=0), axis=1))])
    walked = shares(n, times(seconds, 24)) % 1
    if stage.arc < 360:  # there and back along the side that has room
        walked = (0.45 * stage.arc / 360 * np.sin(2 * np.pi * walked)) % 1
    walked = walked * gone[-1]
    at = smoothed(np.stack([np.interp(walked, gone, ring[:, i]) for i in (0, 1)], 1), max(2, n // 40))
    ahead = np.roll(at, -max(1, n // 200), 0) - np.roll(at, max(1, n // 200), 0)
    ahead /= max(np.linalg.norm(ahead, axis=1).max(), 1e-9)  # less where it turns back, so that it looks round slowly there
    # It looks at the nearest place on the line along its middle, and a little to where it's going.
    values, lines = np.linalg.eigh(np.cov(flat.T))
    line = lines[:, 1] * 0.6 * np.sqrt(values[1])
    along = np.clip(at @ line / max(line @ line, 1e-12), -1.4, 1.4)[:, None] * line
    aim = np.concatenate([along + ahead * 0.35 * away, np.zeros((n, 1))], 1) + [*stage.middle[:2], stage.floor + 0.46 * tall]
    height = shot.eye.at[2] if shot.near else stage.floor + max(min(1.62, 0.55 * tall), 0.02 * stage.size)
    track.at = np.concatenate([at + stage.middle[:2], np.full((n, 1), height)], 1)
    back = track.at - aim
    far = np.linalg.norm(back, axis=1)
    arounds, ups = np.degrees(np.arctan2(back[:, 0], -back[:, 1])), np.degrees(np.arcsin(back[:, 2] / far))
    track.turn = np.array([framing.axes(a, e) for a, e in zip(arounds, ups)])
    track.lens[:], track.focus, track.open[:], track.shift[:] = lens, far * 0.8, 0, 0
    return track


def sweep(shots, n, stage, seconds):
    track = held(shots[0], n, stage)
    t = shares(n, times(seconds, 10))
    track.lamps = 360 * t if stage.ring >= 360 else 0.45 * stage.ring * np.sin(2 * np.pi * t)
    return track


def reveal(shots, n, stage, seconds):
    track = drift(shots, n, stage, seconds)
    t = shares(n, times(seconds, 12)) % 1
    behind_first = highest_first([abs(lamp.side) for lamp in stage.lamps])
    for place, lamp in enumerate(behind_first):
        track.power[:, lamp] = ease((t - 0.03 - 0.11 * place) / 0.22) * (1 - ease((t - 0.80 - 0.02 * place) / 0.13))
    return track


def change(shots, n, stage, seconds):
    track = drift(shots, n, stage, seconds)
    place = stopping(n, stage.lights, 0.55)
    here = np.floor(place).astype(int) % stage.lights
    track.lights[:] = 0
    track.lights[np.arange(n), here] = 1 - place % 1
    track.lights[np.arange(n), (here + 1) % stage.lights] += place % 1
    return track


PLAYED = {played.__name__: played for played in (still, turn, orbit, sway, drift, show, push, rise, tour, walk, sweep, reveal, change)}


def flicker(n, seconds, which=0):
    """How bright a flame is at every picture, once round a loop: waves of several lengths that all close together. which: tells one flame from the next."""
    t = 2 * np.pi * np.arange(n) / n
    rng = np.random.default_rng(which)
    waves = sum(strong * np.sin(times(seconds, 1 / often) * t + rng.uniform(0, 2 * np.pi)) for often, strong in ((0.7, 0.10), (1.9, 0.12), (3.7, 0.10), (7.3, 0.07)))
    return np.clip(0.92 + waves, 0.4, 1.4)


BEATS = {"flicker": flicker}


def turned_instead(track, stage, base):
    """The same pictures of the model taken from where there's room: beyond that, it turns on the spot and the camera and the lamps stay before it.
    From one cut to the next it's either all the one or all the other."""
    if stage.arc >= 360:
        return track
    for first, end in zip((0, *track.cuts), (*track.cuts, len(track))):
        part = replace(track, cuts=(), **{name: getattr(track, name)[first:end] for name in PICTURES})
        part = _turned(part, stage, base)
        for name in PICTURES:
            getattr(track, name)[first:end] = getattr(part, name)
    return track


def _turned(track, stage, base):
    back = track.turn[:, :, 2]
    round_ = np.degrees(np.unwrap(np.arctan2(back[:, 0], -back[:, 1]))) - base
    round_ -= 360 * np.round(round_[0] / 360)
    if np.abs(round_).max() <= stage.arc / 2 + 1e-6:
        return track
    c, s, still = np.cos(np.radians(round_)), -np.sin(np.radians(round_)), np.zeros(len(track))
    spins = np.stack([np.stack([c, -s, still], 1), np.stack([s, c, still], 1), np.stack([still, still, still + 1], 1)], 1)
    track.at = np.einsum("nij,nj->ni", spins, track.at - stage.middle) + stage.middle
    track.turn = np.einsum("nij,njk->nik", spins, track.turn)
    track.model, track.lamps = track.model - round_, track.lamps - round_
    return track


def film(name, shots, n, stage, seconds):
    """Every picture of a loop with this movement, and with whatever the lamps do by themselves."""
    track = turned_instead(PLAYED[name](shots, n, stage, seconds), stage, shots[0].around)
    track.seconds = seconds
    return alive(track, stage)


def alive(track, stage):
    """With whatever its lamps do by themselves."""
    for i, lamp in enumerate(stage.lamps):
        if lamp.beat:
            track.power[:, i] *= BEATS[lamp.beat](len(track), track.seconds, i)
    return track


def through(turns, frames):
    """Which turn plays in every picture of a film, and how far through its movement that is, from 0 to 1."""
    begins = np.cumsum([0, *(turn.seconds for turn in turns)])
    at = np.arange(frames) * begins[-1] / frames
    which = np.clip(np.searchsorted(begins, at, "right") - 1, 0, len(turns) - 1)
    far = np.zeros(frames)
    for i, turn in enumerate(turns):
        here = which == i
        gone = np.minimum((at[here] - begins[i]) / turn.once, turn.times * (turn.end - turn.begin))
        share = np.where(gone >= turn.times * (turn.end - turn.begin), turn.end, turn.begin + gone % max(turn.end - turn.begin, 1e-9))
        far[here] = 1 - share if turn.back else share
    return which, far
