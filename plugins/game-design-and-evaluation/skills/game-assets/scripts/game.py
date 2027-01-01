#!/usr/bin/env python3
"""Turn what you built into the light file a game loads, and photograph the two side by side.
A .py model runs in Blender and builds the scene. Only name scripts you trust.

  game.py Fox.blend                          or .glb .fbx .obj and so on, or build.py, which is run first
  game.py Fox.blend -o game --tris 12000     where to put it, and how many triangles to aim for
  game.py Valley.blend --only "Bison*"       just the objects whose names match, so each thing gets a file of its own

It lays out one sheet of texture, prints colour, relief, shine and glow onto it, drops what nobody can see, and keeps bones and
clips. You get NAME.glb, two lighter copies for far away, a simple shape to bump into, the textures, a .blend with both, and
before-after.png: both from four sides, where they differ most, and the lighter copies. Open that picture. What you built stays as it was.
"""
import os
import sys

sys.dont_write_bytecode = True
import look
import record
import revisions
import run
from typed import Reader


def outputs(folder, name):
    """Every file this may write."""
    return [os.path.join(os.path.abspath(folder), file) for file in [name + end for end in (".glb", "_lod1.glb", "_lod2.glb", "_collision.glb", ".blend", ".json")] + ["before-after.png", "paint.png"]
            + [os.path.join("textures", "%s_%s%s" % (name, what, kind)) for what in ("color", "normal", "orm", "glow") for kind in (".jpg", ".png")]]


def main():
    p = Reader(description=__doc__)
    p.add_argument("model", type=revisions.model)
    p.add_argument("-o", "--out", help="folder for the game files, 'game' beside the model unless you say")
    p.add_argument("--name", help="what to call it, the model's own name unless you say")
    p.add_argument("--only", action="append", metavar="NAMES", help="only objects whose names match, with * for anything")
    p.add_argument("--paint", action="append", metavar="PICTURE", help="grow the fur, stone or brushwork this picture shows over everything that's still one plain colour. '#rrggbb=x,y,width,height' says where in it a colour shows best, '#rrggbb=none' leaves one plain")
    p.add_argument("--tris", type=int, help="how many triangles to aim for. It says so where the shape can't do with that few. Without it, as few as keep every part within a pixel of a large picture")
    p.add_argument("--tex", type=int, help="texture size in pixels, chosen to suit the model unless you say")
    p.add_argument("--by", metavar="NAME", help="who made it, to be written into every file. What a .glb already says of that goes along by itself")
    p.add_argument("--licence", "--license", metavar="TEXT", help="what it may be used for, such as 'CC BY 4.0', to be written there too")
    p.add_argument("--engine", choices=("auto", "cpu"), default="auto", help="use cpu for baking and proof pictures without a card")
    a = p.parse_args()
    if not os.path.exists(a.model):
        sys.exit(a.model + ": no such file")
    out = a.out or os.path.join(os.path.dirname(revisions.beside(os.path.abspath(a.model))), "game")
    name = a.name or revisions.beside(a.model).stem
    paint = [x if "=" in x else os.path.abspath(x) for x in a.paint or ()]
    made = outputs(out, name)
    try:
        look.unharmed([a.model, *paint], made)
    except RuntimeError as error:
        sys.exit("error: %s" % error)
    with record.timed(a.model, "export", "game.py", file=made[0], begin=False) as noted:
        code = run.play("from gde import door, game; door.open_any(%r, %r); game.hand_over(%r, %r, only=%r, tris=%r, tex=%r, paint=%r, writes=%r, by=%r, licence=%r)" % (
            os.path.abspath(a.model), a.only, os.path.abspath(out), name, a.only, a.tris, a.tex, paint, made, a.by, a.licence), cpu=a.engine == "cpu")
        noted["failed"] = bool(code)
    sys.exit(code)


if __name__ == "__main__":
    main()
