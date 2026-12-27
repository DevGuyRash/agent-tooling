"""Its pictures one by one, each of which tells one thing about every spot: its colour, how dull it is, what is metal, how it's tipped, how much it sees, how far it stands out, what of it
is there and what glows."""
from .colour import apart, lab, main_colours
from .fact import CLOSELY, Known, Nothing, Unsure, fact, not_yet, np
from .say import PLAIN, listing, share


def _map(m, find, *, plain="", skipped=""):
    """Whether one of these maps is there: the longer side of its largest picture, and how much of the surface has it. find: the picture nodes of a material that make it.
    plain: what to say where there is none, and skipped: that this means a stage was left out."""
    room, largest, worn = np.bincount(m.material, m.wide, len(m.materials)) / m.wide.sum(), None, 0.0
    for material, part in zip(m.materials, room):
        images = [node.image for node in find(material) if node.image.size[0]] if material else []
        if images and part:
            worn += float(part)
            largest = max([largest, *images] if largest else images, key=lambda image: image.size[0] * image.size[1])
    if largest is None:
        return Known(0, "none", plain, skipped=skipped)
    return Known(max(largest.size), f"{largest.size[0]:,} x {largest.size[1]:,} px", f"on {share(worn)} of its surface")


def _behind(*inputs):
    """The nodes whose picture leads into one of these inputs of a material."""
    from .paint import pictures_of

    return lambda material: pictures_of(material, *inputs)


# ---- colour
@fact("colour", "Colour map", "the picture that gives it its colour, by its longer side", "dots", "read", tells=True, beware="Paint on the corners of the mesh and patterns made by nodes are colour too, without a picture")
def colour_map(m):
    from .paint import painted_on_corners

    other = [material for material in m.materials if material and painted_on_corners(material)]
    if other or np.isnan(m.seen.colour).any(1).mean() > 0.5:
        return _map(m, _behind("Base Color"), plain="its paint lies on the corners of the mesh" if other else "nodes in Blender make it")
    return _map(m, _behind("Base Color"), plain="every part has one plain colour", skipped="every part has one plain colour")


@fact("colour", "Colours", "the main colours it's painted in, and how much of the surface each has", "", "sampled", first=True, of=("model", "picture"),
      beware="Before any light falls on it. In a picture, light and shade are part of the colour")
def colours(m):
    light = m.colours_of_it
    found = main_colours(light)
    return Known([colour for colour, _ in found], ", ".join(f"{colour} {share(round(part, 3))}" for colour, part in found[:6]), each=dict(found))


@fact("colour", "Without a mark on it", "share of its surface that is one flat colour, or a picture that only fades from one to another", "share", "measured", better="less", first=True,
      beware="Some styles want plain colours")
def without_a_mark(m):
    from measure import coverings, undercoat

    m.at_most(CLOSELY)
    _, bare = coverings(m.subject.parts)
    plain, faded = sum(bare.values()), undercoat(m.subject.parts)
    return Known(min(plain + faded, 1.0), note=f"most of all {listing(list(bare), 3)}" if plain > 0.05 else f"{share(faded)} of it on its pictures" if faded > 0.005 else "")


@fact("colour", "How light it is", "how light its paint is, from 0 for black to 100 for white. Half of it is lighter", "", "sampled", of=("model", "picture"))
def how_light(m):
    low, middle, high = np.percentile(lab(m.colours_of_it)[:, 0], [10, 50, 90]).tolist()
    return Known(round(middle, 1), f"{middle:.0f}", f"from {low:.0f} on the darkest tenth to {high:.0f} on the lightest")


@fact("colour", "How vivid it is", "how strong its colours are. 0 is grey, around 20 is muted and over 60 is as bright as a toy", "", "sampled", of=("model", "picture"))
def how_vivid(m):
    chroma = np.hypot(*lab(m.colours_of_it)[:, 1:].T)
    middle, high = np.percentile(chroma, [50, 90]).tolist()
    return Known(round(middle, 1), f"{middle:.0f}", f"{high:.0f} on the most vivid tenth")


@fact("colour", "Seams that show", "how much its colour jumps where two patches meet, against how much it changes across any other edge. 1 is no more than anywhere", "times", "sampled",
      beware="A stripe or a panel that ends right on a seam counts too")
def seams_that_show(m):
    jump, usual, worst = _jumps(m)
    if usual < 0.2 and jump < 1:
        return Known(1.0, "no jump")
    return Known(max(jump, 0.2) / max(usual, 0.2), note=f"{jump:.1f} against {usual:.1f}, where 10 is seen at a glance. The worst is near {worst}")


