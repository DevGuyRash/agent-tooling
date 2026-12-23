"""Scanned plants, rocks, grounds and skies from outside, where there are any. A place is whole without them and richer with them.

They come in the packs that packs.py knows and fetches, once somebody has said yes. The list of a pack says under `things` which of its files is what. A thing of which something is
missing counts as not there, and a place does without it.
"""


def find(name):
    """The files of one thing by what each is for, as {'diffuse': its path}, or None if it isn't all here. name: as 'models/fern_02'."""
    try:
        from packs import home, known, lacking
    except ImportError:  # the backgrounds were taken along without the rest
        return None
    for pack, told in known().items():
        parts = told.get("things", {}).get(name)
        if parts and not lacking(pack, [name]):
            return {part: home(pack) / path for part, path in parts.items()}
    return None


def missing(names):
    """Which of these aren't there."""
    return [name for name in names if find(name) is None]


# -- inside Blender ----------------------------------------------------------------------------------------------------------------------------


def _picture(place, path, plain):
    import bpy

    key = "picture", str(path)
    if key not in place.materials:
        image = place.materials[key] = place.keep(bpy.data.images.load(str(path)))
        if plain:
            image.colorspace_settings.name = "Non-Color"
    return place.materials[key]


def surface(t, name, at, size=2.0, turn=0.0, soft=0.25):
    """A scanned surface laid over a place from all sides, as (its colour, how rough it is, its height from 0 to 1), `size` metres to a repeat. None if it isn't here."""
    files = find("materials/" + name)
    if files is None:
        return None
    t.place.took.add("materials/" + name)
    where = (t.turned(at, turn) if turn else at) / size
    colour, rough, high = (t.node("ShaderNodeTexImage", {"Vector": where}, image=_picture(t.place, files[part], part != "diffuse"), projection="BOX", projection_blend=soft)["Color"]
                           for part in ("diffuse", "rough", "displacement"))
    return colour, rough.x, high.x


def mixed(t, name, at, size=2.0, patch=None, turn=0.9):
    """The same, laid twice at different sizes and mixed in patches, so that nobody sees it repeat."""
    one = surface(t, name, at, size)
    if one is None:
        return None
    other = surface(t, name, at + (size * 0.37, size * 0.61, 0), size * 1.37, turn)
    share = t.step(t.noise(at + 31, patch or size * 0.9, detail=3) + (one[2] - other[2]) * 0.35, 0.44, 0.56)
    return tuple(t.mix(share, a, b) for a, b in zip(one, other))


def models(place, name):
    """The things in one model of a pack, each standing at 0, 0, 0, as a group to strew copies of. None if it isn't here."""
    import bpy

    import scene

    files = find("models/" + name)
    if files is None:
        return None
    place.took.add("models/" + name)
    before = {kind: set(getattr(bpy.data, kind)) for kind in ("objects", "meshes", "materials", "images", "node_groups", "collections")}
    active = bpy.context.view_layer.active_layer_collection
    group = place.keep(bpy.data.collections.new(f"{place.name} {name}"))
    scene.import_gltf(str(files["model"]))
    bpy.context.view_layer.active_layer_collection = active
    bpy.context.view_layer.update()
    new = [ob for ob in bpy.data.objects if ob not in before["objects"]]
    for kind, had in before.items():
        for block in getattr(bpy.data, kind):
            if block not in had and block != group:
                place.keep(block)
    for ob in new:
        ob["stage"] = True
        for home in list(ob.users_collection):
            home.objects.unlink(ob)
    for ob in sorted((ob for ob in new if ob.type == "MESH"), key=lambda ob: ob.name):
        turned = ob.matrix_world.copy()
        ob.parent = None
        turned.translation = (0, 0, 0)
        ob.data.transform(turned)
        ob.matrix_world.identity()
        group.objects.link(ob)
    return group
