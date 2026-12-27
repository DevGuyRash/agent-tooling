"""How it does in a game: the lighter copies that take over far away, what players bump into, how it fits into a world, and what it costs while the game runs. How far and how near is
worked out for the screen in limits.py. How long a frame really takes only the game itself can tell, and a list of such times can be handed in."""
from itertools import groupby
import json
import math
import re

from belongings import bumper, lighter
from .fact import Known, Nothing, Unsure, fact, not_yet, np
from .limits import LIMITS, SCREEN, SHARP, TARGETS
from .say import listing, share


# ---- lighter copies
def _copies(m):
    """The lighter copies that lie beside it, nearest first."""
    if not m.gltf:
        raise Nothing("those are made for a game file")
    found = lighter(m.path)
    if not found:
        raise Nothing("none lie beside it")
    return found


@fact("lods", "Copies for far away", "lighter copies that lie beside it, which a game can switch to as it gets small on the screen", "count", "counted", first=True, tells=True)
def far_copies(m):
    from .raw import File

    try:
        each = {copy.name: File(copy).drawn() for copy in _copies(m)}
    except Nothing:
        if not m.gltf:
            raise
        return Known(0, "none", "An engine has to draw it whole however small it is on the screen, or make them itself", skipped="no lighter copies lie beside it")
    return Known(len(each), note=listing([f"{n:,}" for n in each.values()], 6) + " triangles", each=each)


@fact("lods", "Kept at each step", "share of the triangles the first lighter copy keeps. About half is usual, and each further one halves again", "share", "counted",
      beware="One that keeps nearly all of them saves nothing, and one that keeps a tenth is seen when it takes over")
def kept_at_each_step(m):
    from .raw import File

    before, each = m.raw.drawn(), {}
    for copy in _copies(m):
        now = File(copy).drawn()
        each[copy.name] = now / max(before, 1)
        before = now
    return Known(next(iter(each.values())), ", then ".join(share(part) for part in each.values()), each=each)


@fact("lods", "Lighter copies from", "how far off each lighter copy can take over before anybody sees its shape change", "metres", "sampled", first=True,
      beware=SCREEN + ", where no more than one place in a hundred may lie more than a dot off. Goes by the shape and not by the paint")
def lighter_copies_from(m):
    from mathutils.bvhtree import BVHTree

    copies, clip = _alike(m)
    grown = lambda three: (BVHTree.FromPolygons(three.reshape(-1, 3).tolist(), np.arange(len(three) * 3).reshape(-1, 3).tolist(), all_triangles=True), _spread(three))
    tree, spots = grown(m.raw.world(clip))
    each = {}
    for copy in copies:
        other, there = grown(copy.world(clip))
        off = [tree_.find_nearest(point)[3] for tree_, points in ((other, spots), (tree, there)) for point in points.tolist()]
        each[copy.path.name] = float(np.percentile(off, 99)) * SHARP
    return Known(next(iter(each.values())), ", then ".join(m.length(far) for far in each.values()), each=each)


def _alike(m):
    """Its lighter copies as files, and a movement they all have, at whose beginning they can be held against it. As they were saved one of them may stand with its lid open."""
    from .raw import File

    copies = [File(copy) for copy in _copies(m)]
    names = [[clip.get("name") for clip in file.all("animations")] for file in (m.raw, *copies)]
    return copies, next((name for name in names[0] if name and all(name in others for others in names)), None)


def _spread(three, many=3000):
    """Places spread evenly over some triangles, the same every time."""
    area = np.linalg.norm(np.cross(three[:, 1] - three[:, 0], three[:, 2] - three[:, 0]), axis=1)
    rng = np.random.default_rng(0)
    return np.einsum("ij,ijk->ik", rng.dirichlet((1, 1, 1), many), three[rng.choice(len(three), many, p=area / area.sum())])


@fact("lods", "Outline they keep", "how much of its outline the lightest copy still has, on average from nine sides", "share", "measured", better="more")
def outline_they_keep(m):
    from .eye import Eye
    from .likeness import AROUND

    copies, clip = _alike(m)
    mine, far = m.raw.world(clip), copies[-1].world(clip)
    low, high = np.minimum(mine.min((0, 1)), far.min((0, 1))), np.maximum(mine.max((0, 1)), far.max((0, 1)))
    found = []
    for side in AROUND.values():
        one, other = (Eye(at, *side, (low + high) / 2, np.linalg.norm(high - low) / 2, 384).covered() for at in (mine, far))
        found.append((one & other).sum() / max((one | other).sum(), 1))
    return float(np.mean(found))


