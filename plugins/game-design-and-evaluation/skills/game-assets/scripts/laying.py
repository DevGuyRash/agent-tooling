"""Lays out a page: puts its parts one under the other, and says which pictures it takes and how large. Plain Python."""
from pathlib import Path

from asking import MANY, PAGES
from chapters import Phase, chapters, lacking
import facts
from facts.say import listing
from figures import ALL, every, growing
from figures.alone import others
from figures.cover import title
from figures.kit import HERO, feel
import joined
import looks
import own
from paper import Box, Page, Words
from photo import Art, Scene, Shade, Shot, bounds, coats
import rigs
from typed import hint

FOOT, NEAR = 96, 60
FULL = 1.3  # how much taller than a window with its bars the whole screen can be, all of which a short page fills with its ground
FLAT = "it takes a 3D file, and these are pictures"
TAKEN = Shot, Shade, Scene, Art  # pictures that have to be made first


class Cannot(ValueError):
    """A part that was asked for by name and has nothing to show."""


INSTEAD = {"ring": "around"}  # a part of the usual page: one that tells the same, which whoever sets that one's options gets in its place


def brings(ask, asked):
    """The names of the parts that a ready-made page has, or just the one that was asked for by its own. How many models there are, and whether they're versions of one thing, settles
    what a page has to tell, and compare/ knows that for several. A look settles how it's told: in which order for one model, and with what parts of its own among the others."""
    if asked != "page":
        return PAGES.get(asked, (asked,))
    ways = joined.library("compare") if len(ask.models) > 1 else None
    close = ("near",) * bool(ask.near)  # what somebody named comes right after the first of the page
    told, own = ways.page(ask) if ways else tuple(INSTEAD[name] if INSTEAD.get(name) in ask.chosen else name for name in PAGES["page"]), looks.known().get(ask.look, {}).get("parts", ())
    if len(ask.models) > MANY:
        return told[:1] + close + told[1:]
    some = [*told, *(name for name in own if name not in PAGES["page"])] if ways else [*own, *told]
    some = sorted(dict.fromkeys(some), key=lambda name: name == "numbers")  # those come last
    return *some[:1], *close, *some[1:]


def there(ask):
    """Every part that this page could have, by its name. Says so where somebody named one that isn't among them, which nobody has to read a model for."""
    figures = every(ask.look)
    for name in ask.parts:
        if name not in figures and name not in PAGES:
            raise Cannot(f"no page and no part is called {name!r}.{hint(name, [*PAGES, *figures])} Pages: {', '.join(PAGES)}. Parts: {', '.join(figures)}. {own.MISSED}")
    return figures


def parts(ask):
    """The parts of the page that were asked for, by name. Those that a ready-made page brings are left out where they've nothing to show."""
    figures, out = there(ask), []
    for asked in ask.parts:
        for name in brings(ask, asked):
            models = shown(figures[name], ask)
            why = (figures[name].needs(ask, models) if figures[name].needs else "") if models else FLAT
            if why and asked not in PAGES:
                raise Cannot(f"{name}: {why}")
            if not why and name not in [one.name for one, _ in out]:
                out.append((figures[name], models))
    names = {one.name for one, _ in out}
    named = ask.chosen
    out = [(one, models) for one, models in out if one.name in named or covered(ask).get(one.name) not in names]
    if not out and not ask.stages:
        raise Cannot("nothing on that page has anything to show for these files")
    return out


def covered(ask):
    """What the look of a page tells in its own way, as {a part that every look has: the part of this look that says the same}. A page tells each thing once."""
    return looks.known().get(ask.look, {}).get("covers", {})


def reads(ask, some=None):
    """What has to be read of each model for the parts of a page. some: those parts, or else the ones it could have, as far as that's known before anything is read."""
    if some is None:
        names = {name for asked in ask.parts for name in (*looks.known().get(ask.look, {}).get("parts", ()) * (asked == "page"), *PAGES.get(asked, (asked,)))}
        if "page" in ask.parts and len(ask.models) == 2 and joined.library("compare"):
            names.add("halves")  # they may turn out to be versions of one thing, and reading them again would take longer than what that part has read
        some = [figure for name, figure in every(ask.look).items() if name in names or not figure.alone and set(figure.stages) & set(ask.stages)]
    if ask.near or ask.naming:
        some = [*some, every()["near"]]
    more = {"photo.stages:pieces" for skin in ask.skins if coats.parted(skin)[0] == "apart"} | ({"photo.stages:painted"} if ask.single else set())
    return sorted({one for figure in some for one in figure.reads} | more)


