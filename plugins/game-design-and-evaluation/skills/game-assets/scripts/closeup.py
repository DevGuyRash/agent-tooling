"""One part alone and in place, through exactly the same lens. Runs in look.py's private Blender."""

import json
import math

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

import measure
import neighbours
from looks.survey import plates
from measure import Problem, listing, spot
from photo import solids
from photo.parts import Selection, sources
from photo.neighbours import Surroundings, caption, labels
import picture
import revisions
from rigs import framing
import studio
from ties import highest

SIDES = (*studio.SIDES[:-1], *studio.CORNERS, ("Bottom", 0, -90))
WAYS = (*SIDES, *(("below", angle, -35) for angle in (45, 135, 225, 315)))


def tree(points, corners):
    used, at = np.unique(corners, return_inverse=True)
    return BVHTree.FromPolygons(points[used].tolist(), at.reshape(-1, 3).tolist(), all_triangles=True)


def clear(place, way, size, *surfaces):
    """Whether nothing stands between this place on something so large and a camera that way. Blender's trees count in single precision, which gets coarser with the distance from the middle
    of the scene. So the farther out, the farther off its surface a sight begins, or the surface would stand in its own way."""
    start = place + way * (size * 1e-6 + np.abs(place).max() * 3e-6)
    return all(surface.ray_cast(start, way)[0] is None for surface in surfaces)


def samples(points, corners, count=6000):
    """Spread the same number of sights over a box as over a sculpture, in proportion to area."""
    cross = solids.across(points[corners])
    areas = np.linalg.norm(cross, axis=1)
    through = np.cumsum(areas)
    if not through[-1]:
        raise Problem("this part has no surface area")
    which = np.searchsorted(through, (np.arange(count) + 0.5) * (through[-1] / count))
    a, b, c = points[corners[which]].transpose(1, 0, 2)
    u, v = np.random.default_rng(0).random((2, count, 1))
    return a + np.sqrt(u) * ((b - a) * v + (c - a) * (1 - v)), cross[which] / areas[which, None]


def tilted(around, up, normals):
    """A sheet seen exactly edge on would disappear. Step a little to one side of that view."""
    way = framing.toward(around, up)
    if np.mean(np.abs(normals @ way)) >= 0.12:
        return around, up
    normal = normals[0]
    way += normal * (0.5 if normal @ way >= -1e-7 else -0.5)
    x, y, z = way
    return round(math.degrees(math.atan2(x, -y))) % 360, round(math.degrees(math.atan2(z, math.hypot(x, y))))


def together_from(own, beside, aim, width, far, other_way=None):
    """Pick a side showing both surfaces. For a second look favour directions across the first."""
    across = np.linspace(-0.36, 0.36, 8) * width

    def score(side):
        right, high, way = framing.axes(*side[1:]).T
        eye = aim + way * far
        here, there = 0, 0
        for origin in (eye + across[:, None, None] * right + across[None, :, None] * high).reshape(-1, 3):
            a = own.ray_cast(origin, -way)[3]
            b = beside.ray_cast(origin, -way)[3]
            if a is not None and (b is None or a < b):
                here += 1
            elif b is not None:
                there += 1
        different = 1 if other_way is None else 2 - abs(other_way @ way)
        return (min(here, there) + 0.25 * clear(aim, way, width, own, beside)) * different

    return WAYS[highest([score(side) for side in WAYS])][1:]


class Context:
    """Surfaces in the right column. Only the surroundings can cover an otherwise visible point.
    For labels, the part itself can also hide a neighbour."""
    def __init__(self, body, points, ids, selected, shown, coloured):
        together = body.corners[shown]
        self.points = points[np.unique(together)]
        self.ids = ids[shown]
        others = body.corners[shown & ~selected]
        self.rest = tree(points, others) if len(others) else None
        self.labels = tree(points, together) if coloured and self.rest else None


