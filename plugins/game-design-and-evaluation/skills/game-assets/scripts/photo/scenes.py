"""Pictures and films of a model with a whole world around it: in a background out of worlds, by the light of a set-up out of rigs, or both. Runs inside Blender.

The view comes first, then the place is built for it, and the lamps that are there for the model's sake come last. Neither library knows of the other, or of this."""
import importlib

from joined import library
import rigs

from . import chance
from .reading import Opened
from .taking import Room


class Staged(Room):
    """A model with whatever is built round it. The rigs get the model itself, with its bones, since those tell them where its face is and which way up it goes."""

    def __init__(self, model, quality="good", engine="auto"):
        super().__init__(model, quality, engine)
        self.scene.render.film_transparent = False

    def take(self, shot, dots, path, among=()):
        """shot: a photo.Scene. among: what the rigs see of all the models it's held against, as files: see Works.rigged()."""
        wide, tall, samples = self.counted(dots)
        self.model.to_the_middle()
        self.model.hold(shot.clip, shot.at)
        asked = {name: value for name, value in (("around", shot.around), ("up", shot.up)) if value is not None}
        asked.update(known(among))
        if not shot.world:
            rigs.plan([self.objects], shot.light, (wide, tall), **asked).set_up()
        elif shot.light is None:
            worlds = library("worlds")
            view = worlds.best_view(shot.world, *shot.box, wide / tall, round=shot.around, up=shot.up)
            place = self.place(shot.world, shot.box, [view], samples, shot.hidden)
            self.scene.camera = importlib.import_module("worlds.view").camera(place, wide, tall, view)
        else:
            plan = rigs.plan([self.objects], shot.light, (wide, tall), place=library("worlds").about(shot.world)["view"], **asked)
            place = self.place(shot.world, shot.box, plan.eyes[:1], samples, shot.hidden)
            plan.set_up()
        if shot.world:
            self.scene.frame_set(round((place.best if shot.when is None else shot.when) * place.fps) % place.frames)
        self.draw(path, wide, tall, samples, None)

    def place(self, name, box, views, samples, hidden=True, seconds=None, fps=24, fine=True):
        """Builds a background round whatever stands at the middle of the scene, for these views of it, and has it drawn the way that suits it."""
        place = library("worlds").build(name, *box, views=views, loop=seconds, fps=fps, hidden=hidden, seed=chance.SEED)
        importlib.import_module("worlds.draw").ready(place, samples, {"gpu": None, "quick": "eevee", "cpu": "cycles"}[self.engine], fine=fine)
        return place

    def plan(self, film):
        """What a film shows, as a rigs.Plan and its Film. Nothing of it is in the scene yet."""
        self.model.to_the_middle()
        about = library("worlds").about(film["world"]) if film["world"] else None
        wide, tall, _ = self.counted(film["dots"])
        plan = rigs.plan([self.objects], film["light"], (wide, tall), place=about["view"] if about else False, **known(film["among"]))
        return plan, plan.film(film["seconds"] or about and about["seconds"], film["fps"], film["clip"])

    def film(self, film):
        """Lays a film out over the frames of the scene, from 0 on: the camera, the light, what the model does and what goes on in the background. All of it is back where it began
        after the last one."""
        plan, laid = self.plan(film)
        if film["world"]:
            self.place(film["world"], laid.box, [*plan.eyes, *laid.eyes[::12]], self.counted(film["dots"])[2], film["hidden"], laid.seconds, film["fps"], fine=False)
        plan.set_up().film(laid, start=0)


def known(files):
    """What the rigs see of several models, as they take it, or nothing where there's only one."""
    return dict(among=[rigs.kept(one) for one in files]) if len(files) > 1 else {}


def planned(files, film):
    """What a film comes to, before any of it is drawn: how many pictures it has, how many seconds it takes, what the model does in it, which moments show most, each with why it's in there
    and its first, last and best picture, counted from 1, and what was left out."""
    _, laid = Staged(Opened(files[0])).plan(film)
    return dict(frames=laid.frames, seconds=laid.seconds, turns=[list(turn) for turn in laid.turns], beats=[list(beat) for beat in laid.beats or evenly(laid.frames)], left=[list(one) for one in laid.left])


def evenly(frames, many=24):
    """Moments of a film that has none of its own to show."""
    step = frames / many
    return [("", "", round(i * step) + 1, round((i + 1) * step), round((i + 0.5) * step) + 1) for i in range(many)]
