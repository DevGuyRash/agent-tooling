"""A claw machine in an arcade, full of plush toys, and among them the model that the claw is after."""
import math

import bpy
from mathutils import Matrix
import numpy as np

import ties
from .. import air, fall, grip, heap, rounds, toys, view
from ..pieces.craft.piece import curve
from ..nodes import light as shade
from ..shape import AROUND, Shape, ball, block, joined, lathe, plate, tube, turns

ABOUT = {
    "title": "The claw machine",
    "says": "A claw machine at night in an arcade full of neon, with a glass box of plush toys. The model lies among them, and the claw has it by the head.",
    "light": "a warm strip of light inside the glass, a soft one from where the player stands, and pink and blue neon from the room",
    "shows": ["bright colours side by side", "how a model looks as a toy among toys", "gloss, plush and glass under the same light"],
    "words": ["claw", "machine", "arcade", "crane", "game", "fair", "toy", "toys", "plush", "plushie", "prize", "neon", "bulbs", "retro", "80s", "colourful", "cute", "fun", "funny", "win", "glass", "box"],
    "sizes": (0.74, 0.74),
    "view": {"round": 0, "up": 2.5, "lens": 46, "fill": 0.305, "low": 0.0, "left": 0.046, "stop": 2.4, "arc": 40, "even": 0.85},
    "seconds": 16,
    "costs": {"memory": 2.2, "build": 30, "picture": 12},
    "carries": "the claw takes hold of it, lifts it out from among the toys and carries it to the chute, where it mostly slips away",
    "others": "they lie in the heap among the plush toys, as large as those, and the more there are the fewer toys",
    "hides": {
        "heron": "among the toys is the heron that fishes for stars, and it has caught one",
        "black-hole": "among the toys is a black hole sewn from plush, and it smiles",
        "old-one": "among the toys is the old one from the wood, antlers and all",
        "whale": "among the toys is the whale that leaps out of the sand",
        "lighthouse": "among the toys is the lighthouse from the last dune before the sky",
    },
    "also": {
        "that-wins": {"ending": True, "says": "The same machine on one of its rare good days: the model falls into the chute."},
        "that-loses": {"ending": True, "says": "The same machine as it is on most days: the model slips away just before the chute."},
    },
}

# The machine in metres, as if a model were 0.74 m large. Its floor is z = 0, and whoever plays stands toward y minus.
TOY = 0.74
X, Y, H = 1.00, 0.55, 1.80  # half of how wide and how deep the glass box is, and how high
CX, CY, RIM = -0.30, 0.10, 0.57  # the inner corner of the chute, and how high its rim is
BEST = np.array([-0.20, -0.20, 1.00])  # where the middle of the model hangs in the best moment
GIVES = 0.03  # how far plush that's on the floor can be pressed down
PINK, PURPLE, CREAM, YELLOW = "#ff2f7e", "#5a22b8", "#fff0d8", "#ffc21f"


def enamel(t, colour, rough=0.28, metal=0.0, coat=0.7, glow=0.0):
    painted = t.surface(colour, rough, metal, Coat_Weight=coat, Coat_Roughness=0.08)
    return t.both(painted, t.glow(colour, glow)) if glow else painted


def lit(t, colour, strength=5.0):
    """Something that shines, and lights the rest far less than it looks, since lamps do that with less noise."""
    seen = t.max(t.ray("Is Camera Ray"), t.ray("Is Glossy Ray"))
    return t.glow(colour, t.mix(seen, strength * 0.12, strength))


def clear(t, tint="#ffffff", least=0.012, most=0.55, rough=0.02):
    """A pane that shows what's behind it, and a little of what's before it."""
    slant = t.node("ShaderNodeLayerWeight", {"Blend": 0.12})["Fresnel"]
    return t.blend(slant * most + least, t.clear(tint), t.mirror((1, 1, 1), rough))


def plush(t):
    """Fluff is lit like the cloth it grows from, whichever side of a hair one sees."""
    side = t.node("ShaderNodeNewGeometry")
    return t.surface(t.note("dye", three=True), 0.92, normal=side["Normal"] * (1 - side["Backfacing"] * 2), Sheen_Weight=0.25)


def bead(t):
    return t.surface(t.note("dye", three=True), 0.12, Coat_Weight=1.0)


def thread(t):
    return t.surface(t.note("dye", three=True), 0.7)


def satin(t):
    return t.surface(t.note("dye", three=True), 0.42, Sheen_Weight=0.2)


def sunburst(t):
    at = t.own
    rays = t.sin(t.angle(at.z - 0.55, at.x) * 18) > 0
    return t.surface(t.mix(rays, "#1b8fc4", "#2aa9d6"), 0.35)


def shining(t, colour, strength, festive=None):
    """Something that joins in when somebody has won: it shines brighter the more its object's colour is red, and in that other colour if there's one."""
    glad = t.node("ShaderNodeObjectInfo")["Color"].x
    return lit(t, t.mix(glad, colour, festive) if festive else colour, strength * (1 + 1.8 * glad))


def bulb(t):
    """Every third one shines, and the light runs on. When somebody has won all of them flash, as the red of the object's colour says, and it runs faster, as its green does. Its blue dims them."""
    mood = t.node("ShaderNodeObjectInfo")["Color"]
    turn = t.fract(t.note("which") / 3 - t.loop * t.place.times(0.62) - mood.y)
    on = t.max(turn < 0.34, mood.x)
    return t.both(t.surface("#ffd98a", 0.3), lit(t, "#ffc46a", t.mix(on, 0.5, 9.0 + 9.0 * mood.x) * (1 - 0.85 * mood.z)))


def paper(t):
    """Bright paper that a little light comes through."""
    dye = t.note("dye", three=True)
    return t.both(t.surface(dye, 0.55), t.glow(dye, 0.45))


def box(x0, x1, y0, y1, z0, z1, edge=0.012):
    return block((x1 - x0, y1 - y0, z1 - z0), edge).moved(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))


def starred(size, deep=0.02, inner=0.52, lean=0.0):
    """A star that stands upright and looks toward y minus."""
    a = np.arange(10) / 10 * AROUND + AROUND / 4 + lean
    far = np.where(np.arange(10) % 2 == 0, size, size * inner)
    flat = plate(np.stack([far * np.cos(a), far * np.sin(a)], 1), deep, 0.12 * size)
    return Shape(flat.points[:, [0, 2, 1]] * [1, -1, 1], [(rows[:, ::-1], made_of) for rows, made_of in flat.faces])


def triangles(mesh, way):
    """The corners of a mesh, put where `way` says, and its triangles. Points and edges that belong to none are left out, since nobody sees them."""
    mesh.calc_loop_triangles()
    at, corners = np.empty(len(mesh.vertices) * 3, np.float32), np.empty(len(mesh.loop_triangles) * 3, np.int32)
    mesh.vertices.foreach_get("co", at)
    mesh.loop_triangles.foreach_get("vertices", corners)
    used, corners = np.unique(corners, return_inverse=True)
    way = np.array(way)
    return at.reshape(-1, 3)[used] @ way[:3, :3].T + way[:3, 3], corners.reshape(-1, 3)


def together(parts):
    """Several meshes as one: their corners and their triangles. None where there's no triangle in any of them."""
    parts = [(points, faces) for points, faces in parts if len(faces)]
    if not parts:
        return None
    firsts = np.cumsum([0] + [len(points) for points, _ in parts])
    return np.concatenate([points for points, _ in parts]), np.concatenate([faces + first for (_, faces), first in zip(parts, firsts)])


