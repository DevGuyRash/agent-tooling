"""What it's made of and painted with, one stage after the other: its skin laid flat, what was printed from the shape, every picture it wears, and what each of them does."""
from typing import NamedTuple

from photo import bounds, coats

from .dressed import UNLIT, Glass, Laid, Seen, Strip, Tiles, drawn, figure, heavy, several, toward
from .kit import Drawing, Gap, Row, Stack, Words, heading

LAID = ("photo.stages:maps",)


def worn(model):
    """Its materials with their number, those that cover the most first."""
    return sorted(enumerate(model.told["maps"]["materials"]), key=lambda pair: -pair[1]["share"])


def flat(model, coat, words="", beside=None):
    """The pictures it wears for one thing laid flat, the most important first, with how large each is and how much of the model wears it. words: what they're called, if not by their
    material."""
    out, seen = [], set()
    for i, one in worn(model):
        if (held := one["pictures"].get(coat)) and held[0] not in seen:
            seen.add(held[0])
            out.append(Laid(model, i, coat, words or one["name"] or "Laid flat", f"{held[1]:,} x {held[2]:,}" + (f", on {one['share']:.0%} of it" if one["share"] < 0.995 else ""), beside))
    return out


# --- laid flat ---------------------------------------------------------------------------------------------------------------------------


@figure("unwrap", "Its skin, laid flat", "every patch of its layout on its way from the body to the sheet, and how evenly it lies there", stages=("uv",), reads=LAID,
        needs=lambda ask, models: "" if any(model.told["maps"]["seams"] for model in models) else "its surface has no layout to lie flat by",
        settings=dict(gone=(0.52, "how far its skin has gone, from 0, where all of it is on the body, to 1, where all of it is on its sheet")))
def unwrap(ask, models):
    laid = [model for model in models if model.told["maps"]["seams"]]

    def of(model):
        return [whole(ask, model) if len(laid) == 1 else None, Seen(ask, model, "checker", "A grid on it", "squares should be square and equally large"), Seen(ask, model, "islands", "Its patches", "and the seams between them"),
                Seen(ask, model, "stretch", "How stretched"), any(one["pictures"] for _, one in worn(model)) and Seen(ask, model, "texels", "How finely painted")]

    if len(laid) > 1:
        return Stack(heading("How it lies flat"), Gap(8), several(laid, of, 380, only=4))
    model = laid[0]
    return Stack(heading("Its skin, laid flat"), Gap(8), Strip([Seen(ask, model, "unwrapped", much=ask.of("unwrap").gone)], 760), Words("Its skin on the way to the sheet that pictures are painted on. The body is grey where it has left, and the lines on the sheet are where each patch belongs.", "note"),
                 Gap(26), Strip(of(model), 340))


def whole(ask, model):
    """Its whole layout on its sheet, seen square on: what hangs beside the body when all of its skin has gone over."""
    one = Seen(ask, model, "unwrapped islands", "Its whole layout", f"{model.told['maps']['seams']:,} patches", much=1.0, shade=False)
    x, y, side = coats.sheet_beside(bounds(model.outline, one.around, one.up, one.far))
    one.box = one.left, one.foot, one.right, one.top = x, y, x + side, y + side
    return one


@figure("bake", "Baked from the shape", "the bare shape beside the same shape with its printed relief, in light from the side", stages=("baking",), reads=(*LAID, "photo.stages:closeup"),
        needs=lambda ask, models: "" if any(model.told["maps"]["has"]["relief"] or model.told["maps"]["has"]["occlusion"] for model in models) else "nothing was printed from the shape into its pictures")
def bake(ask, models):
    def of(model):
        return [Seen(ask, model, "bare", "The shape alone", made="light window"), Seen(ask, model, "clay", "With its printed relief", made="light window")]

    if len(models) > 1:
        return Stack(heading("Baked from the shape"), Gap(8), several(models, of, 380))
    model = models[0]
    spots = model.told["closeup"][:2]
    master, near = heavy(model), []
    for spot in spots:
        near += [Glass(ask, master, spot, "bare", "What it was printed from", f"{master.told['triangles']:,} triangles", made="light window", view=toward(ask, spot))] if master else []
        near += [Glass(ask, model, spot, coat, words, f"{model.told['triangles']:,} triangles" if master else "", made="light window", view=toward(ask, spot)) for coat, words in (("bare", "The shape alone"), ("clay", "With its relief"))]
    prints = [one for coat, words in (("relief", "Normal map"), ("occlusion", "Ambient occlusion")) for one in flat(model, coat, words)[:1]]
    return Stack(heading("Baked from the shape", "In light from the side."), Gap(8), Tiles(near, 280, 150, columns=3 if master else None), prints and Gap(24), prints and Tiles(prints, 260))


