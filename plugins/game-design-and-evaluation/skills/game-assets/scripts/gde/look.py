"""Look: photographs of the work from every side, fast enough to take after every change.

    sheet("look/01.png")                              # eight sides in colour
    sheet("look/02.png", mode="clay")                 # form alone, no colour to hide behind
    sheet("look/03.png", views=["front"], mode=["shape", "clay", "color"])
    closeup("look/04.png", at=(0,-.6,1.2), r=.25)     # the same spot from four sides
    photo("final/hero.png", view=(-35, 12))           # the portrait
"""
import math
import os
import struct
import tempfile
import zlib
import bpy
import numpy as np
from mathutils import Matrix, Vector
from .clay import rgb

VIEWS = {"front": (0, 5), "front-left": (40, 15), "left": (90, 5), "back-left": (140, 15), "back": (180, 5), "back-right": (220, 15),
         "right": (270, 5), "front-right": (320, 15), "top": (0, 89), "below": (20, -40), "above": (35, 50)}
ALL = ["front", "front-left", "left", "back-left", "back", "right", "top", "below"]
TONE = "Khronos PBR Neutral"      # keeps colours as they were chosen; "AgX" turns bright ones pale
_FONT = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-:/%+,()<> ", (
    "69f99 e9e9e 78887 e999e f8e8f f8e88 78b97 99f99 e444e 11196 9aca9 8888f 9ff99 9dbb9 69996 e9e88 699b7 e9ea9 78611 f4444 99996 99966 99ff9 96669 99744 f124f "
    "69996 26227 6924f e161e 99f11 f8e1e 68e96 f1244 69696 69716 00006 00f00 06060 1248f 91249 04e40 00024 24442 42224 24842 84248 00000").split()))


