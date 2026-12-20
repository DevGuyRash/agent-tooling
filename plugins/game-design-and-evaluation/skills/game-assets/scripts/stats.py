"""What a model asks of a game: every number, how to say it, and where it goes from good to heavy.

This is the one place for all of that. measure.py and page.py take the facts from a file, page.py lays the cells out and
show.py offers the choices. A new number or another limit is one line here. Plain Python, so that all three can use it.
For the same reason it holds the two things about a page that show.py and page.py must agree on: the sides it shows and
how many models go in a row.

Facts of a model: triangles, lighter (triangles of the copies for far away), draws, materials, memory (MB of texture),
pictures, largest (px), bones, clips (names), bytes, extent (metres across, deep and tall).
"""
import math
from typing import Callable, NamedTuple

WORDS = (1 / 3, "good"), (2 / 3, "fair"), (math.inf, "heavy")
MOST = 6

# What a page shows of a model, in this order: how far round it the camera stands, and how far up, in degrees.
# These six are what two models are compared over, so they are always taken, whichever a page shows.
SIDES = {"front": (0, 0), "left side": (90, 0), "back": (180, 0), "back corner": (220, 20), "right side": (270, 0), "from above": (0, 90)}
# More places for the camera, for when one of them tells more than a side does.
ANGLES = {**SIDES, "front left corner": (40, 20), "front right corner": (320, 20), "back left corner": (140, 20), "from below": (25, -50),
          "looking up at it": (40, -18), "looking down on it": (40, 50), "underneath": (0, -90)}
# A closer look, and what the studio shows in it: the model beside somebody, in the middle of a movement, or coated in something
# that tells what its colours hide.
CLOSER = {"beside a person": "person", "moving": "moving", "without colour": "clay", "its triangles": "wire", "its paint alone": "flat",
          "which way its faces point": "facing", "how its texture is laid out": "checker", "its outline": "outline",
          "how deep it is": "depth", "its separate pieces": "pieces"}
# What a page shows unless told: every side, how big it is, how it moves or else its bare form, and how it's built.
USUAL = (*SIDES, "beside a person", "moving", "without colour", "its triangles")