# --- every picture -----------------------------------------------------------------------------------------------------------------------


class Map(NamedTuple):
    """One thing that pictures tell about a surface, and what there is to see of it."""

    coat: str  # what shows it
    title: str
    says: str
    alone: str  # what's written under it by itself, and
    without: str  # the coat in which that one thing is missing, and
    missing: str  # what's written under that
    lacks: str = ""  # what to say where a model has nothing of the kind


MAPS = {  # by the stage each belongs to
    "colour": Map("flat", "Colour before light", "its paint by itself, and what's left without it", "Its paint alone", "without-colour", "Everything but its colour"),
    "roughness": Map("rough", "Dull or glossy", "how rough each spot is, and what it would be like if all of it were equally dull", "Its roughness", "without-rough", "If all of it were equally dull",
                     "it's equally dull all over"),
    "metal": Map("metal", "What's metal", "where it's metal, and what it would be like if nothing were", "What's metal, in white", "without-metal", "If nothing on it were metal", "nothing on it is metal"),
    "normal": Map("normal", "Which way it faces", "the direction of every spot with the relief that's painted on, and what's left without that", "Which way each spot looks", "without-normal",
                  "Without its painted relief", "it has no painted relief"),
    "height": Map("height", "What moves its surface", "the map that says how far each spot stands out, and the shape without it", "How far each spot stands out", "without-height", "Without that",
                  "no map moves its surface"),
    "opacity": Map("solid", "What you see through", "where it's cut away or like glass", "Solid in white", "without-holes", "If nothing were cut away", "all of it is solid"),
    "glow": Map("glow", "What shines by itself", "only what gives off light, and what it's like without that", "Its own light alone", "without-glow", "With its light off", "nothing on it shines by itself"),
}
PICTURE = {"colour": "flat", "roughness": "rough", "metal": "metal", "normal": "relief", "height": "height", "opacity": "solid", "glow": "glow"}  # what shows the picture itself, laid flat


def tells(model, coat):
    """Whether a coat can say anything about a model. What's drawn takes no light, so it's neither dull nor metal, has no relief, isn't darker in its corners and doesn't glow."""
    return not drawn(model) or coat not in ("rough", "metal", "relief", "occlusion", "glow")


def has(model, stage):
    """Whether there's anything to see of one of these."""
    return stage == "colour" or tells(model, PICTURE[stage]) and model.told["maps"]["has"][PICTURE[stage]]


def listed(stage, told):
    name = {"colour": "paint"}.get(stage, stage)  # the parts are called by their stage, but for the one that would be taken for something else

    def needs(ask, models):
        return "" if any(has(model, stage) for model in models) else told.lacks if any(tells(model, PICTURE[stage]) for model in models) else UNLIT

    @figure(name, told.title, told.says, stages=(stage,), reads=LAID, needs=needs)
    def shown(ask, models):
        def of(model):
            if not tells(model, PICTURE[stage]):
                return [None]
            whole = Seen(ask, model, told.coat, told.alone)
            return [whole, Seen(ask, model, told.without, told.missing), stage == "colour" and Seen(ask, model, "greys", "In greys", "whether light and dark tell its parts apart"), Seen(ask, model, "own", "Finished"), *flat(model, PICTURE[stage], "Its picture", whole)[:1]]

        more = flat(models[0], PICTURE[stage])[1:6] if len(models) == 1 else []
        return Stack(heading(told.title), Gap(8), several(models, of, 430, only=1), more and Gap(18), more and Tiles(more, 170, 110, 26))


for stage, told in MAPS.items():
    listed(stage, told)


@figure("occlusion", "How shut in each spot is", "how much of the open each spot sees, as its own picture has it and as it is", stages=("ambient_occlusion",), reads=LAID)
def occlusion(ask, models):
    def of(model):
        whole = Seen(ask, model, "open", "What each spot really sees", "worked out here from the shape")
        return [whole, *([Seen(ask, model, "occlusion", "What its picture says", "painted on for a game"), *flat(model, "occlusion", "Its picture", whole)[:1]] if shaded(model) else [])]

    shaded = lambda model: tells(model, "occlusion") and model.told["maps"]["has"]["occlusion"]
    why = f"{UNLIT.capitalize()}, so its corners stay as light as the rest." if all(map(drawn, models)) else "It wears no picture that tells a game, so its corners stay as light as the rest unless the game works it out."
    return Stack(heading("How shut in each spot is"), Gap(8), several(models, of, 430, only=1), not any(map(shaded, models)) and Words(why, "note"))


