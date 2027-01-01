"""What's here to work with, and what's missing, before anybody waits for a page. Plain Python."""
from argparse import Namespace
from pathlib import Path
import tempfile

import asking
import checks
import look
import menu
import packs
import revisions
from paper import type as letters
from photo.work import Works

LEAST = (4, 5)  # the oldest Blender these commands are meant for
FACES = "serif", "black", "bold", "text", "strong"


def check(files, things, tell, engine="auto", jobs=None):
    """Says it line by line, the way somebody can act on it. Gives back 1 where something is missing that a page can't do without. files: models, or names of what there is to choose from. things: more
    such names, of somebody's own."""
    ours = [one for one in files if checks.kinds(one) and not Path(one).exists()]
    things, files = [*ours, *things], [one for one in files if one not in ours]
    lacks = []
    for name in FACES:
        try:
            letters.face(name)
        except (OSError, ValueError) as error:
            lacks.append(f"letters: {name} can't be read ({error}). Copy the folder paper/faces/ again")
    tell(f"letters: {len(FACES) - len(lacks)} of {len(FACES)} faces")
    for kind, names in menu.kinds().items():
        if kind in ("parts", "looks", "lights", "worlds", "numbers"):
            tell(f"{kind}: {len(names)}" + ("" if names else f", because there's no folder {kind}/ beside show.py. A page goes without"))
    for name in packs.known():
        tell(f"pack {packs.told(name)}")
        lacks += [f"pack {name}: {path} isn't what it should be. Delete it and fetch it again" for path in packs.checked(name)[:8]]
    try:
        blender = look.find_blender()
    except OSError:
        tell("Blender: not found. Get it from https://www.blender.org/download/, then put it on PATH or name it in BLENDER, as BLENDER=/path/to/blender")
        return 1
    with tempfile.TemporaryDirectory(prefix="show-") as scratch, Works(Path(scratch), Path(scratch), "draft", engine, at_once=jobs, tell=lambda text: None) as works:
        told = {}
        faults = works.together([dict(kind="about", engine=engine, once=True)], lambda said, job: told.update(said) if said["kind"] == "about" else None)
        if "version" not in told:
            tell(f"Blender: {blender} doesn't run: {faults[0]['why']}")
            return 1
        version = tuple(told["version"])
        slow = "the processor, which takes minutes where a graphics card takes seconds. --quality draft is quicker"
        tell(f"Blender: {'.'.join(map(str, version))} at {blender}. " + {
            "gpu": f"Cycles selected {told.get('card') or 'the graphics card'}", "quick": "EEVEE selected", "cpu": f"Cycles selected {slow}",
            "": f"It couldn't say what it draws with ({' '.join(faults[0]['why'].split())[:160] if faults else ''}), so it's most likely {slow}"}[told.get("engine", "")])
        if version[:2] < LEAST:
            lacks.append(f"Blender {'.'.join(map(str, LEAST))} or newer. Yours is {'.'.join(map(str, version))}")
        if files:
            lacks += models(files, works, tell)
        lacks += checks.told(things, works, tell)
    for one in lacks:
        tell(f"{'wrong' if one.partition(':')[0] in things else 'missing'}: {one}")
    tell("ready" if not lacks else "not ready")
    return 1 if lacks else 0


def models(files, works, tell):
    """Opens every model and says what it lacks."""
    entries, _, _ = asking.gathered(Namespace(files=files), tell)
    lacks = []
    for one in entries:
        if Path(one["file"]).suffix.lower() not in asking.MODELS:
            continue
        name = revisions.name(one["file"])
        told, = works.read([(one["file"], "", False)], [])
        if not isinstance(told, dict):
            lacks.append(f"{name}: {told}")
            continue
        moves = ", ".join(clip["name"] for clip in told["clips"][:6]) or "none"
        tell(f"{name}: opens. {told['triangles']:,} triangles, {told['size'][2]:.3g} m tall, movements: {moves}")
        lacks += [f"{name}: its picture {lost}. What wears it shows pink or black" for lost in told["missing"]]
        lacks += [f"{name}: {stranger} isn't opened, since only pictures and data inside the model's own folder are" for stranger in told["strangers"]]
    return lacks