def rows_of(many, columns=None):
    """How many go in each row of a page. Told how many stand side by side, it fills each row and leaves the rest for the last.
    Left to itself it takes four at most, in rows as even as they come, so thirteen stand four, three, three and three."""
    if columns:
        return [min(columns, many - at) for at in range(0, many, columns)]
    rows = math.ceil(many / 4)
    return [many // rows + (i < many % rows) for i in range(rows)]


TARGETS = dict(pc="a PC or console", phone="a phone or standalone headset")
ROLES = dict(main="the main character", held="something in the player's hands", character="a character", crowd="one of a crowd", prop="a prop", place="a whole place",
             master="the heavy original")  # a master isn't judged, since no game loads it

# Good up to the first number, heavy from the second. Good is what studios budget for a model like this. Heavy is the most that anybody ships or lets in.
# Nobody publishes a limit for everything, so each entry below says where its range comes from, and the page repeats that.

# One person among many, and what the others fall back on.
# PC triangles: Overwatch's 30,000 for a hero with eleven others in view, and the 100,000 above which Second Life refuses. Parts: Spatial's 4 for anywhere and 100 for a PC.
# Materials: Google's 10 and Sketchfab's 100 at most. Bones: 75 in a part on phones in Unreal, at most 256 in Overwatch, and 254 is all Google's viewer takes.
# Phone triangles: Decentraland's 5,000 for a whole body, and the 20,000 above which Roblox refuses. One material for a model is Epic's advice.
# Texture memory: Overwatch's 30 MB for a hero, the weapon and the effects. The rest is worked out: a set of three 1024 px pictures takes 4 MB, 2048 px 17 MB and 4096 px 67 MB,
# and phones stop at 2048 px with Apple, Epic and Roblox. So a phone gets one small set to two large ones, and a PC up to two of the largest.
# https://wiki.secondlife.com/wiki/Animesh_User_Guide https://docs.spatial.io/components/custom-avatars https://developers.google.com/ar/develop/scene-viewer
# https://dev.epicgames.com/documentation/en-us/unreal-engine/skeletal-mesh-rendering-paths-in-unreal-engine
# https://docs.decentraland.org/creator/wearables-and-emotes/wearables/creating-wearables https://create.roblox.com/docs/art/modeling/specifications
PERSON = dict(
    pc=dict(triangles=(30_000, 100_000), draws=(4, 100), materials=(10, 100), memory=(30, 134), bones=(75, 256)),
    phone=dict(triangles=(5_000, 20_000), draws=(1, 4), materials=(1, 10), memory=(4, 34), bones=(75, 254)),
)
# A file to load from the web: what Khronos asks for, and where Google's Scene Viewer refuses.
# https://github.com/KhronosGroup/3DC-Asset-Creation https://developers.google.com/ar/develop/scene-viewer
WEB = (5, 15)

# What each is judged by, and whose word that is. Where a source counts polygons, two triangles make one.
LIMITS = {
    "pc": {
        # Overwatch: 30,000 for a hero, with 200 to 225 bones for most and 256 at most. Where bones get heavy is our estimate. Killzone Shadow Fall: 40,000. God of War's Kratos: 80,000 polygons.
        # https://www.gosugamers.net/overwatch/news/35188-interesting-insight-into-overwatch-tech-art
        # https://www.guerrilla-games.com/media/News/Files/GDC2014_Valient_Killzone_Graphics.pdf
        # https://blog.playstation.com/2019/12/16/the-polygonal-evolution-of-5-iconic-playstation-characters/
        "main": ({**PERSON["pc"], "triangles": (40_000, 160_000), "bones": (225, 500)},
                 "from the budgets of Overwatch and Killzone to God of War's Kratos"),
        # Overwatch: 15,000 for a hero's weapons. Team Fortress 2: 6,500 polygons. Nobody publishes an upper end. https://www.teamfortress.com/workshop/
        "held": ({**PERSON["pc"], "triangles": (15_000, 60_000)}, "Overwatch's budget for weapons. Where triangles get heavy is our estimate"),
        "character": (PERSON["pc"], "from Overwatch's budget for a hero to what Second Life lets in"),
        # Dota 2: 2,000 to 3,500 for small units and pets, 60 bones. https://www.dota2.com/workshop/requirements https://support.steampowered.com/kb/8986-WRAZ-1046
        "crowd": (dict(triangles=(3_500, 10_000), draws=(1, 4), materials=(1, 4), memory=(5, 20), bones=(60, 150)),
                  "Valve's budgets for the small units of Dota 2. Where it gets heavy is our estimate"),
        # Epic for Fortnite: 400 to 9,000 polygons by size and detail, with care above 20,000 vertices. Roblox refuses meshes above 20,000. Khronos and Google: 100,000 for one thing alone.
        # https://dev.epicgames.com/documentation/en-us/fortnite/fortniteready-assets-best-practices-in-fortnite https://create.roblox.com/docs/art/modeling/specifications
        "prop": ({**PERSON["pc"], "triangles": (20_000, 100_000), "file": WEB},
                 "from Epic's and Roblox's for a prop to Khronos' and Google's for one thing shown alone"),
        # Doom Eternal: 3 million in view. Modern Warfare: 16 million at most. Console games: 2,000 to 3,000 draw calls. GTA V: 4,155.
        # https://advances.realtimerendering.com/s2020/RenderingDoomEternal.pdf https://www.adriancourreges.com/blog/2015/11/02/gta-v-graphics-study/
        # https://blog.activision.com/call-of-duty/2019-06/Initial-Intel-Call-of-Duty-Modern-Warfares-game-engine-is-put-through-its-paces
        "place": (dict(triangles=(3_000_000, 16_000_000), draws=(2_000, 4_000), memory=(1_000, 4_000)),
                  "from Doom Eternal's budget for all it shows at once to the most in Modern Warfare. Texture memory is our estimate"),
    },
    "phone": {
        # Google's robot: 11,000. Roblox's body: 10,742. Spatial refuses above 22,500.
        # https://developer.android.com/games/optimize/geometry https://create.roblox.com/docs/art/characters/specifications https://docs.spatial.io/components/custom-avatars
        "main": ({**PERSON["phone"], "triangles": (11_000, 22_500)}, "Google's, Roblox's and Spatial's for one figure"),
        # Roblox: 4,000 for something worn or carried.
        "held": ({**PERSON["phone"], "triangles": (4_000, 10_000)}, "Roblox's for something worn or carried. Where triangles get heavy is our estimate"),
        "character": (PERSON["phone"], "from Decentraland's for a whole body to what Roblox lets in"),
        # Google's demo of an army: 360 for a soldier, 3,000 for the largest thing around them.
        "crowd": (dict(triangles=(1_000, 3_000), draws=(1, 2), materials=(1, 2), memory=(1, 5), bones=(30, 75)), "Google's demo of an army on a phone. All but the triangles are our estimate"),
        # Epic's table for Fortnite covers phones too. Google: 50,000 at best for one thing shown alone.
        "prop": ({**PERSON["phone"], "triangles": (9_000, 50_000), "file": WEB}, "from Epic's for a prop to Google's for one thing shown alone"),
        # Epic and Sketchfab: 500,000. Meta: 1.8 million and 300 draw calls for a Quest 3. Arm: 1,000 draw calls.
        # https://developers.meta.com/vr/documentation/unity/unity-perf/ https://help.sketchfab.com/en/articles/16152043
        "place": (dict(triangles=(500_000, 1_800_000), draws=(300, 1_000)), "Epic's, Meta's and Arm's for all that's in view"),
    },
}


class Stat(NamedTuple):
    title: str
    means: str  # for somebody who has never heard the word
    worth: "Callable | None"  # what its limits apply to, or None where more is neither better nor worse
    say: Callable  # the number, as people read it
    note: Callable  # what else to know about this model's number


HEAVY = "more than is light for a game: "  # what page.py answers instead of drawing a page, when it was asked to look first


class Cell(NamedTuple):
    title: str
    means: str
    number: str
    note: str = ""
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


def far_away(f):
    if f["lighter"] is None:  # a master never goes into a game
        return ""
    return "Far away " + ", then ".join(f"{n:,}" for n in f["lighter"]) if f["lighter"] else "No lighter copy for far away"


def across(f):
    wide, deep = (length(v, f["imperial"]) for v in f["extent"][:2])
    return f"{wide} wide, {deep} deep" + ("" if 0.005 < max(f["extent"]) < 800 else ". Check its scale")


STATS = {
    "triangles": Stat("TRIANGLES", "flat pieces its surface is made of", lambda f: f["triangles"], lambda f: f"{f['triangles']:,}", far_away),
    "draws": Stat("DRAW CALLS", "separate jobs for the graphics card", lambda f: f["draws"], lambda f: f"{f['draws']:,}", lambda _: ""),
    "memory": Stat("TEXTURE MEMORY", "room its pictures take on the graphics card", lambda f: f["memory"], lambda f: f"{f['memory']:,.3g} MB" if f["pictures"] else "none",
                   lambda f: f"{quantity(f['pictures'], 'picture')}, the largest {f['largest']:,} px" if f["pictures"] else "Plain colours only"),
    "bones": Stat("BONES", "joints that bend it", lambda f: f["bones"], lambda f: f"{f['bones']:,}" if f["bones"] else "none", lambda _: ""),
    "clips": Stat("MOVEMENTS", "clips a game can play", None, lambda f: f"{len(f['clips'])}" if f["clips"] else "none", lambda f: ", ".join(f["clips"])),
    "materials": Stat("MATERIALS", "kinds of surface, each drawn by itself", lambda f: f["materials"], lambda f: f"{f['materials']:,}", lambda _: ""),
    "file": Stat("FILE SIZE", "to download and load", lambda f: f["bytes"] / 1e6, lambda f: f"{f['bytes'] / 1e6:,.3g} MB", lambda _: ""),
    "size": Stat("REAL SIZE", "how tall it is in the game", None, lambda f: length(f["extent"][2], f["imperial"]), across),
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


def cells(facts, names, target="pc", role="prop", master=None):
    """A model's numbers, each with how heavy it is and, for the game's copy of a master, what that saved. One that nobody can judge, or that isn't there, has no load."""
    limits = LIMITS[target][role][0] if role in LIMITS[target] else {}
    for name in names:
        stat = STATS[name]
        load_, word, note = None, "", stat.note(facts)
        if stat.worth and (value := stat.worth(facts)):
            if name in limits:
                load_ = load(value, *limits[name])
                word = next(word for most, word in WORDS if load_ <= most)
            if master and (was := stat.worth(master)) and was != value:
                note = ". ".join(filter(None, [f"{'Down' if value < was else 'Up'} from {stat.say(master)} in the master", note]))
        yield Cell(stat.title, stat.means, stat.say(facts), note, load_, word)


def basis(target, role):
    """What the colours mean, for the foot of the page."""
    if role == "master":
        return "Read from the file itself. A master is the heavy original, so its numbers aren't judged. A game needs the lighter copy that game.py makes from it."
    return f"Read from the file itself. Green is light work for {TARGETS[target]}, red is heavy, for {ROLES[role]}. Limits gathered from what studios and platforms publish, here {LIMITS[target][role][1]}. Where nobody publishes one, as for the most texture memory, it's our estimate."
