"""What stands about on a stage besides the lamps: a sun, a ring of neon, the slats of a blind, dust in a beam, embers.

Each is placed and sized from the model and hangs on the post that carries the lamps, so it stays behind the model when that turns. What moves
goes round with the film and is back where it began at its end. All of them are there for the eye. Light on the model comes from the lamps.
"""
from __future__ import annotations

import math

from mathutils import Matrix, Vector
import numpy as np

from . import choosing, framing, moves
from .colours import blend, tint
from .nodes import Tree


class Made:
    """One of them in the scene: its objects, the numbers that fade it in and out, and what moves it, if anything does."""

    def __init__(self, shapes, moving=None):
        self.objects, self.shown, self.moving = [ob for ob, _ in shapes], [shown for _, shown in shapes if shown], moving

    def at(self, share, seconds):
        """Put it where it is so far round a film of so many seconds."""
        if self.moving:
            for ob, spot in zip(self.objects, self.moving(share, seconds)):
                ob.location = spot


def build(prop, rig):
    return KINDS[prop.kind](prop, rig)


# --- the pieces they are made of ---------------------------------------------------------------------------------------------------------


def _shape(rig, name, points, faces, material, at=(0, 0, 0), facing=None, size=1.0, smooth=False):
    """An object on the post. facing: which way its flat side looks, where it has one."""
    mesh = rig.make("meshes", name)
    mesh.from_pydata([tuple(map(float, point)) for point in points], [], faces)
    if smooth:
        mesh.shade_smooth()
    mesh.materials.append(material)
    ob = rig.stand(name, mesh)
    ob.matrix_basis = Matrix.LocRotScale(Vector(at), Vector(facing).to_track_quat("Z", "Y") if facing is not None else None, (size,) * 3)
    ob.visible_diffuse = ob.visible_shadow = ob.visible_volume_scatter = False
    return ob


def _shining(rig, name, draw, air=False):
    """A material that shines. draw: gives its colour, how strongly it shines and how much it covers what's behind it, from the tree it's made in.
    air: it's only lit air, and covers nothing. Gives the material and the number that fades it in."""
    material = rig.make("materials", name)
    material.cycles.emission_sampling = "NONE"
    t = Tree(material)
    shown = t("Value")
    shown.default_value = 1
    colour, power, *cover = draw(t)
    if air:
        material.surface_render_method = "BLENDED"
        whole = t("AddShader", t("BsdfTransparent"), t("Emission", colour, t.sums(power, ("MULTIPLY", shown))))
    else:
        whole = t("MixShader", t.sums(shown, ("MULTIPLY", *cover)) if cover else shown, t("BsdfTransparent"), t("Emission", colour, power))
    t("OutputMaterial", {"Surface": whole})
    return material, shown


def _colour(warm):
    """A colour at its strongest, for something that shines with it."""
    return np.array(tint(warm) / tint(warm).max())


def _air(rig, prop, name, away, at, facing, size, reach, flat=1.0):
    """The glow in the air round something bright. away: how far from it a place is, worked out from the two directions across."""

    def draw(t):
        across = t("SeparateXYZ", t("TexCoord", out="Object"))
        x, y = across.node.outputs[:2]
        far = away(t, x, y)
        edge = t.ramp(_out(t), 0.6 * reach, reach, 1, 0)
        near = t.sums(far, ("DIVIDE", -0.07 * flat), ("EXPONENT",), ("MULTIPLY", 0.20))
        wide = t.sums(far, ("DIVIDE", -0.42 * flat), ("EXPONENT",), ("MULTIPLY", 0.10))
        strong = t.sums(near, ("ADD", wide), ("MULTIPLY", edge), ("MULTIPLY", min(prop.power, 3.0)))
        if rig.room.floor:  # it doesn't end in a line where the floor begins
            strong = t.sums(strong, ("MULTIPLY", t.ramp(t("SeparateXYZ", t("NewGeometry", out="Position"), out=2), rig.floor, rig.floor + 0.35 * rig.size)))
        return _between(t, prop, x, y), strong

    material, shown = _shining(rig, name, draw, air=True)
    corners = [(-reach, -reach, 0), (reach, -reach, 0), (reach, reach, 0), (-reach, reach, 0)]
    return _shape(rig, name, corners, [(0, 1, 2, 3)], material, at, facing, size), shown