def plan(selection, extent, graph, styles, coloured, patch, notes):
    """Measure the union of what's visible through the cameras we'll actually use, separately for each column."""
    body, selected = selection.body, selection.selected
    requested, wanted = selection.requested, selection.wanted
    points = body.points * measure.unit()
    ids = graph.groups.ids[np.searchsorted(body.faces_at[1:], body.face, side="right")]
    ids[selected] = 0
    shown = np.isin(ids, [i for i, style in styles.items() if style["shown"]])
    far = extent * 1.1
    if patch:
        shown, extended = patch.limit(body, selected, ids, shown, graph, styles, notes)
    mine = body.corners[selected]
    own = tree(points, mine)
    local = Context(body, points, ids, selected, shown, coloured)
    part = points[np.unique(mine)]
    low, high = part.min(0), part.max(0)
    centre, size = (low + high) / 2, float(np.linalg.norm(high - low))
    dots, normals = samples(points, mine)
    seen, together = np.zeros((2, len(dots)), bool)
    views = []

    def take(name, around, up, aim, width, neighbour=None, beside=None, context=local):
        if neighbour is None:
            beside = context.rest
        turn = framing.axes(around, up)
        back = turn[:, 2]
        here = np.abs((dots - aim) @ turn[:, :2]).max(1) < width / 2
        square = np.abs(normals @ back) > 0.12
        alone = np.array([i for i in np.flatnonzero(here & square) if clear(dots[i], back, size, own)], int)
        there = np.array([i for i in alone if clear(dots[i], back, size, beside)], int) if beside else alone
        seen[alone] = True
        if neighbour is None and context is local:  # a join or a wider context is a different test
            together[there] = True
        spots = labels(context.labels, context.ids, aim, width, (around, up), far) if neighbour is None else []
        views.append(dict(view=name, around=around, up=up, centre_m=aim.tolist(), width_m=float(width), neighbour_id=neighbour, spots=spots, across=context is not local,
                          neighbour=(requested or graph.names[neighbour]) if neighbour is not None else None,
                          visible_percent=round(100 * len(there) / len(alone), 1) if len(alone) else None))

    for name, around, up in SIDES:
        angles = tilted(around, up, normals)
        if (around, up) != angles:
            name, (around, up) = name + " tilted", angles
        projected = (part - centre) @ framing.axes(around, up)[:, :2]
        take(name, around, up, centre, np.abs(projected).max() * 2.5)
    if patch:
        stretches = [("Patch", local)]
        if (extended & ~shown).any():
            stretches.append(("Across", Context(body, points, ids, selected, extended, coloured)))
        for side, az, el in (("front", 25, 32), ("back", 205, -32)):
            for name, context in stretches:
                aim, span = studio.projected_bounds(context.points, az, el)
                take(f"{name}, {side}", az, el, aim, span * 1.1, context=context)
    else:
        low, high = local.points.min(0), local.points.max(0)
        span = float(np.linalg.norm(high - low))
        if size < span / 2 or (coloured and local.rest):
            name = "Whole" if shown.all() else "Group"
            take(name, 35, 20, (low + high) / 2, span * 1.1)
            take(name + ", back", 215, -20, (low + high) / 2, span * 1.1)
    ordinary = len(views)
    boundary = shown & ~selected if wanted is None else wanted
    others = body.corners[boundary]
    owners = ids[boundary]
    rest = local.rest if wanted is None else tree(points, others)
    # Where it meets each of them. One neighbour's place never stands in for another's, however close together they are.
    joins, neighbours = graph.meetings(patch.boundary if patch else boundary)
    if patch:
        inside = patch.inside(joins) & np.isin(neighbours, np.unique(owners))
        joins, neighbours = joins[inside], neighbours[inside]
    gap = None
    if requested and not len(joins):
        # A missing contact may be the very fault the maker is looking for.
        hits = [rest.find_nearest(point) for point in dots]
        best = highest([-hit[3] for hit in hits])
        joins = np.array([(dots[best] + hits[best][0]) / 2])
        neighbours = owners[[hits[best][2]]]
        gap = hits[best][3]
    visited = set()
    distance = np.zeros(len(joins))
    # Look for a side where the two surfaces can actually be seen together. Looking straight at a lid can hide every bit of the box.
    for number in range(1, 5):
        if not len(joins):
            break
        pick = highest(distance / size + 2 * ~np.isin(neighbours, list(visited)))
        aim, neighbour = joins[pick], int(neighbours[pick])
        next_to = others[owners == neighbour]
        beside = rest if len(next_to) == len(others) else tree(points, next_to)
        other = points[np.unique(next_to)]
        span = np.linalg.norm(np.ptp(other, axis=0))
        width = min(size * 0.42, span * 1.3) if span else size * 0.42
        if gap is not None:
            width = max(width, gap * 2)
        around, up = together_from(own, beside, aim, width, far)
        if neighbour not in visited and (requested or span > size * 2):
            # See the entire smaller piece and where it sits, from a second angle if possible.
            small = part if size <= span else other
            middle = (small.min(0) + small.max(0)) / 2
            wide = max(min(size, span) * 1.5, np.linalg.norm(aim - middle) * 2.6, width)
            az, el = together_from(own, beside, middle, wide, far)
            take(f"Fit {number}", az, el, middle, wide, neighbour, beside)
            if requested:
                another = together_from(own, beside, aim, width, far, framing.toward(az, el))
                if another != (az, el):
                    take(f"Fit {number}B", *another, middle, wide, neighbour, beside)
        visited.add(neighbour)
        take("Nearest" if gap is not None else f"Join {number}", around, up, aim, width, neighbour, beside)
        away = np.linalg.norm(joins - aim, axis=1)
        distance = away if number == 1 else np.minimum(distance, away)
        keep = (away > size * 0.18) | (neighbours != neighbour)
        joins, neighbours, distance = joins[keep], neighbours[keep], distance[keep]
    unseen = dict(alone=round(100 * (1 - seen.mean()), 2), in_place=round(100 * (1 - together.mean()), 2))
    if requested:
        views = views[ordinary:] + views[:ordinary]
    missed = dict(alone=examples(dots[~seen]), in_place=examples(dots[~together]))
    unpictured = [graph.names[i] for i in np.unique(neighbours).tolist() if i not in visited]
    return views, unseen, missed, bool(len(joins)), unpictured, gap