def left_out(ask):
    """The parts of a ready-made page that these files have nothing for, each with why, so that whoever asked can give what it takes."""
    figures = every(ask.look)
    for name in dict.fromkeys(name for asked in ask.parts if asked in PAGES for name in brings(ask, asked)):
        models = shown(figures[name], ask)
        if why := (figures[name].needs(ask, models) if figures[name].needs and models else "" if models else FLAT):
            yield name, why
    if "page" in ask.parts and len(ask.models) > 1 and (ways := joined.library("compare")) and hasattr(ways, "left_out"):  # and what more of them don't get than a few
        yield from ways.left_out(ask)


def shown(figure, ask):
    """The models a part can show. Only some can do something with a flat picture."""
    return ask.models if figure.flat else [model for model in ask.models if not model.flat]


def counted(ask):
    """The names of the numbers that the parts of a page show, where nobody named any, and of somebody's own that are to be seen first. What isn't shown isn't worked out, since that can take minutes."""
    figures = every(ask.look)
    named = {number for asked in ask.parts for name in brings(ask, asked) if name in figures for number in figures[name].numbers}
    named |= set(own.numbers(first=True) if named else ())
    return ask.names if ALL in named else [name for name in facts.FACTS if name in {*named, "size", "triangles"}]


def wears(ask):
    """The look of the page: one by its name, one on a colour of somebody's own, or the one that sets these models off best."""
    if ask.look == looks.AUTO:
        palettes = [[tuple(pair) for pair in model.told["colours"]] for model in ask.models if not model.flat]
        return looks.dress(palettes, ask.letters, ask.title) if palettes else looks.named("night", ask.letters)
    if ask.look.startswith("#"):
        return looks.plain(ask.look, ask.letters)
    return looks.named(ask.look, ask.letters)


class Opening(Box):
    """What a page begins with that has no cover: what it shows, and who made it."""

    def __init__(self, ask):
        self.title, self.says = ask.title, ask.models[0].credit if len(ask.models) == 1 else ""

    def tall(self, page, wide):
        return 176 if wide > 1000 else 130

    def put(self, page, x, y, wide):
        size = min(118 if wide > 1000 else 88, page.style("name").size)
        foot = y + self.tall(page, wide) - 34
        whole = Words(self.title, "name", most=1, size=size).lines(page, wide)[0][0]
        across = page.words(whole, x, foot, "name", size=size, tag="h1", z=2)
        if self.says and wide - across > 480:
            page.words(Words(self.says, "note", most=1).lines(page, wide - across - 60)[0][0], x + wide, foot, "note", align="right")


class Flow:
    """Puts one thing under the other down a page, with room between them."""

    def __init__(self, ask, page):
        self.ask, self.page, self.told, self.y, self.flush = ask, page, ask.of("page"), 0, False

    def put(self, box, name="", edge=False, between=None):
        """name: what this part of the page is called. edge: whether it reaches the edges of the page. between: how far under the last one it begins, where that's not as usual."""
        page, banded, between = self.page, type(box).__name__ == "Band", self.told.between if between is None else between
        left = 0 if edge else round(self.told.margin * page.wide / 1600)
        wide = page.wide - 2 * left
        self.y += 0 if edge or not self.y else between * 0.7 if banded else between
        page.part = name
        box.put(page, left, self.y, wide)
        page.part = ""
        tall = box.tall(page, wide)
        if name:
            page.area(name, left, self.y, wide, tall)
        self.y, self.flush = self.y + tall, edge or banded


def every_part(ask):
    """Each part of the page with the models it's to show, those of the stages too, for whoever has to get something ready for them first."""
    return [*parts(ask), *((figure, chapter.models) for chapter in chapters(ask) for figure in chapter.figures)]


