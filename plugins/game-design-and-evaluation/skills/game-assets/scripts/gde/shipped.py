"""The page that holds a game file against what it was made from. Knows nothing of Blender."""
import numpy as np

from looks.colour import rgb
from looks.survey import LOOK
from looks.survey.plates import Album, Plate, grounds, over

WIDE = 1760
FAR = "From further away", "From far away"


def large():
    """How wide and tall the pictures have to be taken, in dots. The page shows two of them as large as that."""
    return Album(WIDE, "").side(2)


def less(was, now, one, many):
    """What became of a number, in words."""
    said = f"{now:,} {one if now == 1 else many}"
    return said if was == now else f"{said} instead of {was:,}"


def framed(dots, x, y, wide):
    """With a red frame round a square."""
    dots, end = dots.copy(), len(dots) - 1
    left, top, right, foot = (int(np.clip(at, 0, end)) for at in (x, y, x + wide, y + wide))
    thick = max(2, len(dots) // 200)
    for rows, columns in (slice(top, top + thick), slice(left, right)), (slice(max(0, foot - thick), foot), slice(left, right)), (slice(top, foot), slice(left, left + thick)), (slice(top, foot), slice(max(0, right - thick), right)):
        dots[rows, columns] = *rgb(LOOK["colours"]["new"]), 1
    return dots


def halves(painted, mesh):
    """One figure, painted up to its middle and as a mesh from there on."""
    across = np.flatnonzero((painted[..., 3] > 0.5).any(0))
    middle = int(across.mean()) if len(across) else painted.shape[1] // 2
    return np.concatenate([painted[:, :middle], mesh[:, middle:]], 1)


def page(path, report, views, before, after, worst, steps, sheet, sized, newly=False):
    """views: what each picture shows. before, after: the original and the game file from there. worst: where they differ most, as apart() gives it, which is shown where it tells something. steps: each lighter copy's picture and its mesh, from the
    first view. sheet: the picture with its colours, or None. sized(dots, wide): the same picture at another size. newly: it got a new paint, so it's meant to differ."""
    ground, = grounds([before[:1] + after[:1]])
    was = report["master"]
    said = f"{less(was['triangles'], report['game_triangles'], 'triangle', 'triangles')}, drawn in {less(was['draws'], report['draws'], 'piece', 'pieces')}"
    album = Album(WIDE, f"{report['name']}, as a game file", said, ground=ground)
    small = album.side(4)
    made = "The game file, with its new paint" if newly else "The game file"

    def plate(dots, wide, says, whole):
        return Plate(sized(dots, wide), says, whole)

    album.row([plate(before[0], large(), "The original", f"{views[0]}, the original"), plate(after[0], large(), made, f"{views[0]}, the game file")])

    def pair(at, wide):
        name = views[at]
        return plate(before[at], wide, name, f"{name}, the original"), plate(after[at], wide, f"{name}, game file", f"{name}, the game file")

    share, which, x, y, wide = worst
    telling = share >= 0.005 and not newly      # nobody can see less, and what got a new paint differs everywhere
    rest = range(1, len(views))
    pairs = [pair(at, small if telling or at < len(views) - 1 or len(rest) % 2 == 0 else large()) for at in rest]     # one that's left over fills its row
    if telling:
        end = len(before[which])
        side = min(4 * wide, end)
        left, top = (int(np.clip(at + wide / 2 - side / 2, 0, end - side)) for at in (x, y))
        near = [sized(dots[top : top + side, left : left + side], small) for dots in (before[which], after[which])]
        spot = (x - left - wide // 4) * small // side, (y - top - wide // 4) * small // side, wide * 3 // 2 * small // side
        pairs.append((Plate(near[0], "Least alike here", f"{views[which]}, where the two are least alike, the original"), Plate(framed(near[1], *spot), f"{share:.0%} off in the frame", f"{views[which]}, where the two are least alike, the game file")))
    for i in range(0, len(pairs), 2):
        album.row([one for pair in pairs[i : i + 2] for one in pair])

    last = []
    for i, ((painted, mesh), file) in enumerate(zip(steps, report["files"])):
        says = f"{file['triangles']:,} triangles"
        last.append(plate(halves(painted, mesh), small, says if not i else f"{FAR[min(i, len(FAR)) - 1]}, {says}", f"{file['file']}, half painted and half as a mesh"))
    if sheet is not None:
        last.append(plate(sheet, small, f"Its colours, {report['texture']:,} dots wide", "The picture with its colours"))
    for i in range(0, len(last), 4):
        album.row(last[i : i + 4])
    album.save(path)


def plain(taken, ground):
    """The pictures as they look on that ground, to be held against each other."""
    return [over(dots, ground) for dots in taken]
