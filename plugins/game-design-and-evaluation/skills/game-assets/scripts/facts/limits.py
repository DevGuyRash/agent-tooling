"""What is light work for a machine and what is heavy, whose word that is, and the screen that distances are worked out for. Plain Python."""
import math

TALL, ANGLE = 1080, 60
SHARP = TALL / 2 / math.tan(math.radians(ANGLE / 2))  # dots of the screen to a metre that is one metre away
SCREEN = f"On a screen {TALL} dots tall that shows {ANGLE} degrees from top to bottom"

WORDS = (1 / 3, "good"), (2 / 3, "fair"), (math.inf, "heavy")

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


def guess(extent, bones):
    """What a model most likely is, for choosing its limits: a place if it's large, somebody if it has a skeleton, or else a thing. extent: metres across, deep and tall."""
    if max(extent) > 15:
        return "place"
    return "character" if bones > 5 else "prop"


def load(value, good, heavy):
    """From 0, light, to 1, heavy. A third is where good ends and two thirds where heavy begins. Each doubling weighs the same, as it does for a machine."""
    return min(1.0, max(0.0, (1 + math.log(value / good) / math.log(heavy / good)) / 3))


JUDGED = {name for roles in LIMITS.values() for ranges, _ in roles.values() for name in ranges}  # every number that somebody has published a limit for


def grade(name, value, target, role):
    """How heavy a number is, from 0 to 1, and the word for it. Nobody judges a master, since no game loads it, and nobody has published a limit for most things."""
    limits = LIMITS[target].get(role, ({},))[0].get(name)
    if not limits or not value:
        return None, ""
    weight = load(value, *limits)
    return weight, next(word for most, word in WORDS if weight <= most)