def lay(ask):
    """The page with everything on it but its pictures, which are still named by what they show."""
    page = ask.paper = Page(ask.wide, wears(ask))
    flow, some, phase = Flow(ask, page), parts(ask), None
    if not some or some[0][0].name != "cover" and not some[0][0].edge:
        flow.put(Opening(ask))
    for figure, models in some:
        flow.put(figure.draw(ask, ask.brief(models) if figure.name == "numbers" else models), figure.name, figure.edge, 26 if flow.y and len(page.areas) == 0 else None)
    told = chapters(ask)
    phases = list(dict.fromkeys(facts.PHASE[chapter.stage] for chapter in told))
    for chapter in told:
        begins = len(phases) > 1 and facts.PHASE[chapter.stage] != phase
        phase = facts.PHASE[chapter.stage]
        if begins:
            flow.put(Phase(phase))
        flow.put(chapter, chapter.stage, between=0 if begins else 64)
    if ask.lacking and len(ask.stages) > 1:
        flow.put(lacking(ask))
    if ask.parts != ["photo"] and (says := elsewhere(ask)):
        flow.put(Words(says, "note", most=8), between=44)
    page.tall = max(flow.y + (0 if flow.flush else FOOT), ask.window * FULL * ask.wide)
    page.ground(0, 0, ask.wide, page.tall, page.wears.ground)
    page.legible()
    return page


def elsewhere(ask):
    """What the models on a page have from outside their own folders, what they name there and didn't get, and what they're shown without. Whoever passes the page on should know, since either may be somebody's own. Only the names of
    those files are told, because the folders they're in are nobody's business either."""
    says = []
    for model in [model for model in ask.models if not model.flat]:
        for which, one, many in ("borrowed", "comes from outside the model's folder and can be seen here", "come from outside the model's folder and can be seen here"), \
                                ("strangers", "isn't shown, since only pictures from the model's own folder are", "aren't shown, since only pictures from the model's own folder are"):
            if names := list(dict.fromkeys(Path(name).name for name in model.told.get(which, ()))):
                whose = f"{model.name}: " if len(ask.models) > 1 else ""
                says.append(f"{whose}{listing(names, 4)} {one if len(names) == 1 else many}.")
        if names := model.told.get("guessed"):
            says.append(f"{model.name} is shown without {listing(names, 4)}, which {'looks' if len(names) == 1 else 'look'} like what it was photographed on.")
    return " ".join(says)


def sheets(page, most):
    """Where to cut a page so that no piece of it is taller than most, in units: between things and never through one. Gives the pieces from top to foot."""
    heads = [mark.box()[3] for mark in page.marks if mark.kind == "words" and mark.tag.startswith("h")]
    words, pictures = ([mark.box() for mark in page.marks if mark.kind == kind] for kind in ("words", "picture"))
    under = [box[1] for box in words if any(0 <= box[1] - other[3] < NEAR and other[0] < (box[0] + box[2]) / 2 < other[2] for other in pictures)]  # where what's written under a picture begins

    def free(counts):
        """The stretches where nothing lies that counts, and whether that's right under a heading or between a picture and its words."""
        out, foot = [], 0.0
        for top, low in sorted(mark.box()[1::2] for mark in page.marks if counts(mark)):
            if top > foot:
                out.append((foot, top, any(foot - NEAR < head <= foot + 1 for head in heads) or any(abs(top - begins) < 1 for begins in under)))
            foot = max(foot, low)
        return out

    things = lambda mark: mark.kind != "ground" and mark.z not in (0, -10)
    between, within = free(lambda mark: things(mark) or mark.kind == "ground" and mark.y > 0), free(things)  # with a sheet that has a ground of its own as one thing, and without
    sheet = {edge for mark in page.marks if mark.kind == "ground" for edge in mark.box()[1::2]}
    said, cuts = free(lambda mark: mark.kind == "words" and mark.z not in (0, -1, -10)), [0.0]
    while page.tall - cuts[-1] > most:
        last = cuts[-1] + most
        tries = (between, 0.35), (within, 0.35), (between, 0.02), (within, 0.02), (said, 0.02)  # rather inside a sheet of its own than a short piece, rather that than through a picture, and never through words
        fits = next(filter(None, ([(top, min(low, last), headed) for top, low, headed in some if cuts[-1] < top < last and min(low, last) > cuts[-1] + most * least] for some, least in tries)), [])
        fits = [one for one in fits if not one[2]] or fits  # a heading stays with what it's over, and a picture with its words, if there's any other place
        # The edge of a sheet of its own is the best place, then a wide gap rather than a narrow one. The last of those leaves the fewest pieces.
        widest = max((low - top for top, low, _ in fits), default=0)
        wide = [edge for top, low, _ in fits for edge in (top, low) if edge in sheet] or [(top + low) / 2 for top, low, _ in fits if low - top >= 0.6 * widest]
        cuts.append(max(wide) if wide else last)
    return list(zip(cuts, [*cuts[1:], page.tall]))


