"""How it's shown: the camera that looks at it, how the picture of it was worked out, and what was done to that picture afterwards. Asked of a picture, these look at what's in it. Asked
of a .blend, they read what is set."""
from .fact import Known, Nothing, fact, np
from .say import listing, share


def _scene(m):
    """The scene of a .blend, which alone says how a picture is made."""
    if m.path.suffix.lower() != ".blend":
        raise Nothing("only a .blend says that")
    return m.scene


# ---- the camera
@fact("camera", "Cameras", "cameras that come with it", "count", "counted")
def cameras(m):
    names = [ob.name for ob in m.scene.objects if ob.type == "CAMERA"]
    return Known(len(names), "" if names else "none", listing(names, 4))


def _camera(m):
    eye = m.scene.camera or next((ob for ob in m.scene.objects if ob.type == "CAMERA"), None)
    if eye is None:
        raise Nothing("no camera comes with it")
    return eye.data


@fact("camera", "Width of its view", "how wide its camera sees along the longer side of the picture. Under 30 flattens a shape like a far-off photograph, over 90 pulls whatever is near apart", "degrees", "read")
def width_of_its_view(m):
    lens, render = _camera(m), m.scene.render
    if lens.type != "PERSP":
        raise Nothing("it looks without perspective, so everything is as large far away as near")
    # A glTF file and some cameras in a .blend say how much they see from top to bottom, and how wide the picture is tells the rest.
    wide, tall = lens.get("look shape") or (render.resolution_x * render.pixel_aspect_x, render.resolution_y * render.pixel_aspect_y)
    upright = lens.sensor_fit == "VERTICAL"
    half = (lens.sensor_height if upright else lens.sensor_width) / 2 / lens.lens * (1 if lens.sensor_fit == "AUTO" else max(wide, tall) / (tall if upright else wide))
    return Known(float(np.degrees(2 * np.arctan(half))), note=f"as a lens of {18 / half:.0f} mm has it")


@fact("camera", "Blur before and behind", "how much the camera leaves out of focus, as the f-number of its lens. The lower it is, the thinner the slice that's sharp", "", "read")
def blur_before_and_behind(m):
    lens = _camera(m)
    if not lens.dof.use_dof:
        return Known(0.0, "none", "everything is sharp")
    return Known(round(float(lens.dof.aperture_fstop), 2), f"f/{lens.dof.aperture_fstop:.3g}")


@fact("camera", "Fills the picture", "how much of the picture's height the figure takes. A face or a prop needs more of it than somebody who runs", "share", "measured", of=("picture",), first=True, beware="Goes by the largest figure on a plain ground")
def fills_the_picture(m):
    return m.front[1] / m.art.shape[0]


@fact("camera", "Where it stands in the picture", "how far across and how far down the middle of the figure is, as shares of the picture", "", "measured", of=("picture",), beware="Goes by the largest figure on a plain ground")
def where_it_stands_in_the_picture(m):
    left, top, right, bottom = m.figure[0]
    across, down = (left + right) / 2 / m.art.shape[1], (top + bottom) / 2 / m.art.shape[0]
    side = "in the middle" if abs(across - 0.5) < 0.05 else "to the left" if across < 0.5 else "to the right"
    return Known([across, down], f"{share(across)} across and {share(down)} down", side)


@fact("camera", "Room over it", "how much of the picture's height is empty over the figure", "share", "measured", of=("picture",), beware="A little more over it than under it looks natural for somebody who stands")
def room_over_it(m):
    _, top, _, bottom = m.figure[0]
    return Known(top / m.art.shape[0], note=f"and {share(1 - bottom / m.art.shape[0])} under it")


# ---- how it was worked out
@fact("rendering", "Rendered with", "what works its picture out, how many rays or passes each dot gets, and how large it comes out", "", "read")
def rendered_with(m):
    scene = _scene(m)
    engine = {"CYCLES": "Cycles", "BLENDER_EEVEE": "EEVEE", "BLENDER_EEVEE_NEXT": "EEVEE", "BLENDER_WORKBENCH": "Workbench"}.get(scene.render.engine, scene.render.engine)
    many = scene.cycles.samples if engine == "Cycles" else scene.eevee.taa_render_samples if engine == "EEVEE" else 0
    size = [round(side * scene.render.resolution_percentage / 100) for side in (scene.render.resolution_x, scene.render.resolution_y)]
    clean = ", cleaned of noise afterwards" if engine == "Cycles" and scene.cycles.use_denoising else ""
    return Known(engine, ", ".join(filter(None, (engine, f"{many:,} samples" if many else "", f"{size[0]:,} x {size[1]:,} px"))) + clean, each=dict(samples=many, size=size))


