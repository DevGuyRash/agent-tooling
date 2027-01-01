"""The part of ask.py that runs inside Blender: opens one file after the other and writes down what is known of each as soon as it is."""
import faulthandler
import json
import os
import time
from types import SimpleNamespace

from look import PICTURES
import facts
import own
import scene
from gde import door
from .likeness import Cast
from .model import Model
from .picture import Picture


def main(scratch):
    leave_half_the_memory()
    scene.BUILDS = scratch
    own.join()
    ask = SimpleNamespace(**json.loads((scratch / "request.json").read_text(encoding="utf-8")))
    door.KEEPS = ask.ground
    patience = min(ask.within + 600, 1e6)
    faulthandler.dump_traceback_later(patience, exit=True)  # what never comes to an end takes Blender with it, and ask.py goes on with the next file
    given = {name: getattr(ask, name) for name in ("design", "measured", "timed")}
    against = {}
    if ask.against and any(facts.FACTS[name].takes == "against" for name in ask.names):
        original = Model(ask.against)
        if original.path.suffix.lower() == ".py":
            # Cast keeps errors as missing facts. A broken program must fail the command.
            try:
                original.subject
            except Exception as error:
                (scratch / "report.txt").write_text(f"error: {error}\n", encoding="utf-8")
                return
        given["against"] = Cast(original)
        against = {ask.against: original.aside} if original.aside else {}
    with (scratch / "found.jsonl").open("w", encoding="utf-8") as out:
        for file, role in zip(ask.files, ask.roles):
            faulthandler.dump_traceback_later(patience, exit=True)
            start = time.time()
            model = Picture(file, ask.imperial, **given) if file.lower().endswith(PICTURES) else Model(file, ask.target, role, ask.imperial, **given)
            known = {name: one._asdict() for name, one in facts.known(model, ask.names, ask.within).items()}
            opened, why = model.kept.get("subject", (None, None))
            for one in known.values():  # where Blender can't open it that's said once, and in short by every fact that needed it
                if why and one["note"] == str(why)[:300]:
                    one["note"] = "Blender can't open it"
            slow = {name: round(took, 1) for name, took in model.took.items() if took > 1}
            out.write(json.dumps(dict(kind=model.kind, role=model.role if opened else "", known=known, seconds=round(time.time() - start, 2), slow=slow, error=str(why or ""),
                                      aside={**({file: model.aside} if getattr(model, "aside", ()) else {}), **against})) + "\n")
            out.flush()
    faulthandler.cancel_dump_traceback_later()
    (scratch / "report.txt").write_text("done\n", encoding="utf-8")


def leave_half_the_memory():
    """Lets this take half of the computer's memory and no more, so that a model too heavy for it loses a few facts and nobody loses their work. Only Linux holds to it."""
    try:
        import resource

        half = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") // 2
        resource.setrlimit(resource.RLIMIT_DATA, (half, resource.getrlimit(resource.RLIMIT_DATA)[1]))
    except (ImportError, AttributeError, ValueError, OSError):
        pass
