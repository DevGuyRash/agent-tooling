---
name: game-asset-lighting
description: Light a 3D place or model for a game, by day or night, inside or out. Use when something looks flat, dull, too dark or washed out, when it should feel cosy, spooky, magical or like early morning, and for lamps, windows, neon and anything else that glows.
compatibility: Needs Blender 4.5 or newer. The commands also need Python 3.9 or newer, and are in the game-assets skill of the same plugin.
---

# Game Asset Lighting

Light it with lamps in the file itself, and judge it with `look.py shop.glb --as night`, which shows those lamps and what glows the way a game would. They'll say it looks boring, or that it should feel cosy. Often the model is fine, and nothing is telling their eye where to go or how to feel. Light does that before anyone notices it's there.

## See it lit first

Draw the place as it is now, from where the player will meet it, such as `look.py shop.glb --from 0,-4 --near Counter`. Have an image tool repaint that picture in the light they're hoping for, with every object staying where it is. That's the design, and `--beside` lays what you build over it. Without an image tool, decide what should be brightest, what should stay dark, and which colours are warm and which are cold.

## Add one light at a time

If they only want something fixed, switch the lamps off one by one until you find what causes it, and leave the rest alone.

For a new look, switch them all off. Begin with the light that says where and when you are, such as the sun, the moon or the fire in the hearth, and work on it alone until the picture already holds. Next comes what softens the shadows, weak, and coloured by the sky or by the floor it bounces off. Then each lamp, window and candle by itself, comparing with the design as you go. At the end switch them off again one by one, and leave off any you don't miss.

## What finished light looks like

- **It leads.** Make the picture small and squint. What matters most is what stands out. Even from the darkest spot on the way, you can see where to go and whatever is dangerous.
- **It comes from somewhere.** Every pool of light has a window, a flame or a sky behind it, in that thing's colour.
- **It leaves things dark.** A light only shows against what it doesn't reach, and a warm one only feels warm beside something cold.
- **The air is in it.** Over a distance, things fade towards the colour of the sky. Where there's steam, dust or mist, a strong beam shows in it.
- **It survives export.** A glowing surface may need a lamp of its own to light the room. Try `look.py shop.glb --as night` under the file's own lights, and `look.py shop.glb --view camera` by day if it has a camera. If the room comes out white or far too dark, check the lamp's reach and the glTF light conversion mode. Mixing modes can change a lamp's strength hundreds of times over. GDE uses `export_import_convert_lighting_mode='COMPAT'` on both import and export. Check the target game when available.
- **It's cheap enough.** Many games light any one part with only eight lamps and drop the rest without a word, and a lamp that casts no shadow shines through walls. So one lamp stands in for a whole cluster of candles, every lamp has a reach (`use_custom_distance`), and a long hall is cut into lengths. Only the few that matter most cast moving shadows. Light on what never moves can be saved into the textures, and is wrong as soon as a door opens or a torch goes out.
- **The rest survived.** Shape, paint, parts and movements are as they were, and so is the file you were given.

The sky, the mist and the brightness of the whole picture belong to the game, and a model's file can't carry them. Give the numbers for each, with a picture of how it should look. Set them in their game's project only if they asked for it there.

[look.py](../game-assets/scripts/look.py) opens an exported file fresh, and with `--from` it stands inside and looks around. Give back the file, the design beside the same view of it, those numbers, and a plain account of what went wrong and what still doesn't match.

If nobody will look at it after you, give all that and the person's own words to an agent that starts without this conversation, with [Game Asset Review](../game-asset-review/SKILL.md), and ask about the light. Make the changes that hold up.
