"""What doesn't stay as it is: smoke, sparks and splashes, and whatever moves by rules and not by hand."""
from .fact import Known, Nothing, fact
from .say import listing


@fact("effects", "Come and go", "parts that shrink to nothing or grow out of it in some clip, as sparks and smoke do", "count", "sampled", slow=True)
def come_and_go(m):
    found = {}
    for name, clip in m.followed.items():
        for part, across in zip(m.parts, clip.across.T):
            if across.min() < 0.02 * across.max() and across.max() > 1e-3 * m.size:
                gone = clip.times[across < 0.02 * across.max()]
                found.setdefault(part.name, f"{part.name} is gone {gone.min():.2f} s into {name}")
    return Known(len(found), note=listing(list(found.values()), 3), each=found)


def _set_up(m):
    """Every object in a .blend, once it's open."""
    if m.gltf:
        raise Nothing("a glTF file holds only what came out of it")
    return [ob for ob in m.scene.objects if not ob.hide_render]


@fact("effects", "Particles", "specks that something gives off, such as sparks, rain or dust", "count", "counted", beware="Hair counts as strands. A game makes its own from a recipe, so these have to be set up there again")
def particles(m):
    each = {f"{system.name} from {ob.name}": system.settings.count for ob in _set_up(m) for system in ob.particle_systems if system.settings.type == "EMITTER"}
    return Known(sum(each.values()), "" if each else "none", listing([f"{name} {n:,}" for name, n in each.items()], 4), each=each)


@fact("effects", "Smoke and mist", "things filled with something light gets stuck in, such as smoke, fog or a cloud", "count", "counted", beware="Heavy for any renderer. Games often fake it with cards or in the light itself")
def smoke_and_mist(m):
    names = []
    for ob in _set_up(m):
        trees = [slot.material.node_tree for slot in ob.material_slots if slot.material and slot.material.node_tree]
        if ob.type == "VOLUME" or any(node.type == "OUTPUT_MATERIAL" and node.is_active_output and node.inputs["Volume"].is_linked for tree in trees for node in tree.nodes):
            names.append(ob.name)
    return Known(len(names), "" if names else "none", listing(names, 4))


SIMULATED = dict(CLOTH="cloth", SOFT_BODY="soft bodies", FLUID="smoke or water", DYNAMIC_PAINT="wet paint", COLLISION="things others bump into")


@fact("simulation", "Moved by rules", "parts whose motion Blender works out by itself, such as cloth, water or falling stones", "count", "counted", first=True, beware="A game can't take the rules along. The motion has to be written into bones or shapes first, or set up there again")
def moved_by_rules(m):
    kinds = {}
    for ob in _set_up(m):
        mine = [SIMULATED[mod.type] for mod in ob.modifiers if mod.type in SIMULATED and mod.type != "COLLISION"] + (["rigid bodies"] if ob.rigid_body and ob.rigid_body.type == "ACTIVE" else [])
        for kind in mine:
            kinds[kind] = kinds.get(kind, 0) + 1
    return Known(sum(kinds.values()), "" if kinds else "none", listing([f"{kind} {n}" for kind, n in kinds.items()], 5), each=kinds)


@fact("simulation", "Not written down", "simulations whose motion isn't kept, so it has to run from the start again every time, and can come out different", "count", "counted", better="less")
def not_written_down(m):
    names = []
    for ob in _set_up(m):
        caches = [mod.point_cache for mod in ob.modifiers if mod.type in ("CLOTH", "SOFT_BODY")] + [system.point_cache for system in ob.particle_systems if system.settings.type == "EMITTER"]
        caches += [m.scene.rigidbody_world.point_cache] if ob.rigid_body and ob.rigid_body.type == "ACTIVE" and m.scene.rigidbody_world else []
        names += [ob.name for cache in caches if not cache.is_baked]
    return Known(len(names), "" if names else "none", listing(list(dict.fromkeys(names)), 4))
