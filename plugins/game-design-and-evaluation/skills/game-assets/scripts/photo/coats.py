"""Everything a model can be shown in: what its surface is painted with, and what other shape it can take. This is the one list of them. Plain Python.

    "clay"            a coat on the model as it stands
    "apart"           its pieces pulled apart, in their own colours
    "apart clay"      and both at once: any shape goes with any coat

One more coat is a line here and a function of its name in skins.py. One more shape is a line here and one in shapes.py."""
from functools import lru_cache
import math
from typing import NamedTuple

from looks import colour
from typed import hint


class Coat(NamedTuple):
    says: str  # what it shows, for a menu and for somebody who can't see the picture
    lit: bool = True  # whether light falls on it. What tells a plain value in colour has none, because light would change it
    scale: str = ""  # which of SCALES its colours are on
    ends: tuple = ()  # what the first and the last colour of that scale stand for
    clear: bool = False  # whether one sees through it, one layer after the other, which takes a renderer longer
    screen: str = ""  # how its light is brought onto a screen, by Blender's name for that, where nothing but that is different about it


class Shape(NamedTuple):
    says: str
    usual: float  # how much of it there is, where a Shot doesn't say. What it counts is said with it
    counts: str
    wears: str = "own"  # the coat it's in unless a skin names another
    derived: bool = False  # whether it's worked back from the finished model, which a page then has to say


LAYER = (0.10, 0.035, 0.008)  # the light that each of the faces behind each other adds in the coat "overdraw"

# Colours that run from one end of something to the other. Whoever draws a scale beside a picture takes them from here too, so both mean the same.
SCALES = {
    "strain": ("#2f9e63", "#a6c04a", "#f0c23c", "#ea7f33", "#cf3b3a"),  # from as it should be to far from it
    "depth": ("#fdf6e3", "#f2b880", "#c65f74", "#6a3a86", "#1f1f4d"),  # from near to far, or from much to little, where neither is wrong
    "sides": ("#2b3f8c", "#6d84c4", "#d9d5cc", "#e8a35c", "#c2541d"),  # from one way through nothing to the other
    "grey": ("#000000", "#ffffff"),  # a plain value as it's stored
    "false": ("#0000ff", "#0078ff", "#00ffff", "#00ff78", "#787878", "#78ff00", "#ffff00", "#ff7800", "#ff0000", "#ffffff"),  # Blender's false colours, from dark through middle grey to white
    "layers": tuple(colour.written(colour.on_screen(tuple(min(1.0, many * one) for one in LAYER))) for many in (1, 4, 8, 12, 16, 20)),
}

COATS = {
    "own": Coat("as it is"),
    # its form
    "clay": Coat("without its colours"),
    "bare": Coat("without its colours and without the relief that's only painted on"),
    "wire": Coat("the triangles it's built from"),
    "outline": Coat("its outline, white", lit=False),
    "black": Coat("its outline, black", lit=False),
    "depth": Coat("how near each part is, light in front and dark at the back", lit=False, scale="depth", ends=("near", "far")),
    "hollows": Coat("its hollows blue and its ridges orange", scale="sides", ends=("hollow", "ridge")),
    "stripes": Coat("stripes mirrored in it, which run smoothly wherever its surface does", lit=False),
    "mirror": Coat("as if it were polished metal"),
    # how it's built
    "pieces": Coat("its separate pieces, each in a colour of its own"),
    "draws": Coat("what a game draws in one go, each in a colour of its own"),
    "overdraw": Coat("how many of its faces lie behind each other, all of which a graphics card draws", lit=False, scale="layers", ends=("1 face", "20"), clear=True),
    "density": Coat("how large its triangles are beside the whole of it", scale="depth", ends=("a tenth of it", "a thousandth")),
    "facing": Coat("which way its faces point, green toward you and red away"),
    "edges": Coat("its hard edges gold and its open edges red"),
    "sheets": Coat("what's only a thin sheet in orange, what's open somewhere in yellow, and what's solid all round in grey"),
    # how it lies flat
    "checker": Coat("how its texture is laid out"),
    "islands": Coat("the patches its surface is cut into to lie flat, each in a colour of its own, with the seams between them"),
    "stretch": Coat("how far its texture is stretched", scale="strain", ends=("even", "twice as far")),
    "texels": Coat("how finely it's painted, by how many dots would go across the whole of it", scale="depth", ends=("100 dots across", "10,000")),
    # what it's painted with, one map at a time
    "flat": Coat("its paint alone, without any light", lit=False),
    "rough": Coat("its roughness, black for a mirror and white for chalk", lit=False, scale="grey", ends=("mirror", "chalk")),
    "metal": Coat("what's metal, in white", lit=False, scale="grey", ends=("not metal", "metal")),
    "normal": Coat("which way its surface looks at every spot, with the relief that's painted on", lit=False),
    "relief": Coat("its normal map as it's stored", lit=False),
    "occlusion": Coat("how much of the open each spot sees, as its own map has it", lit=False, scale="grey", ends=("shut in", "open")),
    "open": Coat("how much of the open each spot sees, worked out here", lit=False, scale="grey", ends=("shut in", "open")),
    "height": Coat("how far each spot stands out, as its height map has it", lit=False, scale="grey", ends=("low", "high")),
    "glow": Coat("only what shines by itself", lit=False),
    "solid": Coat("what's solid in white, and what can be seen through in grey", lit=False, scale="grey", ends=("see-through", "solid")),
    "materials": Coat("what it's made of, each material in a colour of its own"),
    "thickness": Coat("how thick it is behind each spot", scale="depth", ends=("thin as paper", "a tenth of it")),
    # how it comes out on a screen
    "bright": Coat("how bright each spot comes out, in false colours", scale="false", ends=("dark", "nearly white"), screen="False Color"),
    "greys": Coat("as it is, but in greys, to see what light and dark do by themselves", screen="AgX - Greyscale"),
    # the same without one of them, to see what that one does
    "without-colour": Coat("as it is, but without its colour"),
    "without-rough": Coat("as it is, but equally dull all over"),
    "without-metal": Coat("as it is, but with nothing on it metal"),
    "without-normal": Coat("as it is, but without the relief that's painted on"),
    "without-height": Coat("as it is, but with nothing moved by a height map"),
    "without-glow": Coat("as it is, but with nothing on it shining by itself"),
    "without-holes": Coat("as it is, but with nothing cut away"),
    # what moves it
    "weights": Coat("which bone moves each spot, every bone in a colour of its own"),
    "strain": Coat("where its surface is pulled or pressed in this pose", scale="sides", ends=("half as large", "twice as large")),
    "glass": Coat("as if it were of glass", clear=True),
}