def _jumps(m):
    """The typical difference in colour across the seams and across all other edges, and where the greatest is."""
    from measure import spot
    from .everywhere import cut
    from .paint import Corners, flat_area

    lies, which, images = m.layout
    if not images:
        raise Nothing(PLAIN)
    one, other, side, back, ends, long, *_ = m.meets
    laid = np.isfinite(lies).all((1, 2))
    same = (which[one] >= 0) & (which[one] == which[other]) & (m.material[one] == m.material[other]) & laid[one] & laid[other]
    seam = cut(m)
    if not (same & seam).any():
        raise Nothing("it has no seams within one picture")
    size, rng, found = np.array([image.size[:] for image in images], float), np.random.default_rng(0), []
    for some in same & seam, same & ~seam:
        if not long[some].sum() > 0:
            found.append((np.zeros(1), np.zeros(1, int)))
            continue
        pick = rng.choice(len(long), 3000, p=long * some / (long * some).sum())
        along, light, row = rng.uniform(0.1, 0.9, len(pick)), [], np.arange(len(pick))
        for triangle, start, way in (one[pick], side[pick], along), (other[pick], back[pick], 1 - along):
            # A dot and a half inside its own patch, because right on the rim a picture mixes in whatever lies beside it.
            dots = lies[triangle] * size[which[triangle]][:, None]
            rim = np.linalg.norm(dots[row, (start + 1) % 3] - dots[row, start], axis=1)
            inner = np.minimum(1.5 / np.maximum(2 * flat_area(dots) / np.maximum(rim, 1e-9), 1e-9), 0.3)
            shares = np.zeros((len(pick), 3))
            shares[row, start], shares[row, (start + 1) % 3], shares[row, (start + 2) % 3] = (1 - way) * (1 - inner), way * (1 - inner), inner
            light.append(lab(m.paint.at(Corners(triangle, shares)).colour))
        gap = apart(*light)
        good = np.isfinite(gap)
        found.append((gap[good], pick[good]))
    (jump, pick), (usual, _) = found
    if not len(jump):
        raise Unsure("its colour is made by code")
    return float(np.median(jump)), float(np.median(usual)) if len(usual) else 0.0, spot(ends[pick[jump.argmax()]].mean(0))


@fact("colour", "Lighter on top", "how much lighter its paint is on what faces up than on what faces down, in steps of 100. Much of it is light that was painted in, and stays when the lamp moves", "", "sampled",
      beware="Snow lies on top, and many animals are pale below, which counts the other way")
def lighter_on_top(m):
    spots, light = m.all_over, m.seen.colour
    known = np.isfinite(light).all(1) & m.whole
    up, down = known & (spots.facing[:, 2] > 0.5), known & (spots.facing[:, 2] < -0.5)
    if min(up.sum(), down.sum()) < 100:
        raise Nothing("too little of it faces up or down")
    top, foot = (float(lab(light[some])[:, 0].mean()) for some in (up, down))
    return Known(round(top - foot, 1), f"{top - foot:+.0f}", f"{top:.0f} on top and {foot:.0f} below")


@fact("colour", "Darker in its hollows", "how much darker its paint is where little light gets to than out in the open, in steps of 100. Some is dirt and makes it look real. Much is shade that was painted in, and it stays when the lamp moves", "", "sampled",
      beware="Leather may really be darker in its folds")
def darker_in_its_hollows(m):
    spots, sky = m.open_sky
    seen = m.paint.at(spots)
    good = np.isfinite(seen.colour).all(1) & (seen.there > 0.02)
    if good.sum() < 200:
        raise Unsure("too little of its colour can be read")
    low, high = np.percentile(sky[good], [25, 75])
    if high - low < 0.1:
        raise Nothing("it has no hollows to speak of")
    light = lab(seen.colour[good])[:, 0]
    open_, shut = float(light[sky[good] >= high].mean()), float(light[sky[good] <= low].mean())
    return Known(round(open_ - shut, 1), f"{open_ - shut:.0f}", f"{open_:.0f} in the open and {shut:.0f} in its hollows")


# ---- roughness
@fact("roughness", "Roughness map", "the picture that says how dull each spot is, by its longer side", "dots", "read", tells=True)
def roughness_map(m):
    return _map(m, _behind("Roughness"), plain="every part is equally dull all over", skipped="every part is equally dull all over")


@fact("roughness", "Roughness", "how dull its surface is, from 0 for a mirror to 1 for chalk. Half of it is duller", "", "sampled",
      beware="Where everything is equally dull, skin, cloth and metal look like one plastic")
