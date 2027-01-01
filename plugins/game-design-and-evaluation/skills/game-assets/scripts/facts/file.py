"""What a game has to load: how heavy the file is, what fills it, and whether everything it needs is there."""
from belongings import NOWHERE, lies_beside, strangers
from .fact import Known, Unsure, fact, np
from .say import listing, quantity, share


@fact("export", "File size", "to download and load", "megabytes", "read", better="less", first=True)
def file(m):
    if m.path.suffix.lower() == ".py":
        import scene
        from gde import door

        m.subject
        if not scene.BUILDS:
            raise Unsure("the scene has not been saved")
        return Known(door.snapshot(m.path, scene.BUILDS).stat().st_size / 1e6, note="size of the temporary Blender scene")
    beside = [place for _, place in m.stored.outside() if place and place.is_file()] if m.gltf else []
    return Known(sum(place.stat().st_size for place in [m.path, *beside]) / 1e6, note=f"with the {quantity(len(beside), 'file')} it needs beside it" if beside else "")


@fact("export", "What fills it", "share of the file that each kind of content takes", "", "read")
def what_fills_it(m):
    f, use = m.stored, {}

    def claim(accessor, what):
        if (view := f.told["accessors"][accessor].get("bufferView")) is not None:
            use.setdefault(view, what)

    for image in f.all("images"):
        if "bufferView" in image:
            use[image["bufferView"]] = "pictures"
    for clip in f.all("animations"):
        for sampler in clip["samplers"]:
            claim(sampler["input"], "movement"), claim(sampler["output"], "movement")
    for skin in f.all("skins"):
        if "inverseBindMatrices" in skin:
            claim(skin["inverseBindMatrices"], "skeleton")
    for piece in f.pieces():
        for name, accessor in piece["attributes"].items():
            claim(accessor, "skeleton" if name.startswith(("JOINTS", "WEIGHTS")) else "shape")
        for target in piece.get("targets", []):
            for accessor in target.values():
                claim(accessor, "expressions")
        if "indices" in piece:
            claim(piece["indices"], "shape")
        for squeezed in piece.get("extensions", {}).values():
            if "bufferView" in squeezed:
                use.setdefault(squeezed["bufferView"], "shape")
    each = {}
    for view, what in use.items():
        each[what] = each.get(what, 0) + f.told["bufferViews"][view]["byteLength"]
    for name, place in f.outside():
        if place and place.is_file() and any(lies_beside(image.get("uri") or "") == name for image in f.all("images")):
            each["pictures"] = each.get("pictures", 0) + place.stat().st_size
    whole = file(m).value * 1e6
    if sum(each.values()) > whole:
        raise Unsure("it says it holds more than it does")
    each["the rest"] = max(whole - sum(each.values()), 0)
    each = {what: size / whole for what, size in sorted(each.items(), key=lambda one: -one[1])}
    return Known(max(each, key=each.get), ", ".join(f"{what} {share(part)}" for what, part in each.items() if part >= 0.005), each=each)


@fact("export", "Corners it stores", "points the graphics card works through. A point counts again for every way it's shaded and every place it has on a picture", "count", "read", better="less")
def stored_corners(m):
    total = sum({piece["attributes"]["POSITION"]: m.raw.told["accessors"][piece["attributes"]["POSITION"]]["count"] for piece in m.raw.pieces()}.values())
    return Known(total, note=f"{total / max(m.raw.triangles(), 1):.2f} for each triangle. A smooth surface needs about 0.5, one that is all hard edges 3")


@fact("export", "Room its shape takes", "room its corners and triangles take on the graphics card, without the pictures", "megabytes", "read", better="less")
def shape_memory(m):
    from .raw import KIND, WIDTH

    lists = {a for piece in m.raw.pieces() for a in (*piece["attributes"].values(), *(a for target in piece.get("targets", []) for a in target.values()),
                                                    *([piece["indices"]] if "indices" in piece else []))}
    size = lambda one: one["count"] * WIDTH[one["type"]] * np.dtype(KIND[one["componentType"]]).itemsize
    return sum(size(m.raw.told["accessors"][a]) for a in lists) / 1e6


@fact("export", "Files it can't find", "files it needs that aren't where it looks for them", "count", "read", better="less", wrong=bool, first=True,
      beware="One outside its own folder counts too, because it isn't opened, and whoever gets the model won't have it. Only a .blend finds those")
def missing_files(m):
    if m.gltf:
        needs = m.stored.outside()
    else:
        import bpy

        m.scene  # which has Blender open it
        needs = [(block.name, m.path.parent / bpy.path.abspath(block.filepath, library=block.library)) for block in (*bpy.data.images, *bpy.data.libraries)
                 if block.filepath and not getattr(block, "packed_file", None) and getattr(block, "source", "FILE") == "FILE" and block.users]
        needs = [(name, place) for name, place in needs if NOWHERE not in place.parts] + [(name, None) for name in strangers]
    gone = [name if place else f"{name}, {NOWHERE}" for name, place in needs if not place or not place.is_file()]
    return Known(len(gone), note=listing(gone, 4) if gone else f"all {len(needs)} are there" if needs else "It holds everything itself")


@fact("export", "Faults in its structure", "places where the file breaks the rules of glTF that engines read it by", "count", "counted", better="less", wrong=bool, first=True,
      beware="Looks for what a broken export breaks. Khronos' own validator knows many more rules")
def structure_faults(m):
    from .check import faults

    found = faults(m.stored)
    return Known(len(found), note="; ".join(found[:3]) + (f"; and {len(found) - 3} more" if len(found) > 3 else ""))


@fact("export", "Extensions it needs", "additions to glTF without which an engine can't read it at all", "count", "read",
      beware="Those it only uses are ignored by an engine that doesn't know them, and then it looks a little different")
def extensions_needed(m):
    needed, used = m.stored.all("extensionsRequired"), m.stored.all("extensionsUsed")
    more = [name for name in used if name not in needed]
    return Known(len(needed), listing(needed, 6) or "none", f"uses {listing(more, 6)}" if more else "")