def _between(t, prop, x, y):
    """The colour of something at a place on it: from its first one into its other, from the left to the right or from the top to the foot."""
    if prop.other is None:
        return _colour(prop.warm)
    along = t.sums(y, ("MULTIPLY", -1)) if prop.falls else t.sums(x, ("MULTIPLY", prop.flip))
    return t.mix(t.ramp(along, -0.85, 0.85), _colour(prop.warm), _colour(prop.other))


def _out(t):
    """How far a place on something is from its middle, where its edge is at 1."""
    return t("VectorMath", t("TexCoord", out="Object"), operation="LENGTH", out="Value")


def _spot(prop, rig):
    """Where it stands, counted from the post, and the way from there to the model."""
    way = framing.toward(rig.base + prop.side, prop.up)
    return Vector(rig.model.middle + way * prop.away * rig.size) - rig.post.location, -way


def _circle(n):
    turns = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.stack([np.cos(turns), np.sin(turns)], 1)


def _many(rig, name, one, sides, spots, sizes, shines, material, turns=None, **where):
    """Many small things in one object. one, sides: the points and faces of each. shines: the colour each shines with, as amounts of light."""
    placed = np.asarray(one, float) if turns is None else np.einsum("nij,kj->nki", turns, one)
    points = (placed * np.asarray(sizes)[:, None, None] + np.asarray(spots)[:, None]).reshape(-1, 3)
    n = len(one)
    ob = _shape(rig, name, points, [tuple(n * i + j for j in side) for i in range(len(spots)) for side in sides], material, **where)
    shine = ob.data.attributes.new("shine", "FLOAT_COLOR", "POINT")
    shine.data.foreach_set("color", np.repeat(np.pad(shines, ((0, 0), (0, 1)), constant_values=1), n, 0).astype(np.float32).ravel())
    return ob


SPECK = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
SIDES = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]


def _own(t):
    """The colour that each of many small things was given."""
    return t("Attribute", attribute_name="shine")


def _round_it(prop, rig, rng, n, tall):
    """So many places round a model, beside it and behind it. None is in it, and none so far before it that it would hang in front of the lens."""
    spots = np.empty((0, 3))
    way = framing.toward(rig.base, 0)
    while len(spots) < n:
        some = rng.uniform(-1, 1, (4 * n, 3)) * np.array([prop.size, prop.size, tall]) * rig.size
        off = np.linalg.norm(some * [1, 1, rig.size / max(rig.model.tall / 2, 1e-6) * 0.7], axis=1)
        spots = np.concatenate([spots, some[(np.linalg.norm(some[:, :2], axis=1) < prop.size * rig.size) & (off > 0.6 * rig.size) & (some @ way < 0.45 * rig.size)]])
    return spots[:n]


# --- what there is -----------------------------------------------------------------------------------------------------------------------


def disc(prop, rig):
    """A great sun or a moon behind the model, never so small that it's hidden by it."""
    at, way = _spot(prop, rig)
    local = (rig.model.points - rig.model.middle) @ rig.shot.eye.turn[:, :2]
    broad = float(np.quantile(np.abs(local), 0.97, axis=0).min())  # half of the model's width or its height, whichever is less
    wide = max(prop.size * rig.size, 1.2 * broad * (1 + prop.away * rig.size / rig.shot.eye.far))

    def draw(t):
        across = t("SeparateXYZ", t("TexCoord", out="Object"))
        return _between(t, prop, *across.node.outputs[:2]), prop.power, t.ramp(_out(t), 0.985, 1.0, 1, 0)

    material, shown = _shining(rig, "disc", draw)
    sun = _shape(rig, "disc", [(x, y, 0) for x, y in _circle(128)], [tuple(range(128))], material, at, way, wide), shown
    far = lambda t, x, y: t.sums(_out(t), ("SUBTRACT", 1), ("MAXIMUM", 0))
    return Made([sun, _air(rig, prop, "disc glow", far, at - Vector(way) * 0.05 * rig.size, way, wide, 3.4)])