@fact("lods", "Copies in another pose", "lighter copies some part of which stands elsewhere than in the full model as long as nothing plays, such as a lid that was saved open", "count", "measured", better="less", wrong=bool)
def copies_in_another_pose(m):
    from .raw import File

    mine, found = m.raw.places(), {}
    probe = np.c_[np.vstack([np.zeros(3), np.eye(3) * 0.1 * m.size]), np.ones(4)]
    for copy in _copies(m):
        away = {name: float(np.linalg.norm(probe @ (place - mine[name]).T, axis=1).max()) for name, place in File(copy).places().items() if name in mine}
        if away and max(away.values()) > 0.01 * m.size:
            found[copy.name] = max(away, key=away.get), max(away.values())
    return Known(len(found), note=listing([f"{name} in {copy} by {m.length(far)}" for copy, (name, far) in found.items()], 2))


@fact("lods", "Movements they lost", "movements of the model that some lighter copy doesn't have, so it freezes when that one takes over", "count", "counted", better="less", wrong=bool)
def movements_they_lost(m):
    from .raw import File

    mine = [clip.get("name", "") for clip in m.raw.all("animations")]
    if not mine:
        raise Nothing("it has no movements")
    lost = {copy.name: [name for name in mine if name not in {clip.get("name", "") for clip in File(copy).all("animations")}] for copy in _copies(m)}
    names = list(dict.fromkeys(name for missing in lost.values() for name in missing))
    return Known(len(names), note=listing([f"{copy} has no {listing(missing, 3)}" for copy, missing in lost.items() if missing], 2))


@fact("lods", "Triangles too small from", "how far off half of its triangles cover fewer than 10 dots of the screen each. From there on a graphics card spends more on their edges than on what they show", "metres", "worked out",
      better="more", beware=SCREEN + ". Half by number, and those are mostly the small ones: triangle_size goes by surface. A lighter copy should have taken its place by then")
def triangles_too_small_from(m):
    # Arm advises to keep triangles above 10 dots: https://support.arm.com/documentation/102695/0100/Triangle-and-polygon-usage
    solid = m.wide[m.wide > (m.size * 1e-7) ** 2]
    return SHARP * math.sqrt(float(np.median(solid)) / 2 / 10)  # seen at a slant it covers about half of its area


# ---- what players bump into
def _solid(m):
    """The simple shape that lies beside it, as a raw.File."""
    from .raw import File

    place = bumper(m.path)
    if not place or not place.is_file():
        raise Nothing("no simple shape to bump into lies beside it, so a game has to make its own", skipped=True)
    return m.keep("solid beside it", lambda: File(place))


@fact("collision", "Shape to bump into", "triangles of the simple shape beside it that players and bullets bump into", "count", "counted", first=True, tells=True, beware="Physics works through all of them many times a second")
def shape_to_bump_into(m):
    f = _solid(m)
    wide, deep, tall = np.ptp(f.world().reshape(-1, 3), axis=0).tolist()
    return Known(f.drawn(), note=f"{m.length(wide)} wide, {m.length(deep)} deep, {m.length(tall)} tall")


def _around(m):
    """Places all over the model, and how far each lies outside the shape one bumps into. Below 0 it is inside."""
    from mathutils.bvhtree import BVHTree

    def find():
        three, spots = _solid(m).world(), m.spots(3000)
        tree = BVHTree.FromPolygons(three.reshape(-1, 3).tolist(), np.arange(len(three) * 3).reshape(-1, 3).tolist(), all_triangles=True)
        away, inside = np.array([tree.find_nearest(point)[3] for point in spots.points.tolist()]), np.zeros((3, len(spots.points)), bool)
        for i, way in enumerate(((0.267, 0.535, 0.802), (-0.802, 0.267, -0.535), (0.535, -0.802, 0.267))):  # inside is wherever a line out goes through one more face from behind than from in front
            for j, point in enumerate(spots.points.tolist()):
                count, start = 0, point
                for _ in range(64):
                    hit, normal, _, far = tree.ray_cast(start, way)
                    if hit is None:
                        break
                    count += 1 if normal.dot(way) > 0 else -1
                    start = [a + b * 1e-5 * m.size for a, b in zip(hit, way)]
                inside[i, j] = count > 0
        return spots, np.where(inside.sum(0) > 1, -away, away)

    return m.keep("around the solid", find)


