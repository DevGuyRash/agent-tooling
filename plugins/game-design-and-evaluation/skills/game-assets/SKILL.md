---
name: game-assets
description: Start here to build a 3D model or a whole place in Blender, even from one vague sentence about where a game starts. For a picture or GIF, build the scene and film it, even when they say to draw 2D pixel art with code. Also to model, design, recreate, change or finish a character, creature, weapon, prop, vehicle, plant, building, scene, effect or other game asset from words or pictures. Needs only Blender.
compatibility: Needs Blender 4.5 or newer. The commands also need Python 3.9 or newer, and are in the game-assets skill of the same plugin.
---

# Game Assets

Whoever asked is picturing the finished thing, as good as the best of its kind in a game they love. Work from their words, their pictures and their project, and make the decisions they didn't know were theirs. They'd rather wait half an hour for that than have something plain in five minutes.

What you make is a 3D model in Blender, however they put it. For a picture, a GIF or the place where their game starts, you're making the whole scene. First decide where the player stands. Build everything they'll see together, all the way round. If they say to draw it in 2D, that's how the view through the camera should look. If they say to use code, write the Blender script.

Film the first rough draft from that scene, with the light, the movement and even the farthest scenery in place. Watch it at the size and in the style they want. Where you'd put a finishing touch on the picture, find what makes it. Paint the mark on the surface, move the part or let the light catch it. Film it again.

What you build goes in a file their game can load. When they say they want to fight it, ride in it or walk around in it, that's what the model must be able to do, with everything they'll see in that file. The game itself stays theirs to build. Make something to try it in only if they ask for one, and have it open that same file.

If they want something changed on a model they already have, see the problem for yourself first, then fix it in the layer that causes it, with that layer's skill below. Whatever they didn't mention stays as it was, and you check that it did. Keep the file they gave you, beside yours or under another name, because it may be the only one they have. When a change of tools could lose part of the model, [test the transfer](references/changing-tools.md) on a copy before editing.

These commands in [scripts](scripts) do what eyes and hands can't. All but the first two open any 3D file you made or were given, and `--help` says the rest.

    python3 scripts/look.py design.png                                    what to have drawn from the design before you build it
    python3 scripts/sight.py points.txt -o measured.json                  where a picture was taken from, and real positions read off it
    python3 scripts/look.py Fox.blend                                     the design beside it, then every side and movement. Fails while a whole layer is missing
    python3 scripts/look.py Fox.blend --view camera --beside design.png   your model laid over the picture
    python3 scripts/move.py Fox.blend moves.json                          pivots, poses and contacts baked into Fox-motion.blend
    python3 scripts/game.py Fox-motion.blend --name Fox --paint painted.png   your image tool's paint on the model, in a light game copy
    python3 scripts/film.py game/Fox.glb --clip Walk -o fox.gif --pixels 320x180   film a clip in pixel art
    python3 scripts/show.py game/Fox.glb --words "their words" --match design.png --photo   the page to show them, with their picture beside your model, and the finished picture by itself. Your viewer shrinks a page made for a person until you can't read it, so to check it run this again with --eyes agent -o Fox-to-read.png at the end
    python3 scripts/show.py Before=theirs.glb After=game/Fox.glb          any number of models side by side, from the same places and on the same scales
    python3 scripts/show.py Before=theirs.glb After=game/Fox.glb --near head Paw.L@left@x2 --pictures closeups --eyes agent   places close up, each picture a file of its own that you can read. After @ stands from where, and how much closer. --explain tells the names
    python3 scripts/show.py Fox.blend --inspect                           all round it and up close, on numbered sheets that stay beside the file, so everybody you hand part of this to sees the same
    python3 scripts/show.py --new place                                   how to write a background of your own for these pages, and likewise a look, a part or a number. With the name of a file it writes a beginning that works
    python3 scripts/show.py Fox.blend --stage uv texturing                the stages you are working on, each with its pictures and numbers, in sizes you can read. --list stages names all of them
    python3 scripts/run.py build.py                                       a Blender script of your own, run the way these run theirs, with its error last
    python3 scripts/facts Fox.blend --log sculpting by="who you are"      a note beside the model that you begin this stage now, so that the page can show how long each one took

Whoever you hand part of this to starts without this page. Name this skill in what you send them, with the lines above that their part needs. Otherwise they do by hand what a command does, and nothing tells you until the result is poor.

## Decide what it is

Their words may be half an idea, typed in a hurry. Every odd detail is there because it matters to them, and the strangest one is usually the point, so build around it and lose none.

If their game already has models, start there, because this one will stand beside them. If they sent no picture, ask whether they have one, or a game it should look like, since nothing helps more. Ask about anything else only where the answer would change what you build. Don't wait for it. Go ahead with the likeliest answer, and change course if theirs is different.

Then find the real thing behind it. A good invented object starts from one its artist knew in detail, how it was made, what holds it together and why it has that shape. Settle who meets yours, how close they get and how many there will be, its true size, what it has been through, and the one idea that sets it apart from others of its kind. Settle everything it has to do as well, and what will be done to it, from the first time the player sees it until it's gone, including what they forgot to ask for. A creature stands around, gets about, gets hurt and dies. Whatever looks as if it does something does it, so the cannon fires, the jaw bites and the eye on a stalk looks around. A place can be walked through and has something to see from wherever you stop.

## See it finished first

What you build will follow its picture, so make the picture great. If they gave you one, that's the design, and everything in it is what they asked for, the place, the weather and the light as much as whoever stands in the middle. A painting stood up behind a model is not the place. If it shows several sides, faces or poses, match every one of them from its own side. A drawing can cheat where a solid thing can't, so when two of them disagree, make a version of that part for each. What it doesn't show, such as the back or whatever lies behind the camera, is yours to design.

