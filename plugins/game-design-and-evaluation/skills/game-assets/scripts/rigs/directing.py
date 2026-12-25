"""A set-up worked out for the models in front of it, and then put into the scene to be looked through."""
from __future__ import annotations

from contextlib import contextmanager
from copy import copy
from dataclasses import dataclass, field
import math

import bpy
from mathutils import Matrix, Vector
import numpy as np

from . import choosing, framing, guided, moves, playing, reading, viewing
from .building import Rig
from .nodes import MARK
from .repertoire import Movement, Turn, programme, rank, seconds as lasts
from .setups import CAMERAS, GROUNDS, LIGHTS, MOVES, SETUPS, Ground, Told, View

PLACE = dict(arc=140, lens=32, fill=0.6)  # what a place is taken to have room for unless it says so itself
CLEAR = "clear"  # the ground of a picture that is cut out: only the model and the shade it throws are to be seen
STAGED = 110  # how many degrees a camera may go round where something stands behind the model that's made to be seen from the front


@dataclass
class Film:
    """A film worked out: where everything is in each of its pictures. It's only numbers, so it can be kept and laid over another version of the model."""

    track: moves.Track
    turns: list  # what the model does by itself meanwhile, as repertoire.Turn
    fps: float
    box: tuple  # the lowest and the highest corner of all that the models reach at any moment of it
    beats: list = field(default_factory=list)  # where it goes and why, as guided.Beat(name, why, first, last, best) with its pictures counted from 1
    left: list = field(default_factory=list)  # and what it left out, as (name, why it would have been worth it, why it isn't there)

    def plain(self):
        """All of it as plain values, so that another Blender takes the rest of the same film."""
        track = {name: value.tolist() if isinstance(value, np.ndarray) else value for name, value in vars(self.track).items()}
        return dict(track=track, turns=list(map(list, self.turns)), fps=self.fps, box=[corner.tolist() for corner in self.box], beats=list(map(list, self.beats)), left=list(map(list, self.left)))

    @classmethod
    def of(cls, plain):
        """The film that plain() gave this of."""
        track = {name: np.array(value) if isinstance(value, list) else value for name, value in plain["track"].items()}
        lists = dict(turns=[Turn(*turn) for turn in plain["turns"]], beats=[guided.Beat(*beat) for beat in plain["beats"]], left=list(map(tuple, plain["left"])))
        return cls(moves.Track(**{**track, "cuts": tuple(plain["track"]["cuts"])}), fps=plain["fps"], box=tuple(map(np.array, plain["box"])), **lists)

    @property
    def frames(self):
        return len(self.track)

    @property
    def seconds(self):
        return self.track.seconds

    @property
    def eyes(self):
        """Where the camera is in each picture, as Eye(at, turn, lens, far)."""
        return self.track.eyes


