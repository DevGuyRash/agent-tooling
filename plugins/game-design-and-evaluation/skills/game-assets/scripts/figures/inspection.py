"""A model looked over: the moments of a film that show most, each with its number and time, what it shows and why that's worth a look. inspecting.py finds them."""
from . import figure
from .kit import Drawing, Gap, Grid, Picture, Stack, Words

EDGE, BETWEEN = 40, 18  # units free at the sides and between two pictures, so that they come out as large as they can


@figure("inspection", "", "the moments of a film round a model that show most, numbered. --inspect makes them", edge=True, alone=True, numbers=(),
        needs=lambda ask, models: "it's of one model, or of two side by side" if len(models) > 2 else "" if ask.inspected else "nobody has looked it over yet. --inspect does", settings=dict(
            columns=(0, "how many moments stand side by side: three of one model, and two of two versions, unless you say"),
        ))
def inspection(ask, models):
    pairs = len(models) > 1
    columns = ask.columns or ask.of("inspection").columns or (2 if pairs else 3)
    grid = Grid([moment(one, ask.shape or 16 / 9, models if pairs else ()) for one in ask.inspected], columns=columns, gap=BETWEEN, below=16)
    head = Stack(Gap(24), Words(ask.title, "figure", "type", tag="h1"), Gap(14))

    def draw(page, x, y, wide, tall):
        down = y
        for box in head, grid:
            box.put(page, x + EDGE, down, wide - 2 * EDGE)
            down += box.tall(page, wide - 2 * EDGE)

    return Drawing(lambda wide: sum(box.tall(ask.paper, wide - 2 * EDGE) for box in (head, grid)) + 10, draw)


def moment(one, shape, versions=()):
    """One picture, or that of each version side by side, with its number, what it shows, when in the film it comes and why it's worth a look."""
    name = one["name"][:1].upper() + one["name"][1:]
    pictures = [Picture(file, shape, says=f"{one['number']}: {name}") for file in one["pictures"]]
    told = [Words(model.name, "note", "soft", size=19, most=1) for model in versions]
    return Stack(Grid(pictures, columns=len(pictures), gap=6, below=0), Grid(told, columns=len(told), gap=6, below=0) if told else None, Gap(6),
                 Words(f"{one['number']}  {name}", "label", size=21, most=2), Words(", ".join(filter(None, [f"{one['at']:.1f} s", one["why"]])), "note", "ink", size=18, most=2))
