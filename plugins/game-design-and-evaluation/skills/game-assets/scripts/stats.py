"""What a model asks of a game: every number, how to say it, and where it goes from good to heavy.

This is the one place for all of that. measure.py and page.py take the facts from a file, page.py lays the cells out and
show.py offers the choices. A new number or another limit is one line here. Plain Python, so that all three can use it.

Facts of a model: triangles, lighter (triangles of the copies for far away), draws, materials, memory (MB of texture),
pictures, largest (px), bones, clips (names), bytes, extent (metres across, deep and tall).
"""
import math
from typing import Callable, NamedTuple

WORDS = (1 / 3, "good"), (2 / 3, "fair"), (math.inf, "heavy")
MOST = 6

TARGETS = dict(pc="a PC or console", phone="a phone or standalone headset")
ROLES = dict(main="the main character", character="a character", crowd="one of a crowd", prop="a prop", place="a whole place")

# Good up to the first number, heavy from the second, for one model. Hardly anybody publishes limits for a single model. VRChat does, for one person among many in a
# room: the best and the last of its ranks (https://creators.vrchat.com/avatars/avatar-performance-ranking-system, October 2026). Its material slots are draw calls.
VRCHAT = dict(
    pc=dict(triangles=(32_000, 70_000), draws=(4, 32), materials=(4, 32), memory=(40, 150), bones=(75, 400)),
    phone=dict(triangles=(7_500, 20_000), draws=(1, 4), materials=(1, 4), memory=(10, 40), bones=(75, 150)),
)
# One object, for the web and phones: Khronos' 3D Commerce guidelines of 2020, and Google Scene Viewer for the largest file.
KHRONOS = dict(triangles=(50_000, 100_000), file=(5, 15))


def times(limits, k):
    return {name: (good * k, heavy * k) for name, (good, heavy) in limits.items()}


# What each is judged by, and whose word that is.
LIMITS = {
    "pc": {
        "main": (times(VRCHAT["pc"], 3), "our estimate, three times VRChat's ranks for one person among many"),
        "character": (VRCHAT["pc"], "VRChat's avatar ranks"),
        "crowd": (times(VRCHAT["pc"], 0.25), "our estimate, a quarter of VRChat's avatar ranks"),
        "prop": ({**VRCHAT["pc"], **KHRONOS}, "Khronos for triangles and file size, VRChat's ranks for the rest"),
        "place": (dict(triangles=(2_000_000, 10_000_000), draws=(1_000, 4_000), memory=(1_000, 4_000)), "our estimate, since nobody publishes one"),
    },
    "phone": {
        "main": (times(VRCHAT["phone"], 3), "our estimate, three times VRChat's ranks for one person among many"),
        "character": (VRCHAT["phone"], "VRChat's avatar ranks"),
        "crowd": (times(VRCHAT["phone"], 0.25), "our estimate, a quarter of VRChat's avatar ranks"),
        "prop": ({**VRCHAT["phone"], "file": KHRONOS["file"]}, "Khronos for file size, VRChat's ranks for the rest"),
        # Meta's ranges for all a Quest 2 or 3 draws at once, and Epic's 700 draw calls for everything in view on a phone.
        "place": (dict(triangles=(750_000, 1_800_000), draws=(200, 700)), "Meta's and Epic's budgets for everything in view"),
    },
}


class Stat(NamedTuple):
    title: str
    worth: "Callable | None"  # what its limits apply to, or None where more is neither better nor worse
    say: Callable  # the number, as people read it
    means: Callable  # the line under it


class Cell(NamedTuple):
    title: str
    number: str
    means: str
    load: "float | None" = None  # from 0, good, to 1, heavy
    word: str = ""


def quantity(n, noun):
    return f"{n:,} {noun}" + "s" * (n != 1)


