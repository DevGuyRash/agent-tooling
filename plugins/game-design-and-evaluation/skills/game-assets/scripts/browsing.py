"""A page for a browser: the same marks as the picture of it, laid out once for a wide window and once for a phone's, with the models themselves in it. Plain Python."""
import json
from pathlib import Path

import asking
import laying
from paper import web
from photo.carrying import Carried, carried

MOST = 8  # how many models a browser is given to turn
SHARP = 1.5  # how many dots a picture has for each unit in a browser, whatever the screen


def for_browser(ask, works, out, made="", tell=print):
    """Writes the page for a browser, laid out once for a wide window and once for a phone's, which shows the same pictures smaller. Gives back what to say about it."""
    pages = []
    for ask.wide, ask.window in asking.WINDOWS:
        pages.append(laying.lay(ask))
    ask.wide, ask.window, ask.paper = pages[0].wide, 0.0, pages[0]
    answers = {figure.name: figure.live(ask, models) for figure, models in laying.parts(ask) if figure.live}
    shown_ = laying.wanted(pages, SHARP)
    places = laying.taken(laying.wanted(pages, SHARP, [pair for live in answers.values() for pair in live.pictures.values()]), works)
    names, wants = {}, {}

    def pressed(source, size, soft=0.0, corner=0.0, fade=1.0, fill=True):
        """The id a picture has in the page. What's shown twice in the same way lies in it once."""
        want = dict(source=places[source], dots=size, soft=soft, corner=corner * SHARP, fade=fade, fill=fill)
        return wants.setdefault(json.dumps(want, sort_keys=True), f"i{len(wants)}")

    for one in pages:
        for mark in one.marks:
            if mark.kind == "picture":
                names[id(mark)] = pressed(mark.source, shown_[mark.source], mark.soft, mark.corner, mark.fade, mark.fill)
    told = {name: dict(told=live.told, pictures={key: pressed(*pair) for key, pair in live.pictures.items()},
                       places=[[area[side] for side in ("x", "y", "wide", "tall")] for one in pages for area in one.areas if area["name"] == name]) for name, live in answers.items()}
    files = works.press({name: json.loads(key) for key, name in wants.items()})
    held, scripts, rules = alive(ask, pages, works, told, tell)
    own = [Path(file) for file in dict.fromkeys(file for live in answers.values() for file in live.files)]
    text = lambda kind: [file.read_text(encoding="utf-8") for file in own if file.suffix == kind]
    web.write(out, ask.title, pages, (names, files), rules + "".join(text(".css")), [*scripts, *text(".js")], held, made, told)
    return f"{len(files)} pictures" + (f" and {len(held)} model{'s' * (len(held) != 1)} to turn" if held else "") + " in it, "


def alive(ask, pages, works, told, tell):
    """The models that can be turned in the page, and what turns them. One that a browser can't show truly keeps its picture. told: what the page's scripts are told, which gets what
    they have to know about these."""
    names, held, known = {}, {}, {}
    for mark in [mark for page in pages for mark in page.marks if mark.kind == "picture" and mark.live and mark.live["kind"] == "turn"]:
        file = mark.live["model"]
        if file not in names:
            names[file] = f"m{len(names)}"
            model = next(model for model in ask.models if model.file == file)
            came = carried(file, works) if len(names) <= MOST and ask.of("page").live else Carried()
            if came.why:
                tell(f"{model.name} can't be turned in the page, only looked at, because {came.why}. game.py makes a game file of it that can")
            if came.left:
                tell(f"{model.name} turns in the page as a lighter copy, with {came.left:,} of its {model.told['triangles']:,} triangles")
            if came.text:
                held[names[file]] = came.text
                known[names[file]] = dict(left=came.left, hull=flat(model.outline), hulls={clip["name"]: flat(model.outline_of(clip["name"])) for clip in model.clips},
                                          closes={clip["name"]: clip["closes"] for clip in model.clips}, **dict(foot=[0, 0, 0]) if came.middle else {})
        mark.live = dict(mark.live, model=names[file]) if names[file] in held else None
    if not held:
        return (), (), ""
    told["turning"] = dict(told=dict(light=works.call("photo.lamps:cut_out"), models=known), pictures={}, places=[])
    here = Path(__file__).resolve().parent / "photo"
    return list(held.items()), [(here / name).read_text(encoding="utf-8") for name in ("turn.js", "live.js")], (here / "live.css").read_text(encoding="utf-8")


def flat(points):
    return [round(value, 4) for point in points for value in point]