def examples(points):
    """A few actual missed samples spread over the part. A centroid could land in empty space."""
    if not len(points):
        return []
    places = [points[0]]
    distance = np.full(len(points), np.inf)
    for _ in range(min(3, len(points) - 1)):
        distance = np.minimum(distance, np.linalg.norm(points - places[-1], axis=1))
        places.append(points[distance.argmax()])
    return np.array(places).tolist()


def taken(view, row, side):
    return view.shoot(row["centre_m"], row["width_m"] / studio.SPARE, row["around"], row["up"], side)


def pair(view, row, rest, side, fill, graph, styles, ground):
    """Trace even the part hidden behind something, without claiming that the camera saw it there. Gives back the part alone and in its place, and where it is in both."""
    if fill:
        fill.hide_render = row["neighbour"] is None
    rest.show(alone=True)
    alone = taken(view, row, side)
    mask = alone[:, :, 3] > 0.5
    rest.show(join=row["neighbour_id"], across=row["across"])
    # Keep the original zero-based index for part.json. Use the graph ID everywhere else.
    row["neighbour_index"] = row["neighbour_id"] - 1 if row["neighbour_id"] else None
    there = studio.shown(plates.over(taken(view, row, side), ground))
    there[picture.spread(mask, max(2, side // 200)) & ~mask, :3] = (1, 0.68, 0.04)
    row["labels"] = caption(there, row.pop("spots"), graph, styles, mask)
    says = f"{row['view']}, in its place"
    if row["neighbour"]:
        says = f"{row['view']} with {row['neighbour']}"
    elif row["visible_percent"] == 0:
        says += ", hidden"
    return [plates.Plate(alone, f"{row['view']}, alone"), plates.Plate(there, says)]


def study(subject, args, work, lines):
    notes = subject.notes
    source = dict(model=revisions.shown(subject.path), clip=args.clip, seconds=args.time, notes=notes)
    groups = neighbours.Groups(sources(subject), args.group)
    if not args.part:
        return json.dumps(dict(**source, **neighbours.Graph(subject.surface, groups=groups).describe())) + "\n"
    old = list(bpy.context.scene.objects)
    part = Selection(subject, groups, args.part, args.join)
    graph = neighbours.Graph(part.surface, part.selected, part.title, groups)
    source.update(part=part.title, kind=part.kind)
    if args.seams:
        return json.dumps(dict(**source, **(graph.near(args.distance) if isinstance(args.distance, int) else graph.describe()))) + "\n"
    styles = graph.styles(args.distance, args.only, args.opacity, args.colour, args.coloured)
    patch = part.trim(args.reach, graph, styles) if args.reach else None
    if patch:
        source.update(reach_m=args.reach, patch_centre_m=patch.centre.tolist(), patch_half_m=patch.half.tolist())
    size = float(np.linalg.norm(patch.outer) * 2) if patch else subject.size
    views, unseen, missed, more, unpictured, gap = plan(part, size, graph, styles, args.coloured, patch, notes)
    for ob in old:
        if ob.type != "LIGHT":
            ob.hide_render = True
    pieces = list(part.separate(groups.ids, patch))
    view = studio.Studio(work, size, args, lines)
    view.ground.hide_render = True
    rest = Surroundings(pieces, styles)
    # A lamp beside the lens can reach into a join even when the main light is behind the part.
    fill = None
    if args.style == "clay":
        fill = view.place(bpy.data.objects.new("look fill", bpy.data.lights.new("look fill", "SUN")))
        fill.parent, fill.data.energy = view.eye, 1.6
    folder = work / "part"
    folder.mkdir(exist_ok=True)
    pages = []
    measured = f"{part.kind}, {int(part.selected.sum()):,} triangles"
    requested = part.requested
    triangles = int(part.selected.sum())
    lines.append(f"{part.kind}: {part.title}, {triangles} triangles in {args.style}. Left alone, right in place. Gold outline even where hidden.")
    lines.extend(notes)
    if patch:
        lines.append(f"Patch keeps {args.reach:g} m beyond the part on each side. Across shows twice that. The cuts are for viewing only.")
    for name, members in groups.sets.items():
        lines.append(f"{name} ({len(members)}): {listing([groups.names[i] for i in members], 12)}")
    if args.coloured:
        lines.append("Labels give distance and name. All rings, colours and hidden pieces in part.json. Joins stay solid.")
        for d in sorted(set(graph.distance.values()) - {0})[:8]:
            names = [graph.names[i] for i in graph.names if graph.distance.get(i) == d and styles[i].get("across", styles[i]["shown"])]
            if names:
                lines.append(f"Ring {d}: {listing(names, 12)}")
    rest.show(alone=True)
    ground = plates.grounds([[taken(view, row, 200) for row in views[:6]]])[0]
    for start in range(0, len(views), 2):
        rows = views[start:start + 2]
        name = f"{len(pages) + 1:02}.png"
        album = plates.Album(args.width, part.title, f"{measured}, in {revisions.name(subject.path)}", ground, args.bare)
        for row in rows:
            album.row(pair(view, row, rest, album.side(2), fill, graph, styles, ground))
        pages.append(dict(file=name, size=album.save(folder / name), rows=rows))
        lines.append(name + ": " + ", ".join(row["view"] + (" with " + row["neighbour"] + " at " + spot(row["centre_m"]) if row["neighbour"] else "") for row in rows))
    if gap is not None:
        lines.append(f"No contact found with {requested}. Showing the nearest sampled place, {gap:.3g} m apart.")
    elif not any(row["neighbour"] for row in views):
        lines.append("No nearby surface found to show a join." if rest.others else "This is the whole surface. No neighbours.")
    if unpictured:
        lines.append(f"Not shown: where it meets {listing(unpictured, 12)}. All names in part.json. Look at one with --join.")
    elif more:
        lines.append("More places meet than the four shown.")
    if any(row["neighbour"] for row in views):
        lines.append("At a join only the named neighbour stays. Those views don't count towards what's seen in the whole.")
    where = "in place" if all(style["shown"] for style in styles.values()) else "with the selected neighbours"
    if patch:
        where = "in the patch (excluding Across)"
    lines.append(f"Estimated surface unseen: {unseen['alone']:g}% alone, {unseen['in_place']:g}% {where}. Sampled geometry, counting either side, ignoring transparency.")
    for column, points in missed.items():
        if points:
            lines.append(f"Unseen {column.replace('_', ' ')}, for instance at {spot(points[0])} m. Samples in part.json.")
    index = dict(**source, **graph.describe(styles), join=requested, contact_found=gap is None if requested else None, gap_m=gap,
                 style=args.style, triangles=triangles, distance=args.distance,
                 columns=["alone", "in_place"], pictures=pages, unseen_percent=unseen, unseen_points_m=missed, more_joins=more, joins_not_shown=unpictured)
    (folder / "part.json").write_text(json.dumps(index, allow_nan=False), encoding="utf-8")
    return "\n".join(lines) + "\n"
