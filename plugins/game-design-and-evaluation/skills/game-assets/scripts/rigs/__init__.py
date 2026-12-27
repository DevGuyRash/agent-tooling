"""Sets up how a model is looked at: the camera, the light and the movement.

    import rigs

    rigs.SETUPS                                        every set-up by name, what it shows or finds, and when it helps
    made = rigs.set_up(models, shape=(1600, 1000))     told nothing, one that suits what's in front of it
    made = rigs.set_up(models, "raking")               told a name, exactly that one
    made = rigs.set_up(models, "hero", light="neon", around=-40, lens=35)      or that one with something changed

    made.why                                           what it chose and why, in words
    for view in made.views: made.look(view); rigs.take()     a picture of every view it has, or an error that says why there is none
    rigs.broken(path)                                  what's wrong with a picture that was taken some other way, or "" where it's whole
    made.film(seconds=20, fps=30)                      a loop of that length, as keyframes. scene.frame_set() and take() for each picture of it notice where
                                                       one is spoilt. Rendering the animation in one go doesn't
    made.remove()                                      the scene as it was, which `with rigs.set_up(...) as made:` does by itself

Each model is a list of Blender objects, or what read() made of one. It stands on the floor in true metres with its front toward -Y.

Two set-ups find their own way through a model, whatever it is, and say why they go where they go. One is to judge it by and one to enjoy:

    film = rigs.plan(models, "inspection").film()      always the same way for the same model. rigs.plan(models, "cinematic") is the other
    film.beats                                         every stretch of it as (name, why, first, last, best), with its pictures counted from 1. Whoever
                                                       judges from pictures needs the best one of each and no others
    film.left                                          the places it left out, as (name, why it would have been worth it, why it isn't there)
    rigs.plan(models, "inspection", visit=["left hand", (0.1, -0.2, 1.4)], skip=["seam"], most=8, clips=["Walk"])     and nearly everything about it can be
                                                       told, as rigs.Told lists it. Whatever isn't is still found

Versions of one model are only worth comparing if they are shown alike, so one choice is made for all of them:

    known = [rigs.read(objects, name) for each]        one file after the other. films=True where they will be filmed. keep() puts that
                                                       into a file, and kept() gives it back
    rigs.plan(objects, name, among=known)              with the objects of the one that is open now. All of them get the same camera, light, backdrop,
                                                       strength and length

A place is built round the views of the models that will stand in it, so those are worked out first and the lamps come last:

    plan = rigs.plan(models, "hero", shape, place=dict(arc=140, lens=32, up=4, fill=0.55, low=0.05, left=0))     what the place has room for: how many
                                                       degrees a camera may go round, its lens, its height, how much of the picture the model fills, and how
                                                       far the picture is slid up and to the right, so that the model stands low in it or to its left. It's
                                                       slid as far as nothing of the model is cut off, and every eye says so in its shift
    film = plan.film(seconds=20, fps=24)               for a film, which may last a little longer or less where a model moves by itself
    plan.box, plan.eyes  or  film.box, film.eyes, film.seconds      what the place has to leave free, and for how long
    made = plan.set_up(); made.film(film)              once the place stands there. It gets no other room, and lamps that light the models alone

For a page that lays models out itself there is the light alone, round a model that stays where it is:

    cut = rigs.cut_out(low, high, objects)             its corners and what it's made of
    cut.aim(around, up, (left, foot, right, top), far) what the picture holds, on the plane through the middle of its floor that faces the camera
    cut.lie("shade")                                   what it stands on: none, unseen, alone, bare, shade or mirror
    cut.only("sky", 0)                                 some of its lamps by themselves, by name or place, and without any all of them again
    rigs.ready(objects)                                for pictures taken without any of these: leaves out what a game leaves out, ink outlines above all
    rigs.SIDES, rigs.side(model)                       the angles that sides are looked at from, and the one that shows this model best

And for a film of its own, which of a model's movements play, in what order and how often:

    has = rigs.movements(objects)                      in Blender, and plain enough to keep
    turns = rigs.programme(has, 20)                    anywhere. rigs.seconds(turns) is how long that takes
    rigs.play(objects, turns, 1, frames)               in Blender again, over the frames of the scene

Listing the names and programme() need only Python. The rest runs in Blender 4.5 or newer.
"""
from __future__ import annotations

from .repertoire import Movement, programme, seconds
from .setups import CAMERAS, GROUNDS, LIGHTS, MOVES, SETUPS, SIDES, Told

