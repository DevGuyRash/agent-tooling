---
name: game-asset-shape
description: Sculpt the form of a 3D model in plain clay, the first step of making one, or fix lumpy hands, a wrong face, stiff cloth, odd proportions and edges too sharp to be real.
compatibility: Needs Blender 4.5 or newer. The commands also need Python 3.9 or newer, and are in the game-assets skill of the same plugin.
---

# Game Asset Shape

Measure the picture with [sight.py](../game-assets/scripts/sight.py), build onto those points, and lay the clay over the picture with `look.py fox.blend --view camera --beside design.png` until the outlines agree. They'll say it looks off, lumpy or cheap. They mean the hands, the face, the way the cloth hangs or an edge too sharp to be real. This is that work, done in plain grey clay before any colour can hide it.

You're making the master, so it can run to millions of triangles. The game gets a light copy that wears its detail, made by [game.py](../game-assets/scripts/game.py) at the end.

## Match the design

Nobody can read exact sizes off a picture by eye, and you don't have to. Mark the same places in every picture of it, and [sight.py](../game-assets/scripts/sight.py) works out the cameras and where those places are in space. Run it with `--help` first. One drawing is enough when it shows both of a pair, such as two horns or two wheels.

Hard things, such as machines, furniture and buildings, are built straight from those measurements. In your Blender script, trace each pipe, rim, panel and outline in the picture and let its camera give you the points. A bolt in the wrong place is a mark you haven't made yet.

Soft things, such as bodies, cloth, hair and rock, are roughed in at the measured size with every part they have, and run into each other where the real ones do. Lay them over the design with `look.py fox.blend --view camera --beside design.png`, move what's furthest off, and look again until the outlines agree.

Run `look.py fox.blend` and open its picture. With a sheet of its sides beside the model, which `look.py design.png` has the words for, it lays the drawn front, side and back over the clay at one scale and says where the outlines are furthest apart. Settle those first, because a good eye in the wrong place is still wrong. The side view gives the depth that the front can't show, such as how far the brow, the nose and the chin stand out, and how far back the ear sits. Then the top row, which is the head, large and bare, beside how it was drawn.

Then take each part in turn. Look at it beside the same part of the design, from the same side and at the same size, close enough that a single stone or a hand fills both pictures. Find the biggest difference even if the outlines match. Trace where the forms turn, overlap or leave a gap, and build that in real depth. Finish it down to what's only seen up close, such as wrinkles, veins, folds, stitches, grain and chipped edges. Make them really there in the surface, because light can't catch what's only painted on. An eye is a ball in a hollow with two lids that have thickness, a mouth is two lips that roll inward, and an ear is a rim around a bowl. `--near PART` shows any part bare, from the front, the side and between. Then turn the clay to check the depth. Where a shape repeats, finish one this way before you make the others and carry over only what they have in common.

## What a finished shape looks like

- **It reads.** The outline says what it is from across a room. Up close, without any colour, you can still tell stone from wood from metal. No side the player can see is blank, hollow or forgotten.
- **It could exist.** Cloth has thickness and hangs from something. Parts meet where they should. A lid fits its box, and a knee has room to bend.
- **It's ready for the next pair of hands.** True size in metres, facing forward, standing on the ground, in the pose it will be rigged in, with surfaces facing outward and parts named in plain words.

[look.py](../game-assets/scripts/look.py) opens a file fresh and shows it from every side, as clay, or beside a picture, and lists faults that pictures hide. If somebody else takes it from here, give them the model, the measurements, a pair of pictures for every part, and a plain account of what still doesn't match.
