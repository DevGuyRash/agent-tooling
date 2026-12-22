"""Colours the way people tell them apart. Plain numbers, from amounts of light."""
from .fact import np

XYZ = [[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]
WHITE = [0.9505, 1.0, 1.089]


def lab(light):
    """How light a colour is, from 0 to 100, how red against green and how yellow against blue."""
    t = np.maximum(np.asarray(light, float) @ np.array(XYZ).T / WHITE, 0)
    f = np.where(t > 216 / 24389, np.cbrt(t), (24389 / 27 * t + 16) / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def on_screen(light):
    """Amounts of light the way a picture holds them, from 0 to 1."""
    light = np.clip(light, 0, 1)
    return np.where(light <= 0.0031308, light * 12.92, 1.055 * np.maximum(light, 1e-9) ** (1 / 2.4) - 0.055)


def written(light):
    """A colour the way people write it, #rrggbb."""
    return "#" + "".join(f"{int(round(float(v) * 255)):02x}" for v in on_screen(light))


def apart(one, other):
    """How different two colours look, given as lab() has them: under 1 nobody can tell, 10 is seen at a glance, 100 is black and white. This is CIEDE2000, as
    Sharma, Wu and Dalal write it down in https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/"""
    (l1, a1, b1), (l2, a2, b2) = (np.moveaxis(np.asarray(c, float), -1, 0) for c in (one, other))
    mean = (np.hypot(a1, b1) + np.hypot(a2, b2)) / 2
    g = 1.5 - 0.5 * np.sqrt(mean**7 / (mean**7 + 25.0**7))
    a1, a2 = a1 * g, a2 * g
    c1, c2 = np.hypot(a1, b1), np.hypot(a2, b2)
    h1, h2 = (np.degrees(np.arctan2(b, a)) % 360 for a, b in ((a1, b1), (a2, b2)))
    both = c1 * c2 > 0
    turn = np.where(both, (h2 - h1 + 180) % 360 - 180, 0)
    turn = np.where(both & (np.abs(h2 - h1) == 180), h2 - h1, turn)
    hue = np.where(both, (h1 + np.where(np.abs(h2 - h1) <= 180, h2 - h1, turn) / 2) % 360, h1 + h2)
    light, much = (l1 + l2) / 2, (c1 + c2) / 2
    dl, dc, dh = l2 - l1, c2 - c1, 2 * np.sqrt(c1 * c2) * np.sin(np.radians(turn) / 2)
    t = 1 - 0.17 * np.cos(np.radians(hue - 30)) + 0.24 * np.cos(np.radians(2 * hue)) + 0.32 * np.cos(np.radians(3 * hue + 6)) - 0.2 * np.cos(np.radians(4 * hue - 63))
    sl, sc, sh = 1 + 0.015 * (light - 50) ** 2 / np.sqrt(20 + (light - 50) ** 2), 1 + 0.045 * much, 1 + 0.015 * much * t
    bend = -np.sin(np.radians(60 * np.exp(-(((hue - 275) / 25) ** 2)))) * 2 * np.sqrt(much**7 / (much**7 + 25.0**7))
    return np.sqrt(np.maximum((dl / sl) ** 2 + (dc / sc) ** 2 + (dh / sh) ** 2 + bend * (dc / sc) * (dh / sh), 0))


def main_colours(light, weight=None, most=8, near=12.0):
    """The colours that most of it has: [(#rrggbb, its share of the whole)], the largest first. What looks alike to within about near goes together. light: (dots, 3)."""
    weight = np.ones(len(light)) if weight is None else np.asarray(weight, float)
    seen = lab(light)
    bins, of = np.unique(np.round(seen / 3).astype(np.int64), axis=0, return_inverse=True)
    of = of.reshape(-1)
    size = np.bincount(of, weight)
    spots = np.stack([np.bincount(of, weight * seen[:, i]) for i in range(3)], 1) / np.maximum(size, 1e-30)[:, None]
    colour = np.stack([np.bincount(of, weight * light[:, i]) for i in range(3)], 1) / np.maximum(size, 1e-30)[:, None]
    left, found = size.copy(), []
    while len(found) < most and left.sum() > 0.01 * size.sum():
        # Each next one is the spot with the most of the rest around it, moved to the middle of what looks like it.
        top = np.argsort(-left)[:200]
        around = [left[np.linalg.norm(spots - spots[i], axis=1) < near].sum() for i in top]
        middle = spots[top[int(np.argmax(around))]]
        for _ in range(3):
            mine = np.linalg.norm(spots - middle, axis=1) < near
            middle = (spots[mine] * left[mine, None]).sum(0) / max(left[mine].sum(), 1e-30) if left[mine].sum() > 0 else middle
        mine = (np.linalg.norm(spots - middle, axis=1) < near) & (left > 0)
        if not mine.any():
            break
        share = left[mine].sum()
        found.append((written((colour[mine] * left[mine, None]).sum(0) / share), float(share / size.sum())))
        left[mine] = 0
    return [one for one in sorted(found, key=lambda one: -one[1]) if one[1] >= 0.01]


def kelvin(light):
    """How hot something has to be to glow in this colour, or None for one nothing hot has, such as green. From amounts of light, by McCamy's formula."""
    x, y, z = np.array(XYZ) @ np.asarray(light, float)[:3]
    if x + y + z <= 0:
        return None
    x, y = x / (x + y + z), y / (x + y + z)
    n = (x - 0.332) / (0.1858 - y)
    heat = 449 * n**3 + 3525 * n**2 + 6823.3 * n + 5520.33
    if not 1500 < heat < 25000:
        return None
    # How far off the line of hot things it lies, whose place Kim and others give for each heat.
    t = 1e3 / heat
    on = -0.2661239 * t**3 - 0.2343589 * t**2 + 0.8776956 * t + 0.17991 if heat <= 4000 else -3.0258469 * t**3 + 2.1070379 * t**2 + 0.2226347 * t + 0.24039
    by = ((-1.1063814, -1.3481102, 2.18555832, -0.20219683) if heat <= 2222 else (-0.9549476, -1.37418593, 2.09137015, -0.16748867) if heat <= 4000 else (3.081758, -5.8733867, 3.75112997, -0.37001483))
    return float(heat) if np.hypot(x - on, y - np.polyval(by, on)) < 0.03 else None
