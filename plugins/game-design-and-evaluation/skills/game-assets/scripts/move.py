#!/usr/bin/env python3
"""Add movement to a copy. Reads Blender scenes, GLBs and the other formats game.py opens.
A .py model runs in Blender and builds the scene. Only name scripts you trust.

  move.py Fox.blend                         list joints, ground contacts, clips and part bounds
  move.py Fox.blend --walk 1.2             in place, for the game to carry at 1.2 metres/second
  move.py Fox.blend moves.json             bake poses, steps and contacts to Fox-motion.blend
  move.py Lamp.blend moves.json -o Lit.glb direct export for a model already game ready

A moves.json for a rig. All times inside a clip are fractions from 0 to 1.
{"clips":{
  "Walk":{"speed":1.2, "seconds":1, "feet":{"Left":0,"Right":0.5}, "lift":0.1,
          "wave":{"Tail":[0,0,18,0.12,1]}},
  "Startle":{"seconds":0.75, "turn":{"Head":[[0,0,0,0],[0.2,-25,0,12],[1,0,0,0]]}}
}}

turn and move take [time,x,y,z] keys in degrees or metres about the joint's
rest axes in the scene. They follow the parent. wave takes [x,y,z,lag,cycles]
for a delayed swing in degrees. scale takes [time,x,y,z] multipliers on a free
end part, e.g. blink an eye using [0,1,1,1],[0.1,1,1,0.08],[0.2,1,1,1].
To add to an old clip, set "base" to its name.
Only "Walk":{"base":"Walk",...} changes Walk on the copy. Its duration stays.
A torso edit keeps low feet on their existing paths. Set "feet":[] to release.

speed can be [vx,vy]. Forward is -Y. feet maps ankle or paw bones to touchdown
fractions. Without speed those feet stay planted. For a stride, omit feet to use
the lowest weighted parts. duty is the fraction down. body, bob, sway and roll
set the carrying joint, vertical and side shifts in metres and lean in degrees.

Unrigged separate pieces? Add joints beside clips. Unassigned meshes follow Body.
{"joints":{"Lid":{"at":[0,0.4,0.6],"parts":["Top*","Latch"]}},
 "clips":{"Open":{"turn":{"Lid":[[0,0,0,0],[0.8,-95,0,0],[1,-90,0,0]]}}}}
Give each joint its pivot at, optional parent and parts (names or * patterns).
For skin, give bones an end point and list continuous meshes in top-level skin.

pins in a clip connect joints. For example:
"pins":{"Hand":{"at":[0,0,1],"on":"Handle","links":2,"hold":[0,0.2,0.7,1]}}
at is the shared point in the rest scene. Follow on, or stay there in space.
links counts the turning bones ending with Hand. Zero moves it rigidly with
the anchor. hold means approach, held from, held until, release. Omit for all.
Use pole [x,y,z] to show which way a straight chain should bend.
If rigid shoes are weighted to the shins, top-level "soles":true adds ankle
bones on the copy. Check the new joint names before naming the feet.
Use one plain skeleton. Keep constraints, object animation or layered timelines
in their own build. Direct GLB needs portable materials. Use game.py for baking.
"""

from pathlib import Path
import sys

sys.dont_write_bytecode = True
import look
import record
import revisions
import run
from typed import Reader


def main():
    p = Reader(description=__doc__)
    p.add_argument("model", type=lambda word: Path(revisions.model(word)))
    p.add_argument("moves", nargs="?", type=Path)
    p.add_argument("-o", "--out", type=Path, help="new .blend or .glb")
    p.add_argument("--walk", type=float, metavar="SPEED")
    p.add_argument("--name", help="clip name for --walk")
    p.add_argument("--seconds", type=float)
    p.add_argument("--feet", nargs="+", metavar="BONE", help="feet in touchdown order")
    p.add_argument("--soles", action="store_true", help="with --walk, add ankles for separate rigid shoes weighted to shins")
    p.add_argument("--lift", type=float, metavar="METRES")
    a = p.parse_args()
    for f in (a.model, a.moves):
        if f and not f.is_file():
            p.error(f"{f} is not a file")
    src = a.model.absolute()
    out = a.out or revisions.beside(src).with_name(revisions.beside(src).stem + "-motion.blend")
    if out.suffix.lower() not in (".blend", ".glb"):
        p.error("the output ends in .blend or .glb")
    try:
        look.unharmed([src], [out])
    except RuntimeError as error:
        p.error(str(error))
    options = {k: v for k, v in vars(a).items() if k in ("seconds", "lift", "feet") and v is not None}
    if a.walk is not None:
        if a.moves or not a.walk > 0:
            p.error("--walk needs a positive speed and no moves file")
        plan = {"soles": a.soles, "clips": {a.name or "Walk": dict(options, speed=a.walk)}}
    else:
        if options or a.name or a.soles or (a.out and not a.moves):
            p.error("choose --walk SPEED or a moves.json")
        plan = str(a.moves.resolve()) if a.moves else None
    with record.timed(src, "animation", "move.py", file=out if plan else None, begin=False) as noted:
        code = run.play("from gde import motion; motion.run(%r, %r, %r)" % (str(src), plan, str(out.absolute())))
        noted["failed"] = bool(code)
    sys.exit(code)


if __name__ == "__main__":
    main()
