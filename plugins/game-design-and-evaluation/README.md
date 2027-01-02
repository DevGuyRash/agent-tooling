# Game Design & Evaluation

See a 3D model from every side, measure it, hold two versions against each other, make it move, film it, or turn it into a light file for a game.

![A bald druid in a red robe and a cloak of bark feathers stands on a path through an old wood at night. Behind him stoops a giant as tall as the trees, a black shape in the mist with the moon in its antlers, and reaches out a hand over him. A lantern hangs from a bough, and light burns in the window of a tiny house between the roots.](assets/in-the-old-wood.webp)

One command stands a model in that wood. The trees, the ferns, the mist, the giant and the light come with it as code, all in [one file](#just-want-the-script):

```sh
python3 show-anywhere.py wizard.glb --world old-one --parts photo
```

There are two things in here: [a set of commands](#the-commands) that show, measure and change 3D files, and [the research](#the-research) on what helps agents make things in 3D and what doesn't.

How something is made is left to your agent. Earlier versions also had a guide that led it through the work step by step. In [the last comparison](skills/game-assets/references/research.md#does-a-written-workflow-make-a-strong-model-better) that didn't pay, so it's gone.

## The commands

Your agent runs them for you, and you can run any of them yourself. They open `.blend`, `.glb`, `.gltf`, `.fbx`, `.obj`, `.ply`, `.stl` and all kinds of `.usd`, whoever made the file, and they're in `skills/game-assets/scripts/` of this plugin.

Anywhere a command takes a model, you can name a trusted Python script that builds it in an empty Blender scene. For example, `python3 show.py Before=Cup.blend After=Cup.py` compares the saved scene with the one the script builds, and `python3 cuts.py Cup.py@HEAD~1 Cup.py` shows what changed since a Git commit, without a saved copy. The script can import modules beside it. Relative paths start in the folder you called the command from. Use `Path(__file__).parent` for files beside the script. Leave the scene open. A script that saves or overwrites a file will still do so, even during a check or comparison.

| Command | What it does |
| --- | --- |
| [look.py](skills/game-assets/scripts/look.py) | Shows a file from every side and through its movements, lays it over a picture, and lists faults a picture hides. Or it shows one part alone, in its place and at its seams, with as many of its neighbours as you want, each in a colour of its own. Many objects, such as all of the hair, can count as one part |
| [show.py](skills/game-assets/scripts/show.py) | Makes the page you'd show people, as a picture or for a browser, and the finished picture by itself, for one model or any number side by side |
| [facts](skills/game-assets/scripts/facts) | Says what can be known about a model at every stage of making it, or about any number of them side by side |
| [sight.py](skills/game-assets/scripts/sight.py) | Finds where a picture was taken from and reads real positions off it |
| [beside.py](skills/game-assets/scripts/beside.py) | Shows one detail in every picture measured by `sight.py`, what each version has too much or too little there, and how wide the gap is. Lays the model or the outlines of several versions over the picture, and says how far off a shape you traced is |
| [cuts.py](skills/game-assets/scripts/cuts.py) | Cuts through a model, or through several versions laid over each other, and shows and measures what's new and what's gone. Also in a row of small cuts along a part |
| [lines.py](skills/game-assets/scripts/lines.py) | Shows which line of a program made which part of its model, each in a colour of its own, or what made the one spot you point at |
| [move.py](skills/game-assets/scripts/move.py) | Turns pivots, poses and contacts into finished movement |
| [game.py](skills/game-assets/scripts/game.py) | Makes a light file for a game from the heavy original, and takes paint from a picture. `--by` and `--licence` write into it who made it and what it may be used for |
| [film.py](skills/game-assets/scripts/film.py) | Films a scene or a movement, in pixel art too |
| [worlds](skills/game-assets/scripts/worlds) | Finds a place for a model and stands it there, as a picture or a scene to go on with in Blender |
| [run.py](skills/game-assets/scripts/run.py) | Runs a Python script of your own inside Blender, without Blender's chatter |

Beside a model you make with these commands lies a small file with its name, such as `goblin.making.jsonl`. It begins with the first script you run for it, or with your own first note. From then on each command adds a line with what it did and how long that took, so that the page can show how long every stage of the work was. No command can know which stage you're at, so say it when you begin one: `python3 skills/game-assets/scripts/facts goblin.blend --log sculpting by="your name"`. A model that was made elsewhere gets no such file, since nobody could tell what came before, and you can delete it at any time.

## The research

[The research](skills/game-assets/references/research.md) is the whole record of what was tried here, with what came out, how far it reaches and what's still open. [A few findings](skills/game-assets/references/research.md#a-few-findings-to-start-from) are at its top. Your agent has it at hand and only looks things up in it when a question comes up.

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
- **Going round it.** `--inspect` goes round the goblin and up close to whatever matters, and puts the best moments on numbered sheets, from every side, up close and in motion, and says what each is worth a look for. They stay in a folder beside the model, so whoever asks next has them at once. Two versions come picture beside picture. `--film` adds the film, and `--frames 12` shows one moment large.
- **What was asked for.** `--words "make me a goblin"` quotes it, `--match drawing.png` puts the picture it was made from beside it, with the goblin turned the way it was drawn, also where a sheet shows several sides, and `--by`, `--effort` and `--took` say who made it, how hard they thought and how long it took.
- **How it was made.** `--stage uv rigging` shows those stages of making it, each with its pictures, its numbers and what they mean, and `--stage all` the whole way from the first big forms to the file a game loads. With `-o goblin.mp4` that's a film of how it comes about, and `--parts way` is one large picture swept through all of it. `--earlier sculpting=goblin-high.blend` puts the real thing in where there is one. `--list stages` names all of them.
- **The right way up.** A file such as `.obj` doesn't say which way is up, so a model can come out lying on its back. It's shown as it comes. Where another side is the one that's flat to stand on, the text says so, and `--up front` stands it up.

### Quicker, and your own

- **Quicker the second time.** `--keep` keeps the pictures in `goblin.show/`. After that, `goblin.show --look dusk` in place of the model, with other words, parts or colours, takes seconds. The folder can move along with the goblin, and a change in him or in anything he's made of is noticed. What you put in there yourself stays, and without `--keep` nothing is left behind but what you asked for.
- **Something of your own.** `--new place yard.py` writes a background that already works, for you or your agent to change, and `look`, `part` and `number` do the same for a look, a part of the page and a number with a limit of your own. `--with yard.py` brings it in, and `--check yard.py` tries it on all kinds of models and says what's wrong with it. Such a file is a program, so only bring in one whose maker you trust.
- **Down to the last setting.** `--list` names everything there is to choose from, down to settings such as `--set moves.many=12`. `--check goblin.glb` says what the model is missing.

### Your files, and the same page twice

- **Safe beside your own files.** A page, a picture, a film or a kept folder only takes the place of one that carries the mark of these commands. Anything else of that name stays, and they say so. A page that you've changed by hand still carries the mark, so give that another name.
- **Models from somebody else.** A `.py` model is a program with your permissions, even with `--check`. Only run code you trust, including its imports. Name it directly each time. Folder searches skip scripts and saved pages cannot run them. Rerun the original command with `--keep` to reuse pictures of ordinary files. Script pictures are taken anew because anything a program reads can change.
- **Other model files.** A model can name any file on your computer. No picture or shape from outside its own folder gets into what's made of it, nor what a text file says, wherever it lies, and you're told what it asked for. A `.blend` may wear pictures from anywhere, as it does in Blender, and then you're told which. So you are where a kept folder shows files from elsewhere.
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
- To have an agent run the commands for you, one that can work on your computer and see pictures, such as Codex or Claude Code.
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

Then start a new conversation. If the agent doesn't reach for the commands by itself, name them: "use game-assets".

## What you can ask for

- "show me the old goblin beside the new one"
- "what's wrong with this model that I can't see in the picture?"
- "how far off is my car from this photo?"
- "make a light version of this statue for my game"
- "film my dragon while it walks, as pixel art"
- "has anybody tried building a head from a video?"

When you have it make something new, give it any picture you have. If your game already has models, point to them so the new one fits in.

## Questions people ask

**Why does `game.py` give me two versions?** The master has its wrinkles, folds and chips as real shape and can be very heavy. The game gets a light copy wearing a picture of those details, so it looks almost the same and runs fast. Keep the master, because every later change starts there.

**How many triangles should a model have?** As many as its outline and its bends need, for how close the player gets and how many are on screen at once. A villain you talk to can spend far more than a barrel in the corner. `show.py` tells you where yours stands.

**Can't it all be pure code, with no model at all?** Code that draws as it runs is a wonderful way to make fire, water, skies and portals. It stays tiny and never gets blurry. For characters and things you pick up, the work moves to every pixel of every frame, and other tools can't open or animate the result. So these commands work with ordinary models that an engine can load.

**What do I do with the file?** Import it. If something in it walks or strikes, ask your agent how fast the walk should travel and when the blow lands. Some engines play each clip once unless you switch on looping for walks and idles.