def ring(prop, rig):
    """A tube of neon bent into a circle, round the upper part of the model. Something long has it as an arch."""
    at, way = _spot(prop, rig)
    wide = prop.size * rig.size
    if at.z > 0.6 * wide:
        at.z += 0.07 * rig.model.tall
    top = lambda: framing.seen(rig.shot.eye, [np.array(at + rig.post.location) + [0, 0, 1.03 * wide]], rig.shape)[0][0, 1]
    while top() < 0.03 and wide > 0.3 * rig.size:  # all of it is in the picture
        wide *= 0.97
    round_, tube = _circle(160), _circle(12) * 0.017
    points = [(x * (1 + a), y * (1 + a), b) for x, y in round_ for a, b in tube]
    faces = [(i * 12 + j, i * 12 + (j + 1) % 12, (i + 1) % 160 * 12 + (j + 1) % 12, (i + 1) % 160 * 12 + j) for i in range(160) for j in range(12)]
    material, shown = _shining(rig, "ring", lambda t: (_between(t, prop, *t("SeparateXYZ", t("TexCoord", out="Object")).node.outputs[:2]), prop.power))
    far = lambda t, x, y: t.sums(_out(t), ("SUBTRACT", 1), ("ABSOLUTE",))
    return Made([(_shape(rig, "ring", points, faces, material, at, way, wide, True), shown), _air(rig, prop, "ring glow", far, at, way, wide, 2.6)])


def tubes(prop, rig):
    """Upright tubes of light in two rows that lead away behind the model."""
    made = []
    back, right = -framing.toward(rig.base, 0), np.array([math.cos(math.radians(rig.base)), math.sin(math.radians(rig.base)), 0])
    tall = prop.size * rig.size
    for i in range(prop.count):
        side, pair = (1 if i % 2 else -1), i // 2
        one = prop._replace(warm=prop.other if side * prop.flip > 0 and prop.other else prop.warm, other=None)
        at = (right * side * prop.away * (1 + 0.10 * pair) + back * (0.2 + 1.15 * pair)) * rig.size + [0, 0, 0.55 * tall]
        points = [(x, y, z) for z in (-1, 1) for x, y in _circle(16) * 0.028]
        faces = [(j, (j + 1) % 16, 16 + (j + 1) % 16, 16 + j) for j in range(16)] + [tuple(range(16, 32)), tuple(range(15, -1, -1))]
        material, shown = _shining(rig, "tube", lambda t: (_colour(one.warm), one.power))
        made.append((_shape(rig, "tube", points, faces, material, at, None, tall / 2, True), shown))
        far = lambda t, x, y: t("VectorMath", t("CombineXYZ", x, t.sums(y, ("ABSOLUTE",), ("SUBTRACT", 1), ("MAXIMUM", 0))), operation="LENGTH", out="Value")
        made.append(_air(rig, one, "tube glow", far, at + back * 0.05 * rig.size, -back, tall / 2, 2.4, 0.8))
    return Made(made)


def motes(prop, rig):
    """Dust that hangs in the light and hardly moves."""
    rng = np.random.default_rng(5)
    made, ways = [], []
    middle = Vector(rig.model.middle) - rig.post.location
    material, shown = _shining(rig, "motes", lambda t: (_own(t), prop.power), air=True)
    for _ in range(6):
        n = prop.count // 6
        spots, strong = _round_it(prop, rig, rng, n, 1.1), rng.uniform(0, 1, n) ** 3  # most of it is hardly there
        made.append((_many(rig, "motes", SPECK, SIDES, spots, (0.0012 + 0.0026 * strong) * rig.size, (0.10 + 0.9 * strong)[:, None] * _colour(prop.warm), material, at=middle), shown))
        ways.append((rng.uniform(0, 2 * math.pi, 3), rng.uniform(0.6, 1.4, 3)))

    def moving(share, seconds):
        t = 2 * math.pi * moves.times(seconds, 15) * share
        for start, far in ways:
            yield middle + Vector(0.13 * rig.size * far * np.sin(np.array([t, t, 2 * t]) + start) * [1, 1, 0.6])

    return Made(made, moving)


