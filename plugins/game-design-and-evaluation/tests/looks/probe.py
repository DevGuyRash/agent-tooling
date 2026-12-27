"""Draws the shapes of models.py one by one and says what came out, a line of JSON for each."""

import json
from pathlib import Path
import sys

import numpy as np

from looks.atlas import BANDS, _relief
from looks.comic import _ink
from looks.drawing.acting import acting
from looks.kit import _cast
from looks.radiograph import _ray
from paper.paint import load
from photo.reading import Opened

work = Path(sys.argv[-1])
file = lambda name: str(work / f"{name}.glb")
open_ = lambda name: Opened(file(name))
say = lambda name, **what: print("PROBE " + json.dumps(dict(name=name, **what)))


def drawn(function, shape, dots, **told):
    """What a function drew, as rows of red, green, blue and how much of each dot is filled."""
    path = work / "probe.png"
    function(open_(shape) if shape else None, str(path), dots, "draft", "auto", **told)
    return load(path)


grey = lambda picture: picture[..., :3].mean(-1)

(front,), = _relief.survey([file("Stairs")], [(0, 0)])
say("survey", low=front["low"], top=front["top"], frame=front["frame"], shares=[front["shares"][0], front["shares"][-1]])
(leg,), = _relief.survey([file("Leg")], [(0, 0)])
say("places", places=leg["places"])

bands = [i / (len(BANDS) - 1) for i in range(len(BANDS))]
map_ = drawn(_relief.island, "Stairs", (480, 260), around=0, up=0, frame=(-1.2, -0.15, 1.2, 1.15), low=front["low"], step=0.05, bands=bands)
row = lambda up: round((1.15 - up) / 1.3 * 260)
column = lambda across: round((across + 1.2) / 2.4 * 480)
patch = lambda picture, across, up, size=8: picture[row(up) - size : row(up) + size, column(across) - size : column(across) + size]
say("island", stair=np.median(patch(map_, 0, 0.25)[..., :3], (0, 1)).tolist(), wall=np.median(patch(map_, 0.75, 0.75)[..., :3], (0, 1)).tolist(), sea=float(patch(map_, 1.15, 1.10, 4)[..., 3].mean()),
    land=float(patch(map_, 0, 0.25)[..., 3].mean()))
own = drawn(_relief.island, "Stairs", (480, 260), around=0, up=0, frame=(-1.2, -0.15, 1.2, 1.15), low=front["low"], step=0.05)
near = own[row(0.6) - 20 : row(0.6) + 20, column(-1.06) : column(-1.005)]  # the water before the left shore
lamp = drawn(_relief.island, "Lamp", (480, 260), around=0, up=0, frame=(-1.2, -0.15, 1.2, 1.15), low=-0.5, step=0.05)
say("shining", dark=np.median(patch(lamp, -0.5, 0.5)[..., :3], (0, 1)).tolist(), lit=np.median(patch(lamp, 0.5, 0.5)[..., :3], (0, 1)).tolist())
say("painted", stair=np.median(patch(own, 0, 0.25)[..., :3], (0, 1)).tolist(), surf=float(((near[..., :3].min(-1) > 0.8) & (near[..., 3] > 0.8)).mean()))

say("pieces", **_cast.castings(open_("Blocks")))
surface = open_("Table").subject.surface
say("kinds", table=_cast._kinds(surface, *_cast._split(surface)), counted=_cast.castings(open_("Table")))
kit = drawn(_cast.frame, "Blocks", (300, 367), name="BOX", plastic="#119e97", ground="#0f8f89", around=-28, tall=1.22, span=1.17, hero=[0.6, 0.3])
red = (kit[..., 0] > 0.35) & (kit[..., 1] < 0.6 * kit[..., 0])
say("kit", red=float(red.mean()), below=float(np.nonzero(red)[0].mean() / len(kit)) if red.any() else 0)
step = drawn(_cast.step, "Blocks", (520, 220), around=0, up=0, frame=(-1.5, -0.1, 1.5, 1.1), far=0.0, before=1, now=3, tint="#119e97", units=520)
green = (step[..., 1] > 1.5 * step[..., 0]) & (step[..., 3] > 0.9)
filled = step[..., 3] > 0.9
runs = lambda line: int((np.diff(np.concatenate([[0], line.astype(int)])) == 1).sum())
say("step", things=runs(filled[-30]), added=runs(green[-30]))

