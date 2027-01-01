"""How its surface is cut open and laid flat for pictures to lie on, and what was printed onto those from its own shape or from a heavier model."""
from .fact import Known, Nothing, fact, np
from .say import PLAIN, share

NONE = "it has no layout"


# ---- uv
@fact("uv", "Layouts", "ways a part of it is laid flat at most, each for pictures of its own. A second one where nothing overlaps lets an engine print light and shade onto it", "count", "counted", tells=True)
def layouts(m):
    most = max(len(part.sheets) for part in m.close)
    if not most:
        return Known(0, "none", skipped="nothing on it was cut open and laid flat, so no picture can lie on it")
    more = []
    for part in m.close:
        for name, lies in part.sheets.items():
            if name != part.sheet:
                more.append(lies.min() >= -1e-3 and lies.max() <= 1.001 and not _overlaps(lies))
    said = f"in the other {'nothing overlaps' if all(more) else 'things overlap or lie outside'}" if more else ""
    return Known(most, note=said)


def _overlaps(lies):
    """Whether triangles lie on each other on a sheet by more than one place in two hundred."""
    from .eye import Eye

    flat = np.concatenate([lies, np.zeros((len(lies), 3, 1))], 2)
    times = np.zeros(512**2)
    for dot, *_ in Eye(flat, 0, 90, (0.5, 0.5, 0), 0.5, 512).hits():
        times += np.bincount(dot, minlength=512**2)
    return (times > 1).sum() > 0.005 * max((times > 0).sum(), 1)


@fact("uv", "Without a layout", "share of its surface that has no place on any picture, so none can be painted on it", "share", "measured")
def without_a_layout(m):
    from .paint import flat_area

    lies = m.layout[0]
    return float(m.wide[~np.isfinite(lies).all((1, 2)) | (flat_area(np.nan_to_num(lies)) <= 1e-14)].sum() / m.wide.sum())


@fact("uv", "Patches", "pieces its surface is cut into to lie flat on a picture. Every cut can show, and needs room around it", "count", "counted")
def patches(m):
    lies = m.layout[0]
    patch = m.patches[np.isfinite(lies).all((1, 2))]
    if not len(patch):
        raise Nothing(NONE)
    return len(np.unique(patch))


@fact("uv", "Stretched", "share of its surface where the picture is pulled more than twice as far one way as the other", "share", "measured", better="less")
def stretched(m):
    from .everywhere import stretch

    pulled = stretch(m)
    laid = np.isfinite(pulled)
    if not laid.any():
        raise Nothing(NONE)
    odd = np.flatnonzero(pulled > 2)
    return Known(float(m.wide[odd].sum() / m.wide[laid].sum()), note=f"most of it on {m.where(odd[m.wide[odd].argmax()])}" if len(odd) else "")


@fact("uv", "Sheet in use", "share of its colour pictures that lies on the model. The rest is paid for and never seen", "share", "measured", better="more")
def sheet_in_use(m):
    return sum(sheet.used * sheet.size for sheet in m.sheets) / sum(sheet.size for sheet in m.sheets)


@fact("uv", "Used more than once", "share of what's in use on its colour pictures that lies on two places of the model or more", "share", "measured",
      beware="Copies and mirrored halves share on purpose, which saves room. A mark there shows up on all of them")
def used_more_than_once(m):
    return sum(sheet.twice * sheet.size for sheet in m.sheets) / sum(sheet.used * sheet.size for sheet in m.sheets)


@fact("uv", "Room between patches", "how many empty dots lie between the patches of its colour picture. A twentieth of their rims have less. With fewer than 4 one colour runs into the next as soon as the game shows a smaller copy", "dots", "sampled",
      beware="Looks up to 8 dots far")
def room_between_patches(m):
    gap, near, name = min((int(np.percentile(sheet.room, 5, method="lower")), float((sheet.room < 4).mean()), sheet.name) for sheet in m.sheets if len(sheet.room))
    return Known(gap, f"{gap} px" if gap < 8 else "8 px or more", f"{share(near)} of the rims have less than 4, on {name}" if near else "")


@fact("uv", "Repeats", "how many times over its pictures are laid, in one direction. 1 is once", "times", "measured",
      beware="A wall or a floor repeats on purpose. The eye finds the pattern as soon as it sees four together")
