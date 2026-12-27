"""What a browser has to know to open a model, or a few side by side, in a box over the page: see cards.js. Every part that shows small pictures of many models can bring it."""
from pathlib import Path

from figures.kit import feel
from figures.numbers import aimed, amount, introduced, judged, reaches, seen_from
from photo import Shot

FILES = tuple(Path(__file__).with_name(name) for name in ("cards.js", "cards.css"))
DOTS = ((30, 900, 200), (90, 680, 200), (250, 520, 200), (600, 400, 160), (10**9, 300, 120))  # for up to so many models, the dots along the longer side of a picture that's opened, and of a small one


def told(ask, models):
    """Everything that's known of each model, and the page's colours."""
    names = list(dict.fromkeys(number["name"] for model in models for number in model.numbers))  # a drawing among them has none
    first = {number["name"]: number for model in models for number in reversed(model.numbers)}
    each, view = [], seen_from(ask)
    for model in models:
        known, (left, foot, right, top) = {number["name"]: number for number in model.numbers}, framed(model, view)
        each.append(dict(name=model.name, says=introduced(model), credit=model.credit, brief=briefly(model), words=model.words, tall=model.tall, size=max(model.size), shape=round((right - left) / (top - foot), 4), hue=(model.told.get("colours") or [("#808080", 1)])[0][0],
                         wide=round(right - left, 5),  # metres across its picture
                         numbers=[[known[name]["said"], amount(known[name], model), known[name]["load"], known[name]["word"], known[name]["note"], bool(known[name]["wrong"])] if name in known else None
                                  for name in names]))
    wears = ask.paper.wears
    colours = {name: wears.colours[name] for name in ("ink", "soft", "line", "type", "ground", *(f"{kind}{i}" for kind in ("grade", "scale") for i in range(5)))}
    rows = [[next((number for number in model.numbers if number["name"] == name), None) for model in models] for name in names]
    alike = len({model.role for model in models if not model.flat}) == 1  # a scale is for one kind of thing
    edges = [judged([dict(number, amount=amount(number, model)) for number, model in zip(row, models) if number]) if alike else None for row in rows]
    return dict(kind="cards", models=each, colours=colours,
                numbers=[[first[name]["title"], first[name]["means"], lines, any(isinstance(number["value"], int) for number in row if number), name == "size"] for name, lines, row in zip(names, edges, rows)])


def sharp(models):
    """How many dots the two pictures of each have. The more there are, the fewer, so that a page of a thousand can still be sent to somebody."""
    return next(sides for most, *sides in DOTS if len(models) <= most)


def pictures(ask, models):
    """A large picture of each for when it's opened, and a small one."""
    out = {}
    for i, model in enumerate(models):
        shot = seen(model, seen_from(ask))
        left, foot, right, top = framed(model, seen_from(ask))
        shape = (right - left) / (top - foot)
        for name, side in zip("ls", sharp(models)):
            out[f"{name}{i}"] = shot, (round(side * min(1, shape)), round(side * min(1, 1 / shape)))
    return out


def briefly(model):
    """Who made it, in as few words as fit under a small picture."""
    return ", ".join(filter(None, [model.by, model.effort and (model.effort if "effort" in model.effort else f"{model.effort} effort"), model.took])) or model.note


def framed(model, view):
    """The box that holds the picture of it that's on the page anyway: left, foot, right, top, in metres."""
    left, foot, right, top = reaches(model, view)
    edge = 0 if model.flat else max(right - left, top - foot) * 0.015
    return tuple(round(value, 6) for value in (left - edge, foot - edge, right + edge, top + edge))


def seen(model, view):
    """That picture. A drawing is one by itself."""
    return model.file if model.flat else Shot(model.file, *aimed(model, view), framed(model, view), round(feel(model), 6))
