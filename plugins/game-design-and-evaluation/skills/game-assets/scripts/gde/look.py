"""Photograph the model for the proof beside a game copy, and find what's worth photographing."""
import math
import os
import struct
import tempfile
import zlib
import bpy
import numpy as np
from mathutils import Vector

VIEWS = {"front": (0, 5), "front-left": (40, 15), "left": (90, 5), "back-left": (140, 15), "back": (180, 5), "back-right": (220, 15),
         "right": (270, 5), "front-right": (320, 15), "top": (0, 89), "below": (20, -40), "above": (35, 50)}
ALL = ["front", "front-left", "left", "back-left", "back", "right", "top", "below"]
TONE = "Khronos PBR Neutral"      # keeps colours as they were chosen; "AgX" turns bright ones pale
_FONT = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-:/%+,()<> ", (
    "69f99 e9e9e 78887 e999e f8e8f f8e88 78b97 99f99 e444e 11196 9aca9 8888f 9ff99 9dbb9 69996 e9e88 699b7 e9ea9 78611 f4444 99996 99966 99ff9 96669 99744 f124f "
    "69996 26227 6924f e161e 99f11 f8e1e 68e96 f1244 69696 69716 00006 00f00 06060 1248f 91249 04e40 00024 24442 42224 24842 84248 00000").split()))


def load(path, size=None, clear=False):
    """A picture file as an array of 0..1 values, height x width x 3. clear: with how much of each dot is covered as the fourth."""
    im = bpy.data.images.load(os.path.abspath(str(path)), check_existing=False)
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    a = a.reshape(h, w, 4)[::-1]
    a = a[:, :, :4 if clear else 3].copy()
    return resize(a, size) if size else a


