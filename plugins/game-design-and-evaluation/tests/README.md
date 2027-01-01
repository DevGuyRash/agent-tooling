# Changing the tools

Everything `show.py` and its neighbours can do is in `skills/game-assets/scripts/`, and these are the tests for it. This page says how to add something, how to find out what a change does to the rest, and when a picture is good.

## Adding something

| Something new | Where it goes | What it needs |
| --- | --- | --- |
| A background | a file in `worlds/places/` | `ABOUT` and `build(place)`, as `worlds/places/__init__.py` has it |
| A look | a line in `LOOKS` in `looks/__init__.py`, or a file or folder beside it | two colours, or `LOOK` with parts of its own |
| A part of a page | a function in `figures/`, `compare/` or a look | `@figure(...)` over it, as `figures/__init__.py` has it |
| A light | an entry in `rigs/setups.py` | a camera, a light and a movement |
| A coat | a line in `photo/coats.py` | the function that paints it, in `photo/skins.py` or `photo/shapes.py` |
| A number | a function in `facts/`, in the file of its stage | `@fact(...)` over it, as `facts/fact.py` has it |

For a background, a look, a part and a number, `python3 show.py --new place` (or `look`, `part`, `number`) prints all there is to know, down to every function there is to build with. With the name of a file after it, it writes a beginning there that already works. Such a file can stay outside of here as well: `--with yard.py` brings it in, and `--check yard.py` holds it to the same as ours.

**The usual tests come by themselves.** `test_tools_kinds.py` makes one for each thing of every kind, simply because it's there. A background is tried round a thing in one hand, a person, a train, a plate and a pole. A part and a look are laid out for one model and for forty, on a wide page and on a phone's. A number has to double for a model twice as large, if its unit is metres. So write a test only for what nothing else of its kind does. If one of these checks is wrong for yours, change the check and say why there.

Three things to know before you begin:

- **It has to work on Linux, on a Mac and on Windows.** `checks/systems.py` reads off a file what only one of them has. `test_tools_systems.py` uses the packed script on all three, on GitHub.
- **Use `ties.py` wherever the best of several is chosen.** The last digit of a sum differs from one processor to another. In a fence, all bars are equally good, and that digit would pick one.
- **A file from outside is a program.** It's only run when somebody names it in that very command, or has put it into the folder that's for nothing else. `test_tools_own.py` holds us to that.

## Testing a change

```sh
python3 tests/changed.py --say      # which tests could come out otherwise than when they passed, and why
python3 tests/changed.py            # runs those, the quick ones first
```

While a test runs, it's noted which functions it goes through, inside Blender too, and what it reads. So nobody has to keep a list of what belongs to what, and a change inside one function usually costs seconds. The first time on a computer it runs everything, which takes an hour or more. `--minutes 20` stops it earlier, and the next call goes on from there.

Only what a function does is told from the rest of its file. If anything else in a file is different, such as a value, an import, something new or how a function is called, every test runs again that takes the file in. That's often more than it needs, and it shouldn't ever be less. So a change to a file that everything uses takes as long as everything.

It says what it leaves out, and names new functions that no test goes through. It can't tell for Blender 4.5, whose Python is too old for this, so tests with that one always run.

**This choice is a help while you work. What decides before a release is the full run on GitHub.** That one is coarser. A change to a single script starts all the long tests there, with the oldest and the newest Blender. They're only left out where a pull request changes no script, no test and no workflow of theirs, or where exactly the same has passed already with the same Blender, Python and system.

Two more ways to look for trouble:

```sh
python3 tests/taken_out.py photo/skins.py::Wardrobe.light         # takes out one line after another and says which test notices
THROWN=5000 python3 -m unittest test_tools_kinds.Thrown           # from tests/: pages put together by chance out of everything one can ask for
```

A new test is only worth something if it fails without your change. `taken_out.py` shows that.

To check which device draws for a script, run `python3 skills/game-assets/scripts/run.py tests/film/device.py` from this plugin. It prints the scene setting, the Cycles backend and the enabled devices, then resets Blender, reopens a scene saved for the processor and renders it twice. On a supported card the first render should say `GPU` with a matching backend and the second `CPU`. The backend can stay selected for both. Without a card both should say `CPU`. Check activity on the card during the first render. The times include setup, which can take longer than drawing this small picture.

## After a new version

Whoever wants only the script downloads it as one file, from a release called `show-anywhere` that always has the latest. Nobody but you puts it there. Once your change is on `main`, make the file from there and try it before it goes up:

```sh
python3 plugins/game-design-and-evaluation/skills/game-assets/scripts/show.py --pack show-anywhere.py
python3 show-anywhere.py --check
gh release upload show-anywhere show-anywhere.py --clobber
gh release edit show-anywhere --title "show-anywhere.py 1.2.3" --target "$(git rev-parse origin/main)"
```

## When a picture is good

Write down what has to be true before you make the first one. Otherwise you'll find reasons for whatever comes out.

**What a program can tell**

- It opens, and it's as wide as it was asked to be. A film can be read to its last picture.
- It isn't empty or black: the brightest hundredth of it is brighter than a fifth of white, and its dots differ by more than a hundredth of white on average. For a film, look at the first, the middle and the last picture.
- No words and no model touch the edge, and no line of words lies on another.
- Every model that was asked for is on it.
- Nothing beside the models has changed, and nothing lies there but what was asked for.

**What only eyes can tell.** Open every picture at the size it will be seen in.

- The model is whole, and it stands out from its ground.
- Every word can be read, and nothing covers what it shouldn't.
- It shows what its own description says.
- Several models can be told apart, and they have the sizes that they're said to have.

**What to try it with.** Most mistakes don't show on a chest or a fox. Try something flat, something thin, something black, something the size of a coin and something as large as a hall. Then a model that glows, one that moves, one without any colours, forty at once and a name with sixty letters. Look at all of it on a phone too.

If one picture is wrong, others that go through the same code are too. Repair it, and then make all of those again.
