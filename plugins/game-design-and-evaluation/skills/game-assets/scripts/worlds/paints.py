"""What things are made of, for more than one place: metals, bone, cloth, wood, glass. Each draws a material for place.material() or place.thing()."""
import math


def plain(t, colour="#808080", rough=0.5, metal=0.0, coat=0.0):
    return t.surface(colour, rough, metal, Coat_Weight=coat)


def brass(t, worn=0.5, tone="#c9a04e"):
    """Old brass: bright where hands have been, brown and green in the hollows."""
    dull = t.step(t.noise(t.own, 0.05, detail=5, rough=0.65), 0.62 - worn * 0.35, 0.75 - worn * 0.2)
    colour = t.mix(dull, tone, "#5b4424")
    colour = t.mix(t.step(t.noise(t.own + 5, 0.03, detail=4), 0.62, 0.75) * worn * 0.6, colour, "#4f7a66")
    return t.surface(colour, t.mix(dull, 0.22, 0.55), t.mix(dull, 1.0, 0.75), height=t.noise(t.own, 0.004, detail=2) * 0.0002)


def iron(t, colour="#2b2c2e", rust=0.3):
    """Painted or bare iron with rust coming through."""
    red = t.step(t.noise(t.own, 0.12, detail=6, rough=0.68), 0.68 - rust * 0.3, 0.78 - rust * 0.25)
    tone = t.mix(red, colour, t.mix(t.noise(t.own, 0.02, detail=3), "#4a2413", "#93501f"))
    return t.surface(tone, t.mix(red, 0.42, 0.85), t.mix(red, 0.6, 0.0), height=(red * 0.6 + t.noise(t.own, 0.006, detail=2) * 0.4) * 0.0012)


def stripes(t, one="#c8382c", other="#f1e8d6", note="round", many=8.0):
    """Cloth in two colours, by a note that runs from 0 to 1 round it or along it."""
    band = t.fract(t.note(note) * many) > 0.5
    weave = t.noise(t.own, 0.004, detail=1)
    colour = t.mix(band, one, other) * (0.86 + weave * 0.28)
    return t.leaf(colour, colour, share=0.35, rough=0.85)


def cloth(t, colour="#7a3b2e", weave=0.002, share=0.1):
    p = t.own / weave
    thread = t.sin(p.x * math.pi) * t.sin(p.y * math.pi) * 0.5 + 0.5
    tone = t.mix(t.noise(t.own, 0.08, detail=4) * 0.5, colour, (0.02, 0.018, 0.02))
    return t.leaf(tone, tone, share=share, rough=0.9, normal=t.relief(thread * weave * 0.25), Sheen_Weight=0.3)


def shine(t, colour="#ffd9a0", strength=5.0):
    """Something that gives light."""
    return t.glow(colour, strength)


def clear_glass(t, tint=(0.96, 0.99, 0.98), rough=0.0):
    """Glass that lets its light through without the noise that bent light brings."""
    pane = t.glass(tint, rough)
    return t.blend(t.max(t.ray("Is Shadow Ray"), t.ray("Is Diffuse Ray")), pane, t.clear(tint))


def wood(t, light="#a9743f", dark="#5b3519", grain=0.02, along="x", rough=0.55, coat=0.0, worn=0.3):
    """Planed wood. grain: how far apart its rings are. along: which way the plank runs on its own object."""
    p = t.own
    p = p + t.vec(t.chance * 7, t.chance * 13, t.chance * 5)  # every plank from another tree
    long, a, b = {"x": (p.x, p.y, p.z), "y": (p.y, p.x, p.z), "z": (p.z, p.x, p.y)}[along]
    slow = t.vec(long * 0.12, a, b)
    bend = t.noise(slow, 0.25, detail=2) * 5
    rings = t.sin((a * 0.8 + b * 0.35) / grain * math.pi + bend * math.pi * 2) * 0.5 + 0.5
    fibre = t.noise(t.vec(long * 0.02, a, b), 0.0035, detail=3, rough=0.7)
    colour = t.mix(t.step(rings, 0.15, 0.95) * 0.75 + fibre * 0.25, light, dark)
    colour = t.mix(t.noise(slow + 9, 0.6, detail=3) * worn, colour, dark)
    return t.surface(colour, rough + fibre * 0.15 - 0.07, height=(fibre * 0.7 + rings * 0.3) * 0.0005, Coat_Weight=coat, Coat_Roughness=0.12)
