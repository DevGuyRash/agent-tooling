"""What it's made of and painted with: its pictures all together, its materials, and whatever is made of strands, cards and sheets."""
from .fact import Known, Nothing, fact, np
from .limits import SCREEN, SHARP
from .say import PLAIN, listing, quantity, share


@fact("material", "Materials", "kinds of surface, each drawn by itself", "count", "counted", better="less", first=True)
def materials(m):
    from measure import called

    names = list(dict.fromkeys(called(material) for material in m.materials if material))
    return Known(len(set(m.slots)), note=listing(names, 6))


@fact("material", "What each covers", "the share of its surface that its most used material covers", "share", "measured")
def what_each_covers(m):
    from measure import called

    names = [called(material) if material else "nothing" for material in m.materials]
    room, each = np.bincount(m.material, m.wide, len(names)) / m.wide.sum(), {}
    for name, part in zip(names, room.tolist()):
        each[name] = each.get(name, 0) + part
    order = sorted(each, key=each.get, reverse=True)
    return Known(each[order[0]], note=listing([f"{name} {share(each[name])}" for name in order], 5), each={name: each[name] for name in order})


@fact("material", "Special surfaces", "what its materials do beyond colour, shine and metal, and on how much of it, such as clear coat on a car or sheen on velvet", "", "measured",
      beware="Not every engine shows each of these. Without it the part looks plain")
def special_surfaces(m):
    from gde.look import shows

    kinds = {"clear coat": "Coat Weight", "sheen": "Sheen Weight", "glass": "Transmission Weight", "light under the skin": "Subsurface Weight", "thin film": "Thin Film Thickness", "brushed": "Anisotropic"}
    room, each = np.bincount(m.material, m.wide, len(m.materials)) / m.wide.sum(), {}
    for material, part in zip(m.materials, room.tolist()):
        kind, coat, *_ = shows(material)
        for name, socket in kinds.items() if kind == "lit" else ():
            if socket in coat.inputs and (coat.inputs[socket].is_linked or coat.inputs[socket].default_value > 1e-3):
                each[name] = each.get(name, 0) + part
    return Known(list(each), ", ".join(f"{name} {share(part)}" for name, part in each.items()) or "none", each=each)


@fact("material", "Twins", "materials that are the same as another one in all but their name. As one they'd save a draw call each", "count", "counted", better="less")
def twins(m):
    from collections import defaultdict
    import json

    alike = defaultdict(list)
    for i, material in enumerate(m.raw.all("materials")):
        alike[json.dumps({key: value for key, value in material.items() if key not in ("name", "extras")}, sort_keys=True)].append(material.get("name") or f"material {i}")
    more = [" and ".join(names) for names in alike.values() if len(names) > 1]
    return Known(sum(len(names) - 1 for names in alike.values()), note=listing(more, 3))


@fact("material", "Materials nobody wears", "materials in the file that no face of it uses", "count", "counted", better="less")
def materials_nobody_wears(m):
    if m.gltf:
        worn = {piece.get("material") for piece in m.raw.pieces()}
        names = [material.get("name") or f"material {i}" for i, material in enumerate(m.raw.all("materials")) if i not in worn]
    else:
        import bpy

        painted = {material for part in m.parts for i, material in enumerate(part.materials) if material and (part.paint == i).any()}
        names = [material.name for material in bpy.data.materials if material not in painted and not material.is_grease_pencil]
    return Known(len(names), note=listing(names, 5))


@fact("texturing", "Texture memory", "room its pictures take on the graphics card", "megabytes", "worked out", better="less", first=True,
      beware="Counts them as compressed, which most games do, with the smaller copies a game makes for far away")
def memory(m):
    from measure import megabytes

    found = [image for image in m.images if image.size[0] and image.size[1]]
    if not found:
        return Known(0.0, "none", "Plain colours only")
    return Known(megabytes(found), note=f"{quantity(len(found), 'picture')}, the largest {max(max(image.size) for image in found):,} px",
                 each={image.name: megabytes([image]) for image in found})


@fact("texturing", "Pictures", "different pictures it wears, for colour, relief, shine and glow together", "count", "counted")
def pictures(m):
    sizes = {image.name: [image.size[0], image.size[1]] for image in m.images}
    return Known(len(sizes), note=listing([f"{name} {wide} x {tall}" for name, (wide, tall) in sizes.items()], 6), each=sizes)


