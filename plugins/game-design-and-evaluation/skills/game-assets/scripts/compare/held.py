"""Has the later versions of one thing held against the first, for the numbers that take another model: how far one strays from the other, what's missing on it, how alike their outlines are
and how far apart their colours. Plain Python."""
import compare
import facts

THERE = 0.01  # whoever lies no farther off than this, as a share of how long it is, stands where the first one does. The floor of a lighter copy is easily half a millimetre off


def in_place(first, other):
    """Whether it stands in its file where the first one does in its own: as they stand there, they lie over each other about as well as they can."""
    apart = tuple(b - a for a, b in zip(first.foot, other.foot))
    return compare.gap(first, other, apart) < compare.laid_over(first, other)[0] + THERE


def hold(ask, models, works, prints):
    """Fills in those numbers of every later version that stands where the first one does. The rest say why they have none."""
    names = [name for name in ask.names if facts.FACTS[name].takes == "against"]
    if not names or not 2 <= len(models) <= compare.FEW or not compare.versions(models):
        return
    first, *others = models
    there = [model for model in others if in_place(first, model)]
    known = works.call("compare._differ:held", [model.file for model in (first, *there)], dict(names=names, imperial=first.imperial)) if there else []
    found = {id(model): one for model, one in zip(there, known)}

    def why(model, name):
        """Why somebody hasn't got this number."""
        if not there:
            return "they stand in different places in their files"
        if model is not first:
            return "it stands elsewhere in its file than the first one"
        if any(one[name]["state"] == "known" for one in known):
            return f"it's what the other{'s are' if len(others) > 1 else ' one is'} held against"
        return known[0][name]["note"]  # nobody has it, and that's why

    for model in models:
        for number in model.numbers:
            name = number["name"]
            if name in names:
                number.update(found[id(model)][name] if id(model) in found else dict(note=why(model, name)))
