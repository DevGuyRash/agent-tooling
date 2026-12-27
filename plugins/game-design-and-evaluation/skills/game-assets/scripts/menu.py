"""Everything there is to choose from, said the way it's asked for. Plain Python. The lists come from where the things themselves are, so nothing here has to be kept up."""
import facts
from asking import PAGES, every_setting
from figures import every
import joined
import looks
from photo import coats
import rigs
from typed import hint


def kinds():
    """What can be listed, each as {name: what it says about itself}."""
    return {
        "pages": {name: "ready-made: " + ", ".join(some) for name, some in PAGES.items()},
        "parts": {name: one.says for name, one in every().items()},
        "looks": {looks.AUTO: "made from the models' own colours, unless you say otherwise", **{name: _worn(told) for name, told in looks.known().items()}},
        "lights": {name: one.words for name, one in rigs.SETUPS.items()},
        "worlds": {name: told.get("says", "") for name, told in joined.backgrounds().items()},
        "stages": facts.STAGES,
        "numbers": {name: f"{one.title}: {one.means}" for name, one in facts.FACTS.items() if "model" in one.of},
        "skins": coats.SKINS,
        "settings": {f"{part}.{name}": f"{says}. {usual} unless you say" for part, some in every_setting().items() for name, (usual, says) in some.items()},
    }


def _worn(told):
    return told.get("says") or f"{told['type']} on {told['ground']}, {told.get('letters', 'serif')} letters"


def short():
    """All of it by name, a line for each kind, and the numbers by the stage they're for."""
    lines = []
    for kind, names in kinds().items():
        if kind == "stages":
            lines += [f"stages ({len(names)}): " + "; ".join(f"{phase}: {', '.join(some)}" for phase, (_, some) in facts.PHASES.items())]
        elif kind == "numbers":
            lines += [f"numbers ({len(names)}): name them, or whole stages. --list numbers says what each one means, and --list uv only those of one stage"]
        else:
            lines += [f"{kind} ({len(names)}): " + ", ".join(names) if names else f"{kind}: none here"]
    return "\n".join([*lines, "--list parts says what each one shows, and so on for the others"])


def listed(what):
    """One kind with what each says, or everything that's for some stages."""
    known = kinds()
    if what in known:
        width = max(map(len, known[what]), default=0)
        return "\n".join(f"{name:{width}}  {says}" for name, says in known[what].items()) or f"no {what} here"
    if what in known["parts"]:
        part = every()[what]
        lines = [f"{what}: {part.says}", "  for the stages " + ", ".join(part.stages) if part.stages else "", *(f"  --set {name}  {says}" for name, says in known["settings"].items() if name.startswith(what + "."))]
        return "\n".join(filter(None, lines))
    try:
        stages = joined.stages_of([what])
    except ValueError:
        raise ValueError(f"nothing to list is called {what!r}.{hint(what, [*known, *known['parts'], *facts.PHASES, *facts.STAGES])} There are: {', '.join([*known, *facts.PHASES, *facts.STAGES])}") from None
    lines = []
    for stage in stages:
        parts = [name for name, one in every().items() if stage in one.stages]
        numbers = {name: one for name, one in facts.FACTS.items() if one.stage == stage and "model" in one.of}
        width = max(map(len, numbers), default=0)
        lines += [f"{stage}: {facts.STAGES[stage]}", "  shown in: " + (", ".join(parts) or "nothing yet")] + [f"  {name:{width}}  {one.title}: {one.means}" for name, one in numbers.items()]
    return "\n".join(lines)