@fact("texturing", "What its pictures tell", "share of its surface that gets its colour, relief, shine or glow from a picture, or from paint on its corners. Whatever is missing is one plain value", "", "measured", first=True)
def what_pictures_tell(m):
    from .paint import painted_on_corners, pictures_of

    room, found = np.bincount(m.material, m.wide, len(m.materials)) / m.wide.sum(), {}
    kinds = dict(colour="Base Color", relief="Normal", roughness="Roughness", metal="Metallic", glow="Emission Color")
    for material, part in zip(m.materials, room):
        for kind, name in kinds.items():
            if material and any(node.image.size[0] for node in pictures_of(material, name)):
                found[kind] = found.get(kind, 0) + float(part)
        if material and any(node.outputs["Alpha"].is_linked for node in pictures_of(material, "Alpha")):
            found["cut-outs"] = found.get("cut-outs", 0) + float(part)
        if material and painted_on_corners(material):
            found["paint on its corners"] = found.get("paint on its corners", 0) + float(part)
    found = {kind: min(part, 1.0) for kind, part in found.items()}
    return Known(list(found), ", ".join(f"{kind} {share(part)}" for kind, part in found.items()) or "nothing", each=found)


@fact("material", "Made by code", "share of its surface whose look is worked out by nodes in Blender. A game file can't carry those, so they have to be printed into pictures first", "share", "sampled", better="less",
      beware="game.py prints them")
def made_by_code(m):
    seen, reader = m.seen, m.paint
    lost = np.isnan(seen.colour).any(1) | (np.isnan(seen.rough) & ~seen.drawn) | (np.isnan(seen.metal) & ~seen.drawn)
    names = [name for name, _ in sorted(reader.by_code.items())]
    return Known(float(lost.mean()), note=listing([f"{name} by {listing(sorted(reader.by_code[name]), 2)}" for name in names], 3))


def one_sided(m):
    """Which triangles a game draws from the front only. What has no material at all it takes for one-sided in a glTF file, and for two-sided in Blender."""
    return np.array([material.use_backface_culling if material else m.gltf for material in m.materials])[m.material]


@fact("material", "Drawn from both sides", "share of its surface that a game draws from behind as well", "share", "measured",
      beware="Cloth and leaves need it. A closed solid doesn't, and a game may then draw it twice in its shadows")
def drawn_from_both_sides(m):
    return float(m.wide[~one_sided(m)].sum() / m.wide.sum())


@fact("texturing", "Dots to a metre", "how finely its colour is painted. Half of the surface is painted finer", "dots a metre", "measured", first=True,
      beware="Goes by the size of the picture, which can hold less than it could: see detail_it_holds")
def dots_a_metre(m):
    from .everywhere import fineness

    fine = fineness(m)
    good = fine > 0
    if not good.any():
        raise Nothing(PLAIN)
    order, wide = np.argsort(fine[good]), m.wide[good]
    low, middle, high = fine[good][order[np.searchsorted(np.cumsum(wide[order]), np.array([0.1, 0.5, 0.9]) * wide.sum()).clip(0, len(order) - 1)]].tolist()
    return Known(middle, note=f"from {low:,.0f} on the blurriest tenth to {high:,.0f} on the sharpest")


@fact("texturing", "Detail it holds", "how large its largest colour picture would have to be to hold everything that's in it. Where that's half its real size, half would look the same", "dots", "sampled", of=("model", "picture"),
      beware="To the nearest halving, and right for about 9 of 10 pictures it was tried on. One painted soft on purpose counts as blown up")