__all__ = [
    "CAMERAS", "GROUNDS", "LIGHTS", "MOVES", "SETUPS", "SIDES", "Movement", "Told", "broken", "colour_of", "cut_out", "keep", "kept", "movements", "plan", "play", "programme", "read", "ready", "seconds", "set_up",
    "side", "take",
]


def read(objects=None, name="", films=False):
    """What a model is like, as far as looking at it goes. Worth keeping where the same one is set up more than once: see keep().
    films: whether to find out as well what its movements do to it, which films need and which takes longer. It's read then as its calmest one begins."""
    from . import reading

    return reading.read(objects, name, films)


def colour_of(material):
    """About what colour a material has on the whole, as amounts of light, also where nodes mix it in a way that no file can say."""
    from .reading import colour_of

    return colour_of(material)


def keep(model, path):
    """Put what read() gave of a model, with films=True, into a file. That holds numbers and words, and nothing that could be run."""
    from .keeping import keep

    keep(model, path)


def kept(path):
    """What keep() has put into a file. Raises a ValueError where it's anything else, since such a file can come from somebody else."""
    from .keeping import kept

    return kept(path)


def ready(objects=None):
    """Leave out of every picture what a game leaves out: the backs of one-sided surfaces, and the shade of an ink outline that is drawn as a shell round a
    model. Without this a cartoon in its outline comes out black. All that puts a set-up into the scene does it by itself and undoes it again. Here it
    stays, and doing it twice does no harm. objects: the models, or everything that shows."""
    from .coats import as_in_a_game

    as_in_a_game(objects)


def take(work=None, sure=True, few=None):
    """Render what is set up, and see to it that a picture came of it. Blender goes on without a word that a program could hear when a graphics card is full,
    and hands over a black or a grainy one, or it stops with an error. This tries again on the processor and says so in what it gives back, or raises a
    RuntimeError that says why not.
    With Eevee it can even leave out a part of the model without saying anything, so there a small second look has to show the same. Only what is missing
    from every take alike goes unnoticed. sure: whether to take that look, which costs about as long as the scene takes to load onto the card.
    work: what renders, if that isn't bpy.ops.render.render(write_still=True). few: how many samples the processor is to take then, instead of as many as a
    graphics card would."""
    from .taking import take

    return take(work, sure, few)


def broken(path):
    """What is wrong with a picture in a file, or "" where it's whole: there is none, it can't be read or it's black all over. take() finds that out by
    itself, and also what it takes to see grain for what it is, namely what Blender says. This is for pictures that were taken some other way."""
    from .taking import broken

    return broken(path)


def plan(models=None, name="", shape=(1600, 1000), among=None, **changes):
    """Work a set-up out without putting anything into the scene. No name finds one that suits the models.
    models: one, or several for one picture of them all, each a list of objects or what read() gave. Everything in the scene unless told.
    among: what read() gave of every version of the model that it will be compared with, itself included. All of them get the same then.
    changes: another camera, light, move or ground by name, a ground as "#101418", numbers for the view: around, up, lens, room, height, and for a set-up
    that finds its own way whatever Told lists.
    place: what a place that will stand round them has room for, or False where what stands round them is none."""
    from .directing import Plan

    return Plan(models, name, shape, among=among, **changes)


def set_up(models=None, name="", shape=(1600, 1000), gain=None, **changes):
    """Work a set-up out as plan() does, put it into the open scene and give the thing to look through.
    gain: how strong its lights are, as another set-up's gains say, so that two models can be compared in the same light."""
    return plan(models, name, shape, **changes).set_up(gain)


def side(*models):
    """The one angle that shows these best, as degrees round from the front toward their left and degrees up. Each counts for itself, so versions of
    one model that are looked at from there can be compared."""
    from . import choosing, directing

    return choosing.best([directing.as_one(model) for model in models])


def cut_out(low, high, objects=(), light="house", shape=(1600, 1000)):
    """Light round a model that stays where it is, with nothing of that to be seen, for pictures cut out for a page. Gives a thing with aim(around, up,
    frame, far) for the camera, lie(floor) for what it stands on and remove(). low, high: the model's corners."""
    from .directing import CutOut

    return CutOut(low, high, objects, light, shape)


def movements(objects, rate=None):
    """The movements that objects bring along, as (name, seconds, whether it ends as it began), which is what programme() needs to know of them."""
    from . import playing

    return playing.movements(objects, rate)


def play(objects, turns, start, frames):
    """Lay out what programme() gave over so many frames of the scene, from this one on. Every frame then shows the model as it is there. Gives a thing
    with stop(), which puts everything back."""
    from .playing import Playing

    return Playing(objects, turns, start, frames)
