"""Outlines of things everybody knows the size of, to stand beside a model. Each is drawn 1 tall from its foot, and told how tall it really is."""
from functools import lru_cache
import math

# How tall each is in metres, and what's written under it.
KNOWN = {
    "coin": (0.024, "a coin, 2.4 cm"),
    "mug": (0.095, "a mug, 9.5 cm"),
    "bottle": (0.30, "a bottle of wine, 30 cm"),
    "person": (1.75, "a person, 1.75 m"),
}


def smooth(points, steps=8):
    """A closed curve through points."""
    out, n = [], len(points)
    for i in range(n):
        p0, p1, p2, p3 = (points[(i + k) % n] for k in (-1, 0, 1, 2))
        for step in range(steps):
            t = step / steps
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t**3) for a, b, c, d in zip(p0, p1, p2, p3)))
    return out


def round_(x, y, across, high, many=40, backward=False):
    turn = [2 * math.pi * i / many for i in range(many)]
    ring = [(x + across * math.cos(a), y + high * math.sin(a)) for a in turn]
    return ring[::-1] if backward else ring


# Half of somebody standing there in everyday clothes, from the front: from the top of the head down the outside and up the inside of a leg, as (across from the middle, up).
HALF = [
    (0.0, 1.0), (0.0165, 0.9972), (0.0305, 0.9885), (0.0405, 0.974), (0.0450, 0.955), (0.0455, 0.935), (0.0425, 0.915), (0.0355, 0.897), (0.0290, 0.884), (0.0285, 0.868),  # head
    (0.0350, 0.857), (0.0560, 0.848), (0.0810, 0.839), (0.1050, 0.826), (0.1230, 0.806), (0.1350, 0.777), (0.1430, 0.740), (0.1510, 0.690), (0.1580, 0.640), (0.1640, 0.585),  # shoulder and sleeve
    (0.1690, 0.535), (0.1715, 0.497), (0.1760, 0.470), (0.1760, 0.443), (0.1705, 0.418), (0.1610, 0.408), (0.1500, 0.417), (0.1430, 0.437), (0.1365, 0.460), (0.1335, 0.490),  # hand
    (0.1240, 0.540), (0.1150, 0.592), (0.1070, 0.645), (0.1010, 0.690), (0.0985, 0.697), (0.0965, 0.685), (0.0950, 0.645), (0.0945, 0.600), (0.0975, 0.550), (0.1025, 0.505),  # inside of the arm, and the side
    (0.1045, 0.460), (0.1020, 0.400), (0.0965, 0.330), (0.0910, 0.260), (0.0870, 0.180), (0.0835, 0.100), (0.0825, 0.056),  # outside of the leg
    (0.0890, 0.036), (0.0965, 0.018), (0.0960, 0.003), (0.0800, 0.0), (0.0480, 0.0), (0.0370, 0.006), (0.0350, 0.030), (0.0345, 0.062),  # shoe
    (0.0330, 0.140), (0.0295, 0.230), (0.0245, 0.315), (0.0175, 0.390), (0.0090, 0.442), (0.0030, 0.460),  # inside of the leg
]


@lru_cache(maxsize=None)
def outline(name):
    """Its rings, 1 tall and beginning at 0 on the left, and how wide it is."""
    rings = {"person": person, "coin": coin, "mug": mug, "bottle": bottle}[name]()
    every = [point for ring in rings for point in ring]
    left, foot, top = min(x for x, _ in every), min(y for _, y in every), max(y for _, y in every)
    tall = top - foot
    rings = [[((x - left) / tall, (y - foot) / tall) for x, y in ring] for ring in rings]
    return rings, max(x for ring in rings for x, _ in ring)


def person():
    return [smooth(HALF + [(-x, y) for x, y in HALF[:0:-1]])]


def coin():
    return [round_(0, 0, 0.5, 0.5, 80), round_(0, 0, 0.43, 0.43, 80, True), round_(0, 0, 0.405, 0.405, 80)]


def rounded(corners, steps=10):
    """A closed line through corners, each (x, y, how far from it the line begins to turn)."""
    out, n = [], len(corners)
    for i, (x, y, much) in enumerate(corners):
        before, after = corners[i - 1][:2], corners[(i + 1) % n][:2]
        ends = []
        for other in (before, after):
            long = math.dist((x, y), other) or 1
            share = min(much / long, 0.5)
            ends.append((x + (other[0] - x) * share, y + (other[1] - y) * share))
        (ax, ay), (bx, by) = ends
        turn = [k / steps for k in range(steps + 1)] if much else [0.5]
        out += [((1 - t) ** 2 * ax + 2 * t * (1 - t) * x + t * t * bx, (1 - t) ** 2 * ay + 2 * t * (1 - t) * y + t * t * by) for t in turn]
    return out


def mug():
    body = rounded([(-0.40, 0.0, 0.10), (0.40, 0.0, 0.10), (0.43, 1.0, 0.03), (-0.43, 1.0, 0.03)])
    handle = lambda far, high, much: rounded([(0.40, 0.52 - high, 0.0), (far, 0.52 - high * 0.88, much), (far, 0.52 + high, much), (0.40, 0.52 + high, 0.0)], 24)
    return [body, handle(0.76, 0.32, 0.26), handle(0.655, 0.215, 0.17)[::-1]]


def bottle():
    half = [(0.123, 0.0, 0.012), (0.126, 0.585, 0.10), (0.051, 0.735, 0.085), (0.0475, 0.930, 0.004), (0.0565, 0.933, 0.004), (0.0565, 0.975, 0.004), (0.050, 0.978, 0.003), (0.049, 1.0, 0.006)]
    label = rounded([(-0.108, 0.17, 0.008), (0.108, 0.17, 0.008), (0.108, 0.45, 0.008), (-0.108, 0.45, 0.008)])
    return [rounded(half + [(-x, y, much) for x, y, much in half[::-1]]), label[::-1]]
