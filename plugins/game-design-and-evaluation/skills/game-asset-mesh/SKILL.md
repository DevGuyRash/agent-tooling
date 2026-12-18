---
name: game-asset-mesh
description: Turn a 3D model into one a game can run. Build a light, clean version over a heavy sculpt, scan or generated model, with its fine detail carried over in textures. Use when a model is too heavy, slow, messy or tears when it bends.
compatibility: Needs Blender 4.5 or newer. The commands also need Python 3.9 or newer, and are in the game-assets skill of the same plugin.
---

# Game Asset Mesh

Wrinkles, weave, scales and chipped stone are too much for a game to carry as triangles, and too much to leave out. So the game gets a light version fitted over the heavy one, wearing that detail in its textures. Done well, you can't tell the two apart from any side in a moving light, even when the heavy one has hundreds of times the triangles.

`game.py heavy.blend` does all of that for any finished file, and photographs the two side by side. Open the picture it names. [game.py](../game-assets/scripts/game.py) says what it dropped, joined or turned round, and `--tris` and `--only` steer it. What follows is for what it gets wrong, and for parts that need a hand, such as a face that talks.

## Fit a light one over it

Give the triangles to the outline and to wherever it bends, in rings around each joint, the eyes and the mouth. Flat and hidden places need few. Unwrap it, then bake the heavy one's relief and the shade that sits in its hollows into its textures, as normal and occlusion maps.

`look.py heavy.blend light.glb` puts the two side by side in the same light. Then go close, one part at a time. Compare outlines too, because an automatic remesh can drop an ear without saying so. Where the light one falls short, fix the mesh or the bake and look again.

If what you were given is light enough already, keep its mesh and its texture space, and unwrap only what needs it.

## Find where the detail went

Open the master, the game file and the lighter copies at the same size, from the same camera. Start with playback off. If a part jumps when you switch files, compare its starting pose and pivot. Then play the same moment in the same clip. A different pose can look like a bad reduction.

Check the outline first. A missing tip needs a change to the shape. Where the outlines agree, move a light across both surfaces. Try the lighter copy with its normal map off and on. If the dents get deeper in the wrong places, check the bake against that copy's triangles and UVs.

When two copies share the same texture layout, try the larger colour map on the lighter mesh and the smaller one on the denser mesh. If a patch smears on the lighter mesh with either map, check how the remaining triangles carry that patch of colour before spending more texture space. Check the result from another angle and at the distance where the game will switch copies.

## What a finished game mesh looks like

- **It works.** If it moves, it keeps its fullness in its deepest poses. Try them with a rough skeleton before you call it done. If it came with movements, hold the ones that matter, because an arm that looks better standing still can make a punch fall short.
- **It still comes apart.** Whatever turns, opens, breaks or gets swapped by itself stays a part of its own, on its own hinge. What's used many times stays one mesh, placed many times. The rest is joined where it moves together and is always seen together.
- **It's ready to use.** What's held, worn or ridden has a named point to attach by. What players bump into comes with a simple shape for that, in a file of its own unless their game wants it inside. Most engines make the lighter copies for far away themselves, as long as the mesh is clean.
- **It's ready to paint.** Whatever will be painted has texture space of its own, most of it where people will look, and what repeats shares. The heavy one's detail is already baked in.
- **It's ready for what will happen to it.** Work out what their game will do to it, and put in what that needs. Grass, leaves, flags and ropes carry how far each point may sway. What shatters comes with its pieces and their insides. A face that talks or blinks has those shapes in it. A wall that light falls on is thick and closed at its corners, so none leaks through, and if that light will be saved into textures, it has a second layout where nothing overlaps.
- **It's clean.** Every surface faces outward, none lies exactly on another, and nothing is kept that nobody can ever see, not even in a mirror or by its shadow.
- **It fits a game.** As light as its role needs, in triangles, pieces to draw and texture memory. If their game or its engine is here, time it there before and after, with as many as there will ever be, and keep the old one wherever the saving isn't real. True size in metres, facing forward, standing on the ground, parts named in plain words.
- **Nothing is lost.** The file you were given stays as it was, beside yours, and the heavy one stays in the source, since the next change starts there.

[look.py](../game-assets/scripts/look.py) opens a file fresh and shows it from every side, as wires or in a moving pose, and lists faults that pictures hide. Baked detail shows in its lit view, since the clay view covers it. Give back the file, pictures of the two side by side, and a plain account of what went wrong and what still doesn't match.
