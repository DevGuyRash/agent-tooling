"""How it's lit: its lamps, what keeps their light away, what shows up in its surface, and what it takes to follow rays through it."""
from .fact import Known, Nothing, fact, np
from .say import figures, listing

KINDS = dict(POINT="lamps that shine all round", SPOT="spotlights", SUN="suns", AREA="soft panels")


def _lamps(m):
    from measure import lamps

    m.subject  # they're in the scene it opens
    found = lamps()
    if not found:
        raise Nothing("it has no lamps")
    return found


@fact("lighting", "Lamps", "lamps that come with it", "count", "counted", first=True, beware="In a .blend the photographer's lamps count too")
def lamps(m):
    from measure import lamps as shining

    m.subject
    found = shining()
    kinds = {kind: sum(ob.data.type == kind for ob in found) for kind in KINDS}
    return Known(len(found), "" if found else "none", ", ".join(f"{n} {KINDS[kind]}" for kind, n in kinds.items() if n))


@fact("lighting", "Strongest lamp", "how strong it is in the file's own numbers, in candela, or for a sun in lux. A candle is 1", "", "read",
      beware="Many engines take the number as it is. Then over 100 indoors turns everything white, unless the camera is set for it")
def strongest_lamp(m):
    from measure import strength

    found = _lamps(m)
    top = max(found, key=lambda ob: strength(ob.data))
    power = strength(top.data)
    return Known(round(float(power), 3), figures(power), top.name, {ob.name: float(strength(ob.data)) for ob in found})


@fact("lighting", "Lamps on one part", "the most lamps that reach the same part. Many engines light a part with eight and drop the rest without a word", "count", "counted", better="less",
      beware="Goes by the box around each part. A sun reaches everything and isn't counted")
def lamps_on_one_part(m):
    from measure import lamps_on

    _lamps(m)
    counts = lamps_on(m.subject.parts)
    top = int(np.argmax(counts))
    return Known(int(counts[top]), note=m.subject.parts[top].name if counts[top] else "")


@fact("lighting", "Lamps without end", "lamps with no reach set, so a game works them out for everything in the level", "count", "counted", better="less")
def lamps_without_end(m):
    names = [ob.name for ob in _lamps(m) if ob.data.type != "SUN" and not ob.data.use_custom_distance]
    return Known(len(names), note=listing(names, 4))


@fact("lighting", "Colour of its lamps", "how warm or cold each lamp is, in kelvin: 1,900 for a candle, 2,700 for a bulb, 6,500 for daylight and more for a blue sky", "", "worked out")
def colour_of_its_lamps(m):
    from .colour import kelvin, written

    each = {}
    for ob in _lamps(m):
        lamp, light = ob.data, np.array(ob.data.color[:])
        heat = lamp.temperature if lamp.use_temperature and np.ptp(light) < 1e-3 else None
        if lamp.use_temperature:  # it glows like something that hot, and its colour tints that
            light = light * np.array(lamp.temperature_color[:])
            light /= max(light.max(), 1e-9)
        heat = heat or kelvin(light)
        each[ob.name] = f"{written(light)}" + (f" {heat:,.0f} K" if heat else "")
    return Known(list(each.values()), listing(list(dict.fromkeys(each.values())), 4), each=each)


