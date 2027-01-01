"""Temporary studio and a labelled PNG assembled from Blender renders."""

import colorsys
import ctypes
import json
import math
import os
from pathlib import Path
import sys

import bpy
from mathutils import Euler, Vector
import numpy as np

from looks.colour import in_light, on_screen, written
from looks.survey import plates
from looks.survey.plates import Plate
import measure
from measure import Problem
import picture
import wants
from rigs import stills

PERSON = 1.75
BACKDROP = (0.16, 0.17, 0.185)  # linear light
CLAY = (0.6, 0.57, 0.53)
NIGHT = (0.012, 0.016, 0.03)
NIGHT_SKY = written(on_screen(NIGHT))  # the same as a screen shows it
SKY = (0.3, 0.33, 0.38, 1)
SIDES = (
    ("Front", 0, 0),
    ("Front-left", 40, 20),
    ("Left", 90, 0),
    ("Back", 180, 0),
    ("Back-right", 220, 20),
    ("Right", 270, 0),
    ("Top", 0, 90),
    ("Under", 25, -50),
)
TURNS = ("Front", 0), ("Front-left", 45), ("Left", 90), ("Back-left", 135), ("Back", 180), ("Back-right", 225), ("Right", 270), ("Front-right", 315)
ABOVE = ("Front-left", 40, 20), ("Back-right", 220, 20), ("Top", 0, 90), ("Under", 25, -50)  # what no level view shows
CORNERS = (("Front-right", 320, 20), ("Back-left", 140, 20))
# Together these see nearly every surface squarely enough to paint it.
AROUND = (30, 25), (120, 15), (210, 25), (300, 15)
SHEETS = (2, 768, 512), (4, 384, 1024), (2, 512, 512)  # how many side by side, and how large each is


def auto_engine(work):
    """Don't even start a graphics context on Linux hosts without device access, or without the library that Blender opens one with, or under Windows without a card. It would end there and then."""
    if sys.platform.startswith("linux") and not (
        any(
            os.access(node, os.R_OK | os.W_OK)
            for pattern in ("dri/renderD*", "nvidia[0-9]*")
            for node in Path("/dev").glob(pattern)
        )
        and _is_there("libEGL.so.1")
    ):
        return "cpu"
    if sys.platform == "win32" and not _has_card():
        return "cpu"
    # EEVEE needs this context anyway. A device node alone can still give software graphics.
    marker = work / "gpu"
    marker.touch()
    try:
        import gpu

        gpu.init()
        if gpu.platform.device_type_get() in {"NVIDIA", "AMD", "INTEL", "APPLE", "QUALCOMM"}:
            return "eevee"
    except (ImportError, AttributeError, RuntimeError):
        pass
    marker.unlink()
    return "cpu"


def _has_card():
    """Whether Windows knows of a graphics card. Whatever it shows pictures with where there's none is called Microsoft's."""

    class Device(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_uint32), ("name", ctypes.c_wchar * 32), ("called", ctypes.c_wchar * 128), ("state", ctypes.c_uint32), ("id", ctypes.c_wchar * 128), ("key", ctypes.c_wchar * 128)]

    device, k = Device(cb=ctypes.sizeof(Device)), 0
    while ctypes.windll.user32.EnumDisplayDevicesW(None, k, ctypes.byref(device), 0):
        if device.called and not device.called.startswith("Microsoft"):
            return True
        k += 1
    return False


def _is_there(library):
    try:
        ctypes.CDLL(library)
    except OSError:
        return False
    return True


def graphics(scene, samples):
    """Draw with the graphics card. Its renderer went by another name before Blender 5."""
    scene.render.engine = "BLENDER_EEVEE" if bpy.app.version >= (5, 0) else "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = samples


RECOATED = ("flat", "clay", "depth", "pieces")  # looks that swap what each surface is made of and keep its cut-outs. The rest put one material on everything
SPARE = 2.08  # how much a picture shows from left to right, for each unit of its radius
FLOOR = 0.6  # how light the floor is beside the backdrop
FAR, NEAR_FAR = "how far", "near and far"  # the two nodes of a depth coat that the studio sets


