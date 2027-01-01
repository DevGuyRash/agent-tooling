"""Play the finished file beside the original and find what doesn't come along. Pictures of both at rest can't show an eye that stays behind when the head turns."""
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from mathutils.bvhtree import BVHTree

import measure
import scene

SHARES = (0., .25, .5, .8)      # how far into each movement to look
SPOTS = 4000


def _pairs(mine, theirs):
    """Which movement of the game file is which in the original. With one on each side it's clear whatever they're called."""
    if len(mine) == len(theirs) == 1:
        return [(*mine, *theirs)]
    known = {t.lower(): t for t in theirs}
    return [(m, known[m.lower()]) for m in mine if m.lower() in known]


def _same(parts, now):
    """The corners of these parts at another moment, one set of triangles after the other. A part that's gone by then, or has other faces, has no place: nan."""
    by = {}
    for p in now:
        by.setdefault(p.name, []).append(p)
    out, odd = [], set()
    for p in parts:
        q = by[p.name].pop(0) if by.get(p.name) else None
        if q and len(q.corners) == len(p.corners):
            out.append(q.points[q.corners])
        else:
            odd.add(p.name)
            out.append(np.full((len(p.corners), 3, 3), np.nan))
    return np.concatenate(out), odd


def _off(pose, now):
    """How far each of these spots is from the nearest surface."""
    count = np.cumsum([0] + [len(p.points) for p in now])
    tree = BVHTree.FromPolygons(np.concatenate([p.points for p in now]).tolist(), np.concatenate([p.corners + n for p, n in zip(now, count)]).tolist())
    return [np.nan if p[0] != p[0] else tree.find_nearest(p)[3] for p in pose.tolist()]


def played(original, made, names):
    """What the game file loses in motion. names: the objects of the original that should be in it. Returns
    gone, movements that aren't in it. paced, [(movement, seconds it lasted, seconds it lasts now)] where that's another length. behind, [(movement, seconds, part, metres off)], the worst first. changing, parts that gain or lose faces as they move.
    compared, how many movements were. apart, the game file's movements, if the original plays everything at once and these can't be told apart in it."""
    def collect():
        return [p for p in measure.collect() if p.owner.name in names]
    was = scene.Subject(Path(original), guess=False).clips
    parts = collect()
    of = np.repeat(np.arange(len(parts)), [len(p.corners) for p in parts])
    edges = np.concatenate([p.points[p.corners] for p in parts])
    area = np.linalg.norm(np.cross(edges[:, 1] - edges[:, 0], edges[:, 2] - edges[:, 0]), axis=1)
    area[np.bincount(of, area)[of] < 1e-20] = 1             # it has no size yet, and grows
    weight = area / np.bincount(of, area)[of]               # as many spots on an eye as on the body around it
    rng, largest = np.random.default_rng(1), np.lexsort((area, of))[np.cumsum(np.bincount(of)) - 1]
    pick = np.r_[rng.choice(len(of), SPOTS, p=weight / weight.sum()), largest]         # and none without any
    where = rng.dirichlet((1, 1, 1), len(pick))
    near, called, poses, changing = .02 * np.linalg.norm(np.subtract(*measure.bounds(parts))), [p.name for p in parts], {}, set()
    for name in was.entries:
        start, end = was.span(name)
        was.play(name)
        for s in SHARES:
            was.seek(start + (end - start) * s)
            corners, odd = _same(parts, collect())
            changing |= odd
            poses[name, (end - start) * s / measure.fps()] = np.einsum("ij,ijk->ik", where, corners[pick])
    entries, lasted = list(was.entries), {name: float(np.subtract(*was.span(name)[::-1])) / measure.fps() for name in was.entries}

    made = scene.Subject(Path(made), guess=False).clips
    pairs = _pairs(entries, list(made.entries))
    whole = "Timeline" in entries and not pairs and bool(made.entries)
    out = SimpleNamespace(gone=[n for n in entries if n not in dict(pairs) and not whole], changing=sorted(changing), apart=list(made.entries) if whole else [], compared=0, behind=[], paced=[])
    moments, off = [], []
    for name, theirs in pairs:
        start, end = made.span(theirs)
        if name != "Timeline" and abs((end - start) / measure.fps() - lasted[name]) > .002 + .002 * lasted[name]:      # a scene goes on for as long as it likes
            out.paced.append((name, lasted[name], (end - start) / measure.fps()))
        made.play(theirs)
        for (other, at), pose in poses.items():
            if other == name:
                frame, rows = at * measure.fps(), []
                for then in [min(frame, end - start)] + [(frame + 1e-3) % max(end - start, 1)] * (frame > end - start - 1e-3):      # past its end a game holds it, or plays it again
                    made.seek(start + then)
                    rows.append(_off(pose, measure.collect()))
                moments.append((name, at))
                off.append(min(rows, key=np.nansum))
    if not moments:
        return out
    off = np.array(off)
    out.compared = len({name for (name, at), row in zip(moments, off) if at and not np.isnan(row).all()})
    for k, part in enumerate(called):
        mine = off[:, of[pick] == k]
        when = np.flatnonzero(~np.isnan(mine).any(1))
        if not mine.size or not len(when):
            continue
        least = mine[when].min(0)
        here = least < near                                 # the rest of it was never meant to come, or nobody can see it
        far = mine[when][:, here] - least[here] if here.any() else mine[when]       # unless none of it is ever where it was
        share = (far > near).mean(1)
        if share.max() > .2:
            i = int(np.where(share > .2, np.median(far, 1), 0).argmax())
            out.behind.append((*moments[when[i]], part, float(np.median(far[i][far[i] > near]))))
    out.behind.sort(key=lambda f: -f[3])
    return out