def _reach(ob, point):
    """How much light a lamp brings to a point, in one measure for all kinds of them."""
    from mathutils import Vector

    lamp, way = ob.data, Vector(point) - ob.matrix_world.translation
    power = lamp.energy * 2.0**lamp.exposure
    if lamp.type == "SUN":
        return power
    if lamp.use_custom_distance and way.length > lamp.cutoff_distance:
        return 0.0
    ahead, far = -(ob.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized().dot(way.normalized()), max(way.length, 1e-6)
    if lamp.type == "AREA":
        return max(ahead, 0) * power / (np.pi * far**2)
    if lamp.type == "SPOT" and ahead < np.cos(lamp.spot_size / 2):
        return 0.0
    return power / (4 * np.pi * far**2)


def _shares(m):
    """Every lamp that reaches the middle of the model, and its share of the light there, the strongest first."""
    from measure import unit

    middle = (m.low + m.high) / 2 / unit()
    each = [(ob, _reach(ob, middle)) for ob in _lamps(m)]
    whole = sum(much for _, much in each)
    if not whole > 0:
        raise Nothing("none of its lamps reaches it")
    return middle, sorted(((ob, much / whole) for ob, much in each if much > 0), key=lambda one: -one[1])


@fact("lighting", "Main light", "share of all the light that reaches its middle which comes from one lamp, the strongest. Around two thirds gives it a bright side and a dark one. Much less leaves it flat", "share", "worked out",
      beware="Goes by how strong and how far each lamp is, not by its colour or by what stands in its way")
def main_light(m):
    _, each = _shares(m)
    return Known(each[0][1], note=listing([f"{ob.name} {part:.0%}" for ob, part in each], 5), each={ob.name: part for ob, part in each})


@fact("lighting", "Where the main light is", "how far round and how far up the strongest lamp stands, seen from the model, with its front at 0 and its left at 90", "", "worked out",
      beware="From the front it flattens, from the side it shapes, from behind it draws the outline", goes_by=("place",))
def where_the_main_light_is(m):
    from mathutils import Vector

    middle, each = _shares(m)
    ob = each[0][0]
    way = ob.matrix_world.to_3x3() @ Vector((0, 0, 1)) if ob.data.type == "SUN" else ob.matrix_world.translation - Vector(middle)
    round_, up = float(np.degrees(np.arctan2(way.x, -way.y))) % 360, float(np.degrees(np.arctan2(way.z, np.hypot(way.x, way.y))))
    sides = "the front", "the front left", "the left", "the back left", "the back", "the back right", "the right", "the front right"
    high = "straight above" if up > 75 else f"{'high ' if up > 40 else 'low ' if up < 10 else ''}{sides[round(round_ / 45) % 8]}"
    return Known([round(round_, 1), round(up, 1)], f"from {high}", ob.name)


@fact("lighting", "Light all around it", "what lights it from everywhere at once: a picture of a real place, a sky, a pattern or one plain colour", "", "read")
def light_all_around_it(m):
    if m.gltf:
        raise Nothing("a glTF file leaves that to whoever shows it")
    world = m.scene.world
    if world is None:
        return Known("none", "none")
    kinds = {node.type: node for node in world.node_tree.nodes} if world.node_tree else {}
    strong = kinds["BACKGROUND"].inputs["Strength"].default_value if "BACKGROUND" in kinds else 1.0
    if "TEX_ENVIRONMENT" in kinds and kinds["TEX_ENVIRONMENT"].image:
        return Known("a picture", f"a picture, {kinds['TEX_ENVIRONMENT'].image.name}", f"{strong:.3g} times as strong as it is" if abs(strong - 1) > 1e-3 else "")
    if "TEX_SKY" in kinds:
        return Known("a sky", "a sky worked out from where the sun stands")
    from .colour import written

    if "BACKGROUND" in kinds and kinds["BACKGROUND"].inputs["Color"].is_linked:
        return Known("a pattern", "a pattern that nodes make")
    plain = np.array((kinds["BACKGROUND"].inputs["Color"].default_value if "BACKGROUND" in kinds else world.color)[:3])
    return Known("one colour", f"one colour, {written(plain * strong)}" if (plain * strong).max() > 1e-4 else "none")


# ---- shadows
FROM = 45, 45  # high over the front left, where a studio puts its main lamp and painters imagine it


def _toward():
    round_, up = np.radians(FROM)
    return np.array([np.sin(round_) * np.cos(up), -np.cos(round_) * np.cos(up), np.sin(up)])


@fact("shadows", "Shades itself", "share of its surface that faces a lamp high over its front left and lies in the shadow of its own parts. Deep forms cast shadows on themselves, and those tell the eye how deep they are", "share", "sampled", first=True,
      beware="0 is a plain block or a ball, which has no part that could stand in the way of another")
def shades_itself(m):
    spots, tree, way = m.spots(4000), m.tree, _toward()
    lit = np.flatnonzero(spots.facing @ way > 0.02)
    if len(lit) < 50:
        raise Nothing("next to nothing on it faces that way")
    starts = (spots.points[lit] + spots.facing[lit] * m.size * 1e-5).tolist()
    return float(np.mean([tree.ray_cast(start, way.tolist())[0] is not None for start in starts]))


@fact("shadows", "Holes in its shadow", "share of its outline, seen from such a lamp, where light meets the back of a face that is drawn from the front only. A game lets it through there", "share", "measured", better="less",
      beware="Some engines draw shadows from both sides whatever the material says")
def holes_in_its_shadow(m):
    from .surface import one_sided

    eye = m.eye(*FROM)
    who, _ = eye.nearest(~m.ink)
    shown = who[who >= 0]
    behind = (m.facing(shown) @ _toward() < 0) & one_sided(m)[shown]
    return float(behind.mean())


@fact("shadows", "Lamps without a shadow", "lamps that shine through everything, because they cast none", "count", "read", beware="A weak one that only fills in is often set so on purpose, to save work")
def lamps_without_a_shadow(m):
    if m.gltf:
        raise Nothing("a glTF file leaves that to whoever shows it")
    names = [ob.name for ob in _lamps(m) if not ob.data.use_shadow]
    return Known(len(names), note=listing(names, 4))


@fact("shadows", "How large its main lamp looks", "how wide the strongest lamp is as seen from the model. The sun takes half a degree and draws sharp shadows, a window beside somebody takes 40 and draws soft ones", "degrees", "worked out")
def how_large_its_main_lamp_looks(m):
    from mathutils import Vector

    middle, each = _shares(m)
    ob, lamp = each[0][0], each[0][0].data
    far = max((ob.matrix_world.translation - Vector(middle)).length, 1e-6)
    if lamp.type == "SUN":
        wide = float(np.degrees(lamp.angle))
    else:
        x, y, _ = np.abs(ob.matrix_world.to_scale())
        across = max(lamp.size * x, (lamp.size_y if lamp.shape in ("RECTANGLE", "ELLIPSE") else lamp.size) * y) if lamp.type == "AREA" else 2 * lamp.shadow_soft_size
        wide = float(np.degrees(2 * np.arctan(across / 2 / far)))
    return Known(wide, note=ob.name)


# ---- reflections
@fact("reflections", "Mirrors", "share of its surface so smooth that one can make out in it what stands around. A game needs a picture of the surroundings for that, or rays", "share", "sampled", first=True,
      beware="Roughness below 0.2. Where nothing stands around there's nothing to see in it, and it looks black or flat")
def mirrors(m):
    rough = np.where(m.whole, m.seen.rough, np.nan)
    if not np.isfinite(rough).any():
        raise Nothing("it isn't lit, so nothing on it shines")
    return float((rough < 0.2).mean())


@fact("reflections", "Largest flat mirror", "the largest flat part that is so smooth. Tricks that serve a curved surface show the wrong thing in a flat one, so it takes a second look at the scene, or rays", "square metres", "measured")
def largest_flat_mirror(m):
    from measure import connected
    from .paint import Corners

    flat = m.meets.turn < 0.5
    of = connected(len(m.at), np.stack([m.meets.one[flat], m.meets.other[flat]], 1))
    size = np.bincount(of, m.wide)
    for piece in np.argsort(-size)[:40]:
        if size[piece] < 1e-4 * m.wide.sum():
            break
        mine = np.flatnonzero(of == piece)
        ways = m.facing(mine)
        if (ways @ (ways * m.wide[mine][:, None]).sum(0)).min() < np.cos(np.radians(1)) * np.linalg.norm((ways * m.wide[mine][:, None]).sum(0)):
            continue  # it bends little by little, as a car's bonnet does
        mine = mine[np.argsort(-m.wide[mine])[:200]]
        rough = m.paint.at(Corners(mine, np.full((len(mine), 3), 1 / 3))).rough
        if np.isfinite(rough).any() and np.nanmedian(rough) < 0.2:
            return Known(float(size[piece]), note=f"on {m.where(mine[0])}")
    return Known(0.0, "none")


@fact("reflections", "Places that catch reflections", "spots in the scene where a renderer takes a picture of the surroundings, to show in whatever shines", "count", "read")
def places_that_catch_reflections(m):
    if m.gltf:
        raise Nothing("a glTF file leaves that to whoever shows it")
    names = [ob.name for ob in m.scene.objects if ob.type == "LIGHT_PROBE"]
    return Known(len(names), "" if names else "none", listing(names, 4))


# ---- ray tracing
@fact("ray_tracing", "Surfaces in a row", "how many of its surfaces lie behind each other where a ray meets it, on average. Glass, leaves and wires make a ray go through many of them", "times", "measured", first=True,
      beware="From nine sides. A closed solid has two, one to go in by and one to come out")
def surfaces_in_a_row(m):
    from .likeness import AROUND

    counts = [np.bincount(m.eye(*side, 256).layers()[0]) for side in AROUND.values()]
    each = [float(count[count > 0].mean()) for count in counts if (count > 0).any()]
    if not each:
        raise Nothing("nothing of it shows")
    return float(np.mean(each))


@fact("ray_tracing", "Makes rays stop and ask", "share of its surface that is cut out by a picture. A ray has to look up at every hit whether anything is there, which is the slowest thing it does", "share", "measured", better="less")
def makes_rays_stop_and_ask(m):
    from .paint import pictures_of

    cut = np.array([bool(material) and any(node.outputs["Alpha"].is_linked for node in pictures_of(material, "Alpha")) for material in m.materials])[m.material]
    return float(m.wide[cut].sum() / m.wide.sum())


@fact("ray_tracing", "Sorted anew every frame", "triangles that change shape as it moves, so the tree by which rays find them has to be fitted again for every picture", "count", "counted", better="less",
      beware="Parts that move as a whole cost next to nothing")
def sorted_anew_every_frame(m):
    if not m.clips.entries:
        return 0
    bends = lambda ob: ob.type == "MESH" and (any(mod.type == "ARMATURE" and mod.object for mod in ob.modifiers) or bool(ob.data.shape_keys and ob.data.shape_keys.animation_data))
    return sum(len(part.corners) for part in m.parts if bends(part.owner))


@fact("ray_tracing", "Boxes entered for nothing", "how many boxes around single triangles a ray enters for each triangle it really hits. Long, slanted slivers have large, empty boxes and slow every ray that passes by", "times", "sampled", better="less",
      beware="Two is as low as it gets for flat squares. How an engine groups them on top of that is its own affair")
def boxes_entered_for_nothing(m):
    low, high, rng = m.at.min(1), m.at.max(1), np.random.default_rng(0)
    many = int(np.clip(1e7 / len(m.at), 40, 400))
    spots = m.spots(many)
    ways = rng.normal(size=(many, 3))
    ways /= np.linalg.norm(ways, axis=1)[:, None]
    entered = hit = 0
    a, b, c = m.at.transpose(1, 0, 2)
    for start, way in zip(spots.points - ways * m.size * 2, ways):
        with np.errstate(divide="ignore", invalid="ignore"):
            near, far = (low - start) / way, (high - start) / way
        inside = np.nanmax(np.minimum(near, far), 1) <= np.nanmin(np.maximum(near, far), 1) + 1e-9 * m.size
        some = np.flatnonzero(inside)
        entered += len(some)
        # Which of those the ray really goes through, by where it lies to each of the three sides.
        p, q, r = a[some] - start, b[some] - start, c[some] - start
        u, v, w = (np.einsum("ij,j->i", np.cross(x, y), way) for x, y in ((q, r), (r, p), (p, q)))
        hit += int(((u >= 0) & (v >= 0) & (w >= 0) | (u <= 0) & (v <= 0) & (w <= 0)).sum())
    return entered / max(hit, 1)


@fact("ray_tracing", "Bounces it is given", "how often a ray may bounce before Cycles gives it up. Glass inside glass and mirrors that face each other need the most", "count", "read", beware="Set too low, thick glass turns black")
def bounces_it_is_given(m):
    from .showing import _scene

    scene = _scene(m)
    if scene.render.engine != "CYCLES":
        raise Nothing("it isn't set to be rendered by rays")
    rays = scene.cycles
    return Known(rays.max_bounces, note=f"{rays.diffuse_bounces} off dull surfaces, {rays.glossy_bounces} off shiny ones, {rays.transmission_bounces} through glass, {rays.transparent_max_bounces} through cut-outs")
