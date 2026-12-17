---
name: game-asset-texture
description: Give a 3D model surfaces that look like what they're made of, in textures a game can load. Texture, paint, weather or restyle a model, or fix one that looks flat, plastic, blurry, stretched or grey in the game, while keeping its shape and movement.
compatibility: Needs Blender 4.5 or newer. The commands also need Python 3.9 or newer, and are in the game-assets skill of the same plugin.
---

# Game Asset Texture

Photograph the model with `look.py fox.blend --to-paint -o plain.png`, have your image tool paint over that photograph as `painted.png` beside it, and `game.py fox.blend --paint painted.png` puts the paint back on the model, each stroke where it was. Give every part its own colour before you do, and place by hand what's really flat and must be exact, such as a badge, a word or a printed pattern.

Paint goes on a finished shape. The top rows of what `look.py fox.blend` draws show it in bare grey too. Eyelids, lips, nostrils, folds and seams have to be there already. If they aren't, build them first with [Game Asset Shape](../game-asset-shape/SKILL.md), because a face that's only painted on is a mask, and it falls apart as soon as the light or the camera moves. A face the design draws flat, as some cartoons do, may stay flat.

They want to believe it's real, or beautifully painted, when they walk up to it. They'll say "make it look old" and mean a hundred small decisions about where and why.

## Decide what it's made of

Name each surface as something particular, with a maker and an age, such as limewash over old brick or a tin toy repainted twice. Then settle what has happened to it since, how close the player gets and where the eye should land first. If the design has its own way of drawing, match its marks in the material.

## Take the paint from pictures

Detail scattered by code looks like noise, because it doesn't know what fur or old plaster looks like. A picture does, so the paint comes from pictures.

1. **Colour the parts in the design's colours,** so fur, horn and leather are told apart. One colour per stuff is enough, and a soft change from dark to light survives.
2. **Place by hand whatever is flat and must stay whole,** such as a stripe, a badge, a word, the ring of an iris or a woven pattern. Cut it out of the design, or paint it up close and straight on, and lay it on a surface of its own. Skin from a photograph goes on last, where each feature lies on the same feature of the model.
3. **Photograph it** with `look.py fox.blend --to-paint -o plain.png`, all four sides on one sheet. For a place, add `--view camera` and stand where the player will.
4. **Have your image tool paint over plain.png,** with the design beside it, and save that as `painted.png` in the same folder. Tell it what the picture is for: "This is a 3D model that's still in plain colours. Paint over it, so that it looks like the one in the design. The paint goes back onto the model, so every object, edge and face stays exactly where it is and the same size. Nothing is added, moved or taken away, and the light stays as even as it is now. What you add is what each thing is made of." If something moved, have it painted once more.
5. **Put it back on** with `game.py fox.blend --paint painted.png`, and open the `before-after.png` it writes. Where no photograph reached, the paint grows out of the same colour beside it.
6. **Turn the model all the way round,** `--as flat` first and then in light.

A picture that wasn't painted over a photograph works too, such as the design itself. Then `game.py --paint design.png` finds a clean spot of each colour's fur, stone or leather in it and grows that over the model. `paint.png` shows which spots it took, and `--paint "#c08040=x,y,width,height"` points it at a better one.

A floor, a hillside or a wall too big for one sheet gets a flat piece that repeats without a seam. Then break up the repeat where feet, water or time would have.

Use code for what follows a rule or the shape, such as a weave, roof tiles, grime in the hollows and worn edges. What's used many times is painted once, before it's copied.

For pixel art, build and colour in few flat steps of light, make nothing thinner than one dot of the finished picture, and look at it through `film.py --pixels` as you go.

Without an image tool, paint what matters by hand at its exact place, starting with what people look at first.

## What finished surfaces look like

- **You could tell them apart with the colour off.** Metal, leather, skin, stone and cloth each catch the light in their own way.
- **Everything on them has a cause.** Hands wear the edges they touch, hollows keep the dirt, water leaves a path down, sun fades the top. Nothing is scattered evenly, and quiet areas stay quiet so the important one stands out.
- **They're painted all over,** the back with as much care as the face.
- **They reward a close look.** Wherever the player walks up to them, there's something painted for that very spot, such as a stitch, a scratch or a stain. It's as sharp as that look needs, with no stretching, visible seams, mirrored marks or obvious repeats.
- **The light isn't painted in.** Even if the artist used just two colours for light and shade, move the lamp and the edge between them moves too. Only what gives off light shines on its own.
- **They travel.** Colour, roughness, metal and relief are carried inside the file, in few textures that parts share. Effects that live only in Blender's material nodes stay behind when the file leaves Blender.
- **The rest survived.** Shape, size, parts, skeleton and clips are as they were, and so is the file you were given.

## Look, and let someone else look

[look.py](../game-assets/scripts/look.py) opens an exported file fresh. `--near` takes the player's closest look and `--as checker` shows stretching. Judge the surface there, because the view inside Blender can flatter it. Give back the file, the paintings beside the model from the same views, and a plain account of what went wrong and what still doesn't match.

If nobody will look at it after you, give the file, the paintings beside it and the person's own words to an agent that starts without this conversation, with [Game Asset Review](../game-asset-review/SKILL.md), and ask about the surface. Make the changes that hold up.