def repeats(m):
    lies, which, images = m.layout
    good = (which >= 0) & np.isfinite(lies).all((1, 2))
    if not good.any():
        raise Nothing(PLAIN)
    most = {images[i].name: float(max(1.0, np.ptp(lies[good & (which == i)].reshape(-1, 2), axis=0).max())) for i in np.unique(which[good])}
    top = max(most, key=most.get)
    return Known(most[top], note=top if most[top] > 1.01 else "", each=most)


@fact("uv", "Mirrored", "share of its surface where the picture lies on it the wrong way round, so letters read backwards", "share", "measured")
def mirrored(m):
    lies = m.layout[0]
    good = np.isfinite(lies).all((1, 2))
    if not good.any():
        raise Nothing(NONE)
    a, b = lies[good][:, 1] - lies[good][:, 0], lies[good][:, 2] - lies[good][:, 0]
    return float(m.wide[good][a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0] < 0].sum() / m.wide[good].sum())


@fact("uv", "Outside its sheet", "share of its surface that lies beyond the edge of its pictures, where they begin again", "share", "measured",
      beware="Tiles repeat that way on purpose. Baked pictures can't, and some tools put further sheets there")
def outside_its_sheet(m):
    lies = m.layout[0]
    laid = np.isfinite(lies).all((1, 2))
    if not laid.any():
        raise Nothing(NONE)
    return float(m.wide[laid & ((lies < -1e-3) | (lies > 1.001)).any((1, 2))].sum() / m.wide.sum())


@fact("uv", "Shreds", "patches smaller than a five-thousandth of its surface. Hundreds of them can't be painted by hand, and each needs room around it", "count", "counted", better="less")
def shreds(m):
    laid = np.isfinite(m.layout[0]).all((1, 2))
    if not laid.any():
        raise Nothing(NONE)
    _, of = np.unique(m.patches[laid], return_inverse=True)
    size = np.bincount(of.reshape(-1), m.wide[laid])
    small = size < m.wide.sum() / 5000
    return Known(int(small.sum()), note=f"{share(float(small.mean()))} of its {len(size):,} patches" if small.any() else "")


def _cuts(m):
    """The length of every edge its layout is cut along, and how far the surface turns there."""
    from .everywhere import cut

    if not np.isfinite(m.layout[0]).any():
        raise Nothing(NONE)
    mine = cut(m)
    return m.meets.long[mine], m.meets.turn[mine]


@fact("uv", "Length of its seams", "how long all the cuts in its layout are together. Every bit of it is a line that can show", "metres", "measured", better="less")
def length_of_its_seams(m):
    return float(_cuts(m)[0].sum())


@fact("uv", "Seams in the open", "share of its seams, by length, that run over something smooth, where they show the most. On an edge or in a fold they hide", "share", "measured", better="less",
      beware="Smooth is where the surface turns by less than 30 degrees. It can't tell whether anybody looks there")
def seams_in_the_open(m):
    long, turn = _cuts(m)
    if not long.sum() > 0:
        raise Nothing("it has no seams")
    return float(long[turn < 30].sum() / long.sum())


@fact("uv", "Unevenly fine", "how many times finer the finest tenth of its surface is painted than the coarsest. 1 is the same all over", "times", "measured",
      beware="A face is made finer than a sole on purpose. A part that is coarse by accident looks blurred beside the rest")
def unevenly_fine(m):
    from .everywhere import fineness

    fine = fineness(m)
    good = np.isfinite(fine) & (fine > 0)
    if not good.any():
        raise Nothing(PLAIN)
    order = np.argsort(fine[good])
    low, high = fine[good][order[np.searchsorted(np.cumsum(m.wide[good][order]), np.array([0.1, 0.9]) * m.wide[good].sum()).clip(0, len(order) - 1)]]
    return Known(float(high / low), note=f"from {low:,.0f} to {high:,.0f} px a metre")


# ---- baking
@fact("baking", "Printed from its shape", "which of its maps are laid over it just once, as a bake makes them, and on how much of its surface: relief from a heavier model, and the shade in its hollows", "", "measured", tells=True,
      beware="Can't tell a bake from a map that was painted for this model alone")
