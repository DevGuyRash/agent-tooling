"""How a black hole looks: where the light that reaches us from beside it really came from."""
import math

import bpy
import numpy as np

INNER, OUTER = 6.0, 21.0  # where its ring of fire begins and ends, counted as physicists do, in masses of the hole
EDGE = 5.196  # light that would pass it by closer than this never comes back


def bent_light(across=1536, seen_from=80.5, orders=2):
    """For every dot of a picture round a black hole, the spot in the plane of its ring where the light began. The first plate holds light that came the short way, the second
    light that went under the hole before it came to us. Each dot is x and y in masses, and 900 where nothing began.

    Light is followed backwards from us once for every distance at which it could pass the hole. All the rest is turning that one answer round, because a black hole that
    doesn't spin looks the same from everywhere. seen_from: 90 is level with the ring, 0 looks down on it."""
    high = round(across * 0.62)
    dot = 2 * OUTER * 1.06 / across
    x, y = np.meshgrid((np.arange(across) + 0.5 - across / 2) * dot, (high / 2 - np.arange(high) - 0.5) * dot)
    passing = np.hypot(x, y)
    passes, step = np.geomspace(0.5, passing.max() * 1.02, 2400), math.pi / 480
    u, v = np.full(len(passes), 1 / 400.0), 0.0  # 1 over how far from the hole the light is, and how fast that changes as it goes round
    v = np.sqrt(np.maximum(1 / passes**2 - u**2 * (1 - 2 * u), 0))
    way = np.empty((round(480 * orders) + 2, len(passes)), np.float32)
    bend = lambda u: 3 * u * u - u
    for i in range(len(way)):
        way[i] = u
        a, p = v, bend(u)
        b, q = v + step / 2 * p, bend(u + step / 2 * a)
        c, r = v + step / 2 * q, bend(u + step / 2 * b)
        d, s = v + step * r, bend(u + step * c)
        gone = (u > 0.5) | (u < 0)  # fallen in, or away for ever
        u = np.where(gone, u, np.clip(u + step / 6 * (a + 2 * b + 2 * c + d), -1, 1))
        v = np.where(gone, 0, v + step / 6 * (p + 2 * q + 2 * r + s))
    lean = math.radians(seen_from)
    us, side, up = np.array([0, math.sin(lean), math.cos(lean)]), np.array([1.0, 0, 0]), np.array([0, -math.cos(lean), math.sin(lean)])
    round_ = np.arctan2(x, y)[..., None]
    out = np.sin(round_) * side + np.cos(round_) * up
    crossing = np.arctan2(-us[2], out[..., 2])  # how far round the hole the light had gone where it met the plane of the ring
    crossing = np.where(crossing <= 0, crossing + math.pi, crossing)
    column = np.interp(passing, passes, np.arange(len(passes)))
    left = np.minimum(column.astype(int), len(passes) - 2)
    share, plates = column - left, []
    for order in range(orders):
        angle = crossing + order * math.pi
        row = np.minimum(angle / step, len(way) - 1.001)
        top = row.astype(int)
        part = row - top
        u = (way[top, left] * (1 - share) + way[top, left + 1] * share) * (1 - part) + (way[top + 1, left] * (1 - share) + way[top + 1, left + 1] * share) * part
        far = np.where((u > 0.0012) & (u < 0.5), 1 / np.maximum(u, 1e-3), 900.0)
        spot = np.cos(angle)[..., None] * us + np.sin(angle)[..., None] * out
        flat = spot[..., :2] / np.maximum(np.linalg.norm(spot[..., :2], axis=-1, keepdims=True), 1e-9)
        plates.append(flat * far[..., None])
    return plates


def plate(place, name, values):
    """Numbers for every dot as a picture that a material can read."""
    high, wide = values.shape[:2]
    image = place.keep(bpy.data.images.new(name, wide, high, float_buffer=True, is_data=True))
    dots = np.ones((high, wide, 4), np.float32)
    dots[..., : values.shape[2]] = values[::-1]
    image.pixels.foreach_set(dots.ravel())
    image.pack()
    return image


def fire(t, x, y):
    """The ring at a spot in its own plane: threads of burning gas, drawn out by going round, hotter towards the hole and brighter on the side that comes at us.
    Gives back its light, and how much of what's behind it it hides."""
    far = t.max(t.length(t.vec(x, y, 0)), 1.0)
    a, b = x / far, y / far
    threads = 0.0
    for i, (times, low, high) in enumerate(((3, 0.0, 9.0), (2, 9.0, 13.5), (1, 13.5, 99.0))):  # what's nearer goes round faster, and all of it whole times in the loop
        angle = t.circling(times)
        c, s = t.cos(angle), t.sin(angle)
        p, q = a * c + b * s, b * c - a * s
        broad = t.noise(t.vec(p * 1.5, q * 1.5, far * 0.55 + i * 7), 0.55, detail=7, rough=0.60, warp=0.4)
        fine = t.noise(t.vec(p * 1.2, q * 1.2, far * 2.4 + i * 3), 0.36, detail=5, rough=0.62)
        share = t.step(far, low - 1.5, low + 1.5) * (1 - t.step(far, high - 1.5, high + 1.5))
        threads = threads + (broad * 0.60 + fine * 0.40) * share
    body = t.step(threads, 0.32, 0.74) ** 1.5
    there = t.step(far, INNER - 0.05, INNER + 0.8) * t.step(far, OUTER, OUTER * 0.42) ** 0.8
    toward = (t.sqrt(t.max(1 - 3 / far, 0.02)) / (1 - far**-0.5 * a * 0.90)) ** 3.0
    heat = (INNER / far) ** 1.35 * toward
    colour = t.ramp(t.step(heat**0.45, 0.12, 1.45), (0, (0.55, 0.035, 0.004)), (0.22, (0.95, 0.16, 0.018)), (0.45, (1, 0.40, 0.075)), (0.68, (1, 0.70, 0.30)), (0.86, (1, 0.90, 0.70)), (1, (0.92, 0.95, 1)))
    return colour * (there * heat * (body * 7.5 + 0.22)), there * t.step(threads, 0.20, 0.55) * 0.86
