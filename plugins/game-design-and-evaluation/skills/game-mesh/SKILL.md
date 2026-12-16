---
name: game-mesh
description: Turn a 3D model into one a game can run. Build a light, clean version over a heavy sculpt, scan or generated model, with its fine detail carried over in textures. Use when a model is too heavy, slow, messy or tears when it bends.
compatibility: Requires the complete Game Design & Evaluation plugin, Blender 4.5 or newer and Python 3.9 or newer.
---

# Game Mesh

Wrinkles, weave, scales and chipped stone are too much for a game to carry as triangles, and too much to leave out. So the game gets a light version fitted over the heavy one, wearing that detail in its textures. Done well, you can't tell the two apart from any side in a moving light, even when the heavy one has hundreds of times the triangles.

## Fit a light one over it

Give the triangles to the outline and to wherever it bends, in rings around each joint, the eyes and the mouth. Flat and hidden places need few. Unwrap it, then bake the heavy one's surface into its textures.

`look.py heavy.blend light.glb` puts the two side by side in the same light. Then go close, one part at a time. Compare outlines too, because an automatic remesh can drop an ear without saying so. Where the light one falls short, fix the mesh or the bake and look again.

If what you were given is light enough already, keep its mesh and its texture space, round the edges enough to catch the light, and unwrap what needs it.

## What a finished game mesh looks like

- **It works.** If it moves, it keeps its fullness in its deepest poses. Try them with a rough skeleton before you call it done. If it came with movements, hold the ones that matter, because an arm that looks better standing still can make a punch fall short.
- **It still comes apart.** Whatever turns, opens, breaks or gets swapped by itself stays a part of its own, on its own hinge. Everything else is joined.
- **It's ready to paint.** Every surface has texture space of its own, most of it where people will look, and the heavy one's detail is already baked in.
- **It's clean.** Every surface faces outward, none lies exactly on another, and nothing is kept that nobody can ever see.
- **It fits a game.** As light as its role needs, in triangles, draw calls and texture memory. True size in metres, facing forward, standing on the ground, parts named in plain words.
- **The heavy one is safe.** It stays in the source, since the next change starts there.

[look.py](../game-model/scripts/look.py) opens a file fresh and shows it from every side, as wires or in a moving pose, and lists faults that pictures hide. Baked detail shows in its lit view, since the clay view covers it. Give back the file, pictures of the two side by side, and a plain account of what went wrong and what still doesn't match.
