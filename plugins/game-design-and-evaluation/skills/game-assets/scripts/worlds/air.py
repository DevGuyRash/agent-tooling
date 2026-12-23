"""The light that belongs to a place, the sky it comes from, the air it goes through, and how the finished picture is developed."""
import math

import bpy
import numpy as np

from .nodes import AROUND, glowing, light
from .shape import block


def toward(round, up):
    """The direction to something that stands so many degrees round from the model's front toward its left, and so many degrees up."""
    a, e = math.radians(round), math.radians(up)
    return np.array([math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)])


def lamp(place, kind, power, colour, name="lamp", at=(0, 0, 0), to=None, turn=None, group=None, **settings):
    """A lamp of its own. colour: '#ffd0a0', amounts of light, or how hot in kelvin. to: what it's aimed at."""
    data = place.keep(bpy.data.lights.new(name, kind))
    data.color = glowing(colour) if isinstance(colour, (int, float)) else light(colour)
    # Lengths and the power count in the place's own metres. Blender lets an area grow with what the lamp hangs on, but not how soft the other lamps are, nor how strong any of them is.
    data.energy = power if kind == "SUN" else power * place.unit**2
    for key, value in settings.items():
        setattr(data, key, value * place.unit if key == "shadow_soft_size" else value)
    ob = place.stand(bpy.data.objects.new(name, data), group=group, at=at, turn=turn)
    if to is not None:
        from mathutils import Vector

        ob.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    return ob


def on_model(place, round, up, much, colour, wide=1.2, far=2.6, spares=(), name="light on the model"):
    """What the place itself throws on the model: the fire beyond it, a bright wall beside it, or what the ground gives back. It comes from so many degrees round and up, as strong as a
    sun of that power, and is softer than one: wide and far say how large it is and how far off, in sizes of the model. spares: what it neither lights nor shines in, as the water that
    the model stands on. By this the model looks as if it stood there. Colours that are pure would leave most paint black."""
    away = far * place.size
    at = place.middle + toward(round, up) * away
    at[2] = max(at[2], 0.04 * place.size)
    ob = lamp(place, "AREA", much * math.pi * away**2, colour, name, at=at, to=place.middle, shape="DISK", size=wide * place.size)
    ob.visible_camera = False
    return spared(place, ob, spares)


def spared(place, ob, things):
    """Keeps a lamp's light off some things, and its shine out of them."""
    if things and hasattr(ob, "light_linking"):
        kept = place.keep(bpy.data.collections.new(f"{place.name} spared by {ob.name}"))
        for thing in things:
            kept.objects.link(thing)
        for one in kept.collection_objects:
            one.light_linking.link_state = "EXCLUDE"
        ob.light_linking.receiver_collection = kept
    return ob


def only(place, ob, things):
    """Keeps a lamp's light to some things, so that nothing else is any brighter for it."""
    if hasattr(ob, "light_linking"):
        lit = place.keep(bpy.data.collections.new(f"{place.name} lit by {ob.name}"))
        for thing in things:
            lit.objects.link(thing)
        ob.light_linking.receiver_collection = lit
    return ob


def sun(place, round, up, power, colour=5600, soft=0.5, name="sun"):
    """The sun or the moon. round, up: where it stands, in degrees. soft: how many degrees across it is, which is how soft its shadows are."""
    return lamp(place, "SUN", power, colour, name, turn=(math.radians(90 - up), 0, math.radians(round)), angle=math.radians(soft))


def sky(place, draw, fill=1.0):
    """What's all around. draw(t, way) gives the colour in a direction, which has z up. fill: how much stronger it lights the place than it looks."""

    def world(t):
        way = t.node("ShaderNodeVectorRotate", {"Vector": t.node("ShaderNodeTexCoord")["Generated"], "Angle": -place.turn}, rotation_type="Z_AXIS")[0]
        colour = draw(t, way)
        strength = 1.0 if fill == 1 else t.mix(t.ray("Is Camera Ray"), fill, 1.0)
        return t.node("ShaderNodeBackground", {"Color": colour, "Strength": strength})[0]

    made = place.keep(bpy.data.worlds.new(place.name))
    place.write(made, world, "ShaderNodeOutputWorld")
    if hasattr(made, "sun_threshold"):
        made.sun_threshold = 0  # EEVEE would add a sun of its own from the bright spots
    place.scene.world = made
    return made