@figure("maps", "Every picture it wears", "all that its pictures tell a game, each on the model and laid flat", stages=("texturing",), reads=LAID,
        needs=lambda ask, models: "" if any(one["pictures"] for model in models for one in model.told["maps"]["materials"]) else "it wears no pictures, only plain colours")
def maps(ask, models):
    kinds = ("flat", "Colour"), ("relief", "Normal map"), ("rough", "Roughness"), ("metal", "Metal"), ("occlusion", "Occlusion"), ("height", "Height"), ("glow", "Glow"), ("solid", "Opacity")
    seen = [(coat, words) for coat, words in kinds if any(coat in one["pictures"] for model in models for one in model.told["maps"]["materials"])]

    def of(model):
        return [tells(model, coat) and Seen(ask, model, coat, words) for coat, words in seen]

    if len(models) > 1:
        return Stack(heading("Every picture it wears"), Gap(8), several(models, of, 320))
    model = models[0]
    prints = [one for coat, words in seen for one in flat(model, coat, words)[:1]]
    many = len({held[0] for one in model.told["maps"]["materials"] for held in one["pictures"].values()})
    return Stack(heading("Every picture it wears"), Gap(8), Strip(of(model), 330, 110, 18), Gap(20), Tiles(prints, 220, 110, 18),
                 many > len(prints) and Gap(8), many > len(prints) and Words(f"These are the largest. It wears {many} pictures in all.", "note"))


# --- what it's made of -------------------------------------------------------------------------------------------------------------------


@figure("sheets", "What's only a sheet", "what's solid all round, and what has no thickness, such as cloth, feathers, leaves and locks of hair", stages=("hair",), reads=LAID,
        needs=lambda ask, models: "" if any(model.told["maps"]["has"]["sheets"] for model in models) else "all of it is solid, and nothing on it is only a thin sheet")
def sheets(ask, models):
    def of(model):
        return [Seen(ask, model, "sheets", "Thin sheets in orange", "yellow is open somewhere, and grey is solid all round"), model.told["maps"]["has"]["solid"] and Seen(ask, model, "solid", "What's cut out of them", "see-through where it's dark"),
                Seen(ask, model, "own", "Finished")]

    return Stack(heading("What's only a sheet"), Gap(8), several(models, of, 430, only=1))


@figure("materials", "What it's made of", "each material in a colour of its own, with how much of it there is, and the whole of it in four kinds of light", stages=("material",), reads=LAID,
        settings=dict(names=(9, "how many materials are named")))
def materials(ask, models):
    def of(model):
        return [Seen(ask, model, "materials", "Its materials", "each in a colour of its own")]

    if len(models) > 1:
        return Stack(heading("What it's made of"), Gap(8), several(models, of, 420))
    model = models[0]
    many = len(model.told["maps"]["materials"]) > 1
    lit = [] if drawn(model) else [Seen(ask, model, "own", words, made=made) for words, made in (("In light from the side", "light window"), ("Among bright panels", "light strips"), ("In the open", "light overcast"), ("With light behind it", "light through"))]
    lit += [Seen(ask, model, "thickness", "How thick it is", "where it's thin, light may come through")]
    return Stack(heading("What it's made of"), Gap(8), many and Row(Strip(of(model), 480), names(model, ask.of("materials").names), gap=44, shares=[1, 1], down="middle"), many and Gap(24), Strip(lit, 340, below=54),
                 (not many or drawn(model)) and Words(" ".join(filter(None, ["" if many else "One material covers all of it.", f"{UNLIT.capitalize()}." if drawn(model) else ""])), "note"))


def names(model, most):
    """Its materials by name, each with the colour it has beside this and how much of the surface it covers."""
    # The coat gives its colours in the order materials come in, which is the order the wardrobe meets them.
    colours = coats.apart(len(model.told["maps"]["materials"]))
    shown = worn(model)[:most]

    def one(i, told):
        def draw(page, x, y, wide, tall):
            page.disc(x + 11, y + 19, 22, colours[i])
            across = page.words(f"{told['share']:.0%}" if told["share"] >= 0.01 else "under 1%", x + wide, y + 27, "note", align="right")
            page.words(Words(told["name"] or "no material", "label", most=1).lines(page, wide - across - 56)[0][0], x + 36, y + 27, "label")

        return Drawing(40, draw)

    left = len(model.told["maps"]["materials"]) - len(shown)
    return Stack(*[one(i, told) for i, told in shown], left > 0 and Words(f"and {left} more", "note"))