class Studio:
    """A camera and a light that turn together, so every side is lit alike and two pictures can be compared."""

    def __init__(self, scratch, reach, args, notes):
        self.notes = notes
        self.fallback = args.engine == "cycles" and bpy.context.scene.cycles.device == "CPU"
        self.width = args.width
        self.scale = 1 / measure.unit()
        # clear: pictures come without a backdrop, each dot with how much of it is covered, for a page that stands them on a ground of its own. person: the colour of the figure for scale.
        # behind: the colour of the backdrop as a screen shows it.
        self.clear, self.person_colour, self.behind = getattr(args, "clear", False), getattr(args, "person", None), getattr(args, "behind", None)
        style = args.style
        night = self.night = style == "night"
        self.scratch, self.reach = scratch, reach * 2  # Always outside the model, however close the view.
        scene = self.scene = bpy.context.scene
        self.own = scene.camera or next((ob for ob in scene.objects if ob.type == "CAMERA"), None)
        self.shape = scene.render.resolution_x, scene.render.resolution_y
        if self.own and "look shape" in self.own.data:
            self.shape = self.own.data["look shape"]
        lamps = [ob for ob in scene.objects if ob.type == "LIGHT"]
        # Through its own camera a scene shows in its own light, if it brings any.
        own = args.view in ("camera", "there") and style == "color" and not args.to_paint
        self.lit = night or (own and any(not ob.hide_render for ob in lamps))
        for ob in lamps:
            ob.hide_render |= not (args.stand or self.lit)
        if self.lit:
            for lamp in {ob.data for ob in lamps}:
                lamp.energy *= math.pi  # Godot and Unity show the same lamp this much brighter than Blender does.
                if lamp.use_custom_distance:
                    fade_at_reach(lamp)
        self.eye = self.place(bpy.data.objects.new("look eye", bpy.data.cameras.new("look eye")))
        scene.camera = self.eye
        self.sun = self.place(bpy.data.objects.new("look sun", bpy.data.lights.new("look sun", "SUN")))
        self.sun.data.energy, self.sun.data.angle = 2.2 if style == "clay" or self.lit else 1.3, 0.15
        self.sun.hide_render = self.lit
        render = scene.render
        scene.timeline_markers.clear()
        for layer in scene.view_layers:
            layer.use = layer == bpy.context.view_layer
        bpy.context.view_layer.material_override = None
        render.use_multiview = render.use_motion_blur = render.use_freestyle = False
        if args.engine == "eevee":
            graphics(scene, 24)
        else:
            # Cycles needs only a processor, so it also works on servers and in sandboxes.
            render.engine = "CYCLES"
            if args.engine == "cpu":
                scene.cycles.device, scene.cycles.denoising_use_gpu = "CPU", False
            scene.cycles.samples = 32 if self.lit else 5
            scene.cycles.use_denoising = style in ("color", "clay", "night")
            scene.cycles.denoising_prefilter = scene.cycles.denoising_quality = "FAST"  # looks the same here, in half the time
            scene.cycles.time_limit = 0
            scene.cycles.use_adaptive_sampling = False
            scene.cycles.max_bounces = 4
            scene.cycles.use_animated_seed = False
            render.use_persistent_data = True
            if self.lit:
                for material in bpy.data.materials:
                    keep_glow_in(material)
        from gde import look

        look.pictures(scene)
        render.use_compositing = render.use_sequencer = False
        render.film_transparent = self.clear
        render.resolution_percentage, render.pixel_aspect_x, render.pixel_aspect_y = 100, 1, 1
        picture = render.image_settings
        picture.file_format, picture.color_mode, picture.color_depth = "PNG", "RGBA", "8"
        picture.color_management = "FOLLOW_SCENE"
        view = scene.view_settings
        try:
            view.view_transform = "Khronos PBR Neutral"  # Shows base colors as painted.
        except TypeError:
            view.view_transform = "Standard"
        view.look, view.exposure, view.gamma = "None", 0, 1
        render.use_stamp = False
        self.fixed = stills.fixed()
        self.light_world(style)
        if style in ("flat", "night"):
            view.view_transform = "Standard"
        if style == "flat":
            view.use_curve_mapping = False
            render.dither_intensity = 0
        kept = style in ("color", "night", *RECOATED)  # the others put one material on everything
        self.far, self.deep = [], None  # the depth look: what turns distance into colour, and how far either side of the middle near and far lie
        if style not in ("color", "night"):
            # Override only the subject. Scene-wide overrides also repaint our scale references.
            override = bpy.data.materials.new("unpainted") if kept else plain_material(style)
            cover(override, all_of_it=not kept)
        if kept:
            for material in bpy.data.materials:
                if not material.users:
                    continue
                if style in RECOATED:
                    recoat(material, style)
                if material.node_tree and material.use_backface_culling:
                    hide_backs(material)
        if style == "depth":
            near, far = ((*in_light(c), 1) for c in getattr(args, "near_far", ("#f2f2f2", "#3a3a3a")))
            for material in bpy.data.materials:
                if material.node_tree and FAR in material.node_tree.nodes:
                    self.far.append(material.node_tree.nodes[FAR])
                    mix = material.node_tree.nodes[NEAR_FAR]
                    mix.inputs["Color1"].default_value, mix.inputs["Color2"].default_value = near, far
        if style == "pieces":
            # Colours a golden step apart round the wheel, in the order of their names, which keeps neighbours well apart however many
            # there are. Only pieces that show count, and not the ground and the person that a studio before this one put away.
            pieces = sorted((ob for ob in bpy.data.objects if ob.type in measure.SOLID and not ob.hide_render), key=lambda ob: ob.name)
            for i, ob in enumerate(pieces):
                ob.color = (*colorsys.hsv_to_rgb(i * 0.618034 % 1, 0.6, 0.9), 1)
        self.ground = self.extra(
            "look ground", [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [(0, 1, 2, 3)], tuple(FLOOR * c for c in in_light(self.behind)) if self.behind else (0.07, 0.075, 0.085)
        )
        self.person = None

    def place(self, ob):
        self.scene.collection.objects.link(ob)
        return ob

    def extra(self, name, points, faces, color):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(points, [], faces)
        mesh.materials.append(matte(name, color))
        ob = self.place(bpy.data.objects.new(name, mesh))
        ob.hide_render = True
        return ob

    def light_world(self, style):
        world = self.scene.world = bpy.data.worlds.new("look world")
        if hasattr(world, "sun_threshold"):
            world.sun_threshold = 0  # EEVEE would add a second sun from the bright spots in the picture below.
        if self.scene.render.engine == "CYCLES":
            # The light rotates for every tile. A small sampling map is sufficient here.
            world.cycles.sampling_method = "MANUAL"
            world.cycles.sample_map_resolution = 128
        if world.node_tree is None:
            world.use_nodes = True
        nodes, link = world.node_tree.nodes, world.node_tree.links.new
        nodes.clear()
        output, mix, path = (nodes.new("ShaderNode" + kind) for kind in ("OutputWorld", "MixShader", "LightPath"))
        light, backdrop = nodes.new("ShaderNodeBackground"), nodes.new("ShaderNodeBackground")
        self.backdrop = backdrop.inputs["Color"]
        self.backdrop.default_value = (*(NIGHT if self.night else self.comes_out(self.behind) if self.behind else BACKDROP), 1)
        link(path.outputs["Is Camera Ray"], mix.inputs[0])
        link(light.outputs[0], mix.inputs[1])
        link(backdrop.outputs[0], mix.inputs[2])
        link(mix.outputs[0], output.inputs["Surface"])
        self.turn = nodes.new("ShaderNodeMapping")
        link(nodes.new("ShaderNodeTexCoord").outputs["Generated"], self.turn.inputs["Vector"])
        if self.night:
            light.inputs["Color"].default_value = (*NIGHT, 1)
        elif self.lit:
            light.inputs["Color"].default_value = SKY
        else:
            surroundings = nodes.new("ShaderNodeTexEnvironment")
            surroundings.image = room()
            link(self.turn.outputs[0], surroundings.inputs[0])
            link(surroundings.outputs[0], light.inputs["Color"])
            if style == "clay":  # One lamp and a dim room, so every bump and hollow throws a shade that can still be looked into.
                light.inputs["Strength"].default_value = 0.4

    def shoot(self, center, radius, azimuth, elevation, pixels, before=None):
        return self.expose(*self.aim(center, radius, azimuth, elevation, pixels, before))

    def series(self, shots):
        """Views with the same lighting and subject. Only those with the same dimensions can share a render graph."""
        if not self.fixed:
            return [self.shoot(*shot) for shot in shots]
        groups, taken = {}, [None] * len(shots)
        for i, shot in enumerate(shots):
            size = shot[4]
            groups.setdefault(tuple(size) if isinstance(size, list) else (size, size), []).append(i)
        for (width, height), indices in groups.items():
            def pose(i):
                turn, _ = self.aim(*shots[indices[i]])
                self.light(turn)

            tiles = self.batch(width, height, len(indices), pose)
            for k, i in enumerate(indices):
                taken[i] = tiles[k] if tiles else self.shoot(*shots[i])
        return taken

    def batch(self, width, height, count, pose):
        if not self.fixed or count < 2:
            return []
        paths = [self.scratch / f"view-{i}.png" for i in range(count)]
        self.scene.render.resolution_x, self.scene.render.resolution_y = width, height
        if not stills.series(paths, pose, self.notes):
            return []
        tiles = [self.read(path, width, height) for path in paths]
        for path in paths:
            path.unlink()
        return tiles

    def aim(self, center, radius, azimuth, elevation, pixels, before=None):
        """One picture centered on a point, as rows of color from the top down. radius: half of how much it shows from left to right. pixels: how large it is, one number for a square.
        before: nothing that stands further than this before the middle is in it."""
        eye, lens = self.eye, self.eye.data
        turn = math.radians(azimuth)
        eye.rotation_euler = (math.radians(90 - elevation), 0, turn)
        away = (self.reach + radius) * self.scale
        lens.type, lens.sensor_fit, lens.ortho_scale = "ORTHO", "HORIZONTAL", radius * SPARE * self.scale
        lens.clip_start, lens.clip_end = away * 1e-3 if before is None else max(away * 1e-3, away - before * self.scale), away * 100
        eye.location = Vector(center) * self.scale + eye.rotation_euler.to_matrix() @ Vector((0, 0, away))
        half = (self.deep or radius) * self.scale
        for far in self.far:
            far.inputs["From Min"].default_value, far.inputs["From Max"].default_value = away - half, away + half
        return turn, pixels

    def shoot_again(self, camera):
        """The view a guide was drawn from."""
        eye, lens = self.eye, self.eye.data
        eye.location = Vector(camera["position_m"]) * self.scale
        eye.rotation_euler = [math.radians(angle) for angle in camera["rotation_deg"]]
        if "angle_deg" in camera:
            lens.type, lens.angle = "PERSP", math.radians(camera["angle_deg"])
        else:
            lens.type, lens.ortho_scale = "ORTHO", camera["ortho_width_m"] * self.scale
        lens.clip_start, lens.clip_end = [v * self.scale for v in camera["clip_m"]]
        return self.expose(eye.rotation_euler.z, self.width)

    def through_camera(self, square):
        """What the file's own camera sees, in the shape of picture it was made for or with more on its short sides."""
        if self.own is None:
            raise Problem("this file has no camera. Put one where the picture was taken from, or name a side")
        eye, lens = self.eye, self.own.data
        if not isinstance(lens, bpy.types.Camera) or lens.type not in ("PERSP", "ORTHO"):
            raise Problem("--view camera needs a perspective or an orthographic camera")
        eye.data = lens
        eye.location, turned, _ = self.own.matrix_world.decompose()
        eye.rotation_euler = turned.to_euler()
        scale = self.width / max(self.shape)
        shape = [max(1, round(side * scale)) for side in self.shape]
        if square:
            # Whichever side is longer keeps what it shows.
            frame = eye.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=shape[0], y=shape[1])
            half = 1 / min(frame[0][0], frame[1][1])
            lens.sensor_fit, lens.shift_x, lens.shift_y = "HORIZONTAL", 0, 0
            if lens.type == "PERSP":
                lens.angle = 2 * math.atan(half)
            else:
                lens.ortho_scale = 2 * half
            shape = self.width
        return self.expose(eye.rotation_euler.z, shape)

    def look_from(self, spot, rotation, pixels):
        return self.expose(self.facing(spot, rotation), pixels)

    def facing(self, spot, rotation):
        eye, lens = self.eye, self.eye.data
        eye.location, eye.rotation_euler = Vector(spot) * self.scale, rotation
        lens.type, lens.angle = "PERSP", math.radians(75)
        lens.clip_start, lens.clip_end = 0.05 * self.scale, 1e5 * self.scale
        return eye.rotation_euler.z

    def light(self, turn):
        self.sun.rotation_euler = (math.radians(48), 0, turn - math.radians(35))
        self.turn.inputs["Rotation"].default_value = (0, 0, -turn)

    def expose(self, turn, pixels):
        render = self.scene.render
        width, height = pixels if isinstance(pixels, list) else (pixels, pixels)
        self.light(turn)
        render.resolution_x, render.resolution_y = width, height
        if render.engine == "CYCLES" and not self.ground.hide_render:
            self.scene.cycles.use_denoising = True
        render.filepath = str(Path(self.scratch, "tile.png"))
        path = Path(render.filepath)
        path.unlink(missing_ok=True)
        from rigs.taking import take

        try:
            warning = "view: no usable graphics card, drawing on the processor"
            if self.fallback and warning not in self.notes:
                self.notes.append(warning)
            note = take()
            if note and note not in self.notes:
                self.notes.append(note)
        except RuntimeError as error:
            if (self.scratch / "gpu").exists() and (render.engine != "CYCLES" or self.scene.cycles.device != "CPU"):
                raise RuntimeError("graphics render cancelled")  # retry with the next renderer
            raise Problem(f"render cancelled: {error}") from error
        return self.read(render.filepath, width, height)

    @staticmethod
    def read(path, width, height):
        image = bpy.data.images.load(str(path))
        colors = np.empty(width * height * 4, np.float32)
        image.pixels.foreach_get(colors)
        bpy.data.images.remove(image)
        return colors.reshape(height, width, 4)[::-1].copy()

    def stand_person(self, x, y, floor):
        if self.person is None:
            self.person = make_person(self)
        self.person.scale = (self.scale,) * 3
        self.person.location = Vector((x, y, floor)) * self.scale

    def comes_out(self, colour):
        """The light that is this colour on a screen. Khronos PBR Neutral takes a little off everything, which would leave a dark one nearly black."""
        light = np.array(in_light(colour))
        if self.scene.view_settings.view_transform != "Khronos PBR Neutral":
            return tuple(light)
        least = light.min()
        return tuple(light + (0.04 if least >= 0.04 else math.sqrt(least / 6.25) - least))

    def stand_before(self, colour):
        """Another backdrop, with a floor that goes with it. colour: as a screen shows it."""
        light = self.comes_out(colour)
        self.backdrop.default_value = (*light, 1)
        for node in self.ground.data.materials[0].node_tree.nodes:
            if node.type == "BSDF_DIFFUSE":
                node.inputs["Color"].default_value = (*(FLOOR * c for c in light), 1)

    def set_ground(self, center, floor, radius):
        self.ground.location = Vector((center[0], center[1], floor - radius * 1e-3)) * self.scale
        self.ground.scale = (radius * 80 * self.scale,) * 3


