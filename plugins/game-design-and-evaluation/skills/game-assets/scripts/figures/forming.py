"""Its form, one stage after the other: rough blocks, separate pieces, large and fine forms, and the triangles it's drawn with."""
from .dressed import Glass, Seen, Small, Strip, Tiles, figure, heavy, outline, several, toward
from .kit import SIDES, Gap, Row, Stack, Words, heading

BACK = "Worked back from the finished model, because the file doesn't hold how it began."


@figure("blocks", "In rough blocks", "laid down again in a few simple solids, the way somebody begins, with its outline from every side and as small as a screen may show it", stages=("blocking",), reads=("photo.stages:blocks",),
        settings=dict(few=(6, "how many blocks the first picture has"), many=(14, "how many the second one has")))
def blocks(ask, models):
    rough = (ask.of("blocks").few, "The masses"), (ask.of("blocks").many, "The parts")

    def of(model):
        if model.earlier.get("blocking"):
            return [Seen(ask, model.earlier["blocking"], "clay", "As it was blocked out"), Seen(ask, model, "bare", "What became of it")]
        held = [laid_down(model, many) for many, _ in rough]
        return [*(Seen(ask, model, "blocks", words, f"{many} block{'s' * (many > 1)}", much=many) if many not in held[:i] else None for i, (many, (_, words)) in enumerate(zip(held, rough))),
                Seen(ask, model, "own", "Finished")]

    held = [several(models, of, 420, only=2)]
    if not all("blocking" in model.earlier for model in models):
        held += [Gap(6), Words(BACK, "note")]
    if len(models) == 1:
        coat = outline(ask)
        sides = [Seen(ask, models[0], coat, words, view=SIDES[side], shade=False) for side, words in (("front", "Front"), ("left", "Side"), ("back", "Back"))]
        held += [Gap(26), Row(Strip(sides, 190, 90), Stack(Small([(Seen(ask, models[0], shade=False), tall) for tall in (110, 56, 28)]), Gap(16), Words("As small as it may get", "label", align="middle")), gap=40, shares=[1.5, 1], down="foot")]
    return Stack(heading("In rough blocks"), Gap(8), *held)


def laid_down(model, many):
    """How many blocks there really are where so many are asked for: one more where the last has a twin, and fewer where nothing's left to lay down."""
    steps = model.told["blocks"]
    return next((step for step in steps if step >= many), steps[-1])


@figure("apart", "Its pieces, pulled apart", "every separate piece moved away from the middle, which shows how it's put together", stages=("modelling",), reads=("photo.stages:pieces",),
        needs=lambda ask, models: "" if any(model.told["pieces"]["many"] > 1 for model in models) else "it's all one piece")
def apart(ask, models):
    built = [model.earlier.get("modelling", model) for model in models]

    def of(model):
        many = model.told["pieces"]["many"]
        return [Seen(ask, model, "apart", f"{many:,} separate pieces" if many > 1 else "All one piece", "each moved outward from the middle")]

    if len(models) > 1:
        return Stack(heading("Its pieces, pulled apart"), Gap(8), several(built, of, 460))
    model = built[0]
    side = Stack(Strip([Seen(ask, model, "pieces", "Together again", "each piece in a colour of its own")], 270, 100), Gap(18), Strip([Seen(ask, model, "edges", "Its edges", "hard ones gold, open ones red")], 270, 100))
    return Stack(heading("Its pieces, pulled apart"), Gap(8), Row(Strip(of(model), 640), side, gap=40, shares=[2.1, 1], down="middle"))


@figure("forms", "Large and fine forms", "melted down to its large forms, then its middle ones, then everything that's built, and what's only painted on", stages=("sculpting",),
        reads=("photo.stages:closeup", "photo.stages:maps"),
        settings=dict(large=(0.022, "how large a form has to be to stay in the first picture, as a share of the model"), middle=(0.009, "the same for the second")))
def forms(ask, models):
    built = [heavy(model) or model for model in models]

    def of(model):
        return [Seen(ask, model, "bare", "All that's built"), Seen(ask, model, "hollows", "Hollows and ridges"), Seen(ask, model, "melted", "Large forms", much=ask.of("forms").large), Seen(ask, model, "melted", "Middle forms", much=ask.of("forms").middle)]

    if len(models) > 1:
        return Stack(heading("Large and fine forms"), Gap(8), several(built, of, 380, only=2))
    model = built[0]
    whole, bends, large, middle = of(model)
    spot = model.told["closeup"][0]
    near = [Glass(ask, model, spot, "bare", "In light from the side", "every bump throws a shadow", made="light window", view=toward(ask, spot)),
            Glass(ask, model, spot, "hollows", "Where it bends", view=toward(ask, spot))]
    if model.told["maps"]["has"]["relief"]:
        near.insert(1, Glass(ask, model, spot, "clay", "With its painted relief", "that isn't in the shape", made="light window", view=toward(ask, spot)))
    return Stack(heading("Large and fine forms"), Gap(8), Strip([large, middle, whole, bends], 380), Gap(6), Words("The first two are melted down from the finished shape.", "note"), Gap(26), Tiles(near, 270))


@figure("mesh", "Its triangles", "its triangles, how closely they lie and which way they face, whole and from close by", stages=("retopology",), reads=("photo.stages:closeup",))
def mesh(ask, models):
    def of(model):
        master = heavy(model)
        return [Seen(ask, model, "wire", "Made light for a game" if master else "Every one of them", f"{model.told['triangles']:,} triangles"),
                Seen(ask, master, "wire", "What it was made from", f"{master.told['triangles']:,} triangles") if master else Seen(ask, model, "density", "How large each of them is")]

    if len(models) > 1:
        return Stack(heading("Its triangles"), Gap(8), several(models, of, 420))
    model = models[0]
    spots = model.told["closeup"][:2]
    near = [Glass(ask, model, spot, "wire", "", view=toward(ask, spot)) for spot in spots]
    return Stack(heading("Its triangles"), Gap(8), Row(Strip(of(model), 520), Tiles(near, 250, 150, columns=1), gap=34, shares=[2.6, 1], down="middle"))
