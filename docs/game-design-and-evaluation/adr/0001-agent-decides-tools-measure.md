# ADR 0001: One map for everything in 3D, agents that judge, and tools that only show and measure

- Status: Accepted. The map is new and has only been through [small trials](../research/research.md#and-when-it-has-to-build-the-piece-itself), so parts of it will change.
- Scope: the guide [Game Assets](../../../plugins/game-design-and-evaluation/skills/game-assets/SKILL.md) and the commands beside it.

## Context

The plugin began with eight guides, one for each layer of a model: shape, mesh, surface, movement, light, effects, review and one that led through them. They said a good deal about how, and they were written so that weaker models could follow them. Strong models gained little from them. Faces came out poorly with and without them: hair, lashes and paint went onto heads whose bones were wrong, and nobody had looked at the bare form alone.

Work that did come out well [elsewhere](../research/research.md#what-do-other-makers-report) had a few things in common. The base was right before anything went on top of it. One thing was worked on at a time. What was built was compared with something real from many fixed places, over dozens of rounds. The maker went back when an earlier step turned out to be wrong.

## Decision

**One guide with one map, for anything in 3D.** Nine questions are asked of everything, in the same order. What differs between a face, a machine and a forest is how they're answered. The map says what has to be true and how that shows, and leaves the how to whoever does the work.

**The same map at every depth.** A part, a layer or a seam that's too much for one agent becomes a piece of work of its own with the same questions. Seams are given to somebody, because otherwise the hardest place belongs to nobody.

**Refining is the loop inside every question and not a stage.** Joining has the place where a stage of refining might stand, because parts that are good one by one can still make a poor whole. Going back makes unchecked whatever was built on the old answer.

**A swarm where there can be one.** Several agents may try different ways at the same part, but only one hand changes a surface at a time and one agent decides. Versions are chosen between and never averaged. Whether more agents make every part better hasn't been shown.

**Written for capable models.** The work is mostly judging, and text that makes up for poor judgement stands in the way of good judgement.

**No program enforces the map.** A script that lets nobody pass without the right files was considered. Files can be there while the thing is poor, a check like that is answered instead of the question, and models are getting better at what it would replace. So a place on the map is a card. It's the task of whoever works there, with the one question that's open now, and a question is settled by looking at the file and by somebody who didn't make it.

**The commands show and measure.** An agent judges pictures well and measures them badly. It points at things, and a tool works out cameras, positions, contacts, texture space and triangles. What they call missing goes by a finished game model, and the guide says so.

**Every command opens any finished file.** Nothing depends on how a model was made, and the same commands work on a model from anywhere.

**The master is heavy and what's used is made from it.** `game.py` makes a light copy from whatever was built. It shares triangles by how far an edge may stray before somebody could see it, and texture by what's seen and how fine it is.

**An image tool paints over a photograph of the model.** `look.py --to-paint` takes the photograph in even light and stores its cameras in it. `game.py --paint` divides the painting by the photograph, so the light cancels out and only the paint is left, and puts that back where it was. Laying a picture of the design over a model smeared, because no model matches its design to the pixel.

**`show.py` makes the page people look at.** Every view, light and scale follows fixed rules, so models can be compared, and the same file gives the same page. Where the light is traced on a graphics card, a few hundred dots in six million can differ by the smallest step there is. A page is laid out before any picture is taken, so each picture is taken once and no larger than it's shown, and one layout serves the picture and the browser.

**What a page draws on knows nothing of pages.** [facts/](../../../plugins/game-design-and-evaluation/skills/game-assets/scripts/facts/) is the one home of every number, its wording, its limits and the stages of production. [rigs/](../../../plugins/game-design-and-evaluation/skills/game-assets/scripts/rigs/) is the one home of every camera, light and floor. Parts of a page and looks are found by lying in [figures/](../../../plugins/game-design-and-evaluation/skills/game-assets/scripts/figures/) and [looks/](../../../plugins/game-design-and-evaluation/skills/game-assets/scripts/looks/), so one more is one more file and nothing else has to change. `show.py --pack` puts all of it into one file for somebody who has only Blender.

**The guide names tools by what they do.** What's known of a particular program stands on [a page of its own](../../../plugins/game-design-and-evaluation/skills/game-assets/references/tools.md), so another program can take its place without a change to the map. The commands themselves need Blender.

**Python, unless a measured step needs more.** The slow steps spend their time inside Blender and NumPy, which are compiled already.

## Consequences

- An agent reads one guide, and so does everybody it hands a part to.
- Nothing stops an agent that skips a question except its own reading, whoever leads it and the fresh eyes. If trials show that this isn't enough, the first thing to change is the text.
- A thing takes longer and costs more than with one agent that goes through it once.
- The evidence for the map is thin. [A short loop in words](../research/research.md#does-a-loop-with-a-fresh-reviewer-help-by-itself) made no visible difference to a small model over eight pairs, and [one maker for each part](../research/research.md#does-one-maker-for-each-part-help) was better on some parts in a single run at six times the price. In [short trials](../research/research.md#and-when-it-has-to-build-the-piece-itself) of drafts, makers wrote the list and the card and looked at the bare form first only once the guide said so at its very top. The ears they made got no better. Nobody has yet made anything large with the map.
- The [research](../research/research.md) from before the map stays as a record of what was tried and found. Agents aren't sent to it.
- When a better model makes a sentence unnecessary, it goes.
