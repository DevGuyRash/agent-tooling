"""What everything of one kind has to fulfil, whether it comes with these commands or from somebody else. The tests hold ours to it, and --check a file of somebody's own. Plain Python.

    for holds, against in check("worlds", "sand-sea", works): ...      a sentence for each thing that has to be so, and what's against it, which is nothing where all is well

So a new thing comes with its checks. Only what nothing else of its kind does needs a test of its own.
"""
import importlib

import menu
from photo.work import Trouble

OF = {"worlds": "places:place", "parts": "pages:part", "looks": "pages:look", "numbers": "numbers:number"}  # {a kind, as --list has it: what in here knows what those have to fulfil}


class Hint(str):
    """Something worth knowing about it that's no fault. Ours have to do without."""


def check(kind, name, works):
    """One thing, by the name it's asked for by, the quick things first. works: a photo.work.Works, for what only Blender can find out."""
    file, _, by = OF[kind].partition(":")
    return getattr(importlib.import_module(f"{__name__}.{file}"), by)(name, works)


def kinds(name):
    """What of all there is to choose from is called that, by kind. Mostly it's one."""
    return [kind for kind, names in menu.kinds().items() if kind in OF and name in names]


def told(names, works, tell):
    """Checks each of these and says it line by line. Gives back what's wrong, one sentence for each thing that has to be put right."""
    wrong = []
    for name in names:
        for kind in kinds(name):
            tell(f"{name}, one of the {kind}:")
            try:
                for holds, against in check(kind, name, works):
                    faults = [one for one in against if not isinstance(one, Hint)]
                    tell("\n".join([f"  {'wrong' if faults else 'hint ' if against else 'ok   '}  {holds}", *(f"           {one}" for one in against)]))
                    wrong += [f"{name}: {one}" for one in faults]
            except Trouble as why:
                tell(f"  wrong  it breaks off here, so the rest of it wasn't looked at\n           {why}")
                wrong.append(f"{name}: {why}")
    return wrong
