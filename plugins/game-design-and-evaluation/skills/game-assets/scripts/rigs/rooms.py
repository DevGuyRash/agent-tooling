"""What's round a model in the studio: the backdrop, what the model mirrors, the floor, and a stand where a light asks for one.

The floor is painted with the backdrop that would be seen in its place, divided by the light that falls on it. So wherever it's lit it looks just
like the backdrop, and from no height does a line show where one ends and the other begins. What's left to see of it is shade and reflection.
"""
from __future__ import annotations

import math

import numpy as np

from . import choosing, framing
from .colours import LUMA, light_of, tint
from .nodes import Tree

GREY = (0.62, 0.62, 0.62)  # what the floor under a cut-out gives back
FLOORS = {
    "none": "no floor",
    "unseen": "it gives its light back to the model and can't be seen itself",
    "alone": "it can be seen and the model can't, though its shade and its glow can",
    "bare": "the same with no model at all",
    "shade": "see-through, but for the shade on it",
    "mirror": "see-through, but for the shade on it and a soft reflection. Only where rays are followed",
}


class Room:
    """Stands in the scene of a rig, which takes it away again. see_through: whether nothing of it is to be seen."""

    def __init__(self, rig, see_through=False):
        self.rig, self.see_through = rig, see_through
        self.falls, self.paint, self.floor, self.stand = [], {}, None, None  # the light that falls on the floor from each light's sky, and the numbers its look depends on
        self.backdrop = {} if see_through else self._backdrop()
        if not see_through:
            rig.change(rig.scene.render, "film_transparent", False)
        self.turned, self.shares = self._sky()
        if see_through:
            self.coats = self._plain_floor()
            self.lie("shade")
        elif any(light.ground.rough is not None for light in rig.lights):
            self._floor()
        if any(light.stand for light in rig.lights):
            self._stand()

    @property
    def wall(self):
        """How far behind the model the floor turns up into a wall, in halves of its size. None where the lights differ in it."""
        walls = {light.wall for light in self.rig.lights}
        return walls.pop() if len(walls) == 1 else 0

    # --- what changes through a film ------------------------------------------------------------------------------------------------------

    def turn(self, by, lens):
        """The sky goes round with the lamps, and the light on the backdrop is as wide as the picture."""
        self.turned.default_value = math.pi / 2 - math.radians(self.rig.base) - by  # Blender has the middle of such a picture on +X
        if self.backdrop:
            self.backdrop["fade"].default_value = -1.5 / max(framing.half(lens, self.rig.shape)) ** 2

    def shine(self, lights, gains):
        """The backdrop in the colours of the lights that are on, and the floor so that in the light on it, it looks like the backdrop."""
        for socket, share, gain in zip(self.shares, lights, gains):
            socket.default_value = float(share) * gain
        if self.see_through:
            return
        mix = lambda values: sum(share * np.asarray(value, float) for share, value in zip(lights, values))
        grounds = [light.ground for light in self.rig.lights]
        for name in ("top", "foot"):
            self.backdrop[name].default_value = (*mix([light_of(getattr(ground, name)) for ground in grounds]), 1)
        self.backdrop["pool"].default_value = (*mix([light_of(ground.pool or ground.foot) for ground in grounds]), 1)
        for name, values in (("share", [g.share if g.pool else 0 for g in grounds]), ("from", [g.rise[0] for g in grounds]), ("to", [g.rise[1] for g in grounds])):
            self.backdrop[name].default_value = float(mix(values))
        if self.floor:
            paints, rests = zip(*(self._painted(light, gain, falls) for light, gain, falls in zip(self.rig.lights, gains, self.falls)))
            self.paint["paint"].default_value, self.paint["rest"].default_value = (*mix(paints), 1), float(mix(rests))
            rough = [1.0 if ground.rough is None else ground.rough for ground in grounds]
            self.paint["rough"].default_value = float(mix(rough))
            self.paint["gloss"].default_value = float(mix([0.4 * np.clip((0.6 - one) / 0.35, 0, 1) for one in rough]))
            self.paint["satin"].default_value = float(mix([np.clip((one - 0.12) / 0.1, 0, 1) for one in rough]))  # and not polished, which is meant to be a mirror
            self.paint["there"].default_value = float(mix([ground.rough is not None for ground in grounds]))

    def _painted(self, light, gain, falls):
        """What the floor gives back of each colour of light, as a multiple of the backdrop's colour there, and what it shines with by itself to make up
        for light that's too low for it."""
        ground, faces = light.ground, np.array([0, -1, 0]) if self.wall else np.array([0, 0, 1])  # which way what is seen of it looks, with the camera in front
        lit = gain * (falls + sum(lamp.power * max(framing.toward(lamp.side, lamp.up) @ faces, 0.06) * tint(lamp.warm) for lamp in light.lamps if lamp.floor))
        lit = lit * 0.5 + (lit @ LUMA) * 0.5  # half way, for a floor in the light of a fire should still look it
        whitest = max(light_of(one).max() for one in (ground.top, ground.foot, ground.pool or ground.foot))
        most = 0.8 / whitest  # no paint gives back more light than falls on it
        paint = 1 / np.maximum(lit, 1e-4)
        paint = paint * min(1.0, most / paint.max())
        return paint, max(1 - float(paint * lit @ LUMA), 0.0)

    # --- the backdrop and the sky --------------------------------------------------------------------------------------------------------

    def _backdrop(self):
        """The colour behind everything for a direction, as nodes that the sky and the floor share: one sweep from the floor up, and light on it
        that stays behind the model wherever the camera goes. Gives the sockets that hold its numbers."""
        group = self.group = self.rig.make("node_groups", "backdrop", "ShaderNodeTree")
        group.interface.new_socket("Way", in_out="INPUT", socket_type="NodeSocketVector")
        group.interface.new_socket("Colour", in_out="OUTPUT", socket_type="NodeSocketColor")
        t = Tree(group)
        told = {name: t("RGB") for name in ("top", "foot", "pool")} | {name: t("Value") for name in ("share", "from", "to", "fade")}
        sweep = t.mix(t.ramp(t("SeparateXYZ", t("NodeGroupInput"), out=2), told["from"], told["to"]), told["foot"], told["top"])
        # In the camera's own space straight ahead is always the same way, so the light needs no telling where the camera went. It fades with the
        # square of how far from the middle of the picture something is, as light does on a wall, and shows no edge.
        ahead = t("SeparateXYZ", t("VectorMath", t("TexCoord", out="Camera"), operation="NORMALIZE"), out=2)
        pool = t.sums(ahead, ("POWER", 2), ("DIVIDE", 1, None), ("SUBTRACT", 1), ("MULTIPLY", told["fade"]), ("EXPONENT",), ("MULTIPLY", told["share"]))
        t("NodeGroupOutput", t.mix(pool, sweep, told["pool"]))
        return told

    def _sky(self):
        """What the model is lit by from everywhere and what it mirrors. The camera sees the backdrop instead. Gives the number it's turned by and
        those that say how much of each light is on."""
        rig = self.rig
        world = rig.make("worlds", "room")
        rig.change(rig.scene, "world", world)
        if hasattr(world, "sun_threshold"):
            world.sun_threshold = 0  # or a lamp of its own would be made from the brightest spot
        t = Tree(world)
        way, turned, shares, whole = t("TexCoord", out="Generated"), t("Value"), [], None
        round_ = t("Mapping", {"Vector": way, "Rotation": t("CombineXYZ", 0, 0, turned)})
        for light in rig.lights:
            picture, falls = _surroundings(rig, light)
            self.falls.append(falls)
            shares.append(t("Value"))
            one = t("VectorMath", {0: t("TexEnvironment", round_, image=picture), "Scale": shares[-1]}, operation="SCALE")
            whole = one if whole is None else t("VectorMath", whole, one, operation="ADD")
        lit = t("Background", whole)
        t("OutputWorld", lit if self.see_through else t("MixShader", t("LightPath", out="Is Camera Ray"), lit, t("Background", t("Group", way, node_tree=self.group))))
        return turned, shares

    # --- the floor -----------------------------------------------------------------------------------------------------------------------

    def _sheet(self, line, material, wide):
        """The floor as an object on the post: a line from the camera's side to beyond the model, drawn out to both sides."""
        rig = self.rig
        mesh = rig.make("meshes", "floor")
        mesh.from_pydata([(x, y, z) for y, z in line for x in (-wide, wide)], [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(line) - 1)])
        mesh.shade_smooth()
        mesh.materials.append(material)
        floor = self.floor = rig.stand("floor", mesh)
        floor.location.z, floor.rotation_euler.z = -0.0005 * rig.size, math.radians(rig.base)
        floor.visible_shadow = self.see_through  # or the lamps behind a wall couldn't reach the model
        return floor

    def _floor(self):
        """It takes shade and a soft reflection near the model, and far off it is the backdrop. Where a light asks for it, it bends up into a wall."""
        rig, far = self.rig, 80 * self.rig.size
        material = rig.make("materials", "floor")
        material.cycles.emission_sampling = "NONE"
        t = Tree(material)
        told = self.paint = dict(paint=t("RGB"), rest=t("Value"), rough=t("Value"), gloss=t("Value"), satin=t("Value"), there=t("Value"))
        behind = t("Group", t("VectorMath", {0: t("NewGeometry", out="Incoming"), "Scale": -1}, operation="SCALE"), node_tree=self.group)
        line, near, gone = [(-far, 0), (far, 0)], 2.6, 9.0
        if self.wall:  # there it's one colour, and what light and shade make of it is what one wants to see
            wall, bend = self.wall * rig.size, 0.5 * rig.size
            line = [(-far, 0), *((wall - bend + bend * math.sin(a), bend - bend * math.cos(a)) for a in np.linspace(0, math.pi / 2, 12)), (wall, far)]
            near, gone = 0.8, 4.2
        flat = behind
        if self.wall:
            flat = t("RGB")
            flat.default_value = (*(light_of(rig.lights[0].ground.foot) + light_of(rig.lights[0].ground.pool)) / 2, 1)
        fades = t.ramp(t("VectorMath", t("NewGeometry", out="Position"), rig.post.location, operation="DISTANCE", out="Value"), near * rig.size, gone * rig.size)
        looks = {"Base Color": t("VectorMath", flat, told["paint"], operation="MULTIPLY"), "Roughness": told["rough"], "Emission Color": flat, "Emission Strength": told["rest"]}
        dull, shiny = (t("BsdfPrincipled", {**looks, "Specular IOR Level": level}) for level in (0.0, told["gloss"]))
        # Looked at flatly, any gloss at all mirrors the lamps up to the horizon and shows a line there. So a satin floor shines less the flatter one looks at it.
        flatly = t.ramp(t("SeparateXYZ", t("NewGeometry", out="Incoming"), out=2), 0.03, 0.3)
        paint = t("MixShader", t("Mix", {0: told["satin"], 2: 1.0, 3: flatly}, data_type="FLOAT"), dull, shiny)
        t("OutputMaterial", t("MixShader", t("Mix", {0: told["there"], 2: 1.0, 3: fades}, data_type="FLOAT"), paint, t("Emission", behind)))
        self._sheet(line, material, far)

    def _plain_floor(self):
        """The floor under a cut-out, and what it can be painted with."""
        rig, coats = self.rig, {}
        for name in ("matte", "polished", "shade"):
            coats[name] = rig.make("materials", f"{name} floor")
            t = Tree(coats[name])
            if name == "matte":
                t("OutputMaterial", t("BsdfDiffuse", GREY))
            elif name == "polished":
                t("OutputMaterial", t("BsdfPrincipled", {"Base Color": GREY, "Roughness": 0.30}))
            else:  # as dark as the light on it falls short of what an empty floor gets. Only the renderer that draws as games do can tell
                got = t("RGBToBW", t("ShaderToRGB", t("BsdfDiffuse", (1, 1, 1))))
                full = t("Value")
                self.paint["full"] = full
                near = t.ramp(t("VectorMath", t("NewGeometry", out="Position"), rig.post.location, operation="DISTANCE", out="Value"), 3 * rig.size, 8 * rig.size, 1, 0)
                missing = t.sums(got, ("DIVIDE", full), ("SUBTRACT", 1, None))
                missing = t.sums(t.ramp(missing, 0.12, 0.95), ("MULTIPLY", near))  # that renderer is a tenth off in how bright a sky is, which is no shade
                t("OutputMaterial", t("MixShader", missing, t("BsdfTransparent"), t("Emission", (0, 0, 0))))
                coats[name].surface_render_method = "BLENDED"
        self.paint["full"].default_value = sum(
            float((falls + sum(lamp.power * max(math.sin(math.radians(lamp.up)), 0) * tint(lamp.warm) for lamp in light.lamps)) @ LUMA) for light, falls in zip(rig.lights[:1], self.falls)
        )
        far = 90 * rig.size
        self._sheet([(-far, 0), (far, 0)], coats["matte"], far)
        return coats

    def lie(self, how):
        """The floor under a cut-out as one of FLOORS."""
        if how not in FLOORS:
            raise ValueError(f"no floor called {how!r}. There are: {', '.join(FLOORS)}")
        rig, floor = self.rig, self.floor
        follows = rig.scene.render.engine == "CYCLES"
        caught = follows and how in ("shade", "mirror")
        floor.hide_render, floor.visible_camera, floor.is_shadow_catcher = how == "none", how not in ("none", "unseen"), caught
        floor.data.materials[0] = self.coats["polished" if how == "mirror" else "shade" if how == "shade" and not follows else "matte"]
        rig.change(rig.scene.render, "film_transparent", how not in ("alone", "bare"))

    def _stand(self):
        """A round stand under the model, from the floor up to its feet."""
        rig = self.rig
        rim, middle, tall = choosing.stand(rig.model, 1)[:24], rig.post.location, float(rig.model.low[2]) - rig.floor
        wide, edge = float(np.linalg.norm(rim[0, :2] - middle[:2])), 0.02 * rig.size
        turns = np.linspace(0, 2 * math.pi, 128, endpoint=False)
        rings = [(wide, 0), (wide, tall - edge), *((wide - edge + edge * math.cos(a), tall - edge + edge * math.sin(a)) for a in np.linspace(0.3, math.pi / 2, 5))]
        points = [(r * math.cos(turn), r * math.sin(turn), z) for r, z in rings for turn in turns]
        faces = [(128 * k + i, 128 * k + (i + 1) % 128, 128 * k + 128 + (i + 1) % 128, 128 * k + 128 + i) for k in range(len(rings) - 1) for i in range(128)]
        mesh = rig.make("meshes", "stand")
        mesh.from_pydata(points, [], [*faces, tuple(range(128 * (len(rings) - 1), 128 * len(rings)))])
        mesh.shade_smooth()
        mesh.set_sharp_from_angle(angle=math.radians(30))
        material = rig.make("materials", "stand")
        t = Tree(material)
        ground = rig.lights[0].ground
        colour = GREY if self.see_through else tuple(np.clip(light_of(ground.pool or ground.foot) * 1.6 + 0.02, 0, 0.7))
        t("OutputMaterial", t("BsdfPrincipled", {"Base Color": colour, "Roughness": 0.5}))
        mesh.materials.append(material)
        self.stand = rig.stand("stand", mesh)
        self.stand.location.z = -0.0005 * rig.size