class Watched:
    """What a model does by itself in a film: where all of it reaches and where each part of it goes."""

    def __init__(self, model, turns, frames, rate):
        self.model, self.frames, self.steady = model, frames, max(1, round(0.45 * rate))  # the camera keeps calm where the model nods or shakes
        self.plays = {move.name: move for move in model.moves if move.name in {turn.name for turn in turns}}
        self.names, (self.which, self.far) = [turn.name for turn in turns], moves.through(turns, frames)
        tips = [model.tips, *(tips for move in self.plays.values() for tips in move.tips)]
        self.tips = model.tips if model.scenery else reading.outermost(np.concatenate(tips))  # somebody in scenery of his own has room to move in it

    def way(self, points):
        """How far some of the points that its movements tell of have gone on the whole, in every picture."""
        out, home = np.zeros((self.frames, 3)), self.model.points[self.model.few[points]].mean(0)
        for name, move in self.plays.items():
            gone, moments = move.spots[:, points].mean(1) - home, np.linspace(0, 1, len(move.spots))
            here = np.array([self.names[i] == name for i in self.which])
            for axis in range(3):
                out[here, axis] = np.interp(self.far[here], moments, gone[:, axis])
        return moves.smoothed(out, self.steady)

    def go_along(self, shot, floor):
        """Take a shot that's on a part of the model along with that, wherever it goes and whichever way it turns."""
        spot = next((spot for spot in (self.model.face, *choosing.parts(self.model)) if spot and spot.name == shot.part), None)
        points = np.flatnonzero(self.model.near(spot, self.model.few)) if spot else []
        if not len(points):
            return
        shot.follows, shot.swings = self.way(points), np.zeros((self.frames, 2))
        weight = self.model.area[self.model.few[points]]
        faced, way = reading.facing(self.model.normals[self.model.few[points]], weight), framing.toward(shot.around, shot.up)
        lowest = -90 if floor is None else np.degrees(np.arcsin(np.clip((floor + 0.02 * self.model.size - shot.aim[2]) / shot.eye.far, -1, 1)))
        for name, move in self.plays.items():
            told = []
            for facing in move.facing[:, points]:
                axis = np.cross(faced, now := reading.facing(facing.astype(float), weight))
                turned = way if np.linalg.norm(axis) < 0.05 else np.array(Matrix.Rotation(0.85 * np.arctan2(np.linalg.norm(axis), faced @ now), 3, axis.tolist())) @ way
                told.append([np.degrees(np.arctan2(turned[0], -turned[1])), np.clip(np.degrees(np.arcsin(np.clip(turned[2], -1, 1))), max(lowest, -25), 72)])
            told, here = np.array(told) - [shot.around, shot.up], np.array([self.names[i] == name for i in self.which])
            told[:, 0] = (told[:, 0] + 180) % 360 - 180
            told[:, 0] = np.degrees(np.unwrap(np.radians(told[:, 0])))
            for axis in range(2):
                shot.swings[here, axis] = np.interp(self.far[here], np.linspace(0, 1, len(told)), told[:, axis])
        shot.swings = moves.smoothed(shot.swings, 2 * self.steady)


class Versions:
    """The models that one choice is made for: a single one, or several versions that are to be shown alike. Each is read once."""

    def __init__(self, models, alike):
        self.models, self.alike, self.known = models, alike, {}

    def read(self, films=False):
        """All of them as one. films: as a film has to know them."""
        if films and films not in self.known and False in self.known and not any(map(self.moving, self.models)):
            self.known[False].moves = []  # what stands still is in a film as it was before
            self.known[films] = self.known[False]
        if films not in self.known:
            self.known[films] = reading.together([self._one(model, films) for model in self.models], alike=self.alike)
        return self.known[films]

    @staticmethod
    def moving(model):
        """Whether a model has any movement of its own."""
        return bool(model.moves if isinstance(model, reading.Model) and model.moves is not None else playing.movements(_objects(model)))

    def _one(self, model, films):
        if not isinstance(model, reading.Model):
            return reading.read(model, films=films)
        if films and model.moves is None:
            if not model.objects or not _alive(model.objects):
                raise ValueError(f"{model.name or 'a model'} was read without films=True, and what it was read from is gone")
            return reading.read(model.objects, model.name, films=True)
        return model