@fact("collision", "Off its bump shape", "how far what one sees is from what one bumps into, on average", "metres", "sampled", better="less", beware="Players stop in the air, or walk into it, by about that much")
def off_its_bump_shape(m):
    _, away = _around(m)
    return Known(float(np.abs(away).mean()), note=f"{m.length(float(away.max()))} too small at most, {m.length(float(max(-away.min(), 0)))} too large")


@fact("collision", "Sticks out of its bump shape", "share of its surface that lies outside the shape one bumps into, so one can put a hand or a bullet through it", "share", "sampled", better="less",
      beware="By more than a hundredth of its size. Hair, cloth and antennas are left out on purpose")
def sticks_out_of_its_bump_shape(m):
    return float((_around(m)[1] > 0.01 * m.size).mean())


@fact("collision", "Hollow bump shapes", "pieces of the shape one bumps into that have a dent or a hole. Engines fill those up, or refuse them, on whatever can move", "count", "counted", better="less",
      beware="What never moves, such as a building, may have them")
def hollow_bump_shapes(m):
    from measure import connected

    three = _solid(m).world()
    points, corner = np.unique(np.round(three.reshape(-1, 3), 6), axis=0, return_inverse=True)
    corner = corner.reshape(-1, 3)
    of = connected(len(points), corner[:, :2], corner[:, 1:])[corner[:, 0]]
    way = np.cross(three[:, 1] - three[:, 0], three[:, 2] - three[:, 0])
    way /= np.maximum(np.linalg.norm(way, axis=1), 1e-30)[:, None]
    hollow = 0
    for piece in np.unique(of):
        mine = of == piece
        own = points[np.unique(corner[mine])]
        hollow += bool((own @ way[mine].T - np.einsum("ij,ij->i", three[mine, 0], way[mine])).max() > 2e-3 * np.linalg.norm(np.ptp(own, axis=0)))
    return Known(hollow, note=f"of {len(np.unique(of))}")


# ---- how it fits into a world
@fact("placing", "Off the ground", "how far its lowest point is above the ground, or below it", "metres", "measured", first=True, beware="A game puts the ground of a model at height 0")
def off_the_ground(m):
    low = float(m.at[~m.ink][..., 2].min())  # an ink outline reaches a little lower
    low = 0.0 if abs(low) < 1e-6 else low
    return Known(low, m.length(low) if low else "on it", "Something that flies or hangs is meant to be off it" if low > 0.02 * m.size else "It sinks into the ground" if low < -0.002 * m.size else "")


@fact("placing", "Off its middle", "how far the middle of it is from the point a game turns it about, seen from above", "metres", "measured",
      beware="Something held or hinged turns about its grip or its hinge, and there it belongs", goes_by=("place",))
def off_its_middle(m):
    x, y = ((m.low + m.high) / 2)[:2].tolist()
    return Known(float(np.hypot(x, y)), note=f"at X {m.length(x)}, Y {m.length(y)}" if np.hypot(x, y) > 0.001 * m.size else "")


@fact("placing", "Ground it takes", "how much ground it covers, seen from above", "square metres", "measured")
def ground_it_takes(m):
    return float(m.outline(0, 90).sum()) * m.eye(0, 90).step ** 2


DOOR = 0.81, 2.03  # metres, 32 by 80 inches, what the US asks of a door people have to get through: https://www.access-board.gov/ada/#ada-404_2_3


@fact("placing", "Through a door", f"whether it gets through an ordinary door as it stands, one that leaves {DOOR[0]} m free and is {DOOR[1]} m high", "", "worked out", beware="At rest. A walk swings wider: see room_to_move_in")
def through_a_door(m):
    wide, deep, tall = (m.high - m.low).tolist()
    ahead, sideways = (tall <= DOOR[1] and side <= DOOR[0] for side in (wide, deep))
    return Known(ahead, "yes" if ahead else "no", "only sideways" if sideways and not ahead else f"it's {m.length(tall)} tall" if tall > DOOR[1] else f"it's {m.length(wide)} wide" if not ahead else "")


@fact("placing", "On a grid", "the coarsest grid that its width, depth and height all fit, so that copies of it stand edge to edge without a gap", "metres", "measured", beware="To a millimetre. Only parts of a kit need one")
def on_a_grid(m):
    sides = m.high - m.low
    sides = sides[sides > 0.002]
    for step in 4, 3, 2, 1, 0.5, 0.25, 0.2, 0.1:
        if len(sides) and (np.abs(sides / step - np.round(sides / step)) * step < 1e-3).all():
            return float(step)
    return Known(0.0, "none")


