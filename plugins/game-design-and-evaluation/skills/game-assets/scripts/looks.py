"""Every look a page can wear: the ground its pictures stand on, and the colours of the page around them.

This is the one place for both. show.py offers the names, page.py draws with them, and a new look or another ground is one
entry here. A ground is a recipe, not a picture: a sweep of colour from the top to the foot, pools of light laid over it, a
floor that begins a little behind whatever stands on it, and corners that fall away into the dark. It is drawn at whatever
size a picture needs, so the same ground suits a portrait and a small picture of one side.

Plain Python to read. Drawing a ground needs numpy, which Blender brings.
"""


def colour(text):
    """'#1a2b3c' as three numbers from 0 to 1."""
    text = text.lstrip("#")
    return tuple(int(text[i : i + 2], 16) / 255 for i in (0, 2, 4))


# sweep: the colour at the top and at the foot. pools: where light falls, as (across, down, reach, colour, strength), with
# across and down from 0 to 1 and reach in picture heights. floor: how much lighter the floor is just beyond its edge, or
# darker where the ground is light. dim: how much darker the corners are. A plain colour, as '#5d6068', is a ground too.
GROUNDS = {
    "studio": dict(sweep=("#23262d", "#0d0e12"), pools=[(0.5, 0.40, 0.62, "#8f9bb3", 0.42)], floor=0.05, dim=0.55),
    "ember": dict(sweep=("#1c1210", "#070504"), pools=[(0.5, 0.46, 0.60, "#ff9a4d", 0.36), (0.5, 0.95, 0.35, "#ff5a2a", 0.14)], floor=0.04, dim=0.6),
    "abyss": dict(sweep=("#0b1622", "#03060b"), pools=[(0.5, 0.38, 0.62, "#2fb6c8", 0.30), (0.12, 0.10, 0.45, "#5a55d6", 0.16)], floor=0.04, dim=0.6),
    "aurora": dict(sweep=("#101a2a", "#07080f"), pools=[(0.32, 0.36, 0.55, "#2de0b5", 0.24), (0.72, 0.44, 0.55, "#c44df0", 0.22)], floor=0.03, dim=0.55),
    "dusk": dict(sweep=("#1a1326", "#0b070c"), pools=[(0.5, 0.78, 0.50, "#ff7a3c", 0.34), (0.5, 0.30, 0.60, "#7c5cff", 0.16)], floor=0.05, dim=0.5),
    "moss": dict(sweep=("#141c16", "#060907"), pools=[(0.5, 0.40, 0.62, "#a9d18a", 0.28)], floor=0.04, dim=0.6),
    "porcelain": dict(sweep=("#f4f2ee", "#d9d5ce"), pools=[(0.5, 0.36, 0.70, "#ffffff", 0.55)], floor=-0.035, dim=0.22),
    "slate": "#707478",  # close to the flat grey every picture used to stand on
}

