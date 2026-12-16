---
name: game-texture
description: Give a 3D model surfaces that look like what they're made of, in textures a game can load. Texture, paint, weather or restyle a model, or fix one that looks flat, plastic, blurry, stretched or grey in the game, while keeping its shape and movement.
compatibility: Requires the complete Game Design & Evaluation plugin, Blender 4.5 or newer and Python 3.9 or newer. An image generation tool makes the result much better.
---

# Game Texture

They want to believe it's real, or beautifully painted, when they walk up to it. They'll say "make it look old" and mean a hundred small decisions about where and why.

## Decide what it's made of

Name each surface as something particular, with a maker and an age, such as limewash over old brick or a tin toy repainted twice. Then settle what has happened to it since, how close the player gets and where the eye should land first.

## Paint on the model

Detail scattered by code looks like noise, because it doesn't know where a rib or a knuckle is. A picture of the design smears when you project it, because its folds and fingers are never quite where yours are. So have an image tool paint over pictures of this very model, and put them back on with [paint.py](../game-model/scripts/paint.py).

1. Draw the side people look at most. `look.py fox.glb --view front --as flat -o front.png` keeps the camera inside the picture.
2. Show the image tool that picture and the design. Ask for a finished piece by an artist in plain colours, without shine or shadow, on the same background, with every outline and feature staying exactly where it is.
3. Put the painting on with `paint.py fox.glb --view front.png front-art.png -o painted.glb`. It straightens small slips, paints only what that view could see and says how much of each side is covered.
4. Draw the next side from the painted file, so the image tool carries on from the paint it finds. Put all the paintings on again together, from the unpainted file, and go on until nothing bare shows from any side. Give a face, or anything else the player gets close to, a closer picture of its own.
5. Put the model beside each painting with `look.py painted.glb --view front.png --beside front-art.png`, then turn it to the sides in between. Where a mark has slipped, doubled or gone, paint that place again from closer up.

Painted cracks and scales lie flat when a lamp passes, so give them relief and shine that follow the painting. Use code for what follows the shape or repeats, such as grime in the hollows, worn edges, weave and pores.

Without an image tool, paint what matters by hand at its exact place, starting with what people look at first.

## What finished surfaces look like

- **You could tell them apart with the colour off.** Metal, leather, skin, stone and cloth each catch the light in their own way.
- **Everything on them has a cause.** Hands wear the edges they touch, hollows keep the dirt, water leaves a path down, sun fades the top. Nothing is scattered evenly, and quiet areas stay quiet so the important one stands out.
- **They reward a close look.** Wherever the player walks up to them, there's something painted for that very spot, such as a stitch, a scratch or a stain. It's as sharp as that look needs, with no stretching, visible seams, mirrored marks or obvious repeats.
- **The light isn't painted in.** Shine and shadow come from the game, so they move when the lamp does.
- **They travel.** Colour, roughness, metal and relief are carried inside the file, in few textures that parts share. Effects that live only in Blender's material nodes stay behind when the file leaves Blender.
- **The rest survived.** Shape, size, parts, skeleton and clips are as they were.

## Look, and let someone else look

[look.py](../game-model/scripts/look.py) opens an exported file fresh. `--near` takes the player's closest look and `--as checker` shows stretching. Judge the surface there, because the view inside Blender can flatter it. Give back the file, every painting beside the model from the same view, and a plain account of what went wrong and what still doesn't match.

If nobody will look at it after you, give the file, the paintings beside it and the person's own words to an agent that starts without this conversation, with [Game Model Review](../game-model-review/SKILL.md), and ask about the surface. Make the changes that hold up.