class Plan:
    """What rigs.plan() gives. Nothing of it is in the scene, so a place can still be built round it. set_up() puts it there."""

    def __init__(self, models=None, name="", shape=(1600, 1000), place=None, camera=None, light=None, move=None, ground=None, among=None, **changes):
        self.scene, self.shape = bpy.context.scene, tuple(shape)
        self.rate = self.scene.render.fps / self.scene.render.fps_base  # what the models' own movements are counted in
        self.shown = _listed(models)
        self.among = Versions(list(among), True) if among else Versions(self.shown, False)
        self.model = model = self._here(self.among.read())
        chosen, self.why = (_named(SETUPS, name, "set-up"), []) if name else choosing.suited(model)
        self.camera, self.move, wanted = camera or chosen.camera, move or chosen.move, light or chosen.light or choosing.suited(model)[0].light
        self.light = (wanted,) if isinstance(wanted, str) else tuple(wanted)
        self.asked = light is not None or name not in ("", "hero")  # whether this light was wanted for its own sake, and not only to see the model well
        self.guided = _named(MOVES, self.move, "movement").guided
        self.told = Told(**{change: changes.pop(change) for change in Told._fields if self.guided and change in changes})
        for change in changes:
            _named(("around", "up", "lens", *Told._fields) if self.guided else View._fields[1:], change, "way to change " + (name or "this set-up"))
        self.view = changes
        views = [one._replace(**changes) for one in _named(CAMERAS, self.camera, "camera")]
        self.wanted = [one for one in views if one.on in ("all", "feet", "face") or choosing.spot_of(one, model)] or [CAMERAS["best"][0]._replace(**changes)]
        if len(self.wanted) == 1 and "around" not in changes:
            self.wanted = [_broadside(self.wanted[0], model)]
        place = _stands_somewhere(self.scene, model) if place is None else place
        self.place = {**PLACE, **place} if isinstance(place, dict) else PLACE if place else {}
        self.stage = "place" if place else "clear" if ground == CLEAR else "room"
        self.hangs = not place and choosing.afloat(model)
        if self.hangs:
            laid = ", laid across the picture" if any(one.on == "all" and one.lean is None for one in self.wanted) else ""
            self.why = [*self.why, "it surely can't stand by itself, so it hangs in the air" + laid]
        lights, low = [_named(LIGHTS, one, "light") for one in self.light], float(model.low[2])
        self.floor, self.tips = 0.0 if place or 0 <= low < 0.35 * model.tall else low, model.tips  # it stands on zero, or hangs a little above it as a ghost does
        stand = 0 if place or model.scenery else choosing.raised(model, max(one.stand for one in lights))
        if stand:
            self.floor, self.tips = low - stand, np.concatenate([model.tips, choosing.stand(model, stand)])
        if self.stage == "room" and any(prop.kind == "balls" for one in lights for prop in one.props):
            around = choosing.best([model])[0] if self.wanted[0].around is None else self.wanted[0].around
            spots, reach = choosing.balls(model, around)
            self.tips = np.concatenate([self.tips, *(spot + reach * reading.around(12) for spot in spots)])
        self.shots = self._shots(self.wanted)
        if self.stage != "room":  # what's behind the model isn't ours, so nothing is lit to go with it
            lights = [one._replace(ground=Ground("#8c8c8c", "#8c8c8c")) for one in lights]
            ground = None
        self.lights = [choosing.balanced(one, model, self.shots[0].around, None if ground is None else _ground(ground, one)) for one in lights]
        self.gains = None  # how strong its lights are, where that has been settled for several versions

    def _here(self, model):
        """A model that stands for several versions, where the one stands that is shown, and with its objects."""
        if not self.among.alike:
            return model
        own = [ob for one in self.shown for ob in (one.objects if isinstance(one, reading.Model) else one or [])]
        if own and _alive(own):
            low, high = reading.corners(own)
            model = model.moved(np.array([*(low + high)[:2] / 2, low[2]]) - model.foot)
        model = copy(model)  # the others have it too
        model.objects = own
        return model

    def _shoot(self, view, swing=0.0, seen=None):
        """A view worked out for this model. In a place the whole of it is seen the way the place was made to be seen. seen: what the model does in a
        film, where it moves by itself."""
        slide = (0.0, 0.0)
        if self.place and view.on == "all":
            slide = self.place.get("left", 0.0), self.place.get("low", 0.0)
            free = (1 - self.place["fill"]) / 2
            view = view._replace(lens=view.lens and min(view.lens, self.place["lens"]) or self.place["lens"], room=max(view.room, free * 0.7))
            if view.up is None and view.height is None and view.rise is None and "up" in self.place:
                view = view._replace(up=self.place["up"])
        if seen is None:
            return choosing.shoot(view, self.model, self.shape, self.floor, swing, self.tips, self.hangs, slide)
        if view.on in ("all", "feet"):
            return choosing.shoot(view, self.model, self.shape, self.floor, swing, np.concatenate([self.tips, seen.tips]), self.hangs, slide)
        shot = choosing.shoot(view, seen.model, self.shape, self.floor, swing, hangs=self.hangs)
        seen.go_along(shot, self.floor)
        return shot

    def _shots(self, views, swing=0.0, seen=None):
        """All of a set-up's views worked out. Where each shows the whole of it, all of them do so at one scale."""
        shots = [self._shoot(view, swing, seen) for view in views]
        if len(views) > 1 and len({view.room for view in views}) == 1 and all(view.on == "all" and view.far is None for view in views):
            far = max(shot.eye.far for shot in shots)
            shots = [self._shoot(view._replace(far=far), swing, seen) for view in views]
        return shots

    @property
    def around(self):
        """How many degrees round from the model's front its first view stands."""
        return self.shots[0].around

    @property
    def up(self):
        """And how many up from the floor."""
        return self.shots[0].up

    @property
    def far(self):
        """And how many metres from the middle of what it looks at. Another model given all three can be compared with this one."""
        return self.shots[0].eye.far

    @property
    def views(self):
        """The pictures this set-up has, by name: every view, or its one view in every light it goes through."""
        return self.light if len(self.light) > 1 else [shot.name for shot in self.shots]

    @property
    def eyes(self):
        """Where the camera is in each of them, as Eye(at, turn, lens, far): in metres, with its right, its up and its way back as columns, and
        its lens in millimetres on a film 36 mm across the longer side of the picture."""
        return [self.track(i).eyes[0] for i in range(len(self.views))]

    @property
    def box(self):
        """The lowest and the highest corner of all the models, through all of these pictures. In a place a model turns where the camera has no room to."""
        return self._swept(self.model.tips, [self.track(i).model[0] for i in range(len(self.views))])

    def _swept(self, tips, angles):
        """The corners of the box that holds these points however far they have turned round the model's middle."""
        middle, turns = self.model.middle, np.radians(np.unique(np.round(np.asarray(angles) % 360 if self.place else [0.0])))
        x, y = (tips - middle)[:, :2].T
        across = np.stack([x * np.cos(turn) - y * np.sin(turn) for turn in turns]) + middle[0], np.stack([x * np.sin(turn) + y * np.cos(turn) for turn in turns]) + middle[1]
        return np.array([across[0].min(), across[1].min(), tips[:, 2].min()]), np.array([across[0].max(), across[1].max(), tips[:, 2].max()])

    def track(self, i):
        """Where everything is in one of its pictures. i: its place among views, or its name."""
        i = self.views.index(_named(self.views, i, "view")) if isinstance(i, str) else i
        many = len(self.light) > 1
        track = moves.held(self.shots[0 if many else i], 1, self._stage())
        if many:
            track.lights[0] = np.eye(len(self.light))[i]
        else:  # the lamps come along to every view, so that each is lit as well as the first
            track.lamps[0] = self.shots[i].around - self.shots[0].around
        return moves.turned_instead(track, self._stage(), self.shots[0].around)

    def _stage(self, seen=None):
        model = self.model
        some = model.points[:: max(1, len(model.points) // 4000)]
        lamps = tuple(lamp for light in self.lights for lamp in light.lamps)
        staged = 360 if self.place or not any(light.props or light.wall for light in self.lights) else STAGED
        arc = min(self.place.get("arc", 360), staged)
        return moves.Stage(some, model.middle, self.floor, lamps, len(self.lights), arc, staged, self.shape, lambda name: self._shoot(CAMERAS[name][0], seen=seen))

    @property
    def seconds(self):
        """How long its movement takes when nobody asks for a length."""
        made = MOVES[self.move]
        if made.guided:
            return self.film().seconds
        return made.seconds * max(len(self._stops()), len(self.light)) if made.each else made.seconds

    def _stops(self):
        """The views its movement goes through. A tour of parts sets out from the whole and comes back to it."""
        return [*CAMERAS["best"], *self.wanted] if self.move == "tour" and self.wanted[0].on != "all" else self.wanted

    def film(self, seconds=None, fps=None, clip=None):
        """The whole movement as a loop: the picture after the last is the first again, whatever the length.
        seconds: how long, its own length unless told. fps: pictures a second, as many as the scene has unless told.
        clip: which of the model's own movements to play, all of them one after another unless told, or "" for none.
        Where the model moves, the film gets as near to that length as a whole number of its movements comes."""
        rate = float(fps or self.rate)
        if self.guided:
            return self._guided(seconds, rate, clip)
        seconds, turns, seen = seconds or self.seconds, [], None
        if clip != "" and any(map(self.among.moving, self.among.models)):
            model = self._moving()
            has = [Movement(*move[:3]) for move in model.moves]
            turns = programme(has, seconds, _match([one.name for one in has], clip) if clip else None)
        frames = max(2, round((lasts(turns) if turns else seconds) * rate))
        if turns:
            seen = Watched(model, turns, frames, rate)
        track = moves.film(self.move, self._shots(self._stops(), MOVES[self.move].swing, seen), frames, self._stage(seen), frames / rate)
        reach = self.model.tips if seen is None else np.concatenate([self.model.tips, seen.tips])
        return Film(track, turns, rate, self._swept(reach, track.model))

    def _moving(self):
        """The model as a film has to know it, to be seen from the side that was chosen for it standing still."""
        model = self._here(self.among.read(films=True))
        choosing.best([self.model])
        model.angles = self.model.angles
        return model

    def _guided(self, seconds, rate, clip):
        """A film that finds its own way through the model."""
        model, told = self._moving(), self.told
        clips = told.clips if clip is None else (clip,) if clip else ()
        clips = (clips,) if isinstance(clips, str) else clips
        names = [move.name for move in model.moves]
        plays = [move for move in model.moves if clips is None or move.name in [_match(names, one) for one in clips]]
        room = guided.Room(self.shape, None if self.hangs else self.floor, not self.place, self._stage().arc, *(self.view.get(name) for name in ("lens", "around", "up")))
        guide = guided.Guide(model, plays, room, told)
        stretches, turns, rest = getattr(guide, self.guided)(), [], None
        if self.guided == "inspection":
            if plays:
                calm = min(model.moves, key=lambda move: rank(Movement(*move[:3])))
                rest = (calm.name, 0.0) if told.pose is None else (_match(names, told.pose[0]), float(told.pose[1]))
        elif plays:  # it's alive all the way through
            turns = programme([Movement(*move[:3]) for move in plays], seconds or sum(stretch.seconds for stretch in stretches))
            seconds = lasts(turns)
        stage = self._stage()
        cut = guided.put_together(stretches, rate, self.shots[0].around, len(stage.lamps), len(self.lights), seconds, rest, guide.lanterns)
        if turns:
            seen = Watched(model, turns, len(cut.track), rate)
            for first, end, on in cut.ons:
                if on is not None:
                    cut.track.at[first:end] += seen.way(on)[first:end]
        track = moves.alive(moves.turned_instead(cut.track, stage, self.shots[0].around), stage)
        reach = np.concatenate([model.tips, *(tips for move in plays for tips in move.tips)])
        left = [(place.name, place.why, because) for place, because in guide.left]
        return Film(track, turns or cut.turns, rate, self._swept(reach, track.model), cut.beats, left)

    def set_up(self, gain=None):
        """Put it into the scene. gain: how strong its lights are, as another set-up's gains say, instead of measuring what the models need."""
        return SetUp(self, gain)


def _broadside(view, model):
    """The only view of something flat, from its broad side where there'd be nothing to see but its edge."""
    card = viewing.thin_as_a_card(model) if view.on == "all" and view.around is not None else None
    return view if card is None or abs(math.cos(math.radians(view.around - card))) > 0.3 else view._replace(around=card)


class SetUp:
    """A plan that stands in the scene until remove()."""

    def __init__(self, plan, gain=None):
        self.plan, self.scene, self.playing = plan, plan.scene, None
        self.frame = self.scene.frame_current
        self.rig = Rig(plan.model, plan.lights, plan.shape, plan.floor, plan.shots[0], plan.stage)
        with self.or_nothing():
            self.look()
            if gain is None and plan.among.alike and plan.stage != "place":  # measured, each version would come out as bright as the others
                gain = [choosing.strength(light, plan.model, plan.shots[0]) for light in plan.lights]
            if gain is None:
                self.rig.meter(plan.asked)
            else:
                self.rig.gains = [float(one) for one in np.broadcast_to(gain, len(plan.lights))]
            self.look()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.remove()

    @contextmanager
    def or_nothing(self):
        """Whatever goes wrong in here, the scene ends up as it was before the set-up."""
        try:
            yield
        except BaseException:
            self.remove()
            raise

    @property
    def views(self):
        """The names of its pictures, to look() at."""
        return self.plan.views

    @property
    def why(self):
        """What was chosen for the models and why, in words. Nothing where a name was given."""
        return self.plan.why

    @property
    def gains(self):
        """How many times as strong as written each of its lights is, to give another model exactly the same."""
        return list(self.rig.gains)

    def look(self, view=0):
        """Put the camera and the light where one of its pictures has them, and end the last film. view: its place among views, or its name."""
        self._stop()
        self.rig.hold_still()
        self.rig.place(self.plan.track(view))
        bpy.context.view_layer.update()

    def film(self, seconds=None, fps=None, clip=None, start=1):
        """A film as keyframes from a frame on, with the scene's frames set to it. Gives how many pictures that is. It takes what Plan.film() does,
        or what that gave."""
        film = seconds if isinstance(seconds, Film) else self.plan.film(seconds, fps, clip)
        with self.or_nothing():
            self._stop()
            scene, render = self.scene, self.scene.render
            if abs(render.fps / render.fps_base - film.fps) > 1e-6:
                self.rig.change(render, "fps", max(1, round(film.fps)))
                self.rig.change(render, "fps_base", render.fps / film.fps)
            if film.turns:
                self.playing = playing.Playing(self.plan.model.objects, film.turns, start, film.frames)
            self.rig.film(film.track, start)
            self.rig.change(scene, "frame_start", start)
            self.rig.change(scene, "frame_end", start + film.frames - 1)
            scene.frame_set(start)
        return film.frames

    def _stop(self):
        """The model's own movements as they were."""
        if self.playing:
            self.playing.stop()
            self.playing = None

    def remove(self):
        self._stop()
        self.rig.remove()
        self.scene.frame_set(self.frame)


class CutOut:
    """Light round something that stays where it is, with nothing of that to be seen, for pictures that are cut out and laid on a page. What
    rigs.cut_out() gives. From one picture to the next only the camera, the floor and the lamps change. What the model wears is left alone."""

    def __init__(self, low, high, objects=(), light="house", shape=(1600, 1000)):
        """low, high: the corners of the model, in the scene's own units. objects: what it's made of, for the floors that are seen without it."""
        self.objects, self.foot = list(objects), np.array([(low[0] + high[0]) / 2, (low[1] + high[1]) / 2, low[2]], float)
        box = reading.Box(np.asarray(low, float), np.asarray(high, float))
        self.size = box.size
        light = _named(LIGHTS, light, "light")._replace(ground=Ground("#8c8c8c", "#8c8c8c"))
        ahead = framing.framed(0, 0, (-box.size / 2, 0, box.size / 2, box.size), 0, self.foot)
        self.rig = Rig(box, [light], shape, float(low[2]), framing.Shot("front", ahead, 0, 0, ahead.far, 0), "clear")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.remove()

    def aim(self, around, up, frame, far=0.0):
        """Stand the camera so many degrees round from the front and up, so that its picture holds exactly this frame: left, foot, right and top on the
        plane through the middle of the model's floor that faces it. far: how far from there, or 0 for so far that nothing gets smaller with distance.
        The lamps go round with it, so that every side is lit alike. All lengths are in the scene's own units."""
        self.rig.aim(framing.framed(around, up, frame, far, self.foot, 2 * self.size), around)

    @property
    def lamps(self):
        """The names of its lamps, as only() takes them. The last one is the light that comes from everywhere."""
        return [lamp.name or f"lamp {i}" for i, lamp in enumerate(self.rig.lights[0].lamps, 1)] + ["sky"]

    def only(self, *lamps):
        """These of its lamps and no others, by their names or their places among them, or all of them again where none is told."""
        chosen = [_named(self.lamps, lamp, "lamp") if isinstance(lamp, str) else self.lamps[lamp] for lamp in lamps if lamp is not None]
        *power, sky = (float(not chosen or name in chosen) for name in self.lamps)
        self.rig.shine([1.0], power, sky)

    def lie(self, how):
        """What the model stands on: none, unseen, alone, bare, shade or mirror, as rooms.FLOORS tells them."""
        self.rig.room.lie(how)
        for ob in self.objects:
            self.rig.change(ob, "visible_camera", how != "alone")
            self.rig.change(ob, "hide_render", how == "bare")

    def remove(self):
        self.rig.remove()


def _listed(models):
    """One or several models, given as objects or as what read() made of them, as a list."""
    if models is None or isinstance(models, reading.Model):
        return [models]
    return [models] if len(models) and isinstance(models[0], bpy.types.Object) else list(models)


def as_one(models):
    """The same as one."""
    return Versions(_listed(models), False).read()


def _objects(model):
    """What a model is made of in Blender, whichever way it was given."""
    if isinstance(model, reading.Model):
        return model.objects
    return model if model is not None else [ob for ob in bpy.context.scene.objects if ob.type in reading.SOLID and not ob.get("stage") and not ob.hide_render]


def _alive(objects):
    """Whether these are still in Blender, or went with the file they came from."""
    try:
        return all(ob.name in bpy.data.objects for ob in objects)
    except ReferenceError:
        return False


def _ground(given, light):
    """A ground by its name, one of somebody's own, or one that's all one colour or has these high up, at the floor and as the light on it. Its floor keeps the
    finish that belongs to the light."""
    if isinstance(given, Ground):
        return given
    usual = light.ground or Ground("", "")
    if isinstance(given, str) and not given.startswith("#"):
        given = _named(GROUNDS, given, "ground")
        return given if light.ground is None else given._replace(rough=usual.rough)
    top, foot, pool = (given, given, "") if isinstance(given, str) else given
    return usual._replace(top=top, foot=foot, pool=pool)


def _stands_somewhere(scene, model):
    """Whether somebody has built a place round the model: something larger than it that says it's part of a stage, or that comes with light of its
    own. Whatever else is in the scene is only put away while one thing of it is looked at."""
    mine = {ob.name for ob in model.objects}
    bones = {bone.custom_shape.name for ob in scene.objects if ob.type == "ARMATURE" for bone in ob.pose.bones if bone.custom_shape}
    shows = [ob for ob in scene.objects if ob.name not in mine | bones and not ob.name.startswith(MARK) and ob.visible_get() and not ob.hide_render]
    sky = scene.world and scene.world.node_tree
    lit = any(ob.type == "LIGHT" for ob in shows) or bool(sky and any(node.type in ("TEX_ENVIRONMENT", "TEX_SKY") for node in sky.nodes))
    for ob in shows:
        if ob.type in reading.SOLID and (lit or ob.get("stage")):
            box = np.array([ob.matrix_world @ Vector(corner) for corner in ob.bound_box])
            if np.linalg.norm(np.ptp(box, axis=0)) > 1.2 * model.size:
                return True
    return False


def _named(among, name, kind):
    if name not in among:
        raise ValueError(f"no {kind} called {name!r}. There are: {', '.join(among)}")
    return among[name] if isinstance(among, dict) else name


def _match(has, clip):
    found = [name for name in has if name.lower() == clip.lower()] or [name for name in has if clip.lower() in name.lower()]
    if not found:
        raise ValueError(f"no movement called {clip!r}. There are: {', '.join(has) or 'none'}")
    return found[0]
