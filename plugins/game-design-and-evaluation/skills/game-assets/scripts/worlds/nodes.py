"""Node trees written as sums. A value is a Wire, and wires add, multiply and compare like numbers, so a material reads like a formula.

One way of writing serves surfaces, skies, air and moving shapes, because Blender's sums, noise and mixing are the same nodes in all of them.
Positions and lengths are in the place's own metres (place.py says what those are), and time runs in loops.
"""
import math

AROUND = 2 * math.pi


def light(colour):
    """A colour as the amounts of red, green and blue light Blender mixes: '#5a4632' as a screen shows it, or three amounts as they are."""
    if not isinstance(colour, str):
        return tuple(float(c) for c in colour[:3])
    parts = [int(colour.lstrip("#")[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)


def glowing(kelvin):
    """The colour of light from something that hot, its strongest part at 1: 1900 a candle, 2700 a bulb, 5600 the sun at noon, 9000 a blue sky."""
    t = 1000 / min(max(kelvin, 1667), 25000)  # the curve that hot things follow through the colours, after Kim and others
    x = ((-0.2661239 * t - 0.2343589) * t + 0.8776956) * t + 0.179910 if kelvin <= 4000 else ((-3.0258469 * t + 2.1070379) * t + 0.2226347) * t + 0.240390
    if kelvin <= 2222:
        y = ((-1.1063814 * x - 1.34811020) * x + 2.18555832) * x - 0.20219683
    elif kelvin <= 4000:
        y = ((-0.9549476 * x - 1.37418593) * x + 2.09137015) * x - 0.16748867
    else:
        y = ((3.0817580 * x - 5.87338670) * x + 3.75112997) * x - 0.37001483
    a, b, c = x / y, 1, (1 - x - y) / y
    rgb = [max(row[0] * a + row[1] * b + row[2] * c, 0) for row in ((3.2406, -1.5372, -0.4986), (-0.9689, 1.8758, 0.0415), (0.0557, -0.2040, 1.0570))]
    return tuple(part / max(rgb) for part in rgb)


class Wire:
    """One value on its way through a tree: a number, or three of them for a place, a direction or a colour. Takes + - * / ** % < > with wires and numbers, and .x .y .z."""

    __slots__ = ("tree", "socket")

    def __init__(self, tree, socket):
        self.tree, self.socket = tree, socket

    @property
    def three(self):
        return self.socket.type in ("VECTOR", "RGBA", "ROTATION")

    def __add__(self, other):
        return self.tree.sum("ADD", self, other)

    def __sub__(self, other):
        return self.tree.sum("SUBTRACT", self, other)

    def __rsub__(self, other):
        return self.tree.sum("SUBTRACT", other, self)

    def __mul__(self, other):
        return self.tree.sum("MULTIPLY", self, other)

    def __truediv__(self, other):
        return self.tree.sum("DIVIDE", self, other)

    def __rtruediv__(self, other):
        return self.tree.sum("DIVIDE", other, self)

    def __pow__(self, other):
        return self.tree.sum("POWER", self, other)

    def __rpow__(self, other):
        return self.tree.sum("POWER", other, self)

    def __mod__(self, other):
        return self.tree.sum("FLOORED_MODULO", self, other)

    def __neg__(self):
        return self * -1

    def __gt__(self, other):
        return self.tree.sum("GREATER_THAN", self, other)

    def __lt__(self, other):
        return self.tree.sum("LESS_THAN", self, other)

    __radd__, __rmul__ = __add__, __mul__

    x, y, z = (property(lambda self, i=i: self.tree.node("ShaderNodeSeparateXYZ", {0: self})[i]) for i in range(3))


class Made:
    """A node that has just been made. Its outputs are wires, by name or number."""

    __slots__ = ("tree", "node")

    def __init__(self, tree, node):
        self.tree, self.node = tree, node

    def __getitem__(self, key):
        return Wire(self.tree, socket(self.node.outputs, key))


def socket(sockets, key):
    """A socket by number, or by name among those that are in use. Some nodes have three called A and show one."""
    if isinstance(key, int):
        return sockets[key]
    found = [s for s in sockets if key in (s.name, s.identifier)]
    if not found:
        raise KeyError(f"no socket called {key}. There are: {', '.join(s.name for s in sockets)}")
    return next((s for s in found if s.enabled), found[0])


class Tree:
    """One tree being written. place: whose metres and time it counts in."""

    def __init__(self, tree, place):
        self.tree, self.place, self.made = tree, place, {}
        self.solid = tree.bl_idname == "GeometryNodeTree"  # it makes shapes, where the others make light

    # -- what everything else is written with ------------------------------------------------------------------------------------------

    def node(self, kind, given=None, **settings):
        """Any node by Blender's own name for it, with its settings by name and what goes into it by name or number."""
        node = self.tree.nodes.new(kind)
        for name, value in settings.items():
            setattr(node, name, value)
        for key, value in (given or {}).items():
            if value is not None:
                self.plug(socket(node.inputs, key), value)
        return Made(self, node)

    def plug(self, into, value):
        if isinstance(value, Wire):
            self.tree.links.new(value.socket, into)
        elif into.type in ("VECTOR", "RGBA", "ROTATION"):
            value = light(value) if isinstance(value, str) else tuple(value) if hasattr(value, "__len__") else (value,) * 3
            into.default_value = (*value, 1.0)[: len(into.default_value)]
        else:
            into.default_value = value

    def once(self, name, make):
        """The same wire for everybody who asks, so that a tree doesn't fill with copies of one node."""
        if name not in self.made:
            self.made[name] = make()
        return self.made[name]

    def sum(self, how, *values):
        three = any(v.three if isinstance(v, Wire) else isinstance(v, (tuple, list, str)) for v in values)
        if three and how in ("POWER", "FLOORED_MODULO", "GREATER_THAN", "LESS_THAN"):  # for these Blender counts in single numbers
            return self.vec(*(self.sum(how, *parts) for parts in zip(*map(self._three, values))))
        node = self.node("ShaderNodeVectorMath" if three else "ShaderNodeMath", dict(enumerate(values)), operation=how)
        return node[0]

    def _three(self, value):
        return (value.x, value.y, value.z) if isinstance(value, Wire) and value.three else (value,) * 3 if isinstance(value, (Wire, int, float)) else light(value)

    def vec(self, x=0.0, y=0.0, z=0.0):
        return self.node("ShaderNodeCombineXYZ", {0: x, 1: y, 2: z})[0]

    def sin(self, a):
        return self.sum("SINE", a)

    def cos(self, a):
        return self.sum("COSINE", a)

    def abs(self, a):
        return self.sum("ABSOLUTE", a)

    def floor(self, a):
        return self.sum("FLOOR", a)

    def fract(self, a):
        return self.sum("FRACTION" if a.three else "FRACT", a)

    def sqrt(self, a):
        return self.sum("SQRT", a)

    def min(self, a, b):
        return self.sum("MINIMUM", a, b)

    def max(self, a, b):
        return self.sum("MAXIMUM", a, b)

    def melt(self, a, b, over):
        """The larger of two, run together where they come within `over` of each other. Minus the melt of the negatives is the smaller."""
        return self.sum("SMOOTH_MAX", a, b, over)

    def angle(self, y, x):
        return self.sum("ARCTAN2", y, x)

    def dot(self, a, b):
        return self.node("ShaderNodeVectorMath", {0: a, 1: b}, operation="DOT_PRODUCT")["Value"]

    def length(self, a):
        return self.node("ShaderNodeVectorMath", {0: a}, operation="LENGTH")["Value"]

    def unit(self, a):
        return self.node("ShaderNodeVectorMath", {0: a}, operation="NORMALIZE")[0]

    def turned(self, a, angle, axis=(0, 0, 1)):
        """A place or a direction, turned round an axis."""
        return self.node("ShaderNodeVectorRotate", {"Vector": a, "Axis": axis, "Angle": angle}, rotation_type="AXIS_ANGLE")[0]

    def step(self, a, low, high, first=0.0, last=1.0):
        """From `first` to `last` as `a` goes from low to high, starting and ending gently. low may be the larger."""
        if not isinstance(low, Wire) and not isinstance(high, Wire) and low > high:
            low, high, first, last = high, low, last, first
        return self.node("ShaderNodeMapRange", {"Value": a, "From Min": low, "From Max": high, "To Min": first, "To Max": last}, interpolation_type="SMOOTHSTEP")[0]

    def mix(self, share, a, b, how="MIX"):
        """a where the share is 0, b where it's 1. Numbers, places and colours. how: any way Blender has of laying one colour over another, as MULTIPLY."""
        flat = how == "MIX" and not any(v.three if isinstance(v, Wire) else isinstance(v, (tuple, list, str)) for v in (a, b))
        return self.node("ShaderNodeMix", {"Factor": share, "A": a, "B": b}, **(dict(data_type="FLOAT") if flat else dict(data_type="RGBA", blend_type=how)))["Result"]

    def ramp(self, a, *stops, how="LINEAR"):
        """A colour for every number from 0 to 1, through stops of (where, colour)."""
        node = self.node("ShaderNodeValToRGB", {0: a})
        ramp = node.node.color_ramp
        ramp.interpolation = how
        while len(ramp.elements) < len(stops):
            ramp.elements.new(1.0)
        for stop, (where, colour) in zip(ramp.elements, stops):
            stop.position, stop.color = where, (*light(colour), 1)
        return node[0]

    # -- where, when and which ---------------------------------------------------------------------------------------------------------

    @property
    def here(self):
        """Where this point is in the place, in its own metres."""
        if self.solid:
            return self.once("here", lambda: self.node("GeometryNodeInputPosition")[0])
        return self.once("here", lambda: self.node("ShaderNodeTexCoord", object=self.place.root)["Object"])

    def seen(self, at):
        """A place as the picture has it: how far to the right of the model, and how far beyond it, as place.at() counts."""
        a, deep = math.radians(self.place.side), self.place.deep
        return self.dot(at, (math.cos(a), math.sin(a), 0)), self.dot(at, (-math.sin(a) / deep, math.cos(a) / deep, 0))

    @property
    def own(self):
        """Where this point is on its own object, whichever copy that is and wherever it stands."""
        return self.once("own", lambda: self.node("ShaderNodeTexCoord")["Object"])

    @property
    def facing(self):
        """Which way the surface faces in the scene."""
        return self.once("facing", lambda: self.node("GeometryNodeInputNormal" if self.solid else "ShaderNodeNewGeometry")["Normal"])

    @property
    def up(self):
        """How much the surface faces up: 1 for a floor, 0 for a wall, -1 for a ceiling."""
        return self.once("up", lambda: self.facing.z)

    @property
    def grazing(self):
        """0 where the surface is seen squarely, up to 1 at its outline."""
        return self.once("grazing", lambda: self.node("ShaderNodeLayerWeight", {"Blend": 0.5})["Facing"])

    @property
    def chance(self):
        """A number from 0 to 1 that is another for every copy."""
        return self.once("chance", lambda: self.node("ShaderNodeObjectInfo")["Random"])

    @property
    def away(self):
        """How far this point is from the camera, in the place's own metres."""
        return self.once("away", lambda: self.node("ShaderNodeCameraData")["View Distance"] / self.place.unit)

    def ray(self, kind):
        """1 for rays of that kind, as 'Is Camera Ray'."""
        return self.once(kind, lambda: self.node("ShaderNodeLightPath")[kind])

    def note(self, name, three=False, copy=False):
        """What a shape says about this point, under a name it was given when it was made. copy: what was said of this copy of it when it was strewn."""
        if self.solid:
            return self.once(name, lambda: self.node("GeometryNodeInputNamedAttribute", {"Name": name}, data_type="FLOAT_VECTOR" if three else "FLOAT")[0])
        return self.once((name, copy), lambda: self.node("ShaderNodeAttribute", attribute_name=name, attribute_type="INSTANCER" if copy else "GEOMETRY")["Vector" if three else "Fac"])

    @property
    def loop(self):
        """How far through the place's loop the film is. It grows by 1 with every time round."""

        def make():
            if self.solid:
                return self.node("GeometryNodeInputSceneTime")["Frame"] / self.place.frames
            node = self.node("ShaderNodeValue")
            node.node.outputs[0].driver_add("default_value").driver.expression = f"frame / {self.place.frames}"
            return node[0]

        return self.once("loop", make)

    def circling(self, times=1, start=0.0):
        """An angle that goes that many whole times round in one loop. Whatever is made from its sine and cosine ends where it began."""
        return (self.loop * times + start) * AROUND

    def flowing(self, at, goes, draw, every=8.0):
        """A pattern that's carried along and never jumps: two copies of it, each faded out while it goes back to where it began. draw(at) makes it. goes: metres a second."""
        times = self.place.times(every)
        seconds = self.place.loop / times
        one, other = (self.fract(self.loop * times + start) for start in (0.0, 0.5))
        first = draw(at - self.vec(*(one * (go * seconds) for go in goes)))
        second = draw(at - self.vec(*(other * (go * seconds) for go in goes)) + (17.3, 9.1, 4.7))
        return self.mix(self.abs(one * 2 - 1), first, second)

    # -- noise -------------------------------------------------------------------------------------------------------------------------

    def noise(self, at=None, size=1.0, detail=3.0, rough=0.5, warp=0.0, moving=None, kind="FBM", three=False):
        """Clouds from 0 to 1, each about `size` metres across, with `detail` smaller sizes in them. moving: a second number that changes them without shifting them."""
        given = {"Vector": self.here if at is None else at, "Scale": 1 / size, "Detail": detail, "Roughness": rough, "Distortion": warp, "W": moving}
        node = self.node("ShaderNodeTexNoise", given, noise_dimensions="3D" if moving is None else "4D", noise_type=kind)
        return node["Color" if three else "Fac"]

    def boiling(self, at, size=1.0, detail=3.0, rough=0.5, pace=1.0, **more):
        """Clouds on a flat ground that keep changing and are back where they were at the end of the loop. pace: how much they change on the way."""
        turn = self.circling()
        flat = self.vec(at.x, at.y, self.cos(turn) * pace * size)
        return self.noise(flat, size, detail, rough, moving=self.sin(turn) * pace, **more)

    def cells(self, at=None, size=1.0, what="Distance", feature="F1", jitter=1.0, soft=None, moving=None, flat=False):
        """A ground broken into cells about `size` metres across: how far the middle of the nearest is (0 to about 1), its Color or its Position.
        feature DISTANCE_TO_EDGE is how far the crack between two is, and F2 the second nearest."""
        given = {"Vector": self.here if at is None else at, "Scale": 1 / size, "Randomness": jitter, "Smoothness": soft, "W": moving}
        space = "2D" if flat else "3D" if moving is None else "4D"
        return self.node("ShaderNodeTexVoronoi", given, voronoi_dimensions=space, feature=feature if soft is None else "SMOOTH_F1")[what]

    def dice(self, at, three=False):
        """A number from 0 to 1 that has nothing to do with its neighbour's."""
        return self.node("ShaderNodeTexWhiteNoise", {"Vector": at})["Color" if three else "Value"]

    # -- what a surface is made of -----------------------------------------------------------------------------------------------------

    def relief(self, height, over=None, strength=1.0):
        """Which way a surface seems to face with `height` metres of relief on it, which is only drawn. over: relief under this one."""
        return self.node("ShaderNodeBump", {"Strength": strength, "Distance": self.place.unit, "Height": height, "Normal": over})[0]

    def surface(self, colour, rough=0.5, metal=0.0, height=None, normal=None, **more):
        """Any solid thing. height: relief in metres that is only drawn. more: any other input of Blender's Principled surface, as Coat_Weight=1."""
        if height is not None:
            normal = self.relief(height, normal)
        given = {"Base Color": colour, "Roughness": rough, "Metallic": metal, "Normal": normal}
        return self.node("ShaderNodeBsdfPrincipled", given | {key.replace("_", " "): value for key, value in more.items()})[0]

    def leaf(self, colour, through=None, share=0.45, rough=0.5, normal=None, **more):
        """Anything thin that light comes through, as a leaf, a petal, paper or cloth. through: the colour it has with the light behind it."""
        behind = self.node("ShaderNodeBsdfTranslucent", {"Color": through or colour, "Normal": normal})[0]
        return self.blend(share, self.surface(colour, rough, normal=normal, **more), behind)

    def glow(self, colour, strength=1.0):
        return self.node("ShaderNodeEmission", {"Color": colour, "Strength": strength})[0]

    def veil(self, share, colour, strength=1.0):
        """Something so fine that it's only a share of what's seen through it, as blown dust, spray or a beam of light. It shines by itself in the colour the place's light gives it,
        because lit for real it would be nothing but noise."""
        return self.blend(share, self.clear(), self.glow(colour, strength))

    def clear(self, colour=(1, 1, 1)):
        """Lets light straight through, taking on a colour, as stained glass does."""
        return self.node("ShaderNodeBsdfTransparent", {"Color": colour})[0]

    def glass(self, colour=(1, 1, 1), rough=0.0, bends=1.45, normal=None):
        return self.node("ShaderNodeBsdfGlass", {"Color": colour, "Roughness": rough, "IOR": bends, "Normal": normal})[0]

    def mirror(self, colour=(1, 1, 1), rough=0.0, normal=None):
        return self.node("ShaderNodeBsdfAnisotropic", {"Color": colour, "Roughness": rough, "Normal": normal})[0]

    def blend(self, share, a, b):
        """One surface where the share is 0, another where it's 1."""
        return self.node("ShaderNodeMixShader", {0: share, 1: a, 2: b})[0]

    def both(self, a, b):
        return self.node("ShaderNodeAddShader", {0: a, 1: b})[0]

    def haze(self, density, colour=(1, 1, 1), forward=0.0, swallows=(0, 0, 0), glow=None):
        """Air with something in it. density: how much of the light a metre of it stops, whatever its colour, as far as things are through the place's own lens. colour: what it gives
        back of that. forward: 0 spreads it all ways, up to 1 straight on, as mist does towards the moon. swallows: what a metre takes away besides, of red, green and blue."""
        metre = self.place.unit * self.place.deep
        air = self.node("ShaderNodeVolumeScatter", {"Color": colour, "Density": density / metre, "Anisotropy": forward})[0]
        if isinstance(density, (int, float)):
            swallows = tuple(density * (1 - share) + more for share, more in zip(light(colour), swallows))  # what it doesn't give back, or the distance would turn red behind blue mist
        if any(swallows):
            most = max(swallows)
            air = self.both(air, self.node("ShaderNodeVolumeAbsorption", {"Color": tuple(1 - share / most for share in swallows), "Density": most / metre})[0])
        return air if glow is None else self.both(air, self.glow(glow, 1 / metre))
