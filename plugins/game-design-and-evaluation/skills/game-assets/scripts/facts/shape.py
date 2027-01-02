"""The form of a model, as the grey clay shows it: its big forms, how it's put together, its fine forms, and the mesh that carries all that."""
from .fact import CLOSELY, Known, Nothing, Unsure, fact, np
from .say import listing, quantity, share, volume

PERSON = 1.75  # metres, as tall as the figure the studio stands beside a model
ASKEW = (37.3, 22.1), (128.9, -14.6), (251.7, 48.4)  # three sides nothing is lined up with, so that no edge runs along the dots
FLAT = "nothing about it has an inside: it's made of open sheets, or faces inward"


@fact("blocking", "Real size", "how big it stands in the game", "metres", "measured", first=True)
def size(m):
    wide, deep, tall = (m.high - m.low).tolist()
    odd = "" if 0.005 < max(wide, deep, tall) < 800 else ". Check its scale"
    return Known([wide, deep, tall], m.length(tall), f"{m.length(wide)} wide, {m.length(deep)} deep{odd}")


@fact("blocking", "Beside a person", f"how many times as tall as somebody of {PERSON} metres it is", "times", "worked out", goes_by=("size",))
def beside_a_person(m):
    return float(m.high[2] - m.low[2]) / PERSON


@fact("retopology", "Triangles", "flat pieces its surface is made of", "count", "counted", better="less", first=True, tells=True)
def triangles(m):
    import measure

    # An importer drops those without any size, so a game file is asked itself, unless it places its parts in a way only an importer follows.
    asis = m.gltf and "EXT_mesh_gpu_instancing" not in m.raw.all("extensionsUsed")
    stored, total = (m.raw.triangles(), m.raw.drawn()) if asis else (measure.stored(m.subject.parts), measure.triangles(m.subject.parts))
    heavy = total > 1_000_000 and m.role not in ("place", "master")
    return Known(total, note=f"{stored:,} of them stored, the rest are copies" if stored < total else "", skipped="it still has more than a million triangles, as many as a sculpt" if heavy else "")


@fact("retopology", "Corner points", "different places the corners of those triangles stand in", "count", "counted")
def corner_points(m):
    return len(np.unique(m.surface.corners))


@fact("retopology", "Faces with four sides", "share of its faces that have four, which is what people like to edit and what bends well", "share", "counted",
      beware="Every game file holds triangles only, so ask it of the .blend")
def four_sided(m):
    if not m.native:
        raise Nothing("only a Blender scene keeps faces with more than three sides")
    counts = np.zeros(3)
    for mesh in {part.owner.data for part in m.parts if part.owner.type == "MESH"}:
        sides = np.empty(len(mesh.polygons), np.int32)
        mesh.polygons.foreach_get("loop_total", sides)
        counts += np.bincount(np.clip(sides, 3, 5) - 3, minlength=3)
    if not counts.sum():
        raise Nothing("it has no meshes of its own")
    return Known(counts[1] / counts.sum(), note=f"{int(counts[0]):,} with three sides, {int(counts[1]):,} with four, {int(counts[2]):,} with more")


@fact("modelling", "Parts", "things it's put together from, each with a name of its own", "count", "counted")
def parts(m):
    different = len({part.owner.data for part in m.parts})
    return Known(len(m.parts), note=f"{different:,} different ones" if different < len(m.parts) else "")


@fact("retopology", "Heaviest part", "share of all its triangles that one part takes", "share", "counted")
def heaviest_part(m):
    if len(m.parts) < 2:
        raise Nothing("it's all one part")
    count = np.array([len(part.corners) for part in m.parts])
    room = np.bincount(m.of, m.wide, len(m.parts))
    top = int(count.argmax())
    order = np.argsort(-count)[:12]
    return Known(float(count[top] / count.sum()), note=f"{m.parts[top].name}, on {share(float(room[top] / room.sum()))} of the surface",
                 each={m.parts[i].name: float(count[i] / count.sum()) for i in order})


@fact("modelling", "Separate shells", "surfaces that hang together, each a skin of its own", "count", "counted", beware="Two that only touch count as two")
def shells(m):
    area = np.bincount(m.surface.shell, m.surface.area)
    return Known(len(m.surface.ids), note=f"the largest is {share(float(area.max() / area.sum()))} of the surface" if len(area) > 1 else "")


@fact("modelling", "Groups that touch", "sets of shells that touch each other or run through each other. Two sets have air between them that one can see", "count", "counted",
      beware="Closer than a thousandth of its size counts as touching")
def groups_that_touch(m):
    cluster, main = m.surface.clusters(m.surface.at_rest[1])
    many = len(np.unique(cluster))
    share_ = float(np.bincount(cluster[m.surface.shell], m.surface.area)[main] / m.surface.area.sum())
    return Known(many, note=f"the largest is {share(share_)} of the surface" if many > 1 else "")


