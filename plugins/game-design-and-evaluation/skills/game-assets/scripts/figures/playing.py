"""How it does in a game, one stage after the other: lighter copies for far away, the shape to bump into, what's drawn in one go, how it stands on its ground, and what's wrong with it."""
import math

from facts.say import length
from photo import landed

from .dressed import Seen, Small, Strip, by_model, figure, several
from .kit import SIDES, Box, Gap, Row, Stack, Words, heading

NEARBY = ("photo.stages:nearby",)


@figure("levels", "Its lighter copies", "the copies that lie beside a game file, each large, and as small as it is where it can take over", stages=("lods",), reads=NEARBY,
        needs=lambda ask, models: "" if any(model.told["nearby"]["lighter"] for model in models) else "no lighter copies lie beside it")
def levels(ask, models):
    def of(model):
        steps = [dict(file=model.file, triangles=model.told["triangles"]), *model.told["nearby"]["lighter"]][:4]
        large = [Seen(ask, model, "wire", "Up close" if not i else f"Copy {i}", f"{step['triangles']:,} triangles", file=step["file"]) for i, step in enumerate(steps)]
        small = []
        for i, step in enumerate(steps[1:], 1):
            if step["off"]:
                one = Seen(ask, model, "own", f"From {length(step['off'], model.imperial)}", file=step["file"], shade=False)
                tall = step["dots"] * (one.top - one.foot)
                one.note = f"{tall:,.0f} dots tall" + (", here smaller" if tall > 260 else "")
                small.append((one, min(tall, 260)))
        return Stack(Strip(large, 420), small and Gap(22), small and Small(small), small and Gap(10), small and Words("As large as each copy is on a screen where it can take over before anybody sees its shape change.", "note"))

    held = [model for model in models if model.told["nearby"]["lighter"]]
    return Stack(heading("Its lighter copies"), Gap(8), by_model(held, of))


@figure("bumper", "What players bump into", "the simple shape a game goes by, with the model inside it", stages=("collision",), reads=NEARBY,
        needs=lambda ask, models: "" if any(model.told["nearby"]["collision"] for model in models) else "no shape to bump into lies beside it, so a game has to make its own")
def bumper(ask, models):
    held = [model for model in models if model.told["nearby"]["collision"]]

    def of(model):
        many = f"{model.told['nearby']['collision']['triangles']:,} triangles"
        return [Seen(ask, model, "bumper", "From the front", many, view=SIDES["front"]), Seen(ask, model, "bumper", "From the side", view=SIDES["left"]), Seen(ask, model, "bumper", "From above", view=SIDES["above"], shade=False)]

    return Stack(heading("What players bump into"), Gap(8), several(held, of, 400, only=1))


@figure("draws", "What a graphics card draws", "each of its jobs in a colour of its own, and how many faces it draws behind each other", stages=("performance",))
def draws(ask, models):
    def of(model):
        return [Seen(ask, model, "overdraw", "Faces behind each other", "all are drawn, and only the first is seen"), Seen(ask, model, "draws", "Each of its jobs", "in a colour of its own"), Seen(ask, model, "own", "Finished")]

    return Stack(heading("What a graphics card draws"), Gap(8), several(models, of, 420, only=2))


@figure("standing", "On its ground", "from above on a grid and from the side on the ground, with the point a game holds it by", stages=("placing",))
def standing(ask, models):
    if len(models) > 1:
        return Stack(heading("On its ground"), Gap(8), several(models, lambda model: [Seen(ask, model, "own", "From above", view=SIDES["above"], shade=False)], 380))
    return Stack(heading("On its ground"), Gap(8), Row(Grid(ask, models[0], "above"), Grid(ask, models[0], "left"), gap=40, down="foot"))


class Grid(Box):
    """A model on squares of a round size, with a cross at the point it's held by. From the side the thick line is the ground that its file has, wherever the model stands to it."""

    def __init__(self, ask, model, side, most=430):
        self.model, self.side, self.most = model, side, most
        self.seen = Seen(ask, model, "own", view=SIDES[side] if side == "above" else (90, 0), shade=False, far=8)
        self.ground = 0.0 if side == "above" else -model.foot[2]
        long = max(self.seen.right - self.seen.left, self.seen.top - self.seen.foot, 1e-9)
        least = math.floor(math.log10(long / 7))
        self.step = next(size for power in (least, least + 1) for size in (10.0**power, 2 * 10.0**power, 5 * 10.0**power) if size * 7 > long)

    def edges(self):
        step, ground = self.step, self.ground
        foot = math.floor(self.seen.foot / step - 0.3) * step if self.side == "above" else ground + math.floor((min(self.seen.foot, ground) - ground) / step + 0.02) * step
        return math.floor(self.seen.left / step - 0.3) * step, foot, math.ceil(self.seen.right / step + 0.3) * step, ground + math.ceil((max(self.seen.top, ground) - ground) / step + 0.3) * step

    def unit(self, wide):
        left, foot, right, top = self.edges()
        return min(wide / (right - left), self.most / (top - foot))

    def tall(self, page, wide):
        _, foot, _, top = self.edges()
        return (top - foot) * self.unit(wide) + 14 + self.words().tall(page, wide)

    def words(self):
        size = f"{self.step / 1000:,.0f} km" if self.step >= 1000 else f"{self.step:g} m" if self.step >= 1 else f"{self.step * 100:g} cm" if self.step >= 0.01 else f"{self.step * 1000:g} mm"
        return Words(f"From {'above' if self.side == 'above' else 'the side'}, on squares of {size}", "note", align="middle", most=2)

    def put(self, page, x, y, wide):
        left, foot, right, top = self.edges()
        unit = self.unit(wide)
        middle, floor = x + (wide - (right - left) * unit) / 2 - left * unit, y + top * unit
        at = lambda a, b: (middle + a * unit, floor - b * unit)
        for i in range(round((right - left) / self.step) + 1):
            page.line([at(left + i * self.step, foot), at(left + i * self.step, top)], 1, "line", fade=0.8, z=0.4)
        for i in range(round((top - foot) / self.step) + 1):
            down = self.side != "above" and abs(foot + i * self.step - self.ground) < 0.01 * self.step
            page.line([at(left, foot + i * self.step), at(right, foot + i * self.step)], 2.6 if down else 1, "ink" if down else "line", fade=0.8, z=0.4)
        self.seen.stand(page, middle, floor, unit)
        ((a, b),) = landed([tuple(-value for value in self.model.foot)], self.seen.around, self.seen.up, self.seen.far)
        a, b = at(a, b)
        for colour, thick in (("ground", 7), ("type", 3)):
            page.line([(a - 16, b), (a + 16, b)], thick, colour, z=3)
            page.line([(a, b - 16), (a, b + 16)], thick, colour, z=3)
        self.words().put(page, x, y + (top - foot) * unit + 14, wide)


@figure("faults", "What to look at first", "faces that point the wrong way in red, and edges that nothing closes", stages=("testing",))
def faults(ask, models):
    def of(model):
        return [Seen(ask, model, "facing", "Which way its faces point", "red ones face away, and a game may leave them out"), Seen(ask, model, "edges", "Whether anything is open", "open edges are red, where there's a hole or a rim, and hard ones gold")]

    return Stack(heading("What to look at first"), Gap(8), several(models, of, 430))
