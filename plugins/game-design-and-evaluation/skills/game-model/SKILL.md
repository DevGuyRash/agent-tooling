---
name: game-model
description: Make, change or finish a 3D model for a game, such as a character, creature, prop, weapon, vehicle, building, place or effect. Use for any request that should end in something 3D, however short.
compatibility: Requires the complete Game Design & Evaluation plugin, Blender 4.5 or newer and Python 3.9 or newer. An image generation tool makes the result much better.
---

# Game Model

Whoever asked is picturing the finished thing, as good as the best of its kind in a game they love. Work from their words, their pictures and their project, and make the decisions they didn't know were theirs.

They get a 3D model in a file any game can load, and everything they'll see has to be in that file. A wet road or a glow that lives only in your own preview is gone once their game opens it. When they say they want to fight it, ride it or walk around in it, that's what the model must be able to do, and the game itself stays theirs to build. If they want to try it and there's no game here, finish the model first, then make a small page that opens that same file.

If they want something changed on a model they already have, see the problem for yourself first, then fix it in the layer that causes it, with that layer's skill below. Whatever they didn't mention stays as it was.

## Decide what it is

If their game already has models, start there, because this one will stand beside them.

Then find the real thing behind it. A good invented object starts from one its artist knew in detail, how it was made, what holds it together and why it has that shape. Settle who meets yours, how close they get and how many there will be, its true size, what it has been through, and the one idea that sets it apart from others of its kind. Settle everything it has to do as well, from the first time the player sees it until it's gone, including what they forgot to ask for. A creature stands around, gets about, gets hurt and dies. Whatever looks as if it does something does it, so the cannon fires, the jaw bites and the eye on a stalk looks around. A place can be walked through and has something to see from wherever you stop.

## See it finished first

What you build will follow its picture, so make the picture great. If they gave you one, that's the design. Otherwise paint it alone and large, the way the player will meet it, as the best artist in games would. Paint how it should look and never how easy it would be to build. Keeping it light enough for a game is the build's job, and low poly is a style to choose only if they want it.

Then paint that same design in a second picture, from the front, side and back at one scale, in flat even light and in the pose it will be built in. Where the two disagree, decide now which is right.

Without an image tool, work the design out on the model itself, in rough shapes and colours seen through the player's camera, until you'd want to play the game it's from.

## Build it one layer at a time

Made in one go, a model comes out half finished everywhere. It gets good when one thing at a time is somebody's whole job. So direct it, and give each layer, in this order, to a new agent that starts without this conversation. One that inherits it also inherits its hurry and its blind spots.

1. **Shape**, with [Game Shape](../game-shape/SKILL.md), in plain clay.
2. **Mesh**, with [Game Mesh](../game-mesh/SKILL.md), the light version the game will draw.
3. **Surface**, with [Game Texture](../game-texture/SKILL.md), painted over pictures of the finished mesh. A texture made any sooner can't know where its edges and cracks are.
4. **Movement**, if anything on it moves, with [Game Animation](../game-animation/SKILL.md).

Split a big layer by part, such as the head, the body and the clothes, or the hall, the pool and the plants, once you've settled the sizes and joints they share. You keep the file that brings the parts together.

All a maker knows is what you hand over, so give it the person's own words, the design, the file so far, what you decided, what must still work and the skill to use. Ask for that one job, made as the best professional in the trade would make it. You get back the file, its source, pictures of each part beside the same part of the design, and a plain account of what went wrong and what still doesn't match.

Before you start the next layer, put what comes back beside the design yourself, whole and then close. Shape matters most, because no later layer puts back what the clay lacks.

If you can't start other agents, take the layers one at a time, and come back to each as if somebody else had made it.

## Hand it over

What they get drops into their game and looks right when something else opens it, at its true size, facing forward and standing on the ground, as light as its role needs. Usually that's one file, with the editable source beside it.

Open that file with [look.py](scripts/look.py), which draws it from every side, next to a person, small as on a game screen and through each of its movements, and lists faults that pictures hide. Then do with it what they'll do. Walk the route through it, open the lid, go from the walk into the attack.

Give the file, the design and the person's own words to another agent that starts clean, with [Game Model Review](../game-model-review/SKILL.md). Have the changes that hold up made, and look again at what changed.

Finish with the model and a few plain sentences about what it is, what you decided for them and what their game needs to know to use it.
