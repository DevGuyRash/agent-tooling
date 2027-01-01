"""The page that holds a game file against what it was made from. Knows nothing of Blender."""
import numpy as np

from looks.colour import rgb
from looks.survey import LOOK
from looks.survey.plates import GROUNDS, Album, Plate, grounds, over

WIDE = 1760
FAR = "For further away", "For far away"
SEEN = 0.005  # a patch that differs by less looks the same to anybody


def large():
    """How wide and tall the pictures have to be taken, in dots. The page shows two of them as large as that."""
    return Album(WIDE, "").side(2)


def middling():
    """The same for the lighter copies, of which three things stand in a row at most."""
    return Album(WIDE, "").side(3)


def apart(before, after):
    """How far two sets of pictures of the same views differ: the average, then the worst patch as its share, which picture, x, y and width. An average hides a small fault, and a single dot along an edge is none, so a patch is a twentieth
    of the picture wide. Each dot counts as on the ground where it differs most, black or white, since any one ground hides what has its colour."""
    worst, whole = (0.0, 0, 0, 0, 1), []
    for i, (a, b) in enumerate(zip(before, after)):
        n = a.shape[0] // 20
        light = a[..., :3] * a[..., 3:] - b[..., :3] * b[..., 3:]
        d = np.maximum(np.abs(light), np.abs(light - a[..., 3:] + b[..., 3:])).max(2)
        whole.append(d.mean())
        c = np.pad(d.astype(float), ((1, 0), (1, 0))).cumsum(0).cumsum(1)
        d = (c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]) / n**2
        y, x = np.unravel_index(d.argmax(), d.shape)
        worst = max(worst, (float(d[y, x]), i, int(x), int(y), n), key=lambda w: w[0])
    return float(np.mean(whole)), worst


def outlines(taken):
    """Only what they cover, for two that are painted differently."""
    return [np.repeat(dots[..., 3:], 4, 2) for dots in taken]


def less(was, now, one, many):
    """What became of a number, in words."""
    said = f"{now:,} {one if now == 1 else many}"
    return said if was == now else f"{said} instead of {was:,}"


def framed(dots, x, y, wide):
    """With a red frame right round a square, which stays free, and a light one round that, for what's red itself."""
    dots, thick = dots.copy(), max(2, len(dots) // 200)
    inside = dots[y : y + wide, x : x + wide].copy()
    for out, colour in (thick * 3 // 2, GROUNDS[0]), (thick, LOOK["colours"]["new"]):
        dots[max(0, y - out) : y + wide + out, max(0, x - out) : x + wide + out] = *rgb(colour), 1
    dots[y : y + wide, x : x + wide] = inside
    return dots


def band(taken):
    """From where to where, as shares from the top down, anything is in pictures that are all framed alike. What lies across them doesn't need squares that are mostly empty."""
    rows = np.flatnonzero(np.any([(dots[..., 3] > 0.02).any(1) for dots in taken], 0))
    if not len(rows):
        return 0, 1
    many = len(taken[0])
    middle, half = (rows[0] + rows[-1] + 1) / 2 / many, max((rows[-1] + 1 - rows[0]) / 2 / many + 0.04, 0.1)
    return (0, 1) if half > 0.4 else (max(0, middle - half), min(1, middle + half))


def halves(painted, mesh):
    """One figure, painted up to its middle and as a mesh from there on."""
    across = np.flatnonzero((painted[..., 3] > 0.5).any(0))
    middle = int(across.mean()) if len(across) else painted.shape[1] // 2
    return np.concatenate([painted[:, :middle], mesh[:, middle:]], 1)


def page(path, report, views, before, after, meshes, worst, lighter, sheet, sized, newly=False):
    """views: what each picture shows. before, after, meshes: the original, the game file and its mesh from there. worst: where they differ most, as apart() gives it, which is shown if anybody can see it. lighter: each lighter copy's
    picture and its mesh, from the first view. sheet: the picture with its colours, or None. sized(dots, wide): the same picture at another size. newly: it got a new paint, so only the outlines were held against each other."""
    own = grounds([pair for pair in zip(before, after)])    # one for all, or where that hides a side each side its own
    ground = own[0]
    was = report["master"]
    said = f"{less(was['triangles'], report['game_triangles'], 'triangle', 'triangles')}, drawn in {less(was['draws'], report['draws'], 'piece', 'pieces')}"
    album = Album(WIDE, f"{report['name']}, as a game file", said, ground=ground)
    made = "The game file, with its new paint" if newly else "The game file"
    share, which, x, y, wide = worst
    telling = share >= SEEN

    top, end = band([*before, *after])
    shape = end - top
    across = 4 if shape > 0.5 else 2    # flat strips can be twice as wide

    def strip(dots):
        return dots[round(top * len(dots)) : round(end * len(dots))]

    def plate(dots, size, says, whole, at=0):
        dots = sized(dots, size)
        if own[at] != ground:
            dots = np.concatenate([over(dots, own[at]), np.ones_like(dots[..., 3:])], 2)
        return Plate(dots, says, whole)

    def pair(at, size, first, second):
        new = framed(after[at], x, y, wide) if telling and at == which else after[at]
        return plate(strip(before[at]), size, first, f"{views[at]}, the original", at), plate(strip(new), size, second, f"{views[at]}, the game file", at)

    small = album.side(across)
    album.row(pair(0, large(), f"The original, {views[0].lower()}", made))
    rest = range(1, len(views))
    pairs = [pair(at, small if telling or at < len(views) - 1 or len(rest) % 2 == 0 else large(), f"{views[at]}, original", f"{views[at]}, game file") for at in rest]     # one that's left over fills its row
    if telling:
        most = len(before[which])
        side = min(round(max(4 * wide, 2 * wide / shape)), most)
        tall = round(side * shape)
        left, high = (int(np.clip(at + wide / 2 - size / 2, 0, most - size)) for at, size in ((x, side), (y, tall)))
        near = [dots[which][high : high + tall, left : left + side] for dots in (before, after)]
        whole = f"{views[which]}, where the two are least alike"
        pairs.append((plate(near[0], small, f"{views[which]}, least alike here", f"{whole}, the original", which), plate(framed(near[1], x - left, y - high, wide), small, f"{'Outline ' if newly else ''}{share:.0%} off in the frame", f"{whole}, the game file", which)))
    for i in range(0, len(pairs), across // 2):
        album.row([one for pair in pairs[i : i + across // 2] for one in pair])

    full, *others = report["files"]
    for i in range(0, len(views), across):
        row = range(len(views))[i : i + across]
        size = album.side(max(2, len(row)))
        album.row([plate(strip(meshes[at]), size, f"{views[at]}, {less(*[full['triangles']] * 2, 'triangle', 'triangles')}" if not at else views[at], f"{views[at]}, the mesh of the game file", at) for at in row])

    last = [(strip(halves(painted, mesh)), f"{FAR[min(i, len(FAR) - 1)]}, {less(*[file['triangles']] * 2, 'triangle', 'triangles')}", f"{file['file']}, half painted and half as a mesh") for i, ((painted, mesh), file) in enumerate(zip(lighter, others))]
    sheets = [(sheet, f"Its colours, {report['texture']:,} dots wide", "The picture with its colours")] if sheet is not None else []
    for row, least in ((last, 3), (sheets, 4)) if across == 2 else ((last + sheets, 3),):
        for i in range(0, len(row), 4):
            size = album.side(max(least, len(row[i : i + 4])))
            album.row([plate(dots, size, says, whole) for dots, says, whole in row[i : i + 4]])
    album.save(path)
