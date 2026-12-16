# ADR 0001: One agent directs, and each layer is another agent's whole job

- Status: Accepted.
- Scope: the six skills and the shared tools of the first release, which makes 3D models.

## Context

The user asked for "a complete end-to-end workflow so that we get production-ready models", for people who are "not going to know about any of that stuff", such that "even with the most ambiguous of prompts" the result beats a detailed prompt written by somebody else. It should need nothing beyond Blender, work with old and new models, and lose text as models improve. They weren't sure that a heavy master model was "the right method to go".

Asked for the same things without the skills, GPT-6.3 Astra at medium effort finished in two to six minutes with simple models. Its goblin had no skeleton and stood four metres tall. Its treasure chest had no textures.

## Decision

**One skill directs, four make, one judges.** Game Model settles what the person wants and paints it. Shape, mesh, surface and movement then each go to a new agent that starts without the conversation, with one skill and one job. Another new agent reviews the exported file.

**A picture comes first.** Every layer is compared with it, part by part, from the same side and at the same size.

**The shape is a master and the game gets a light copy.** The clay can be as heavy as it likes. Game Mesh fits a light version over it and carries the fine detail in textures. If the clay is light enough already, it's kept.

**Code builds the model and the game gets an ordinary file.** Drawing with code while the game runs is small and sharp, and suits fire, water, light and weather. One run drew a ruined street that way in eight and a half minutes, and its rain, smoke and wet reflections were the best of any place we made. All of it stayed behind in that run's own web page. The file another game could load was dull. Code like that also can't be rigged or edited in other tools. So everything the player will see has to be in the file.

**Finished is something you can see.** Each skill says what must be true at the end. One review names three changes, the ones that hold up are made, and the work stops. Nothing is scored and nothing loops until it's perfect.

**An image tool paints the model and code puts the paint back.** Detail scattered by code looks like noise. A picture of the design smears when it's projected, because the model never matches it exactly. The best surfaces came from painting over pictures of the model itself, and makers skipped that for as long as each had to write the projection. So `paint.py` does that part. Image tools redraw the whole picture and outlines slip by up to five percent, so it lines them up again. It goes by the outline alone, because matching colours failed wherever the painting had changed them.

**Tools measure and skills judge.** `look.py` draws a file the same way every time and reports what a picture can't show. Neither tool says whether a model is good. What several makers each had to build for themselves moves into a tool, as straight edges, filled gaps and a kept texture layout did after the first two used `paint.py` on whole models. So does a check that people apply too narrowly. `--foot` once measured the one foot it was given, so the maker of a giant on all fours checked a hind foot while its hands slid through the air. Now it finds whatever stands on the ground.

## What the wording rests on

These sentences look easy to trim. Each was added or moved after a run went wrong, and most were tried more than one way.

| In the text | What happened without it |
| --- | --- |
| "Paint how it should look and never how easy it would be to build" | Agents asked for a simple, low-poly picture, and every model matched it |
| An agent "that starts without this conversation" | A host that copies the conversation into new agents gave the reviewer the maker's memory |
| A finished mesh is "ready to paint" | The step asked for texture space and baked detail. The list of what's finished didn't, and both were skipped |
| The way to work without an image tool comes last | Placed beside the main steps, it became the usual way to work |
| "Name the three changes" | Asked what would fail in play, reviewers said the model was ready and their smaller points were ignored |
| "Everything they'll see has to be in that file" | Asked for a monster to fight and a street to walk around in, runs built small web games. The page got the beauty and the model got what was left |
| "Whatever looks as if it does something does it" | A robot spider with a cannon on its back walked well and never fired. A snail's eyes sat on stalks that couldn't bend |
| "There's something painted for that very spot" | The list of what's finished asked for sharpness, and a plain colour is sharp. Two of seven models came out with no painted detail |
| "A texture made any sooner can't know where its edges and cracks are" | A director with time to spare painted a stone texture while the shape was still being built, and the next maker tiled it instead of painting the model |
| When a walk blends cleanly into an attack | Telling agents to blend well changed nothing. Told when the feet hardly slide, they measured it and passed the moments on |

## Consequences

- A model takes several agents and eight to twenty minutes with GPT-6.3 Astra at medium effort. A host that can't start agents takes the layers one at a time.
- The evidence is ordinary runs, one for most changes, nearly all with one model at one effort. No controlled comparison has been made, so this shows what happened and leaves open how often it will.
- Fine shape is the known weak spot. Every stone portal matched its painting in outline and ornament while its stones came out too regular. Asking for a second maker, or for one finished stone before the rest, didn't change that.
- Where no painting reached, `paint.py` gives plain colours the tone around them and leaves old detail alone. That rule came from leaving out one painting at a time on three models and comparing what the tool filled in with what the painting showed. Filling cut the error by 39 and 48 percent on two plainly coloured models. On one that already had detail, changing the detail gained next to nothing and usually made it worse. Compare the same way before changing it.
- When a better model makes a sentence unnecessary, it goes. The table says what to check first.