pots = drawn(_cast.pots, "", (400, 110), paints=[["#c81414", 1.0], ["#c81414", 0.2]], lids="#2a9bd6", size=0.15)
red = (pots[..., 0] > 0.25) & (pots[..., 1] < 0.45 * pots[..., 0])
say("pots", full=float(red[:, :200].mean()), low=float(red[:, 200:].mean()))

film = grey(drawn(_ray.film, "Nested", (400, 300), around=0, up=0, frame=(-2, -0.5, 2, 2.5), far=0.0))
at = lambda picture, x, z, frame=(-2, -0.5, 2, 2.5): float(np.median(picture[round((frame[3] - z) / (frame[3] - frame[1]) * picture.shape[0]) - 3 :][:6, round((x - frame[0]) / (frame[2] - frame[0]) * picture.shape[1]) - 3 :][:, :6]))
say("film", nothing=at(film, 0, 2), once=at(film, -1.4, 0.12), twice=at(film, -1.0, 0.5), empty=at(film, 1.0, 0.5))
bones = grey(drawn(_ray.film, "Leg", (300, 300), around=0, up=0, frame=(-1.5, -0.5, 1.5, 2.5), far=0.0))
leg_at = lambda x, z: at(bones, x, z, (-1.5, -0.5, 1.5, 2.5))
say("bones", shin=leg_at(0.6, 1.0), across=leg_at(0.0, 1.7), beside=leg_at(-0.4, 0.8), beyond=leg_at(0.6, 1.92))
twice = grey(drawn(_ray.film, "Leg", (300, 300), around=0, up=0, frame=(-1.5, -0.5, 1.5, 2.5), far=0.0, clip="Walk", at=0.5, also=[(0.0, 0.3)]))
moved = lambda x, z: at(twice, x, z, (-1.5, -0.5, 1.5, 2.5))
say("exposed", nothing=moved(-1.25, 1.92), before=moved(-0.92, 1.92), both=moved(-0.3, 0.8))
say("levels", heights=_ray.levels(open_("Blocks")))
cut = grey(drawn(_ray.slices, "Nested", (400, 100), heights=[0.1, 0.5], columns=2, frame=(-1.6, -0.6, 1.6, 0.6)))
inside = lambda cell, x: float(np.median(cut[42:58, cell * 200 + round((x + 1.6) / 3.2 * 200) - 5 :][:, :10]))
say("cut", solid=inside(0, -1.0), both=inside(1, -1.0), lidless=inside(1, 1.0), outside=inside(0, 0.0))

inked = drawn(_ink.inked, "Stairs", (480, 260), around=0, up=0, frame=(-1.2, -0.15, 1.2, 1.15), units=480)
blue = lambda picture: (picture[..., 2] > 1.5 * picture[..., 0]) & (picture[..., 2] > 0.3)
bright = lambda picture: float((picture[..., 1] > 0.6).mean())  # green is in the threads and in nothing else here
say("inked", threads=bright(inked), blue=float(blue(inked).mean()), black=float(((inked[..., :3].max(-1) < 0.2) & (inked[..., 3] > 0.9)).mean()), around=float(inked[:6, :, 3].max()))
lamp = drawn(_ink.inked, "Lamp", (480, 260), around=0, up=0, frame=(-1.2, -0.15, 1.2, 1.15), units=480)
say("glow", dark=np.median(patch(lamp, -0.5, 0.5)[..., :3], (0, 1)).tolist(), lit=np.median(patch(lamp, 0.5, 0.5)[..., :3], (0, 1)).tolist())
say("face", held=_ink.face(open_("Leg")), front=_ink.face(open_("Stairs")))
say("acting", **acting(open_("Leg")))
say("weave", long=_ink.weave(open_("Lamp")))
shadow = drawn(_ink.shadow, "Stairs", (480, 260), around=0, up=0, frame=(-1.2, -0.15, 1.2, 1.15), units=480, tint="#cc0000")
say("shadow", colour=np.median(patch(shadow, 0, 0.25)[..., :3], (0, 1)).tolist(), filled=float(shadow[..., 3].mean()))
rim = drawn(_ink.inked, "Lamp", (480, 260), around=215, up=0, frame=(-1.2, -0.15, 1.2, 1.15), units=480, rim="#00ff00")  # from behind, where the side of its dark half turns away
say("rim", edge=float(((rim[..., 1] > 0.6) & (rim[..., 0] < 0.4)).mean()))
wired = drawn(_ink.wired, "Stairs", (480, 260), around=0, up=0, frame=(-1.2, -0.15, 1.2, 1.15), units=480)
say("wired", threads=bright(wired))