@fact("modelling", "Stops just short", "pieces that end a little before what they were meant to touch", "count", "counted", first=True,
      beware="Looks for gaps between a thousandth and three hundredths of its size, on its 60 largest pieces. What is farther off is taken to float on purpose, and named beside the number")
def stops_just_short(m):
    s = m.surface
    found, clear, said = s.near_misses(), s.floating(), []
    if found:
        away, one, other = found[0]
        said.append(f"most of all {s.title(one)}, {m.length(away)} from {s.title(other)}, near {_spot(s.centers[one])}")
    if clear:
        said.append(f"{quantity(len(clear), 'piece')} farther off than {m.length(0.03 * m.size)}, such as {s.title(clear[0])} near {_spot(s.centers[clear[0]])}")
    return Known(len(found), note=". ".join(said))


@fact("modelling", "Open edges", "edges with a face on one side only, where one could look in behind the surface", "count", "counted",
      beware="Cloth, leaves and hair are open sheets on purpose, and a game copy is open wherever nobody can see it")
def open_edges(m):
    _, ends, count, _ = m.surface.edges  # everywhere.open_edges has them as lines
    rim = ends[count == 1]
    if not len(rim):
        return 0
    from measure import connected

    long = np.linalg.norm(np.subtract(*m.surface.points[rim].transpose(1, 0, 2)), axis=1)
    rims = np.unique(connected(len(m.surface.points), rim)[rim[:, 0]], return_inverse=True)[1].reshape(-1)
    size_ = np.bincount(rims, long)
    worst = rim[rims == size_.argmax()]
    return Known(len(rim), note=f"in {quantity(len(size_), 'rim')}, {m.length(float(long.sum()))} in all, the longest near {_spot(m.surface.points[worst].mean((0, 1)))}")


@fact("modelling", "Edges with too many faces", "edges where three or more faces meet, which no solid thing has and many tools stumble over", "count", "counted")
def overfull_edges(m):
    along, _, count, _ = m.surface.edges
    many = int((count > 2).sum())
    return Known(many, note=f"the largest face on one is on {m.surface.where(np.flatnonzero((count[along] > 2).any(1)))}" if many else "")


@fact("modelling", "Neighbours that disagree", "edges where the two faces beside each other face opposite ways, so that a game draws only one of them", "count", "counted")
def clashing_faces(m):
    along, _, count, balance = m.surface.edges
    odd = (count == 2) & (balance != 0)
    return Known(int(odd.sum()), note=f"the largest face on one is on {m.surface.where(np.flatnonzero(odd[along].any(1)))}" if odd.any() else "")


@fact("modelling", "Inside out", "closed shells whose faces look inward, so that a game shows their far side", "count", "counted", first=True, better="less", wrong=bool,
      beware="Only what a game draws from the front, for on anything drawn from both sides it doesn't show. A cartoon's ink outline is made that way on purpose and isn't counted")
def inside_out(m):
    from .surface import one_sided

    s, front = m.surface, one_sided(m)[m.surface.kept]
    kinds = {"faults": [], "outline": [], "both": []}
    for shell in s.inside_out:
        kinds["outline" if s.ink[shell[0]] else "faults" if front[shell].all() else "both"].append(shell)
    said = [f"the largest is {s.where(np.concatenate(kinds['faults']))}"] if kinds["faults"] else []
    said += [f"{quantity(len(kinds['both']), 'more shell')} {'is' if len(kinds['both']) == 1 else 'are'} drawn from both sides"] if kinds["both"] else []
    said += [f"{quantity(len(kinds['outline']), 'shell')} of an ink outline"] if kinds["outline"] else []
    return Known(len(kinds["faults"]), note=". ".join(said))


@fact("modelling", "Doubled faces", "triangles one can see that lie in the same plane as another one there and face the same way, so the two flicker", "count", "counted", first=True, better="less",
      beware="Within a fifty-thousandth of its size. Two that lie a little farther apart can flicker too, seen from far off")
def doubled_faces(m):
    s, all_ = m.surface, m.surface.coincident()
    if not len(all_):
        return 0
    # Inside something solid nobody sees them flicker. Of very many some are looked at, and stand for the rest.
    found = all_[np.linspace(0, len(all_) - 1, min(len(all_), 6000)).astype(int)]
    shown = found[_seen(m, found, 1)]
    if not len(shown):
        return 0
    owner, count = np.unique(s.origin[shown], return_counts=True)
    names = [f"{m.parts[i].name} {share(float(n / len(shown)))}" for i, n in sorted(zip(owner, count), key=lambda one: -one[1])]
    many = round(len(all_) * len(shown) / len(found))
    return Known(many, f"{'about ' if len(found) < len(all_) else ''}{many:,}", f"on {listing(names, 4)}, the largest {s.where(shown)}")


@fact("modelling", "Runs through itself", "share of its triangles that cut another one", "share", "counted",
      beware="Parts that are pushed into each other to join them do that on purpose, and nobody sees it")
