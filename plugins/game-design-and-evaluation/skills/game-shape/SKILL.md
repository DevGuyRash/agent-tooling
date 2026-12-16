---
name: game-shape
description: Give a 3D model its shape, the way a sculptor would, to match a picture or an idea. Build its form in plain clay, or fix lumpy hands, a wrong face, stiff cloth, odd proportions or edges too sharp to be real.
compatibility: Requires the complete Game Design & Evaluation plugin, Blender 4.5 or newer and Python 3.9 or newer.
---

# Game Shape

They'll say it looks off, lumpy or cheap. They mean the hands, the face, the way the cloth hangs or an edge too sharp to be real. This is that work, done in plain grey clay before any colour can hide it.

You're making the master, so it can run to millions of triangles. The game gets a light copy that wears its detail, made with [Game Mesh](../game-mesh/SKILL.md).

## Match the design

Rough in the whole thing at true size and stop as soon as the proportions match. If somebody already made a start, keep only what it gets right.

Take each part in turn. While it's still rough, look at it beside the same part of the design, from the same side and at the same size, close enough that a single stone or a hand fills both pictures. Find the biggest difference even if the outlines match. Trace where the forms turn, overlap or leave a gap, and build that in real depth.

Finish that part down to what's only seen up close, such as wrinkles, veins, folds, stitches, grain and chipped edges. Make them really there in the surface, because light can't catch what's only painted on. Compare again from the same spot, then turn the clay to check the depth. Where a shape repeats, finish one this way before you make the others and carry over only what they have in common.

## What a finished shape looks like

- **It reads.** The outline says what it is from across a room. Up close, without any colour, you can still tell stone from wood from metal. No side the player can see is blank, hollow or forgotten.
- **It could exist.** Cloth has thickness and hangs from something. Parts meet where they should. A lid fits its box, and a knee has room to bend.
- **It's ready for the next pair of hands.** True size in metres, facing forward, standing on the ground, in the pose it will be rigged in, with surfaces facing outward and parts named in plain words.

[look.py](../game-model/scripts/look.py) opens a file fresh and shows it from every side, as clay, or beside a picture, and lists faults that pictures hide. Give back the model, a pair for every part, and a plain account of what went wrong and what still doesn't match.
