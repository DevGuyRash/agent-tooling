"""The first thing anybody sees: the thing itself, large, in front of its own name."""
import math

from facts.say import length
from photo import bounds, landed, outer

from . import figure
from .kit import HERO, Drawing, Gap, Row, Stack, Turned, Words, feel, fitted, letters, stand
from .numbers import cut

SEEN = 0.84  # how much of the name has to stay in sight, and
LEAST = 0.45  # how much of each of its letters
FIRST = "size", "triangles", "memory", "draws", "bones", "clips"  # the numbers that say most about a model, where they're among those on the page
KEYS = 26  # how far under what's written a browser puts the keys to turn what's on it
BAR, ROW = {True: 88, False: 118}, 66  # how much of a wide page and of a phone's those keys take, with what's free around them, and how much more each further row of them does
OVER = {"behind": (0.095, 0.20), "above": (0.17, 0.30), "none": (0.04, 0.06)}  # how much is free over a model's head in a window, as shares of the width, for a name that's there or isn't


def key_rows(model):
    """In how many rows the keys stand on a phone, going by what's written on them."""
    return math.ceil((220 + sum(7 * len(clip["name"]) + 28 for clip in model.clips[:6])) / 350)


@figure("cover", "", "the thing itself, large, in front of its name, with what was asked for, who made it and the few numbers that matter most", numbers=FIRST, flat=True, settings=dict(
    share=(0.84, "how much of the page's width the model may take, and as much of its height as goes with that"),
    name=("behind", "where the name stands: behind the model, above it, or none"),
    numbers=(3, "how many numbers there are"),
    words=(True, "whether it says what was asked for and who made it"),
))
def cover(ask, models):
    if len(models) == 1 and not models[0].flat:
        return alone(ask, models[0])
    from compare.group import together  # that file takes some of this one

    return together(ask, models)


# --- one model ---------------------------------------------------------------------------------------------------------------------------


def alone(ask, model):
    around, up = ask.view or HERO
    far, told = feel(model), ask.of("cover")
    box = bounds(model.outline, around, up, far)
    wide, tall = box[2] - box[0], box[3] - box[1]
    words, facts, line = said(ask, model) if told.words else Stack(), headline(model, told.numbers), headline(model, told.numbers, across=True)

    def shared(width):
        """How the page is shared out: how long a metre is on it, how much is free over the model and under it, and how much the keys take. A window holds all of that at once, and a
        picture may be as tall as it likes."""
        across, low = width * told.share / wide, 0.045 * width
        if not ask.window:
            unit = min(across, width * told.share * (0.71 if told.name != "above" else 0.62) / tall)
            return unit, max(0.20 * width, 0.63 * width - tall * unit) - low, low, 0
        over, keys = OVER.get(told.name, OVER["behind"])[width < 1000] * width, BAR[width > 1000] + ROW * (key_rows(model) - 1) * (width < 1000)
        most = ask.window * ask.wide * (1 if width > 1000 else 0.88) - keys - over - 0.03 * width  # on a phone what's written begins on the first screen
        return min(across, most / tall), over, 0.03 * width, keys

    def beside(width):
        """Whether what's written fits to the left and right of the model, or has to go under it. A long request in a narrow column would stand there like a wall, and many numbers would reach up into the name."""
        unit = shared(width)[0]
        free = (width - wide * unit) / 2
        across = min(free - 70, width * 0.29)
        return free > width * (0.235 if ask.window else 0.27) and words.tall(ask.paper, across) < 0.7 * tall * unit and facts.tall(ask.paper, across * 0.86) < tall * unit

    def height(width):
        unit, over, low, keys = shared(width)
        return over + tall * unit + low + keys + (0 if beside(width) else below(width).tall(ask.paper, width) + 20)

    def below(width):
        """What's written, where the model leaves no room beside it: the words, and the numbers in one row beside them or under them."""
        if not words.boxes or not line.boxes:
            return line if line.boxes else words
        return Row(words, line, gap=80, shares=[1, 1.15]) if width > 1000 else Stack(words, line, gap=44)

    def draw(page, x, y, width, high):
        unit, over, low, keys = shared(width)
        lowest = y + over + tall * unit
        floor = lowest + min(box[1], 0) * unit  # what stands in front of the middle of its floor lies lower on the page
        middle = x + width / 2 - (box[0] + box[2]) / 2 * unit
        if told.name != "none":
            title(page, model, x, y, width, ask.title, around, up, far, unit, middle, floor, told.name == "above", 0.20 if ask.window and width > 1000 else 0.30)
        under = lowest + low
        stand(page, model, middle, floor, unit, around, up, far, live=Turned(under + 8, (0, y, page.wide, under + keys), under) if keys else None)
        page.area("cover", x, y, width, high)
        if beside(width):
            across = min((width - wide * unit) / 2 - 70, width * 0.29)
            words.put(page, x, lowest - words.tall(page, across), across)
            facts.put(page, x + width - across * 0.86, lowest - facts.tall(page, across * 0.86), across * 0.86)
        else:
            below(width).put(page, x, under + keys, width)

    return Drawing(height, draw)