def how_rough(m):
    return _spread(m.seen.rough[m.whole], "it isn't lit, so nothing on it shines")


def _spread(values, lacks):
    values = values[np.isfinite(values)]
    if not len(values):
        raise Nothing(lacks)
    low, middle, high = np.percentile(values, [10, 50, 90]).tolist()
    return Known(round(middle, 3), f"{middle:.2f}", f"from {low:.2f} on one tenth of it to {high:.2f} on another")


@fact("roughness", "Range of its roughness", "how far the dullest tenth of it is from the glossiest, from 0 for one finish all over to 1. Worn edges, dirt and wet folds widen it", "", "sampled",
      beware="With next to none, everything looks like one plastic")
def range_of_roughness(m):
    rough = m.seen.rough[m.whole]
    rough = rough[np.isfinite(rough)]
    if not len(rough):
        raise Nothing("it isn't lit, so nothing on it shines")
    low, high = np.percentile(rough, [10, 90])
    return Known(round(float(high - low), 3), f"{high - low:.2f}")


# ---- metal
@fact("metal", "Metal map", "the picture that says what is metal, by its longer side", "dots", "read", tells=True)
def metal_map(m):
    return _map(m, _behind("Metallic"), plain="each part is metal or isn't")


@fact("metal", "Metal", "share of its surface that is metal", "share", "sampled")
def how_much_metal(m):
    seen = m.seen.metal[np.isfinite(m.seen.metal) & m.whole]
    if not len(seen):
        raise Nothing("it isn't lit, so nothing on it is metal")
    return float((seen > 0.5).mean())


@fact("metal", "Part metal", "share of its surface that is neither all metal nor not metal at all, as where rust, dust or worn paint lies on it", "share", "sampled",
      beware="Between a tenth and nine tenths. No clean material is, so on a new thing it's a slip")
def half_metal(m):
    seen = m.seen.metal[np.isfinite(m.seen.metal) & m.whole]
    if not len(seen):
        raise Nothing("it isn't lit, so nothing on it is metal")
    return float(((seen > 0.1) & (seen < 0.9)).mean())


@fact("metal", "Light its metal gives back", "how much of the light that falls on it its metal throws back. Half of it throws back more. Clean silver gives nearly all, gold and copper about three quarters and clean iron a little over half, "
      "and what is worn, oiled or dirty far less", "share", "sampled")
def light_its_metal_gives_back(m):
    seen = m.seen
    metal = (seen.metal > 0.9) & np.isfinite(seen.colour).all(1) & m.whole
    if metal.sum() < 20:
        raise Nothing("nothing on it is metal")
    low, middle, high = np.percentile(seen.colour[metal] @ (0.2126, 0.7152, 0.0722), [10, 50, 90]).tolist()
    return Known(middle, note=f"from {share(low)} on its darkest tenth to {share(high)} on its lightest")


# ---- normal
@fact("normal", "Normal map", "the picture of its painted bumps, by its longer side", "dots", "read", tells=True)
def normal_map(m):
    return _map(m, _behind("Normal"), plain="no part wears one", skipped="no part wears a normal map")


@fact("normal", "Normal maps that aren't", "materials that wear an ordinary picture where a game expects a normal map, so light falls on them the wrong way", "count", "counted", better="less", wrong=bool, first=True)
def false_relief(m):
    names = not_a_relief(m)
    return Known(len(names), note=listing(names, 4))


def not_a_relief(m):
    """The names of its materials that wear something else where a normal map belongs. A broken sheet may hold anything in places nobody sees, so whatever looks odd as a whole is
    judged by what of it lies on the model."""
    from measure import called, false_relief as odd, points_out

    false = list(dict.fromkeys(odd(m.subject.parts)))
    if false:
        arrows, on = m.paint.relief(m.all_over, asis=True), m.material[m.all_over.triangle]
        for i, material in enumerate(m.materials):
            mine = arrows[(on == i) & np.isfinite(arrows).all(1)]
            if material in false and len(mine) >= 50 and points_out(mine):
                false.remove(material)
    return list(dict.fromkeys(map(called, false)))


@fact("normal", "Painted relief", "how far its normal maps tip the surface on average. 0 is flat, and then they are only weight", "degrees", "sampled")
def painted_relief(m):
    tip, _ = _tipped(m)
    return Known(float(tip.mean()), note=f"{np.percentile(tip, 95):.0f}° on the roughest twentieth, on {share(len(tip) / len(m.all_over.triangle))} of the surface")


