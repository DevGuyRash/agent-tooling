"""Finish: the last line of every build. It looks at all of it, says what stands out, and hands it over.

    finish(view=(35, 12), light="studio")       # python3 run.py build.py            all sides, and what to check
                                                # python3 run.py build.py --final    the same, the portrait and the game files
"""
import os
import sys
import bpy
import numpy as np
from . import audit as _audit, game, look


def _plain(obs):
    """How much of the surface is one flat colour with no grain at all, and which materials those are."""
    area = {}
    for o in obs:
        if o.type != "MESH":
            continue
        n = len(o.data.polygons)
        a, which = np.empty(n, np.float32), np.empty(n, np.int32)
        o.data.polygons.foreach_get("area", a)
        o.data.polygons.foreach_get("material_index", which)
        a *= abs(o.matrix_world.determinant()) ** (2 / 3)
        for i, slot in enumerate(o.material_slots):
            if slot.material:
                area[slot.material] = area.get(slot.material, 0) + float(a[which == i].sum())
    flat = {}
    for m, a in area.items():
        shaders = [n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"] if m.node_tree else []
        if shaders and not any(s.inputs[k].is_linked for s in shaders for k in ("Base Color", "Normal", "Roughness")):
            flat[m.name] = a
    return sum(flat.values()) / max(sum(area.values()), 1e-12), sorted(flat, key=flat.get, reverse=True)


def _beside(path, ref, view, width=900):
    """The picture next to the model from about the same side, when no camera has been worked out yet."""
    a = look.load(ref)
    h, w = a.shape[:2]
    size = (width, round(width * h / w))
    look.photo(path, view=view, size=size, samples=24, floor=False)
    b = look.load(path)
    a = look.resize(a, width)[:b.shape[0], :b.shape[1]]
    look.save(path, look.grid([look.write(a, 0, 0, "picture"), look.write(b[:a.shape[0], :a.shape[1]], 0, 0, "model")], 2))


def finish(name=None, like=None, view=(35, 12), light="studio", back="#8d8a86", lens=85, tris=15000, tex=2048, files=None):
    """Put this last in build.py. like: the picture to match, as a Shot or a path. view, light, back and lens are for the portrait; view="like" takes it
    from the picture's own camera, light="own" with your own lamps. tris and tex are the game file's budget. files={"bison": [its objects], "valley":
    [the rest]} makes a game file for each, which suits a place, or anything whose parts are used apart."""
    here = os.path.dirname(os.path.abspath(sys._getframe(1).f_globals.get("__file__", "build.py")))
    to = lambda f: os.path.join(here, f)
    final, obs = "--final" in sys.argv, look.shown()
    name = name or os.path.basename(here)
    if not obs:
        raise RuntimeError("there is nothing to look at: build something above finish()")
    solved = getattr(like, "x", None) is not None
    say = []
    look.sheet(to("all-sides.png"), size=420)
    say.append("LOOK AT  all-sides.png: every side. Which one is weakest?")
    if solved:
        like.compare(to("beside.png"))
        say.append("LOOK AT  beside.png: their picture, yours through the same camera, its edges over theirs, and what is near or far.")
    elif like is not None:
        _beside(to("beside.png"), getattr(like, "path", like), view)
        say.append("LOOK AT  beside.png: their picture next to yours. The camera is a guess until ref.solve() has run.")
    found = _audit.audit(to("suspects.png"), obs)
    if found:
        say.append("LOOK AT  suspects.png: %d places. Some may be meant." % len(found))
    part, names = _plain(obs)
    if part > .25 and not look.is_flat(obs):
        say.append("PLAIN    %d%% of the surface is one flat colour with no grain, weave or brushwork: %s. Right for some styles. If not, make() has kind= and swatch=." % (
            100 * part, ", ".join(names[:6])))
    arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    alone = [o.name for o in obs if o.animation_data and (o.animation_data.action or o.animation_data.nla_tracks)]
    if alone and not arms:
        say.append("MOVES    %s by themselves. Only bones reach the game file: give each a bone=, then skeleton() and bind()." % ", ".join(alone[:5]))
    elif not arms:
        say.append("STILL    nothing in it moves.")
    if final:
        size = (1920, 1440)
        if view == "like" and solved:
            like.camera()
            size = (1920, round(1920 * like.h / like.w))
        look.photo(to("hero.png"), view=None if view == "like" and solved else view if view != "like" else like.view, light=light, back=back, lens=lens, size=size)
        for n, part in (files or {name: obs}).items():
            arm = next((a for a in arms if any(o.parent == a or any(m.type == "ARMATURE" and m.object == a for m in o.modifiers) for o in part)), None)
            game.ship(to("game"), n, tris=tris, tex=tex, obs=part, arm=arm)
        say += ["LOOK AT  hero.png and game/before-after.png: the portrait, and the game file next to what you built."]
    else:
        say.append("NEXT     fix what stands out and run it again. When it's good: run.py build.py --final")
    print("\n" + "\n".join(say))