# ---------------------------------------------------------------- pictures as arrays, row 0 at the top
def load(path, size=None):
    """A picture file as an array of 0..1 values, height x width x 3."""
    im = bpy.data.images.load(os.path.abspath(str(path)), check_existing=False)
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    a = a.reshape(h, w, 4)[::-1]
    a = a[:, :, :3].copy()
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
    """How far two sets of pictures of the same views differ: the average, then the worst patch as its share, which picture, x, y and width. An average hides a small sharp
    fault. The first rows hold a label."""
    worst = (0., 0, 0, 0, 1)
    for i, (a, b) in enumerate(zip(before, after)):
        n = a.shape[0] // 40
        k = n * 40
        d = np.abs(a[:k, :k, :3] - b[:k, :k, :3]).max(2).reshape(40, n, 40, n).mean((1, 3))
        d[:-(-top // n)] = 0
        y, x = np.unravel_index(d.argmax(), d.shape)
        worst = max(worst, (float(d[y, x]), i, int(x) * n, int(y) * n, n), key=lambda w: w[0])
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


# ---------------------------------------------------------------- the camera and the light
def device():
    """Use the graphics card if there is one. (Not OptiX: compiling it can stall for minutes on first use.)"""
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    p = bpy.context.preferences.addons["cycles"].preferences
    for t in ("CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            p.compute_device_type = t
            p.get_devices()
            d = [x for x in p.devices if x.type == t]
            if d:
                for x in p.devices:
                    x.use = x.type == t
                s.cycles.device = "GPU"
                return t
        except (TypeError, RuntimeError):
            pass
    s.cycles.device = "CPU"
    return "CPU"


def steady(work, again=3, seen=None):
    """Run a render or a bake. A busy graphics card can run out of memory, sometimes with an error and sometimes by handing back
    a black picture: wait and try again, then let the processor do it. seen() looks at the result and says whether anything is there."""
    import time
    s = bpy.context.scene
    for i in range(again + 1):
        try:
            done = work()
            if seen is None or i == again or s.cycles.device != "GPU" or seen():
                return done
        except RuntimeError as e:
            busy = s.cycles.device == "GPU" and any(w in str(e).lower() for w in ("memory", "cuda", "hip", "metal", "oneapi", "device"))
            if not busy or i == again:
                raise
        if i == again - 1:
            print("  the graphics card is full; carrying on with the processor, which is slower")
            s.cycles.device = "CPU"
        else:
            time.sleep(4 + 8 * i)


def _something(f):
    """Is there anything at all in this picture?"""
    def look_():
        im = bpy.data.images.load(f, check_existing=False)
        a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(a)
        bpy.data.images.remove(im)
        a = a.reshape(-1, 4)
        return a[:, :3].max() > .004 and a[:, 3].max() > 0
    return look_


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


def _snap(path, w, h, samples):
    s = bpy.context.scene
    device()
    s.cycles.samples, s.cycles.use_denoising, s.cycles.use_adaptive_sampling = samples, True, True
    s.cycles.max_bounces = 10
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w, h, 100
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"
    s.render.filepath = path
    s.render.use_file_extension = False
    steady(lambda: bpy.ops.render.render(write_still=True), seen=_something(path))


def _temp(name, build):
    m = bpy.data.materials.get(name)
    if not m:
        from .matter import Nodes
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
        self.hid = []
        for o in self.s.objects:
            away = (o.type in ("MESH", "CURVE", "SURFACE", "FONT", "META", "VOLUME") and o.name not in keep) or (o.type == "LIGHT" and not own_light)
            if away and not o.hide_render:
                o.hide_render = True
                self.hid.append(o)
        self.world, self.cam = self.s.world, self.s.camera
        self.vt, self.film, self.ex = self.s.view_settings.view_transform, self.s.render.film_transparent, self.s.view_settings.exposure

    def back(self):
        for o in self.hid:
            o.hide_render = False
        for o in [o for o in self.s.objects if o.name.startswith("look ") and o.type == "LIGHT"]:
            bpy.data.objects.remove(o)
        self.s.world = self.world
        if self.cam:
            self.s.camera = self.cam
        self.s.view_settings.view_transform, self.s.render.film_transparent, self.s.view_settings.exposure = self.vt, self.film, self.ex
        bpy.context.view_layer.material_override = None


def is_flat(obs):
    ms = [m for o in obs for m in o.data.materials if m]
    return bool(ms) and sum(bool(m.get("flat")) for m in ms) > len(ms) / 2


def tiles(obs=None, views=ALL, mode="color", size=400, focus=None, r=None, aspect=1., samples=24, label=None, own_light=False, lens=70):
    """The pictures of a sheet, as arrays."""
    obs = shown(obs)
    mid, rad, _, _ = extent(obs)
    target, rad = (mid if focus is None else focus), (r or rad)
    q = _Quiet(obs, own_light)
    s, out = bpy.context.scene, []
    flat = is_flat(obs)
    fit = cloud(obs) if focus is None else None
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
                    for o in [o for o in s.objects if o.name.startswith("look ") and o.type == "LIGHT"]:
                        bpy.data.objects.remove(o)
                    if md != "shape" and not (flat and md == "color"):
                        _lamp("look key", cam, (-1.6, 1.9, 1.7), 1.5, 1.1, (1, .96, .9), target, rad)
                        _lamp("look rim", cam, (1.9, 1.2, -1.8), 1.3, 1.2, (.85, .93, 1), target, rad)
                f = os.path.join(tempfile.gettempdir(), "gde_%d.png" % os.getpid())
                w, h = size, int(size / aspect)
                _snap(f, w, h, samples)
                t = load(f)
                os.remove(f)
                write(t, 0, 0, label or (("%s " % md if md != "color" else "") + (v if isinstance(v, str) else "%g %g" % tuple(v))))
                out.append(t)
    finally:
        s.render.use_persistent_data = False
        q.back()
    return out


def sheet(path, obs=None, views=ALL, mode="color", size=400, cols=None, **kw):
    """Every side on one page. mode: "color", "clay", "shape" (black outline), "parts" (a colour for each object), "wires"; or a list."""
    t = tiles(obs, views, mode, size, **kw)
    return save(path, grid(t, min(cols or (4 if len(t) > 6 or len(t) == 4 else 3), len(t))))


def versus(path, old, new, views=("front-left", "left", "back", "front"), names=("before", "after"), size=520, mode="color"):
    """Old above new, the same views in the same light, each filling its frame. old and new are lists of objects (or what adopt() returned)."""
    rows = []
    for obs, label in ((old, names[0]), (new, names[1])):
        obs = [o for o in (obs.values() if isinstance(obs, dict) else obs) if o.type == "MESH"]
        was = {o: o.hide_render for o in obs}
        for o in obs:
            o.hide_render = False
        rows += tiles(obs, list(views), mode=mode, size=size, samples=48, label=label)
        for o, h in was.items():
            o.hide_render = h
    save(path, grid(rows, len(views)))
    print("picture:", path)


def closeup(path, at, r, views=("front", "front-left", "left", "above"), mode="color", size=520, obs=None, **kw):
    """One spot from several sides, large."""
    t = tiles(obs, views, mode, size, focus=at, r=r, **kw)
    return save(path, grid(t, min(len(t), 4)))


def photo(path, view=(35, 12), obs=None, light="studio", back="#8d8a86", lens=85, size=(1600, 1200), fill=.9, samples=160, key=1., floor=True, focus=None, r=None, exposure=0., bloom=None):
    """The portrait. light: "studio" (soft, shows everything), "drama" (dark, strong rim), "day" (sun and sky), "dusk" (low gold sun, blue
    shadow, so that lamps and windows glow), "night" (moon), "own" (the scene's lights, as you set them).
    back is the backdrop colour, kept exact, or a list of colours from top to bottom for a sky. fill above 1 goes closer. bloom is the haze round bright things."""
    s = bpy.context.scene
    obs = shown(obs)
    mid, rad, lo, hi = extent(obs)
    mid, rad = (mid if focus is None else np.asarray(focus, float)), (r or rad)
    own = light == "own"
    q = _Quiet(obs if not own else [o for o in s.objects], own)
    flat = is_flat(obs)
    added = []
    try:
        if view is None:                                # the scene's own camera, such as the one a picture was taken with
            cam = s.camera
            d = np.array(cam.matrix_world.translation) - mid
            turned = math.degrees(math.atan2(d[0], -d[1]))
        else:
            turned = VIEWS[view][0] if isinstance(view, str) else view[0]
            cam = camera(view, mid, rad, lens, size[0] / size[1], fill, fit=cloud(obs) if focus is None and not own else None)
            bpy.context.view_layer.update()
        if not own:
            s.world = bpy.data.worlds.get("look world") or bpy.data.worlds.new("look world")
            if floor and not flat:
                from . import parts
                R = rad * 14
                f = parts.put([(-R, -R, 0), (R, -R, 0), (R, R, 0), (-R, R, 0)], [(0, 1, 2, 3)], "look floor")
                tall = hi[2] - lo[2]
                level = 0. if -.12 * tall < lo[2] < 1.5 * tall else lo[2]       # models stand on z = 0; one dipping toe must not lift the rest
                if level == 0 and lo[2] < -.004 * tall and not own:
                    low = min(obs, key=lambda o: cloud([o])[:, 2].min())
                    print("photo: %s goes %.3g m below the floor (z = 0)" % (low.name, -lo[2]))
                f.location = (mid[0], mid[1], level)
                f["stage"], f.is_shadow_catcher = True, True
                added.append(f)
            if flat:
                _world((1, 1, 1))
            elif light == "day":
                _world((.35, .55, .95), (.55, .5, .42), .75)
                sun = bpy.data.objects.new("look sun", bpy.data.lights.new("look sun", "SUN"))
                s.collection.objects.link(sun)
                sun.data.energy, sun.data.angle, sun.data.color = 4.2 * key, .02, (1, .93, .8)
                sun.rotation_euler = (math.radians(48), 0, math.radians(turned - 50))
            elif light in ("dusk", "night"):
                w = dict(dusk=((.14, .22, .46), (.62, .36, .26), .85), night=((.02, .04, .10), (.03, .05, .09), .6))[light]
                _world(*w)
                for nm, tall, round_, power, col, soft in dict(
                        dusk=(("look sun", 76, 62, 3.4, (1, .56, .27), .03), ("look sky", 35, -120, .5, (.4, .55, 1), .6)),
                        night=(("look sun", 52, -60, .9, (.45, .6, 1), .04), ("look sky", 70, 130, .35, (.3, .45, .9), .3)))[light]:
                    sun = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN"))
                    s.collection.objects.link(sun)
                    sun.data.energy, sun.data.angle, sun.data.color = power * key, soft, col
                    sun.rotation_euler = (math.radians(tall), 0, math.radians(turned + round_))
            else:
                k = dict(studio=((.8, .85, .95), (.42, .4, .38), .5, 1.5, .5, 1.6), drama=((.1, .13, .2), (.04, .03, .03), .35, 1.9, .12, 3.2))[light]
                _world(k[0], k[1], k[2])
                _lamp("look key", cam, (-1.7, 1.8, 1.5), k[3] * key, 1.3, (1, .95, .88), mid, rad)
                _lamp("look fill", cam, (2.2, .3, 1.6), k[4] * key, 2.2, (.85, .92, 1), mid, rad)
                _lamp("look rim", cam, (1.5, 1.6, -2.), k[5] * key, 1.1, (.9, .95, 1), mid, rad)
                _lamp("look rim2", cam, (-2., .9, -1.8), k[5] * .45 * key, 1., (1, .9, .8), mid, rad)
            s.render.film_transparent = True
        if flat:
            s.view_settings.view_transform = "Standard"
        else:
            s.view_settings.view_transform = TONE
        s.view_settings.exposure = exposure
        f = os.path.join(tempfile.gettempdir(), "gde_h%d.png" % os.getpid())
        if own:
            _snap(f, *size, samples)
            a = load(f)
        else:
            a = _over(f, size, samples, back, flat)
        if os.path.exists(f):
            os.remove(f)
        bloom = (.5 if light in ("dusk", "night") else 0) if bloom is None else bloom
        return save(path, _bloom(a, bloom) if bloom else a)
    finally:
        for o in added:
            bpy.data.objects.remove(o)
        s.render.image_settings.color_mode = "RGB"
        q.back()


def _bloom(a, much):
    """Light spilling from the brightest spots, as an eye or a lens sees it."""
    a = np.asarray(a, np.float32)[:, :, :3]
    b = a * np.clip((a.max(2, keepdims=True) - .82) / .18, 0, 1) ** 2
    h, w = a.shape[:2]
    out = np.zeros_like(a)
    for k, g in ((8, .5), (24, .3), (64, .2)):
        small = resize(b, (w // k + 1, h // k + 1))
        for ax in (0, 1):
            for _ in range(2):
                small = (np.roll(small, 1, ax) + 2 * small + np.roll(small, -1, ax)) / 4
        big = resize(small, (w * 2, h * 2))
        y, x = np.clip((np.arange(h) * big.shape[0] / h).astype(int), 0, big.shape[0] - 1), np.clip((np.arange(w) * big.shape[1] / w).astype(int), 0, big.shape[1] - 1)
        out += big[y][:, x] * g
    return 1 - (1 - np.clip(a, 0, 1)) * (1 - np.clip(out * much * 1.6, 0, 1))


def _over(f, size, samples, back, flat):
    """Render on nothing, then lay it over a backdrop that fades a little toward the edges."""
    s = bpy.context.scene
    s.render.image_settings.color_mode = "RGBA"
    device()
    s.cycles.samples, s.cycles.use_denoising = samples, True
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = *size, 100
    s.render.image_settings.file_format, s.render.filepath, s.render.use_file_extension = "PNG", f, False
    s.render.image_settings.color_mode = "RGBA"
    steady(lambda: bpy.ops.render.render(write_still=True), seen=_something(f))
    im = bpy.data.images.load(f, check_existing=False)
    im.alpha_mode = "STRAIGHT"
    a = np.empty(size[0] * size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    a = a.reshape(size[1], size[0], 4)[::-1]
    hexa = lambda t: np.array([int(t.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    y, x = np.mgrid[-1:1:size[1] * 1j, -1:1:size[0] * 1j]
    v = 1.06 - .34 * np.clip((x * x + y * y) / 2, 0, 1) if not flat else np.ones_like(x)
    if isinstance(back, str):
        bg = np.clip(hexa(back)[None, None] * v[:, :, None], 0, 1)
    else:
        t = np.clip((y + 1) / 2, 0, 1)
        bg = np.stack([np.interp(t, np.linspace(0, 1, len(back)), [hexa(b)[i] for b in back]) for i in range(3)], 2)
    return a[:, :, :3] * a[:, :, 3:] + bg * (1 - a[:, :, 3:])


def strip(path, frames, views=("front-left",), obs=None, size=300, cols=8, **kw):
    """The same view through time: how to read a movement."""
    s, out = bpy.context.scene, []
    mids = []
    for f in frames:
        s.frame_set(int(f))
        mids.append(extent(obs)[:2])
    mid, r = np.mean([m[0] for m in mids], 0), max(m[1] for m in mids) * 1.02
    for v in views:
        for f in frames:
            s.frame_set(int(f))
            out += tiles(obs, [v], size=size, focus=mid, r=r, label="%s %d" % (v, f), samples=12, **kw)
    return save(path, grid(out, min(cols, len(frames))))


def film(path, start, end, view=(35, 10), obs=None, size=(960, 720), samples=24, fps=24, **kw):
    """A short video, if this Blender was built with ffmpeg."""
    s = bpy.context.scene
    obs = shown(obs)
    mid, r, _, _ = extent(obs)
    cam = camera(view, mid, r, aspect=size[0] / size[1], fill=.85)
    s.frame_start, s.frame_end, s.render.fps = start, end, fps
    _world((.62, .68, .78), (.3, .28, .27), .7)
    bpy.context.view_layer.update()
    ls = [_lamp("look key", cam, (-1.6, 1.9, 1.7), 1.5, 1.1, (1, .96, .9), mid, r), _lamp("look rim", cam, (1.9, 1.2, -1.8), 1.3, 1.2, (.85, .93, 1), mid, r)]
    device()
    s.cycles.samples, s.cycles.use_denoising = samples, True
    s.render.resolution_x, s.render.resolution_y = size
    s.render.image_settings.media_type = "VIDEO"
    s.render.image_settings.file_format = "FFMPEG"
    s.render.ffmpeg.format, s.render.ffmpeg.codec = "MPEG4", "H264"
    s.render.use_file_extension = False
    s.render.filepath = os.path.abspath(path)
    steady(lambda: bpy.ops.render.render(animation=True))
    for l in ls:
        bpy.data.objects.remove(l)
    s.render.image_settings.media_type = "IMAGE"
    return path