If they didn't, paint a design to build from, large and from a little to one side, the way the player will meet it, as the best artist in games would. Paint how it should look and never how easy it would be to build. Keeping it light enough for a game is the build's job, and low poly is a style to choose only if they want it.

The way it's drawn belongs to the design too. Flat colours inside ink lines, brush strokes, stitches, pixels, or movement that skips from pose to pose have to be in the file itself, because that's all their game will show.

One picture can't tell you how deep a face is or what the back looks like, whether it's theirs or yours. So before you build, have its other sides drawn from it. `look.py design.png` prints the words for your image tool. It draws the front, the left side and the back at one scale, and below them the head, or whatever people look at first, as a grey sculpture. Save that sheet beside the design, measure from it and build the forms you see in it. Image tools quietly drop and add things as they redraw, so count the legs, the eyes and the windows. Where two pictures disagree, one they gave you is right, and between two of your own you choose now.

Without an image tool, work the design out on the model itself, in rough shapes and colours seen through the player's camera, until you'd want to play the game it's from.

## Build it in layers

You judge pictures well and measure them badly, so point at things and let the tools work out the numbers. Rough in the whole scene first, then finish the layers in order, because none of them puts back what an earlier one lacks. Open each layer's skill when you reach it, and note with `facts --log` that you begin it.

1. **Measure.** If you're working from a picture, mark what you recognise in the design and its other sides, and `sight.py` finds where each was seen from and where in space those points really are.
2. **Shape**, with [Game Asset Shape](../game-asset-shape/SKILL.md). Build onto those points. While it's still rough, do with it what they'll do. Sit on it, swing it, walk behind it. A design that can't work shows it now, when it costs nothing to change. Then build the features too, eyeballs in their sockets with lids over them, lips, ears, fingers, folds, seams and buckles. Go on when the grey model is already the design.
3. **Surface**, with [Game Asset Texture](../game-asset-texture/SKILL.md). First the relief too fine to build, such as pores, weave and grain, then the colour. Paint never stands in for a form. A photograph of a face on a smooth head is a mask, and it falls apart as soon as the light or the camera moves. Give every part its own colour, and place by hand what's really flat and must be exact, such as a badge, a word or a printed pattern. Then `look.py` photographs it in even light. Have your image tool paint over that photograph, save it as `painted.png`, and `game.py --paint painted.png` puts the paint back on the model where it was. Plain colours are only the undercoat, however tidy they look.
4. **Movement**, if anything moves, with [Game Asset Animation](../game-asset-animation/SKILL.md). Give `move.py` the pivots, the telling poses and what stays in contact. Run `game.py` on its moving copy.
5. **Light**, if it's a place or something on it glows, with [Game Asset Lighting](../game-asset-lighting/SKILL.md).
6. **Effects**, for what happens rather than what stands there, such as fire, smoke, magic and running water, with [Game Asset Effects](../game-asset-effects/SKILL.md).

After every layer, run `look.py` on it and open its picture at full size. The top rows set what it should look like beside the model from the same side, painted and in bare grey, whole and with the head up close. Whatever you see in the drawing and not in the grey is still to be built, however good the paint looks. Go over it one part at a time, the head, then the hands, then what it wears. Put right the biggest difference before you go on, and then look at the sides the design doesn't show.

If they asked for several things, take one through every layer first. It's the bar. If you can start other agents, give each of the others to one that starts without this conversation, with the finished one, the design and the person's own words.

A place, even one that's only there behind somebody, is mostly a few pieces used many times, such as a wall, a rock, a lamp and a tree. In a game the camera turns, so build it all the way round and walk through it while it's rough, before you finish anything. Then take those pieces through every layer, each one as good as if it were all they'd asked for, and build the place out of copies. What's left between them, such as the ground, the cliffs and the sky, goes through every layer too.

When they want many, such as a forest, a crowd or a box of loot, do that with one of each kind. Then let code make the rest from it, changing the outline as well as the colours, with one set of texture files for them all, and look at them all together at the size they'll be seen. Keep the script and the numbers behind each one, so they can have another hundred.

## Hand it over

What you built can be as heavy as it likes. `game.py` makes the file their game loads from it, in one to five minutes. It joins everything onto one sheet of texture, drops what nobody can see, keeps what moves moving, and adds lighter copies for far away and a simple shape to bump into. Give a creature and the place it stands in a file each, with `--only`. If it loses something, [Game Asset Mesh](../game-asset-mesh/SKILL.md) is how to do that part by hand.

Open that file with `look.py`, not the one you built, and go on until it no longer says NOT FINISHED. Then do with it what they'll do. Walk the route through it, open the lid, go from the walk into the attack. It stands at its true size, facing forward, on the ground.

Give the file, the design and the person's own words to another agent that starts clean, with [Game Asset Review](../game-asset-review/SKILL.md). Have the changes that hold up made, and look again at what changed.

For a scene, reopen the `.blend` you're handing over. Move the camera well to one side and play it. What comes into view behind things? What passes in front of what? Move a lamp. Do the shadows and reflections follow? Restore the view and light and film every frame from that file. If anything needs drawing over the film, it's still missing from the scene.

Give them the game file, the editable `.blend` it came from, and the page and the finished picture `show.py` makes of it. For a scene, add the picture or film you took. If they had a model already, put theirs beside yours on that page. If they sent a picture, give it with `--match`, so they see at once whether it's the thing in their picture. The page turns the model the way it was drawn. Where it picks the wrong side, name the right one with `--match-view`. Say in a few plain sentences what it is, what you decided for them and what their game needs to know to use it.
