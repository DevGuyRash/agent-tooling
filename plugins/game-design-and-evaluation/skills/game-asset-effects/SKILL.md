---
name: game-asset-effects
description: Make what happens in a game rather than what stands there, such as fire, smoke, explosions, spells, sparks, hits, rain, water and trails. Also for an effect that looks fake, weak or muddy, hides the action or slows the game down.
compatibility: Needs Blender 4.5 or newer. The commands also need Python 3.9 or newer, and are in the game-assets skill of the same plugin.
---

# Game Asset Effects

An effect is over in a second and seen a thousand times, so people feel it before they see it. They'll say it's weak, or that it looks fake. Paint it as a sheet of moments, play that on cards in the file beside real sparks and splinters, and watch it with [film.py](../game-assets/scripts/film.py).

## Decide what it tells them

Find the moment the player has to understand, such as the instant it hits or the edge of where it's safe, and keep what they see true to it. Decide what travels with its source and what stays behind. Smoke that moves along with the rocket looks glued on.

## Get it painted

Fire and smoke written in code look like noise wrapped around a lump, because code doesn't know how a flame curls. So have an image tool paint the burst as one sheet, the way the best artist in games would. Ask for sixteen moments in a grid of four by four, seen from the same place around the same centre, each growing out of the one before, on pure black, with nothing touching the edge of its square. Then cut it so every square is the same size to the pixel. What glows is added to the scene, where black adds nothing. Smoke that hides the scene gets a sheet of its own, white on black, so its brightness can say how solid it is.

Without an image tool, let Blender simulate it and render the same kind of sheet from that. A short burst of its fire and smoke at a modest size takes about a minute.

Code does well at what follows a rule, such as ripples, beams, shields and rain. Only code can answer the player, such as water that ripples where they step. Save everything else as pictures or shapes, because working it out again for every frame costs a graphics card several times as much.

## Build it from pieces

Nothing real happens all at once. A fireball is a flash, then flames, sparks that fly and fall, a ring running along the ground, smoke that stays when the fire has gone, and the light all of that throws. Give each its own start, its own speed and its own end. What has weight, such as sparks, splinters and drops, is made as real shapes. What has none, such as flame, smoke and glow, is a painted sheet on a card.

Something that hits is nearly full size at once and takes its time to go. Something the player should dodge shows itself before it hits.

## What a finished effect looks like

- **One frozen moment says what it is,** at the size it has in the game, over a dark floor and against a bright sky.
- **It belongs to something.** It starts in the hand or at the muzzle, goes where it's aimed, is as big as what it hits, lights what it passes, and leaves its mark or nothing at all.
- **It holds up from every side.** Walk around it while it plays. No card shows its edge, and nothing is cut off in a straight line where it meets the ground.
- **It gets out of the way.** A moment later you can see what you hit. If it keeps going, like rain, nothing jumps where it starts again.
- **It fits a game.** See-through layers that fill the screen cost the most, so a few big ones do the work of many. Ten can go off at once.
- **It runs where they need it.** Hand over a model file that plays it, with the sheets, and the times, sizes and speeds to rebuild it with their engine's own effects. Build it in their game's project only if they asked for it there. Say what a file can't hold, such as that flames throw no shadow and turn to face the player.

Play it at full speed, with its source and the camera moving, before you judge it. Then stop it at its hardest moments. Give back the files, a strip of those moments, and a plain account of what went wrong and what still doesn't look right.

If nobody will look at it after you, give all that and the person's own words to an agent that starts without this conversation, with [Game Asset Review](../game-asset-review/SKILL.md), and ask about the effect. Make the changes that hold up.