def embers(prop, rig):
    """Sparks that rise from the floor, sway and go out."""
    rng = np.random.default_rng(7)
    tall, made, starts = 2.3 * rig.size, [], []

    def draw(t):
        up = t("SeparateXYZ", t("NewGeometry", out="Position"), out=2)
        comes, goes = t.ramp(up, rig.floor, rig.floor + 0.10 * tall), t.ramp(up, rig.floor + 0.2 * tall, rig.floor + 0.95 * tall, 1, 0)
        return _own(t), t.sums(comes, ("MULTIPLY", goes), ("MULTIPLY", prop.power))

    material, shown = _shining(rig, "embers", draw, air=True)
    for _ in range(16):
        n = prop.count // 16
        spots, hot, big = _round_it(prop, rig, rng, n, 0.5), rng.uniform(0, 1, n) ** 2, rng.uniform(0, 1, n) ** 4
        # Each is a short streak along the way it flies, which is upward and a little to one side.
        up = rng.normal(0, 0.45, (n, 3)) * [1, 1, 0] + [0, 0, 1]
        up /= np.linalg.norm(up, axis=1)[:, None]
        right = np.cross(up, [0, 1, 0])
        right /= np.linalg.norm(right, axis=1)[:, None]
        turns = np.stack([right, np.cross(up, right), up * rng.uniform(1.5, 5, n)[:, None]], 2)
        shines = np.stack([_colour(1750 + 900 * share) for share in hot]) * (0.25 + 0.75 * hot)[:, None]
        made.append((_many(rig, "embers", SPECK, SIDES, spots, (0.0011 + 0.0026 * big) * rig.size, shines, material, turns), shown))
        starts.append((rng.uniform(), rng.uniform(0, 2 * math.pi, 2), rng.uniform(3.5, 7.0)))

    def moving(share, seconds):
        for start, sways, long in starts:
            gone = (share * moves.times(seconds, long) + start) % 1
            wave = 0.09 * rig.size * np.sin(2 * math.pi * 2 * gone + sways)
            yield Vector((*wave, (1.6 * gone - 0.3) * tall))

    return Made(made, moving)


