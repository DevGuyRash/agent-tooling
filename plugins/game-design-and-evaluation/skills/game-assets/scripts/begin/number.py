"""NAME: how many materials the piece with the most of them wears, and whether that's more than you allow.

A number for show.py and for facts that works as it stands. Change one thing after another, and look each time:

    python3 facts fox.glb --with FILE --pick NAME                         what it is for a model
    python3 show.py fox.glb --with FILE --quality draft                   on a page, among the first ones
    python3 show.py --check FILE                                          whether it fulfils all that a number has to
    python3 show.py --new number                                          what may stand in here, and what's known of a model
"""
from facts.fact import Known, Nothing, fact

MOST = 4  # what you allow


@fact("texturing", "Materials on one piece", "the most materials that a single piece of it wears, each of which a game draws by itself", "count", "counted", first=True, wrong=lambda many: many > MOST)
def NAME(m):
    worn = {piece.name: len(set(piece.materials) - {None}) for piece in m.parts}
    if not any(worn.values()):
        raise Nothing("it wears no materials")
    most = max(worn, key=worn.get)
    return Known(worn[most], note=f"on {most}")