# A look dresses the whole page. page: the ground of the page itself. pictures: the ground its pictures stand on, a name
# from GROUNDS. panel and edge: what words and numbers lie on, and the fine line along its top. ink, soft and faint: letters
# from loud to quiet, and the rules between lines. accent: the one colour that names things. grades: from light work for a
# machine to heavy, each at least 4.5 times as light or as dark as its panel, which a test holds them to. person: the figure
# that stands beside a model for scale.
LOOKS = {
    "night": dict(page=dict(sweep=("#141821", "#07080b"), pools=[(0.5, 0.0, 0.55, "#33406a", 0.38)], dim=0.35), pictures="studio",
                  panel="#171b24", edge="#2b3140", ink="#f3f4f7", soft="#9ea6b8", faint="#303646", accent="#e8c170",
                  grades=("#6fe3a1", "#bfe070", "#f5d061", "#f59e57", "#f2706b"), person="#8fa3c2"),
    "ember": dict(page=dict(sweep=("#1a1210", "#080605"), pools=[(0.5, 0.0, 0.55, "#7a3a1c", 0.40)], dim=0.35), pictures="ember",
                  panel="#1d1613", edge="#3a2a22", ink="#f7f2ec", soft="#b8a898", faint="#3d2f27", accent="#ffb066",
                  grades=("#6fe3a1", "#bfe070", "#f5d061", "#f59e57", "#f2706b"), person="#c9ad98"),
    "abyss": dict(page=dict(sweep=("#0c1722", "#04070b"), pools=[(0.5, 0.0, 0.55, "#17566a", 0.42)], dim=0.35), pictures="abyss",
                  panel="#101c27", edge="#1f3442", ink="#eef6f8", soft="#93aab6", faint="#243846", accent="#5fd6e0",
                  grades=("#6fe3a1", "#bfe070", "#f5d061", "#f59e57", "#f2706b"), person="#8fb8c4"),
    "aurora": dict(page=dict(sweep=("#101a2a", "#07080f"), pools=[(0.25, 0.0, 0.5, "#1f8f7a", 0.30), (0.78, 0.0, 0.5, "#7a3aa8", 0.30)], dim=0.35), pictures="aurora",
                   panel="#141c2b", edge="#28344a", ink="#f1f4fa", soft="#9aa6c0", faint="#2a3549", accent="#6fe6c4",
                   grades=("#6fe3a1", "#bfe070", "#f5d061", "#f59e57", "#f2706b"), person="#9fb1d6"),
    "dusk": dict(page=dict(sweep=("#1a1326", "#0b070c"), pools=[(0.5, 0.0, 0.55, "#5b3a8c", 0.36)], dim=0.35), pictures="dusk",
                 panel="#1c1626", edge="#352a47", ink="#f6f2fa", soft="#ac9fc0", faint="#352b45", accent="#ff9d6b",
                 grades=("#6fe3a1", "#bfe070", "#f5d061", "#f59e57", "#f2706b"), person="#b3a3cf"),
    "moss": dict(page=dict(sweep=("#141c16", "#060907"), pools=[(0.5, 0.0, 0.55, "#3f6a44", 0.36)], dim=0.35), pictures="moss",
                 panel="#161d18", edge="#2a382d", ink="#f2f6f0", soft="#a1b2a3", faint="#2a372d", accent="#c5e39a",
                 grades=("#6fe3a1", "#bfe070", "#f5d061", "#f59e57", "#f2706b"), person="#a9c0ab"),
    "porcelain": dict(page=dict(sweep=("#f3f2ef", "#e2dfd9"), pools=[(0.5, 0.0, 0.6, "#ffffff", 0.6)], dim=0.10), pictures="porcelain",
                      panel="#fbfaf8", edge="#ffffff", ink="#16181d", soft="#5d6370", faint="#dcd8d0", accent="#8a5a12",
                      grades=("#17743f", "#4a7410", "#806000", "#a84a08", "#b02222"), person="#6f7a8c"),
}


# What a name on a picture lies on, its letters, and how much the glass hides. The same in every look, since a picture can be any colour.
GLASS = "#000000", "#ffffff", 0.55


def in_light(text):
    """A colour as the amounts of light a renderer mixes, where colour() gives it as a screen shows it."""
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in colour(text))


def written(rgb):
    """Three shares of red, green and blue as a colour's name."""
    return "#" + "".join(f"{round(c * 255):02x}" for c in rgb)


def light(text):
    """How light a colour is, as a share of white."""
    return sum(weight * amount for weight, amount in zip((0.2126, 0.7152, 0.0722), in_light(text)))


def near_far(look, ground=""):
    """The two colours of a picture of depth, of which the first also draws an outline. What is near takes whichever of the look's ink and the
    dark of its page stands out more on the ground its pictures stand on. What is far takes the look's accent, drawn most of the way into that ground."""
    wears = chosen(look, ground)
    under = GROUNDS.get(wears["pictures"], wears["pictures"])  # a plain colour is itself, a recipe the middle of its sweep
    if not isinstance(under, str):
        under = written((a + b) / 2 for a, b in zip(*map(colour, under["sweep"])))
    apart = lambda text: (max(light(text), light(under)) + 0.05) / (min(light(text), light(under)) + 0.05)
    return max((wears["ink"], wears["page"]["sweep"][1]), key=apart), written(a + (b - a) * 0.6 for a, b in zip(colour(wears["accent"]), colour(under)))


def chosen(look, ground=""):
    """A look by name, with another ground under its pictures where one was asked for."""
    return {**LOOKS[look], **({"pictures": ground} if ground else {})}


def graded(grades, load):
    """The colour for a load from 0, light work, to 1, heavy, without a step."""
    stops = [colour(c) for c in grades]
    at = min(max(load, 0.0), 1.0) * (len(stops) - 1)
    low = min(int(at), len(stops) - 2)
    return tuple(a + (b - a) * (at - low) for a, b in zip(stops[low], stops[low + 1]))