def _tipped(m):
    """How far normal maps tip the surface at every one of its places that wears one, in degrees, and which way."""
    tips = m.paint.relief(m.all_over)
    worn = np.isfinite(tips).all(1)
    if not worn.any():
        raise Nothing("it wears no normal map")
    tips = tips[worn]
    return np.degrees(np.arctan2(np.linalg.norm(tips[:, :2], axis=1), tips[:, 2])), tips


not_yet("relief_upside_down", "normal", "Relief upside down", "normal maps made for the other kind of engine, in which every bump looks like a dent when the light comes from above or below",
        "going by the map alone was right for 19 of 20 that were tried, and a false alarm would have somebody spoil a good one", "count")


# ---- ambient occlusion
def _shade(material):
    from measure import image_nodes
    from .paint import hollows_of

    into = hollows_of(material)
    return image_nodes(material.node_tree, into) if into else ()


@fact("ambient_occlusion", "Ambient occlusion map", "the picture of how much of its surroundings each spot sees, by its longer side", "dots", "read", tells=True,
      beware="In a .blend only what is made ready for glTF can be told")
def ambient_occlusion_map(m):
    return _map(m, _shade, plain="no part wears one", skipped="no part wears a map of ambient occlusion")


@fact("ambient_occlusion", "Open to its surroundings", "how much of what's around it a place on it sees, on average. A ball sees everything, the inside of a pipe next to nothing", "share", "sampled",
      beware="Of the model alone, without a floor")
def open_to_its_surroundings(m):
    _, sky = m.open_sky
    return Known(float(sky.mean()), note=f"{share(float(np.percentile(sky, 10)))} in its deepest tenth")


@fact("ambient_occlusion", "Shade fits the shape", "how well its ambient occlusion map agrees with the hollows it really has. 1 is a perfect fit, 0 has nothing to do with it, and below 0 the two are at odds", "", "sampled", better="more",
      beware="Over about 0.5 it was made from this shape. One made for another version, or laid over it wrongly, falls below")
def shade_fits_the_shape(m):
    spots, sky = m.open_sky
    shade = m.paint.hollows(spots)
    good = np.isfinite(shade)
    if good.sum() < 200:
        raise Nothing("it wears no map of ambient occlusion")
    if np.ptp(np.percentile(sky[good], [10, 90])) < 0.1:
        raise Nothing("it has no hollows to speak of")
    tones, begin = np.histogram(shade[good], 50, (0, 1))
    plain = float((np.abs(shade[good] - begin[tones.argmax()] - 0.01) <= 0.02).mean())
    if plain > 0.6:
        raise Nothing(f"{share(plain)} of its map is one plain tone, which is too little shade to compare")
    a, b = _middle_ranks(sky[good]), _middle_ranks(shade[good])
    return Known(round(float(np.corrcoef(a, b)[0, 1]), 3))


def _middle_ranks(values):
    """Where each value stands in line, with the same place for all that are alike."""
    _, of, count = np.unique(values, return_inverse=True, return_counts=True)
    return (np.cumsum(count) - (count - 1) / 2)[of.reshape(-1)]


# ---- height
@fact("height", "Height map", "the picture that says how far each spot stands out, by its longer side", "dots", "read", tells=True, beware="A glTF file has no place for one. Few engines move the surface by it on their own")
def height_map(m):
    from .paint import heights_of

    return _map(m, heights_of, plain="no part wears one")


# ---- opacity
@fact("opacity", "Opacity map", "the picture that says what is there and what is cut away, by its longer side", "dots", "read", tells=True)
def opacity_map(m):
    return _map(m, _behind("Alpha"), plain="nothing on it is cut out by a picture")


@fact("opacity", "Seen through", "share of its surface that something shows through, as through glass, or not at all, as around a leaf on a card", "share", "sampled",
      beware="Each such layer is drawn on top of what's behind it, which costs more than a solid surface")
def seen_through(m):
    seen = m.seen
    glass = (seen.clear > 0.02) | (seen.there >= 0.02) & (seen.there < 0.98)
    gone, glass = float((~m.whole & ~glass).mean()), float(glass.mean())
    return Known(gone + glass, note=f"{share(gone)} not there at all, {share(glass)} like glass" if gone + glass else "")


AROUND = (0, 0), (90, 0), (40, 15), (140, 15), (220, 15), (320, 15), (0, 89), (40, 50)  # sides to look for layers from


def clear_ones(m):
    """Which triangles are drawn as see-through."""
    from .paint import is_clear

    clear = np.array([is_clear(material) for material in m.materials])[m.material]
    if not clear.any():
        raise Nothing("all of it is solid")
    return clear