def spots_of(other):
    """Spots all over another model, in metres from the middle of its floor, or None where there's nothing of it to see."""
    seen = together(triangles(ob.data, ob.matrix_parent_inverse @ ob.matrix_basis) for ob in other.whole.children if ob.type == "MESH")
    return None if seen is None else np.concatenate([heap.ends(seen[0]), grip.cloud(*seen, 6000, np.random.default_rng(3))])


def drawn(place):
    """The parts of the model that are in the picture. What somebody has put aside, in a collection that's left out or hidden from pictures, is none of ours to show."""
    there, some = set(), [bpy.context.view_layer.layer_collection]
    while some:
        one = some.pop()
        if not one.exclude and not one.collection.hide_render:
            there.update(one.collection.objects)
            some += one.children
    return [ob for ob in place.model.children_recursive if ob in there and not ob.hide_render]


def surface(place):
    """What one sees of the model as it hangs on place.model, in the place's metres: its corners, and its triangles."""
    mine, parts = set(drawn(place)), []
    for item in bpy.context.evaluated_depsgraph_get().object_instances:
        ob = item.object
        if ob.original not in mine and not (item.is_instance and item.parent and item.parent.original in mine) or not item.show_self or ob.type not in {"MESH", "CURVE", "SURFACE", "FONT", "META"}:
            continue
        try:
            mesh = ob.to_mesh()
            if mesh:
                parts.append(triangles(mesh, item.matrix_world))
        finally:
            ob.to_mesh_clear()
    seen = together(parts)
    if seen is None and mine:
        raise ValueError("the claw has nothing to take hold of: this model has no surface, only points or edges")
    if seen is None:  # nobody said what stands there, so it's a block of that size
        solid = box(*(value for pair in zip(*place.box) for value in pair), 0)
        seen = solid.points, np.concatenate([rows[:, [0, i, i + 1]] for rows, _ in solid.faces for i in (1, 2)])
    return place.inside(seen[0]), seen[1]


class Machine:
    """The machine as it stands in the place, with the group that all of it hangs on."""

    def __init__(self, place):
        self.place = place
        self.unit = view.even(place.about["view"], *place.box) / place.unit / TOY  # how many of the place's metres one of the machine's is
        self.at = place.middle - BEST * self.unit
        self.group = place.group("machine", at=self.at, size=self.unit)
        self.glad, self.dancers = [], []  # what flashes when somebody has won, and what jumps

    def inside(self, spots):
        """Spots of the machine, as the place counts."""
        return self.at + np.asarray(spots, float) * self.unit

    def thing(self, shape, *made_of, name="part", sharp=35, **more):
        return self.place.thing(shape, *made_of, name=name, sharp=sharp, group=more.pop("group", self.group), **more)

    def shines(self, shape, name, colour, strength, festive=None, **more):
        """Something that shines, and joins in when somebody has won."""
        ob = self.thing(shape, self.place.material(shining, colour=colour, strength=strength, festive=festive), name=name, **more)
        ob.color = (0, 0, 0, 1)
        self.glad.append(ob)
        return ob

    def painted(self, shape, name, colour, **how):
        return self.thing(shape, self.place.material(enamel, colour=colour, **how), name=name)

    def lamp(self, name, at, to, power, wide, colour, tall=None, **more):
        ob = air.lamp(self.place, "AREA", power * self.unit**2, colour, name, self.inside(at), self.inside(to), size=wide * self.unit, **(dict(shape="RECTANGLE", size_y=tall * self.unit) if tall else {}))
        ob.visible_camera, ob.visible_glossy = False, more.get("mirrored", False)
        return ob


def cabinet(m):
    """Everything of the machine that doesn't move: the box, the sign over it and the deck before it."""
    glowing = lambda colour, strength: m.place.material(lit, colour=colour, strength=strength)
    out = X + 0.09
    m.painted(box(-out, out, -Y - 0.09, Y + 0.09, -1.0, -0.03, 0.03), "base", PINK)
    m.painted(box(-out - 0.01, out + 0.01, -Y - 0.10, Y + 0.10, -0.045, 0.012, 0.016), "sill", CREAM, rough=0.35, coat=0.4)
    m.painted(box(-X, X, -Y, Y, -0.03, 0.0, 0), "floor", PURPLE)
    m.painted(joined(*(box(x * (X + 0.045) - 0.042, x * (X + 0.045) + 0.042, y * (Y + 0.045) - 0.042, y * (Y + 0.045) + 0.042, 0, H, 0.016) for x in (-1, 1) for y in (-1, 1))), "posts", PINK)
    m.thing(joined(*(box(x * (X - 0.004) - 0.007, x * (X - 0.004) + 0.007, -Y + 0.006, -Y + 0.020, 0.03, H - 0.02, 0.003) for x in (-1, 1))), glowing("#ffe9d2", 5.0), name="light in the posts")
    m.thing(box(-X - 0.05, X + 0.05, Y, Y + 0.03, 0, H, 0), sunburst, name="back wall")
    for tone, some in (YELLOW, [(-0.70, 1.28, 0.078), (0.08, 1.22, 0.060), (0.80, 1.16, 0.082), (-0.86, 0.84, 0.055)]), (CREAM, [(-0.36, 1.46, 0.046), (0.48, 1.45, 0.050), (-0.18, 0.96, 0.042), (0.42, 1.0, 0.046), (0.88, 0.76, 0.042), (-0.60, 1.02, 0.036)]):
        m.painted(joined(*(starred(r, 0.012, lean=x * 1.7).moved((x, Y + 0.001, z)) for x, z, r in some)), "stars on the wall", tone, rough=0.4, coat=0.2)
    panes = [box(-X, X, -Y - 0.050, -Y - 0.044, 0, H, 0)] + [box(min(x * (X + 0.044), x * (X + 0.050)), max(x * (X + 0.044), x * (X + 0.050)), -Y, Y, 0, H, 0) for x in (-1, 1)]
    m.thing(joined(*panes), clear, name="glass", airy=True)
    m.painted(joined(*(box(-X, X, y * (Y - 0.05) - 0.018, y * (Y - 0.05) + 0.018, H - 0.075, H - 0.035, 0.005) for y in (-1, 1))), "rails", "#8a90a4", rough=0.3, metal=1.0, coat=0)
    # The sign, and the bulbs that run round it.
    m.painted(box(-out, out, -Y - 0.09, Y + 0.09, H, H + 0.05, 0.016), "roof", CREAM, rough=0.35, coat=0.4)
    m.painted(box(-X - 0.12, X + 0.12, -Y - 0.15, Y + 0.09, H + 0.045, H + 0.355, 0.03), "sign", PINK)
    m.painted(box(-X + 0.02, X - 0.02, -Y - 0.165, -Y - 0.14, H + 0.085, H + 0.315, 0.01), "face of the sign", "#3a17a0", rough=0.4, coat=0.3, glow=0.35)
    low, high, side, many, up = H + 0.075, H + 0.325, X + 0.065, 30, 4
    line = [(-side + 2 * side * i / many, low) for i in range(many)] + [(side, low + (high - low) * i / up) for i in range(up)] + [(side - 2 * side * i / many, high) for i in range(many)] + [(-side, high - (high - low) * i / up) for i in range(up)]
    m.bulbs = m.thing(ball(0.0145, 12, 8).copies([(x, -Y - 0.158, z) for x, z in line], which=np.arange(len(line))), bulb, name="bulbs")
    m.bulbs.color = (0, 0, 0, 1)
    # The deck, with its stick, its button and where the money goes.
    side = np.array([(-Y - 0.08, -0.05), (-Y - 0.40, -0.15), (-Y - 0.42, -0.20), (-Y - 0.40, -0.34), (-Y - 0.08, -0.44)])
    deck = plate(side[::-1], 2 * out, 0.018)
    m.painted(Shape(deck.points[:, [2, 0, 1]] - [out, 0, 0], deck.faces), "deck", PURPLE, rough=0.3)
    m.deck = m.place.group("on the deck", group=m.group, at=(0, -Y - 0.24, -0.100), turn=(math.atan2(0.10, 0.32), 0, 0))
    steel = m.place.material(enamel, colour="#e8edf5", rough=0.14, metal=1.0, coat=0.0)
    dull = m.place.material(enamel, colour="#aeb4c4", rough=0.38, metal=1.0, coat=0.0)
    on_deck = lambda shape, name, made_of, group=m.deck: m.thing(shape, made_of, name=name, group=group)
    rubber, red = m.place.material(enamel, colour="#17141f", rough=0.55, coat=0.0), m.place.material(enamel, colour="#ff1f35", rough=0.15, coat=1.0)
    on_deck(lathe([(0.001, 0), (0.085, 0), (0.085, 0.008), (0.078, 0.013), (0.001, 0.013)], 40).moved((-0.36, 0, 0)), "plate under the stick", dull)
    m.stick = m.place.group("stick", group=m.deck, at=(-0.36, 0, 0.01))
    on_deck(lathe([(0.042, 0), (0.036, 0.012), (0.030, 0.014), (0.026, 0.026), (0.012, 0.032), (0, 0.033)], 32), "boot of the stick", rubber, m.stick)
    on_deck(joined(lathe([(0.0105, 0), (0.0105, 0.12)], 20)), "shaft of the stick", steel, m.stick)
    on_deck(ball(0.040, 28, 16).moved((0, 0, 0.140)), "ball on the stick", red, m.stick)
    on_deck(lathe([(0.078, 0), (0.078, 0.012), (0.070, 0.018), (0.058, 0.018), (0.058, 0.004)], 40).moved((0.36, 0, 0)), "ring round the button", dull)
    m.button = m.place.group("button", group=m.deck, at=(0.36, 0, 0))
    on_deck(lathe([(0.055, 0), (0.055, 0.026), (0.050, 0.034), (0.036, 0.039), (0, 0.041)], 40), "button", m.place.material(enamel, colour="#ffd52e", rough=0.3, glow=1.2), m.button)
    on_deck(box(-0.075, 0.075, -0.045, 0.045, 0.006, 0.020, 0.006), "plate for coins", m.place.material(enamel, colour=CREAM, rough=0.35, coat=0.4))
    on_deck(box(-0.034, 0.034, -0.005, 0.005, 0.018, 0.0215, 0), "slot for coins", rubber)
    flat = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]])
    on_deck(joined(*(starred(0.030, 0.003).moved((x, 0, 0.004), flat) for x in (-0.80, -0.71, 0.71, 0.80))), "stars on the deck", m.place.material(enamel, colour=YELLOW, rough=0.3))


