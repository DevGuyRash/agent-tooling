"""How a picture is drawn where it isn't simply drawn as well as it can be: by one lamp alone, after one bounce of the light, with hardly any samples. The stages of lighting and of
rendering are shown with it. Plain Python but for drawn(), which runs inside Blender.

A Shot says it in its made: "lamp 1", "bounces 0", or several at once as "light raking, exposure 1.5"."""
from contextlib import contextmanager

KINDS = {  # {what can be said: (what it does, what comes after it)}
    "light": ("in another light, by its name in rigs.LIGHTS", str),
    "lamp": ("by one of the lamps of that light alone, by its place among them from 0 on. The last one is the light that comes from everywhere", int),
    "lamps": ("by the first so many of them together, as somebody turns them on: the light that comes from everywhere, and then the others in their order", int),
    "own": ("in the dark but for the lamps that the model brings: all, or one of them by its place from 0 on", str),
    "bounces": ("with light that goes on from one surface to the next so many times", int),
    "only": ("with only one kind of light: matte is what a surface spreads in every direction, and mirrored what it throws back like a mirror", str),
    "samples": ("with every dot looked at so many times and nothing smoothed over", int),
    "exposure": ("so many stops brighter, or darker with a minus", float),
    "screen": ("with its light brought onto a screen another way, by Blender's name for that", str),
    "kelvin": ("as if light of so many kelvin were white, so that more of them make it warmer", int),
    "sharp": ("with the lens wide open, so that only what's so many metres in front of the middle of its floor is sharp", float),
}


def each(made):
    """What a Shot says of how it's drawn, one by one."""
    return list(filter(None, map(str.strip, made.split(","))))


def parted(made):
    """The same as {what: how much}."""
    told = {}
    for one in each(made):
        kind, _, much = one.partition(" ")
        if kind not in KINDS or not much:
            raise ValueError(f"{one!r} is no way to draw a picture. There are: {', '.join(f'{name} {of.__name__}' for name, (_, of) in KINDS.items())}")
        told[kind] = KINDS[kind][1](much)
    if told.get("only", "matte") not in OTHER:
        raise ValueError(f"light is only {' or '.join(OTHER)}, and not {told['only']!r}")
    return told


SCREENS = {"AgX": "bright colours fade to white, as on film", "ACES 2.0": "dark and strong, as in a cinema", "Standard": "whatever is too bright is cut off"}  # ways to bring light onto a screen that are worth comparing
OTHER = {"matte": "glossy", "mirrored": "diffuse"}  # the kind of light that has to go for one of them to be left, by Blender's name for it


@contextmanager
def drawn(room, made):
    """Has the next picture drawn that way, and the one after it as always. Gives how often each dot is looked at, how its light is brought onto a screen and what's sharp, or nothing
    where that's as always. room: a photo.taking.Set."""
    told, scene, before = parted(made), room.scene, []

    def change(what, name, value):
        before.append((what, name, getattr(what, name)))
        setattr(what, name, value)

    try:
        room.relight(told.get("light", "house"))
        if {"bounces", "samples", "only"} & set(told) and room.engine == "quick":  # what draws the way a game does knows none of these
            change(room, "engine", "cpu")
            change(scene.render, "engine", "CYCLES")
            change(scene.cycles, "device", "CPU")
        if "bounces" in told:
            for name in ("max_bounces", "diffuse_bounces", "glossy_bounces", "transmission_bounces"):
                change(scene.cycles, name, told["bounces"])
        if "only" in told:
            other = OTHER[told["only"]]
            for lamp in scene.objects:
                if lamp.type == "LIGHT":
                    change(lamp, f"visible_{other}", False)
            if scene.world:
                change(scene.world.cycles_visibility, other, False)
            change(scene.cycles, f"{other}_bounces", 0)
        if "samples" in told:
            change(scene.cycles, "use_adaptive_sampling", False)
        if "exposure" in told:
            change(scene.view_settings, "exposure", told["exposure"])
        if "kelvin" in told:
            change(scene.view_settings, "use_white_balance", True)
            change(scene.view_settings, "white_balance_temperature", told["kelvin"])
        if {"lamp", "lamps", "own"} & set(told):
            some = room.cut.lamps
            room.cut.only(*[some[-1], *some[:-1]][: told["lamps"]] if "lamps" in told else [some[told.get("lamp", -1)]])
        if "own" in told:
            change(scene, "world", None)  # nor any light from everywhere
            for lamp in room.lamps if told["own"] == "all" else [room.lamps[int(told["own"])]]:
                change(lamp, "hide_render", False)
        yield told.get("samples"), told.get("screen"), told.get("sharp")
    finally:
        for what, name, value in reversed(before):
            setattr(what, name, value)
        if {"lamp", "lamps", "own"} & set(told):
            room.cut.only()
