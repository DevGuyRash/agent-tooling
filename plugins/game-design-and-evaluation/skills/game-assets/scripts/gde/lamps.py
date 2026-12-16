"""Light a scene like a picture of it.

What a camera sees is a sum: so much of the sky, so much of the sun, so much of each lamp. Photograph the scene once with
each of them alone in plain white, and how strong and what colour each has to be is arithmetic. Where a lamp belongs is found the same
way, by trying thousands of places on paper and photographing only the best."""
import math
import os
import tempfile

import bpy
import numpy as np
from mathutils import Vector

from . import look
from .coat import GREY, _linear

WIDE = 192


def _pass(kind, w, h, samples):
    """One small photograph in real light, nothing bent for the eye. Returns light and where there is something to see."""
    s = bpy.context.scene
    path = os.path.join(tempfile.gettempdir(), "lamps-%d.exr" % os.getpid())
    s.render.filepath, s.cycles.samples = path, samples
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path, check_existing=False)
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    os.remove(path)
    a = a.reshape(h, w, 4)[::-1]
    return np.nan_to_num(a[..., :3]).astype(np.float64), a[..., 3] > .9


def _shown(node):
    """A material that shows one fact about the surface as plain light."""
    m = bpy.data.materials.new("lamps " + node)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    out, glow = t.nodes.new("ShaderNodeOutputMaterial"), t.nodes.new("ShaderNodeEmission")
    t.links.new(glow.outputs[0], out.inputs[0])
    if node == "far":
        part, shift = t.nodes.new("ShaderNodeNewGeometry").outputs["Position"], (1000, 1000, 1000)
    else:
        part, shift = t.nodes.new("ShaderNodeNewGeometry").outputs["Normal"], (2, 2, 2)
    add = t.nodes.new("ShaderNodeVectorMath")
    add.inputs[1].default_value = shift         # light can't be negative
    t.links.new(part, add.inputs[0])
    t.links.new(add.outputs[0], glow.inputs[0])
    return m, shift[0]


def solve(A, b, weight, rounds=8):
    """How much of each column makes b, never less than nothing. What fits badly counts for less each round: there the model and the picture show different things."""
    w = weight.copy()
    x = np.zeros(A.shape[1])
    for _ in range(rounds):
        W = w[:, None] * A
        G, g = W.T @ W + np.eye(A.shape[1]) * 1e-6 * max(1e-9, np.trace(W.T @ W) / A.shape[1]), W.T @ (w * b)
        x = np.maximum(x, 0) + 1e-9
        for _ in range(300):                    # multiplicative steps keep every share positive
            x *= np.maximum(g, 0) / np.maximum(G @ x, 1e-12) if (G >= 0).all() else 1
        off = np.abs(A @ x - b) * weight
        w = weight / (1 + (off / max(np.median(off) * 2, 1e-6)) ** 2) ** .5
    return x


def _soft(a, reach):
    """Blurred a little: light changes slowly, and a painting never has its edges exactly where the model has them."""
    k = np.exp(-.5 * (np.arange(-2 * reach, 2 * reach + 1) / reach) ** 2)
    k /= k.sum()
    for axis in (0, 1):
        pad = np.pad(a, [(2 * reach,) * 2 if i == axis else (0, 0) for i in range(a.ndim)], mode="edge")
        a = sum(w * np.take(pad, np.arange(i, i + a.shape[axis]), axis) for i, w in enumerate(k))
    return a