def prize(m, one, held, own, middle):
    """What there is to be won: the model itself once more, small and flat like a coin, on a lit disc on the sign between stars. own, middle: how it's moved from where it was built to where
    it hangs, as in build()."""
    place, front, high = m.place, -Y - 0.166, H + 0.200
    size = min(0.40 / float(np.ptp(one.some[:, 0])), 0.250 / float(np.ptp(one.some[:, 2])))  # how much smaller it's shown
    wide = max(float(np.ptp(one.some[:, 0])) * size / 2 + 0.030, 0.140)
    facing = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])  # what's turned round z looks toward us
    round_ = lambda outline: Shape((made := lathe(outline, 64)).points @ facing.T * [wide / 0.140, 1, 1], made.faces)
    m.shines(round_([(0.136, 0), (0.136, 0.004), (0, 0.004)]).moved((0, front, high)), "disc on the sign", "#ffd7a0", 0.85)
    m.thing(round_([(0.132, 0), (0.134, 0.012), (0.142, 0.017), (0.150, 0.012), (0.152, 0)]).moved((0, front, high)), place.material(enamel, colour=YELLOW, rough=0.25, metal=0.6), name="ring round the disc")
    # All that hangs on place.model is shown a second time. The model moves about, so this moves the other way.
    again = place.keep(bpy.data.collections.new("prize"))
    for ob in drawn(place):
        again.objects.link(ob)
    flat = place.group("medal", group=m.group, at=(0, front - 0.010 - 0.30 * size * float(np.ptp(one.some[:, 1])) / 2, high))
    flat.scale = 1, 0.30, 1
    shown = place.group("prize", group=flat)
    shown.instance_type, shown.instance_collection = "COLLECTION", again
    bpy.context.view_layer.update()
    root = np.array(place.root.matrix_world)
    unit = float(np.linalg.norm(root[:3, 0]))
    turn, back = root[:3, :3] / unit, np.swapaxes(one.turn, 1, 2)
    where = m.inside(one.at) - (one.turn @ own + one.turn @ held.turn @ middle) * one.size[:, None]
    small = size / m.unit / one.size
    moves(place, shown, -np.einsum("nij,nj->ni", back, turn.T @ root[:3, 3] / unit + where) * small[:, None] - size / m.unit * (held.turn @ middle + own), back @ turn.T)
    for axis in range(3):
        curve(place, shown, "scale", axis, small / unit)
    m.lamp("light on the prize", (0, front - 0.42, high + 0.24), (0, front, high), 0.55, 0.16, "#fff1dc")
    for i, r in enumerate((0.066, 0.048, 0.034)):
        m.shines(joined(*(starred(r).moved((x * (wide + 0.105 + 0.16 * i), front + 0.012, high)) for x in (-1, 1))), "stars on the sign", "#ffd93a", 1.7)


def worn(t, colour):
    """Lacquer that a thousand prizes have fallen past: scuffed and duller low down, and paler along its edges."""
    at = t.own
    scuffs = t.step(t.noise(at * (1, 1, 0.22), 0.045, detail=6, rough=0.7), 0.56, 0.72) * t.step(at.z, RIM, 0.05, 0.25, 1.0)
    return t.surface(t.mix(scuffs * 0.55, colour, "#a58ad8"), t.mix(scuffs, 0.30, 0.62), Coat_Weight=0.5 * (1 - scuffs), Coat_Roughness=0.1)