def bokeh(prop, rig):
    """Lamps of a town far behind, out of focus. They are drawn as the discs a lens makes of them, so that they look the same through any lens."""
    rng = np.random.default_rng(11)
    way = framing.toward(rig.base + prop.side, 0)
    right = np.cross(way, [0, 0, 1])
    rim = np.concatenate([[(0, 0)], _circle(28)])

    def draw(t):
        far = t("VectorMath", t("TexCoord", out="UV"), operation="LENGTH", out="Value")
        body = t.ramp(far, 0.55, 0.92, 0.55, 1.0)  # brighter toward its rim, as through a real lens
        return _own(t), t.sums(body, ("MULTIPLY", t.ramp(far, 0.9, 1.0, 1, 0)), ("MULTIPLY", prop.power))

    material, shown = _shining(rig, "bokeh", draw, air=True)
    colours = [_colour(warm) for warm in (prop.warm, prop.warm, prop.other or prop.warm, blend(prop.warm, 6500, 0.5), "#ff3b30")]
    made, starts = [], []
    for i in range(6):  # small ones close together along the horizon, and before them a few large ones
        small = i < 4
        n = prop.count // 5 if small else prop.count // 10
        away, size = prop.away * (1.5 if small else 1), prop.size * rng.uniform(0.35, 0.75, n) if small else prop.size * rng.uniform(0.9, 1.6, n)
        high = size * 1.05 + rng.beta(1.1, 3.4 if small else 2.0, n) * (0.42 if small else 0.62) * away
        spots = (right * (rng.uniform(-1, 1, n) * 0.95 * away)[:, None] - way * (rng.uniform(-0.1, 0.1, n) * away)[:, None] + [0, 0, 1] * high[:, None]) * rig.size
        shines = np.stack([colours[rng.integers(len(colours))] for _ in range(n)]) * (rng.uniform(0.35, 1.0, n) * (1 if small else 0.45))[:, None]
        frame = np.tile(np.stack([right, [0, 0, 1], -way], 1), (n, 1, 1))
        ob = _many(rig, "bokeh", np.pad(rim, ((0, 0), (0, 1))), [(0, 1 + j, 1 + (j + 1) % 28) for j in range(28)], spots, size * rig.size, shines, material, frame, at=way * prop.away * rig.size)
        corner = np.empty(len(ob.data.loops), np.int32)
        ob.data.loops.foreach_get("vertex_index", corner)
        ob.data.uv_layers.new(name="round").data.foreach_set("uv", rim[corner % len(rim)].astype(np.float32).ravel())
        made.append((ob, shown))
        starts.append((rng.uniform(0, 2 * math.pi), (-1) ** i * (0.5 if small else 1)))

    def moving(share, seconds):
        for start, wide in starts:
            yield Vector((way * prop.away + right * wide * 0.16 * math.sin(2 * math.pi * moves.times(seconds, 20) * share + start)) * rig.size)

    return Made(made, moving)


def beam(prop, rig):
    """The air in the light of a lamp, from where that hangs down to the floor. Only what is behind the model is seen of it, so that it dims nothing."""
    at, way = _spot(prop, rig)
    long = max(at.z / max(-way[2], 0.2), prop.away * rig.size) * 1.25  # on through the floor, which cuts it off where the light ends
    wide = prop.size / prop.away * long

    def draw(t):
        down = t("SeparateXYZ", t("TexCoord", out="Object"), out=2)
        # One looks through more of it in the middle than at its edges.
        thick = t.sums(t("LayerWeight", 0.5, out="Facing"), ("SUBTRACT", 1, None), ("POWER", 1.6), ("MULTIPLY", t("NewGeometry", out="Backfacing")))
        near = t.sums(down, ("DIVIDE", long), ("ADD", 0.22), ("DIVIDE", 0.45, None))  # and by its lamp there's more light in less air
        if not rig.room.floor:  # with no floor to end it, it fades
            near = t.sums(near, ("MULTIPLY", t.ramp(down, 0.55 * long, long, 1, 0)))
        return _colour(prop.warm), t.sums(thick, ("MULTIPLY", near), ("MULTIPLY", prop.power))

    material, shown = _shining(rig, "beam", draw, air=True)
    points = [(*(spot * r), z) for r, z in ((0.03 * wide, 0), (wide, long)) for spot in _circle(96)]
    return Made([(_shape(rig, "beam", points, [(i, (i + 1) % 96, 96 + (i + 1) % 96, 96 + i) for i in range(96)], material, at, way, 1.0, True), shown)])


def blind(prop, rig):
    """The slats of a window blind between a lamp and the model, out of the picture. Only their shade is seen, and it leaves the face alone."""
    at, way = _spot(prop, rig)
    step, wide, n = prop.size * rig.size, 6 * rig.size, prop.count // 2 * 2
    high = np.cross(-way, np.cross([0, 0, 1], -way))
    high /= np.linalg.norm(high)
    model = rig.model
    seen = model.face.at if model.face else model.middle + [0, 0, 0.3 * model.tall]
    rows = (np.arange(n) - (n - 1) / 2) * step + ((seen - model.middle) @ high + step / 2) % step - step / 2  # a gap between two slats is where the eyes are
    points = [(x, y, 0) for row in rows for x, y in ((-wide, row - 0.25 * step), (wide, row - 0.25 * step), (wide, row + 0.25 * step), (-wide, row + 0.25 * step))]
    material = rig.make("materials", "blind")
    t = Tree(material)
    t("OutputMaterial", {"Surface": t("BsdfDiffuse", (0.01, 0.01, 0.01))})
    ob = _shape(rig, "blind", points, [tuple(range(4 * i, 4 * i + 4)) for i in range(n)], material, at, way)
    ob.visible_shadow, ob.visible_camera, ob.visible_glossy, ob.visible_transmission = True, False, False, False
    return Made([(ob, None)])


