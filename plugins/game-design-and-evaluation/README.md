# Game Design & Evaluation

Ask for a 3D model the way you'd ask a friend, and get one you can put in your game.

> so you run a bakery but for ghosts right and theres this one customer whos basically the last guy in the game. hes huge but super super polite. i need him

![The same request twice. Without the plugin, a flat drawing of a ghost in a coat and no 3D model. With it, a round 3D ghost holding his hat, shown large, from every side, beside a person and bowing, with a table of numbers such as 51,272 triangles and one draw call.](assets/ghost-customer.webp)

That was the whole request, sent once to the same AI with the plugin and once without. The plugin's side was painted first, built in Blender, and given four movements, including a bow. It took seven minutes. One of the commands, `show.py`, makes this page for any model.

This release covers 3D: characters, creatures, weapons, props, vehicles, buildings and whole places, with their surfaces, movement, light and effects. Game mechanics, physics and engines come later. It's still being built, so expect things to change.

## How it works

Two ideas hold it together.

**The agent decides, the tools measure.** A capable model knows what a good bison looks like. What it can't do is read a length off a picture, notice a hoof sliding four millimetres, or see the back of something it only looked at from the front. So the guides say what finished work looks like and leave the how to the agent, and the tools do what eyes and hands can't. As models get better, the guides can shrink and the tools stay useful.

**The heavy original comes first, the game's copy last.** The agent builds the best version it can without worrying about size. At the end one command makes the light file a game loads, checks it against the original from every side, and says what's still missing.

From your words to a file, it goes like this:

1. **Decide what it is.** Your words may be half an idea. The agent works out who meets this thing, how big it is, what it has to do and what you forgot to mention, and goes ahead with the likeliest answer. It asks only when the answer would change what it builds.
2. **See it finished first.** If you gave it a picture, that's the design. If not, it paints one, then paints the same thing from the front, side and back.
3. **Measure the picture.** It points at the same spots in every view, and a tool works out where the camera stood and where those spots are in space.
4. **Build it in layers.** Shape, surface, movement, light, effects. Each has its own guide, and after each the agent lays the model over the picture to see what's out of place. For the surface it photographs its own model and paints over the photograph, so every stroke lands back on the model where it belongs.
5. **Make the game's copy.** One command joins the parts, spends triangles and texture where somebody can see them, keeps moving parts moving, and adds lighter copies for far away.
6. **Look at what you'll really get.** It opens the exported file fresh, turns it, plays it, and can't call it finished while a whole layer is missing.
7. **Let somebody else look.** An agent that didn't make it names the three changes that would help most.

## What's inside

| Guide | What it covers |
| --- | --- |
| [Game Assets](skills/game-assets/SKILL.md) | The whole way from a sentence to a finished file. Start here |
| [Game Asset Shape](skills/game-asset-shape/SKILL.md) | The form, in plain clay, until it matches the picture |
| [Game Asset Texture](skills/game-asset-texture/SKILL.md) | Surfaces that look like what they're made of |
| [Game Asset Animation](skills/game-asset-animation/SKILL.md) | Bones, hinges and movement |
| [Game Asset Lighting](skills/game-asset-lighting/SKILL.md) | Light for a place or a model |
| [Game Asset Effects](skills/game-asset-effects/SKILL.md) | Fire, smoke, magic, rain and everything else that happens |
| [Game Asset Mesh](skills/game-asset-mesh/SKILL.md) | A light version of a heavy or messy model |
| [Game Asset Review](skills/game-asset-review/SKILL.md) | Fresh eyes on a finished model, and what to fix first |

Game Assets calls on the others. Each also works alone on a model you already have, wherever it came from.

They share one set of commands, and you can run any of them yourself on any 3D file Blender can open.

| Command | What it does |
| --- | --- |
| [sight.py](skills/game-assets/scripts/sight.py) | Finds where a picture was taken from and reads real positions off it |
| [look.py](skills/game-assets/scripts/look.py) | Shows a file from every side and through its movements, lays it over a picture, and lists faults a picture hides |
| [move.py](skills/game-assets/scripts/move.py) | Turns pivots, poses and contacts into finished movement |
| [game.py](skills/game-assets/scripts/game.py) | Makes the light game file from the heavy original, and takes paint from a picture |
| [film.py](skills/game-assets/scripts/film.py) | Films a scene or a movement, in pixel art too |
| [show.py](skills/game-assets/scripts/show.py) | Makes the page you'd show people: portrait, every side and the numbers, for one model or several side by side |

```sh
python3 skills/game-assets/scripts/show.py goblin.glb -o goblin.png
```

