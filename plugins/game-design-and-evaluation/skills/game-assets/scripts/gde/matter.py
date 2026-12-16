"""Matter: what things are made of. Every material here bakes into game textures.

    brass = make("brass", "#a8772e", rough=(.22,.5), metal=1, wear="#e9c77a", grime="#2b1a0c", bump=.15, size=.2)
    skin  = painted("skin", bump=.4, grain=.01, milk=.15)     # uses the colour painted on clay

size is how big the object is in metres: every pattern scales from it.
wear shows on outside edges, grime sits in corners, dust (or snow, moss) lies on what faces up.
"""
import bpy
import numpy as np
from .clay import rgb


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

    def math(self, op, a, b=0, c=None, clamp=False):
        n = self.add("Math", dict(operation=op, use_clamp=clamp), i0=a, i1=b)
        if c is not None:
            self.put(n, "i2", c)
        return n.outputs[0]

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


def _swatch(picture):
    """A flat picture of some stuff as a tile without seams, holding how much each spot differs from what's around it."""
    path, box = (picture, (0, 0, 1, 1)) if isinstance(picture, str) else picture
    key = "%s %s" % (path, tuple(round(v, 4) for v in box))
    if key in bpy.data.images:
        return bpy.data.images[key]
    im = bpy.data.images.load(bpy.path.abspath(path), check_existing=True)
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)[::-1, :, :3].astype(float)
    if not im.is_float:
        a = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
    x0, y0, x1, y1 = box
    n = int(min((x1 - x0) * w, (y1 - y0) * h) * .96)            # a little inside, clear of any border
    if n < 32:
        raise ValueError("box is (left, top, right, bottom) in parts of the picture, 0..1, and needs at least 32 pixels")
    left, top = int((x0 + x1) / 2 * w - n / 2), int((y0 + y1) / 2 * h - n / 2)
    a = a[top:top + n, left:left + n]

    def wide(x, reach):
        f = np.exp(-2 * (np.pi * reach) ** 2 * (np.fft.fftfreq(n)[:, None] ** 2 + np.fft.rfftfreq(n)[None] ** 2))
        return np.fft.irfft2(np.fft.rfft2(x, axes=(0, 1)) * f[..., None], (n, n), axes=(0, 1))
    # The seam of the picture lies on its border and that of a copy moved by half lies in its middle. Take each where it has none.
    half = np.roll(a, (n // 2, n // 2), (0, 1))
    t = np.abs(np.linspace(-1, 1, n))
    edge = (np.maximum(t[:, None], t[None]) - .62) / .3
    k = np.clip((edge.clip(0, 1) - .5) * 3 + .5 + np.where((edge > 0) & (edge < 1), wide(half - a, 2).mean(2) * 4, 0), 0, 1)[..., None]
    a = a * (1 - k) + half * k
    a = (a / np.maximum(wide(a, n / 6), 1e-3)).clip(0, 3)
    a /= a.mean((0, 1))
    tile = bpy.data.images.new(key, n, n, alpha=False, float_buffer=True)
    tile.colorspace_settings.name = "Non-Color"
    tile.pixels.foreach_set(np.dstack([a / 2, np.ones((n, n))])[::-1].astype(np.float32).ravel())
    tile.pack()
    return tile


def make(name, color="#808080", rough=.5, metal=0., *, size=1., color2=None, vary=.25, kind=None, swatch=None, grain=None,
         bump=None, wear=None, wear_rough=None, wear_much=.5, grime=None, grime_much=.5, dust=None, dust_much=.5,
         glow=None, glow_power=4., clear=0., ior=1.45, milk=0., milk_color=None, coat=0., sheen=0., paint=False, axis="z"):
    """color2 and vary: a second colour drifting through the first. rough may be a (low, high) pair that drifts too.
    kind: None, "wood", "brushed", "scratched", "hammered", "leather", "cloth", "knit", "crackle", "stone", "pores", "scales", "rust".
    swatch: a picture of the stuff itself seen flat on, or (picture, (left, top, right, bottom)) for a part of one in 0..1. It lies evenly over
    the colours the part has, so your own marks stay crisp. Best for what is the same all over: scales, weave, hide, bark, grain.
    grain: the size in metres of that pattern, or how wide the whole swatch is. bump: how deep it goes, 0..1; left out, what suits the kind. paint=True starts from colour painted on the mesh."""
    if bump is None:
        bump = dict(wood=.22, hammered=.5, leather=.45, cloth=.35, knit=.5, stone=.45, pores=.35, scales=.45, rust=.3).get(kind, .1)
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)      # the same name is remade in place
    n = Nodes(m)
    out = n.add("OutputMaterial")
    b = n.add("BsdfPrincipled")
    n.t.links.new(b.outputs[0], out.inputs[0])
    pos = n.add("TexCoord").outputs["Object"]
    g = grain or size * .03
    lo, hi = rough if hasattr(rough, "__len__") else (rough - .06, rough + .06)

    def noise(scale, detail=6, rough_=.6, vec=pos, warp=0):
        return n.add("TexNoise", Vector=vec, Scale=1 / scale, Detail=detail, Roughness=rough_, Distortion=warp).outputs[0]

    def stretch(x, y, z):
        return n.add("Mapping", Vector=pos, Scale=(x, y, z)).outputs[0]
    along = {"x": (.06, 1, 1), "y": (1, .06, 1), "z": (1, 1, .06)}[axis]
    drift = noise(size * .3)
    fine = noise(g, 8)
    base = rgb(color)
    rf = n.ramp(n.math("ADD", n.math("MULTIPLY", drift, .6), n.math("MULTIPLY", fine, .4)), .35, .65, lo, hi)
    mt = metal
    glow_mask = None
    if paint:
        c = n.add("VertexColor", dict(layer_name="Col")).outputs[0]
        s = n.add("SeparateColor", Color=n.add("VertexColor", dict(layer_name="Surf")).outputs[0])
        rf = n.math("ADD", s.outputs[0], n.math("SUBTRACT", rf, (lo + hi) / 2), clamp=True)
        mt, glow_mask = s.outputs[1], s.outputs[2]
        c = n.mix(n.ramp(fine, .3, .7, 0, vary * .5), c, n.mix(1, c, (.45, .45, .45), "MULTIPLY"))
    else:
        c2 = rgb(color2) if color2 is not None else base * (1 - .55 * vary)
        c = n.mix(n.ramp(drift, .38, .62), base, c2)
        c = n.mix(n.ramp(fine, .35, .7, 0, vary * .6), c, n.mix(1, c, (.5, .5, .5), "MULTIPLY"))
    h = fine                                        # the height that becomes bump
    if swatch is not None:
        g = grain or size * .3
        tile = n.add("TexImage", dict(image=_swatch(swatch), projection="BOX", projection_blend=.25),
                     Vector=n.add("Mapping", Vector=pos, Scale=(1 / g,) * 3).outputs[0]).outputs[0]
        c = n.add("VectorMath", dict(operation="MULTIPLY"), i0=c, i1=n.add("VectorMath", dict(operation="SCALE"), i0=tile, Scale=2).outputs[0]).outputs[0]
        h = n.add("RGBToBW", Color=tile).outputs[0]
        g *= .04                                        # its relief is as deep as its details are wide, not the whole patch
    elif kind == "wood":
        w = n.add("TexWave", dict(bands_direction={"x": "Y", "y": "X", "z": "X"}[axis]), Vector=stretch(*[max(v, .12) for v in along]),
                  Scale=.35 / g, Distortion=7, Detail=3, Detail_Scale=1.2).outputs[1]
        fib = noise(g * .5, 5, vec=stretch(*along))
        c = n.mix(n.math("MULTIPLY", w, .55), c, n.mix(1, c, (.42, .34, .28), "MULTIPLY"))
        c = n.mix(n.ramp(fib, .4, .7, 0, .5), c, n.mix(1, c, (.5, .45, .4), "MULTIPLY"))
        h = n.math("ADD", n.math("MULTIPLY", w, .4), fib)
    elif kind == "brushed":
        h = noise(g * .4, 4, vec=stretch(*along))
        rf = n.math("ADD", rf, n.ramp(h, .3, .7, -.1, .12))
    elif kind in ("hammered", "stone", "leather", "pores", "scales", "crackle"):
        warped = n.add("VectorMath", dict(operation="ADD"), i0=pos, i1=n.add("VectorMath", dict(operation="SCALE"), i0=n.add(
            "TexNoise", Vector=pos, Scale=.6 / g, Detail=3).outputs[1], Scale=g * (.7 if kind != "scales" else .15)).outputs[0]).outputs[0]
        v = n.add("TexVoronoi", dict(feature="DISTANCE_TO_EDGE" if kind in ("leather", "crackle", "scales") else "SMOOTH_F1"), Vector=warped, Scale=1 / g).outputs[0]
        if kind == "crackle":                       # fine dark lines in a smooth glaze
            line = n.ramp(v, .0, .022, 1, 0)
            c = n.mix(n.math("MULTIPLY", line, n.ramp(noise(g * 2.5, 2), .35, .65, .05, .6)), c, n.mix(1, c, (.42, .30, .19), "MULTIPLY"))
            h = n.math("ADD", n.math("MULTIPLY", line, -.25), n.math("MULTIPLY", drift, .1))
        elif kind == "leather":
            h = n.math("ADD", n.ramp(v, 0, .14), n.math("MULTIPLY", fine, .4))
            c = n.mix(n.ramp(v, 0, .12, .5, 0), c, n.mix(1, c, (.4, .36, .34), "MULTIPLY"))
        elif kind == "scales":
            h = n.math("POWER", n.ramp(v, 0, .24), .8)       # rounded, with only a breath of dark between them
            c = n.mix(n.ramp(v, 0, .16, .34, 0), c, n.mix(1, c, (.36, .36, .36), "MULTIPLY"))
        elif kind == "stone":
            h = n.math("ADD", n.math("MULTIPLY", noise(g * 3, 10, .68, warp=.6), 1.4), n.math("MULTIPLY", v, .4))
            c = n.mix(n.ramp(h, .7, 1.3, .5, 0), c, n.mix(1, c, (.45, .43, .42), "MULTIPLY"))
        elif kind == "pores":
            h = n.math("ADD", n.ramp(v, .1, .5), n.math("MULTIPLY", fine, .5))
        else:
            h = v
    elif kind == "scratched":                       # handled metal: fine marks every way, some deep
        marks = None
        for turn_, thin, at_ in ((0, 1., .66), (.9, .7, .68), (1.9, 1.3, .7), (2.6, .6, .7)):
            mp = n.add("Mapping", Vector=pos, Rotation=(turn_, turn_ * .7, turn_ * 1.7), Scale=(1, 1, .035)).outputs[0]
            k = n.ramp(n.add("TexNoise", Vector=mp, Scale=1.6 / (g * thin), Detail=2, Roughness=.5).outputs[0], at_, at_ + .05)
            marks = k if marks is None else n.math("MAXIMUM", marks, k)
        marks = n.math("MULTIPLY", marks, n.ramp(noise(size * .12, 4), .4, .62, .1, 1))
        rf = n.math("ADD", rf, n.math("MULTIPLY", marks, .16), clamp=True)
        c = n.mix(n.math("MULTIPLY", marks, .55), c, n.mix(1, c, (1.5, 1.5, 1.5), "MULTIPLY"))
        h = n.math("SUBTRACT", n.math("MULTIPLY", fine, .35), marks)
    elif kind in ("cloth", "knit"):
        s = 1 / g
        wv = [n.add("TexWave", dict(bands_direction=d, wave_profile="SIN"), Vector=pos, Scale=s * .5, Distortion=.6, Detail=2, Detail_Scale=2).outputs[1] for d in "XZ"]
        h = n.math("MAXIMUM", *wv) if kind == "cloth" else n.math("MULTIPLY", wv[0], n.math("ADD", wv[1], .35))
        c = n.mix(n.ramp(h, .2, .9, .55, 0), c, n.mix(1, c, (.45, .45, .45), "MULTIPLY"))
        sheen = sheen or .4
    elif kind == "rust":
        r = n.ramp(noise(size * .16, 12, .72), .44, .56)
        rc = n.mix(n.ramp(noise(g, 10), .35, .65), rgb("#7a3413"), rgb("#2c130a"))
        c, rf = n.mix(r, c, rc), n.math("ADD", rf, n.math("MULTIPLY", r, .45), clamp=True)
        mt = n.math("MULTIPLY", n.math("SUBTRACT", 1, r), mt)
        h = n.math("ADD", n.math("MULTIPLY", r, .8), n.math("MULTIPLY", fine, n.math("ADD", r, .15)))
    reach = size * .035
    if grime is not None:
        ao = n.add("AmbientOcclusion", dict(samples=8), Distance=reach * 2.2).outputs["AO"]
        k = n.ramp(n.math("ADD", ao, n.math("MULTIPLY", n.math("SUBTRACT", noise(size * .07, 8), .5), .8)), .88 - .5 * (1 - grime_much), .25, 0, .9)
        c, rf = n.mix(k, c, rgb(grime)), n.math("ADD", rf, n.math("MULTIPLY", k, .3), clamp=True)
        if metal:
            mt = n.math("MULTIPLY", mt, n.math("SUBTRACT", 1, n.math("MULTIPLY", k, .7)))
    if wear is not None:
        inside = n.add("AmbientOcclusion", dict(samples=8, inside=True), Distance=reach * .55).outputs["AO"]
        chips = n.math("MULTIPLY", n.math("SUBTRACT", noise(size * .045, 9, .7), .5), 1.1)
        k = n.ramp(n.math("ADD", n.math("SUBTRACT", 1, inside), chips), .72 - .45 * wear_much, .86 - .45 * wear_much)
        c = n.mix(k, c, rgb(wear))
        rf = n.mix(k, rf, (wear_rough if wear_rough is not None else max(lo - .05, .12),) * 3)
        if not metal:
            mt = n.math("MULTIPLY", k, 1. if wear_rough is None else 0)
        h = n.math("SUBTRACT", h, n.math("MULTIPLY", k, .8))
    if dust is not None:
        nz = n.add("SeparateXYZ", Vector=n.add("NewGeometry").outputs["Normal"]).outputs[2]
        k = n.ramp(n.math("ADD", nz, n.math("MULTIPLY", n.math("SUBTRACT", noise(size * .09, 8), .5), 1.1)), 1 - .9 * dust_much, 1.25 - .9 * dust_much)
        c, rf = n.mix(k, c, rgb(dust)), n.mix(k, rf, (.85,) * 3)
        mt = n.math("MULTIPLY", mt, n.math("SUBTRACT", 1, k)) if metal else mt
    n.put(b, "Base Color", c)
    n.put(b, "Roughness", rf)
    n.put(b, "Metallic", mt)
    if bump:
        n.put(b, "Normal", n.add("Bump", Strength=min(1, bump * 2), Distance=g * .35 * max(bump, .05) * 2, Height=h).outputs[0])
    if glow is not None or glow_mask is not None:
        n.put(b, "Emission Color", rgb(glow) if glow is not None else c)
        n.put(b, "Emission Strength", glow_power if glow_mask is None else n.math("MULTIPLY", glow_mask, glow_power))
    for k, v in (("Transmission Weight", clear), ("IOR", ior), ("Coat Weight", coat), ("Sheen Weight", sheen)):
        n.put(b, k, v)
    if coat:
        n.put(b, "Coat Roughness", .06)
    if milk:
        n.put(b, "Subsurface Weight", milk)
        n.put(b, "Subsurface Scale", size * .05)
        n.put(b, "Subsurface Radius", rgb(milk_color) if milk_color else (1, .35, .2))
    for k, v in (("clear", clear), ("ior", ior), ("coat", coat), ("sheen", sheen), ("milk", milk)):
        m[k] = float(v)
    m["flat_color"] = [float(x) for x in base]
    m["flat_rough"] = float((lo + hi) / 2)
    m["painted"] = bool(paint)
    m.diffuse_color = (*base, 1)
    return m


def _laid(o, me, P, V):
    """Where on the piece each corner of a part lies, 0..1 across and up."""
    N, area = np.empty(len(me.polygons) * 3, np.float32), np.empty(len(me.polygons), np.float32)
    me.polygons.foreach_get("normal", N)
    me.polygons.foreach_get("area", area)
    N = N.reshape(-1, 3)
    if area[np.abs(N).max(1) > .985].sum() > .7 * area.sum():        # boxes and boards: each face takes the piece straight on
        Q = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", Q)
        Q = Q.reshape(-1, 3)
        Q = ((Q - Q.min(0)) / np.maximum(np.ptp(Q, 0), 1e-9))[V]
        side = np.repeat(np.abs(N).argmax(1), [p.loop_total for p in me.polygons])[:, None]
        return np.where(side == 0, Q[:, [1, 2]], np.where(side == 1, Q[:, [0, 2]], Q[:, [0, 1]]))
    # Everything else is wrapped round its longest way and mirrored where it meets itself, so no edge shows anywhere on it.
    mid = (P.min(0) + P.max(0)) / 2
    size, ways = np.linalg.eigh(np.cov((P - P.mean(0)).T))
    long = ways[:, 2] if size[2] > 1.4 * size[1] else np.array((0., 0, 1))
    if long[np.abs(long).argmax()] < 0:
        long = -long
    lies = abs(long[2]) < .7                                         # lying down: along it is across the piece, and up stays up
    a = np.array((0., 0, 1)) if lies else np.array((1., 0, 0))
    a = a - long * (a @ long)
    a /= np.linalg.norm(a)
    b = np.cross(long, a)
    x, y, t = ((P - mid) @ w for w in (a, b, long))
    x, y, t = (w / max(np.abs(w).max(), 1e-9) for w in (x, y, t))
    round_ = 1 - np.abs(np.arctan2(y, x)) / np.pi                    # 1 on the side a points to, 0 opposite, the same on both halves
    down = .5 + .5 * t * (1 + .4 * (1 - np.minimum(np.hypot(x, y), 1))) / 1.4     # the ends get a share too, or the piece smears across them
    return (np.stack([down, round_], 1) if lies else np.stack([round_, down], 1))[V]


def cover(obs, picture, box, name=None, rough=.7, metal=0., bump=.15, glow=0., turned=0, tint="#ffffff"):
    """Paint parts with a piece of a picture: brushwork, fur, rock, bark, cloth straight from a painting of the thing. box=(left, top, right, bottom) in its
    pixels, taken from inside the part you are covering. Each part shows the piece once across its front and once across its back, or along each flank if it
    lies down, with what is up in the picture up on the part. So give each limb, lock and stone a piece of its own. turned=90 lays strokes the other way.
    tint darkens or shifts it."""
    from . import parts
    im = bpy.data.images.load(bpy.path.abspath(picture), check_existing=True)
    l, t, r, b = box
    w, h = im.size
    if not (0 <= l < r <= w and 0 <= t < b <= h):
        raise ValueError("box is (left, top, right, bottom) in pixels of a %d x %d picture" % (w, h))
    key = name or "%s %d %d %d %d" % (bpy.path.display_name_from_filepath(picture), l, t, r, b)
    m = bpy.data.materials.get(key) or bpy.data.materials.new(key)
    n = Nodes(m)
    c = n.add("TexImage", dict(image=im, extension="EXTEND"), Vector=n.add("UVMap", dict(uv_map="UVMap")).outputs[0]).outputs[0]
    tone = n.mix(1, c, rgb(tint), "MULTIPLY")
    shade = n.add("BsdfPrincipled", Base_Color=tone, Roughness=rough, Metallic=metal)
    if bump:
        n.put(shade, "Normal", n.add("Bump", Strength=bump, Distance=.01, Height=n.add("RGBToBW", Color=c).outputs[0]).outputs[0])
    if glow:
        n.put(shade, "Emission Color", tone)
        n.put(shade, "Emission Strength", glow)
    n.t.links.new(shade.outputs[0], n.add("OutputMaterial").inputs[0])
    m["flat_rough"] = float(rough)
    for o in obs if isinstance(obs, (list, tuple)) else [obs]:
        me = o.data
        V = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", V)
        uv = _laid(o, me, parts.points(o), V)
        if turned % 180:
            uv = uv[:, ::-1]
        uv = np.stack([(l + uv[:, 0] * (r - l)) / w, 1 - (b - uv[:, 1] * (b - t)) / h], 1)
        layer = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
        layer.data.foreach_set("uv", uv.astype(np.float32).ravel())
        layer.active = layer.active_render = True
        me.materials.clear()
        me.materials.append(m)
    return obs


def painted(name="painted", **kw):
    """The material for clay: colour, roughness, metal and glow come from what was painted on it."""
    kw = {"rough": (.44, .56), "vary": .15, "bump": None if kw.get("kind") else .08, **kw}
    return bpy.data.materials.get(name) if not kw.get("fresh") and name == "painted" and bpy.data.materials.get(name) else make(
        name, paint=True, **{k: v for k, v in kw.items() if k != "fresh"})


def glass(name="glass", color="#ffffff", rough=.03, ior=1.45, **kw):
    return make(name, color, rough=(rough, rough), clear=1., ior=ior, vary=0, bump=0, **kw)


def glow(name, color, power=6.):
    return make(name, color, glow=color, glow_power=power, vary=0, bump=0, rough=.5)


def flat(name, color="#ffffff", paint=False):
    """One unlit colour: drawings, cartoons, ink. paint=True shows the colours painted on the clay instead."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    n = Nodes(m)
    n.t.links.new(n.add("Emission", Color=n.add("VertexColor", dict(layer_name="Col")).outputs[0] if paint else rgb(color), Strength=1).outputs[0], n.add("OutputMaterial").inputs[0])
    m["flat"], m["flat_color"] = True, [float(x) for x in rgb(color)]
    m["painted"] = bool(paint)
    m.diffuse_color = (*rgb(color), 1)
    return m


def toon(name, color, shade=None, light=None, at=(.35, .8), paint=False):
    """Two or three flat tones that follow the light, EEVEE or Cycles. `at` is where each tone begins.
    Without shade, the dark tone is the colour deepened and turned toward blue."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    n = Nodes(m)
    c = rgb(color)
    s = rgb(shade) if shade is not None else c * (.42, .4, .55)
    nrm = n.add("NewGeometry").outputs["Normal"]
    key = n.add("Attribute", dict(attribute_type="VIEW_LAYER", attribute_name="toon_light")).outputs["Vector"]
    lit = n.add("VectorMath", dict(operation="DOT_PRODUCT"), i0=nrm, i1=key).outputs["Value"]
    lit = n.math("ADD", n.math("MULTIPLY", lit, .5), .5)
    base = n.add("VertexColor", dict(layer_name="Col")).outputs[0] if paint else c
    dark = n.mix(1, base, (.42, .4, .55), "MULTIPLY") if paint else s
    x = n.mix(n.ramp(lit, at[0] - .015, at[0] + .015), dark, base)
    if light is not None:
        x = n.mix(n.ramp(lit, at[1] - .015, at[1] + .015), x, rgb(light))
    n.t.links.new(n.add("Emission", Color=x, Strength=1).outputs[0], n.add("OutputMaterial").inputs[0])
    m["flat"], m["flat_color"] = True, [float(v) for v in c]
    m["painted"] = bool(paint)
    m.diffuse_color = (*c, 1)
    vl = bpy.context.view_layer
    if "toon_light" not in vl:
        vl["toon_light"] = [-.45, -.6, .66]
    return m


def ink_room(P, others, width):
    """0..1 for each point: how much outline it may carry. It thins to nothing where another part is near, so a line
    never scratches into a neighbour; ink_joints draws the crossing itself."""
    from mathutils import Vector
    from . import parts
    room = np.ones(len(P))
    for o in others:
        t = parts.tree(o)
        Q = parts.points(o)
        near = np.flatnonzero(((P > Q.min(0) - width * 2) & (P < Q.max(0) + width * 2)).all(1))
        for i in near:
            h = t.find_nearest(Vector(P[i]), width * 1.6)
            if h[0] is not None:
                room[i] = min(room[i], max(0., h[3] / width / 1.5 - .07))
    return room


def ink(obs, width, color="#000000", mat=None):
    """Draw a black line round each object: a hull pushed out by `width` metres with only its far side showing.
    It is real geometry, so it exports and follows the rig."""
    mat = mat or bpy.data.materials.get("ink") or flat("ink", color)
    if not mat.get("ink"):
        n = mat.node_tree
        e = next(x for x in n.nodes if x.type == "EMISSION")
        o = next(x for x in n.nodes if x.type == "OUTPUT_MATERIAL")
        mx, tr, ge = n.nodes.new("ShaderNodeMixShader"), n.nodes.new("ShaderNodeBsdfTransparent"), n.nodes.new("ShaderNodeNewGeometry")
        n.links.new(ge.outputs["Backfacing"], mx.inputs[0])
        n.links.new(e.outputs[0], mx.inputs[1])
        n.links.new(tr.outputs[0], mx.inputs[2])
        n.links.new(mx.outputs[0], o.inputs[0])
        mat["ink"] = True
        mat.use_backface_culling = True
    for o in obs if hasattr(obs, "__len__") else [obs]:
        o.data.materials.append(mat)
        s = o.modifiers.new("ink", "SOLIDIFY")
        s.thickness, s.offset, s.use_flip_normals, s.use_rim = width, 1, True, False
        s.material_offset = len(o.data.materials) - 1


def ink_joints(obs, width, color="#000000", skip=()):
    """The other half of drawn lines: one wherever two parts meet (hem on trouser, ear on head, shoe on leg).
    ink() draws outlines, which vanish where surfaces touch; this lays a round line along each true crossing.
    skip: pairs of object names that should flow into each other."""
    from . import parts
    out, off = [], [m for o in obs for m in o.modifiers if m.name == "ink"]
    for m in off:
        m.show_viewport = False
    bpy.context.view_layer.update()
    mat = flat("flat " + color, color)
    no = {frozenset(p) for p in skip}
    for a in obs:
        m = a.modifiers.get("ink")
        near = [b for b in obs if b is not a and "ink" in b.modifiers]
        if m and near:
            room = ink_room(parts.points(a), near, m.thickness)
            g = a.vertex_groups.get("ink") or a.vertex_groups.new(name="ink")
            for i in np.flatnonzero(room < .999):
                g.add([int(i)], float(1 - room[i]), "REPLACE")
            m.vertex_group, m.invert_vertex_group, m.thickness_vertex_group = "ink", True, 0.
            a["ink_near"] = [b.name for b in near]
    for i, a in enumerate(obs):
        for b in obs[i + 1:]:
            if frozenset((a.name, b.name)) in no:
                continue
            for P in parts.meet(a, b):
                shut = bool(np.allclose(P[0], P[-1]))
                q = parts.sweep(P[:-1] if shut else P, width / 2, smooth=False, seg=6, closed=shut, name="joint line")
                q.data.materials.append(mat)
                same = a.get("bone") if a.get("bone") and a.get("bone") == b.get("bone") else None
                if same:
                    q["bone"] = same
                else:
                    q["follow"] = (a if a.dimensions.length < b.dimensions.length else b).name
                q["extra"] = "line"
                out.append(q)
    for m in off:
        m.show_viewport = True
    return out
