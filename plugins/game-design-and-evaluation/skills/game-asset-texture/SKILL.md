---
name: game-asset-texture
description: Give a 3D model surfaces that look like what they're made of, in textures a game can load. Texture, paint, weather or restyle a model, or fix one that looks flat, plastic, blurry, stretched or grey in the game, while keeping its shape and movement.
---

# Game Asset Texture

Give every part its own colour, place by hand what must be exact, such as a face, a badge or a pattern, and [game.py](../game-assets/scripts/game.py) paints the rest: `game.py fox.blend --paint design.png` finds each colour's fur, stone, leather or brushwork in the picture and grows it over the whole model, without a seam. Then turn the model round and see what it can't know.

They want to believe it's real, or beautifully painted, when they walk up to it. They'll say "make it look old" and mean a hundred small decisions about where and why.

## Decide what it's made of

Name each surface as something particular, with a maker and an age, such as limewash over old brick or a tin toy repainted twice. Then settle what has happened to it since, how close the player gets and where the eye should land first. If the design has its own way of drawing, match its marks in the material.

## Take the paint from pictures

Detail scattered by code looks like noise, because it doesn't know what fur or old plaster looks like. A picture does, so the paint comes from pictures.

1. **Have the design painted large,** and then as a sheet from the front, side and back at one scale, in plain even light without shine or shadow. If you were given a finished model, draw its sides with `look.py fox.glb --view left --as flat` and have an image tool paint over those, with every outline and feature staying exactly where it is.
2. **Colour the parts in the design's colours,** so fur, horn and leather are told apart. One colour per stuff is enough, and a soft change from dark to light survives.
3. **Place by hand whatever must stay whole,** such as an eye, a stripe, a badge, a word or a woven pattern. Cut it out of the sheet, or paint it up close and straight on, and lay it on a surface of its own. A mark that crosses from one view of the sheet to another doubles, because two views never agree to the pixel.
4. **Let `game.py --paint` grow the rest,** and open the `paint.png` it writes. It shows which spot of the picture became which colour's paint. If a spot is wrong, too small or has something else in it, point at a better one with `--paint "#c08040=x,y,width,height"`. If the picture has no clean spot, have one painted: that stuff alone, flat and filling the picture.
5. **Turn the model all the way round** beside the sheet, `--as flat` first and then in light. Form that's painted rather than built, such as a fold, a lock of hair or the planes of a face, follows the shape, so cut that from the sheet and lay it on its part. Take the piece from inside the part's outline, so no background comes along.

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
