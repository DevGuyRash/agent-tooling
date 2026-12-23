"""Plays rounds at the claw machine with things of awkward forms, as numbers only, and tells how each went. Runs inside Blender, since it makes the shapes. With --print it plays one, and prints a
number that stands for every place and turn in it."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "game-assets" / "scripts"))

from worlds import grip, rounds  # noqa: E402
from worlds.shape import ball, block, joined, tube  # noqa: E402

ROOM = rounds.Room(1.0, 0.55, 1.8, (-0.30, 0.10, 0.57), 1.69)
BEST = -0.20, -0.20, 1.0
THINGS = {  # each about 0.8 m large, as the machine makes everything
    "a person": block((0.31, 0.21, 0.92)), "a train": block((0.14, 0.92, 0.18)), "a plate": block((0.74, 0.74, 0.015)), "a pole": block((0.016, 0.016, 0.92)), "a ball": ball(0.37, 32, 20),
    "a table": joined(block((0.72, 0.52, 0.05)), *(block((0.05, 0.05, 0.5)).moved((x * 0.31, y * 0.21, -0.25)) for x in (-1, 1) for y in (-1, 1))),
    "a cube": block((0.74, 0.74, 0.74)), "an L": joined(block((0.12, 0.12, 0.80)), block((0.60, 0.12, 0.12)).moved((0.30, 0, -0.34))),
    "an arch": joined(block((0.80, 0.15, 0.15)).moved((0, 0, 0.35)), *(block((0.15, 0.15, 0.70)).moved((x * 0.32, 0, 0)) for x in (-1, 1))),
    "somebody with a sword raised": joined(block((0.30, 0.22, 0.62)).moved((0, 0, -0.12)), block((0.20, 0.06, 0.06)).moved((-0.20, 0, 0.10)), block((0.04, 0.02, 0.60)).moved((-0.28, 0, 0.28))).moved((0, 0, 0), None, 0.86),
    "a hoop": tube([(0.36 * np.cos(a), 0, 0.36 * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 49)], 0.03, 10),
}


def heap():
    """Balls in rows, one to a toy, that lie flat in front and rise toward the back."""
    dice = np.random.default_rng(4)
    at = np.array([(x, y, z) for y, z, first in ((-0.42, 0.14, -0.12), (-0.20, 0.16, -0.12), (0.02, 0.17, -0.12), (0.24, 0.24, -0.85), (0.43, 0.42, -0.85)) for x in np.arange(first, 0.9, 0.24)])
    at = at + dice.uniform(-0.02, 0.02, at.shape)
    return at[:, None] + [[0, 0, 0], [0, 0, 0.12]], np.tile([0.125, 0.10], (len(at), 1))


def played(shape, wins, frames=384, seed=0):
    faces = np.concatenate([rows[:, [0, i, i + 1]] for rows, _ in shape.faces for i in range(1, rows.shape[1] - 1)])
    cloud = grip.cloud(np.asarray(shape.points, float), faces, 16000, np.random.default_rng(1))
    cloud -= (cloud.min(0) + cloud.max(0)) / 2
    held = grip.found(cloud)
    hangs = cloud @ held.turn.T
    own = (hangs.min(0) + hangs.max(0)) / 2
    return rounds.Round(hangs - own, held._replace(at=held.at - own), heap(), ROOM, BEST, wins, frames, np.random.default_rng(seed)), held


def told(name, wins):
    one, held = played(THINGS[name], wins)
    seen = one.size > 0.999
    spots = np.einsum("nij,kj->nki", one.turn, one.some[::12]) * one.size[:, None, None] + one.at[:, None]
    wide, deep = np.abs(spots[seen][..., 0]).max(), np.abs(spots[seen][..., 1]).max()
    moves = np.linalg.norm(np.diff(one.at, axis=0, append=one.at[:1]), axis=1)
    over = lambda some: float(((some[:, 0] < ROOM.chute[0]) & (some[:, 1] < ROOM.chute[1])).mean())
    rests, lowest = spots[-1], spots[..., 2].min(1)
    out = dict(thing=name, wins=wins, held=float(held.drops) if np.isfinite(held.drops) else None, wide=float(wide), deep=float(deep), ends=float(moves[-1]), fastest=float(moves[seen & np.roll(seen, -1)].max()),
               still=float(moves[-6:].max()), best=[float(v) for v in one.at[int(np.abs(one.now - one.moment).argmin())]], rests=[float(v) for v in one.at[-1]], over=over(rests), lowest=float(rests[:, 2].min()),
               gives=float(np.linalg.norm(one.moved[..., :3], axis=2).max()), sways=sways(one), highest=float(spots[: round((rounds.SLIPS + 5) * 24)][..., 2].max()), grips=grips(one))
    falls = one.at[round((rounds.SLIPS + 2.6) * 24) :, 2]  # from when it's about to tip over
    out["flies"] = float(falls.max() - falls[0]) if not wins else 0.0
    if wins:
        lands = round(one.won * 24)
        lies = slice(lands, lands + 24)  # for a second
        out |= dict(won=float(one.won), inside=min(over(some) for some in spots[lies]), floor=[float(lowest[lies].min()), float(lowest[lies].max())], drops=list(map(float, one.drops)))
    return out


def grips(one):
    """How much of the thing is between the prongs once those have closed."""
    i = round(rounds.TUGS * 24)
    from_ = (one.some @ one.turn[i].T + one.at[i] - one.hub[i]) @ one.way[i] / one.held.size
    return float(((np.linalg.norm(from_[:, :2], axis=1) < 0.55) & (from_[:, 2] > -1.0)).mean())


def sways(one):
    """How fast it leans to and fro on the rim at most, in degrees a second: from when it has settled there until it's let go."""
    lean = np.degrees(np.arctan2(one.turn[:, 0, 2], one.turn[:, 2, 2]))
    begins, ends = round((rounds.SLIPS + 0.45) * 24), round((rounds.SLIPS + 2.7) * 24)
    return float(np.abs(np.diff(lean[begins:ends])).max() * 24)


if "--print" in sys.argv:
    one = played(THINGS["a table"], True)[0]
    print("PRINT " + hashlib.sha256(b"".join(getattr(one, name).tobytes() for name in ("at", "turn", "size", "moved", "hub", "way", "angles", "trolley"))).hexdigest(), flush=True)
    sys.exit()


for name in THINGS:
    for wins in (False, True):
        print("ROUND " + json.dumps(told(name, wins)), flush=True)
once, again = (played(THINGS["a table"], False)[0] for _ in range(2))
other, few = played(THINGS["a table"], False, seed=1)[0], played(THINGS["a table"], True, frames=6)[0]
print("SAME " + json.dumps(dict(same=bool(np.array_equal(once.at, again.at) and np.array_equal(once.moved, again.moved)), other=float(np.abs(once.at - other.at).max()), few=len(few.at), sound=bool(np.isfinite(few.at).all()))), flush=True)