Add `--copies master` to see the original models or `--copies both` to put one original beside its game copy. Show makes the game copy if needed. When you give it a game copy, keep its JSON report beside it. Show checks the original and its recorded files against that report. If they changed, give Show the original to make a fresh comparison.

`--all` adds `goblin-master.png` and `goblin-master-vs-game.png` for the last model. Add `--photo` for just the portraits.

Give it as many models as you like. Past four they go on in rows, each row with its numbers under it, and `--columns` sets how many stand side by side. With `--photo`, `--across` puts a heading over each column and `--down` a caption over each row, so a grid can set every design beside the model made from it. `--big front` shows a model straight from the front, or from any other side, to hold beside a drawing of that side.

`--look` dresses the whole page. It is `night` unless you say, and there are `ember`, `abyss`, `aurora`, `dusk`, `moss` and the light `porcelain`. A look sets the ground of the page itself, its panels and letters, and the lit ground its pictures stand on. `--ground` changes only what the pictures stand on. It takes the name of a ground, which are `studio` (the one `night` uses), `ember`, `abyss`, `aurora`, `dusk`, `moss`, `porcelain` and the old flat grey `slate`, or a plain colour such as `"#101418"`. Every number that has a limit shows its grade as a word, a colour and a mark on a small meter from light work to heavy.

`--shots` chooses the small pictures of a page, and they come in the order you give them: places for the camera in rows of small pictures, or three to a row and larger when no more than three stand together, and closer looks in rows of three. There are thirteen places for the camera (`front`, `left side`, `back`, `back corner`, `right side`, `from above`, `front left corner`, `front right corner`, `back left corner`, `from below`, `looking up at it`, `looking down on it`, `underneath`) and ten closer looks (`beside a person`, `moving`, `without colour`, `its triangles`, `its paint alone`, `which way its faces point`, `how its texture is laid out`, `its outline`, `how deep it is`, `its separate pieces`). Unless you say, a page shows the first six sides, the model beside a person, a movement or else its bare form, and its triangles. The page grows to hold however many you ask for, and each look shows the same whatever else is on the page. Its triangles, which way its faces point and how its texture is laid out show a surface itself, also where its own material cuts it away, as on a leaf painted on a flat card. The other looks show only what the model shows.

`how deep it is` is seen from the front, where a picture hides depth: what is near is drawn strong and what is far fades into the ground. An outline and what is near take whichever of the look's colours stands out most on the ground under them, so they read on a ground of your own too. A model as deep as it is wide, or deeper, runs through the whole range, and one that is flat like a relief stays close to a single tone. So does a figure with its arms stretched out, which is far wider than it is deep.

## What you need

- [Blender](https://www.blender.org/download/), which is free, and Python 3.9 or newer. It's being built on Blender 5.3 and is meant for 4.5 onwards.
- An agent that can run commands on your computer, such as Codex or Claude Code.
- An image tool, if your agent has one. It paints the picture the model is built to match. Without one, the agent works the design out on the model itself.

You don't need a model generator, an account, an API key or any other paid tool.

## Install

In Claude Code:

```sh
claude plugin marketplace add DevGuyRash/agent-tooling
claude plugin install game-design-and-evaluation@agent-tooling
```

In Codex:

```sh
codex plugin marketplace add DevGuyRash/agent-tooling
codex plugin add game-design-and-evaluation@agent-tooling
```

Then start a new conversation and ask for something. Say it's for your game, because that's what makes the agent reach for these guides.

## What you can ask for

- "i need a treasure chest that opens"
- "make the place where you start the game. it's raining and you're a frog detective"
- "my goblin looks plain and plastic, can you give it better textures?"
- "the animations on my dragon are really stiff"
- "this model is way too heavy for my game"
- "is this ready for my game?"

Say more when you care about something. If you have a picture, give it that, because nothing helps more. If your game already has models, point to them so the new one fits in.

## Questions people ask

**Why do I get two versions?** The master has its wrinkles, folds and chips as real shape and can be very heavy. The game gets a light copy wearing a picture of those details, so it looks almost the same and runs fast. Keep the master, because every later change starts there.

**How many triangles should a model have?** As many as its outline and its bends need, for how close the player gets and how many are on screen at once. A villain you talk to can spend far more than a barrel in the corner. `show.py` tells you where yours stands and whose limits it goes by.

**Can't it all be pure code, with no model at all?** Code that draws as it runs is a wonderful way to make fire, water, skies and portals. It stays tiny and never gets blurry. For characters and things you pick up, the work moves to every pixel of every frame, and other tools can't open or animate the result. So the agent writes code to build your model and gives you an ordinary one that any engine can load.

**What do I do with the file?** Import it. The agent tells you how fast a walk should travel and when an attack lands. Some engines play each clip once unless you switch on looping for walks and idles.
