"""Models that were never built, for laying out pages of any number of them without Blender: of every size and shape, with names of every length and numbers of every kind."""

import math
import random

import asking
from facts.say import length

NAMES = ("Lantern", "Treasure chest", "Marrow", "V8", "Water gun", "Jug", "A cold-storage container for mermaids' backpacks", "Ladder", "The elephant that nobody could keep out of the bath, take two",
         "Donaudampfschifffahrtsgesellschaft", "游戏灯笼", "Spoon")
ROUND = [(math.cos(k * 2.399963) * math.sqrt(1 - up * up), math.sin(k * 2.399963) * math.sqrt(1 - up * up), up) for k in range(120) for up in [1 - 2 * (k + 0.5) / 120]]


def model(i, **more):
    """One of them, the same every time. more: what's to be otherwise about it."""
    dice = random.Random(i)
    tall = math.exp(dice.uniform(math.log(0.012), math.log(26)))
    wide, deep = (tall * math.exp(dice.uniform(-1.6, 1.3)) for _ in range(2))
    boxy = dice.uniform(0.25, 1.0)
    bent = lambda v: math.copysign(abs(v) ** boxy, v)
    outline = [(bent(x) * wide / 2, bent(y) * deep / 2, (bent(z) + 1) / 2 * tall) for x, y, z in ROUND]
    clips = [dict(name=name, seconds=1.5, outline=outline, along=[k / 24 for k in range(25)], moves=0.2, closes=True, most=0.5) for name in dice.sample(["Walk", "Idle", "Falls asleep standing up"], dice.choice((0, 0, 1, 3)))]
    told = dict(foot=(0.0, 0.0, 0.0), size=(wide, deep, tall), outline=outline, clips=clips, bones=0, missing=[], triangles=int(math.exp(dice.uniform(3, 15))), memory=math.exp(dice.uniform(-3, 7)),
                draws=dice.choice((1, 1, 2, 9, 140)))
    told.update(more)
    told["reach"] = math.dist((0, 0, 0), told["size"])
    told["colours"] = [("#%06x" % dice.randrange(1 << 24), share) for share in (0.5, 0.3, 0.2)]
    number = lambda name, title, value, said, note="": dict(name=name, title=title, means="what it says about a model, in words that anybody knows", stage="export", wrong=False, value=value, said=said,
                                                            note=note, state="known" if said not in ("–", "?") else "none")
    told["facts"] = [
        number("triangles", "Triangles", told["triangles"], f"{told['triangles']:,}"), number("draws", "Draw calls", told["draws"], str(told["draws"])),
        number("memory", "Texture memory", told["memory"], f"{told['memory']:,.3g} MB", "3 pictures, the largest 2,048 px"), number("materials", "Materials", 1, "1"),
        number("clips", "Movements", len(clips) or None, str(len(clips)) if clips else "none", ", ".join(clip["name"] for clip in clips)),
        number("clips_that_loop", "Clips that loop", 1 if clips else None, "1" if clips else "–", "" if clips else "it has no movements"),
        number("strays", "Strays from it", None, "–", "it takes another model to hold it against"), number("missing", "Missing here", None, "–", "it takes another model to hold it against"),
        number("size", "Real size", list(told["size"]), length(told["size"][2]), f"{length(told['size'][0])} wide, {length(told['size'][1])} deep"),
    ]
    one = asking.Model(f"/nowhere/{i}.obj", told.pop("name", "") or NAMES[i % len(NAMES)] + (f" {i // len(NAMES) + 1}" if i >= len(NAMES) else ""), by="Ada" if i % 3 else "", effort="medium")
    one.meet(told)
    return one


def page(models, parts, wide=1600, **more):
    """What somebody would get who asked for these parts. more: what else they asked for, as asking.Page has it."""
    ask = asking.Page(models, parts=parts, wide=wide, **more)
    ask.settle()
    return ask