def save(path, a):
    path = os.path.abspath(str(path))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    a = (np.clip(a[:, :, :3], 0, 1) * 255 + .5).astype(np.uint8)
    raw = np.hstack([np.zeros((len(a), 1), np.uint8), a.reshape(len(a), -1)]).tobytes()

    def part(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", a.shape[1], a.shape[0], 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(raw, 5)) + part(b"IEND", b""))
    print("picture:", path)
    return path


def resize(a, size):
    """Scale to a width, or to fit (width, height), averaging when it shrinks."""
    h, w = a.shape[:2]
    k = size / w if np.ndim(size) == 0 else min(size[0] / w, size[1] / h)
    n = int(1 / k)
    if n > 1:
        a = a[:h // n * n, :w // n * n].reshape(h // n, n, w // n, n, -1).mean((1, 3))
    nh, nw = max(1, round(h * k)), max(1, round(w * k))
    y, x = np.clip((np.arange(nh) + .5) * a.shape[0] / nh - .5, 0, a.shape[0] - 1), np.clip((np.arange(nw) + .5) * a.shape[1] / nw - .5, 0, a.shape[1] - 1)
    i, j = np.minimum(y.astype(int), a.shape[0] - 2 if a.shape[0] > 1 else 0), np.minimum(x.astype(int), a.shape[1] - 2 if a.shape[1] > 1 else 0)
    fy, fx = (y - i)[:, None, None], (x - j)[None, :, None]
    i1, j1 = np.minimum(i + 1, a.shape[0] - 1), np.minimum(j + 1, a.shape[1] - 1)
    return (a[i][:, j] * (1 - fx) + a[i][:, j1] * fx) * (1 - fy) + (a[i1][:, j] * (1 - fx) + a[i1][:, j1] * fx) * fy


def write(a, x, y, text, color=(1, 1, 1), back=(0, 0, 0), k=2):
    """Letters on a picture."""
    text = str(text).upper()
    w, h = (len(text) * 5 + 1) * k, 7 * k
    x, y = int(max(0, min(x, a.shape[1] - w))), int(max(0, min(y, a.shape[0] - h)))
    if back is not None:
        a[y:y + h, x:x + w] = a[y:y + h, x:x + w] * .25 + np.asarray(back) * .75
    for c in text:
        for r, v in enumerate(_FONT.get(c, "00000")):
            for b in range(4):
                if int(v, 16) >> (3 - b) & 1:
                    yy, xx = y + (r + 1) * k, x + (b + 1) * k
                    a[yy:yy + k, xx:xx + k] = color
        x += 5 * k
    return a


def line(a, p, q, color, w=1):
    n = int(max(abs(q[0] - p[0]), abs(q[1] - p[1]), 1)) + 1
    xs, ys = np.linspace(p[0], q[0], n), np.linspace(p[1], q[1], n)
    for dx in range(-(w // 2), (w + 1) // 2):
        for dy in range(-(w // 2), (w + 1) // 2):
            X, Y = np.round(xs + dx).astype(int), np.round(ys + dy).astype(int)
            m = (X >= 0) & (Y >= 0) & (X < a.shape[1]) & (Y < a.shape[0])
            a[Y[m], X[m]] = color
    return a


def apart(before, after, top=0):
    """How far two sets of pictures of the same views differ: the average, then the worst patch as its share, which picture, x, y and width. An average hides a small
    fault, and a single dot along an edge is none, so a patch is a twentieth of the picture wide. The first rows hold a label."""
    worst = (0., 0, 0, 0, 1)
    for i, (a, b) in enumerate(zip(before, after)):
        n = a.shape[0] // 20
        d = np.abs(a[top:, :, :3] - b[top:, :, :3]).max(2)
        c = np.pad(d, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
        d = (c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]) / n ** 2
        y, x = np.unravel_index(d.argmax(), d.shape)
        worst = max(worst, (float(d[y, x]), i, int(x), int(y) + top, n), key=lambda w: w[0])
    return float(np.mean([np.abs(a[top:, :, :3] - b[top:, :, :3]).mean() for a, b in zip(before, after)])), worst


def grid(tiles, cols, gap=4, back=.12):
    """Several pictures on one page."""
    H, W = max(t.shape[0] for t in tiles), max(t.shape[1] for t in tiles)
    rows = math.ceil(len(tiles) / cols)
    out = np.full((rows * (H + gap) + gap, cols * (W + gap) + gap, 3), back, np.float32)
    for i, t in enumerate(tiles):
        r, c = divmod(i, cols)
        y, x = gap + r * (H + gap) + (H - t.shape[0]) // 2, gap + c * (W + gap) + (W - t.shape[1]) // 2
        out[y:y + t.shape[0], x:x + t.shape[1]] = t
    return out


CPU_ONLY = False  # set by the launcher for the lifetime of a processor-only job
_without_card = None
_reported = False


def device(kinds=("CUDA", "HIP", "METAL", "ONEAPI", "OPTIX"), *, keep_engine=False):
    """Set up Cycles using live devices. OptiX can stall on first use, so try it last by default."""
    global _without_card
    _without_card = None
    scene = bpy.context.scene
    if not keep_engine:
        scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in (() if CPU_ONLY else kinds):
        try:
            prefs.compute_device_type = kind
            # Preferences also keep unplugged cards. Only this query returns devices present now.
            live = {d.id for d in prefs.get_devices_for_type(kind) if d.type == kind and "Paravirtual" not in d.name
                    and getattr(d, "meets_driver_requirement", True)}
            if live:
                for d in prefs.devices:
                    d.use = d.type == kind and d.id in live
                if prefs.get_num_gpu_devices():
                    scene.cycles.device, scene.cycles.denoising_use_gpu = "GPU", True  # Blender leaves the denoiser on the processor, which can take longer than the picture
                    return kind
        except (TypeError, RuntimeError):
            continue
    if kinds and not CPU_ONLY:
        _without_card = scene
    prefs.compute_device_type = "NONE"
    scene.cycles.device, scene.cycles.denoising_use_gpu = "CPU", False
    return "CPU"


def pictures(scene):
    """Keep the command's device and full still frame through changes of frame, even in a scene saved for video."""
    if moves := scene.animation_data:
        from rigs.playing import curves

        active = [moves, *(strip for track in moves.nla_tracks for strip in track.strips if strip.type == "CLIP")]
        keyed = (curve for source in active if source.action for curve in curves(source.action, source.action_slot))
        for curve in (*keyed, *moves.drivers):
            if curve.data_path in ("cycles.device", "cycles.denoising_use_gpu", "render.use_border", "render.use_crop_to_border"):
                curve.mute = True
    render = scene.render
    render.use_border = render.use_crop_to_border = False
    if hasattr(render.image_settings, "media_type"):
        render.image_settings.media_type = "IMAGE"


def prepare_cycles():
    """A script may have switched to a new scene. Keep an explicit choice or a previous retry."""
    scene = bpy.context.scene
    if not scene.cycles.is_property_set("device"):
        device()
    else:
        scene.render.engine = "CYCLES"


@bpy.app.handlers.persistent
def processor(scene, *_, baking=False):
    """Say it once, when a Cycles job actually needs the processor."""
    global _reported
    if not _reported and scene == _without_card and scene.render.engine == "CYCLES" and scene.cycles.device == "CPU":
        print("Cycles found no usable graphics card, so the processor", "bakes" if baking else "draws")
        _reported = True


def shown(obs=None):
    """The objects that make up the model: meshes that will render, without stage, cameras, lights or the shapes a skeleton draws its bones with."""
    bones = {b.custom_shape for o in bpy.context.scene.objects if o.type == "ARMATURE" for b in o.pose.bones if b.custom_shape}
    return [o for o in (obs or bpy.context.scene.objects) if o.type in ("MESH", "CURVE", "SURFACE", "FONT", "META") and not o.hide_render and not o.get("stage") and o not in bones]


def extent(obs=None):
    """(middle, radius, low corner, high corner) of the finished shapes."""
    dg = bpy.context.evaluated_depsgraph_get()
    cs = []
    for o in shown(obs):
        e = o.evaluated_get(dg)
        cs += [o.matrix_world @ Vector(c) for c in e.bound_box]
    if not cs:
        return np.zeros(3), 1., np.zeros(3), np.ones(3)
    c = np.array(cs)
    lo, hi = c.min(0), c.max(0)
    return (lo + hi) / 2, float(np.linalg.norm(hi - lo) / 2), lo, hi


def cloud(obs):
    """Some points of the finished shapes, for framing."""
    dg, out = bpy.context.evaluated_depsgraph_get(), []
    for o in shown(obs):
        e = o.evaluated_get(dg)
        if o.type == "MESH" and len(e.data.vertices):
            v = np.empty(len(e.data.vertices) * 3, np.float32)
            e.data.vertices.foreach_get("co", v)
            v = v.reshape(-1, 3)
            d = np.random.default_rng(0).normal(size=(40, 3))
            v = np.concatenate([v[::max(1, len(v) // 200)], v[np.argmax(v @ d.T, 0)]])    # a sample, and every outermost tip
        else:
            v = np.array(e.bound_box)
        M = np.array(o.matrix_world)
        out.append(v @ M[:3, :3].T + M[:3, 3])
    return np.concatenate(out)


def camera(view, target, r, lens=70, aspect=1., fill=1., fit=None):
    """Aim a camera from (degrees round from the front toward the model's left, degrees up).
    fit: points that should just fill the frame; without it, a ball of radius r does."""
    az, el = VIEWS[view] if isinstance(view, str) else view
    c = bpy.data.objects.get("look cam")
    if not c:
        c = bpy.data.objects.new("look cam", bpy.data.cameras.new("look cam"))
        bpy.context.scene.collection.objects.link(c)
        c["stage"] = True
    a, e = math.radians(az), math.radians(el)
    d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    half = math.atan(18 / lens)
    half_v = math.atan(math.tan(half) / max(aspect, 1e-6)) if aspect >= 1 else half
    half_h = half if aspect >= 1 else math.atan(math.tan(half) * aspect)
    dist = r * 1.03 / math.sin(min(half_h, half_v)) / fill
    if fit is not None:
        right = np.array(Vector((math.cos(a), math.sin(a), 0)))
        back_ = np.array(d)
        q = fit - np.asarray(target)
        x, y, z = q @ right, q @ np.cross(back_, right), q @ back_
        th, tv = math.tan(half_h) * .94, math.tan(half_v) * .94
        target = np.asarray(target, float)
        dist = r * 3
        for _ in range(6):      # slide and back off until the outline touches the frame's margins
            px, py = x / (dist - z), y / (dist - z)
            cx, cy = (px.max() + px.min()) / 2 * dist, (py.max() + py.min()) / 2 * dist
            target = target + right * cx + np.cross(back_, right) * cy
            x, y = x - cx, y - cy
            dist = max((np.abs(x) / th + z).max(), (np.abs(y) / tv + z).max(), r * .2) / fill
    c.data.lens, c.data.sensor_width, c.data.sensor_fit = lens, 36, "AUTO"
    c.data.clip_start, c.data.clip_end = dist * .005, dist * 20 + 1000
    c.location = Vector(target) + d * dist
    c.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    c.data.dof.use_dof = False
    bpy.context.scene.camera = c
    return c


def _world(top, bottom=None, power=1.):
    s = bpy.context.scene
    w = s.world or bpy.data.worlds.new("World")
    s.world = w
    if w.node_tree is None:
        w.use_nodes = True
    t = w.node_tree
    t.nodes.clear()
    bg, out = t.nodes.new("ShaderNodeBackground"), t.nodes.new("ShaderNodeOutputWorld")
    t.links.new(bg.outputs[0], out.inputs[0])
    bg.inputs[1].default_value = power
    if bottom is None:
        bg.inputs[0].default_value = (*top, 1)
        return
    tc, sx, mr, mx = (t.nodes.new("ShaderNode" + k) for k in ("TexCoord", "SeparateXYZ", "MapRange", "Mix"))
    mx.data_type = "RGBA"
    t.links.new(tc.outputs["Generated"], sx.inputs[0])
    t.links.new(sx.outputs[2], mr.inputs[0])
    mr.inputs[1].default_value, mr.inputs[2].default_value = -.4, .8
    t.links.new(mr.outputs[0], mx.inputs[0])
    mx.inputs[6].default_value, mx.inputs[7].default_value = (*bottom, 1), (*top, 1)
    t.links.new(mx.outputs[2], bg.inputs[0])


def _lamp(name, cam, offset, power, size, color, target, r):
    """An area light placed relative to the camera: offset = (right, up, toward the camera), in model radii."""
    l = bpy.data.objects.new(name, bpy.data.lights.new(name, "AREA"))
    bpy.context.scene.collection.objects.link(l)
    M = cam.matrix_world.to_3x3()
    d = M @ Vector(offset)
    l.location = Vector(target) + d * r
    l.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    l.data.energy, l.data.size, l.data.color = power * r * r * 60, size * r, color
    l["stage"] = True
    return l


def _snap(path, w, h, samples, clear=False):
    s = bpy.context.scene
    if clear:
        s.render.film_transparent = True
    card = s.cycles.device == "GPU"
    s.cycles.samples, s.cycles.use_denoising, s.cycles.use_adaptive_sampling = samples if card else max(16, samples // 3), True, True     # the same to the eye, in a third of the time
    s.cycles.max_bounces = 10
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w, h, 100
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA" if clear else "RGB"
    s.render.filepath = path
    s.render.use_file_extension = False
    from rigs.taking import take
    processor(s)
    note = take()
    if note:
        print(note)


class Nodes:
    """Short way to write shader nodes: n.add("TexNoise", Scale=4)["Fac"]"""

    def __init__(self, mat):
        if mat.node_tree is None:
            mat.use_nodes = True
        self.t = mat.node_tree
        self.t.nodes.clear()

    def add(self, kind, _set=None, **inputs):
        n = self.t.nodes.new("ShaderNode" + kind)
        for k, v in (_set or {}).items():
            setattr(n, k, v)
        for k, v in inputs.items():
            self.put(n, k.replace("_", " "), v)
        return n

    def put(self, n, key, v):
        if v is None:
            return
        s = n.inputs[int(key[1:])] if key[:1] == "i" and key[1:].isdigit() else n.inputs[key]
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, s)
        elif hasattr(s.default_value, "__len__"):
            v = list(v) if hasattr(v, "__len__") else [v] * 3
            s.default_value = (v + [1.0])[:len(s.default_value)]
        else:
            s.default_value = float(v)

    def ramp(self, x, lo, hi, a=0., b=1.):
        return self.add("MapRange", dict(interpolation_type="SMOOTHSTEP"), Value=x, From_Min=lo, From_Max=hi, To_Min=a, To_Max=b).outputs[0]

    def mix(self, t, a, b, how="MIX"):
        n = self.add("Mix", dict(data_type="RGBA", blend_type=how, clamp_factor=True))
        for i, v in ((0, t), (6, a), (7, b)):
            if isinstance(v, bpy.types.NodeSocket):
                self.t.links.new(v, n.inputs[i])
            elif i:
                n.inputs[i].default_value = (*list(v)[:3], 1)
            else:
                n.inputs[i].default_value = float(v)
        return n.outputs[2]


def _temp(name, build):
    m = bpy.data.materials.get(name)
    if not m:
        m = bpy.data.materials.new(name)
        n = Nodes(m)
        n.t.links.new(build(n), n.add("OutputMaterial").inputs[0])
    return m


def _mode(mode):
    """The material that replaces all others in this way of looking."""
    if mode == "clay":
        return _temp("look clay", lambda n: n.add("BsdfPrincipled", Base_Color=n.mix(n.ramp(n.add("AmbientOcclusion", dict(samples=6), Distance=extent()[1] * .12).outputs["AO"], .2, .95), (.05, .045, .05), (.42, .4, .38)), Roughness=.55).outputs[0])
    if mode == "shape":
        return _temp("look shape", lambda n: n.add("Emission", Color=(.01, .01, .01)).outputs[0])
    if mode == "parts":
        def f(n):
            r = n.add("ObjectInfo").outputs["Random"]
            c = n.add("CombineColor", dict(mode="HSV"), i0=r, i1=.65, i2=.8).outputs[0]
            return n.add("BsdfPrincipled", Base_Color=c, Roughness=.6).outputs[0]
        return _temp("look parts", f)
    if mode == "wires":
        def f(n):
            w = n.add("Wireframe", dict(use_pixel_size=True), Size=.7).outputs[0]
            return n.add("BsdfPrincipled", Base_Color=n.mix(w, (.5, .52, .55), (.0, .02, .08)), Roughness=.6).outputs[0]
        return _temp("look wires", f)
    return None


class _Quiet:
    """Hide the scene's own lights and stage for a plain look, and put everything back after."""

    def __init__(self, obs, own_light):
        self.s = bpy.context.scene
        keep = {o.name for o in obs}
        self.hid, self.lamps = [], []
        for o in self.s.objects:
            away = (o.type in ("MESH", "CURVE", "SURFACE", "FONT", "META", "VOLUME") and o.name not in keep) or (o.type == "LIGHT" and not own_light)
            if away and not o.hide_render:
                o.hide_render = True
                self.hid.append(o)
        self.world, self.cam = self.s.world, self.s.camera
        self.vt, self.film, self.ex = self.s.view_settings.view_transform, self.s.render.film_transparent, self.s.view_settings.exposure

    def clear_lamps(self):
        while self.lamps:
            lamp = self.lamps.pop()
            data = lamp.data
            bpy.data.objects.remove(lamp)
            bpy.data.lights.remove(data)

    def back(self):
        self.clear_lamps()
        for o in self.hid:
            o.hide_render = False
        self.s.world = self.world
        if self.cam:
            self.s.camera = self.cam
        self.s.view_settings.view_transform, self.s.render.film_transparent, self.s.view_settings.exposure = self.vt, self.film, self.ex
        bpy.context.view_layer.material_override = None


def shows(m):
    """What a material puts on the screen: ("lit", its Principled node), or where no light changes it, ("drawn", the socket its colour comes from, how strongly it shines).
    Both can hide behind a mix with see-through. (None, None) for anything else."""
    tree = m and m.node_tree
    out = tree and next((n for n in tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)

    def follow(socket):
        for link in socket.links:
            n = link.from_node
            if link.from_socket.type != "SHADER":
                return "drawn", link.from_socket, None
            if n.type == "EMISSION":
                return "drawn", n.inputs["Color"], n.inputs["Strength"]
            if n.type == "BSDF_PRINCIPLED":
                return "lit", n
            for behind in n.inputs:
                if behind.type == "SHADER" and (found := follow(behind)):
                    return found
    return out and follow(out.inputs["Surface"]) or (None, None)


def outline(m):
    """How a material draws a cartoon's outline, as (the socket of its colour, whether the back is the side that shows), or None for one that shows from both sides."""
    side = m and m.node_tree and next((n.outputs["Backfacing"] for n in m.node_tree.nodes if n.type == "NEW_GEOMETRY" and n.outputs["Backfacing"].is_linked), None)
    if not side and not (m and m.use_backface_culling):
        return None
    kind, what = shows(m)[:2]
    front = next((l.to_node.inputs[1] for l in side.links if l.to_node.type == "MIX_SHADER"), None) if side else None      # what the mix shows of the front
    back = bool(front and front.links and front.links[0].from_node.type == "BSDF_TRANSPARENT")
    return what and (what.inputs["Base Color"] if kind == "lit" else what, back)


def is_flat(obs):
    """Whether it's drawn rather than lit: a cartoon, whose colours stay the same in any light. What shows from one side only may be an outline, and lit things have those too."""
    ms = {m for o in obs for m in o.data.materials}
    lit, drawn = (sum(shows(m)[0] == kind and not (kind == "drawn" and outline(m)) for m in ms) for kind in ("lit", "drawn"))
    return drawn > lit or not lit and any(shows(m)[0] == "drawn" for m in ms)


def tiles(obs=None, views=ALL, mode="color", size=400, focus=None, r=None, aspect=1., samples=24, label=None, own_light=False, lens=70, clear=False):
    """The pictures of a sheet, as arrays. clear: before nothing and without words, with how much of each dot is covered as the fourth value."""
    obs = shown(obs)
    mid, rad, _, _ = extent(obs)
    target, rad = (mid if focus is None else focus), (r or rad)
    q = _Quiet(obs, own_light)
    s, out = bpy.context.scene, []
    flat = is_flat(obs)
    fit = cloud(obs) if focus is None else None
    prepare_cycles()
    s.cycles.denoising_use_gpu = s.cycles.device == "GPU"
    s.render.use_persistent_data = True
    try:
        for md in mode if isinstance(mode, (list, tuple)) else [mode]:
            bpy.context.view_layer.material_override = _mode(md)
            s.view_settings.view_transform = "Standard" if md == "shape" or (flat and md == "color") else TONE
            if not own_light:
                s.world = bpy.data.worlds.get("look world") or bpy.data.worlds.new("look world")
                _world(*((((.9, .9, .9), None, 1.)) if md == "shape" or (flat and md == "color") else ((.62, .68, .78), (.2, .18, .17), .55)))
            for v in views:
                cam = camera(v, target, rad, lens, aspect, fit=fit)
                bpy.context.view_layer.update()
                if not own_light:
                    q.clear_lamps()
                    if md != "shape" and not (flat and md == "color"):
                        q.lamps.append(_lamp("look key", cam, (-1.6, 1.9, 1.7), 1.5, 1.1, (1, .96, .9), target, rad))
                        q.lamps.append(_lamp("look rim", cam, (1.9, 1.2, -1.8), 1.3, 1.2, (.85, .93, 1), target, rad))
                with tempfile.TemporaryDirectory(prefix="proof-") as folder:
                    f = os.path.join(folder, "tile.png")
                    _snap(f, size, int(size / aspect), samples, clear)
                    t = load(f, clear=clear)
                if not clear:
                    write(t, 0, 0, label or (("%s " % md if md != "color" else "") + (v if isinstance(v, str) else "%g %g" % tuple(v))))
                out.append(t)
    finally:
        s.render.use_persistent_data = False
        q.back()
    return out