def ground(look, width, height, horizon=None, middle=0.5):
    """A ground as rows of colour from the top down, each from 0 to 1. look: a name from GROUNDS, a plain colour, or a recipe like theirs.
    horizon: how far down the floor begins, where something stands on it, and middle: how far across that thing stands.
    Without a horizon there is no floor, which suits a small picture of one side."""
    import numpy as np

    recipe = GROUNDS.get(look, look) if isinstance(look, str) else look
    if isinstance(recipe, str):
        return np.broadcast_to(np.array(colour(recipe), np.float32), (height, width, 3)).copy()
    dots = np.empty((height, width, 3), np.float32)
    top, foot = (np.array(colour(c), np.float32) for c in recipe["sweep"])
    column = np.arange(width, dtype=np.float32)[None, :]
    across = (column + 0.5 - width / 2) / height  # in picture heights, so a pool is round whatever the shape
    # A strip at a time. A page of many pictures is tens of millions of dots, and working copies of all of it at once would take gigabytes.
    for start in range(0, height, 256):
        row = np.arange(start, min(start + 256, height), dtype=np.float32)[:, None]
        down = (row + 0.5) / height
        share = (down**1.4)[..., None]
        strip = np.broadcast_to(top * (1 - share) + foot * share, (len(row), width, 3)).copy()
        if recipe.get("floor") and horizon is not None:
            below = np.clip((down - horizon) / max(1 - horizon, 1e-3), 0, 1)
            edge = np.clip((down - horizon) / 0.012 + 0.5, 0, 1)  # a floor curves up into the wall behind it, so its edge is soft
            lit = np.exp(-((across - (middle - 0.5) * width / height) / 0.85) ** 2)  # and only where the light falls, so no line runs from edge to edge
            strip += (recipe["floor"] * np.exp(-below * 3.2) * edge * edge * (3 - 2 * edge) * lit)[..., None]  # it catches light just beyond that edge and loses it toward the viewer
        for x, y, reach, tint, strength in recipe.get("pools", ()):
            far = np.hypot(across - (x - 0.5) * width / height, down - y) / reach
            strip += (np.array(colour(tint), np.float32) - strip) * (strength * np.exp(-far * far * 2.2))[..., None]  # light mixes toward its own colour, so a pool never burns out
        if recipe.get("dim"):
            corner = np.hypot(across / (0.5 * width / height), (down - 0.5) / 0.5) / 2**0.5
            strip *= 1 - recipe["dim"] * np.clip(corner, 0, 1)[..., None] ** 2.2
        # One step of 255 shows as a band on a smooth dark ground. So each dot is nudged by less than a step, the same way every time.
        grain = ((column * 12.9898 + row * 78.233) % 1.0 * 43758.5453) % 1.0 - 0.5
        dots[start : start + len(row)] = np.clip(strip + grain[..., None] / 255, 0, 1)
    return dots


def stood(picture, look, floor=True, shade=0.5):
    """A picture with see-through parts, stood on a ground. Its colours come already weighted by how much of each dot they cover,
    which is how such a picture has to be shrunk if its edges are to stay clean. floor: it stands on a floor that begins a little
    behind its feet, with the soft shade it would throw there. Without one it hangs before the ground, as a picture of one side does."""
    import numpy as np

    height, width = picture.shape[:2]
    alpha = picture[..., 3]
    rows, columns = np.flatnonzero(alpha.max(1) > 0.5), np.flatnonzero(alpha.max(0) > 0.5)
    if not floor or not len(rows):
        dots = ground(look, width, height)
    else:
        foot = rows[-1]
        low = alpha[max(foot - max(2, (foot - rows[0]) // 12), 0) : foot + 1].max(0) > 0.5  # what touches the floor
        feet = np.flatnonzero(low)
        middle, half = (feet[0] + feet[-1]) / 2, max((feet[-1] - feet[0]) / 2, (columns[-1] - columns[0]) * 0.18, 1.0)
        dots = ground(look, width, height, (foot - 0.09 * (foot - rows[0])) / height, middle / width)
        down = (np.arange(height, dtype=np.float32) + 0.5)[:, None]
        across = (np.arange(width, dtype=np.float32) + 0.5)[None, :]
        far = np.hypot((across - middle) / (half * 1.25), (down - foot) / (half * 0.16 + 2))
        dots *= (1 - shade * np.exp(-far * far * 1.6))[..., None]
    return dots * (1 - alpha[..., None]) + picture[..., :3]
