"""What old maps have in the sea where there's room: a compass, the lines that run out of it, and something that lives there. Plain Python."""
import math

from looks.drawing import chance


def settled(page, sea, taken, coasts, ask, view):
    """Finds room in the sea and draws there. sea: (left, top, right, foot). taken: boxes that have to stay free. coasts: places on land. Gives back the box that no other words may lie in then, in a list."""
    large = 74 if page.wide > 1000 else 44
    rose = free(sea, taken, coasts, large + 34)
    if rose:
        lines(page, rose, sea)
        compass(page, *rose, large, "Up" if view[1] < 60 else "Far side")
        taken = [*taken, (rose[0] - 2.4 * large, rose[1] - 2.4 * large, rose[0] + 2.4 * large, rose[1] + 2.4 * large)]
    if ask.hidden:
        lair = free(sea, taken, coasts, 0.98 * large)
        if lair:
            serpent(page, *lair, large / 74)
            taken = [*taken, (lair[0] - 1.3 * large, lair[1] - 1.1 * large, lair[0] + 1.3 * large, lair[1] + 0.7 * large)]
        for k in range(3):  # and some who take the thing for an island, and mean to land there
            spot = off(sea, taken, coasts, 0.62 * large)
            if not spot:
                break
            near = min(coasts, key=lambda at: math.dist(at, spot))
            boat(page, *spot, large / 74 * (1.05, 0.85, 0.95)[k], 1 if near[0] > spot[0] else -1)
            taken = [*taken, (spot[0] - 3.4 * large, spot[1] - 1.6 * large, spot[0] + 3.4 * large, spot[1] + 1.6 * large)]
    waves(page, sea, taken, coasts, large / 74)
    return [(rose[0] - large - 12, rose[1] - large - 40, rose[0] + large + 12, rose[1] + large + 12)] if rose else []


def free(sea, taken, coasts, room):
    """The place in the sea with most room round it, or nothing if there's none with enough. The nearer to a corner, the better."""
    left, top, right, foot = sea
    best, found = room, None
    middle = (left + right) / 2, (top + foot) / 2
    for i in range(41):
        for j in range(25):
            x, y = left + room + (right - left - 2 * room) * i / 40, top + room + (foot - top - 2 * room) * j / 24
            if right - left < 2 * room or foot - top < 2 * room:
                return None
            apart = min((math.hypot(max(a - x, 0, x - c), max(b - y, 0, y - d)) for a, b, c, d in taken), default=9e9)
            if apart < room:
                continue
            apart = min(apart, min((math.hypot(x - a, y - b) for a, b in coasts), default=9e9), 2.2 * room)
            worth = apart * (0.75 + 0.25 * (abs(x - middle[0]) / (right - left) + abs(y - middle[1]) / (foot - top)))
            if apart >= room and worth > best * 0.75:
                best, found = worth / 0.75, (x, y)
    return found


def off(sea, taken, coasts, room):
    """The place on the water that's nearest to a shore and still has so much room round it, or nothing."""
    left, top, right, foot = sea
    best, found = 9e9, None
    for i in range(49):
        for j in range(33):
            x, y = left + 1.5 * room + (right - left - 3 * room) * i / 48, top + 1.5 * room + (foot - top - 3 * room) * j / 32
            if min((math.hypot(max(a - x, 0, x - c), max(b - y, 0, y - d)) for a, b, c, d in taken), default=9e9) > room:
                shore = min((math.hypot(x - a, y - 0.2 * room - b) for a, b in coasts), default=9e9)  # from its middle, which is over its hull
                if 1.6 * room < shore < best:
                    best, found = shore, (x, y)
    return found


def waves(page, sea, taken, coasts, size):
    """Short strokes all over the water, as an engraver fills a sea."""
    left, top, right, foot = sea
    luck, each = chance("waves", round(right - left)), 92 * size
    for j in range(int((foot - top) / (0.62 * each)) + 1):
        for i in range(int((right - left) / each) + 1):
            x, y = left + (i + 0.5 * (j % 2) + luck.uniform(-0.28, 0.28)) * each, top + (j + luck.uniform(-0.3, 0.3)) * 0.62 * each
            if x > right - 30 * size or y > foot or any(a - 26 < x < c + 4 and b - 8 < y < d + 8 for a, b, c, d in taken) or min((math.hypot(x - a, y - b) for a, b in coasts), default=9e9) < 92 * size:
                continue
            for down, long, thick in (0, 22, 1.5), (5.5, 13, 1.2):
                page.line([(x + long * size * t / 8, y + (down - 2.6 * abs(math.sin(math.pi * t / 4))) * size) for t in range(9)], thick * size, "deep", fade=0.42, z=0.45)


def lines(page, spot, sea):
    """The courses that run from a compass to the edge of the sea, 32 of them."""
    x, y = spot
    left, top, right, foot = sea[0] - 24, sea[1] - 24, sea[2] + 24, sea[3] + 24
    for i in range(32):
        a, b = math.cos(math.pi * i / 16), math.sin(math.pi * i / 16)
        far = min((edge - at) / way for edge, at, way in ((left, x, a), (right, x, a), (top, y, b), (foot, y, b)) if abs(way) > 1e-9 and (edge - at) / way > 0)
        page.line([(x, y), (x + a * far, y + b * far)], 1.5 if i % 4 == 0 else 1, "deep", fade=0.30 if i % 4 == 0 else 0.17, z=0.5)