def daylight(t, way, round, up, dust=1.0, air=1.0, ozone=1.0, high=0.0):
    """The colour of a clear sky with the sun at that place in it, as sunlight makes it on its way through the air. The sun itself isn't drawn."""
    kinds = t.tree.nodes.new("ShaderNodeTexSky")
    names = [item.identifier for item in kinds.bl_rna.properties["sky_type"].enum_items]
    kinds.sky_type = next(name for name in ("MULTIPLE_SCATTERING", "SINGLE_SCATTERING", "NISHITA") if name in names)
    kinds.sun_disc = False
    kinds.sun_elevation, kinds.sun_rotation = math.radians(up), math.radians(180 - round)
    kinds.altitude = high
    for name, value in (("air_density", air), ("ozone_density", ozone), ("aerosol_density", dust), ("dust_density", dust)):
        if hasattr(kinds, name):
            setattr(kinds, name, value)
    t.plug(kinds.inputs[0], t.vec(way.x, way.y, t.max(way.z, 0.004)))  # under the horizon it would be black
    from .nodes import Wire

    return Wire(t, kinds.outputs[0])


def stars(t, way, many=260, bright=1.0, dot=0.12, rare=14):
    """Stars of many sizes and a few colours. many: how many of them along a radian of the sky. dot: how large one may be, as a share of the room each has. rare: how few are bright."""
    far = t.cells(way, 1 / many)
    which = t.cells(way, 1 / many, what="Color")
    size = which.x ** rare
    twinkle = 1 + 0.35 * t.sin(t.circling(t.place.times(3)) + which.y * AROUND * 8)
    return t.mix(which.z, (0.75, 0.85, 1.0), (1.0, 0.9, 0.75)) * (t.step(far, dot, 0.0) * size * twinkle * bright)


def deep_space(t, way, off_band, crowd=1.0):
    """Stars beyond counting, and the band where most of them are, with its dark lanes. off_band: the direction square to that band. crowd: how bright the stars are beside its clouds."""
    dust = t.noise(way, .34, detail=10, rough=.62, warp=.25)
    off = t.dot(way, tuple(float(part) for part in off_band)) + (dust - .5) * .13
    river, core = 2.718 ** (-((off / .17) ** 2)), 2.718 ** (-((off / .062) ** 2))
    lanes = t.step(t.noise(way + 3, .13, detail=11, rough=.68, warp=.35) + core * .07, .50, .66) * river
    grain = t.noise(way + 7, .030, detail=9, rough=.74)  # stars too fine to be told apart
    warmth = t.step(t.noise(way + 11, .5, detail=3), .35, .65)
    milk = t.mix(warmth, (.36, .50, 1.0), (1.0, .66, .46)) * ((river * .22 + core * .62) * (.25 + t.step(grain, .30, .78) * 1.5) * (1 - lanes * .90))
    rose = t.vec(1.0, .20, .30) * (t.step(t.noise(way + 19, .075, detail=7, rough=.6), .62, .80) * core * (1 - lanes) * .8)
    fine = stars(t, way, many=640, bright=1.1, dot=.27, rare=5) * (.10 + river * 1.5) + stars(t, way + (.3, .1, .2), many=330, bright=4.2, dot=.15) * (.7 + river * 1.6) + stars(t, way + (.7, .4, .1), many=110, bright=16.0, dot=.075, rare=18)
    return fine * ((1 - lanes * .8) * crowd) + (milk + rose) * .125 + t.vec(.0010, .0018, .0050)


def air(place, draw, size, at=(0, 0, 0), name="air"):
    """A box of air with something in it. draw(t) gives what t.haze() gives. size: its three sides, and at: the middle of its floor."""
    box = block(size).moved((at[0], at[1], at[2] + size[2] / 2))

    def haze(t):
        return {"Volume": draw(t)}

    haze.__name__ = name
    ob = place.thing(box, haze, name=name, smooth=False, airy=True)
    ob.display_type = "WIRE"
    return ob