@fact("placing", "Ends that match", "how well the two ends of its longer side fit each other when copies stand in a row. Parts of a wall, a fence or a pipe need all of it", "share", "measured",
      beware="Goes by the points at both ends, to a thousandth of its size. Something square, such as a tile, has to fit both ways, and then the worse one counts")
def ends_that_match(m):
    points, worst = m.surface.points[np.unique(m.surface.corners)], None
    wide, deep = (m.high - m.low)[:2]
    for axis, name in ((0, "left and right"),) * bool(wide > 0.9 * deep) + ((1, "front and back"),) * bool(deep > 0.9 * wide):
        across = [i for i in range(3) if i != axis]
        ends = [np.unique(np.round(points[np.abs(points[:, axis] - at) < 1e-4 * m.size][:, across] / (1e-3 * m.size)), axis=0) for at in (m.low[axis], m.high[axis])]
        if min(map(len, ends)) < 3:
            continue
        gap = np.abs(ends[0][:, None] - ends[1][None]).max(2)
        fits = ((gap.min(1) <= 1).sum() + (gap.min(0) <= 1).sum()) / sum(map(len, ends))
        if worst is None or fits < worst[0]:
            worst = float(fits), name
    if worst is None:
        raise Nothing("it doesn't end in anything flat")
    return Known(worst[0], note=worst[1])


# ---- what it costs while the game runs
@fact("performance", "Draw calls", "separate jobs for the graphics card", "count", "counted", better="less", first=True,
      beware="An engine can draw copies of one mesh together, and takes more than one job for shadows")
def draws(m):
    return len(m.slots)


@fact("performance", "Fewest draw calls", "as many as it would need if everything that moves together and could share a picture were one part", "count", "worked out")
def fewest_draws(m):
    from measure import fewest_draws as fewest

    moving = {owner for entries in m.clips.entries.values() for owner, *_ in entries}
    return fewest(m.subject.parts, moving)[1]


@fact("performance", "Fit in at once", "how many of it a game can show at the same time before the place is heavy with nothing else in it", "count", "worked out", better="more", first=True,
      beware="By triangles and draw calls. Copies share their pictures, and lighter ones far off cost less")
