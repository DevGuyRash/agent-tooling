"""Models that nobody made, for laying out pages of any number of them in no time and without Blender: of every size and shape, with names of every length and numbers of every kind, and with everything that
is ever read of one. Plain Python."""
import base64
import math
import random

import asking
from facts.say import length
from photo import axes, bounds, landed

NAMES = ("Lantern", "Treasure chest", "Marrow", "V8", "Water gun", "Jug", "A cold-storage container for mermaids' backpacks", "Ladder", "The elephant that nobody could keep out of the bath, take two",
         "Donaudampfschifffahrtsgesellschaft", "游戏灯笼", "Spoon", "mixamorig:LeftHand_FINAL_v2 (3)", "صندوق الكنز")
AWKWARD = {  # what a model can be like, in metres: across, deep and tall
    "a coin": (0.024, 0.024, 0.002), "a sword": (0.12, 0.03, 1.1), "a needle": (0.004, 0.004, 0.6), "a rug": (2.0, 1.4, 0.0), "a line": (0.4, 0.0, 0.0), "a crate": (1.0, 1.0, 1.0), "a tower": (8.0, 8.0, 30.0),
    "a train": (40.0, 14.0, 14.0), "a spider": (10.0, 9.0, 7.6), "a speck": (2e-4, 2e-4, 2e-4), "a planet": (5e7, 5e7, 5e7),
}


def ball(many):
    """That many places all over a ball of radius 1."""
    return [(math.cos(k * 2.399963) * math.sqrt(1 - up * up), math.sin(k * 2.399963) * math.sqrt(1 - up * up), up) for k in range(many) for up in [1 - 2 * (k + 0.5) / many]]


ROUND, CLOSELY = ball(120), ball(1200)


class Model(asking.Model):
    picture_size = 1200, 900  # of the picture that it was to match, where it has one


