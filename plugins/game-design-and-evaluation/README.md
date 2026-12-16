# Game Design & Evaluation

Ask for a 3D model the way you'd ask a friend, and get one you can put in your game.

> i want a really weird deep sea creature with lots of tentacles

![On the left, a painting of a purple sea creature with one huge eye, two frilled fins and a tangle of tentacles. On the right, the finished 3D model of the same creature.](assets/deep-sea-creature.webp)

That sentence was the whole request. The agent painted the creature on the left, then built the one on the right in Blender with 127 bones, so every tentacle can drift and curl. It took thirteen minutes.

You don't need to know how any of this works. The agent makes the decisions you didn't know were yours, paints what it's going to make, builds it one layer at a time and has somebody who didn't make it look it over. You get one file with the model, its colours, its skeleton and its movements inside, and the source to change it later.

This release covers 3D models. Game mechanics, levels and engines come later.

## What you need

- [Blender](https://www.blender.org/download/) 4.5 or newer, which is free, and Python 3.9 or newer.
- An agent that can run commands on your computer, such as Codex or Claude Code.
- An image tool, if your agent has one. Codex does. It paints the picture the model is built to match, and then it paints the model itself. Without one, the agent works the design out on the model and makes the surfaces with code.

You don't need a model generator, an account, an API key or any other paid tool.

## What you can ask for

- "i need a treasure chest that opens"
- "make an old abandoned swimming pool i can walk around in"
- "my goblin looks plain and plastic, can you give it better textures?"
- "the animations on my dragon are really stiff"
- "this model is way too heavy for my game"
- "is this ready for my game?"

Say more when you care about something. If you have a drawing, give it that. If your game already has models, point to them so the new one fits in.

## What's inside

| Skill | What it does |
| --- | --- |
| [Game Model](skills/game-model/SKILL.md) | Takes a request from a sentence to a finished model |
| [Game Shape](skills/game-shape/SKILL.md) | Sculpts the form in plain clay until it matches the picture |
| [Game Mesh](skills/game-mesh/SKILL.md) | Makes the light version a game can run and puts the fine detail into its textures |
| [Game Texture](skills/game-texture/SKILL.md) | Makes surfaces look like what they're made of |
| [Game Animation](skills/game-animation/SKILL.md) | Gives a model a skeleton or hinges and brings it to life |
| [Game Model Review](skills/game-model-review/SKILL.md) | Looks with fresh eyes and says what to change first |

Game Model calls on the other five. Each also works alone on a model you already have, including one from a generator.

They share two tools, and you can run both yourself. [look.py](skills/game-model/scripts/look.py) opens a finished file and draws it from every side, beside a person, small as on a game screen and through each of its movements. It also measures what a picture can't show, such as skin that tears in one frame or a surface that's inside out. [paint.py](skills/game-model/scripts/paint.py) takes pictures of a model that somebody painted over and puts the paint back onto the model.

```sh
python3 skills/game-model/scripts/look.py goblin.glb
```

## Questions people ask

**How long does it take?** Eight to twenty minutes in our tests, with GPT-6.3 Astra at medium effort. A prop is at the short end and an animated character at the long end.

**Do I need a master copy and a game copy?** You'll often get both. The master has its wrinkles, folds and chips as real shape and can be very heavy. The game gets a light copy wearing a picture of those details, so it looks almost the same and runs fast. Keep the master, because every later change starts there. Something plain, like a crate or a toy robot, can be light from the start.

**How many triangles should a model have?** As many as its outline and its bends need, for how close the player gets and how many are on screen at once. A villain you talk to can spend far more than a barrel in the corner.

**Can't it all be pure code, with no model at all?** Code that draws as it runs is a wonderful way to make fire, water, skies and portals. It stays tiny and never gets blurry. For characters and things you pick up, the work moves to every pixel of every frame, and other tools can't open or animate the result. So the agent writes code to build your model and gives you an ordinary one that any engine can load.

**Will it look as good as the painting?** Close, and closer for simple shapes than for hands, faces, cloth and rough stone. The skills say what finished work looks like and leave the how to the agent, so results should improve as models do.

**What do I do with the file?** Import it. The agent tells you how fast a walk should travel and when an attack lands. Some engines play each clip once unless you switch on looping for walks and idles.

## Checks

From the repository root:

```sh
just test-game-models
python3 -m unittest discover -s plugins/game-design-and-evaluation/tests -p 'test_package.py'
```

The first needs Blender. It draws, measures and paints small test models with planted faults. The second checks that the package is whole and that both Codex and Claude Code can load it. Neither can tell you how good a model looks. For that, ask for something and look at it.