def compass(page, x, y, large, up):
    """A rose of eight points, each half dark and half pale, in a ring with a mark for every 10 degrees."""
    page.disc(x, y, 2 * large * 0.80, "town", fade=0.75, z=1.3)
    for r, thick in (0.80, 1.8), (0.73, 1), (0.40, 1):
        page.line([(x + large * r * math.cos(math.pi * k / 40), y + large * r * math.sin(math.pi * k / 40)) for k in range(80)], thick, "land", closed=True, z=1.4)
    for k in range(36):
        a, b = math.cos(math.pi * k / 18), math.sin(math.pi * k / 18)
        page.line([(x + large * 0.73 * a, y + large * 0.73 * b), (x + large * 0.80 * a, y + large * 0.80 * b)], 1, "land", z=1.4)
    for long, narrow, turns in (0.70, 0.17, (1, 3, 5, 7)), (1.0, 0.20, (0, 2, 4, 6)):
        for k in turns:
            a = math.pi * k / 4 - math.pi / 2
            tip = x + large * long * math.cos(a), y + large * long * math.sin(a)
            for side, tint in (-1, "land"), (1, "town"):
                hip = x + large * narrow * math.cos(a + side * math.pi / 4), y + large * narrow * math.sin(a + side * math.pi / 4)
                page.shape([[(x, y), hip, tip]], tint, z=1.6 + 0.1 * (long == 1.0))
                page.line([(x, y), hip, tip], 1.3, "land", closed=True, z=1.65 + 0.1 * (long == 1.0))
    page.words(up, x, y - large - 9, "note", "land", size=max(19, large * 0.30), align="middle", z=2)


def boat(page, x, y, size, way):
    """A small ship under sail. way: 1 where it makes for the right, and -1 for the left."""
    place = lambda some: [(x + way * a * size, y + b * size) for a, b in some]
    for at, long in (-8, 40), (2, 30), (-22, 24):  # its wake
        down = 15 + abs(at) * 0.18
        page.line(place([(at - long + long * t / 6, down + 1.6 * math.sin(t * 1.9)) for t in range(7)]), 1.8 * size, "town", fade=0.85, z=1.5)
    hull = [(-21, 3), (22, 2), (16, 13), (-14, 13)]
    page.shape([place(hull)], "land", z=1.6)
    page.line(place([(-20, 5.5), (20.5, 5)]), 1.6 * size, "scale", z=1.62)
    page.line(place([(1, 3), (1, -34)]), 2 * size, "land", z=1.6)
    for sail in [(-1, -31), (-1, -3), (-17, -2), (-12, -16)], [(3, -29), (16, -8), (15, -1), (3, -2)]:
        page.shape([place(sail)], "town", z=1.63)
        page.line(place(sail), 1.7 * size, "land", closed=True, z=1.64)
    page.shape([place([(1, -34), (1, -41), (-10, -37.5)])], "route", z=1.65)


def serpent(page, x, y, size):
    """It comes up three times and looks round."""
    place = lambda some: [(x + a * size, y + b * size) for a, b in some]
    arc = lambda middle, r, high: [(middle - r * math.cos(math.pi * k / 16), 24 - high * math.sin(math.pi * k / 16)) for k in range(17)]
    neck = [(-52 - 9 * math.sin(math.pi * k / 14), 24 - 62 * k / 14) for k in range(15)]
    body = [(neck, 15), (arc(-13, 20, 33), 14), (arc(29, 15, 23), 11), (arc(60, 9, 13), 8)]
    for some, thick in body:  # spines first, then the body over their feet
        step = 3 if some is not neck else 4
        for k in range(2, len(some) - 2, step):
            (ax, ay), (bx, by), (cx, cy) = some[k - 1], some[k], some[k + 1]
            along = math.atan2(cy - ay, cx - ax)
            out = along - math.pi / 2
            tip = bx + (thick / 2 + 7) * math.cos(out), by + (thick / 2 + 7) * math.sin(out)
            foot = [(bx + s * 4 * math.cos(along) + thick * 0.3 * math.cos(out), by + s * 4 * math.sin(along) + thick * 0.3 * math.sin(out)) for s in (-1, 1)]
            page.shape([place([foot[0], tip, foot[1]])], "type", z=1.5)
        page.line(place(some), (thick + 4.5) * size, "type", z=1.55)
        page.line(place(some), thick * size, "scale", z=1.6)
    head = [(-60, -42), (-52, -51), (-38, -50), (-24, -43), (-13, -38), (-12, -34), (-24, -32), (-38, -28), (-52, -28), (-60, -33)]
    page.shape([place([(-58, -48), (-72, -58), (-64, -40)]), place([(-50, -50), (-54, -66), (-42, -50)])], "type", z=1.62)
    page.line(place([(-14, -35), (-4, -36), (4, -41)]), 2 * size, "route", z=1.6)
    page.line(place([(-4, -36), (4, -32)]), 2 * size, "route", z=1.6)
    page.shape([place(head)], "scale", z=1.65)
    page.line(place(head), 2.6 * size, "type", closed=True, z=1.66)
    page.line(place([(-13, -36), (-26, -37), (-36, -34)]), 1.8 * size, "type", z=1.67)
    page.disc(x - 43 * size, y - 42 * size, 5.4 * size, "type", z=1.68)
    page.disc(x - 42 * size, y - 43 * size, 1.9 * size, "town", z=1.69)
    for at, wide in (-52, 17), (-33, 12), (7, 13), (14, 10), (44, 9), (51, 8), (69, 7):  # the water closes round it
        for k, down in enumerate((0, 6)):
            page.line(place([(at - wide + 2 * wide * t / 8, 25 + down - 3.4 * math.sin(math.pi * t / 8)) for t in range(k, 9 - k)]), 2 * size, "deep", fade=1 - 0.35 * k, z=1.7)