@fact("rendering", "Grain", "how far neighbouring dots differ by chance where the picture is grainiest, in steps of 255. Under 1 is what saving it leaves, and nobody sees it. Too few rays leave more, and so does film", "", "measured",
      of=("picture",), better="less", first=True, beware="Goes by the grainiest twentieth of the picture. Sand or canvas painted dot by dot counts too")
def grain(m):
    grey = m.art @ np.array([0.2126, 0.7152, 0.0722]) * 255
    high, wide = (side // 16 * 16 for side in grey.shape)
    if min(high, wide) < 32:
        raise Nothing("it's too small to tell")
    tiles, whole = (some[:high, :wide].reshape(high // 16, 16, wide // 16, 16).transpose(0, 2, 1, 3).reshape(-1, 16, 16) for some in (grey, m.shown))
    light = tiles.mean((1, 2))
    fair = np.flatnonzero(whole.all((1, 2)) & (light > 5) & (light < 250))  # pure black and pure white hide it
    if not len(fair):
        raise Nothing("all of it is black, white or cut away")
    t = tiles[fair[np.linspace(0, len(fair) - 1, min(len(fair), 6000)).astype(int)]]

    def spread(steps):
        """How much these vary within each tile, without the few that an edge makes."""
        steps = steps.reshape(len(steps), -1)
        steps = steps - np.median(steps, 1)[:, None]
        most = np.maximum(4.5 * np.median(np.abs(steps), 1), 1.5)[:, None]
        return (np.clip(steps, -most, most) ** 2).mean(1)

    # Whatever is drawn or worked out cleanly changes about twice as much over two dots as over one. Grain changes as much from each dot to the next as to any other. So twice the one
    # less the other leaves the grain alone, however rich the picture is.
    one, two = (spread(t[:, :, far:] - t[:, :, :-far]) + spread(t[:, far:] - t[:, :-far]) for far in (1, 2))
    noise = np.sqrt(np.maximum(2 * one - two, 0)) / 2
    there = noise >= np.percentile(noise, 95) / 2
    level = float(np.median(noise[there]))
    return Known(round(level, 2), f"{level:.1f}", f"on {share(float(there.mean() * len(fair) / len(tiles)))} of it" if level > 1 else "")


@fact("rendering", "Bright specks", "single dots far brighter than all around them, which come from rays that were lucky once", "count", "counted", of=("picture",), better="less", beware="Stars, sparks and glitter look the same")
def bright_specks(m):
    grey, shown = (np.pad(some, 2, mode="edge") for some in (m.art @ np.array([0.2126, 0.7152, 0.0722]), m.shown))
    here = grey[2:-2, 2:-2]
    around = [np.s_[2 + y : grey.shape[0] - 2 + y, 2 + x : grey.shape[1] - 2 + x] for y in range(-2, 3) for x in range(-2, 3) if max(abs(x), abs(y)) == 2]
    return int(((here - np.max([grey[one] for one in around], 0) > 0.25) & np.all([shown[one] for one in around], 0)).sum())


@fact("rendering", "Jagged edges", "share of its strong edges that jump from one side to the other within a single dot, so slanted lines look like stairs", "share", "measured", of=("picture",), better="less",
      beware="Of edges that slant. A smooth picture has under a third")
def jagged_edges(m):
    grey, found = np.where(m.shown, m.art @ np.array([0.2126, 0.7152, 0.0722]), np.nan), []
    for side in grey, grey.T:
        a, b, c, d = side[:, :-3], side[:, 1:-2], side[:, 2:-1], side[:, 3:]
        whole = np.abs(d - a)
        strong = whole > 0.25  # never where one of them is cut away
        # Where the row above and the row below have the edge in the same place, it runs straight up and may well be sharp.
        straight = np.zeros_like(strong)
        straight[1:-1] = strong[1:-1] & (np.abs(b[1:-1] - b[:-2]) < 0.02) & (np.abs(b[1:-1] - b[2:]) < 0.02) & (np.abs(c[1:-1] - c[:-2]) < 0.02) & (np.abs(c[1:-1] - c[2:]) < 0.02)
        step = np.abs(c - b)
        slant = strong & ~straight & (step >= np.maximum(np.abs(b - a), np.abs(d - c)))  # counted once, where the change is greatest
        found.append((step[slant] > 0.9 * whole[slant]))
    jumps = np.concatenate(found)
    if len(jumps) < 50:
        raise Nothing("it has hardly any strong edges that slant")
    return float(jumps.mean())


# ---- and what was done to it afterwards
@fact("grading", "Light into colours", "how the light of the scene is turned into colours a screen can show", "", "read", beware="Two pictures can only be compared if this is the same for both")
def light_into_colours(m):
    view = _scene(m).view_settings
    more = [f"{name} {value:.3g}" for name, value, usual in (("exposure", view.exposure, 0), ("gamma", view.gamma, 1)) if abs(value - usual) > 1e-3]
    return Known(view.view_transform, ", ".join([view.view_transform, *([view.look] if view.look != "None" else []), *more]))


def _light(m):
    """How light the picture is and to which colour it leans, dot by dot, as rows of what colour.lab() gives. nan where it's cut away."""
    from .colour import lab

    def find():
        import picture

        some = np.s_[:: max(1, m.art.shape[0] // 800), :: max(1, m.art.shape[1] // 800)]
        return np.where(m.shown[some][..., None], lab(picture.to_linear(m.art[some].astype(float))), np.nan)

    return m.keep("light", find)


@fact("grading", "Contrast", "how much lighter its lightest twentieth is than its darkest, from 0 for a fog to 100 for black beside white", "", "measured", of=("picture",))
def contrast(m):
    low, high = np.nanpercentile(_light(m)[..., 0], [5, 95]).tolist()
    return Known(round(high - low, 1), f"{high - low:.0f}", f"from {low:.0f} to {high:.0f}")


LEANS = dict(red="ff0000", orange="ff8000", yellow="ffff00", green="00ff00", turquoise="00ffff", sky_blue="50b4ff", blue="0040ff", purple="a000ff", pink="ff00a0")  # colours everybody would call that


@fact("grading", "Tint", "how strongly the picture as a whole leans to one colour. Under 3 it's even, over 15 it's plain to see", "", "measured", of=("picture",), beware="A forest is green without anybody having tinted it")
def tint(m):
    import picture
    from .colour import lab

    a, b = np.nanmean(_light(m)[..., 1:].reshape(-1, 2), 0).tolist()
    strong = float(np.hypot(a, b))
    pure = lab(picture.to_linear(np.array([[int(one[k : k + 2], 16) / 255 for k in (0, 2, 4)] for one in LEANS.values()])))
    turn = np.degrees(np.arctan2(pure[:, 2], pure[:, 1]) - np.arctan2(b, a))
    way = list(LEANS)[int(np.abs((turn + 180) % 360 - 180).argmin())]
    return Known(round(strong, 1), f"{strong:.0f}", f"toward {way.replace('_', ' ')}" if strong > 3 else "")


@fact("grading", "Darker at the rims", "how much darker the corners of the picture are than its middle, in steps of 100", "", "measured", of=("picture",), beware="Below 0 they're lighter. A bright figure on a dark ground does it as well as a lens")
def darker_at_the_rims(m):
    light = _light(m)[..., 0]
    high, wide = light.shape
    y, x = (np.abs(np.linspace(-1, 1, side)) for side in (high, wide))
    corners, middle = light[(y[:, None] > 0.7) & (x > 0.7)], light[(y[:, None] < 0.4) & (x < 0.4)]
    if min(np.isfinite(corners).mean(), np.isfinite(middle).mean()) < 0.5:
        raise Nothing("it's cut out on nothing, and has no corners")
    darker = float(np.nanmean(middle) - np.nanmean(corners))
    return Known(round(darker, 1), f"{darker:.0f}")


@fact("grading", "Drowned in white", "share of the picture that is as bright as it can be, so nothing can be told apart there", "share", "counted", better="less", of=("picture",))
def drowned_in_white(m):
    return float((m.dots.min(1) > 254.5 / 255).mean())


@fact("grading", "Lost in black", "share of the picture that is as dark as it can be, so nothing can be told apart there", "share", "counted", better="less", of=("picture",))
def lost_in_black(m):
    return float((m.dots.max(1) < 0.5 / 255).mean())
