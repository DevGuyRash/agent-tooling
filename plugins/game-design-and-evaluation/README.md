# Game Design & Evaluation

Ask for anything in 3D, and have your agents work it out the way a good studio would: one question at a time, one part at a time, looking all the while.

![A bald druid in a red robe and a cloak of bark feathers stands on a path through an old wood at night. Behind him stoops a giant as tall as the trees, a black shape in the mist with the moon in its antlers, and reaches out a hand over him. A lantern hangs from a bough, and light burns in the window of a tiny house between the roots.](assets/in-the-old-wood.webp)

One command stands a model in that wood. The trees, the ferns, the mist, the giant and the light come with it as code, all in [one file](#just-want-the-script):

```sh
python3 show-anywhere.py wizard.glb --world old-one --parts photo
```

There are two things in here, and each works without the other: [a map](#the-map) for the agents who make something, and [a set of commands](#the-commands) that show and measure any 3D file.

The map is new and still being tried out, so expect it to change.

## The map

It's one guide, [Game Assets](skills/game-assets/SKILL.md), and it's the same for a human head, a spaceship, a forest or a postman with cranes for arms and the body of a moose. The work is different every time. What has to be settled isn't:

| | Question | |
| --- | --- | --- |
| 1 | **Intent** | What is it for? |
| 2 | **References** | What settles how it looks and how it's made? |
| 3 | **Big forms** | Do the masses work, bare and in clay? Whatever is sculpted is sculpted from here on |
| 4 | **Parts** | How is each one built? |
| 5 | **Joining** | Is it one thing? |
| 6 | **Working mesh** | Can it bend, open and do its job? |
| 7 | **Surface** | Is it right in any light? |
| 8 | **Behaviour** | Is it right in use? |
| 9 | **Delivery** | Did all of that survive into the file you get? |

- **It begins with a list.** Everything the thing is made of gets written down before anything is built, down to single forms and the places where they meet, so that nothing is made in passing and forgotten.
- **Refining never stops.** Inside every question runs the same loop: look, name the biggest difference and its cause, change one thing, and keep it only if it's better than the best so far. When an earlier answer turns out wrong, the work goes back to it, and whatever was built on it counts as unchecked again.
- **It goes as deep as it has to.** An arm, the hook at the end of it and the seam where it leaves the shoulder each go through the same nine questions. Everybody but the fresh eyes works from a card. It gives them the one question that's open now as their task, and says where the piece stands.
- **It's made for a swarm.** Several agents can work on one part: some try different ways, some only watch, and one decides. A single agent takes these places one after another, and says what nobody else has looked at.
- **Nobody passes their own piece.** Somebody who didn't make it looks at that very version and says what they'd send back. A piece that's stuck is handed over as open, with what's still wrong, and not called finished.
- **It begins with a talk, and then you're asked three times:** about the references, about the whole form in bare clay before any paint goes on, and about the finished thing in use. On the way you hear the names of what you see, because it's hard to ask for what you can't name.

The guide says what has to be true and leaves the how to the agent. It's written for capable models.

## The commands

Your agent runs them for you, and you can run any of them yourself on any 3D file Blender can open. They're in `skills/game-assets/scripts/` of this plugin.

| Command | What it does |
| --- | --- |
| [look.py](skills/game-assets/scripts/look.py) | Shows a file from every side and through its movements, lays it over the pictures you measured, from where each was taken, and lists faults a picture hides. It ends with the one thing to do next and the call for it. Or it shows one part alone, in its place and at its seams, with as many of its neighbours as you want, each in a colour of its own. Where a task card lies beside the file, it answers for the question that's open on it. Many objects, such as all of the hair, can count as one part |
| [show.py](skills/game-assets/scripts/show.py) | Makes the page you'd show people, as a picture or for a browser, and the finished picture by itself, for one model or any number side by side |
| [facts](skills/game-assets/scripts/facts) | Says what can be known about a model at every stage of making it, or about any number of them side by side |
| [hands.py](skills/game-assets/scripts/hands.py) | Shows an agent what it does in an open Blender: the place that changed, before and now, beside the reference from the same side, whether a stroke, code or an undo changed it, and beside any version that was kept. A stroke with one of Blender's own brushes goes from place to place in such a picture |
| [live.py](skills/game-assets/scripts/live.py) | Runs an agent's Python in that open Blender, as a server for the Model Context Protocol, and gives it back the pictures in the same answer as the words |
| [sight.py](skills/game-assets/scripts/sight.py) | Finds where a picture was taken from and reads real positions off it |
| [move.py](skills/game-assets/scripts/move.py) | Turns pivots, poses and contacts into finished movement |
| [game.py](skills/game-assets/scripts/game.py) | Makes a light file for a game from the heavy original, and takes paint from a picture. `--by` and `--licence` write into it who made it and what it may be used for |
| [film.py](skills/game-assets/scripts/film.py) | Films a scene or a movement, in pixel art too |

Beside a model you make with these commands lies a small file with its name, such as `goblin.making.jsonl`. It begins with the first script you run for it, or with your own first note. From then on each command adds a line with what it did and how long that took, so that the page can show how long every stage of the work was. No command can know which stage you're at, so say it when you begin one: `python3 skills/game-assets/scripts/facts goblin.blend --log sculpting by="your name"`. A model that was made elsewhere gets no such file, since nobody could tell what came before, and you can delete it at any time.

## Just want the script?

`show.py` makes the page you'd show people. Your model stands large in front of its own name, on a page whose colours are made to go with it. Below are every side of it, what it looks like in grey clay and as bare triangles, how big it is beside a person, how it moves, and what it asks of a machine, each number on a scale from light to heavy.

**[Download show-anywhere.py](https://github.com/DevGuyRash/agent-tooling/releases/download/show-anywhere/show-anywhere.py)**, one file with all of it in it. It needs [Blender](https://www.blender.org/download/), which is free, and a Python, or [only Blender](#without-python). Put it beside your model and type:

```sh
python3 show-anywhere.py goblin.glb
```

That writes `goblin.png`. Under Windows it's `py` in place of `python3`, here and everywhere else. If you've installed the plugin, you can also just ask your agent to show your goblin, or the old one beside the new one.

| What you want | What to type after `python3 show-anywhere.py` |
| --- | --- |
| A page for a browser, where the model can be turned | `goblin.glb -o goblin.html` |
| A film that loops | `goblin.glb -o goblin.mp4` |
| Two versions side by side | `Before=old.glb After=new.glb` |
| Some places close up in both, by their names in your model | `Before=old.glb After=new.glb --near head hand.L` |
| Every picture as a file of its own | `goblin.glb --pictures shots` |
| Only close-ups, and one of them larger than the others | `goblin.glb --near head hand.L --pictures shots --dots 2048 head=4096` |
| Only some parts of the page | `goblin.glb --parts cover around` |
| It out in a desert | `goblin.glb --world sand-sea` |
| It in every look there is, to choose by eye | `goblin.glb --try looks` |
| What there is to choose from | `--list` |
| What it settled by itself for your model, why, and how to have it otherwise | `goblin.glb --explain` |
| How to begin, one option, or all of them | `--help`, `--help near`, `--help all` |
| Whether everything it needs is here | `--check` |

`head` and `hand.L` are what this goblin's own file calls its parts and bones, and they're nothing the script knows by itself. A creature without a head or a car has other names, such as `tentacle_3` or `wheel_L`. `--explain` lists the ones in your model, and so does the answer to a name that isn't there.

Whatever you don't ask for is settled by itself, and one thing can be changed while the rest stays automatic. Parts that have nothing to show are left out, and the last lines say what they would take.

### Pages, pictures and films

- **For a browser.** `-o goblin.html` makes one file that anybody can open, on a phone too. The model in it is the real one, whatever kind of file it came from. Take hold of it and turn it, look at it in clay or as triangles, and play its movements. Up to eight turn together, and between two versions of one thing there's a cut that you can move. Whoever gets the page gets the model with it, so only pass it on where you'd pass on the file.
- **Every picture by itself.** `--pictures shots` puts each picture of the page into a folder, without a word on it and called by what it shows, such as `head-before.png`. With `-o` you get the page as well. If you name places with `--near`, you get the pictures of those only, unless `--parts` says more. `--dots 2048` says how large they are along their longer side, up to 8192. `head=4096` after it says it for the pictures of one place, and `'gold*=4096'` for all whose names begin so. Twice as many take about four times as long: at 2048 a picture takes seconds to a minute, and at 8192 it can be ten. Where the paint on your model is coarser than that, it tells you, since more dots then show its shape finer and its colours no sharper.
- **The finished picture.** `--photo` adds one without a page around it, 3840 dots wide.
- **A film.** `-o goblin.mp4` turns the goblin in front of its name while it does everything it can do, and ends where it began, so it loops. `--clips walk` says which movement, `--seconds` about how long.
- **Another light.** `--light forge` takes the finished picture or the film over glowing coals instead, one of many set-ups of camera, light and ground. `--try lights` shows the goblin in all of them. With `--light cinematic` the film finds its own way round it and up close.
- **Out in the world.** `--world sand-sea` stands the goblin in a desert that moves like an ocean, on the page, in the finished picture and in a film. `--world claw-machine` has a claw pick it out from among plush toys and lose it over the chute, except for one time in five, and up to twelve other models that you name lie among the toys. `--list worlds` names the places. Some are richer with scanned plants and grounds that don't come with this. `--packs` says how large those are and where they're from, and nothing is fetched until you say yes.
- **Another look.** `--look dusk` names one, and `--look "#24403f"` makes one from your own colour. Four looks draw the whole page from the real model instead of photographing it: `comic` prints the goblin as a comic, `atlas` makes him an island on a relief map, `kit` a plastic kit with his real pieces on its frame, and `radiograph` hangs films of his insides on a light box.

### Comparing, and looking closely

- **Several models.** Give as many as you like, each with a name. All are seen from the same places and measured on the same scales. Two versions of somebody are cut right through the face, seen from the front, and other things from the side that shows most. `--view 40,10` or `--view left` turns them. A folder works too, also one with a folder for each model or for each version. Which page comes out goes by how many there are and whether they're versions of one thing, from what changed between two to how two hundred spread out.
- **Places close up.** `--near head hand.L` shows these places from close by, in every model, and `--near 'gold*'` all parts whose names begin so. Where each model calls it something else, it's `--near 'Before=Head,After=face_head'`. After an `@` stands from where you want to see it and how much closer: `--near head@left head@40,5@x2`. `--explain` tells the names there are.
- **Going round it.** `--inspect` goes round the goblin and up close to whatever matters, and puts the best moments on numbered sheets, each with its time and what it's for. They stay in a folder beside the model, so whoever asks next has them at once. Two versions come picture beside picture. `--film` adds the film, and `--frames 12` shows one moment large.
- **What was asked for.** `--words "make me a goblin"` quotes it, `--match drawing.png` puts the picture it was made from beside it, with the goblin turned the way it was drawn, also where a sheet shows several sides, and `--by`, `--effort` and `--took` say who made it, how hard they thought and how long it took.
- **How it was made.** `--stage uv rigging` shows those stages of making it, each with its pictures, its numbers and what they mean, and `--stage all` the whole way from the first big forms to the file a game loads. With `-o goblin.mp4` that's a film of how it comes about, and `--parts way` is one large picture swept through all of it. `--earlier sculpting=goblin-high.blend` puts the real thing in where there is one. `--list stages` names all of them.
- **The right way up.** A file such as `.obj` doesn't say which way is up, so a model can come out lying on its back. It's shown as it comes. Where another side is the one that's flat to stand on, the text says so, and `--up front` stands it up.

### Quicker, and your own

- **Quicker the second time.** `--keep` keeps the pictures in `goblin.show/`. After that, `goblin.show --look dusk` in place of the model, with other words, parts or colours, takes seconds. The folder can move along with the goblin, and a change in him or in anything he's made of is noticed. What you put in there yourself stays, and without `--keep` nothing is left behind but what you asked for.
- **Something of your own.** `--new place yard.py` writes a background that already works, for you or your agent to change, and `look`, `part` and `number` do the same for a look, a part of the page and a number with a limit of your own. `--with yard.py` brings it in, and `--check yard.py` tries it on all kinds of models and says what's wrong with it. Such a file is a program, so only bring in one whose maker you trust.
- **Down to the last setting.** `--list` names everything there is to choose from, down to settings such as `--set moves.many=12`. `--check goblin.glb` says what the model is missing.

### Your files, and the same page twice

- **Safe beside your own files.** A page, a picture, a film or a kept folder only takes the place of one that carries the mark of these commands. Anything else of that name stays, and they say so. A page that you've changed by hand still carries the mark, so give that another name.
- **Models from somebody else.** A model can name any file on your computer. No picture or shape from outside its own folder gets into what's made of it, nor what a text file says, wherever it lies, and you're told what it asked for. A `.blend` may wear pictures from anywhere, as it does in Blender, and then you're told which. So you are where a kept folder shows files from elsewhere.
- **The same every time.** The same files, options and version give the same page. Its layout, colours, words and numbers come from what your model is made of and not from a picture of it. On one computer they came out the same to the byte in Blender 4.5 and 5.3, drawn by the processor and by the graphics card. Another computer may round a last digit another way, and a slow one leaves out numbers that would take more than 90 seconds with a heavy model. What takes a picture to measure, such as how different two versions look, can come out a percent apart. The pictures are drawn from the same places, in the same light and from the same seed, so you won't see a difference. On another graphics card, or on the processor, their finest noise can fall another way, and what draws the way a game does looks a little different from what follows the light. `--seed` draws all that's left to chance anew.

### Without Python

A computer without a Python can use the one inside Blender:

```sh
blender -b -P show-anywhere.py -- goblin.glb
```

Where Blender isn't on `PATH`, call it by its whole path. In the PowerShell of Windows that's `& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"`, and on a Mac `/Applications/Blender.app/Contents/MacOS/Blender`.

If you have the plugin or a copy of this repository, `skills/game-assets/scripts/show.py` is the same script. `show.py --pack show-anywhere.py` makes the one file out of it.

## What you need

- [Blender](https://www.blender.org/download/), which is free, and Python 3.9 or newer. It's being built on Blender 5.3 and is meant for 4.5 onwards.
- For the map, an agent that can run commands on your computer and see pictures, such as Codex or Claude Code.
- If you have them, a live connection between your agent and Blender, such as [Blender Lab's own](https://projects.blender.org/lab/blender_mcp), an image tool and a video tool. The first lets the agent look and work in the open program, the others draw references.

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

Then start a new conversation and ask for something in 3D. If the agent doesn't reach for the guide by itself, name it: "use game-assets".

## What you can ask for

- "a lighthouse keeper's cottage, inside and out"
- "a beetle the size of a bus that people ride to work in"
- "an old man's face, as real as you can get it"
- "a rainy street where you're a frog detective"
- "the animations on my dragon are really stiff"
- "show me the old goblin beside the new one"

Give it any picture you have, because nothing helps more. If your game already has models, point to them so the new one fits in.

## Questions people ask

**Why do I get two versions?** The master has its wrinkles, folds and chips as real shape and can be very heavy. The game gets a light copy wearing a picture of those details, so it looks almost the same and runs fast. Keep the master, because every later change starts there.

**How many triangles should a model have?** As many as its outline and its bends need, for how close the player gets and how many are on screen at once. A villain you talk to can spend far more than a barrel in the corner. `show.py` tells you where yours stands.

**Can't it all be pure code, with no model at all?** Code that draws as it runs is a wonderful way to make fire, water, skies and portals. It stays tiny and never gets blurry. For characters and things you pick up, the work moves to every pixel of every frame, and other tools can't open or animate the result. So you get an ordinary model that any engine can load.

**What do I do with the file?** Import it. The agent tells you how fast a walk should travel and when an attack lands. Some engines play each clip once unless you switch on looping for walks and idles.