SHAPES = {
    "blocks": Shape("in rough blocks, worked back from the finished model", 14, "how many blocks", "clay", derived=True),
    "melted": Shape("with only its large forms, melted down from the finished model", 0.03, "how large a form has to be to stay, as a share of the model", "clay", derived=True),
    "apart": Shape("with its pieces pulled apart", 0.7, "how far each piece is moved, as a share of how far out it already is"),
    "unwrapped": Shape("with its skin peeled off and laid flat", 1.0, "how far that has gone, from 0 to 1"),
    "sheet": Shape("only the sheet its skin lies on", 1, "which of its materials, counted from 1"),
    "face": Shape("with its face in one of the shapes it can take", 1, "which of them, counted from 1"),
    "bones": Shape("with its skeleton showing", 1.0, "how thick the bones are drawn", "glass"),
    "bumper": Shape("inside the shape that players and bullets bump into", 1.0, "nothing", "clay"),
}
# What an ink outline that's drawn as a shell round the model belongs to. In everything else it would only hide the form.
INKED = "own", "bright", "greys", "outline", "black", "flat", "glow", *(name for name in COATS if name.startswith("without-"))

SKINS = {**{name: coat.says for name, coat in COATS.items()}, **{name: shape.says for name, shape in SHAPES.items()}}


def parted(skin):
    """The shape and the coat of a skin, either of them "" where it doesn't say."""
    shape = coat = ""
    for word in skin.split():
        if word in SHAPES and not shape:
            shape = word
        elif word in COATS and not coat:
            coat = word
        else:
            raise ValueError(f"no coat and no shape is called {word!r}.{hint(word, [*COATS, *SHAPES])} Coats: {', '.join(COATS)}. Shapes: {', '.join(SHAPES)}" if word not in SKINS else f"{skin!r} names two of one kind. Give one shape and one coat at most")
    return shape, coat


def says(skin):
    """What a picture in this skin shows."""
    shape, coat = parted(skin)
    return ", ".join(SKINS[one] for one in (shape, coat) if one and one != "own") or COATS["own"].says


def worn(skin):
    """A skin as (shape, coat), with the coat that's worn where it names none."""
    shape, coat = parted(skin)
    return shape, coat or (SHAPES[shape].wears if shape else "own")


SHINES = "own", "bright", "greys", "glow", "without-colour", "without-rough", "without-metal", "without-normal"  # the coats in which something on a model can throw light on its floor


def shade_of(skin):
    """The skin whose shadow a model in this one throws. What only changes how it looks leaves its shadow as it is, so that one serves many."""
    shape, coat = worn(skin)
    return f"{shape} {'own' if coat in SHINES else coat if coat in ('glass', 'without-holes') else 'clay'}".strip()


def sheet_beside(box):
    """Where a model's flat skin hangs in a picture of it: how far across and up its lower left corner is and how long its side, in what the box is given in. box: what the model fills
    there, as left, foot, right and top, with the middle of its floor at 0."""
    left, foot, right, top = box
    side = max(top - foot, 0.58 * (right - left))
    return right + 0.46 * side, max(foot, 0.02 * side), side  # above the floor, which would hide its lower edge


def with_its_sheet(box):
    """What a picture has to hold for a model, what hangs beside it, and whatever is on its way from one to the other."""
    x, y, side = sheet_beside(box)
    return box[0] - 0.04 * side, min(box[1], y) - 0.15 * side, x + 1.05 * side, max(box[3], y + side) + 0.08 * side


@lru_cache(None)
def _far_apart(light=(0.76, 0.60, 0.88, 0.48), hues=20):
    """Colours that differ as much as they can, so that the first few differ the most: always the one that's farthest from all before it. Hues count for more than how light they are, since
    a surface in light is lighter here and darker there by itself."""
    all_ = [colour.make(one, 0.15, hue * 360 / hues + 28) for one in light for hue in range(hues)]
    places = [(0.6 * l, a, b) for l, a, b in map(colour.lab, all_)]
    chosen, left = [0], [math.dist(places[0], place) for place in places]
    while len(chosen) < len(all_):
        chosen.append(max(range(len(all_)), key=lambda i: left[i]))
        left = [min(far, math.dist(places[chosen[-1]], place)) for far, place in zip(left, places)]
    return [all_[i] for i in chosen]


def apart(many):
    """So many colours that are easy to tell from each other. A few more don't change those that came before, and after eighty they come again."""
    return [some[i % len(some)] for some in (_far_apart(),) for i in range(many)]
