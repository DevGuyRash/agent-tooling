"""Play the finished file beside the original and find what doesn't come along. Pictures of both at rest can't show an eye that stays behind when the head turns."""
from pathlib import Path

import numpy as np
from mathutils.bvhtree import BVHTree

import measure
import scene

SHARES = (.25, .5, .8)      # how far into each movement to look
SPOTS = 4000


def _pairs(mine, theirs):
    """Which movement of the game file is which in the original. With one on each side it's clear whatever they're called."""
    if len(mine) == len(theirs) == 1:
        return [(*mine, *theirs)]
    known = {t.lower(): t for t in theirs}
    return [(m, known[m.lower()]) for m in mine if m.lower() in known]


def _moments(clips, names):
    """Each movement at a few moments, as (its name, seconds into it, every part there)."""
    for name in names:
        start, end = clips.span(name)
        clips.play(name)
        for share in SHARES:
            clips.seek(start + (end - start) * share)
            yield name, (end - start) * share / measure.fps(), measure.collect()


def played(original, made):
    """What the game file loses in motion: movements that aren't in it, and [(movement, seconds, part, how far it's off)], the worst first, with how many movements were compared."""
    was = scene.Subject(Path(original))
    parts, names = was.parts, list(was.clips.entries)
    of = np.repeat(np.arange(len(parts)), [len(p.corners) for p in parts])
    edges = np.concatenate([p.points[p.corners] for p in parts])
    area = np.linalg.norm(np.cross(edges[:, 1] - edges[:, 0], edges[:, 2] - edges[:, 0]), axis=1)
    rng, share = np.random.default_rng(1), np.zeros(len(parts))
    np.add.at(share, of, area)
    weight = area / np.maximum(share[of], 1e-30)            # as many spots on an eye as on the body around it
    pick, where = rng.choice(len(of), SPOTS, p=weight / weight.sum()), rng.dirichlet((1, 1, 1), SPOTS)
    spots = lambda ps: np.einsum("ij,ijk->ik", where, np.concatenate([p.points[p.corners] for p in ps])[pick])
    rest, poses = spots(parts), {}
    for name, at, now in _moments(was.clips, names):
        if [len(p.corners) for p in now] == [len(p.corners) for p in parts]:
            poses[name, round(at, 3)] = spots(now)
    size, called = was.size, [p.name for p in parts]

    made = scene.Subject(Path(made))
    pairs = _pairs(names, list(made.clips.entries))
    gone = [n for n in names if n not in dict(pairs) and not (n == "Timeline" and made.clips.entries)]     # the whole scene playing at once has no name to look for

    def off(spots_, ps):
        count = np.cumsum([0] + [len(p.points) for p in ps])
        tree = BVHTree.FromPolygons(np.concatenate([p.points for p in ps]).tolist(), np.concatenate([p.corners + n for p, n in zip(ps, count)]).tolist())
        return np.array([tree.find_nearest(p)[3] for p in spots_.tolist()])
    still = off(rest, made.parts)
    here = still < .02 * size               # the rest was never meant to come, or nobody can see it
    found = []
    for name, theirs in pairs:
        start, end = made.clips.span(theirs)
        made.clips.play(theirs)
        for (other, at), pose in poses.items():
            if other == name:
                made.clips.seek(min(end, start + at * measure.fps()))
                far = np.where(here, off(pose, measure.collect()) - still, 0)
                for k in np.unique(of[pick][far > .02 * size]):
                    mine = (of[pick] == k) & here
                    if (far[mine] > .02 * size).mean() > .2:
                        found.append((name, at, called[k], float(np.median(far[mine & (far > .02 * size)]))))
    worst = {}
    for f in sorted(found, key=lambda f: -f[3]):
        worst.setdefault(f[2], f)
    return gone, list(worst.values()), len(pairs)
