"""Two versions of one thing as one thing, cut down the middle: on the left what it was, on the right what it is. In a browser the cut can be moved, and the whole of it turned."""
from pathlib import Path

from asking import WINDOWS
import compare
from compare.kit import Opens
from figures import Live, figure
from figures.cover import BAR, OVER, ROW, key_rows, title
from figures.kit import Drawing, Gap, Grid, Stack, Turned, Words, bounds, feel, stand
from figures.numbers import change, seen_from, steps, straight, told_apart, turned
from paper import Box, Page
from photo import landed

HERE = Path(__file__).resolve().parent
MATTER = "triangles", "memory", "draws", "size", "file", "bones", "clips", "materials"  # what's asked first about a version, as far as it changed


@figure("halves", "", "two versions of one thing as one, cut down the middle, in front of the name they share. In a browser the cut can be moved and both can be turned", edge=True,
        needs=lambda ask, models: "" if len(models) == 2 else "it takes two versions of one thing",
        reads=("photo.stages:closeup",), settings=dict(straight=(True, "whether something with a face is cut right through it, seen from straight ahead. Without that both are seen like the rest of the page. --view settles it as well")),
        live=lambda ask, models: Live((HERE.parent / "photo" / "live.css", HERE / "halves.js", HERE / "halves.css"), told(ask, models)))
def halves(ask, models):
    return Opens(Halves(ask, models))


def told(ask, models):
    """What the browser needs to move the cut: the names of both, the page's colours, and how far down this part the keys go, on a wide page and on a phone's."""
    colours, window, keys = ask.paper.wears.colours, ask.window, []
    for wide, ask.window in WINDOWS:
        keys.append(Halves(ask, models).keys_at(Page(wide, ask.paper.wears), wide - 2 * Opens.margin(wide)))  # a phone's page has larger letters
    ask.window = window
    return dict(names=[model.name for model in models], ink=colours["ink"], ground=colours["ground"], keys=keys)


class Halves(Box):
    def __init__(self, ask, models):
        self.ask, self.models, self.window = ask, models, ask.window
        faced = not ask.asked_view and ask.of("halves").straight and straight(models[0])
        self.view = faced or seen_from(ask)
        first, second = models
        self.far, self.times = feel(first), (1.0, compare.grown(first, second))  # how many times as large as it is each is shown
        moved = compare.laid_over(first, second, self.times[1])[1]
        boxes = [tuple(value * much for value in bounds(model.outline, *self.view, self.far / much)) for model, much in zip(models, self.times)]
        (dx, dy), = landed([moved], *self.view)
        boxes[1] = tuple(value + (dy if i % 2 else dx) for i, value in enumerate(boxes[1]))
        self.off = (0.0, 0.0), (dx, dy)
        self.left, self.foot, self.right, self.top = (edge(sides) for edge, sides in zip((min, min, max, max), zip(*boxes)))
        if faced or ask.asked_view and straight(models[0]) and ask.view[0] == straight(models[0])[0]:  # the cut goes through the middle of the face, and not through that of a cape that hangs to one side
            (at, _), = landed([models[0].told["closeup"][0]["at"]], *self.view, self.far)
            wide = max(at - self.left, self.right - at)
            self.left, self.right = at - wide, at + wide
        self.known = Grid([fact(row) for row in changes(models)], least=290, gap=48, below=26)

    def shared(self, page, width):
        """How the page is shared out: how long a metre is on it, how much is free over both and under them, and how much the keys take. A window holds all of that at once, and a picture
        may be as tall as it likes."""
        large, wide, tall = width > 1000, self.right - self.left, self.top - self.foot
        across = width * (0.56 if large else 0.86) / wide
        if not self.window:
            unit, low = min(across, width * (0.62 if large else 1.02) / tall), 0.045 * width
            return unit, max(0.21 * width, 0.62 * width - tall * unit) - low, low, 0
        over, low = OVER["behind"][not large] * width, 0.03 * width
        keys = BAR[large] + ROW * max(map(key_rows, self.models)) * (not large)  # on a phone those of the cut have a row of their own
        window = self.window * (width + 2 * Opens.margin(width) if large else width / 0.88)
        return min(across, max(window - keys - over - low - self.names(page, width), 0.2 * width) / tall), over, low, keys

    def names(self, page, width):
        """How much room both names take under the models. On a wide page they stand beside them."""
        return 0 if width > 1000 else max(self.named(i).tall(page, width / 2 - 20) for i in (0, 1)) + 20

    def named(self, i, align="left"):
        """What stands beside one of them, or under it on a phone."""
        model, first = self.models[i], self.models[0]
        sized = f"{model.tall} tall, and shown as large as {first.name}, which is {first.tall}" if self.times[i] != 1 else ""
        return Stack(Words(model.name, "figure", align=align, even=True, most=3), Gap(4), *[Words(text, "note", align=align, even=True) for text in (model.credit, sized) if text])

    def keys_at(self, page, width):
        unit, over, low, _ = self.shared(page, width)
        return over + (self.top - self.foot) * unit + low + self.names(page, width) + 8

    def tall(self, page, width):
        unit, over, low, keys = self.shared(page, width)
        return over + (self.top - self.foot) * unit + low + self.names(page, width) + keys + 44 * (not keys) + self.known.tall(page, width)

    def put(self, page, x, y, width):
        unit, over, low, keys = self.shared(page, width)
        lowest = y + over + (self.top - self.foot) * unit
        floor = lowest + self.foot * unit
        cut = x + width / 2
        middle = cut - (self.left + self.right) / 2 * unit
        title(page, self.models[0], x, y, width, self.ask.title, *self.view, self.far, unit, middle, floor, most=0.20 if keys and width > 1000 else 0.30)
        under, at = lowest + low, y + self.keys_at(page, width)
        live, before = Turned(at, (0, y, page.wide, at + keys), under) if keys else None, page.within
        for model, much, off, (left, right) in zip(self.models, self.times, self.off, ((0, cut), (cut, page.wide))):
            page.within = left, y - 200, right - left, self.tall(page, width) + 400, 0
            stand(page, model, middle + off[0] * unit, floor - off[1] * unit, unit * much, *self.view, self.far / much, live=live)
        page.within = before
        page.line([(cut, floor - self.top * unit - 34), (cut, lowest + min(34, low + 8))], 2.5, "ink", z=3)
        room = min((width - (self.right - self.left) * unit) / 2 - 50, width * 0.24) if width > 1000 else width / 2 - 20
        for i, left, align in (0, x, "left"), (1, x + width - room, "right"):
            name = self.named(i, align)
            name.put(page, left, lowest - name.tall(page, room) if width > 1000 else under, room)
        self.known.put(page, x, y + self.tall(page, width) - self.known.tall(page, width), width)


def changes(models, many=4):
    """The numbers that changed, those first that say most."""
    changed = [row for row in told_apart(models)[0] if change(*row)]
    return sorted(changed, key=lambda row: MATTER.index(row[0]["name"]) if row[0]["name"] in MATTER else len(MATTER) - steps(row) / 100)[:many]


def fact(row):
    """What became of one number."""
    over = Drawing(13, lambda page, x, y, wide, tall: page.line([(x, y), (x + wide, y)], 1.5))
    return Stack(over, Words(change(*row), "figure", turned(*row), most=2), Words(row[0]["title"], "label", most=2), Words(f"{row[0]['said']} before, {row[1]['said']} now", "note", most=2))