def detail_it_holds(m):
    from .paint import detail

    if m.kind == "picture":
        whole = np.array([[(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]], float)
        return max(m.art.shape[:2]) // 2 ** detail(m.art, whole)
    lies, which, images = m.layout
    if not images:
        raise Nothing(PLAIN)
    image = max(images, key=lambda one: one.size[0] * one.size[1])
    mine = lies[(which == images.index(image)) & np.isfinite(lies).all((1, 2))]
    times = detail(m.paint.of(image), mine)
    return Known(max(image.size) // 2**times, note=f"{image.name} is {image.size[0]:,} x {image.size[1]:,} px")


@fact("texturing", "Pictures a card can't squeeze", "pictures whose sides don't divide by four, so they take four times the memory in a game", "count", "counted", better="less", wrong=bool)
def cannot_be_squeezed(m):
    from measure import loose_blocks

    odd = [image.name for image in m.images if min(image.size) > 0 and loose_blocks(image.size) and min(image.size) > 128]
    return Known(len(odd), note=listing(odd, 4))


@fact("texturing", "Kept as", "how its pictures are stored in the file", "", "read", beware="PNG and KTX2 keep every dot, or every one that matters. JPEG is small and smears colours, which ruins the arrows of a normal map")
def kept_as(m):
    from .check import textures

    f, kinds = m.raw, {}
    for i in range(len(f.all("images"))):
        kind = f.picture(i)[1] or "nothing that can be read"
        kinds[kind] = kinds.get(kind, 0) + 1
    if not kinds:
        raise Nothing(PLAIN)
    smeared = {source for _, what, used in textures(f) if what == "normalTexture" for source in f.sources(used["index"]) if f.picture(source)[1] == "JPEG"}
    return Known(list(kinds), ", ".join(f"{n} {kind}" for kind, n in sorted(kinds.items(), key=lambda one: -one[1])), f"{quantity(len(smeared), 'normal map')} as JPEG" if smeared else "", kinds)


@fact("texturing", "Same picture twice", "pictures that are there more than once, dot for dot, each taking its room again", "count", "counted", better="less")
def same_picture_twice(m):
    from hashlib import sha256

    f = m.raw
    seen = [sha256(f.picture(i)[0]).digest() for i in range(len(f.all("images"))) if f.picture(i)[0]]
    return len(seen) - len(set(seen))


@fact("texturing", "Pictures nobody wears", "pictures in the file that no part of it uses", "count", "counted", better="less")
def pictures_nobody_wears(m):
    if m.gltf:
        from .check import textures

        f = m.raw
        worn = {piece.get("material") for piece in f.pieces()}
        used = {source for i, _, one in textures(f) if i in worn for source in f.sources(one["index"])}
        names = [image.get("name") or image.get("uri") or f"picture {i}" for i, image in enumerate(f.all("images")) if i not in used]
    else:
        import bpy

        names = [image.name for image in bpy.data.images if image.type not in ("RENDER_RESULT", "COMPOSITING") and image not in m.images and image.size[0]]
    return Known(len(names), note=listing(names, 4))


@fact("texturing", "Sharp from", "how near a player can come before the dots of its paint grow larger than those of the screen", "metres", "worked out", better="less", first=True,
      beware=SCREEN + ". Goes by the size of the picture and not by what's in it")
def sharp_from(m):
    return SHARP / dots_a_metre(m).value


@fact("hair", "Cards", "flat see-through pieces, such as a leaf or a lock of hair painted on a sheet", "count", "counted", beware="From the side a card is a line. Turn it toward the player, or cross two")
def cards(m):
    from .maps import clear_ones

    s = m.surface
    order = np.flatnonzero(clear_ones(m)[s.kept])
    order = order[np.argsort(s.shell[order], kind="stable")]
    first = np.flatnonzero(np.r_[True, np.diff(s.shell[order]) != 0])
    of = np.repeat(np.arange(len(first)), np.diff(np.r_[first, len(order)]))
    way, away = m.facing(s.kept[order[first]]), s.points[s.corners[order]] - s.points[s.corners[order[first], 0]][of][:, None]
    off, far = np.abs(np.einsum("ijk,ik->ij", away, way[of])).max(1), np.linalg.norm(away, axis=2).max(1)
    return int((np.maximum.reduceat(off, first) < 1e-3 * np.maximum.reduceat(far, first)).sum())


@fact("hair", "Strands", "hairs, each a line of its own, with those that are only made for the picture", "count", "counted",
      beware="No glTF file can hold them. For a game they become cards or tubes, or the engine grows its own")
def strands(m):
    if m.gltf:
        raise Nothing("a glTF file can't hold any")
    import bpy

    each, now = {}, bpy.context.evaluated_depsgraph_get()
    for ob in (ob for ob in m.scene.objects if not ob.hide_render):
        if ob.type == "CURVES":  # nodes may make many more of the few that were combed
            each[ob.name] = len(ob.evaluated_get(now).data.curves)
        for system in ob.particle_systems:
            if system.settings.type == "HAIR":
                each[f"{system.name} on {ob.name}"] = system.settings.count * max(system.settings.rendered_child_count if system.settings.child_type != "NONE" else 1, 1)
    return Known(sum(each.values()), "" if each else "none", listing([f"{name} {n:,}" for name, n in each.items()], 4), each=each)


@fact("hair", "Gone from behind", "share of its surface on open sheets that a game draws from the front only, so from behind there's nothing", "share", "measured", better="less",
      beware="Where nobody can get behind it, such as under something that stands, it doesn't matter")
def gone_from_behind(m):
    return float(m.wide[~m.closed & one_sided(m)].sum() / m.wide.sum())