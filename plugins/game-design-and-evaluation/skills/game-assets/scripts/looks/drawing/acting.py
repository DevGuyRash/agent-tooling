"""Finds in each movement the moment that tells it, and where to look then. Runs inside Blender."""
import numpy as np


def acting(opened):
    """For each movement the moment when it's farthest from how it begins, and the box that holds what moves most by then, in metres from the middle of its floor. Where that's most of
    the model, it's the whole of it."""
    out = {}
    for clip in opened.clips.entries:
        begins, best = None, (-1.0, 0.0, None, None)
        for share in np.linspace(0, 1, 13):
            opened.pose(clip, float(share))
            points = opened.points()
            begins = points if begins is None else begins
            if len(points) != len(begins):  # something comes or goes, so nobody can tell which point became which
                break
            gone = np.linalg.norm(points - begins, axis=1)
            if gone.mean() > best[0] + 1e-7 * abs(best[0]):  # of two moments that are as far from it the first
                best = float(gone.mean()), float(share), points, gone
        _, at, points, gone = best
        most = points[gone >= 0.6 * gone.max()] if points is not None and gone.max() > 0 else begins
        low, high = np.percentile(most, 2, axis=0), np.percentile(most, 98, axis=0)
        whole = float((high - low).max()) > 0.42 * float(np.ptp(begins, axis=0).max())
        out[clip] = dict(at=at, whole=whole, box=[low.tolist(), high.tolist()])
    opened.pose()
    return out