def _seen_through(m, side):
    """How many see-through surfaces lie behind each other at every dot from one side. Whatever has something solid in front of it isn't drawn at all."""
    clear, eye = clear_ones(m), m.eye(*side, 256)
    dot, near, *_ = eye.layers(clear)
    solid = eye.nearest(~clear)[1]
    return np.bincount(dot[near > solid[dot] - 1e-5 * m.size], minlength=eye.dots**2)


@fact("opacity", "Layers seen through", "the most see-through surfaces that lie behind each other from any side, each of them drawn in full", "count", "measured", better="less", first=True,
      beware="A few big ones that fill the screen cost more than many small ones. What something solid hides isn't counted")
def layers_seen_through(m):
    most, usual = {}, {}
    for side in AROUND:
        count = _seen_through(m, side)
        count = count[count > 0]
        if len(count):
            most[side], usual[side] = int(np.percentile(count, 99.9, method="lower")), float(count.mean())
    if not most:
        return Known(0, note="what is see-through lies inside something solid")
    top = max(most, key=most.get)
    return Known(most[top], note=f"{usual[top]:.1f} on average where there is any, seen from {top[0]}° round and {top[1]}° up")


@fact("opacity", "Covered by see-through", "share of its outline that is behind something see-through, from the side where that is most", "share", "measured", better="less")
def covered_by_see_through(m):
    return max(float((_seen_through(m, side) > 0).sum() / max(m.outline(*side, 256).sum(), 1)) for side in AROUND)


@fact("opacity", "Mixed with what's behind", "draw calls the graphics card mixes with whatever lies behind them. They have to be sorted from far to near, and where two cross one of them is wrong", "count", "read", better="less",
      beware="Something that is cut out with a hard edge doesn't need that")
def mixed_with_whats_behind(m):
    kinds = {"solid": 0, "cut out": 0, "mixed": 0}
    materials = m.raw.all("materials")
    for piece in m.raw.placed():
        mode = materials[piece["material"]].get("alphaMode", "OPAQUE") if "material" in piece else "OPAQUE"
        kinds[{"MASK": "cut out", "BLEND": "mixed"}.get(mode, "solid")] += 1
    return Known(kinds["mixed"], note=f"{kinds['solid']:,} solid, {kinds['cut out']:,} cut out with a hard edge", each=kinds)


@fact("opacity", "Paid for and empty", "share of what is cut out by a picture that shows nothing. The graphics card works through all of it, so cards should lie close around what's on them", "share", "sampled", better="less")
def paid_for_and_empty(m):
    from .paint import pictures_of

    cut = np.array([bool(material) and bool(list(pictures_of(material, "Alpha"))) for material in m.materials])[m.material[m.all_over.triangle]]
    if not cut.any():
        raise Nothing("nothing on it is cut out by a picture")
    return float((m.seen.there[cut] <= 0.02).mean())


# ---- glow
@fact("glow", "Glow map", "the picture that says what gives off light, by its longer side", "dots", "read", tells=True)
def glow_map(m):
    return _map(m, _behind("Emission Color"), plain="no part wears one")


@fact("glow", "Glows", "share of its surface that gives off light of its own", "share", "sampled", first=True, beware="In most games what glows lights nothing around it. That takes a lamp")
def glows(m):
    from .paint import grey

    light = grey(m.seen.glow)
    lit = light > 0.01
    return Known(float(lit.mean()), note=f"up to {light.max():.3g} times as bright as white paper" if lit.any() else "")


def _shining(m):
    from .paint import grey

    lit = grey(m.seen.glow) > 0.01
    if not lit.any():
        raise Nothing("nothing on it glows")
    return m.seen.glow[lit]


@fact("glow", "How brightly it glows", "how many times as bright as white paper in full light its brightest spots are. Over 1 a game lets the light spill past the edge", "times", "sampled")
def how_brightly_it_glows(m):
    from .paint import grey

    light = grey(_shining(m))
    return Known(float(np.percentile(light, 99)), note=f"half of what glows is over {np.median(light):.2g}x")


@fact("glow", "Colour of its glow", "the main colours of the light it gives off", "", "sampled")
def colour_of_its_glow(m):
    light = _shining(m)
    found = main_colours(light / np.maximum(light.max(1, keepdims=True), 1e-9))
    return Known([colour for colour, _ in found], ", ".join(f"{colour} {share(round(part, 3))}" for colour, part in found[:4]), each=dict(found))
