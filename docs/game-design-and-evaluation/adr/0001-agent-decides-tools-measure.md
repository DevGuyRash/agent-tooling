# ADR 0001: The agent decides, the tools measure, and the game's copy comes last

- Status: Accepted. The plugin is still being built, so parts of this will change.
- Scope: the eight guides and their shared commands, which make 3D models and places.

## Context

The plugin should take somebody who knows no 3D words from a rough idea, or a picture, to a file a game can load. A vague sentence should do better with it than a careful, detailed one does without. It should need nothing beyond Blender, work with older and newer models, and lose text as models improve.

Asked for the same things without the plugin, GPT-6.3 Astra at medium effort usually finished in two to eight minutes. Short ideas without a picture often came back as a painting, a web page or a small web game instead of a model. Clear requests came back as simple models, often without textures or movement.

## Decision

**The guides say what finished looks like, and the commands do what eyes and hands can't.** An agent judges pictures well and measures them badly. It points at things, and a tool works out cameras, positions, contacts, texture space and triangles. Instructions matter less as models improve. Measuring doesn't.

**One maker takes a model through every layer.** Makers write one script that builds, colours, moves and exports, and run it again. Splitting the layers between agents cost time and lost what the last one knew. When several things are asked for, one is finished first and shown to whoever makes the others.

**Every command opens any finished file.** Makers ignored helpers they had to import and used commands that took the file they already had. So nothing depends on how a model was made, and the same commands work on a model from anywhere.

**The master is heavy and the game gets a copy.** `game.py` makes that copy last, from whatever was built. It shares triangles by how far an edge may stray before somebody could see it, and texture by what's seen and how fine it is. It prints a small proof first to find out how fine each part really is.

**An image tool paints over a photograph of the model.** `look.py --to-paint` takes the photograph in even light and stores its cameras in it. `game.py --paint` divides the painting by the photograph, so the light cancels out and only the paint is left, and puts that back where it was. Laying a picture of the design over a model smeared, because no model matches its design to the pixel.

**What's missing fails.** `look.py` ends with an error while a whole layer is missing from the file. The same words as advice were skipped. Some models really are meant to stand still or stay plain, so `--meant` takes a layer off the list, but only with a reason in the words of whoever asked. A free switch was used to wave everything through. A lost picture, a false normal map and too many triangles can't be waved through at all.

**Everything the player sees is in the file.** Asked for a monster to fight or a place to start, runs without this rule built small web games in which the page had the beauty and the model got what was left.

**`show.py` makes the page people look at.** Every view, light and scale follows fixed rules, so models can be compared, and the same file gives the same page. Where the light is traced on a graphics card, a few hundred dots in six million can differ by the smallest step there is. A page is laid out before any picture is taken, so each picture is taken once and no larger than it's shown, and one layout serves the picture and the browser.

**What a page draws on knows nothing of pages.** [facts/](../../../plugins/game-design-and-evaluation/skills/game-assets/scripts/facts/) is the one home of every number, its wording, its limits and the stages of production. [rigs/](../../../plugins/game-design-and-evaluation/skills/game-assets/scripts/rigs/) is the one home of every camera, light and floor. Parts of a page and looks are found by lying in [figures/](../../../plugins/game-design-and-evaluation/skills/game-assets/scripts/figures/) and [looks/](../../../plugins/game-design-and-evaluation/skills/game-assets/scripts/looks/), so one more is one more file and nothing else has to change. `show.py --pack` puts all of it into one file for somebody who has only Blender.

**Python, unless a measured step needs more.** The slow steps spend their time inside Blender and NumPy, which are compiled already.

## What the wording rests on

These sentences look easy to trim. Each was added or moved after a run went wrong.

| In the text | What happened without it |
| --- | --- |
| The names start with `game-asset` | Agents that weren't told about the plugin opened it less often under other names. With these, nine or ten of ten found it |
| The first ten lines of a guide hold its duty and its command | Makers read the main guide whole and only the top of the others |
| "Paint how it should look and never how easy it would be to build" | Agents asked for a simple, low-poly picture, and every model matched it |
| "First decide where the player stands" and "you're making the whole scene" | Asked for a GIF or a place, runs drew flat pictures. With it, three places of three were built in 3D |
| "Whatever looks as if it does something does it" | A robot spider with a cannon on its back walked well and never fired |
| "Image tools quietly drop and add things as they redraw, so count" | Legs and windows went missing between two pictures of the same design |
| "Name the three changes" | Asked what would fail in play, reviewers said the model was ready and their smaller points were ignored |

## Consequences

- A model takes about five to fifteen minutes with GPT-6.3 Astra at medium effort, longer for a place and much longer with a model that checks itself more.
- The evidence so far is ordinary runs, mostly one for each change, most of them with one model at one effort. No controlled comparison has been made yet. On one engine, blind judges preferred the version made without the plugin, and that version used two to five times the triangles.
- A request that asks outright for 2D pixel art written in code still came back flat in every run so far.
- When a better model makes a sentence unnecessary, it goes. The table says what to check first.