def model(i, **more):
    """One of them, the same every time. more: what's to be otherwise about it, by the name it's read under."""
    dice = random.Random(i)
    tall = math.exp(dice.uniform(math.log(0.012), math.log(26)))
    wide, deep = (tall * math.exp(dice.uniform(-1.6, 1.3)) for _ in range(2))
    boxy = dice.uniform(0.25, 1.0)
    wide, deep, tall = size = more.get("size", (wide, deep, tall))
    bent = lambda v: math.copysign(abs(v) ** boxy, v)
    filled = lambda ball: [(bent(x) * wide / 2, bent(y) * deep / 2, (bent(z) + 1) / 2 * tall) for x, y, z in ball]
    outline = more.get("outline", filled(ROUND))
    along = [k / 24 for k in range(25)]
    clips = [dict(name=name, seconds=1.5, outline=outline, along=along, moves=0.2, closes=True, most=0.5) for name in dice.sample(["Walk", "Idle", "Falls asleep standing up"], dice.choice((0, 0, 1, 3)))]
    name, maps = more.pop("name", "") or NAMES[i % len(NAMES)] + (f" {i // len(NAMES) + 1}" if i >= len(NAMES) else ""), ("flat", "relief", "rough", "metal", "occlusion", "height", "glow", "solid")
    told = dict(
        foot=(0.0, 0.0, 0.0), size=size, outline=outline, body=filled(CLOSELY), clips=clips, bones=0, missing=[], beside=[], plays=[], pictured=[], triangles=int(math.exp(dice.uniform(3, 15))), memory=math.exp(dice.uniform(-3, 7)),
        draws=dice.choice((1, 1, 2, 9, 140)), pieces=dict(many=12, much=0.7, outline=[tuple(1.6 * v for v in point) for point in outline]), blocks=[1, 3, 4, 6, 8, 10, 12, 14, 16], lamps=[],
        closeup=[dict(name="face", at=[0, -deep / 2, tall * 0.9], reach=tall * 0.1, toward=[0, -1, 0], front=0.0), dict(name="detail 1", at=[0, deep / 2, tall / 2], reach=tall * 0.1, toward=[0, 1, 0], front=0.0)],
        named=[dict(name=name, kind=kind, low=[x * wide - wide / 9, -deep / 2, z * tall], high=[x * wide + wide / 9, deep / 9, (z + 0.2) * tall])
               for name, kind, x, z in (("Head", "parts", 0, 0.8), ("gold_chain_L", "parts", 0.3, 0.5), ("gold_chain_R", "parts", -0.3, 0.5), ("gold_ring", "parts", 0, 0.4), ("hand.L", "bones", 0.4, 0.3), ("hand.R", "bones", -0.4, 0.3), ("gold_dust", "bones", 0, 0),
                                              ("Iron", "materials", 0.1, 0.1))],
        maps=dict(materials=[dict(name="Wood", share=0.7, pictures={coat: [f"{coat}.png", 1024, 1024] for coat in maps}), dict(name="Iron", share=0.3, pictures={})], seams=40,
                  has=dict.fromkeys((*maps[1:], "sheets"), True) | dict(drawn=False)),
        nearby=dict(lighter=[dict(file=f"{name}_lod{k}.glb", triangles=12345 // 2**k, off=max(size) * 4**k, dots=935 / (max(size) * 4**k)) for k in (1, 2)], collision=dict(file=f"{name}_collision.glb", triangles=12)),
        screens=["AgX", "ACES 2.0", "Standard"], faces=dict(names=["Blink", "Smile", "Frown"], at=[0, -deep / 2, tall * 0.9], reach=max(size) * 0.1),
        shares={"time_in_each_stage": dict(said="1 h 10 min", each=[["blocking", 600, "10 min"], ["sculpting", 3000, "50 min"], ["ambient_occlusion", 5, "5 s"], ["uv", 595, "10 min"]]),
                "what_fills_it": dict(said="10 MB", each=[["pictures", 9.0, "9 MB"], ["shape", 1.0, "1 MB"]])},
        skeleton=[dict(name=f"joint {k}", at=[0, 0, tall * k / 9], to=[[wide / 3, 0, tall * k / 9]], parent=k - 1, moves=0.1) for k in range(9)],
        paths={clip["name"]: [dict(name=f"joint {j}", points=[[wide / 3, 0.4 * deep * math.cos(k / 4), tall * j / 9] for k in range(25)]) for j in (3, 6)] for clip in more.get("clips", clips)},
        face=[[-wide / 9, -deep / 2, tall / 2], [wide / 9, 0, tall]], much=dict.fromkeys(maps, 0.0), weave=0.05, levels=[tall * (k + 0.5) / 8 for k in range(8)],
        acting={clip["name"]: dict(at=0.5, whole=True, box=[[-wide / 2, -deep / 2, 0], [wide / 2, deep / 2, tall]]) for clip in more.get("clips", clips)}, castings=dict(many=40, shown=34, steps=[1, 5, 12]),
    )
    told.update(more)
    told["reach"] = math.dist((0, 0, 0), told["size"])
    told["colours"] = more.get("colours", [("#%06x" % dice.randrange(1 << 24), share) for share in (0.5, 0.3, 0.2)])
    if "facts" not in more:
        told["facts"] = numbers(told)
    one = Model(f"/nowhere/{i} {name}.obj", name, by="Ada" if i % 3 else "", effort="medium", picture=more.get("picture", ""))
    one.meet(told)
    return one


def number(name, title, said, value, note="", stage="export"):
    return dict(name=name, title=title, means="what it says about a model, in words that anybody knows", stage=stage, wrong=False, value=value, said=said, note=note, state="known" if said not in ("–", "?") else "none")


def numbers(told):
    clips = told["clips"]
    return [
        number("triangles", "Triangles", f"{told['triangles']:,}", told["triangles"]), number("draws", "Draw calls", str(told["draws"]), told["draws"]),
        number("memory", "Texture memory", f"{told['memory']:,.3g} MB", told["memory"], "3 pictures, the largest 2,048 px"), number("materials", "Materials", "1", 1),
        number("clips", "Movements", str(len(clips)) if clips else "none", len(clips) or None, ", ".join(clip["name"] for clip in clips)),
        number("clips_that_loop", "Clips that loop", "1" if clips else "–", 1 if clips else None, "" if clips else "it has no movements"),
        number("strays", "Strays from it", "–", None, "it takes another model to hold it against"), number("missing", "Missing here", "–", None, "it takes another model to hold it against"),
        number("size", "Real size", length(told["size"][2]), list(told["size"]), f"{length(told['size'][0])} wide, {length(told['size'][1])} deep"),
    ]


def page(models, parts, wide=1600, **more):
    """What somebody would get who asked for these parts. more: what else they asked for, as asking.Page has it."""
    ask = asking.Page(models, parts=parts, wide=wide, **more)
    ask.settle()
    return ask


class Works:
    """Stands in for photo.work.Works, which has Blender find out what a page asks before it's laid out. Here it's always what a box would give."""

    engine, quality = "cpu", "draft"

    def __init__(self, models):
        self.models = {one.file: one for one in models}

    def call(self, by, files=(), kept=None):
        return getattr(self, by.partition(":")[2])([self.models[file] for file in files], **(kept or {}))

    def turned(self, models, **_):
        return [0] * (len(models) - 1)

    def held(self, models, names, imperial):
        return [{name: number(name, name.replace("_", " ").capitalize(), "3%", 0.03) for name in names} for _ in models[1:]]

    def places(self, models, moved, times, views, engine):
        """That they differ in three places, and one of those is only there in one of them."""
        spots, one = [], models[0]
        for k, edges in enumerate((0.0, 0.9, 0.3)):
            view, point = k % len(views), one.outline[(k * 37 + 5) % len(one.outline)]
            spots.append(dict(view=view, at=list(landed([tuple(point)], *views[view][:2])[0]), reach=one.reach * 0.08, edges=edges, bare=0.1, own=0.3 - 0.09 * k, much=0.2, point=list(point), seen=[True] * len(views)))
        return dict(share=[0.12] * (len(models) - 1), spots=spots)

    def finest(self, models, views, half, taken, many, engine):
        """That there's fine work at the first points of its outline, each seen from another side."""
        out = []
        for k in range(many):
            (around, up, _), point = views[k % len(views)], models[0].outline[(k * 37 + 5) % len(models[0].outline)]
            (across, high), = landed([tuple(point)], around, up)
            out.append(dict(view=(around, up), across=across, high=high, at=list(point), reach=half, worth=0.05 - 0.01 * k))
        return out

    def survey(self, models, views):
        return [[self.land(one, *view) for view in views] for one in models]

    @staticmethod
    def land(one, around, up):
        frame, back = bounds(one.outline, around, up), axes(around, up)[2]
        deep = [sum(a * b for a, b in zip(point, back)) for point in one.outline]
        top = max(deep) - min(deep)
        return dict(low=min(deep), top=top, frame=list(frame), shares=[top * k / 40 for k in range(41)], places=getattr(one, "places", []), grid=dict(across=90, down=90, heights=base64.b64encode(b"\1\1" * 90 * 90).decode()))