def chute(m):
    """Where the prize has to fall in: a wall of clear plastic toward the toys, one with arrows behind it, a rim that shines and a hole with a light in it."""
    m.thing(box(CX - 0.004, CX + 0.004, -Y, CY, 0, RIM, 0), m.place.material(clear, tint="#bfe9ff", least=0.10), name="clear wall of the chute", airy=True)
    panel = [box(-X, CX, CY - 0.004, CY + 0.060, 0, RIM - 0.002, 0), box(-X, -X + 0.05, CY - 0.024, CY, 0, RIM, 0.008), box(CX - 0.05, CX - 0.006, CY - 0.024, CY, 0, RIM, 0.008), box(-X + 0.05, CX - 0.05, CY - 0.024, CY, RIM - 0.06, RIM, 0.008), box(-X + 0.05, CX - 0.05, CY - 0.024, CY, 0, 0.05, 0.008)]
    m.thing(joined(*panel), m.place.material(worn, colour=PURPLE), name="back of the chute")
    rim = m.place.material(enamel, colour="#ffd21f", rough=0.35, coat=0.5, glow=0.7)
    corners = [(CX, -Y + 0.012), (CX, CY), (-X + 0.014, CY), (-X + 0.014, -Y + 0.012)]
    bars = [tube([(*a, RIM), (*b, RIM)], 0.0155, 12) for a, b in zip(corners, corners[1:] + corners[:1])] + [ball(0.0155, 12, 8).moved((*a, RIM)) for a in corners]
    m.thing(joined(*bars, *(box(CX - 0.011, CX + 0.011, y - 0.011, y + 0.011, 0, RIM, 0.004) for y in (CY, -Y + 0.012)), box(CX - 0.012, CX + 0.012, -Y, CY, 0, 0.02, 0.004)), rim, name="rim of the chute")
    # The hole, with sides that go down into the dark and a strip of light round it.
    a, b, c, d, dark = -X + 0.05, CX - 0.04, -Y + 0.03, CY - 0.05, m.place.material(enamel, colour="#0d0a18", rough=0.7, coat=0.0)
    m.thing(joined(box(-X, CX, -Y, c, 0.0, 0.016, 0.003), box(-X, CX, d, CY, 0.0, 0.016, 0.003), box(-X, a, c, d, 0.0, 0.016, 0.003), box(b, CX, c, d, 0.0, 0.016, 0.003)), m.place.material(worn, colour="#3d1790"), name="edge of the hole")
    m.thing(box(a, b, c, d, 0.0125, 0.0135, 0), dark, name="hole of the chute")
    m.shines(joined(*(tube([(*p, 0.017), (*q, 0.017)], 0.004, 6) for p, q in zip([(a, c), (b, c), (b, d), (a, d)], [(b, c), (b, d), (a, d), (a, c)]))), "light round the hole", "#58ff9a", 1.8, "#ffb01f")
    arrow = np.array([(-0.032, 0.090), (-0.032, 0.0), (-0.070, 0.0), (0, -0.085), (0.070, 0.0), (0.032, 0.0), (0.032, 0.090)]) * 0.92
    flat = plate(arrow, 0.012, 0.002)
    up = Shape(flat.points[:, [0, 2, 1]] * [1, -1, 1], [(rows[:, ::-1], made_of) for rows, made_of in flat.faces])
    for z in (0.395, 0.195):
        m.shines(up.moved(((CX - X) / 2, CY - 0.006, z)), "arrow", "#58ff9a", 2.0, "#ffb01f")


def claw(m, held, size):
    """The claw, in the hub's own directions: what it hangs from, its hub, and its three prongs on their hinges."""
    place = m.place
    hub = place.group("claw", size=size)
    pink, gold, steel = place.material(enamel, colour=PINK), place.material(enamel, colour=YELLOW, rough=0.3, metal=0.3), place.material(enamel, colour="#e8edf5", rough=0.14, metal=1.0, coat=0.0)
    on = lambda outline, name, made_of: place.thing(lathe(outline, 48), made_of, name=name, sharp=35, group=hub)
    on([(0, 0.0), (0.15, 0.0), (0.185, 0.02), (0.20, 0.05), (0.195, 0.11), (0.165, 0.17), (0.105, 0.21), (0.075, 0.225), (0, 0.225)], "hub of the claw", pink)
    on([(0.196, 0.055), (0.212, 0.060), (0.212, 0.098), (0.194, 0.105)], "band round the hub", gold)
    on([(0.062, 0.215), (0.062, 0.29), (0.048, 0.315), (0, 0.315)], "cap of the hub", steel)
    on([(0, -0.055), (0.060, -0.055), (0.078, -0.045), (0.078, -0.022), (0.045, -0.010), (0.045, 0.0)], "pad under the hub", steel)
    prong, hinge = grip.prong(14), np.array([grip.BENT[0, 0], 0, 0])
    tip = prong.notes["along"] > 0.86
    faces = [(rows[~tip[rows].all(1)], 0) for rows, _ in prong.faces] + [(rows[tip[rows].all(1)], 1) for rows, _ in prong.faces]
    prong = Shape(prong.points * [1, 1, 1] - hinge, faces)
    fat = Shape((ball(1.0, 20, 12).points * [0.036, 0.050, 0.055]) + grip.BENT[-1][0] * np.array([1.0, 0, 0]) + [0.012, 0, grip.BENT[-1][1] + 0.035] - hinge, ball(1.0, 20, 12).faces).made_of(1)
    pivot = lathe([(0.030, -0.052), (0.030, 0.052)], 20).moved(turn=np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]))
    prongs = []
    for i, angle in enumerate(held.angles):
        yaw = held.yaw + i / 3 * AROUND
        ob = place.thing(joined(prong, fat, pivot.made_of(0)), steel, place.material(enamel, colour="#ff3d8b", rough=0.35, coat=0.5), name=f"prong {i + 1}", sharp=40, group=hub, at=(hinge[0] * math.cos(yaw), hinge[0] * math.sin(yaw), 0.0), turn=(0, -angle, yaw))
        prongs.append(ob)
    return hub, prongs


