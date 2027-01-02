---
name: game-assets
description: Commands that show, inspect, measure, compare, move, film and lighten 3D files with Blender, and the research on what helps agents make things in 3D and what doesn't. Use to see and check a model while you make or change it, to show or compare 3D files, to animate one or turn it into a light file for a game, or to look up what has been tried. Not for flat art, game rules or code with nothing to model in it.
compatibility: The commands need Blender 4.5 or newer and Python 3.9 or newer. Only to build a program as it was at a commit they need Git too.
---

# Game Assets

Commands for anything in 3D, and the research behind them. How you make a thing is yours to decide. Take a command when it shows you something you'd otherwise miss or saves you writing it yourself.

## The commands

They're in [scripts](scripts) and open `.blend`, `.glb`, `.gltf`, `.fbx`, `.obj`, `.ply`, `.stl` and all kinds of `.usd`, whoever made the file. Wherever a command takes a model, a named `.py` script can build it in an empty Blender scene instead, and `chair.py@HEAD~1` builds it as it was at that commit. Only run scripts and imports you trust, even with `--check`. `--help` says all that each can do, and `run.py` says it when you give it nothing.

    python3 scripts/run.py build.py                                    a script of your own inside Blender, without its chatter
    python3 scripts/look.py thing.blend                                the whole from every side, and faults that a picture hides
    python3 scripts/look.py thing.blend --part jaw -o jaw              one part alone, in its place and at its seams
    python3 scripts/look.py thing.blend --view camera --beside a.png   the model laid over a picture
    python3 scripts/beside.py measured.json old.glb new.glb --near hub one place in every picture from sight.py, and where each version parts from it
    python3 scripts/beside.py photo.png --box photo,420,80,160,120     a picture by itself, up close, with its own dots on the frame to read places off
    python3 scripts/beside.py measured.json new.glb --as direction     whether hair, grain or folds run the way they do in the picture
    python3 scripts/show.py Before=old.glb After=new.glb --near hand   two versions from the same places, whole and close up
    python3 scripts/beside.py measured.json new.glb --trace a.json     a shape traced in a picture against that part of the model: how many mm off, and which way
    python3 scripts/cuts.py old.glb new.glb                            what changed, cut through and measured, from three sides and place by place
    python3 scripts/cuts.py old.glb new.glb --bare                     only the cuts, to look at while you work. --stats prints the numbers alone
    python3 scripts/cuts.py a.glb b.glb c.glb --first --within 0 8 4 5 --stats gap   each against the first within 5 mm of (0, 8, 4)
    python3 scripts/cuts.py a.glb b.glb --only 0 8 4 5 --above .1 --stats   fail if anything outside that sphere changed by over 0.1 mm
    python3 scripts/cuts.py case.blend --between lid rim              where two parts touch, gape or run into each other, as a map and cut open
    python3 scripts/lines.py build.py                                  which line of the program made which part, or with --at what made one spot
    python3 scripts/show.py thing.glb -o thing.png                     the page to show people
    python3 scripts/facts thing.blend                                  what can be measured of it
    python3 scripts/sight.py points.txt -o measured.json               where a picture was taken from, and real positions read off it
    python3 scripts/move.py thing.blend moves.json                     pivots, poses and contacts turned into movement
    python3 scripts/show.py thing.glb --inspect                        looked over in one go: every side, what's worth a look up close, and its movements
    python3 scripts/film.py thing.glb --clip Walk -o walk.gif          a film of it
    python3 scripts/game.py thing.blend --name Thing                   a light copy for a game, checked against the original
    python3 scripts/worlds --find "wet metal at night"                 places to stand it in, as a picture or a scene to go on with

What they call missing or not finished goes by a finished game model, and what they tell you to do about it is a suggestion. What the person asked for decides. `look.py` ends with 1 when it calls something not finished, also where the look itself worked and its picture is there.

[Tools](references/tools.md) has more ways to call them, and what the manuals of Blender, image tools and file formats don't tell you.

## The research

[The research](references/research.md) is a record of what was tried, how, what came out and how far that reaches. It gives no orders, and its results hold for the models and versions they name. It's far too long to read through. Start with [a few findings](references/research.md#a-few-findings-to-start-from), or list its questions with `grep -n '^#' references/research.md` and read the one that's yours.