def room(rows=128):
    """A grey room with big lamps and dark between them. Colours show as they are, and metal has something to reflect."""
    up, round_ = np.mgrid[0 : rows, 0 : 2 * rows] + 0.5
    up, round_ = (up / rows - 0.5) * math.pi, (round_ / rows - 1) * math.pi
    toward = np.stack([-np.cos(up) * np.cos(round_), np.cos(up) * np.sin(round_), np.sin(up)], 2)
    height = toward[..., 2]
    light = 0.28 + 0.5 * np.clip(height, 0, 1) + 0.3 * np.exp(-((height - 0.05) / 0.12) ** 2)
    for spot, size, bright in (((-0.7, -0.5, 0.65), 0.6, 2.6), ((0.95, -0.15, 0.3), 0.3, 2.2), ((-0.5, 0.8, 0.35), 0.35, 2.2)):
        near = toward @ (np.array(spot) / np.linalg.norm(spot))
        light += bright * np.clip((near - math.cos(size * 1.3)) / (math.cos(size) - math.cos(size * 1.3)), 0, 1)
    image = bpy.data.images.new("look room", 2 * rows, rows, float_buffer=True)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set(np.dstack([light] * 3 + [np.ones_like(light)]).astype(np.float32).ravel())
    image.pack()
    return image


def wire_up(material):
    """Older Blender versions can create materials without a node tree."""
    if material.node_tree is None:
        material.use_nodes = True


def matte(name, color):
    """Keep specular glare off clay, ground and scale figure."""
    material = bpy.data.materials.new(name)
    wire_up(material)
    nodes = material.node_tree.nodes
    diffuse = nodes.new("ShaderNodeBsdfDiffuse")
    diffuse.inputs["Color"].default_value = (*color, 1)
    output = next(node for node in nodes if node.type == "OUTPUT_MATERIAL")
    material.node_tree.links.new(diffuse.outputs[0], output.inputs["Surface"])
    return material


def surface_output(material):
    """A material can have separate outputs for Cycles and EEVEE."""
    target = "CYCLES" if bpy.context.scene.render.engine == "CYCLES" else "EEVEE"
    return material.node_tree.get_output_node(target)


def cover(material, all_of_it=False):
    """Give a material to whatever has none, or to everything."""
    for obj in bpy.data.objects:
        if obj.type not in measure.SOLID:
            continue
        if not obj.material_slots:
            obj.data.materials.append(material)
        for slot in obj.material_slots:
            if all_of_it or not slot.material:
                slot.material = material


