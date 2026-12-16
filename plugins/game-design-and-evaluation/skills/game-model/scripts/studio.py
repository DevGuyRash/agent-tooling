"""Temporary studio and a labelled PNG assembled from Blender renders."""

import json
from pathlib import Path
import math

import bpy
from mathutils import Euler, Vector
import numpy as np

import measure
from measure import Problem

PERSON = 1.75
BACKDROP = (0.16, 0.17, 0.185)  # linear light
SIDES = (
    ("FRONT", 0, 0),
    ("FRONT-LEFT", 40, 20),
    ("LEFT", 90, 0),
    ("BACK", 180, 0),
    ("BACK-RIGHT", 220, 20),
    ("RIGHT", 270, 0),
    ("TOP", 0, 90),
    ("UNDER", 25, -50),
)
CORNERS = (("FRONT-RIGHT", 320, 20), ("BACK-LEFT", 140, 20))


class Studio:
    """A camera and a light that turn together, so every side is lit alike and two pictures can be compared."""

    def __init__(self, scratch, reach, args):
        self.width = args.width
        self.scale = 1 / measure.unit()
        style = args.style
        self.scratch, self.reach = scratch, reach * 2  # Always outside the model, however close the view.
        scene = self.scene = bpy.context.scene
        for ob in scene.objects:
            if ob.type == "LIGHT" and not args.stand:
                ob.hide_render = True
        self.eye = self.place(bpy.data.objects.new("look eye", bpy.data.cameras.new("look eye")))
        scene.camera = self.eye
        self.sun = self.place(bpy.data.objects.new("look sun", bpy.data.lights.new("look sun", "SUN")))
        self.sun.data.energy, self.sun.data.angle = 2.2, 0.15
        render = scene.render
        scene.timeline_markers.clear()
        for layer in scene.view_layers:
            layer.use = layer == bpy.context.view_layer
        bpy.context.view_layer.material_override = None
        render.use_multiview = render.use_motion_blur = render.use_freestyle = False
        if args.engine == "eevee":
            render.engine, scene.eevee.taa_render_samples = "BLENDER_EEVEE", 24
        else:
            # Cycles needs only a processor, so it also works on servers and in sandboxes.
            render.engine, scene.cycles.device = "CYCLES", "CPU"
            scene.cycles.samples = 5
            scene.cycles.use_denoising = style in ("color", "clay")
            scene.cycles.time_limit = 0
            scene.cycles.use_adaptive_sampling = False
            scene.cycles.max_bounces = 4
            scene.cycles.use_animated_seed = False
            render.use_persistent_data = True
        render.use_compositing = render.use_sequencer = render.use_border = render.film_transparent = False
        render.resolution_percentage, render.pixel_aspect_x, render.pixel_aspect_y = 100, 1, 1
        picture = render.image_settings
        if hasattr(picture, "media_type"):
            picture.media_type = "IMAGE"
        picture.file_format, picture.color_mode, picture.color_depth = "PNG", "RGBA", "8"
        picture.color_management = "FOLLOW_SCENE"
        view = scene.view_settings
        try:
            view.view_transform = "Khronos PBR Neutral"  # Shows base colors as painted.
        except TypeError:
            view.view_transform = "Standard"
        view.look, view.exposure, view.gamma = "None", 0, 1
        for option in dir(render):
            if option.startswith("use_stamp"):
                setattr(render, option, option in ("use_stamp", "use_stamp_note"))
        render.stamp_background, render.stamp_foreground = (0, 0, 0, 0.6), (1, 1, 1, 1)
        self.light_world(style)
        if style == "flat":
            view.view_transform = "Standard"
            view.use_curve_mapping = False
            render.dither_intensity = 0
        if style != "color":
            # Override only the subject. Scene-wide overrides also repaint our scale references.
            override = bpy.data.materials.new("unpainted") if style == "flat" else plain_material(style)
            for obj in bpy.data.objects:
                if obj.type not in measure.SOLID:
                    continue
                if not obj.material_slots:
                    obj.data.materials.append(override)
                for slot in obj.material_slots:
                    if style != "flat" or not slot.material:
                        slot.material = override
        if style in ("color", "flat"):
            for material in bpy.data.materials:
                if not material.users:
                    continue
                if style == "flat":
                    flat_colour(material)
                if material.node_tree and material.use_backface_culling:
                    hide_backs(material)
        self.ground = self.extra(
            "look ground", [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [(0, 1, 2, 3)], (0.07, 0.075, 0.085)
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
        backdrop.inputs["Color"].default_value = (*BACKDROP, 1)
        link(path.outputs["Is Camera Ray"], mix.inputs[0])
        link(light.outputs[0], mix.inputs[1])
        link(backdrop.outputs[0], mix.inputs[2])
        link(mix.outputs[0], output.inputs["Surface"])
        self.turn = nodes.new("ShaderNodeMapping")
        link(nodes.new("ShaderNodeTexCoord").outputs["Generated"], self.turn.inputs["Vector"])
        studio = Path(bpy.utils.system_resource("DATAFILES", path="studiolights/world") or ".", "studio.exr")
        if style == "clay":  # One lamp and a dim fill, so every bump and hollow throws a shade.
            light.inputs["Color"].default_value = (0.15, 0.16, 0.18, 1)
        elif studio.is_file():  # Metal and glass need something to reflect.
            surroundings = nodes.new("ShaderNodeTexEnvironment")
            surroundings.image = bpy.data.images.load(str(studio))
            link(self.turn.outputs[0], surroundings.inputs[0])
            link(surroundings.outputs[0], light.inputs["Color"])
        else:
            light.inputs["Color"].default_value = (0.5, 0.52, 0.55, 1)

    def shoot(self, label, center, radius, azimuth, elevation, pixels, camera=None):
        """One square picture centered on a point, as rows of color from the top down."""
        eye, lens = self.eye, self.eye.data
        turn = math.radians(azimuth)
        eye.rotation_euler = (math.radians(90 - elevation), 0, turn)
        lens.type = "ORTHO"
        if camera:
            eye.location = Vector(camera["position_m"]) * self.scale
            lens.ortho_scale = camera["ortho_width_m"] * self.scale
            lens.clip_start, lens.clip_end = [v * self.scale for v in camera["clip_m"]]
        else:
            lens.ortho_scale = radius * 2.08 * self.scale
            away = (self.reach + radius) * self.scale
            lens.clip_start, lens.clip_end = away * 1e-3, away * 100
            eye.location = Vector(center) * self.scale + eye.rotation_euler.to_matrix() @ Vector((0, 0, away))
        return self.expose(label, turn, pixels)

    def look_around(self, label, stand, heading, pixels):
        eye, lens = self.eye, self.eye.data
        eye.rotation_euler = (math.radians(88), 0, math.radians(heading))
        eye.location = Vector(stand) * self.scale
        lens.type, lens.angle, lens.clip_start, lens.clip_end = (
            "PERSP",
            math.radians(75),
            0.05 * self.scale,
            1e5 * self.scale,
        )
        return self.expose(label, math.radians(heading), pixels)

    def expose(self, label, turn, pixels):
        render = self.scene.render
        self.sun.rotation_euler = (math.radians(48), 0, turn - math.radians(35))
        self.turn.inputs["Rotation"].default_value = (0, 0, -turn)
        render.resolution_x = render.resolution_y = pixels
        if render.engine == "CYCLES" and not self.ground.hide_render:
            self.scene.cycles.use_denoising = True
        render.use_stamp = bool(label)
        render.stamp_font_size, render.stamp_note_text = max(12, pixels // 22), label
        render.filepath = str(Path(self.scratch, "tile.png"))
        path = Path(render.filepath)
        path.unlink(missing_ok=True)
        if "FINISHED" not in bpy.ops.render.render(write_still=True) or not path.is_file():
            if (self.scratch / "gpu").exists() and render.engine != "CYCLES":
                raise RuntimeError(f"graphics render cancelled for {label}")  # trigger a CPU retry
            raise Problem(f"render cancelled for {label}")
        image = bpy.data.images.load(render.filepath)
        colors = np.empty(pixels * pixels * 4, np.float32)
        image.pixels.foreach_get(colors)
        bpy.data.images.remove(image)
        return colors.reshape(pixels, pixels, 4)[::-1].copy()

    def stand_person(self, x, y, floor):
        if self.person is None:
            self.person = make_person(self)
        self.person.scale = (self.scale,) * 3
        self.person.location = Vector((x, y, floor)) * self.scale

    def set_ground(self, center, floor, radius):
        self.ground.location = Vector((center[0], center[1], floor - radius * 1e-3)) * self.scale
        self.ground.scale = (radius * 80 * self.scale,) * 3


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


def flat_colour(material):
    """Carry the surface's base colour and alpha into an unlit paint guide."""
    had_nodes = material.node_tree is not None
    wire_up(material)
    nodes, link = material.node_tree.nodes, material.node_tree.links.new
    output = surface_output(material)
    if output is None:
        return
    target = output.inputs["Surface"]
    shader = target.links[0].from_node if had_nodes and target.is_linked else None
    base = nodes.new("ShaderNodeEmission")
    if shader and shader.type in ("BSDF_PRINCIPLED", "BSDF_DIFFUSE", "EMISSION"):
        color = shader.inputs["Base Color" if shader.type == "BSDF_PRINCIPLED" else "Color"]
        if color.is_linked:
            link(color.links[0].from_socket, base.inputs["Color"])
        else:
            base.inputs["Color"].default_value = color.default_value
    else:
        base.inputs["Color"].default_value = material.diffuse_color
    alpha = shader.inputs.get("Alpha") if shader else None
    if alpha and (alpha.is_linked or alpha.default_value < 1):
        mix = nodes.new("ShaderNodeMixShader")
        if alpha.is_linked:
            link(alpha.links[0].from_socket, mix.inputs[0])
        else:
            mix.inputs[0].default_value = alpha.default_value
        link(nodes.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
        link(base.outputs[0], mix.inputs[2])
        base = mix
    link(base.outputs[0], target)


def plain_material(style):
    if style == "clay":
        return matte("look clay", (0.6, 0.57, 0.53))
    material = bpy.data.materials.new("look " + style)
    wire_up(material)
    nodes, link = material.node_tree.nodes, material.node_tree.links.new
    # Draw diagnostic colours without shading or noisy reflections.
    emission = nodes.new("ShaderNodeEmission")
    output = next(n for n in nodes if n.type == "OUTPUT_MATERIAL")
    link(emission.outputs[0], output.inputs["Surface"])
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
    if style == "wire":
        lines, mix = nodes.new("ShaderNodeWireframe"), nodes.new("ShaderNodeMixRGB")
        lines.use_pixel_size, lines.inputs["Size"].default_value = True, 1.1
        mix.inputs["Color1"].default_value, mix.inputs["Color2"].default_value = (0.6, 0.6, 0.6, 1), (
            0.01,
            0.02,
            0.05,
            1,
        )
        link(lines.outputs[0], mix.inputs["Fac"])
        link(mix.outputs[0], emission.inputs["Color"])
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
    figure = studio.extra("look person", [], [], (0.10, 0.15, 0.21))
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


def compare(studio, subject, near, radius, label):
    center = frame(subject, near)[0]
    return [
        studio.shoot(f"{label} {title}", center, radius, az, el, studio.width // 5) for title, az, el in SIDES[:5]
    ]


def reference(path, crop, side, locked):
    """Frame the requested rectangle, preserving its aspect ratio and original colours."""
    try:
        picture = bpy.data.images.load(path)
        # The sheet stores display values. Blender otherwise linearises 16-bit sRGB input.
        picture.colorspace_settings.name = "Non-Color"
    except RuntimeError:
        raise Problem(f"can't read {Path(path).name} as a picture, try a PNG or JPEG") from None
    w, h = picture.size
    x, y, width, height = crop or (0, 0, w, h)
    if not width or not height or x + width > w or y + height > h:
        raise Problem(f"--crop needs a nonempty rectangle inside the {w} x {h} picture")
    if locked and width != height:
        raise Problem("a saved view needs the entire square redraw. Use --crop X,Y,W,H to select a square panel")
    if crop:
        data = np.empty(w * h * 4, np.float32)
        picture.pixels.foreach_get(data)
        bpy.data.images.remove(picture)
        picture = bpy.data.images.new("reference", width, height, float_buffer=True)
        picture.pixels.foreach_set(data.reshape(h, w, 4)[h - y - height : h - y, x : x + width].ravel())
    scale = side / max(width, height)
    if not locked:
        scale /= 1.04  # same margin as shoot() for a fitted reference
    w, h = max(1, round(width * scale)), max(1, round(height * scale))
    picture.scale(w, h)
    data = np.empty(w * h * 4, np.float32)
    picture.pixels.foreach_get(data)
    bpy.data.images.remove(picture)
    tile = np.full((side, side, 4), (0.13, 0.13, 0.14, 1), np.float32)
    y, x = (side - h) // 2, (side - w) // 2
    tile[y : y + h, x : x + w] = data.reshape(h, w, 4)[::-1]
    return tile


def fit_view(subject, args, az, el):
    """Fit the projected selection in this particular camera."""
    if isinstance(args.near, list):
        return frame(subject, args.near)
    if args.near:
        points = measure.positions(subject.parts, measure.select(subject.parts, args.near))
    else:
        points = np.concatenate([p.points[np.unique(p.corners)] for p in subject.parts])
    rotation = np.array(Euler((math.radians(90 - el), 0, math.radians(az))).to_matrix())
    local = points @ rotation
    low, high = local.min(0), local.max(0)
    radius = max(max((high - low)[:2]) / 2, subject.size * 0.001)
    # Leave space for changes in the drawing. An unrelated reference fits edge to edge.
    return rotation @ ((low + high) / 2), radius if args.beside else 1.15 * radius


def camera_record(studio, args):
    """World metres to zero-based pixel centres and distance from the camera plane."""
    eye = studio.eye
    position = np.array(eye.matrix_world.translation) / studio.scale
    width = eye.data.ortho_scale / studio.scale
    k = studio.width / width
    axes = np.diag([k, -k, -1]) @ np.array(eye.matrix_world.to_3x3()).T
    half = (studio.width - 1) / 2
    offset = np.array([half, half, 0]) - axes @ position
    return dict(
        side=args.view.lower(),
        style=args.style,
        clip=args.clip,
        seconds=args.time,
        width_px=studio.width,
        ortho_width_m=width,
        position_m=position.tolist(),
        metres_per_blender_unit=1 / studio.scale,
        clip_m=[eye.data.clip_start / studio.scale, eye.data.clip_end / studio.scale],
        world_to_pixel=np.column_stack([axes, offset]).tolist(),
        convention="Multiply by [X,Y,Z,1] in Blender world metres for [column,row,depth_m]. "
        "Pixel (0,0) is the top-left centre. Right and down are positive. Nearest visible depth wins.",
    )


def single_view(studio, subject, args):
    sides = {name.lower(): (az, el) for name, az, el in SIDES + CORNERS}
    if args.view.lower() not in sides:
        raise Problem("--view needs a guide PNG or one of " + ", ".join(sides))
    az, el = sides[args.view.lower()]
    locked = args.camera is not None
    center, radius = (None, None) if locked else fit_view(subject, args, az, el)
    tiles = [reference(args.beside, args.crop, studio.width, locked)] if args.beside else []
    tiles.append(studio.shoot("", center, radius, az, el, studio.width, args.camera))
    if not args.beside:
        (studio.scratch / "camera.json").write_text(json.dumps(camera_record(studio, args)), encoding="ascii")
    return tiles


def overview(studio, subject, motions):
    """Every side, a person for scale, the size it has across a room, then a strip for each clip."""
    center, radius, side = (subject.low + subject.high) / 2, subject.size / 2, studio.width // 5
    tiles = [studio.shoot(title, center, radius, az, el, side) for title, az, el in SIDES]
    floor = float(subject.low[2])
    studio.stand_person(float(subject.low[0]) - 0.45, float(center[1]), floor)
    low, high = np.minimum(subject.low, [subject.low[0] - 0.8, center[1] - 0.2, floor]), np.maximum(
        subject.high, [subject.low[0], center[1] + 0.2, floor + PERSON]
    )
    studio.set_ground(center, floor, float(np.linalg.norm(high - low)) / 2)
    studio.ground.hide_render = studio.person.hide_render = False
    tiles.append(
        studio.shoot("BESIDE A PERSON", (low + high) / 2, float(np.linalg.norm(high - low)) / 2, 0, 6, side)
    )
    studio.ground.hide_render = studio.person.hide_render = True
    tiles.append(studio.shoot("SMALL ON SCREEN", center, radius * side / 64, 35, 12, side))
    rows = [tiles[:5], tiles[5:]]
    for motion in motions:
        rows.append(strip(studio, subject, motion, studio.width // 8, 40, 10))
    return rows


def strip(studio, subject, motion, side, azimuth, elevation, near=None):
    """Eight evenly spaced moments of a clip, seen from one place with the ground in view."""
    tiles = []
    subject.clips.play(motion.name)
    center, radius = (motion.low + motion.high) / 2, float(np.linalg.norm(motion.high - motion.low)) / 2
    studio.set_ground(center, float(motion.low[2]), radius)
    studio.ground.hide_render = near is not None
    selection = measure.select(subject.parts, near) if isinstance(near, str) else None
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
        label = f"{motion.name} {(frame - motion.start) / measure.fps():.2f} s"
        tiles.append(studio.shoot(label, center, radius, azimuth, elevation, side))
    studio.ground.hide_render = True
    return tiles


def floor_at(subject, x, y):
    """Lowest upward floor with headroom. Look through roofs first."""
    above = Vector((x, y, float(subject.high[2]) + 1))
    floor = None
    for i in range(256):
        point, normal, _, _ = subject.surface.tree.ray_cast(above, (0, 0, -1))
        if point is None:
            return floor
        if normal.z > 0.2 and (not i or above.z - point.z > 1.8):
            floor = point.z
        above.z = point.z - 0.001
    return None


def interior(subject):
    """Find room to stand, with level footing and walls to look at."""
    span = subject.high - subject.low
    if min(span[:2]) < 2 or span[2] < 1.8:
        return None
    cast = subject.surface.tree.ray_cast
    best, score = None, 0
    for u in (0.5, 0.35, 0.65, 0.2, 0.8):
        for v in (0.5, 0.35, 0.65, 0.2, 0.8):
            x, y = subject.low[:2] + span[:2] * (u, v)
            floor = floor_at(subject, x, y)
            if floor is None or subject.high[2] - floor < 1.8:
                continue
            eye = (x, y, floor + 1.6)
            distances = []
            for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                point = cast((x + dx * 0.6, y + dy * 0.6, eye[2]), (0, 0, -1))[0]
                if point is None or abs(point.z - floor) > 0.1:
                    break
                distance = cast(eye, (dx, dy, 0))[3]
                if distance is not None:
                    distances.append(distance)
            else:
                if len(distances) >= 3 and min(distances) > max(score, 0.7):
                    best, score = eye, min(distances)
    return best


def inside(studio, subject, stand):
    """What someone standing at a spot sees as they turn around."""
    x, y = stand[:2]
    if len(stand) == 3:
        eye = stand[2]
    else:
        floor = floor_at(subject, x, y)
        if floor is None:
            raise Problem(f"no upward floor with headroom at {x:g},{y:g}. Give eye height with --from X,Y,Z")
        eye = floor + 1.6
    lamp = studio.place(bpy.data.objects.new("look lamp", bpy.data.lights.new("look lamp", "POINT")))
    lamp.location = Vector((x, y, eye + 0.2)) * studio.scale
    lamp.data.energy, lamp.data.shadow_soft_size = 170 * studio.scale**2, 0.3 * studio.scale
    names = ("+Y", "-X+Y", "-X", "-X-Y", "-Y", "+X-Y", "+X", "+X+Y")
    tiles = [
        studio.look_around(f"LOOKING {name}", (x, y, eye), 45 * index, studio.width // 4)
        for index, name in enumerate(names)
    ]
    lamp.hide_render = True
    return [tiles[:4], tiles[4:]], [f"viewpoint: {measure.spot((x, y, eye))} m"]


def sheet(rows, path, width, borders=True):
    whole = np.empty((sum(len(row[0]) for row in rows), width, 4), np.float32)
    top = 0
    for tiles in rows:
        if borders:
            for tile in tiles:
                tile[-1:], tile[:, -1:] = (0.05, 0.05, 0.05, 1), (0.05, 0.05, 0.05, 1)
        np.concatenate(tiles, axis=1, out=whole[top : top + len(tiles[0])])
        top += len(tiles[0])
    rows.clear()
    image = bpy.data.images.new("look", width, len(whole))
    image.pixels.foreach_set(whole[::-1].ravel())
    image.filepath_raw, image.file_format = str(path), "PNG"
    image.save()


def near_sides(subject, center):
    """Prefer the two exterior sides nearest a region, to avoid looking through the opposite limb."""
    delta = center - (subject.high + subject.low) / 2
    return (0 if delta[1] <= 0 else 180), (90 if delta[0] >= 0 else 270)


def close_up(studio, subject, motion, finding):
    """Hold the camera fixed across each reference and suspect pair."""
    tiles = []
    center = (finding.point + finding.reference) / 2
    radius = finding.radius + float(np.linalg.norm(finding.point - finding.reference)) / 2
    for azimuth in near_sides(subject, center):
        subject.clips.reset()
        tiles.append(studio.shoot("REFERENCE", center, radius, azimuth, 0, studio.width // 4))
        subject.clips.play(motion.name)
        subject.clips.seek(motion.start + finding.time * measure.fps())
        tiles.append(
            studio.shoot(f"{motion.name} {finding.time:.3g} s", center, radius, azimuth, 0, studio.width // 4)
        )
    return tiles


def draw(studio, subject, motions, args):
    notes = []
    if args.stand:
        return inside(studio, subject, args.stand)
    rows = []
    if args.time is not None or (args.near and not args.clip):
        center, radius = frame(subject, args.near)
        tiles = [
            studio.shoot(label, center, radius, az, el, studio.width // 5) for label, az, el in SIDES + CORNERS
        ]
        return rows + [tiles[:5], tiles[5:]], notes
    if args.clip:
        front, side = 0, 90
        if args.near:
            center = args.near[:3] if isinstance(args.near, list) else frame(subject, args.near)[0]
            front, side = near_sides(subject, center)
        diagonal = front + (40 if (side - front) % 360 == 90 else -40)
        for azimuth, elevation in ((diagonal, 12), (side, 4)):
            tiles = strip(studio, subject, motions[0], studio.width // 4, azimuth, elevation, args.near)
            rows.extend([tiles[:4], tiles[4:]])
    else:
        rows.extend(overview(studio, subject, motions))
        stand = interior(subject)
        if stand:
            subject.clips.reset()
            views, notes = inside(studio, subject, stand)
            rows.extend(views)
    if not args.near:
        for motion in motions:
            if motion.findings:
                rows.append(close_up(studio, subject, motion, motion.findings[0]))
                break
    return rows, notes