def wanted(pages, scale, more=()):
    """Which pictures of models some pages take, each once and as large as it's shown anywhere, as {what it shows: how many dots}. more: others, as (what it shows, dots)."""
    many = {}
    for source, size in [*((mark.source, dots(mark, scale)) for page in pages for mark in page.marks if mark.kind == "picture"), *more]:
        many[source] = max(many.get(source, (0, 0)), size)
    return many


def taken(many, works):
    """Has those taken that aren't there yet. Gives back {what it shows: its file}, for pictures that were files from the start as well."""
    places = works.take({(source, size) for source, size in many.items() if isinstance(source, TAKEN)})
    return {source: str(places.get((source, size), source)) for source, size in many.items()}


def dots(mark, scale):
    return max(1, round(mark.wide * scale)), max(1, round(mark.tall * scale))


def filled(marks, files):
    """The same marks with a file in place of every picture that had to be taken."""
    return [mark.but(source=files[mark.source]) if mark.kind == "picture" else mark for mark in marks]


# --- a film ------------------------------------------------------------------------------------------------------------------------------


def film(ask, model, seconds, fps, wide, works):
    """What a film shows, how long it takes and how many pictures that is. The model turns in front of its name on the page's own ground. In a background, or by the light of a set-up, the
    camera moves the way that belongs to it. Either way the model does what it can do by itself, and all of it is back where it began at the end. Where stages of making it were asked for,
    it comes about from the first blocks on."""
    if ask.stages:
        return growing.planned(ask, model, lambda: Page(ask.wide, wears(ask)), [*(lamp.name for lamp in rigs.LIGHTS["house"].lamps), "sky"], seconds, fps, wide)
    clip = next((clip["name"] for clip in model.clips if clip["name"].lower() in ask.clips), None)
    tall = round(wide / (ask.shape or 16 / 9)) // 2 * 2
    told = dict(model=model.file, fps=fps, dots=[wide, tall])
    if ask.worlds or ask.light:
        world = ask.worlds[0] if ask.worlds else ""
        told.update(world=world, light=ask.light.replace("auto", ""), clip=clip, seconds=seconds, hidden=ask.hidden, among=works.rigged(ask.among))
        return {**told, "others": others(ask, model, world), **works.call("photo.scenes:planned", [model.file], dict(film=told))}
    turns = rigs.programme(model.told["plays"], seconds or 12, clip)
    long = rigs.seconds(turns) if turns else seconds or 12
    frames = max(2, round(long * fps))
    around, up = ask.view or HERO
    page = ask.paper = Page(ask.wide, wears(ask))
    scale = wide / page.wide
    page.tall, far = tall / scale, feel(model)
    points = [point for name in {turn.name for turn in turns} for point in reached(model, name)] or model.outline
    round_ = [bounds(points, angle, up, far) for angle in range(0, 360, 15)]  # it has to fit at every moment of its turn
    side, foot, top = max(max(-left, right) for left, _, right, _ in round_), min(box[1] for box in round_), max(box[3] for box in round_)
    unit = min(page.wide * 0.66 / (2 * side), page.tall * 0.68 / (top - foot))
    floor, middle = page.tall * 0.90 + foot * unit, page.wide / 2
    title(page, model, 0, 0, page.wide, ask.title, around, up, far, unit, middle, floor)
    page.ground(0, 0, page.wide, page.tall, page.wears.ground)
    dots_ = lambda box: [round((middle + box[0] * unit) * scale), round((floor - box[3] * unit) * scale), round((box[2] - box[0]) * unit * scale), round((box[3] - box[1]) * unit * scale)]
    edge, reach = side * 0.03, side * 1.1
    frame, shade = (-side - edge, foot - edge, side + edge, top + edge), (-side - reach, foot - reach * 0.6, side + reach, foot + max(side * 0.9, (top - foot) * 0.5))
    return dict(told, frames=frames, seconds=frames / fps, turns=[list(turn) for turn in turns], around=around, up=up, far=far, frame=frame, shade_frame=shade, place=dots_(frame),
                shade=dots_(shade), page=[page.wide, page.tall], scale=scale, rounds=max(1, round(long / 14)), marks=[vars(mark) for mark in page.marks])


def reached(model, name):
    """The outermost points of a model through one of its movements, or through all of them where nobody knows which that is."""
    known = {clip["name"]: clip["outline"] for clip in model.clips}
    return known.get(name) or [point for outline in known.values() for point in outline]