def _surroundings(rig, light):
    """The room as a picture all the way round: soft light from everywhere and the bright panels that metal and glass are there to mirror.
    Its middle is where the camera stands. And how bright all of it makes white paper that lies on the floor."""
    rows = 512 if light.stripes else 256
    down, across = np.mgrid[0:rows, 0 : 2 * rows] + 0.5
    up, round_ = (down / rows - 0.5) * math.pi, (1 - across / rows) * math.pi  # from the floor up, and from the camera round to its right, which is to the left in such a picture
    if light.dome:
        heights, colours = zip(*light.dome)
        room = np.stack([np.interp(np.sin(up), heights, part) for part in zip(*colours)], 2)
    else:
        above, below, power = light.sky
        rise = np.clip(np.sin(up) * 0.5 + 0.5, 0, 1)[..., None]
        room = power * (tint(below) * (1 - rise) * 0.55 + tint(above) * rise)
    if light.stripes:
        # Cut by planes that lean, so that upright and lying surfaces both have some to mirror.
        lean = np.array([0.55, 0.30, 0.78]) / np.linalg.norm([0.55, 0.30, 0.78])
        ways = np.stack([np.cos(up) * np.sin(round_), -np.cos(up) * np.cos(round_), np.sin(up)], 2) @ lean
        band = np.arcsin(np.clip(ways, -1, 1)) / math.pi * light.stripes
        room = light.sky[2] * np.clip(0.5 + 6 * np.sin(2 * math.pi * band), 0.012, 1)[..., None] * tint(light.sky[0])
    for card in light.cards:
        aside = np.degrees((round_ - math.radians(card.side) + math.pi) % (2 * math.pi) - math.pi)
        above_ = np.degrees(up) - card.up
        # Bright along its middle and fading to its edges, as a lamp behind cloth does.
        body = np.clip(1.25 - (np.abs(aside) / (card.wide / 2)) ** 2.5, 0, 1) * np.clip(1.25 - (np.abs(above_) / (card.high / 2)) ** 2.5, 0, 1)
        room = room + (body[..., None] * card.power) * tint(card.warm)
    image = rig.make("images", "room", 2 * rows, rows, float_buffer=True)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set(np.dstack([room, np.ones((rows, 2 * rows))]).astype(np.float32).ravel())
    image.pack()
    falls = (room * (np.maximum(np.sin(up), 0) * np.cos(up))[..., None]).sum((0, 1)) * (math.pi / rows) ** 2 / math.pi
    return image, falls