def develop(place, exposure=0.0, look="AgX - Medium High Contrast", bloom=0.0, over=1.0, wide=0.6, dark_corners=0.0):
    """How the picture is developed. exposure: in stops. look: one of AgX's, or another way of Blender's to turn light into colours, as "Khronos PBR Neutral", which keeps bright ones bright.
    bloom: how much what's brighter than `over` spills over its edges. dark_corners: how much darker they are."""
    view = place.scene.view_settings
    view.view_transform = "AgX" if look.startswith("AgX") else look
    view.look, view.exposure, view.gamma = look if look.startswith("AgX") else "None", exposure, 1.0
    if bloom or dark_corners:
        _finish(place, bloom, over / 2**exposure, wide, dark_corners)


def _finish(place, bloom, over, wide, dark_corners):
    scene = place.scene
    old = not hasattr(scene, "compositing_node_group")  # before Blender 5 every scene had one tree of its own
    if old:
        had = scene.use_nodes
        scene.use_nodes = True  # which is what makes the tree
        tree = scene.node_tree
        tree.nodes.clear()
        place.before.setdefault("undo", []).extend([tree.nodes.clear, lambda: setattr(scene, "use_nodes", had)])
    else:
        tree = place.keep(bpy.data.node_groups.new(f"{place.name} finish", "CompositorNodeTree"))
        tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        had = scene.compositing_node_group
        scene.compositing_node_group = tree
        place.before.setdefault("undo", []).append(lambda: setattr(scene, "compositing_node_group", had))
    # Blender 5 has the graphics do this unless it's told otherwise, and ends without a word where there are none, as on a server.
    for name, value in ("use_compositing", True), ("compositor_device", "CPU"):
        if hasattr(scene.render, name):
            place.before["undo"].append(lambda name=name, had=getattr(scene.render, name): setattr(scene.render, name, had))
            setattr(scene.render, name, value)
    link, new = tree.links.new, tree.nodes.new

    def given(node, name, value):
        """Since Blender 5 a node's choices are sockets like the rest, and before that some were settings."""
        found = next((s for s in node.inputs if s.name == name or s.identifier == name), None)
        if found is not None:
            found.default_value = value
        else:
            setattr(node, {"Type": "glare_type", "Quality": "quality"}[name], value.upper().replace(" ", "_"))

    layers = new("CompositorNodeRLayers")
    layers.scene = scene
    picture = layers.outputs["Image"]
    if bloom:
        glare = new("CompositorNodeGlare")
        for name, value in (("Type", "Bloom"), ("Quality", "High"), ("Highlights Threshold", over), ("Highlights Smoothness", 0.4), ("Strength", bloom), ("Size", wide), ("Saturation", 1.0)):
            given(glare, name, value)
        link(picture, glare.inputs["Image"])
        picture = glare.outputs["Image"]
    if dark_corners:
        oval, soft, share, mix = new("CompositorNodeEllipseMask"), new("CompositorNodeBlur"), new("ShaderNodeMath"), new("ShaderNodeMix")
        for size in [s for s in oval.inputs if s.name == "Size"]:
            size.default_value = (1.05, 1.05)
        soft_size = next((s for s in soft.inputs if s.name == "Size"), None)
        if soft_size is not None and soft_size.type == "VECTOR":
            soft_size.default_value = (300, 300)
        share.operation = "MULTIPLY_ADD"
        share.inputs[1].default_value, share.inputs[2].default_value = dark_corners, 1 - dark_corners
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs[0].default_value = 1.0
        link(oval.outputs[0], soft.inputs[0])
        link(soft.outputs[0], share.inputs[0])
        link(picture, mix.inputs[6])
        link(share.outputs[0], mix.inputs[7])
        picture = mix.outputs[2]
    link(picture, new("CompositorNodeComposite" if old else "NodeGroupOutput").inputs[0])