def runs_through_itself(m):
    import ties

    s, (pairs, lines) = m.surface, m.surface.cuts
    if not len(pairs):
        return 0.0
    both, which, many = np.unique(np.sort(s.origin[pairs], axis=1), axis=0, return_inverse=True, return_counts=True)
    which, said = which.reshape(-1), []
    for i in ties.highest_first(many)[:4]:  # cuts.py --between says of two parts how deep that goes
        places, (one, other) = lines[which == i], (m.parts[j].name for j in both[i])
        middle = places[ties.highest(-np.linalg.norm(places - np.median(places, axis=0), axis=1))]
        said.append(f"{one} {'and ' + other if one != other else 'and itself'} {many[i]:,} near {_spot(middle)}")
    return Known(len(np.unique(pairs)) / len(s.corners), note=f"{quantity(len(pairs), 'crossing')}: {listing(said, 4)}" + (f", and {quantity(len(many) - 4, 'more pair')}" if len(many) > 4 else ""))


@fact("modelling", "Folds back on itself", "edges where the surface turns round by 150 degrees or more, so that one face lies on its neighbour", "count", "counted",
      beware="A blade or a thin wedge does that along its edge on purpose. In skin or cloth it's a crumpled place")
def folds_back(m):
    import ties

    sharp = np.flatnonzero(m.meets.turn >= 150)
    if not len(sharp):
        return 0
    worst = sharp[ties.highest(m.meets.long[sharp])]
    return Known(len(sharp), note=f"{m.length(float(m.meets.long[sharp].sum()))} in all, the longest on {m.parts[m.of[m.meets.one[worst]]].name} near {_spot(m.meets.ends[worst].mean(0))}")


@fact("modelling", "Loose points", "points no face uses, which weigh something and show nothing", "count", "counted")
def loose_points(m):
    if m.gltf:  # an importer throws them away before anybody can count them
        return m.raw.unused()
    loose = {part.name: len(part.points) - len(np.unique(part.corners)) for part in m.parts}
    loose = {name: n for name, n in loose.items() if n}
    return Known(sum(loose.values()), note="on " + listing(sorted(loose, key=loose.get, reverse=True), 4) if loose else "")