def like(picture, out, most=6, keep=True):
    """Set every lamp, the sun and the sky so the scene's own camera sees what the picture shows."""
    s = bpy.context.scene
    cam = s.camera
    if not cam:
        raise SystemExit("the scene has no camera of its own. Add one where the picture was painted from, so the two show the same thing")
    art = look.load(picture)[..., :3]
    asp = s.render.resolution_x * s.render.pixel_aspect_x / (s.render.resolution_y * s.render.pixel_aspect_y)
    if abs(art.shape[1] / art.shape[0] / asp - 1) > .02:            # the camera takes the shape of the picture
        asp = art.shape[1] / art.shape[0]
        s.render.resolution_x, s.render.resolution_y = art.shape[1], art.shape[0]
    w, h = WIDE, round(WIDE / asp)
    rows, cols = np.linspace(0, art.shape[0], h + 1).astype(int), np.linspace(0, art.shape[1], w + 1).astype(int)
    lin = _linear(art)
    want = np.stack([np.add.reduceat(np.add.reduceat(lin[..., i], rows[:-1], 0), cols[:-1], 1) for i in range(3)], -1) / (np.diff(rows)[:, None] * np.diff(cols)[None])[..., None]

    was = dict(x=s.render.resolution_x, y=s.render.resolution_y, p=s.render.resolution_percentage, engine=s.render.engine, film=s.render.film_transparent, path=s.render.filepath,
               fmt=s.render.image_settings.file_format, view=s.view_settings.view_transform)
    look.device()
    s.render.engine = "CYCLES"
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w, h, 100
    s.render.image_settings.file_format, s.render.image_settings.color_mode, s.render.image_settings.color_depth = "OPEN_EXR", "RGBA", "32"
    s.render.use_file_extension, s.render.film_transparent = False, True
    s.cycles.use_denoising, s.cycles.max_bounces, s.cycles.use_adaptive_sampling = True, 3, False
    mixes = s.render.use_compositing
    layer = bpy.context.view_layer

    # ---- what the camera sees: where, which way it faces, what colour it is in white light from everywhere, and what glows by itself
    lamps = [o for o in s.objects if o.type == "LIGHT" and not o.hide_render] if keep else []
    for o in s.objects:
        if o.type == "LIGHT":
            o.hide_render = True
    world = s.world
    white = bpy.data.worlds.new("lamps white")
    white.use_nodes = True
    bg = next(n for n in white.node_tree.nodes if n.type == "BACKGROUND")
    s.world = white

    def sky(power):
        bg.inputs[0].default_value, bg.inputs[1].default_value = (1, 1, 1, 1), power
    sky(0)
    s.cycles.use_denoising = s.render.use_compositing = False
    facts = {}
    for kind in ("far", "way"):
        layer.material_override, shift = _shown(kind)
        a, there = _pass(kind, w, h, 1)
        facts[kind] = a - shift
    layer.material_override = None
    s.cycles.use_denoising, s.render.use_compositing = True, mixes       # its own mist stays: what it lets through adds up like any light
    glow, _ = _pass("glow", w, h, 8)
    sky(1)
    full, _ = _pass("sky", w, h, 24)
    full = full - glow
    sky(0)
    P, N = facts["far"], facts["way"]
    ok = there & (full.max(-1) > 1e-3)
    if ok.mean() < .05:
        raise SystemExit("its camera sees hardly anything. Aim it at the scene first")
    tint = full / np.maximum(full.max(-1, keepdims=True), 1e-6)     # its own colour, whatever the depth of the hollow it's in
    eye = np.array(cam.matrix_world.translation)
    size = np.median(np.linalg.norm(P[ok] - eye, axis=1))
    b = np.clip(want - glow, 0, None)
    heavy = 1 / (want.mean(-1) + .05)

    def alone(lamp):
        lamp.hide_render = False
        a, _ = _pass("lamp", w, h, 16)
        lamp.hide_render = True
        return np.clip(a - glow, 0, None)

    def new(kind, name, at, toward=None):
        l = bpy.data.objects.new(name, bpy.data.lights.new(name, kind))
        s.collection.objects.link(l)
        l.location = Vector(at)
        if toward is not None:
            l.rotation_euler = (Vector(toward)).to_track_quat("-Z", "Y").to_euler()
        l.data.energy = 1 if kind == "SUN" else 100
        return l

    reach, eased = max(2, round(WIDE * .025)), {}
    target = _soft(b * ok[..., None], reach)

    def fit(bases):
        """Strength per colour channel for every light, and how far off the sum is, in shares of the picture's own light."""
        for a in bases:
            if id(a) not in eased:
                eased[id(a)] = a, _soft(a * ok[..., None], reach)
        X, E = [], np.zeros((h, w))
        for c in range(3):
            A = np.stack([eased[id(a)][1][..., c][ok] for a in bases], 1)
            x = solve(A, target[..., c][ok], heavy[ok])
            X.append(x)
            E[ok] += np.abs(A @ x - target[..., c][ok]) * heavy[ok] / 3
        return np.array(X), E
    bases, names = [full], [None]
    for o in lamps:
        o.data.color = (1, 1, 1)
        o["was"] = o.data.energy
        o.data.energy = 1 if o.data.type == "SUN" else 100
        bases.append(alone(o))
        names.append(o)
    # ---- the sun: every direction on paper, the best few for real
    up = np.array([(math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)) for e in np.radians((12, 25, 40, 58, 78)) for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)])
    X, E = fit(bases)
    start = float(np.median(E[ok]))
    if not any(o.data.type == "SUN" for o in lamps):
        tries = []
        for d in up:
            paper = tint * np.clip(N @ d, 0, None)[..., None]
            tries.append(np.median(fit(bases + [paper])[1][ok]))
        best = None
        for i in np.argsort(tries)[:6]:
            l = new("SUN", "Sun", (0, 0, 0), -up[i])
            a = alone(l)
            e = float(np.median(fit(bases + [a])[1][ok]))
            if best is None or e < best[0]:
                if best:
                    bpy.data.objects.remove(best[1])
                best = (e, l, a)
            else:
                bpy.data.objects.remove(l)
        if best[0] < start * .93:
            bases.append(best[2])
            names.append(best[1])
        else:
            bpy.data.objects.remove(best[1])
    X, E = fit(bases)
    # ---- lamps: where the picture is still brighter than this, something shines that the scene doesn't have
    made = 0
    while made < most:
        left = np.clip(b - sum(a * X[:, i] for i, a in enumerate(bases)), 0, None)
        pull = (left @ GREY) * heavy * ok
        soft = pull.copy()
        for axis in (0, 1):
            soft = sum(np.roll(soft, k, axis) for k in range(-4, 5)) / 9
        tries, now = [], float(np.mean(np.minimum(E[ok], 1)))
        for spot in np.argsort(soft.ravel())[::-1][:1200:60]:
            y, x = divmod(int(spot), w)
            if not ok[y, x]:
                continue
            for away in (.03, .08, .2):
                at = P[y, x] + N[y, x] * size * away
                d = at - P
                dist = np.linalg.norm(d, axis=-1)
                paper = tint * (np.clip((d * N).sum(-1) / np.maximum(dist, 1e-6), 0, None) / np.maximum(dist, size * .01) ** 2)[..., None]
                tries.append((float(np.mean(np.minimum(fit(bases + [paper])[1][ok], 1))), tuple(at)))
        if not tries:
            break
        tries.sort()
        best = None
        for _, at in tries[:3]:
            l = new("POINT", "Lamp %d" % (made + 1), at)
            l.data.shadow_soft_size = size * .01
            a = alone(l)
            e = float(np.mean(np.minimum(fit(bases + [a])[1][ok], 1)))
            if best is None or e < best[0]:
                if best:
                    bpy.data.objects.remove(best[1])
                best = (e, l, a)
            else:
                bpy.data.objects.remove(l)
        if best[0] > now * .97:
            bpy.data.objects.remove(best[1])
            break
        bases.append(best[2])
        names.append(best[1])
        made += 1
        X, E = fit(bases)

    # ---- set them
    def hexed(c):
        c = np.clip(c / max(c.max(), 1e-9), 0, 1)
        return "#%02x%02x%02x" % tuple(np.round(np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055) * 255).astype(int))
    power, told = X.max(0), []
    reach = [float(np.median(a[ok] @ GREY) * power[i] + np.percentile(a[ok] @ GREY, 98) * power[i]) for i, a in enumerate(bases)]
    bg.inputs[0].default_value, bg.inputs[1].default_value = (*(X[:, 0] / max(power[0], 1e-9)), 1), float(power[0])
    told.append("sky %.2f %s" % (power[0], hexed(X[:, 0])))
    for i, o in enumerate(names):
        if o is None:
            continue
        if reach[i] < .01 * max(reach):
            told.append("%s adds nothing you can see, so it's off" % o.name)
            continue
        o.hide_render = False
        o.data.color = X[:, i] / max(power[i], 1e-9)
        o.data.energy *= float(power[i])
        told.append("%s %s, %.3g %s, %s" % (o.name, hexed(X[:, i]), o.data.energy, "W/m2" if o.data.type == "SUN" else "W", "from %.0f degrees up" % math.degrees(math.asin(max(-1, min(1, (o.matrix_world.to_3x3() @ Vector((0, 0, 1))).z)))) if o.data.type == "SUN" else "at %.2f,%.2f,%.2f" % tuple(o.location)))
        if o.data.type != "SUN":
            lum = float(X[:, i] @ GREY) * 100 / (4 * math.pi ** 2)
            o.data.use_custom_distance, o.data.cutoff_distance = True, max(size * .1, math.sqrt(lum / .01))
    after = float(np.median(E[ok]))
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = was["x"], was["y"], was["p"]
    s.render.engine, s.render.film_transparent, s.render.filepath = was["engine"], was["film"], was["path"]
    s.render.image_settings.file_format = was["fmt"]
    s.view_settings.view_transform, s.view_settings.look, s.view_settings.exposure, s.view_settings.gamma = "Standard", "None", 0, 1
    print("the picture's light, missed by %.0f%% before and %.0f%% now at half of all places" % (start * 100, after * 100))
    print("\n".join("  " + t for t in told))
    return dict(before=start, after=after)