def small(ask, model, name="", under=""):
    """A cover that fills a tile of any shape: the model in front of a name, and a line under it."""
    around, up = ask.view or HERO
    far = feel(model)
    box = bounds(model.outline, around, up, far)

    def draw(page, x, y, width, tall):
        room = tall - width * 0.13 if under else tall
        unit = min(width * 0.80 / (box[2] - box[0]), room * 0.62 / (box[3] - box[1]))
        floor = y + room - max(room * 0.075, width * 0.05) + min(box[1], 0) * unit
        middle = x + width / 2 - (box[0] + box[2]) / 2 * unit
        large = page.wide > 1000  # on a phone everything comes out half as large
        title(page, model, x, y, width, name or model.name, around, up, far, unit, middle, floor)
        stand(page, model, middle, floor, unit, around, up, far)
        if under:
            size = max(min(22, width * 0.05), 11 if large else 16)
            line = cut(page, under, "note", width * 0.9, size)
            page.words(line, x + width / 2, y + tall - width * 0.055, "note", "soft", size=size, align="middle")

    return draw


def title(page, model, x, y, width, name, around, up, far, unit, middle, floor, clear=False, most=0.30):
    """The name, as wide as the page and behind the model, as low as it can lie without the model hiding too much of it. clear: whether the model may hide none of it. most: how large
    its letters may get, as a share of the width."""
    name = cut(page, name, "name", width, 13 if page.wide > 1000 else 20)  # as much of it as can be written large enough to be read
    size = fitted(name, "name", width * 1.02, width * most, page)
    wears = page.style("name")
    face = letters.face(wears.face)
    line, whole = letters.line(name, wears.face, wears.spread)
    left = x + width / 2 - whole * size / 2
    spots = [(middle + across * unit, floor - high * unit) for across, high in outer(landed(model.outline, around, up, far))]
    highest = y + width * 0.15 * most + face.capital * size
    head = min(spot[1] for spot in spots)
    lowest = max(highest, min(head + face.capital * size * 0.62, floor - width * 0.12))
    best = highest
    if clear:
        room = max(head - y - width * 0.075, width * 0.05)  # between the top of the page and the model's
        size = min(size, room / face.capital)
        line, whole = letters.line(name, wears.face, wears.spread)
        best = y + width * 0.045 + face.capital * size
    for step in range(0 if clear else 25):
        base = lowest + (highest - lowest) * step / 24
        left_over = [1 - hidden(spots, left + one.at * size, base - face.capital * size, one.wide * size, face.capital * size) for one in line if not one.text.isspace()]
        if min(left_over) >= LEAST and sum(left_over) / len(left_over) >= SEEN:
            best = base
            break
    page.words(name, x + width / 2, best, "name", size=size, align="middle", z=-1, tag="h1")


def hidden(shape, x, y, wide, tall, many=6):
    """How much of a box lies behind a shape, both on the page."""
    inside = 0
    for i in range(many):
        for j in range(many):
            a, b = x + (i + 0.5) / many * wide, y + (j + 0.5) / many * tall
            sides = [(q[0] - p[0]) * (b - p[1]) - (q[1] - p[1]) * (a - p[0]) for p, q in zip(shape, shape[1:] + shape[:1])]
            inside += all(side >= 0 for side in sides) or all(side <= 0 for side in sides)
    return inside / many**2


def said(ask, model):
    """What was asked for, in the words it was asked in, and who made it."""
    words = model.words or ask.words
    return Stack(words and Words(f"“{words}”", "lead", even=True), words and model.credit and Gap(18), model.credit and Words(model.credit, "note"))


def headline(model, many=3, across=False):
    """The first few numbers, large, each with what it counts: one under the other, or side by side."""
    known = {number["name"]: number for number in model.numbers if number["state"] == "known" and number["said"] != "none" and len(number["said"]) < 12}
    longest = max(range(3), key=lambda axis: model.size[axis])
    if "size" in known and model.size[longest] > 1.25 * model.size[2]:  # a rat is as long as it's long, whatever its height
        known["size"] = dict(known["size"], said=length(model.size[longest], model.imperial), title=("Real width", "Real length")[longest])
    shown = [known[name] for name in dict.fromkeys([*filter(known.get, FIRST), *known])][:many]
    over = Drawing(13, lambda page, x, y, wide, tall: page.line([(x, y), (x + wide, y)], 1.5))
    each = [Stack(over, Words(number["said"], "figure"), Words(number["title"] + (f", {number['word']}" if number["word"] else ""), "note"), not across and Gap(16)) for number in shown]
    return Row(*each, gap=40) if across else Stack(*each)