def fit_in_at_once(m):
    place, where = LIMITS[m.target]["place"]
    from .shape import triangles

    room = dict(triangles=place["triangles"][0] // max(triangles(m).value, 1), draws=place["draws"][0] // max(len(m.slots), 1))
    least = min(room, key=room.get)
    return Known(room[least], note=f"by its {dict(triangles='triangles', draws='draw calls')[least]}, on {TARGETS[m.target]}, going by {where.split('. ')[0]}")


@fact("performance", "Ball around it", "how large the smallest ball is that holds it in every pose, from side to side. A game draws whatever has its ball in view", "metres", "measured",
      beware="Many engines take a ball around its box instead, which is up to 1.7 times as large", slow=True)
def ball_around_it(m):
    from .model import outermost

    points = np.concatenate([outermost(m.surface.points[np.unique(m.surface.corners)]), *(clip.rim for clip in (m.followed.values() if m.clips.entries else ()))])
    middle = points.mean(0)
    for step in range(1, 4000):  # toward whatever is farthest, by less and less. Badoiu and Clarkson showed that this ends at the smallest ball
        away = np.linalg.norm(points - middle, axis=1)
        middle = middle + (points[away.argmax()] - middle) / (step + 1)
    return 2 * float(np.linalg.norm(points - middle, axis=1).max())


@fact("performance", "Drawn over itself", "how many of its surfaces that face the camera lie behind each other on average. All but the nearest are drawn for nothing where a game doesn't sort them", "times", "measured", better="less",
      beware="From the front, both sides, the back and above. 1 is the least there is")
def drawn_over_itself(m):
    each = {}
    for name, side in ("front", (0, 0)), ("left", (90, 0)), ("back", (180, 0)), ("right", (270, 0)), ("above", (0, 90)):
        dot, _, toward, _ = m.eye(*side, 256).layers()
        shown = np.bincount(dot[toward]) if toward.any() else np.zeros(1)
        each[name] = float(shown[shown > 0].mean()) if (shown > 0).any() else 0.0
    top = max(each, key=each.get)
    return Known(float(np.mean(list(each.values()))), note=f"most from {'the ' * (top != 'above')}{top}, {each[top]:.2g}", each=each)


@fact("performance", "Corners it moves", "points the graphics card has to place anew for every picture, because bones or expressions pull at them", "count", "read", better="less")
def corners_it_moves(m):
    f, total = m.raw, 0
    for node in f.reached():
        for piece in f.told["meshes"][node["mesh"]]["primitives"] if "mesh" in node else ():
            if "skin" in node or piece.get("targets"):
                total += f.told["accessors"][piece["attributes"]["POSITION"]]["count"]
    return total


@fact("performance", "Kinds of shader", "different little programs the graphics card needs for it. Each is built the first time it's seen, and a game can stumble there", "count", "counted", better="less",
      beware="By what glTF says about each piece. An engine may split them further for its lights")
def kinds_of_shader(m):
    f, kinds = m.raw, set()
    materials = f.all("materials")
    for node in f.reached():
        for piece in f.told["meshes"][node["mesh"]]["primitives"] if "mesh" in node else ():
            told = materials[piece["material"]] if "material" in piece else {}
            maps = sorted(set(re.findall(r'"(\w+Texture)"', json.dumps(told))))
            kinds.add((tuple(maps), told.get("alphaMode", "OPAQUE"), told.get("doubleSided", False), tuple(sorted(told.get("extensions", {}))), "skin" in node, bool(piece.get("targets")), "COLOR_0" in piece["attributes"]))
    return len(kinds)


def _waits(m):
    """How long every frame took, in milliseconds."""

    def find():
        with open(m.given["timed"], encoding="utf-8") as file:
            text = file.read()
        try:
            told = json.loads(text)
            lists = [told] if isinstance(told, list) else [value for value in told.values() if isinstance(value, list)]
        except (ValueError, AttributeError):
            rows = [found for line in text.splitlines() if (found := re.findall(r"(?<![\w.])\d+(?:\.\d+)?(?:[eE][+-]?\d+)?", line))]
            lists = [[row[0] for row in rows]] * max(map(len, rows), default=0)
        if len(lists) != 1:
            raise Unsure(f"that holds {len(lists)} lists of numbers, and there's no telling which are the times. Give one number to a line")
        waits = np.array([float(one) for one in lists[0]])
        if not len(waits) or not (np.isfinite(waits) & (waits > 0)).all():
            raise Unsure("that isn't a list of how long each frame took, in milliseconds, one to a line")
        if np.median(waits) < 0.5:
            raise Unsure("by that list the game shows more than two thousand pictures a second. Give the times in thousandths of a second, not in seconds")
        return waits

    return m.keep("waits", find)


@fact("performance", "Typical frame", "how long the game waits for a picture on half of them, in thousandths of a second. 16.7 makes 60 a second", "", "measured", takes="timed", better="less", first=True,
      beware="Only holds for the machine, the size of the picture and the scene it was timed in")
def typical_frame(m):
    waits = _waits(m)
    middle = float(np.median(waits))
    return Known(round(middle, 3), f"{middle:.1f} ms", f"{1000 / waits.mean():.0f} a second on average, over {len(waits):,} pictures")


@fact("performance", "Slow frame", "how long all but one in a hundred pictures take at most. What lies beyond is what people feel as stutter, however good the average is", "", "measured", takes="timed", better="less", first=True,
      beware="Takes a run of a few hundred pictures")
def slow_frame(m):
    waits = _waits(m)
    if len(waits) < 100:
        raise Unsure(f"{len(waits)} pictures are too few to tell. Time a few hundred")
    slow = float(np.percentile(waits, 99, method="inverted_cdf"))
    return Known(round(slow, 3), f"{slow:.1f} ms", f"the worst took {waits.max():.1f} ms")


@fact("performance", "Late frames", "share of the pictures that took longer than there is time for at 60 a second", "share", "measured", takes="timed", better="less", beware="By more than a tenth. Clocks aren't more exact than that")
def late_frames(m):
    waits = _waits(m)
    late = waits > 1.1 * 1000 / 60
    run = max((len(list(some)) for is_late, some in groupby(late.tolist()) if is_late), default=0)
    return Known(float(late.mean()), note=f"up to {run} in a row" if run > 1 else "")


not_yet("time_to_load", "performance", "Time to load", "how long a game takes to open it", "it takes the engine and the machine it will be played on", "seconds")
not_yet("memory_in_the_game", "performance", "Memory in the game", "how much memory it takes once a game has opened it", "it takes the engine, which decides how pictures are squeezed. memory and shape_memory say what to expect", "megabytes")