def balls(prop, rig):
    """A grey ball and a mirrored one beside the model, which look the same in every studio. They stay where they are while the lamps go round."""
    spots, reach = choosing.balls(rig.model, rig.base)
    turns, rows = np.linspace(0, 2 * math.pi, 64, endpoint=False), np.linspace(-math.pi / 2, math.pi / 2, 33)
    points = [(math.cos(up) * math.cos(turn), math.cos(up) * math.sin(turn), math.sin(up)) for up in rows for turn in turns]
    faces = [(64 * i + j, 64 * i + (j + 1) % 64, 64 * i + 64 + (j + 1) % 64, 64 * i + 64 + j) for i in range(32) for j in range(64)]
    made = []
    for name, spot, look in (("grey ball", spots[0], ((0.18, 0.18, 0.18), 0.0, 1.0)), ("mirrored ball", spots[1], ((0.95, 0.95, 0.95), 1.0, 0.0))):
        mesh, material = rig.make("meshes", name), rig.make("materials", name)
        t = Tree(material)
        t("OutputMaterial", t("BsdfPrincipled", dict(zip(("Base Color", "Metallic", "Roughness"), look))))
        mesh.from_pydata(points, [], faces)
        mesh.shade_smooth()
        mesh.materials.append(material)
        ob = rig.add(rig.make("objects", name, mesh))
        ob.location, ob.scale = spot, (reach,) * 3
        rig.light_too(ob)
        made.append((ob, None))
    return Made(made)


def grid(prop, rig):
    """A wall with lines at even distances behind the model, as those who first photographed how animals walk had one. Every fifth is stronger."""
    model, size = rig.model, rig.model.size
    step = min((one * 10**k for k in range(-4, 5) for one in (1, 2, 5)), key=lambda one: abs(math.log(one / (size / 16))))
    way = framing.toward(rig.base + prop.side, 0)
    right = np.cross([0, 0, 1], -way)
    back = ((model.tips - model.middle) @ way).max() + prop.away * rig.size
    wide, high = step * math.ceil(1.1 * size / step), step * math.ceil((1.25 * model.tall) / step)
    bars = []
    for i in range(-round(wide / step), round(wide / step) + 1):
        bars.append((i * step, high / 2, 1.0 if i % 5 == 0 else 0.45, high / 2, True))
    for i in range(round(high / step) + 1):
        bars.append((0, i * step, 1.0 if i % 5 == 0 else 0.45, wide, False))
    material, shown = _shining(rig, "grid", lambda t: (_colour(prop.warm), prop.power))
    points = []
    for x, y, thick, long, upright in bars:
        a, b = (0.0011 * size * thick, long) if upright else (long, 0.0011 * size * thick)
        points += [right * (x + dx) + np.array([0, 0, 1]) * (y + dy) for dx, dy in ((-a, -b), (a, -b), (a, b), (-a, b))]
    at = model.middle * [1, 1, 0] + way * back + [0, 0, rig.floor] - np.array(rig.post.location)
    ob = _shape(rig, "grid", points, [tuple(range(4 * i, 4 * i + 4)) for i in range(len(bars))], material, at)
    return Made([(ob, shown)])


KINDS = {kind.__name__: kind for kind in (disc, ring, tubes, motes, embers, bokeh, beam, blind, balls, grid)}
