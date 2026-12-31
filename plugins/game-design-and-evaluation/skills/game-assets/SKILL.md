---
name: game-assets
description: Commands that show, inspect, measure, compare, move, film and lighten any 3D file with Blender, and the research on what helps agents make things in 3D and what doesn't. Use to see and check a model while you make or change it, to show or compare 3D files, to animate one or turn it into a light file for a game, or to look up what has been tried. Not for flat art, game rules or code with nothing to model in it.
compatibility: The commands need Blender 4.5 or newer and Python 3.9 or newer.
---

# Game Assets

Commands for anything in 3D, and the research behind them. How you make a thing is yours to decide. Take a command when it shows you something you'd otherwise miss or saves you writing it yourself.

## The commands

They're in [scripts](scripts) and work on any 3D file that Blender opens, whoever made it. `--help` after each says all it can do.

    python3 scripts/look.py thing.blend                                the whole from every side, and faults that a picture hides
    python3 scripts/look.py thing.blend --part jaw -o jaw              one part alone, in its place and at its seams
    python3 scripts/look.py thing.blend --view camera --beside a.png   the model laid over a picture
    python3 scripts/show.py Before=old.glb After=new.glb --near hand   two versions from the same places, whole and close up
    python3 scripts/show.py thing.glb -o thing.png                     the page to show people
    python3 scripts/facts thing.blend                                  what can be measured of it
    python3 scripts/sight.py points.txt -o measured.json               where a picture was taken from, and real positions read off it
    python3 scripts/move.py thing.blend moves.json                     pivots, poses and contacts turned into movement
    python3 scripts/film.py thing.glb --clip Walk -o walk.gif          a film of it
    python3 scripts/game.py thing.blend --name Thing                   a light copy for a game, checked against the original

What they call missing goes by a finished game model. In the middle of the work that's often as it should be, and so it is for a model that was never meant for a game.

[Tools](references/tools.md) has more ways to call them, and what the manuals of Blender, image tools and file formats don't tell you.

## The research

[The research](references/research.md) is a record of what was tried, how, what came out and how far that reaches. It gives no orders, and its results hold for the models and versions they name. It's far too long to read through. Start with [a few findings](references/research.md#a-few-findings-to-start-from), or list its questions with `grep -n '^#' references/research.md` and read the one that's yours.

[What survives a change of tools](references/changing-tools.md) shows how to find out what a model loses on its way through a program you don't know.
