"""Pictures and films of a model with a whole world around it: in a background out of worlds, by the light of a set-up out of rigs, or both. Runs inside Blender.

The view comes first, then the place is built for it, and the lamps that are there for the model's sake come last. Neither library knows of the other, or of this."""
import importlib
from typing import NamedTuple

from joined import library
import rigs
from rigs.directing import Film
from scene import beside

from . import chance
from .reading import Opened
from .taking import Room


class Still(NamedTuple):
    """A film in which the camera stands where it is and the model does nothing by itself, since the place carries it. As much of it as a rigs.Film has that's asked for here."""

    frames: int
    seconds: float
    turns: tuple = ()
    beats: tuple = ()
    left: tuple = ()


class Staged(Room):
    """A model with whatever is built round it. The rigs get the model itself, with its bones, since those tell them where its face is and which way up it goes."""

    def __init__(self, model, quality="good", engine="auto"):
        super().__init__(model, quality, engine)
        self.scene.render.film_transparent = False
        self.others = []

    def take(self, shot, dots, path, among=(), others=()):
        """shot: a photo.Scene. among: what the rigs see of all the models it's held against, as files: see Works.rigged(). others: more models for the background, as (a name, a game file)."""
        wide, tall, samples = self.counted(dots)
        self.model.to_the_middle()
        self.model.hold(shot.clip, shot.at)
        self.bring(others)
        asked = {name: value for name, value in (("around", shot.around), ("up", shot.up)) if value is not None}
        asked.update(known(among))
        if not shot.world:
            rigs.plan([self.objects], shot.light, (wide, tall), **asked).set_up()
        elif shot.light is None or carries(shot.world):
            place = self.stand(shot.world, shot.box, wide, tall, samples, shot.hidden, around=shot.around, up=shot.up, lit=bool(shot.light))
        else:
            plan = rigs.plan([self.objects], shot.light, (wide, tall), place=library("worlds").about(shot.world)["view"], **asked)
            place = self.place(shot.world, shot.box, plan.eyes[:1], samples, shot.hidden)
            plan.set_up()
        if shot.world:
            self.scene.frame_set(round((place.best if shot.when is None else shot.when) * place.fps) % place.frames)
        self.draw(path, wide, tall, samples, None)

    def bring(self, others):
        """Has more models there for a background that does something with them."""
        self.others = [(name, *beside(file)) for name, file in others]

    def place(self, name, box, views, samples, hidden=True, seconds=None, fps=24, fine=True):
        """Builds a background round whatever stands at the middle of the scene, for these views of it, and has it drawn the way that suits it."""
        place = library("worlds").build(name, *box, views=views, loop=seconds, fps=fps, hidden=hidden, seed=chance.SEED, held=[self.model.whole], others=self.others)
        importlib.import_module("worlds.draw").ready(place, samples, {"gpu": None, "quick": "eevee", "cpu": "cpu"}[self.engine], fine=fine)
        if place.note:
            self.notes.append(place.note)
        return place

    def stand(self, name, box, wide, tall, samples, hidden, around=None, up=None, lit=False, **film):
        """The same with a camera that looks at it from its best side, or from so many degrees round and up, and no light but its own. lit: whether somebody asked for another."""
        view = library("worlds").best_view(name, *box, wide / tall, round=around, up=up)
        place, views = self.place(name, box, [view], samples, hidden, **film), importlib.import_module("worlds.view")
        self.scene.camera = views.camera(place, wide, tall, view)
        if up is not None and abs((kept := views.within(place.about["view"], up)) - up) > 0.5:
            self.notes.append(f"{name} is open to one side only, so it's seen from {kept:g} degrees up and not from {up:g}")
        if lit:
            self.notes.append(f"{name} carries the model about, out of reach of any lamp put up for it, so it keeps its own light")
        return place

    def plan(self, film):
        """What a film shows, as a rigs.Plan and its Film. Nothing of it is in the scene yet. Where the film has been planned before, by planned(), it stays as it was then."""
        about = library("worlds").about(film["world"]) if film["world"] else None
        if about and about.get("carries"):
            seconds = film["seconds"] or about["seconds"]
            return None, Still(max(2, round(seconds * film["fps"])), seconds)
        self.model.to_the_middle()
        wide, tall, _ = self.counted(film["dots"])
        plan = rigs.plan([self.objects], film["light"], (wide, tall), place=about["view"] if about else False, **known(film["among"]))
        return plan, Film.of(film["laid"]) if film.get("laid") else plan.film(film["seconds"] or about and about["seconds"], film["fps"], film["clip"])

    def film(self, film):
        """Lays a film out over the frames of the scene, from 0 on: the camera, the light, what the model does and what goes on in the background. All of it is back where it began
        after the last one."""
        plan, laid = self.plan(film)
        if plan is None:
            self.model.to_the_middle()
            self.model.hold()
            box, (wide, tall, samples) = (self.model.points().min(0), self.model.points().max(0)), self.counted(film["dots"])
            self.bring(film.get("others", ()))
            self.stand(film["world"], box, wide, tall, samples, film["hidden"], lit=bool(film["light"]), seconds=laid.seconds, fps=film["fps"], fine=False)
            return
        if film["world"]:
            self.bring(film.get("others", ()))
            self.place(film["world"], laid.box, [*plan.eyes, *laid.eyes[::12]], self.counted(film["dots"])[2], film["hidden"], laid.seconds, film["fps"], fine=False)
        plan.set_up().film(laid, start=0)


def carries(world):
    """Whether that background moves the model by itself."""
    return bool(library("worlds").about(world).get("carries"))


def known(files):
    """What the rigs see of several models, as they take it, or nothing where there's only one."""
    return dict(among=[rigs.kept(one) for one in files]) if len(files) > 1 else {}


def planned(files, film):
    """What a film comes to, before any of it is drawn: how many pictures it has, how many seconds it takes, what the model does in it, which moments show most, each with why it's in there
    and its first, last and best picture, counted from 1, and what was left out. laid: all of it, for whoever takes its pictures."""
    _, laid = Staged(Opened(files[0])).plan(film)
    return dict(frames=laid.frames, seconds=laid.seconds, turns=[list(turn) for turn in laid.turns], beats=[list(beat) for beat in laid.beats or evenly(laid.frames)], left=[list(one) for one in laid.left],
                laid=laid.plain() if isinstance(laid, Film) else None)


def evenly(frames, many=24):
    """Moments of a film that has none of its own to show."""
    step = frames / many
    return [("", "", round(i * step) + 1, round((i + 1) * step), round((i + 0.5) * step) + 1) for i in range(many)]