@fact("modelling", "Faces without any size", "triangles that are only a line or a point, so nothing of them shows", "count", "counted")
def empty_faces(m):
    from .eye import HANDFUL

    three = m.raw.world() if m.gltf else m.at  # an importer throws them away before anybody can count them
    least = (np.linalg.norm(three.max((0, 1)) - three.min((0, 1))) * 1e-7) ** 2
    return sum(int((np.linalg.norm(np.cross(some[:, 1] - some[:, 0], some[:, 2] - some[:, 0]), axis=1) / 2 <= least).sum()) for some in np.array_split(three, len(three) // HANDFUL + 1))


@fact("retopology", "Slivers", "share of its triangles that are more than 20 times as long as they are high, which shade badly and cost more than they show", "share", "counted")
def slivers(m):
    m.at_most(CLOSELY)
    solid = m.wide > (m.size * 1e-7) ** 2
    long = np.max([np.linalg.norm(m.at[:, i] - m.at[:, i - 1], axis=1) for i in range(3)], 0)
    thin = np.flatnonzero(solid & (long * long > 20 * 2 * m.wide))
    if not len(thin):
        return 0.0
    return Known(len(thin) / int(solid.sum()), note=f"the longest is on {m.where(thin[long[thin].argmax()])}")


@fact("retopology", "Size of its triangles", "how wide a typical one is. Half of the surface is made of larger ones", "metres", "measured")
def triangle_size(m):
    small, middle, large = _widths(m)
    return Known(middle, note=f"from {m.length(small)} on the finest tenth of the surface to {m.length(large)} on the coarsest")


def _widths(m):
    """How wide its triangles are on the finest tenth of its surface, on half of it and on all but the coarsest tenth, each as wide as one of that area with three equal sides."""
    order = np.argsort(m.wide)
    ends = np.searchsorted(np.cumsum(m.wide[order]), np.array([0.1, 0.5, 0.9]) * m.wide.sum()).clip(0, len(order) - 1)
    return np.sqrt(m.wide[order[ends]] * 4 / 3**0.5).tolist()


@fact("blocking", "Area of its surface", "area of all its faces, hidden ones too", "square metres", "measured")
def surface_area(m):
    return float(m.wide.sum())


@fact("blocking", "Space it fills", "volume of everything solid about it. What runs into each other counts once, and a hollow nobody can get into doesn't", "cubic metres", "measured",
      beware="Counted along lines from three sides. Where those disagree it has openings, and then there's no telling what is inside")
def space_it_fills(m):
    found = [m.filled(*side) for side in ASKEW]
    if not max(found):
        raise Nothing(FLAT)
    if max(found) > 1.1 * min(found):
        raise Unsure(f"from one side it seems to fill {volume(max(found), m.imperial)} and from another {volume(min(found), m.imperial)}, because it isn't closed")
    return float(np.mean(found))


# Seen from the side somebody who stands takes 0.23 of their skin, and from the front 0.35, by Fanger's table for how much sun falls on people. It's _FP_TABLE_STANDING in
# https://github.com/CenterForTheBuiltEnvironment/pythermalcomfort/blob/development/pythermalcomfort/models/solar_gain.py
FLAT_AS_A_BOARD = 0.23 / 0.35 / 2


@fact("blocking", "Depth", "how deep it is for its width: how much of the view it takes from its left side, against how much from the front. 1 is as deep as it is wide, and somebody who stands has about 0.65. "
      "The note says so where it's flat, as if cut from a board, however good it looks from the front",
      "times", "measured", first=True, beware="A low number can also be something wide, such as a bench. A sword, a sign or a door is flat on purpose. What is long from front to back, such as an animal, is over 1")
def depth(m):
    wide, deep, tall = (m.high - m.low).tolist()
    if min(tall, max(wide, deep)) < 1e-6 * m.size:
        raise Nothing("it lies flat")
    front, side = m.spread_out(0).sum(1) * wide, m.spread_out(90).sum(1) * deep  # how wide it is at each height
    if not front.any():
        raise Nothing("it can't be seen from the front")
    each = {}
    for name, rows in zip(("top", "middle", "bottom"), np.array_split(np.arange(len(front)), 3)):
        if front[rows].sum() > 0.02 * front.sum():
            each[name] = float(side[rows].sum() / front[rows].sum())
    whole, thin = float(side.sum() / front.sum()), min(each, key=each.get)
    above = m.spread_out(0, 90).sum() * wide * deep / (front.sum() * tall)  # against the front, which is how deep it is for its height
    said = [] if whole > 1.02 * FLAT_AS_A_BOARD else ["flat"] if above < 1.02 * FLAT_AS_A_BOARD else ["wide, not flat"]
    said += [f"its {thin} third is thinner, {each[thin]:.2g}x"] if each[thin] < 0.7 * whole else []
    return Known(whole, note=". ".join(said), each=each)


@fact("blocking", "Proportions", "how wide it is for its height, seen from the front", "times", "measured", of=("model", "picture"),
      beware="In a picture that's the front on a sheet of sides, or else the largest figure, from wherever it's seen")
def proportions(m):
    if m.kind == "picture":
        wide, tall, _ = m.front
        return wide / tall
    wide, deep, tall = (m.high - m.low).tolist()
    if tall < 1e-9:
        raise Nothing("it lies flat")
    return Known(wide / tall, note=f"and {deep / tall:.3g} times its height deep")


@fact("blocking", "Fills its outline", "share of the box around it that it covers, seen from the front", "share", "measured", of=("model", "picture"),
      beware="Spread arms and open wings cover little of theirs")
def fills_its_outline(m):
    if m.kind == "picture":
        return m.front[2]
    wide, deep, tall = m.high - m.low
    if min(wide, tall) < 1e-6 * m.size:
        raise Nothing("it lies flat")
    each = {name: float(m.spread_out(round_, up).mean()) for name, round_, up, side in (("front", 0, 0, wide), ("left side", 90, 0, deep), ("above", 0, 90, deep)) if side > 1e-6 * m.size}
    return Known(each["front"], note=", ".join(f"{share(part)} from {'the ' * (name != 'above')}{name}" for name, part in each.items() if name != "front"), each=each)


@fact("blocking", "Left matches right", "share of its surface that lies where the mirror image of its other side does", "share", "sampled",
      beware="Whatever is only in one hand counts against it. To within a hundredth of its size")
def left_matches_right(m):
    spots, tree = m.spots(2000), m.surface.tree

    def alike(axis):
        """The best mirror across this axis: at the origin, the middle of the model or the middle of its surface."""
        tried = {round(float(at), 6) for at in (0, (m.low + m.high)[axis] / 2, np.median(spots.points[:, axis]))}
        return max((_near(tree, _mirrored(spots.points, axis, at), 0.01 * m.size), -abs(at), at) for at in tried)

    across, _, at = alike(0)
    along = alike(1)[0]
    note = f"its middle is at X {m.length(at)}" if abs(at) > 0.005 * m.size and across > 0.8 else ""
    if along > across + 0.1:
        note = f"front and back match better, {share(along)}, as if it faced sideways"
    return Known(across, note=note)


def _mirrored(points, axis, at):
    out = points.copy()
    out[:, axis] = 2 * at - out[:, axis]
    return out


def _near(tree, points, reach):
    return float(np.mean([tree.find_nearest(point, reach)[0] is not None for point in points.tolist()]))


@fact("blocking", "Would it stand", "how far inside the ground it stands on its weight lies. Below 0 it would tip over", "metres", "worked out",
      beware="Takes it to be as heavy everywhere, and lets it lean by up to 5 degrees until it stands on three points")
def would_it_stand(m):
    view, (thick, near), front, above = m.eye(0, 90, 256), m.solid(0, 90), m.filled(0, 0), m.filled(0, 90)
    if not front and not above:
        raise Nothing(FLAT)
    if max(front, above) > 1.15 * min(front, above):
        raise Unsure("it isn't closed, so there's no telling where its weight is")
    dot = np.flatnonzero(thick)
    places = np.stack([(dot % view.dots + 0.5 - view.dots / 2) * view.step, (view.dots / 2 - dot // view.dots - 0.5) * view.step, near[dot]], 1)
    weight = (thick[dot, None] * places).sum(0) / thick.sum() + view.middle
    points, way = m.hull
    # It comes to rest on whichever side of a skin stretched around it has the weight above it. Left alone it rolls onto the nearest such side.
    lean, leans = np.degrees(np.arccos(np.clip(-way[:, 2], -1, 1))), 180.0
    for i in np.argsort(lean)[:2000]:
        reach, turn = _held(points[points @ way[i] > (points @ way[i]).max() - m.size / 1000], weight, way[i])
        if reach.min() > 0:
            leans = float(lean[i])
            break
    if leans > 5:  # then what counts is how it stands now, on whatever is lowest
        reach, turn = _held(points[points[:, 2] < m.low[2] + m.size / 1000], weight, np.array([0, 0, -1.0]))
    inside, (x, y) = float(reach.min()), turn[reach.argmin()][:2]
    side = ("left" if x > 0 else "right") if abs(x) > abs(y) else "back" if y > 0 else "front"
    if leans > 5:
        inside = min(inside, -1e-3 * m.size)
        return Known(inside, f"no, by {m.length(-inside)}", f"it falls toward its {side}, by {leans:.0f}°")
    leaning = f"once it leans by {leans:.1f}°" if leans > 0.1 else ""
    return Known(inside, f"yes, by {m.length(inside)}", ". ".join(filter(None, (leaning, f"it tips most easily toward its {side}" if inside < 0.8 * np.median(reach) else ""))))


def _held(feet, weight, down):
    """How far the outermost of the points it stands on is from under its weight, in every direction along the ground, and those directions. Below 0 there's nothing on that side to hold it."""
    x = np.cross(down, (0, 1, 0) if abs(down[1]) < 0.9 else (1, 0, 0))
    x /= np.linalg.norm(x)
    around = np.radians(np.arange(0, 360, 0.25))
    ways = np.cos(around)[:, None] * x + np.sin(around)[:, None] * np.cross(down, x)
    return (feet @ ways.T).max(0) - ways @ weight, ways


@fact("blocking", "Places it stands on", "separate spots where it touches the ground", "count", "counted", beware="Spots closer together than a fiftieth of its size count as one foot")
def stands_on(m):
    from mathutils.kdtree import KDTree
    from measure import connected

    s = m.surface
    down = np.zeros(len(s.points), bool)
    down[s.corners] = True
    down &= s.points[:, 2] <= m.low[2] + m.size / 1000
    ends = s.edges[1]
    spots, of = np.unique(connected(len(s.points), ends[down[ends].all(1)])[down], return_inverse=True)
    middles = np.stack([np.bincount(of.reshape(-1), s.points[down, axis]) for axis in (0, 1)], 1) / np.bincount(of.reshape(-1))[:, None]
    tree = KDTree(len(spots))
    for i, (x, y) in enumerate(middles.tolist()):
        tree.insert((x, y, 0), i)
    tree.balance()
    near = [(i, j) for i, (x, y) in enumerate(middles.tolist()) for _, j, _ in tree.find_range((x, y, 0), 0.02 * m.size)]
    return len(np.unique(connected(len(spots), np.array(near))))


@fact("modelling", "Thinnest", "how thick its thinnest places are. A twentieth of its surface is thinner", "metres", "sampled",
      beware="Open sheets have no thickness and are left out")
def thinnest(m):
    if not m.closed.any():
        raise Nothing("it's made of open sheets, which have no thickness")
    spots, tree, found = m.spots(1500, m.closed), m.tree, []
    for point, way in zip(spots.points, -spots.facing):
        inside, start, gone = 1, point + way * m.size * 1e-5, m.size * 1e-5
        for _ in range(64):
            hit, normal, _, far = tree.ray_cast(start.tolist(), way.tolist())
            if hit is None:
                break
            gone += far
            inside += -1 if np.dot(normal, way) > 0 else 1
            if inside <= 0:
                found.append(gone)
                break
            start, gone = np.array(hit) + way * m.size * 1e-5, gone + m.size * 1e-5
    if len(found) < 100:
        raise Nothing("too few places have another side")
    thin, usual = np.percentile(found, [5, 50]).tolist()
    return Known(thin, note=f"typically {m.length(usual)}")


@fact("modelling", "Not closed", "share of its surface on shells one could get into: sheets without any thickness, and solids with a face missing", "share", "measured",
      beware="Cloth and leaves are sheets on purpose, and a game copy leaves out faces nobody can see")
def not_closed(m):
    return float(m.wide[~m.closed].sum() / m.wide.sum())


@fact("retopology", "Hidden surface", "share of its surface nobody can see from anywhere outside, or from inside a room of it", "share", "sampled", better="less",
      beware="It may be there on purpose, for a lid that opens or a mouth that talks")
def hidden_surface(m):
    from gde.game import _Eyes

    spots, eyes = m.spots(1500), _Eyes(m.surface.points, m.solid_ones, m.size, 40)
    seen = [eyes.see(point[None], way) or eyes.see(point[None], -way) for point, way in zip(spots.points, spots.facing)]
    return 1 - float(np.mean(seen))


@fact("retopology", "Hidden triangles", "share of its triangles nobody can see from anywhere outside, or from inside a room of it", "share", "sampled", better="less",
      beware="They may be there on purpose, for a lid that opens or a mouth that talks")
def hidden_triangles(m):
    some = np.random.default_rng(0).permutation(np.flatnonzero(~m.surface.ink))[:1200]
    return 1 - float(_seen(m, some, 1, -1).mean())


def _seen(m, some, *sides):
    """Which of some triangles of m.surface anybody can see at one of four places on them, from outside or from inside a room. sides: 1 for their front, -1 for their back."""
    from gde.game import _Eyes

    s, eyes = m.surface, _Eyes(m.surface.points, m.solid_ones, m.size, 40)
    inner = np.array([(1, 1, 1), (4, 1, 1), (1, 4, 1), (1, 1, 4)]) / np.array([[3], [6], [6], [6]])
    return np.array([any(eyes.see(inner @ s.points[s.corners[one]], way * side) for side in sides) for one, way in zip(some, m.facing(s.kept[some]))], bool)


@fact("modelling", "Corners in one step", "share of its corners, by length, that turn 60 degrees or more at once. Real edges are a little round, and that is what catches the light", "share", "measured",
      beware="A normal map can round them without any shape")
def corners_in_one_step(m):
    long, turn = m.meets.long, m.meets.turn
    if not long[turn > 20].sum() > 0:
        raise Nothing("it has no corners")
    return float(long[turn >= 60].sum() / long[turn > 20].sum())


@fact("retopology", "Shaded as if cut", "share of its gentle curves, by length, that are shaded as hard edges, so that round things look cut from flat pieces", "share", "measured",
      beware="Some styles want exactly that")
def shaded_as_if_cut(m):
    from measure import faceted

    m.at_most(CLOSELY)
    return float(faceted(m.subject.parts))


@fact("blocking", "Big, middle and small", "share of its surface on big pieces, at least a third as large as the whole. A shape reads well when a few big ones carry it and the small ones are few", "share", "measured",
      beware="Middle ones are a tenth of its size or more. One skin that was never taken apart counts as one big piece")
def big_middle_and_small(m):
    s = m.surface
    across = np.linalg.norm(np.subtract(*s.boxes()), axis=1) / m.size
    area, each = np.bincount(s.shell, s.area, len(across)) / s.area.sum(), {}
    for name, least, most in ("big", 1 / 3, np.inf), ("middle", 0.1, 1 / 3), ("small", 0, 0.1):
        each[name] = float(area[(across >= least) & (across < most)].sum())
    return Known(each["big"], note=f"{share(each['middle'])} on middle ones, {share(each['small'])} on small ones", each=each)


@fact("blocking", "Gaps in its outline", "share of what a band stretched around its outline would hold that is empty, seen from the front. Spread legs, raised arms and open handles make a shape easy to tell from afar", "share", "measured",
      beware="0 is a plain block. A model that is told by its colours can do without")
def gaps_in_its_outline(m):
    each = {name: _gaps(m.outline(*side)) for name, side in (("front", (0, 0)), ("left side", (90, 0)), ("above", (0, 90)))}
    return Known(each["front"], note=f"{share(each['left side'])} from the left side, {share(each['above'])} from above", each=each)


def _gaps(covered):
    """The share of the smallest shape without dents around some dots that they leave empty."""
    rows = np.flatnonzero(covered.any(1))
    if not len(rows):
        return 0.0
    left, right = covered[rows].argmax(1), covered.shape[1] - covered[rows][:, ::-1].argmax(1)
    corners = np.unique(np.concatenate([np.stack([x, y], 1) for x in (left, right) for y in (rows, rows + 1)]), axis=0).tolist()

    def half(points):
        out = []
        for p in points:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) <= (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]):
                out.pop()
            out.append(p)
        return out[:-1]

    x, y = np.array(half(corners) + half(corners[::-1]), float).T
    room = abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2
    return float(1 - covered.sum() / room)


@fact("blocking", "How high its weight is", "how far up the middle of its weight lies, as a share of its height. Low looks steady, high looks as if it could topple or leap", "share", "worked out",
      beware="Takes it to be as heavy everywhere")
def how_high_its_weight_is(m):
    view, (thick, _), front, side = m.eye(0, 0, 256), m.solid(0, 0), m.filled(0, 0), m.filled(90, 0)
    if not front and not side:
        raise Nothing(FLAT)
    if max(front, side) > 1.15 * min(front, side):
        raise Unsure("it isn't closed, so there's no telling where its weight is")
    if m.high[2] - m.low[2] < 1e-9:
        raise Nothing("it lies flat")
    rows = thick.reshape(view.dots, view.dots).sum(1)
    up = view.middle[2] + (view.dots / 2 - 0.5 - (rows * np.arange(view.dots)).sum() / rows.sum()) * view.step
    return float((up - m.low[2]) / (m.high[2] - m.low[2]))


@fact("modelling", "Crumbs", "bits smaller than a fiftieth of its size that touch nothing, as models made by a machine often leave behind", "count", "counted", better="less",
      beware="Sparks, drops and stars float on purpose")
def crumbs(m):
    s = m.surface
    cluster, main = s.clusters(s.at_rest[1])
    low, high = s.boxes()
    labels, of = np.unique(cluster, return_inverse=True)
    least, most = np.full((len(labels), 3), np.inf), np.full((len(labels), 3), -np.inf)
    np.minimum.at(least, of.reshape(-1), low)
    np.maximum.at(most, of.reshape(-1), high)
    tiny = labels[(np.linalg.norm(most - least, axis=1) < 0.02 * m.size) & (labels != main)]
    mine = np.flatnonzero(np.isin(cluster[s.shell], tiny))
    return Known(len(tiny), note=f"the largest is {s.where(mine)}" if len(tiny) else "")


@fact("modelling", "Placed copies", "parts that are one mesh put there again, which costs no room in the file", "count", "counted", better="more")
def placed_copies(m):
    from collections import Counter

    times, first = Counter(), {}
    for part in m.parts:
        data = part.owner.data
        times[data] += 1
        first.setdefault(data, part.name)
    many = [f"{first[data]} {n} times" for data, n in times.most_common() if n > 1]
    return Known(len(m.parts) - len(times), note=listing(many, 4))


@fact("modelling", "Pivots far off", "parts whose turning point lies farther from them than they are large, so a game can't open, turn or swing them by it", "count", "measured", better="less",
      beware="Skin turns about its bones and isn't counted, and neither is a model in one part: see off_its_middle")
def pivots_far_off(m):
    loose = [part for part in m.parts if part.owner.type == "MESH" and not any(mod.type == "ARMATURE" for mod in part.owner.modifiers)]
    if len(m.parts) < 2 or not loose:
        raise Nothing("it's all one part" if len(m.parts) < 2 else "its skeleton carries all of it")
    far = {}
    for part in loose:
        low, high, pivot = part.points.min(0), part.points.max(0), part.placed[:, 3]
        gap = float(np.linalg.norm(pivot - np.clip(pivot, low, high)))
        if gap > max(np.linalg.norm(high - low), 1e-4 * m.size):
            far[part.name] = gap
    order = sorted(far, key=far.get, reverse=True)
    return Known(len(far), note=listing([f"{name} by {m.length(far[name])}" for name in order], 3), each=far)


@fact("modelling", "Uneven scales", "parts that are placed larger one way than another, or mirrored. Their children, their light and what bumps into them go wrong in many engines", "count", "read", better="less")
def uneven_scales(m):
    names = []
    for part in m.parts:
        size = np.linalg.norm(part.placed[:, :3], axis=0)
        if np.ptp(size) > 1e-3 * size.max() or np.linalg.det(part.placed[:, :3]) < 0:
            names.append(part.name)
    return Known(len(names), note=listing(list(dict.fromkeys(names)), 5))


@fact("modelling", "Steps left open", "changes Blender still works out each time, such as a bevel or a mirror, which can be altered or taken back", "count", "counted", beware="A skeleton isn't counted")
def steps_left_open(m):
    if not m.native:
        raise Nothing("only a Blender scene keeps them. Any other file holds what came out")
    kinds = {}
    for ob in {part.owner for part in m.parts}:
        for mod in ob.modifiers:
            if mod.type != "ARMATURE":
                kinds[mod.type.lower().replace("_", " ")] = kinds.get(mod.type.lower().replace("_", " "), 0) + 1
    return Known(sum(kinds.values()), note=listing([f"{name} {n} times" if n > 1 else name for name, n in sorted(kinds.items(), key=lambda one: -one[1])], 6))


@fact("sculpting", "Fine forms", "how far its surface turns within a hundredth of its size, on average. Folds, wrinkles, scratches and every edge add to it", "degrees", "sampled", first=True, tells=True,
      beware="Of the shape alone. What a normal map adds is painted_relief")
def fine_forms(m):
    turns = {name: _turns(m, near) for name, near in (("a hundredth", 0.01), ("a thirtieth", 0.03), ("a tenth", 0.1))}
    each = {name: float(turn.mean()) for name, turn in turns.items()}
    fine = turns["a hundredth"]
    painted = np.isfinite(m.paint.relief(m.all_over)).any()
    return Known(each["a hundredth"], note=f"more than 5° on {share(float((fine > 5).mean()))} of it, and {each['a tenth']:.0f}° within a tenth of its size", each=each,
                 skipped="" if each["a hundredth"] >= 0.5 or painted else "it has no fine forms, neither in its shape nor painted on")


def _turns(m, near):
    """How far the surface turns from each of many places to those around it, up to near, a share of its size, away: the average angle, in degrees."""
    # So many that some fifty lie within reach of each. A bit that somebody left a mile away makes everything else tiny, and then all of them would.
    tree, spots = m.neighbours(int(np.clip(50 * m.wide.sum() / (np.pi * (near * m.size) ** 2), 500, 150_000)))
    ways, found = spots.facing, []
    for i in np.linspace(0, len(ways) - 1, 1500).astype(int):
        beside = np.array([j for _, j, _ in tree.find_range(spots.points[i], near * m.size)])
        alike = ways[beside] @ ways[i]
        alike = alike[alike > 0]  # the far side of something thin faces the other way
        found.append(np.degrees(np.arccos(np.minimum(alike, 1))).mean())
    return np.array(found)


@fact("sculpting", "Finest mark it can hold", "how wide a scratch has to be for its mesh to show it where it is finest: two triangles across", "metres", "worked out",
      beware="A normal map can show finer ones: see dots_a_metre")
def finest_mark(m):
    return 2 * _widths(m)[0]


@fact("sculpting", "Levels it was sculpted in", "how often its surface was divided to be sculpted, each time into four times as many faces. The lower levels stay, to pose or change it", "count", "read",
      beware="Counts Blender's Multiresolution steps. A sculpt that was made on one dense mesh has none")
def sculpted_in_levels(m):
    if not m.native:
        raise Nothing("only a Blender scene keeps them")
    each = {part.name: mod.total_levels for part in m.parts for mod in part.owner.modifiers if mod.type == "MULTIRES"}
    return Known(max(each.values(), default=0), "" if each else "none", note=listing([f"{name} {n}" for name, n in each.items()], 4), each=each)


@fact("retopology", "Points it could do without", "share of its points that could go without its shape changing at all, because they lie in the middle of something flat or on a straight edge", "share", "measured", better="less",
      beware="Some may be needed to carry paint, light or a bend at a joint")
def points_it_could_do_without(m):
    s = m.surface
    along, ends, count, _ = s.edges
    crease = count != 2
    way = m.facing(s.kept)
    a, b, two = s.beside
    crease[two] = np.einsum("ij,ij->i", way[a // 3], way[b // 3]) < np.cos(np.radians(0.02))  # what bulges by less than a hair in a hundred metres
    clash = np.flatnonzero((count == 2) & ~np.isin(np.arange(len(count)), two))
    crease[clash] = True  # its two faces disagree about which way is out
    ends = ends[crease]
    # Where exactly two creases meet and go on straight, the point between them holds nothing.
    meet = np.bincount(ends.ravel(), minlength=len(s.points))
    long = s.points[ends[:, 1]] - s.points[ends[:, 0]]
    long /= np.maximum(np.linalg.norm(long, axis=1), 1e-30)[:, None]
    away = np.zeros_like(s.points)
    np.add.at(away, ends[:, 0], long)
    np.subtract.at(away, ends[:, 1], long)  # straight on, the two cancel out
    used = np.zeros(len(s.points), bool)
    used[s.corners] = True
    idle = used & ((meet == 0) | (meet == 2) & (np.linalg.norm(away, axis=1) < np.radians(0.02)))
    return Known(float(idle.sum() / used.sum()), note=f"{int(idle.sum()):,} of {int(used.sum()):,}" if idle.any() else "")


@fact("retopology", "Corners in its curves", "how far a curve turns from one triangle to the next where it is shaded as round. Up to about 10 its outline looks round, over 30 one counts the corners", "degrees", "measured", better="less",
      beware="The middle of all such edges, by length")
def corners_in_its_curves(m):
    long, turn, soft = m.meets.long, m.meets.turn, m.meets.soft
    round_ = soft & (turn > 0.02) & (turn < 75)
    if not long[round_].sum() > 0:
        raise Nothing("nothing on it is shaded as round")
    order = np.argsort(turn[round_])
    half = np.searchsorted(np.cumsum(long[round_][order]), np.array([0.5, 0.95]) * long[round_].sum()).clip(0, len(order) - 1)
    middle, sharp = turn[round_][order[half]].tolist()
    return Known(middle, note=f"{sharp:.0f}° on the coarsest twentieth")


@fact("retopology", "Cut down from", "how many triangles the heavier model it was made from has for each one of its own", "times", "read", beware="By the record game.py leaves beside what it makes")
def cut_down_from(m):
    told = m.record
    if not (told.get("master") or {}).get("triangles") or not told.get("game_triangles"):
        raise Nothing("no record beside it says what it was made from")
    return Known(told["master"]["triangles"] / told["game_triangles"], note=f"from {told['master']['triangles']:,} to {told['game_triangles']:,}")


def _spot(point):
    from measure import spot

    return spot(point)
