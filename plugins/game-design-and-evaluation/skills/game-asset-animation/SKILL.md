---
name: game-asset-animation
description: Make a 3D model move for a game, from a lid that opens to a creature that walks, fights and waves. Rig it, add or improve movements, keep feet and moving parts in contact, or fix sliding feet, tearing joints and stiff motion, while keeping the rest of the model as it is.
compatibility: Needs Blender 4.5 or newer. The commands also need Python 3.9 or newer, and are in the game-assets skill of the same plugin.
---

# Game Asset Animation

Write the poses and contacts into `moves.json` and run `move.py fox.blend moves.json`, which bakes them into `fox-motion.blend` as named clips. Run [move.py](../game-assets/scripts/move.py) on the model alone first, and it lists the joints and the likely feet. Its `--help` shows how to write the file, and `--walk 1.2` makes a walk at 1.2 metres a second. Then `game.py fox-motion.blend --name Fox` makes the game file, and `look.py game/Fox.glb --clip Walk --foot` shows whether it holds.

For a whole scene or a GIF, start with [Game Assets](../game-assets/SKILL.md). You'll film the movement from the scene you build there.

Give the model every movement its life needs, each as a clip of its own with a plain name, in the file itself. A creature at least stands, gets about and gets hurt, and a tool does its job.

## Give it joints that meet

Separate pieces share a pivot where they join. Skin that bends gets a chain through its joints. A planted foot moves by itself while the body goes on, and two turning links above it let the knee bend while the sole holds. An arm follows a handle when the same point is pinned on both. What `moves.json` can't say, key directly in Blender.

## Pose each movement before you time it

The first draft of each movement is a set of untimed poses on the model itself. Choose the moments that tell the story, such as gathering, striking and settling. Pose the whole body for each one. In a lunge you should see the difference between coiling up and reaching out even if you cover the head.

Render those poses side by side from the game's camera, or the view that shows the movement best. Can you read the action at a glance from the outlines alone? Where the poses look too much alike, push them further and look again.

Only then use those same poses as the keys for the clip. Work out how long to hold each one and how to move between them, or jump straight across if that's the style. What leads, what follows and what keeps moving after the rest stops should tell you what it weighs. Give the player time to see an attack coming. Use `turn` and `move` for the accents, `scale` for a blink or a squash, and a delayed `wave` for what follows through.

If the movement already exists, keep its name, its length, its travel speed and the moment a hit lands, unless you were asked to change them.

## Check it the way it will be played

[look.py](../game-assets/scripts/look.py) opens the export fresh. Compare each `--clip` strip with the poses you chose. Use `--time` and `--near` to inspect the deepest bend and hardest contact. Skin keeps its fullness, rigid parts stay rigid and contacts hold.

A foot can slide without the strip giving it away. `--clip Walk --foot` measures how far each foot, hand or claw slides while it stands, and the speed the walk was made for. If the game sets the speed, add it with `--travel`. When one is missing from the list, look whether it reaches the ground at all. Walks and runs stay in place unless the game needs them to travel.

A player never sees a clip alone. Leave a walk in full stride and the planted foot drags. Leave it as the legs pass each other and it hardly moves. Try the blends the game will make, and tell them the clean moments.

Save to a new file, and leave the one you were given as it was. Give each movement its own named clip that loops cleanly or ends where another can take over. Pass on what the game needs to play them, such as which ones loop, the walking speed, and when and where a hit lands.

If nobody will look at it after you, give the export, those numbers and the person's own words to an agent that starts without this conversation, with [Game Asset Review](../game-asset-review/SKILL.md), and ask about the movement. Fix what holds up.
