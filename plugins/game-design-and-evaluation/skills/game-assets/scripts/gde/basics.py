"""Small things the others share: noise, and which points hang together."""
import numpy as np


def _hash(ix, iy, iz, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263
         + iz.astype(np.int64) * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 16)) * 2246822519) & 0xFFFFFFFF
    return (h ^ (h >> 15)) & 0xFFFFFFFF


def noise(P, size=1.0, seed=0):
    """Smooth noise, about -1..1, with blobs `size` metres across. `size` may be (x,y,z) to stretch it."""
    Q = np.asarray(P, float) / np.asarray(size, float)
    I = np.floor(Q)
    f = Q - I
    u = f * f * f * (f * (f * 6 - 15) + 10)
    I = I.astype(np.int64)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                h = _hash(I[:, 0] + dx, I[:, 1] + dy, I[:, 2] + dz, seed)
                g = (h & 1023) / 511.5 - 1, ((h >> 10) & 1023) / 511.5 - 1, ((h >> 20) & 1023) / 511.5 - 1
                d = g[0] * (f[:, 0] - dx) + g[1] * (f[:, 1] - dy) + g[2] * (f[:, 2] - dz)
                w = ((u[:, 0] if dx else 1 - u[:, 0]) * (u[:, 1] if dy else 1 - u[:, 1])
                     * (u[:, 2] if dz else 1 - u[:, 2]))
                out = out + w * d
    return out * 1.5


def islands(n, F):
    """A number for each point: which separate piece it belongs to."""
    lab = np.arange(n)
    a, b = np.concatenate([F[:, i] for i in range(F.shape[1])]), np.concatenate([F[:, (i + 1) % F.shape[1]] for i in range(F.shape[1])])
    while True:
        m = np.minimum(lab[a], lab[b])
        new = lab.copy()
        np.minimum.at(new, a, m)
        np.minimum.at(new, b, m)
        new = new[new]
        if (new == lab).all():
            return lab
        lab = new