def length(metres, imperial=False):
    """A length in the unit a person would use."""
    if imperial and metres >= 1e-6:
        inches = metres / 0.0254
        if inches < 11.95:
            return f"{inches:.2g} in" if inches < 1 else f"{inches:.1f} in"
        if inches < 1200:
            feet, inches = divmod(round(inches), 12)
            return f"{feet} ft {inches} in" if inches else f"{feet} ft"
        return f"{inches / 12:,.0f} ft"
    if metres < 1e-6:
        return "<0.001 mm" if metres else "0 m"
    if metres >= 100:
        return f"{metres:,.0f} m"
    if metres >= 1:
        return f"{metres:.2f} m"
    return f"{metres * 100:.1f} cm" if metres >= 0.01 else f"{metres * 1000:.2g} mm"


STATS = {
    "triangles": Stat("TRIANGLES", lambda f: f["triangles"], lambda f: f"{f['triangles']:,}",
                      lambda f: "far away: " + ", then ".join(f"{n:,}" for n in f["lighter"]) if f["lighter"] else f["about"] or "no lighter copy for far away"),
    "draws": Stat("DRAW CALLS", lambda f: f["draws"], lambda f: f"{f['draws']:,}", lambda f: "with " + quantity(f["materials"], "material")),
    "memory": Stat("TEXTURE MEMORY", lambda f: f["memory"], lambda f: f"{f['memory']:,.3g} MB" if f["pictures"] else "none",
                   lambda f: f"{quantity(f['pictures'], 'picture')}, the largest {f['largest']:,} px" if f["pictures"] else "plain colours only"),
    "bones": Stat("BONES", lambda f: f["bones"], lambda f: f"{f['bones']:,}", lambda f: "to bend it with" if f["bones"] else "moves in whole parts"),
    "clips": Stat("MOVEMENT", None, lambda f: quantity(len(f["clips"]), "clip") if f["clips"] else "none", lambda f: ", ".join(f["clips"]) or "nothing moves"),
    "materials": Stat("MATERIALS", lambda f: f["materials"], lambda f: f"{f['materials']:,}", lambda _: "each is a draw call of its own"),
    "file": Stat("FILE SIZE", lambda f: f["bytes"] / 1e6, lambda f: f"{f['bytes'] / 1e6:,.3g} MB", lambda _: "to download and load"),
    "size": Stat("REAL SIZE", None, lambda f: length(f["extent"][2], f["imperial"]),
                 lambda f: ("" if 0.005 < max(f["extent"]) < 800 else "check its scale: ") + "tall, {} wide, {} deep".format(*(length(v, f["imperial"]) for v in f["extent"][:2]))),
}


def pick(models):
    """What matters most about these, the same for all of them so that they can be compared."""
    moves, bends = any(f["clips"] for f in models), any(f["bones"] for f in models)
    return ["triangles", "draws", "memory", "bones" if bends else "materials", "clips" if moves or bends else "file", "size"]


def guess(facts):
    """What a model most likely is, for choosing its limits."""
    if max(facts["extent"]) > 15:
        return "place"
    return "character" if facts["bones"] > 5 else "prop"


def load(value, good, heavy):
    """From 0, light, to 1, heavy. A third is where good ends and two thirds where heavy begins. Each doubling weighs the same, as it does for a machine."""
    return min(1.0, max(0.0, (1 + math.log(value / good) / math.log(heavy / good)) / 3))


def cells(facts, names, target="pc", role="prop"):
    """A model's numbers, each with how heavy it is. One that nobody can judge, or that isn't there, has no load."""
    limits = LIMITS[target][role][0]
    for name in names:
        stat = STATS[name]
        share = word = None
        if stat.worth and name in limits and (value := stat.worth(facts)):
            share = load(value, *limits[name])
            word = next(word for most, word in WORDS if share <= most)
        yield Cell(stat.title, stat.say(facts), stat.means(facts), share, word or "")


def basis(target, role):
    """What the colours mean, for the foot of the page."""
    return f"Green to red: light to heavy for {TARGETS[target]}, as {ROLES[role]}. Limits: {LIMITS[target][role][1]}."