def recoat(material, style):
    """Swap what a surface is made of, for its own colour without any light, grey clay, clay with the lines of its mesh, or a coat that tells its depth or its piece,
    and keep its cut-outs and, on clay, its relief. Gives what takes it off again."""
    had_nodes = material.node_tree is not None
    wire_up(material)
    nodes, link = material.node_tree.nodes, material.node_tree.links.new
    output = surface_output(material)
    if output is None:
        return lambda: None
    target = output.inputs["Surface"]
    shader = target.links[0].from_node if had_nodes and target.is_linked else None
    while shader and shader.type == "MIX_SHADER":
        # Half of it may only be there to let something through, as on a cut-out, an ink shell or a glTF surface without light.
        halves = [half for half in shader.inputs[1:] if half.is_linked and half.links[0].from_node.type != "BSDF_TRANSPARENT"]
        if len(halves) != 1:
            break
        target, shader = halves[0], halves[0].links[0].from_node
    alpha = shader.inputs.get("Alpha") if shader else None
    if style in ("clay", "mesh"):
        coat = nodes.new("ShaderNodeBsdfDiffuse")
        coat.inputs["Color"].default_value = (*CLAY, 1)
        if style == "mesh":
            link(mesh_lines(nodes, link, CLAY), coat.inputs["Color"])
        relief = shader.inputs.get("Normal") if shader else None
        if relief and relief.is_linked:
            link(relief.links[0].from_socket, coat.inputs["Normal"])
        seen = alpha and alpha.is_linked  # glass is as solid as the rest, a leaf cut out of a picture isn't
    else:
        if style == "flat":
            coat = nodes.new("ShaderNodeEmission")
            own_colour(material, shader, coat.inputs["Color"])
        else:
            coat = telling(nodes, link, style)
        seen = alpha and (alpha.is_linked or alpha.default_value < 1)
    if seen:
        mix = nodes.new("ShaderNodeMixShader")
        if alpha.is_linked:
            link(alpha.links[0].from_socket, mix.inputs[0])
        else:
            mix.inputs[0].default_value = alpha.default_value
        link(nodes.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
        link(coat.outputs[0], mix.inputs[2])
        coat = mix
    was = target.links[0].from_socket if target.is_linked else None
    worn = link(coat.outputs[0], target)
    return lambda: link(was, target) if was else material.node_tree.links.remove(worn)


def stretch(near, far):
    """Have every depth coat in the file go from black to white between two distances from the camera."""
    for material in bpy.data.materials:
        if material.node_tree and FAR in material.node_tree.nodes:
            ends, mix = material.node_tree.nodes[FAR], material.node_tree.nodes[NEAR_FAR]
            ends.inputs["From Min"].default_value, ends.inputs["From Max"].default_value = near, far
            mix.inputs["Color1"].default_value, mix.inputs["Color2"].default_value = (0, 0, 0, 1), (1, 1, 1, 1)


def own_colour(material, shader, into):
    """Lead the base colour of a shader somewhere else, or the glow of a thing that has no other."""
    if not shader or shader.type not in ("BSDF_PRINCIPLED", "BSDF_DIFFUSE", "EMISSION"):
        into.default_value = material.diffuse_color
        return
    color = shader.inputs["Base Color" if shader.type == "BSDF_PRINCIPLED" else "Color"]
    glow, strength = (shader.inputs.get("Emission " + name) for name in ("Color", "Strength"))
    if strength and (strength.is_linked or strength.default_value) and not color.is_linked:
        if max(color.default_value[:3]) < 0.01:
            color = glow  # A painted sky or a screen. All its colour is light of its own.
    if color.is_linked:
        material.node_tree.links.new(color.links[0].from_socket, into)
    else:
        into.default_value = color.default_value


def mesh_lines(nodes, link, under):
    """The lines of the mesh, dark on a colour."""
    lines, mix = nodes.new("ShaderNodeWireframe"), nodes.new("ShaderNodeMixRGB")
    lines.use_pixel_size, lines.inputs["Size"].default_value = True, 1.1
    mix.inputs["Color1"].default_value, mix.inputs["Color2"].default_value = (*under, 1), (0.01, 0.02, 0.05, 1)
    link(lines.outputs[0], mix.inputs["Fac"])
    return mix.outputs[0]


def telling(nodes, link, style):
    """An unlit coat that tells one thing about a surface in colour, without shading or noisy reflections."""
    emission = nodes.new("ShaderNodeEmission")
    if style == "facing":
        side = nodes.new("ShaderNodeNewGeometry")
        mix = nodes.new("ShaderNodeMixRGB")
        mix.inputs["Color1"].default_value = (0.03, 0.65, 0.16, 1)
        mix.inputs["Color2"].default_value = (0.86, 0.05, 0.015, 1)
        link(side.outputs["Backfacing"], mix.inputs["Fac"])
        link(mix.outputs[0], emission.inputs["Color"])
    if style == "checker":
        grid = bpy.data.images.new("look grid", 1024, 1024)
        grid.generated_type = "COLOR_GRID"
        picture = nodes.new("ShaderNodeTexImage")
        picture.image = grid
        link(picture.outputs["Color"], emission.inputs["Color"])
    if style == "depth":
        # How far each point is from the camera, as a mix of two colours. The studio says, for every picture, where near and far lie.
        far, mix = nodes.new("ShaderNodeMapRange"), nodes.new("ShaderNodeMixRGB")
        far.name, mix.name, far.clamp = FAR, NEAR_FAR, True
        link(nodes.new("ShaderNodeCameraData").outputs["View Z Depth"], far.inputs["Value"])
        link(far.outputs["Result"], mix.inputs["Fac"])
        link(mix.outputs[0], emission.inputs["Color"])
    if style == "pieces":  # each separate piece in the colour the studio gave it
        link(nodes.new("ShaderNodeObjectInfo").outputs["Color"], emission.inputs["Color"])
    if style == "wire":
        link(mesh_lines(nodes, link, (0.6, 0.6, 0.6)), emission.inputs["Color"])
    return emission


def plain_material(style):
    """One material for everything, which shows a surface itself, also where its own material would cut it away."""
    material = bpy.data.materials.new("look " + style)
    wire_up(material)
    nodes, link = material.node_tree.nodes, material.node_tree.links.new
    link(telling(nodes, link, style).outputs[0], next(n for n in nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"])
    return material


def hide_backs(material):
    """Games skip the back of a one-sided surface. Blender can draw it, which would hide faces that point the wrong way."""
    nodes, link = material.node_tree.nodes, material.node_tree.links.new
    output = surface_output(material)
    if output is None or not output.inputs["Surface"].is_linked:
        return
    front = output.inputs["Surface"].links[0].from_socket
    side, path, both = (
        nodes.new("ShaderNodeNewGeometry"),
        nodes.new("ShaderNodeLightPath"),
        nodes.new("ShaderNodeMath"),
    )
    mix, clear = nodes.new("ShaderNodeMixShader"), nodes.new("ShaderNodeBsdfTransparent")
    both.operation = "MULTIPLY"
    link(side.outputs["Backfacing"], both.inputs[0])
    link(path.outputs["Is Camera Ray"], both.inputs[1])
    link(both.outputs[0], mix.inputs[0])
    link(front, mix.inputs[1])
    link(clear.outputs[0], mix.inputs[2])
    link(mix.outputs[0], output.inputs["Surface"])


def as_a_game(subject=None):
    """Leaves out what a game leaves out, before a picture is taken: the backs of one-sided surfaces, and the shade of an ink outline that's drawn as a shell around the
    model. Without this, a cartoon in its outline comes out black. Everything that takes pictures of a model calls it once, whatever is around the model by then.
    subject: the scene.Subject that's open, or nothing for whatever the scene holds now."""
    one_sided = [material for material in bpy.data.materials if material.users and material.node_tree and material.use_backface_culling]
    if not one_sided:
        return
    parts = subject.parts if subject else measure.collect()
    low, high = measure.bounds(parts)
    surface = subject.surface if subject else measure.Surface(parts, float(np.linalg.norm(high - low)))
    shells = set()
    for i, part in enumerate(parts):
        mine = surface.origin == i
        if mine.any() and surface.ink[mine].any():
            shells |= {material for material in part.materials if material and material.use_backface_culling}
    for material in one_sided:
        hide_backs(material)
        if material in shells:
            _let_light_by(material)


def _let_light_by(material):
    """A game lets its lamps shine through an outline that's drawn as a shell, a ray would stop at it."""
    nodes, link = material.node_tree.nodes, material.node_tree.links.new
    output = surface_output(material)
    if output is None or not output.inputs["Surface"].is_linked:
        return
    mix = nodes.new("ShaderNodeMixShader")
    link(nodes.new("ShaderNodeLightPath").outputs["Is Camera Ray"], mix.inputs[0])
    link(nodes.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
    link(output.inputs["Surface"].links[0].from_socket, mix.inputs[2])
    link(mix.outputs[0], output.inputs["Surface"])


def keep_glow_in(material):
    """In a game, what glows doesn't light what's around it. Show black to the rays that would carry its light."""
    output = surface_output(material) if material.node_tree else None
    if output is None or not output.inputs["Surface"].is_linked:
        return
    nodes, link = material.node_tree.nodes, material.node_tree.links.new
    mix = nodes.new("ShaderNodeMixShader")
    link(nodes.new("ShaderNodeLightPath").outputs["Is Diffuse Ray"], mix.inputs[0])
    link(output.inputs["Surface"].links[0].from_socket, mix.inputs[1])
    link(mix.outputs[0], output.inputs["Surface"])
    material.cycles.emission_sampling = "NONE"


def fade_at_reach(lamp):
    """Games fade a lamp to nothing at the reach its file gives it. Cycles would light on for ever."""
    if lamp.node_tree is None:
        lamp.use_nodes = True
    nodes, link = lamp.node_tree.nodes, lamp.node_tree.links.new
    nodes.clear()
    value = nodes.new("ShaderNodeLightPath").outputs["Ray Length"]
    for operation, first, second in (
        ("DIVIDE", None, lamp.cutoff_distance),
        ("POWER", None, 4),
        ("SUBTRACT", 1, None),
        ("POWER", None, 2),
    ):
        step = nodes.new("ShaderNodeMath")
        step.operation, step.use_clamp = operation, True
        for socket, number in zip(step.inputs, (first, second)):
            if number is None:
                link(value, socket)
            else:
                socket.default_value = number
        value = step.outputs[0]
    glow = nodes.new("ShaderNodeEmission")
    link(value, glow.inputs["Strength"])
    link(glow.outputs[0], nodes.new("ShaderNodeOutputLight").inputs["Surface"])


def make_person(studio):
    """A plain standing figure 1.75 m tall."""
    joints = {
        "hips": (0, 0, 0.95, 0.12),
        "chest": (0, 0, 1.30, 0.14),
        "neck": (0, 0, 1.48, 0.05),
        "head": (0, 0, 1.61, 0.09),
        "crown": (0, 0, 1.69, 0.06),
    }
    bones = [("hips", "chest"), ("chest", "neck"), ("neck", "head"), ("head", "crown")]
    for side, x in (("l", 1), ("r", -1)):
        limbs = {
            "shoulder": (0.19, 0, 1.40, 0.05),
            "elbow": (0.25, 0.02, 1.12, 0.04),
            "wrist": (0.27, -0.03, 0.86, 0.03),
            "hand": (0.275, -0.05, 0.76, 0.035),
            "hip": (0.09, 0, 0.86, 0.08),
            "knee": (0.10, 0, 0.48, 0.055),
            "ankle": (0.10, 0.01, 0.08, 0.04),
            "toe": (0.11, -0.16, 0.035, 0.035),
        }
        joints |= {side + name: (x * a, b, c, r) for name, (a, b, c, r) in limbs.items()}
        bones += [
            ("chest", side + "shoulder"),
            (side + "shoulder", side + "elbow"),
            (side + "elbow", side + "wrist"),
            (side + "wrist", side + "hand"),
            ("hips", side + "hip"),
            (side + "hip", side + "knee"),
            (side + "knee", side + "ankle"),
            (side + "ankle", side + "toe"),
        ]
    names = list(joints)
    shown = in_light(studio.person_colour) if studio.person_colour else (0.10, 0.15, 0.21)
    figure = studio.extra("look person", [], [], shown)
    figure.data.from_pydata(
        [joints[name][:3] for name in names], [(names.index(a), names.index(b)) for a, b in bones], []
    )
    skin = figure.modifiers.new("skin", "SKIN")
    skin.use_smooth_shade = True
    for name, vertex in zip(names, figure.data.skin_vertices[0].data):
        vertex.radius = (joints[name][3],) * 2
        vertex.use_root = name == "hips"
    figure.modifiers.new("smooth", "SUBSURF").render_levels = 2
    return figure


def frame(subject, near):
    if near is None:
        return (subject.low + subject.high) / 2, subject.size / 2
    return region(subject.parts, near, subject.size)


def region(parts, near, size):
    if isinstance(near, list):
        center = np.asarray(near[:3])
        radius = near[3] if len(near) == 4 else size * 0.06
        low, high = measure.bounds(parts)
        if np.linalg.norm(np.clip(center, low, high) - center) > radius:
            raise Problem("the --near sphere lies outside the model bounds, check the coordinates in metres")
        return center, radius
    points = measure.positions(parts, measure.select(parts, near))
    return fit_points(points, size)


def fit_points(points, size):
    low, high = points.min(0), points.max(0)
    return (low + high) / 2, max(float(np.linalg.norm(high - low)) * 0.575, size * 0.01)


def reference(path, crop):
    """The requested rectangle of a drawing in its original colours."""
    art = picture.artwork(path)
    h, w = art.shape[:2]
    x, y, width, height = crop or (0, 0, w, h)
    if not width or not height or x + width > w or y + height > h:
        raise Problem(f"--crop needs a nonempty rectangle inside the {w} x {h} picture")
    return art[y : y + height, x : x + width]


def shown(rgb):
    """Colours as a solid picture for a sheet."""
    return np.dstack([rgb, np.ones(rgb.shape[:2])]).astype(np.float32)


def scaled(rgb, width, height):
    if rgb.shape[:2] == (height, width):
        return rgb
    h, w = rgb.shape[:2]
    image = bpy.data.images.new("reference", w, h, float_buffer=True)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set(np.dstack([rgb, np.ones((h, w), np.float32)])[::-1].ravel())
    image.scale(width, height)
    data = np.empty(width * height * 4, np.float32)
    image.pixels.foreach_get(data)
    bpy.data.images.remove(image)
    return data.reshape(height, width, 4)[::-1, :, :3]


def put_over(art, model, locked):
    """A drawing at the size and place of the model. A saved view fixes both. Otherwise they share a box."""
    h, w = model.shape[:2]
    if locked:
        left, top, right, bottom = 0, 0, w, h
    else:
        x, y, x1, y1 = picture.box(~picture.paper(art))
        art = art[y:y1, x:x1]
        left, top, right, bottom = picture.box(~picture.paper(model))
    scale = min((right - left) / art.shape[1], (bottom - top) / art.shape[0])
    width, height = (max(1, round(side * scale)) for side in (art.shape[1], art.shape[0]))
    x, y = (left + right - width) // 2, (top + bottom - height) // 2
    whole = np.full((h, w, 3), np.median(picture.rim(art), 0), np.float32)
    whole[y : y + height, x : x + width] = scaled(art, width, height)
    return whole


def beside(art, model):
    """The drawing, the model, and the two laid over each other, cut to what they show."""
    bare = picture.paper(model)
    empty = [picture.paper(art, bare), bare]
    x, y, x1, y1 = picture.box(~(empty[0] & empty[1]), 0.02)
    light = [tile @ np.array([0.21, 0.72, 0.07], np.float32) for tile in (art, model)]
    light[0][empty[0]] = np.median(light[1][empty[1]]) if empty[1].any() else 0.5
    tiles = [tile[y:y1, x:x1] for tile in (art, model, np.stack([light[0], light[1], light[1]], 2))]
    h, w = tiles[0].shape[:2]
    across = min((1, 2, 3), key=lambda n: max(n * w, math.ceil(3 / n) * h))
    whole = np.full((math.ceil(3 / across) * (h + 4) - 4, across * (w + 4) - 4, 4), (0.05, 0.05, 0.05, 1), np.float32)
    for i, tile in enumerate(tiles):
        row, col = divmod(i, across)
        whole[row * (h + 4) :, col * (w + 4) :][:h, :w, :3] = tile
    return whole, (x, y, x1 - x, y1 - y)


def projected_bounds(points, az, el):
    """Centre and larger span in this camera's plane, in the units of the points."""
    rotation = np.array(Euler((math.radians(90 - el), 0, math.radians(az))).to_matrix())
    local = points @ rotation
    low, high = local.min(0), local.max(0)
    return rotation @ ((low + high) / 2), max((high - low)[:2])


def fit_view(subject, args, az, el):
    """Fit the projected selection in this particular camera."""
    if isinstance(args.near, list):
        return frame(subject, args.near)
    if args.near:
        points = measure.positions(subject.parts, measure.select(subject.parts, args.near))
    else:
        points = np.concatenate([p.points[np.unique(p.corners)] for p in subject.parts])
    centre, span = projected_bounds(points, az, el)
    radius = max(span / 2, subject.size * 0.001)
    # Leave space for changes in the drawing. An unrelated reference fits edge to edge.
    return centre, radius if args.beside else 1.15 * radius


def camera_record(studio, args):
    """World metres to zero-based pixel centres and distance from the camera plane."""
    eye, lens = studio.eye, studio.eye.data
    position = np.array(eye.matrix_world.translation) / studio.scale
    half = (studio.width - 1) / 2
    if lens.type == "PERSP":
        lens_m = dict(angle_deg=math.degrees(lens.angle))
        k = studio.width / 2 / math.tan(lens.angle / 2)
        flat, centre, divide = [[k, 0, -half], [0, -k, -half], [0, 0, -1]], 0, " Divide the first two by the third."
        told = "[column*depth_m,row*depth_m,depth_m]"
    else:
        lens_m = dict(ortho_width_m=lens.ortho_scale / studio.scale)
        k = studio.width / lens_m["ortho_width_m"]
        flat, centre, divide, told = np.diag([k, -k, -1]), half, "", "[column,row,depth_m]"
    axes = np.array(flat) @ np.array(eye.matrix_world.to_3x3()).T
    offset = np.array([centre, centre, 0]) - axes @ position
    return dict(
        side=args.view.lower(),
        style=args.style,
        clip=args.clip,
        seconds=args.time,
        ground=args.behind if studio.clear else None,
        width_px=studio.width,
        **lens_m,
        position_m=position.tolist(),
        rotation_deg=[math.degrees(angle) for angle in eye.rotation_euler],
        metres_per_blender_unit=1 / studio.scale,
        clip_m=[lens.clip_start / studio.scale, lens.clip_end / studio.scale],
        world_to_pixel=np.column_stack([axes, offset]).tolist(),
        convention=f"Multiply by [X,Y,Z,1] in Blender world metres for {told}.{divide} "
        "Pixel (0,0) is the top-left centre. Right and down are positive. Nearest visible depth wins.",
    )


def to_paint(studio, subject, args):
    """Photographs for a painter to go over, in even light, and what it takes to lay the paint back where it belongs."""
    eye, taken = studio.eye, []

    def remember(left, top, width, height):
        seen = np.array(eye.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=width, y=height))
        stands = np.array(eye.matrix_world.normalized())
        turned = np.linalg.inv(stands)
        clip = seen @ turned
        dots = [(clip[3] + clip[0]) * width / 2, (clip[3] - clip[1]) * height / 2, clip[3], -turned[2]]
        taken.append(
            dict(
                box=[left, top, width, height],
                to_dots=np.array(dots).tolist(),
                eye=stands[:3, 3].tolist(),
                toward=stands[:3, 2].tolist(),
                parallel=eye.data.type == "ORTHO",
            )
        )

    if args.view == "camera":
        whole = studio.through_camera(square=False)
        remember(0, 0, whole.shape[1], whole.shape[0])
    else:
        points = np.concatenate([p.points[np.unique(p.corners)] for p in subject.parts])
        shots = []
        for azimuth, elevation in AROUND:
            turn = np.array(Euler((math.radians(90 - elevation), 0, math.radians(azimuth))).to_matrix())
            local = points @ turn
            shots.append((azimuth, elevation, turn, local.min(0), local.max(0)))
        wide, tall = (max(high[i] - low[i] for *_, low, high in shots) * 1.06 for i in (0, 1))
        # However the sheet is cut up, the model should come out as large as it can.
        across, width, height = max(SHEETS, key=lambda s: min(s[1] / wide, s[2] / tall))
        dot = max(wide / width, tall / height)
        whole = np.empty((height * -(-len(shots) // across), width * across, 4), np.float32)

        def pose(i):
            azimuth, elevation, turn, low, high = shots[i]
            lens, away = eye.data, (studio.reach + subject.size) * studio.scale
            eye.rotation_euler = (math.radians(90 - elevation), 0, math.radians(azimuth))
            eye.location = Vector(turn @ ((low + high) / 2)) * studio.scale + Vector(turn[:, 2]) * away
            lens.type, lens.sensor_fit, lens.ortho_scale = "ORTHO", "HORIZONTAL", dot * width * studio.scale
            lens.clip_start, lens.clip_end = away * 1e-3, away * 100
            studio.light(math.radians(azimuth))

        tiles = studio.batch(width, height, len(shots), pose)
        for i, (azimuth, *_) in enumerate(shots):
            top, left = i // across * height, i % across * width
            pose(i)
            whole[top : top + height, left : left + width] = tiles[i] if tiles else studio.expose(math.radians(azimuth), [width, height])
            remember(left, top, width, height)
    (studio.scratch / "camera.json").write_text(json.dumps(dict(taken=taken)), encoding="ascii")
    return whole, ["Paint over this picture, keep every shape where it is, and hand the result to game.py --paint from the same folder"]


def single_view(studio, subject, args):
    """One picture, or with a drawing a comparison, and what to say about it."""
    sides, notes = {name.lower(): (az, el) for name, az, el in SIDES + CORNERS}, []
    if args.to_paint:
        return to_paint(studio, subject, args)
    side, locked = args.view.lower(), args.camera is not None
    guide = not args.beside and (side != "camera" or args.style == "flat")
    if locked:
        tile = studio.shoot_again(args.camera)
    elif side == "camera":
        tile = studio.through_camera(square=guide)
    elif args.stand:
        spot, _ = stand(studio, subject, args.stand)
        ahead = Vector(frame(subject, args.near)[0]) - Vector(spot)
        tile = studio.look_from(spot, ahead.to_track_quat("-Z", "Y").to_euler(), studio.width)
        notes.append(f"viewpoint: {measure.spot(spot)} m")
    elif side not in sides:
        raise Problem("--view needs a guide PNG, camera or one of " + ", ".join(sides))
    else:
        tile = studio.shoot(*fit_view(subject, args, *sides[side]), *sides[side], studio.width)
    if studio.clear:  # on what this very picture stands out from, which the guide remembers
        args.behind = args.camera["ground"] if locked else plates.grounds([[tile]])[0]
        tile = shown(plates.over(tile, args.behind))
    if guide:
        (studio.scratch / "camera.json").write_text(json.dumps(camera_record(studio, args)), encoding="ascii")
    if not args.beside:
        return tile, notes
    art = reference(args.beside, args.crop)
    if locked and art.shape[0] != art.shape[1]:
        raise Problem("a saved view needs the entire square redraw. Use --crop X,Y,W,H to select a square panel")
    tile = tile[..., :3]
    if side == "camera" and "alone" not in args.meant and picture.paper(art).mean() < 0.15 and picture.paper(tile).mean() > 0.2:
        notes.extend(wants.left([wants.PLACE.format(share=picture.paper(tile).mean())]))
    whole, cut = beside(put_over(art, tile, locked or side in ("camera", "there")), tile)
    return whole, notes + [
        f"pictures: the drawing, the model, and one laid over the other, cut to {','.join(map(str, cut))} of the view",
        "over each other: grey where they agree, red where the drawing is lighter, cyan where the model is",
    ]


def study(studio, subject, args, side):
    """The design, with the model from the same side next to it and from 20 degrees to either side at the two ends, all at one scale."""
    az, el = args.around
    steep = abs(el) > 65  # from right above, turning around would only spin the same picture
    views = [(az, el + step) if steep else (az + step, el) for step in (-20, 0, 20)]
    frames = [fit_view(subject, args, *view) for view in views]
    radius = max(radius for _, radius in frames)
    left, middle, right = studio.series([(center, radius, *view, side) for (center, _), view in zip(frames, views)])
    art = np.ones_like(middle)
    design = reference(args.beside, args.crop)
    art[..., :3] = put_over(design if args.crop else picture.largest(design), plates.over(middle, args.behind or plates.GROUNDS[0]), False)
    return [Plate(left, "Turned 20° one way"), Plate(art, "The design"), Plate(middle, "As built"), Plate(right, "Turned 20° the other way")]


def shown_from(points, azimuth, elevation, room=1.08):
    """The middle of what's seen from there, and how wide and how tall a picture of it is, in metres."""
    turn = np.array(Euler((math.radians(90 - elevation), 0, math.radians(azimuth))).to_matrix())
    local = points @ turn
    low, high = local.min(0), local.max(0)
    wide, tall = (high - low)[:2] * room
    least = max(wide, tall) / 5  # a sheet of paper from its edge still gets a picture
    return turn @ ((low + high) / 2), max(wide, least), max(tall, least)


def kept_to(middle, wide, tall, least, most):
    """The same with more room around it where it's narrower or wider than that for each unit it's tall."""
    return middle, max(wide, least * tall), max(tall, wide / most)


def every_point(subject):
    return np.concatenate([part.points[np.unique(part.corners)] for part in subject.parts])


def corners(low, high):
    return np.array([(x, y, z) for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])])


class Line:
    """Models on one floor at one scale, each from all its sides."""

    def __init__(self, album, subjects, most):
        """subjects: for each model its lowest and its highest corner. most: how tall all the lines of one may be together."""
        across = [high - low for low, high in subjects]
        tall = max(float(one[2]) for one in across)
        # Once round in quarters, or in eighths where a narrow thing leaves room for them.
        ways = []
        for turns, each in (TURNS[::2], 4), (TURNS[::2], 2), (TURNS, 8):
            wide = [[self.wide(one, turn) for _, turn in turns[i : i + each]] for one in across for i in range(0, len(turns), each)]
            ways.append((plates.Standing(album, wide, tall, most * each / len(turns)), turns, each))
        quarters, halved, eighths = (way[0].unit for way in ways)
        # More sides are worth being a little smaller, and a second line has to make them a good deal larger.
        self.standing, self.turns, self.each = ways[2 if eighths > 0.8 * quarters else 1 if halved > 1.25 * quarters else 0]
        self.places = subjects

    @staticmethod
    def wide(size, turn):
        turn = math.radians(turn)
        return float(abs(math.cos(turn)) * size[0] + abs(math.sin(turn)) * size[1])

    def take(self, studio, i=0):
        """The pictures of one of the models, line by line."""
        (low, high), standing = self.places[i], self.standing
        middle = (low + high) / 2
        shots = []
        for name, turn in self.turns:
            wide, tall = standing.place(self.wide(high - low, turn))
            middle[2] = low[2] + (tall / 2 - standing.under) / standing.unit
            shots.append((middle.copy(), wide / standing.unit / SPARE, turn, 0, [wide, tall]))
        taken = [Plate(tile, name) for tile, (name, _) in zip(studio.series(shots), self.turns)]
        return [taken[k : k + self.each] for k in range(0, len(taken), self.each)]

    def put(self, lines, also=""):
        """also: what sets them apart from the same sides further up."""
        for line in lines:
            self.standing.put([plate.too(also) for plate in line] if also else line)


class Compared:
    """Several models from the same sides at one scale, one under the other."""

    def __init__(self, album, subjects, near):
        """subjects: one after the other, since opening a file takes the one before it away."""
        self.album, self.near, self.taken, self.line = album, near, [], None
        places, radii = [], []
        for one in subjects:
            places.append((one.low, one.high))
            radii.append(frame(one, near)[1])
        self.radius = max(radii)
        if not near:
            self.line = Line(album, places, album.inner * 0.16)
            self.above = [[(says, turn, up, *shown_from(corners(*place), turn, up)) for says, turn, up in ABOVE] for place in places]
            room, across = album.inner - album.gap * (len(ABOVE) - 1), max(sum(wide for *_, wide, _ in row) for row in self.above)
            self.unit = min(room / across, album.inner * 0.26 / max(tall for row in self.above for *_, tall in row))  # dots for each metre

    def take(self, studio, subject, i, called, says):
        """Pictures of the next one. They wait until all are there, to choose what they stand before."""
        if self.near:
            center = frame(subject, self.near)[0]
            tiles = studio.series([(center, self.radius, az, el, self.album.side(5)) for _, az, el in SIDES[:5]])
            lines, row = [], [Plate(tile, title) for tile, (title, _, _) in zip(tiles, SIDES)]
        else:
            low, high = self.line.places[i]
            lines, row = [] if (high - low)[2] * self.line.standing.unit < 2 else self.line.take(studio, i), []
            tall = max(8, int(max(tall for *_, tall in self.above[i]) * self.unit))
            shots = []
            for title, turn, up, middle, wide, _ in self.above[i]:
                wide = max(8, int(wide * self.unit))
                shots.append((middle, wide / self.unit / SPARE, turn, up, [wide, tall]))
            row = [raised(tile, title, up) for tile, (title, _, up, *_) in zip(studio.series(shots), self.above[i])]
        small = [[plate._replace(dots=plate.dots.astype(np.float16)) for plate in some] for some in (*lines, row)]  # there can be many
        self.taken.append((called, f"{called}, {says}", small[:-1], small[-1]))

    def put(self, ground=None):
        """ground: what they all stand before, if it isn't to be chosen."""
        grounds = [ground] * len(self.taken) if ground else plates.grounds([[plate.dots for some in (*lines, row) for plate in some] for *_, lines, row in self.taken])
        for (called, says, lines, row), self.album.ground in zip(self.taken, grounds):
            self.album.heading(says)
            lines, row = ([[plate.of(called) for plate in some] for some in lines], [plate.of(called) for plate in row])
            if lines:
                self.line.put(lines)
            self.album.row(row)


def raised(dots, says, up):
    """Told apart from the level view of the same side for whoever cuts it out."""
    plate = Plate(dots, says)
    return plate.too("above") if up == 20 else plate


def in_rows(album, taken):
    """Sets pictures that were taken for it side by side until the page is full."""
    row = []
    for plate in [*taken, None]:
        if row and (plate is None or sum(one.dots.shape[1] + album.gap for one in row) + plate.dots.shape[1] > album.inner + 1):
            album.row(row)
            row = []
        row.append(plate)


def around(studio, album, subject):
    """What no level view shows, how large it is beside a person, and what's left of it across a room."""
    points, long = every_point(subject), subject.high - subject.low
    views = [(says, points, turn, up) for says, turn, up in ABOVE]
    if long[1] > 1.2 * long[0]:  # a long one lies down to be large
        views[2] = "Top, front to the left", points, 90, 90
    if not album.bare and 0.03 < subject.size < 60:  # or one of the two would be a speck
        views.append(("Beside a person", beside_person(studio, subject), 0, 6))
    shapes = [(says, around, up, *kept_to(*shown_from(some, around, up), 0.75 if some is not points else 0.55, 1.8)) for says, some, around, up in views]
    sizes = [size for row in plates.rows([*(wide / high for *_, wide, high in shapes), *[0.62] * (not album.bare)], album.inner, album.gap, album.inner * 0.22) for size in row]
    shots = [(middle, wide / SPARE, turn, up, [*size]) for (_, turn, up, middle, wide, _), size in zip(shapes, sizes)]
    if studio.person:
        studio.person.hide_render = studio.ground.hide_render = True
    tiles = studio.series(shots[:-1] if studio.person else shots)
    if studio.person:
        studio.person.hide_render = studio.ground.hide_render = False
        tiles.append(studio.shoot(*shots[-1]))
        studio.person.hide_render = studio.ground.hide_render = True
    taken = [raised(tile, says, up) for tile, (says, _, up, *_) in zip(tiles, shapes)]
    if album.bare:
        return taken
    wide = sizes[-1][0]
    taken.append(Plate(studio.shoot((subject.low + subject.high) / 2, subject.size / 2 * wide / 64, 35, 12, [*sizes[-1]]), "Small on screen"))
    return taken


def beside_person(studio, subject):
    """Stands somebody next to it and gives back what has to be in the picture."""
    center, floor = (subject.low + subject.high) / 2, float(subject.low[2])
    small = subject.size < 0.7
    if small:  # at a hand, not lost at somebody's feet
        floor -= 0.75
    spot, reach = np.array([subject.low[0] - (0.3 if small else 0.45), center[1]]), np.array([0.35, 0.2])
    studio.stand_person(float(spot[0]), float(spot[1]), floor)
    low, high = np.minimum(subject.low, [*spot - reach, floor]), np.maximum(subject.high, [*spot + reach, floor + PERSON])
    if small:
        low[2], high[2] = subject.low[2] - 0.2, max(subject.high[2], floor + 1.15)
    studio.set_ground(center, floor, float(np.linalg.norm(high - low)) / 2)
    return corners(low, high)


def strip(studio, album, subject, motion, many, azimuth, elevation, near=None, seen=""):
    """Eight evenly spaced moments of a clip, seen from one place with the ground in view. many: how many in a row, or as many as stay large enough."""
    subject.clips.play(motion.name)
    studio.set_ground((motion.low + motion.high) / 2, float(motion.low[2]), float(np.linalg.norm(motion.high - motion.low)) / 2)
    studio.ground.hide_render = near is not None
    center, wide, tall = shown_from(corners(motion.low, motion.high), azimuth, elevation, 1.05)
    if near:
        tall = wide
    many = many or (8 if album.side(8) * tall / wide > (0.1 if len(subject.clips.entries) < 3 else 0.05) * album.inner else 4)  # many clips make a long page
    size, radius = [album.side(many), max(8, int(album.side(many) * min(tall / wide, 1.6)))], max(wide, tall / 1.6) / SPARE
    selection = measure.select(subject.parts, near) if isinstance(near, str) else None
    taken = []
    for frame in motion.frames:
        subject.clips.seek(float(frame))
        if near:
            parts = measure.collect()
            if selection:
                if not measure.same_topology(subject.parts, parts):
                    raise Problem("topology changed, select a moment with --time before zooming")
                center, radius = fit_points(measure.positions(parts, selection), subject.size)
            else:
                center, radius = region(parts, near, subject.size)
        taken.append(Plate(studio.shoot(center, radius, azimuth, elevation, size), f"{(frame - motion.start) / measure.fps():.2f} s").of(motion.name + seen))
    studio.ground.hide_render = True
    return lambda: (album.heading(motion.name + seen), in_rows(album, taken))


def floors_at(subject, x, y):
    """Heights of every upward floor with headroom, from the top down."""
    above = Vector((x, y, float(subject.high[2]) + 1))
    floors = []
    for i in range(256):
        point, normal, _, _ = subject.surface.tree.ray_cast(above, (0, 0, -1))
        if point is None:
            return floors
        if normal.z > 0.2 and (not i or above.z - point.z > 1.8):
            floors.append(point.z)
        above.z = point.z - 0.001
    return []


def interior(subject):
    """Find somewhere to stand, with level footing, walls around and the most different things to look at."""
    span = subject.high - subject.low
    if min(span[:2]) < 2 or span[2] < 1.8:
        return None
    cast, part = subject.surface.tree.ray_cast, subject.surface.origin
    turns = np.radians(np.arange(0, 360, 22.5))
    around = [(np.cos(turn), np.sin(turn), 0) for turn in turns]
    slopes = [(x, y, z) for x, y, _ in around for z in (-0.8, 0.8)]
    best, score = None, (0, 0)
    # Spread the spots over the whole place, then once more over where most of its triangles are.
    shares = [0.5, 0.35, 0.65, 0.2, 0.8]
    rows, columns = (
        [*(low + width * share for share in shares), *np.quantile(subject.surface.centers[:, axis], shares)]
        for axis, (low, width) in enumerate(zip(subject.low[:2], span[:2]))
    )
    for x, y, floor in ((x, y, floor) for x in rows for y in columns for floor in floors_at(subject, x, y)):
        # People walk in the lower half of a place. Higher up it's a roof or a giant's back.
        if subject.high[2] - floor < max(1.8, span[2] / 2):
            continue
        eye = (x, y, floor + 1.6)
        feet = [cast((x + dx * 0.6, y + dy * 0.6, eye[2]), (0, 0, -1))[0] for dx, dy, _ in around[::4]]
        if any(point is None or abs(point.z - floor) > 0.1 for point in feet):
            continue
        walls = [hit for hit in (cast(eye, way) for way in around) if hit[0]]
        if len(walls) < len(around) * 3 / 4:
            continue
        space = min(hit[3] for hit in walls)
        seen = {part[hit[2]] for hit in (*walls, *(cast(eye, way) for way in slopes)) if hit[0]}
        if space > 0.7 and (len(seen), space) > score:
            best, score = eye, (len(seen), space)
    return best


def stand(studio, subject, spot):
    """The eyes of someone standing there, and a lamp beside them if nothing else would light the place."""
    x, y = spot[:2]
    if len(spot) == 3:
        eye = spot[2]
    else:
        floors = floors_at(subject, x, y)
        if not floors:
            raise Problem(f"no upward floor with headroom at {x:g},{y:g}. Give eye height with --from X,Y,Z")
        eye = floors[-1] + 1.6
    lamp = studio.place(bpy.data.objects.new("look lamp", bpy.data.lights.new("look lamp", "POINT")))
    lamp.location = Vector((x, y, eye + 0.2)) * studio.scale
    lamp.data.energy, lamp.data.shadow_soft_size = 170 * studio.scale**2, 0.3 * studio.scale
    lamp.hide_render = studio.lit
    return (x, y, eye), lamp


def inside(studio, album, subject, spot):
    """What someone standing at a spot sees as they turn around."""
    eye, lamp = stand(studio, subject, spot)
    names = ("+Y", "-X+Y", "-X", "-X-Y", "-Y", "+X-Y", "+X", "+X+Y")
    size = album.side(4)
    turns = [(math.radians(88), 0, math.radians(45 * i)) for i in range(len(names))]
    tiles = studio.batch(size, size, len(turns), lambda i: studio.light(studio.facing(eye, turns[i])))
    taken = [Plate(tiles[i] if tiles else studio.look_from(eye, turns[i], size), f"Looking {name}") for i, name in enumerate(names)]
    lamp.hide_render = True
    return lambda: (album.heading("From where somebody stands in it"), in_rows(album, taken)), [f"viewpoint: {measure.spot(eye)} m"]


def save(dots, path):
    """One picture as a file, its dots from the top down."""
    image = bpy.data.images.new("look", dots.shape[1], len(dots))
    image.pixels.foreach_set(dots[::-1].ravel())
    image.filepath_raw, image.file_format = str(path), "PNG"
    image.save()


def near_sides(subject, center):
    """Prefer the two exterior sides nearest a region, to avoid looking through the opposite limb."""
    delta = center - (subject.high + subject.low) / 2
    return (0 if delta[1] <= 0 else 180), (90 if delta[0] >= 0 else 270)


def close_up(studio, album, subject, motion, finding):
    """Hold the camera fixed across each reference and suspect pair."""
    taken, side = [], album.side(4)
    center = (finding.point + finding.reference) / 2
    radius = finding.radius + float(np.linalg.norm(finding.point - finding.reference)) / 2
    for azimuth in near_sides(subject, center):
        seen = f"{motion.name}, from the {dict((turn, name) for name, turn in TURNS)[azimuth].lower()}"
        subject.clips.reset()
        taken.append(Plate(studio.shoot(center, radius, azimuth, 0, side), "At rest").of(seen))
        subject.clips.play(motion.name)
        subject.clips.seek(motion.start + finding.time * measure.fps())
        taken.append(Plate(studio.shoot(center, radius, azimuth, 0, side), f"At {finding.time:.3g} s").of(seen))
    return lambda: (album.heading(f"What looks wrong in {motion.name}"), album.row(taken))


def draw(studio, album, subject, motions, args):
    """What puts each band of the sheet on the page, what there is to say, and the line of its sides if that's the first of them."""
    if args.stand:
        put, notes = inside(studio, album, subject, args.stand)
        return [put], notes, None
    bands, notes, line = [], [], None
    if args.time is not None or (args.near and not args.clip):
        center, radius = frame(subject, args.near)
        tiles = studio.series([(center, radius, az, el, album.side(5)) for _, az, el in SIDES + CORNERS])
        taken = [Plate(tile, label) for tile, (label, _, _) in zip(tiles, SIDES + CORNERS)]
        return [lambda: in_rows(album, taken)], notes, None
    if args.clip:
        front, side = 0, 90
        if args.near:
            center = args.near[:3] if isinstance(args.near, list) else frame(subject, args.near)[0]
            front, side = near_sides(subject, center)
        diagonal = front + (40 if (side - front) % 360 == 90 else -40)
        for azimuth, elevation, seen in (diagonal, 12, ", from between two sides"), (side, 4, ", from one side"):
            bands.append(strip(studio, album, subject, motions[0], 4, azimuth, elevation, args.near, seen))
    else:
        line = Line(album, [(subject.low, subject.high)], album.inner * 0.32)
        if line.standing.flat:
            line = None
            notes.append("it's so low for its width that nothing would show in a level view of all of it. --near shows a part of it up close")
        else:
            taken = line.take(studio)
            bands.append(lambda: line.put(taken))
        more = around(studio, album, subject)
        bands.append(lambda: in_rows(album, more))
        for motion in motions:
            bands.append(strip(studio, album, subject, motion, None, 40, 10))
        stand = interior(subject)
        if stand:
            subject.clips.reset()
            put, told = inside(studio, album, subject, stand)
            notes += told
            bands.append(put)
    if not args.near:
        for motion in motions:
            if motion.findings:
                bands.append(close_up(studio, album, subject, motion, motion.findings[0]))
                break
    return bands, notes, line


def stands_out(studio, subject, near):
    """What hides the least of this model, and of what of it is looked at from close by."""
    taken = []
    for turn, up in (40, 20), (220, 20), (0, 0), (90, 0):
        center, wide, tall = shown_from(every_point(subject), turn, up, 1.15)
        taken.append((center, max(wide, tall) / SPARE, turn, up, 200))
        if near:
            taken.append((*frame(subject, near), turn, up, 200))
    return plates.grounds([studio.series(taken)])[0]
