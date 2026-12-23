"""Movements, as the poses they go through."""
from . import figure
from .kit import HERO, Drawing, Gap, Line, Place, Stack, Words, heading, spread_over
from .numbers import across, cut


@figure("moves", "How it moves", "each movement as a row of poses, chosen where it changes most", stages=("animation",), numbers=(),
        needs=lambda ask, models: "" if any(model.clips for model in models) else "nothing in it moves", settings=dict(
            many=(8, "how many poses of each movement there are"),
            clips=(3, "how many movements of one model, where nobody names them. --clips names them"),
        ))
def moves(ask, models):
    lines, several = [], len(models) > 1
    for model in models:
        clips = [clip for clip in model.clips if clip["moves"] > 0.002]
        wanted = [clip for clip in clips if clip["name"].lower() in ask.clips] or sorted(clips, key=lambda clip: -min(clip["moves"], 0.5))[: 1 if several else ask.of("moves").clips]
        lines += [Stack(Drawing(40, told(model, clip, several)), Gap(6), row(ask, model, clip)) for clip in wanted]
        if others := [clip["name"] for clip in model.clips if clip not in wanted]:
            lines.append(Words((f"{model.name} can also do" if several else "It can also do") + f" {', '.join(others)}.", "note"))
    return Stack(heading("How it moves", "Poses lie equally far apart on the way each movement goes."), Gap(6), *lines, gap=18)


def row(ask, model, clip):
    around = 62 if clip["closes"] and "walk" in clip["name"].lower() or "run" in clip["name"].lower() else (ask.view or HERO)[0]
    shares = spread_over(clip["along"], ask.of("moves").many, clip["closes"])
    return Line([Place(model, around, 5, clip=clip["name"], at=share) for share in shares], most=300, gap=4, under=14)


def told(model, clip, named):
    seconds = f"{clip['seconds']:.2g} s" if clip["seconds"] < 10 else f"{clip['seconds']:.0f} s"
    long = f"{seconds}, {'loops' if clip['closes'] else 'plays once'}"

    def draw(page, x, y, wide, tall):
        name = cut(page, (f"{model.name}: " if named else "") + clip["name"], "label", wide - across(page, long, "note") - 16)
        page.words(long, x + page.words(name, x, y + 28, "label") + 16, y + 28, "note")

    return draw
