# ADR 0001: Tools that show and measure, research beside them, and no guide

- Status: Accepted.
- Scope: the skill [Game Assets](../../../plugins/game-design-and-evaluation/skills/game-assets/SKILL.md), its commands and its research.

## Context

The plugin began with eight guides, one for each layer of a model, written so that weaker models could follow them. Strong models gained little from them. One guide took their place: a map of nine questions, with a list, a card and fresh eyes, for anything in 3D and at every depth.

That one was tried as well. [Over eight pairs](../../../plugins/game-design-and-evaluation/skills/game-assets/references/research.md#does-a-loop-with-a-fresh-reviewer-help-by-itself) a short loop in words made no visible difference to a small model. With a strong model [the whole workflow, tried without the plugin's commands,](../../../plugins/game-design-and-evaluation/skills/game-assets/references/research.md#does-a-written-workflow-make-a-strong-model-better) was preferred on one of three things and took several times as long as nothing at all.

## Decision

**No guide.** The plugin doesn't tell an agent how to make something. It says which commands there are and where the research is.

**The research ships with the plugin.** It's a record and gives no orders. An agent opens it for a question of its own. It keeps what failed, so that nobody has to try it again without knowing.

**The commands show and measure.** An agent judges pictures well and measures them badly. It points at things, and a tool works out cameras, positions, contacts, texture space and triangles. What they call missing goes by a finished game model, and some of them say what to do about it. The skill calls that a suggestion, because what the person asked for decides.

**The commands open finished files.** Nothing depends on how a model was made, and the same commands work on a model from anywhere, in any of the formats they read.

**The master is heavy and what's used is made from it.** `game.py` makes a light copy from whatever was built. It shares triangles by how far an edge may stray before somebody could see it, and texture by what's seen and how fine it is.

**An image tool paints over a photograph of the model.** `look.py --to-paint` takes the photograph in even light and stores its cameras in it. `game.py --paint` divides the painting by the photograph, so the light cancels out and only the paint is left, and puts that back where it was. Laying a picture of the design over a model smeared, because no model matches its design to the pixel.

**`show.py` makes the page people look at.** Every view, light and scale follows fixed rules, so models can be compared, and the same file gives the same page. Where the light is traced on a graphics card, a few hundred dots in six million can differ by the smallest step there is. A page is laid out before any picture is taken, so each picture is taken once and no larger than it's shown, and one layout serves the picture and the browser.

**What a page draws on knows nothing of pages.** [facts/](../../../plugins/game-design-and-evaluation/skills/game-assets/scripts/facts/) is the one home of every number, its wording, its limits and the stages of production. [rigs/](../../../plugins/game-design-and-evaluation/skills/game-assets/scripts/rigs/) is the one home of every camera, light and floor. Parts of a page and looks are found by lying in [figures/](../../../plugins/game-design-and-evaluation/skills/game-assets/scripts/figures/) and [looks/](../../../plugins/game-design-and-evaluation/skills/game-assets/scripts/looks/), so one more is one more file and nothing else has to change. `show.py --pack` puts all of it into one file for somebody who has only Blender.

**What's known of a particular program stands on [a page of its own](../../../plugins/game-design-and-evaluation/skills/game-assets/references/tools.md).** The commands themselves need Blender.

**Python, unless a measured step needs more.** The slow steps spend their time inside Blender and NumPy, which are compiled already.

## Consequences

- An agent that makes something in 3D works as it would without the plugin, with eyes and measures at hand.
- Nothing makes an agent use the commands. Strong models [seldom reached for them](../../../plugins/game-design-and-evaluation/skills/game-assets/references/research.md#do-capable-models-use-the-librarys-commands) by themselves.
- The comparison was small. A gain that shows three times in four could have been missed, and with the guide gone it's lost until somebody tries again.
- Git keeps the old guides.