def gantry(m, hub):
    """What the claw hangs on: a bridge that rolls to and fro, a trolley on it, a cable, and a curly cord round that which stretches."""
    place, steel = m.place, m.place.material(enamel, colour="#59607a", rough=0.32, metal=1.0, coat=0.0)
    bridge, trolley = (place.group(name, group=m.group, at=(0, 0, H - 0.055)) for name in ("bridge", "trolley"))
    m.thing(joined(*(box(-X + 0.01, X - 0.01, y * 0.045 - 0.012, y * 0.045 + 0.012, -0.012, 0.014, 0.004) for y in (-1, 1))), steel, name="bars of the bridge", group=bridge)
    m.thing(box(-0.10, 0.10, -0.085, 0.085, -0.045, 0.040, 0.014), place.material(enamel, colour=PINK), name="trolley", group=trolley)
    m.thing(box(-0.103, 0.103, -0.088, 0.088, -0.012, 0.006, 0.004), place.material(enamel, colour=CREAM, rough=0.35, coat=0.4), name="band round the trolley", group=trolley)
    m.thing(lathe([(0, -0.062), (0.034, -0.062), (0.040, -0.045), (0.040, -0.030)], 28), steel, name="winch", group=trolley)
    along = np.linspace(0, 1, 13 * 18 + 1)
    turn = along * 13 * AROUND
    cord = tube(np.stack([0.021 * np.cos(turn), 0.021 * np.sin(turn), 0 * turn], 1) + np.array([0, 0, -1]) * along[:, None], 0.0048, 8)
    cable = tube([(0, 0, 0), (0, 0, -0.5), (0, 0, -1)], 0.0065, 12)

    def hangs(t, given):
        end = t.node("GeometryNodeObjectInfo", {"Object": hub}, transform_space="RELATIVE")["Location"]
        return t.node("GeometryNodeSetPosition", {"Geometry": given, "Position": end * t.note("down") + t.note("round", three=True)})[0]

    for shape, name, made_of in (cable, "cable", steel), (cord, "cord", place.material(enamel, colour=PINK)):
        down = np.repeat(np.linspace(0, 1, len(shape.points) // (12 if name == "cable" else 8)), 12 if name == "cable" else 8)
        ob = m.thing(shape.noted(down=down, round=shape.points + down[:, None] * [0, 0, 1]), made_of, name=name, group=trolley)
        ob.location = (0, 0, -0.055)
        place.shaped(ob, name, hangs)
    return bridge, trolley


def sewn(place, names, dice):
    """The toys, each made once: its mesh, the balls that fill it, and spots all over it."""
    made = {}
    for name in names:
        toy = toys.sewn(name, dice, max(0.25, place.detail))
        ob = place.thing(toy.shape, plush, bead, thread, satin, name=f"toy {name}")
        ob.data.normals_split_custom_set_from_vertices(toy.shape.notes["nap"])
        made[name] = ob.data, toy.middles, toy.sizes, toy.shape.points
        bpy.data.objects.remove(ob)  # only its mesh is needed
    return made


def slope(x, y):
    """How high the toys may lie: a bank of them along the back, and before it a hollow that goes down to the right, away from the chute, so that whoever falls has somewhere to fall to."""
    front = 0.31 + 0.13 * np.exp(-(((x + 0.30) / 0.22) ** 2)) + 0.30 * np.maximum(x - 0.70, 0)
    return np.where(x < CX, RIM + 0.23 + 0.35 * (y - CY), front + 1.05 * np.maximum(y + 0.02, 0))


def filled(m, dice):
    """The heap: toys in rows that rise toward the back, which then sink and push each other aside. Gives back the toys, where each lies and how it's turned, the balls that fill them with how far
    down each can be pressed, and which are soft."""
    place, rows = m.place, []
    for y, z, first, last, many in ((-0.44, 0.16, -0.10, 0.86, 4), (-0.22, 0.18, -0.06, 0.84, 5), (0.00, 0.18, -0.08, 0.86, 5), (0.24, 0.20, -0.84, 0.84, 7), (0.42, 0.22, -0.84, 0.84, 7), (0.10, 0.48, -0.06, 0.84, 5),
                                    (0.26, 0.50, -0.82, 0.82, 7), (0.42, 0.52, -0.80, 0.80, 7), (0.30, 0.82, -0.80, 0.80, 7), (0.42, 0.84, -0.80, 0.80, 7), (0.44, 1.12, -0.80, 0.80, 7)):
        rows += [(x + dice.uniform(-0.05, 0.05), y + dice.uniform(-0.03, 0.03), z) for x in np.linspace(first, last, many)]
    at = np.array(rows)
    kinds, friends = list(toys.ANIMALS), list(toys.FRIENDS)
    names, used = [None] * len(at), dict.fromkeys(kinds, 0)
    for i in np.argsort(at[:, 1] - 0.4 * at[:, 2], kind="stable"):  # from the front to the back, each another animal than those beside it
        near = [(toys.ANIMALS[names[j]][0], math.exp(-float(((at[i] - at[j]) ** 2).sum()) / 0.10)) for j in range(len(at)) if names[j]]
        cost = [0.35 * used[kind] + sum(close for make, close in near if make is toys.ANIMALS[kind][0]) + 0.10 * dice.random() for kind in kinds]
        names[i] = kinds[ties.highest(-np.array(cost))]
        used[names[i]] += 1
    # Some come out of the other places, where one sees them, and what other models there are lies between them: each once near the front, and then again farther back.
    seen = [i for i in np.argsort(at[:, 1] - 0.4 * at[:, 2], kind="stable") if at[i, 0] > CX or at[i, 2] > RIM]
    friends = [name for name in friends if name.replace(" ", "-") not in ABOUT["hides"] or place.hides(name.replace(" ", "-"))]
    for i, name in zip(seen[2::3], dice.permutation(friends)):
        names[i] = str(name)
    seen = [i for i in seen if names[i] not in friends]
    seen = seen[0:26:2] + seen[15:26:2] + seen[1:15:2]
    others = {id(one): (one, spots) for one in place.others if (spots := spots_of(one)) is not None}
    guests = {i: list(others)[k % len(others)] for k, i in enumerate(seen[: min(3 * len(others), 6 + len(others))])} if others else {}
    made = sewn(place, list(dict.fromkeys(name for i, name in enumerate(names) if i not in guests)), dice)
    for other, spots in (others[key] for key in dict.fromkeys(guests.values())):
        size = 0.40 / view.even(ABOUT["view"], spots.min(0), spots.max(0))
        middle = (spots.min(0) + spots.max(0)) / 2
        made[id(other)] = other, *heap.stuffed((spots - middle) * size), (spots - middle) * size, size, middle
    names, ends = [guests.get(i, name) for i, name in enumerate(names)], {name: heap.ends(one[3]) for name, one in made.items()}
    turn = turns(dice.uniform(-0.45, 0.45, len(at)) - 0.22 * at[:, 0], dice.uniform(-0.28, 0.18, len(at)), dice.uniform(-0.32, 0.32, len(at)))
    lie = heap.Heap((-X, -Y, 0), (X, Y, 3), [made[name][1] for name in names], [made[name][2] for name in names], at, turn, [(-X - 1, CX + 0.012, -Y - 1, CY + 0.065)], slope, [ends[name] for name in names]).sink(260, 0.010, keeps=0.50)
    kept = np.flatnonzero((lie.at[:, 0] >= CX + 0.04) | (lie.at[:, 1] >= CY + 0.04))  # the others were pushed into the chute
    for i in kept:  # those beside it press a paw through its walls here and there
        spots = made[names[i]][3] @ lie.turn[i].T + lie.at[i]
        low = spots[:, 2] < RIM + 0.02
        for axis, wall, near in (0, CX + 0.006, low & (spots[:, 1] < CY)), (1, CY + 0.062, low & (spots[:, 0] < CX)):
            if lie.at[i, axis] > wall and near.any():
                lie.at[i, axis] += min(max(wall - float(spots[near, axis].min()), 0), 0.08)
    if missing := [one.name for one in place.others if id(one) not in {names[i] for i in kept}]:
        place.note = f"{len(place.others) - len(missing)} of the {len(place.others)} other models lie in the heap. There's no room for {', '.join(missing)}, or nothing of them to see."
    obs = []
    for i in kept:
        what, *_ = made[names[i]]
        if i in guests:
            size, middle = made[names[i]][4:]
            ob = place.group("one of the others", group=m.group, at=lie.at[i])
            place.copy_of(what, group=ob, at=-middle * size, size=size)
        else:
            ob = place.stand(bpy.data.objects.new(names[i], what), group=m.group, at=lie.at[i])
        ob.rotation_mode = "QUATERNION"
        ob.rotation_quaternion = Matrix(lie.turn[i].tolist()).to_quaternion()
        obs.append(ob)
        if i not in guests and names[i].replace(" ", "-") in ABOUT["hides"]:
            place.hid(names[i].replace(" ", "-"), ob)
    soft = np.array([i not in guests for i in kept])
    lowest = np.array([(ends[names[i]] @ lie.turn[i][2]).min() + lie.at[i, 2] for i in kept])
    return obs, (lie.at[kept], lie.turn[kept]), (lie.balls()[kept], lie.sizes[kept], np.maximum(lowest, 0) + GIVES * soft), soft


def room(m):
    """The arcade round it: dark walls, neon, and other machines with games of their own on their screens."""
    place, low = m.place, -1.0
    wall = place.material(enamel, colour="#1a1040", rough=0.8, coat=0.0)
    # Nothing overhead and nothing behind us, since a camera with a long lens stands far back.
    m.thing(joined(box(-6, 6, 3.4, 3.5, low, 3.4, 0), box(-4.8, -4.7, 0.6, 3.5, low, 3.4, 0), box(4.7, 4.8, 0.6, 3.5, low, 3.4, 0)), wall, name="walls")
    m.painted(box(-9, 9, -34, 3.5, low - 0.05, low, 0), "carpet", "#241046", rough=0.75, coat=0.0)
    a = np.linspace(-4.6, 4.6, 90)
    m.shines(tube(np.stack([a, 0 * a + 3.34, 1.62 + 0.18 * np.sin(a * 2.1)], 1), 0.028, 12), "pink neon", "#ff3fa0", 9.0)
    m.shines(tube([(-4.6, 3.34, 2.22), (4.6, 3.34, 2.22)], 0.022, 10), "blue neon", "#2fe6ff", 7.0)
    for x, z, colour in (-2.75, 2.42, "#ff8a2a"), (2.75, 2.42, "#2fe6ff"):
        b = np.arange(11) / 10 * AROUND + AROUND / 4
        far = np.where(np.arange(11) % 2 == 0, 0.24, 0.12)
        m.shines(joined(*(tube([(x + p[0], 3.33, z + p[1]), (x + q[0], 3.33, z + q[1])], 0.018, 8) for p, q in zip(np.stack([far * np.cos(b), far * np.sin(b)], 1)[:-1], np.stack([far * np.cos(b), far * np.sin(b)], 1)[1:]))), "neon star", colour, 8.0)
    m.thing(joined(tube([(-2.6, -7.4, 0.4), (-2.0, -7.4, 2.9)], 0.05, 8), tube([(2.9, -7.4, 0.4), (2.3, -7.4, 2.9)], 0.05, 8)), place.material(lit, colour="#7fd8ff", strength=6.0), name="neon behind us", airy=True).visible_camera = False  # only the glass sees it
    for i, one in enumerate(((-1.86, 1.35, 0.30, "#e0355f", "#ffd23f"), (1.86, 1.35, -0.30, "#1f9bd6", "#ff5fa8"), (-2.85, 1.80, 0.45, "#2aa86a", "#5fe8ff"), (2.85, 1.80, -0.45, "#ef8a1f", "#a57bff"), (-0.62, 2.75, 0.0, "#7a3fe0", "#ff8a4a"), (0.62, 2.75, 0.0, "#d63f9a", "#7dff9a"))):
        upright(m, i, *one)


def upright(m, i, x, y, turn, colour, trim):
    """Another machine: its two sides, the sign over its screen, the screen with a game on it, a stick and some buttons."""
    place, wide = m.place, 0.36
    group = place.group(f"machine {i + 2}", group=m.group, at=(x, y, -1.0), turn=(0, 0, turn), size=1.12)
    add = lambda shape, name, made_of: m.thing(shape, made_of, name=name, group=group)
    side = plate(np.array([(-0.42, 0), (0.40, 0), (0.40, 1.88), (-0.40, 1.88), (-0.46, 1.62), (-0.20, 1.52), (-0.12, 1.08), (-0.44, 0.96), (-0.46, 0.84), (-0.36, 0.78)]), 0.04, 0.006)
    side = Shape(side.points[:, [2, 0, 1]], side.faces)
    paint, dark = place.material(enamel, colour=colour, rough=0.4, coat=0.4), place.material(enamel, colour="#17141f", rough=0.55, coat=0.0)
    add(joined(side.moved((-wide - 0.02, 0, 0)), side.moved((wide - 0.02, 0, 0)), Shape([(-wide, -0.42, 0.95), (wide, -0.42, 0.95), (wide, -0.10, 1.05), (-wide, -0.10, 1.05)], np.array([[0, 1, 2, 3]]))), "sides", paint)
    add(joined(box(-wide, wide, -0.34, 0.38, 0, 0.80, 0), box(-wide, wide, -0.02, 0.38, 0.8, 1.86, 0), box(-wide, wide, -0.38, 0.0, 1.60, 1.86, 0)), "inside", dark)
    m.shines(box(-wide + 0.02, wide - 0.02, -0.42, -0.36, 1.62, 1.84, 0.006), "sign", trim, 0.95, group=group)
    add(ball(0.035, 16, 10).moved((-0.18, -0.30, 1.07)), "stick", place.material(enamel, colour="#ff1f35", rough=0.15, coat=1.0))
    for j, tone in enumerate(("#ffd21f", "#58ff9a", "#ff3fa0")):
        add(lathe([(0.026, 0), (0.026, 0.015), (0, 0.018)], 14).moved((0.02 + 0.09 * j, -0.28, 1.0)), "knob", place.material(lit, colour=tone, strength=0.8))
    screen(m, group, i, wide - 0.03)


GAMES = {  # what goes about on the screens, in dots: a heron, a whale and a mushroom out of the other places
    "heron": ("...##...", "...####+", "...#....", "...#....", ".####...", "#####...", "..#.#...", "..#..#.."),
    "whale": ("#.#......", "###..###.", ".##.#####", ".########", "..######.", "...####.."),
    "mushroom": ("..####..", ".#+##+#.", "##+##+##", "########", "..#..#..", "..####.."),
}


def screen(m, group, i, wide):
    """A game, drawn with dots: rows of creatures that somebody has to keep off, or hills with a runner."""
    place, dots = m.place, []
    if i % 2 == 0:
        ground = "#0a0a30"
        for row, (name, tone, other) in enumerate((("heron", "#8fd0ff", "#ffb84d"), ("whale", "#4d9dff", "#4d9dff"), ("mushroom", "#ff6a5e", "#ffe9d0"))):
            dots += [(3 + 11 * k + c, 33 - 10 * row - r, tone if dot == "#" else other) for k in range(4) for r, line in enumerate(GAMES[name]) for c, dot in enumerate(line) if dot != "."]
        dots += [(20 + c, 2 + r, "#ffe14d") for r, line in enumerate(("#######", ".#####.", "...#...", "...#...")) for c, dot in enumerate(line) if dot == "#"]
    else:
        ground = "#2f6fc4"
        for c in range(48):
            high = int(8 + 5 * math.sin(c * 0.3) + 3 * math.sin(c * 0.9))
            dots += [(c, r, "#2c8a42") for r in range(high)] + [(c, r, "#e8d865") for r in (high, high + 1)]
        dots += [(c, r, "#e04848") for c in range(12, 17) for r in range(22, 27)] + [(c, r, "#e8f0ff") for c in range(30, 42) for r in range(29, 33)] + [(c, r, "#e8f0ff") for c in range(4, 20) for r in range(35, 38)]
    size = 2 * wide / 48
    square = Shape([(0, 0, 0), (size * 0.92, 0, 0), (size * 0.92, 0, size * 0.92), (0, 0, size * 0.92)], np.array([[0, 1, 2, 3]]))
    here = place.group("screen", group=group, at=(-wide, -0.142, 1.09), turn=(-0.186, 0, 0))
    m.thing(Shape([(0, 0.002, 0), (2 * wide, 0.002, 0), (2 * wide, 0.002, 0.457), (0, 0.002, 0.457)], np.array([[0, 1, 2, 3]])), place.material(lit, colour=ground, strength=0.8), name="screen", group=here)
    for tone in dict.fromkeys(tone for *_, tone in dots):
        some = np.array([(c * size, 0, r * size) for c, r, one in dots if one == tone])
        m.dancers.append(m.thing(square.copies(some), place.material(lit, colour=tone, strength=1.25), name="what's on the screen", group=here))


def paleness(some):
    """How much light a model gives back all in all, from 0 for black to 1 for white, by the colours of its materials."""
    grey, sums, areas, known = np.array([0.2126, 0.7152, 0.0722]), 0.0, 0.0, {}

    def tone(material):
        """The colour of a material: its own, or the middle one of its picture."""
        node = next((node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED"), None) if material and material.node_tree else None
        if node is None:
            return 0.5
        colour, seen = node.inputs["Base Color"], set()
        behind = [link.from_node for link in colour.links]
        while behind:
            one = behind.pop()
            if one.type == "TEX_IMAGE" and one.image and one.image.size[0]:
                small = one.image.copy()
                try:
                    small.scale(8, 8)
                    dots = np.empty(256, np.float32)
                    small.pixels.foreach_get(dots)
                finally:
                    bpy.data.images.remove(small)
                dots = np.clip(dots.reshape(-1, 4)[:, :3], 0, 1)
                return float((np.where(dots <= 0.04045, dots / 12.92, ((dots + 0.055) / 1.055) ** 2.4) @ grey).mean())
            if one not in seen:
                seen.add(one)
                behind += [link.from_node for plug in one.inputs for link in plug.links]
        return 0.5 if colour.links else float(np.array(colour.default_value[:3]) @ grey)

    for ob in some:
        if ob.type != "MESH" or not ob.data.polygons:
            continue
        area, which = np.empty(len(ob.data.polygons), np.float32), np.empty(len(ob.data.polygons), np.int32)
        ob.data.polygons.foreach_get("area", area)
        ob.data.polygons.foreach_get("material_index", which)
        for i in np.unique(which):
            material, much = ob.material_slots[i].material if i < len(ob.material_slots) else None, float(area[which == i].sum())
            if material not in known:
                known[material] = tone(material)
            sums, areas = sums + known[material] * much, areas + much
    return sums / areas if areas else 0.5


def light(m):
    m.lamp("light in the box", (0, -Y + 0.05, H - 0.03), (0, 0.10, 0.2), 26, 1.8, "#fff1dd", 0.07, mirrored=True)
    m.lamp("light at the back of the box", (0, Y - 0.10, H - 0.03), (0, 0.1, 0), 8, 1.8, "#ffd9ec", 0.10, mirrored=True)
    for x in (-1, 1):
        m.lamp("light of the posts", (x * (X - 0.02), -Y + 0.04, 0.85), (0, 0, 0.45), 6, 0.05, "#ffe2c4", 1.5)
    m.lamp("light from where we stand", (0.9, -3.6, 1.9), (0, -0.4, 0.5), 135, 1.6, "#ffd8e6")
    m.lamp("light of the sign", (0, -1.25, 2.0), (0, -0.75, -0.1), 6, 1.6, "#ffcf9a", 0.1)
    m.lamp("pink of the room", (-3.8, 0.2, 2.9), (-1.8, 1.2, 0), 26, 1.2, "#ff3fa0")
    m.lamp("blue of the room", (3.8, 0.2, 2.9), (1.8, 1.2, 0), 26, 1.2, "#2fc8ff")
    m.golden = [m.lamp("light in the chute", ((CX - X) / 2, -0.26, 0.03), ((CX - X) / 2, -0.20, 1), 0.9, 0.35, "#58ff9a"),
                m.lamp("light over the chute", ((CX - X) / 2, -0.35, H - 0.08), ((CX - X) / 2, -0.10, 0.2), 4.5, 0.25, "#ffe6c8")]
    air.sky(m.place, lambda t, way: t.vec(0.012, 0.008, 0.03))
    # Whoever is dark would be lost before all that colour, so there's a light that reaches nobody else. The darker, the more.
    more = min(max(0.17 / max(paleness(drawn(m.place)), 0.01) - 1, 0), 6)
    if more > 0:
        for name, at, share, colour in (("light for the prize", (0.35, -1.75, 1.05), 34, "#fff4e6"), ("light behind the prize", (0, Y - 0.06, H - 0.12), 10, "#ffd3ee")):
            air.only(m.place, m.lamp(name, at, (0, 0, 0.6), share * more, 1.2, colour, 0.5, mirrored=True), drawn(m.place))


def quaternions(ways):
    """3 x 3 turns as what Blender keeps of them, each on the same side as the one before it."""
    made = np.array([Matrix(way.tolist()).to_quaternion() for way in ways])
    flips = np.sign(np.einsum("ni,ni->n", made[1:], made[:-1]))
    return made * np.concatenate([[1], np.cumprod(np.where(flips == 0, 1, flips))])[:, None]


def moves(place, ob, at=None, ways=None):
    """Has something be somewhere else in every frame, and turned another way."""
    if at is not None:
        for axis in range(3):
            curve(place, ob, "location", axis, at[:, axis])
    if ways is not None:
        ob.rotation_mode = "QUATERNION"
        for part, values in enumerate(quaternions(ways).T):
            curve(place, ob, "rotation_quaternion", part, values)


def played(m, one, hub, prongs, bridge, trolley, obs, lies, soft):
    """Everything that moves in a round but the model. obs: the toys, where each of them lies and how it's turned while nothing touches it, and whether it can be squeezed."""
    place, t = m.place, one.now
    moves(place, hub, m.inside(one.hub), one.way)
    for i, prong in enumerate(prongs):
        curve(place, prong, "rotation_euler", 1, -one.angles[:, i])
    curve(place, trolley, "location", 0, one.trolley[:, 0])
    curve(place, trolley, "location", 1, one.trolley[:, 1])
    curve(place, bridge, "location", 1, one.trolley[:, 1])
    # The toys give way, tilt, and are pressed flat where something lies on them.
    for i, ob in enumerate(obs):
        way, tilt = one.moved[:, i, :3], one.moved[:, i, 3:]
        if max(np.abs(way).max(), 0.1 * np.abs(tilt).max()) < 0.0015:
            continue  # it feels nothing
        turn, middle = fall.turned(np.column_stack([tilt, 0 * tilt[:, 0]])), one.soft.middle[i]
        moves(place, ob, middle + way + np.einsum("nij,j->ni", turn, lies[0][i] - middle), turn @ lies[1][i])
        if not soft[i]:
            continue
        flat = np.clip(-1.9 * way[:, 2], 0, 0.38)
        for axis, share in enumerate((0.45, 0.45, -1.0)):
            curve(place, ob, "scale", axis, 1 + share * flat)
    # Whoever plays: the stick goes where the claw goes, and then the button is pressed.
    fast = (np.roll(one.trolley, -1, 0) - np.roll(one.trolley, 1, 0)) / 2 * len(t) / rounds.SECONDS
    curve(place, m.stick, "rotation_euler", 1, np.clip(fast[:, 0] * 0.62, -0.42, 0.42))
    curve(place, m.stick, "rotation_euler", 0, -np.clip(fast[:, 1] * 0.9, -0.40, 0.40))
    press = rounds.eased(t, (rounds.PRESSED - 0.06, 0), (rounds.PRESSED, 1), (rounds.PRESSED + 0.34, 1), (rounds.PRESSED + 0.46, 0))
    curve(place, m.button, "location", 2, -0.018 * press)
    # A lamp on the trolley shows what it's after.
    lamp = air.lamp(place, "SPOT", 0.0, "#fff0d8", "light on the trolley", (0, 0, -0.07), group=trolley, spot_size=math.radians(44), spot_blend=0.5, shadow_soft_size=0.02 * m.unit)
    lamp.visible_glossy = False
    shines = rounds.eased(t, (rounds.OVER - 0.7, 0), (rounds.OVER - 0.2, 1), (rounds.TUGS, 1), (rounds.RISES + 0.4, 0.35), (rounds.SLIPS + 0.2, 0.35), (rounds.SLIPS + 0.8, 0))
    curve(place, lamp.data, "energy", -1, shines * 26 * (m.unit * place.unit) ** 2)
    if one.won:
        celebrated(m, one)
    else:  # the bulbs lose heart for a moment
        hits = t[ties.highest(np.linalg.norm(one.moved[..., :3], axis=2).max(1) * (t > rounds.SLIPS + 1), 1e-3)]
        curve(place, m.bulbs, "color", 2, rounds.eased(t, (hits, 0), (hits + 0.25, 1), (hits + 1.1, 1), (hits + 1.9, 0)))


def celebrated(m, one):
    """Somebody has won: everything that shines flashes, the creatures on the screens jump, the chute turns gold and paper stars fly. Then the hatch opens for the next one."""
    place, t = m.place, one.now
    since, lasts = t - one.won, 3.2
    much = rounds.eased(since, (0, 0), (0.08, 1), (lasts - 0.7, 1), (lasts, 0))
    beat = AROUND / 0.46
    for i, ob in enumerate(m.glad):
        curve(place, ob, "color", 0, much * (0.5 - 0.5 * np.cos(since * beat + (i % 2) * AROUND / 2)))
    curve(place, m.bulbs, "color", 0, much * (0.5 - 0.5 * np.cos(since * beat)))
    curve(place, m.bulbs, "color", 1, np.clip(since, 0, lasts) / lasts * 8 * (since < lasts))  # whole turns, so nothing jumps at the end
    for i, ob in enumerate(m.dancers):
        curve(place, ob, "location", 2, 0.022 * much * np.abs(np.sin(since * beat / 2 + i % 3)))
    gold = rounds.eased(since, (-0.05, 0), (0.10, 1), (lasts - 1.0, 1), (lasts - 0.3, 0))
    for lamp, more in zip(m.golden, (14, 5)):
        was, watts = np.array(lamp.data.color[:]), lamp.data.energy
        for i, part in enumerate(np.array(shade("#ffa91c"))):
            curve(place, lamp.data, "color", i, was[i] + (part - was[i]) * gold)
        curve(place, lamp.data, "energy", -1, watts * (1 + more * gold))
    # The stars: each flies to a spot in the air, stops there and flutters down.
    dice, many = np.random.default_rng(11), max(40, round(150 * place.detail))
    begins, slows = np.array([(CX - X) / 2, -0.24, 0.20]), 3.4
    axis = dice.normal(size=(many, 3))
    tones = np.array([shade(tone) for tone in ("#ffc21f", "#ff4f9a", "#46d8ff", "#fff0d8")])
    star = starred(1.0, 0.05)
    shape = star.copies(np.tile(begins, (many, 1)), size=dice.uniform(0.026, 0.055, many), aim=dice.uniform((-0.92, -0.46, 0.80), (0.92, 0.36, 1.70), (many, 3)), axis=axis / np.linalg.norm(axis, axis=1)[:, None],
                        pace=dice.uniform(4, 11, many) * dice.choice([-1, 1], many), late=dice.uniform(0, 0.22, many), dye=tones[dice.integers(0, len(tones), many)])
    shape = shape.noted(own=shape.points - begins)

    def fly(t, given):
        after = t.max(t.loop * rounds.SECONDS - one.won - t.note("late"), 0)
        gone = 1 - math.e ** (after * -slows)
        at = t.note("aim", three=True) * gone + tuple(begins) * (1 - gone) - t.vec(0, 0, (after - gone / slows) * 0.60) + t.vec(t.sin(after * t.note("pace") * 0.7) * 0.035 * gone, 0, 0)
        size = t.step(after, 0, 0.06) * t.step(after, lasts - 0.5, lasts, 1, 0) * t.step(at.z, 0.34, 0.46)
        return t.node("GeometryNodeSetPosition", {"Geometry": given, "Position": at + t.turned(t.note("own", three=True), after * t.note("pace"), t.note("axis", three=True)) * size})[0]

    place.shaped(m.thing(shape, paper, name="paper stars", airy=True), "paper stars", fly)
    hatch = m.painted(lathe([(0.44, 0), (0.44, 0.004), (0, 0.004)], 40), "hatch", "#050408", rough=0.9, coat=0.0)
    hatch.location = (*rounds.HATCH, H - 0.006)
    open_ = rounds.eased(t, (one.drops[0] - 0.45, 0.001), (one.drops[0] - 0.15, 1), (one.drops[1] + 0.05, 1), (one.drops[1] + 0.35, 0.001))
    for axis in range(2):
        curve(place, hatch, "scale", axis, open_)


ODDS = 0.2  # how often it falls into the chute


def outcome(place, dice, by):
    """Whether it falls into the chute this time, which is what chance says unless somebody asked for an ending, and what to say about that. by: see Place.thrown()."""
    chance = dice.random()
    if place.light:
        return place.light == "that-wins", ""
    wins = bool(chance < ODDS)
    other = next((seed for seed in range(500) if (place.thrown(seed, by).random() < ODDS) != wins), None)
    return wins, f"It fell into the chute, as one in {round(1 / ODDS)} does. With --seed {other} it gets away." if wins else f"It got away this time. With --seed {other} it falls into the chute."


def build(place):
    m = Machine(place)
    points, faces = surface(place)
    middle = (points.min(0) + points.max(0)) / 2
    cloud = grip.cloud(points - middle, faces, 30000, np.random.default_rng(1))
    held = grip.found(cloud)
    turned = cloud @ held.turn.T
    own = (turned.min(0) + turned.max(0)) / 2  # the middle of its box, now that it's turned
    spots = (turned - own) / m.unit
    held = held._replace(size=held.size / m.unit, at=(held.at - own) / m.unit)

    cabinet(m)
    chute(m)
    room(m)
    light(m)
    obs, lies, balls, soft = filled(m, place.dice)
    dice = place.thrown(place.seed, len(faces))  # by its triangles, so that a picture and a film of it end alike, whatever stands beside it and however it stands
    wins, said = outcome(place, dice, len(faces))
    one = rounds.Round(spots, held, balls, rounds.Room(X, Y, H, (CX, CY, RIM), H - 0.11), BEST, wins, place.frames, dice)
    place.note = " ".join(filter(None, (said if one.wins == wins else "It doesn't fit into the chute, so it got away.", place.note)))  # filled() may have said something already
    hub, prongs = claw(m, held, held.size * m.unit)
    bridge, trolley = gantry(m, hub)
    prize(m, one, held, own, middle)
    played(m, one, hub, prongs, bridge, trolley, obs, lies, soft)
    ways = one.turn @ held.turn
    moves(place, place.model, m.inside(one.at) - (one.turn @ own + ways @ middle) * one.size[:, None], ways)
    if one.won:
        for axis in range(3):
            curve(place, place.model, "scale", axis, one.size)
    place.best = one.moment * place.loop / rounds.SECONDS
    air.develop(place, 0.10, "Khronos PBR Neutral", bloom=0.30, over=1.6)