def printed_from_its_shape(m):
    from .paint import flat_area, hollows_of, pictures_of
    from measure import by_material, image_nodes

    lies, found = m.layout[0], {}
    room = np.bincount(m.material, m.wide, len(m.materials)) / m.wide.sum()
    for (material, indices), area in zip(by_material(m.materials, m.material), room):
        mine = lies[indices]
        if material is None or not area or not np.isfinite(mine).all() or np.ptp(mine.reshape(-1, 2), axis=0).max() > 1.001 or flat_area(mine).sum() > 2.2:
            continue  # it repeats, or lies on itself again and again. Twice is a mirrored half, which bakes often share
        shade = hollows_of(material)
        for name, nodes in ("relief", pictures_of(material, "Normal")), ("ambient occlusion", image_nodes(material.node_tree, shade) if shade else ()):
            if any(node.image.size[0] for node in nodes):
                found[name] = found.get(name, 0) + float(area)
    if not found:
        return Known([], "nothing", skipped="no map of relief or shade is laid over it just once, so nothing was baked")
    return Known(list(found), ", ".join(f"{name} {share(part)}" for name, part in found.items()), each=found)


def _arrows(m):
    """What the normal map says at every one of its places that wears one: arrows along the picture, up it and out of the surface, as they're stored."""
    arrows = m.paint.relief(m.all_over, asis=True)
    arrows = arrows[np.isfinite(arrows).all(1)]
    if not len(arrows):
        raise Nothing("it wears no normal map")
    return arrows


@fact("baking", "Points inward", "share of its normal map that points into the surface, where a ray of the bake hit the wrong part or nothing", "share", "sampled", better="less",
      beware="A good bake has next to none. A few in a hundred show as dark specks when a lamp moves")
def points_inward(m):
    return float((_arrows(m)[:, 2] <= 0).mean())


@fact("baking", "Came out flat", "share of its normal map that is exactly flat, where the bake found nothing to show", "share", "sampled",
      beware="Flat metal is meant to be flat. All of it flat is a map that does nothing")
def came_out_flat(m):
    arrows = _arrows(m)
    return float(((np.abs(arrows[:, :2]) < 2.6 / 255).all(1) & (arrows[:, 2] > 0.98)).mean())


@fact("baking", "Hard edges inside a patch", "share of its hard edges, by length, that its layout isn't cut along. There the light jumps within one patch of a normal map, and unless both were made with the same rules a line can show", "share", "measured",
      beware="Many good models have some. Look at the edges themselves before you cut anything")
def hard_edges_inside_a_patch(m):
    from .everywhere import cut

    _arrows(m)
    hard = ~m.meets.soft & (m.meets.turn > 1)
    if not m.meets.long[hard].sum() > 0:
        raise Nothing("it has no hard edges")
    return float(m.meets.long[hard & ~cut(m)].sum() / m.meets.long[hard].sum())


@fact("baking", "Paint past the rims", "how many dots the paint goes on beyond the rim of a patch before the empty ground of the sheet begins. With too few, dark lines creep in along the seams as soon as the game shows a smaller copy", "dots", "sampled",
      better="more", beware="Looks up to 16 dots far, on its largest colour picture. Eight serve a sheet of 2,048")
def paint_past_the_rims(m):
    from .paint import past_the_rims

    lies, which, images = m.layout
    if not images:
        raise Nothing(PLAIN)
    image = max(images, key=lambda one: one.size[0] * one.size[1])
    mine = lies[(which == images.index(image)) & np.isfinite(lies).all((1, 2))]
    if not len(mine) or np.ptp(mine.reshape(-1, 2), axis=0).max() > 1.001:
        raise Nothing("its picture repeats, so it has no rims")
    dots = past_the_rims(m.paint.of(image), mine)
    if dots is None:
        return Known(16, "all the way", f"{image.name} is painted between the patches too")
    return Known(dots, f"{dots} px" if dots < 16 else "16 px or more", f"on {image.name}")


@fact("baking", "Light apart from it", "how far, on average, light takes its surface to face another way than the other model's in the same place, normal maps included. That is what a bake has to bring close to nothing", "degrees", "sampled",
      takes="against", better="less", first=True, beware="Under 5 the two look alike in any light. Where they lie more than a hundredth of their size apart isn't counted")
def light_apart_from_it(m):
    from measure import spot
    from .likeness import facing_places

    other = m.given["against"]
    good, corners, _ = facing_places(m)
    if good.sum() < 200:
        raise Nothing("they have too little surface in the same place")
    alike = np.einsum("ij,ij->i", m.lit(corners), other.light[good])
    apart = np.degrees(np.arccos(np.clip(alike, -1, 1)))
    worst = other.spots.points[good][apart.argmax()]
    return Known(float(apart.mean()), note=f"over 20° on {share(float((apart > 20).mean()))} of it, most near {spot(worst)}" if apart.max() > 1 else "")
