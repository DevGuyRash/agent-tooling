"""Two films that find their own way through a model: one to judge it by and one to enjoy. Plain numbers, without Blender.

The first goes the same way every time. Once round it from afar, then round it from near by or, where it's a room, round that from the inside, up to every
place worth going near, to whatever none of that has shown, and at last once through each of its movements and up to where those tell most. What shows
nothing that the rest doesn't is left out, so something plain is soon done. Every stretch of the film says what it's there for and which of its pictures
shows that best, because whoever judges a model from pictures needs one of each and not the film.
The second goes to such places too, the way the camera of a great game does.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from functools import partial
from typing import Callable, NamedTuple

import numpy as np

from ties import highest

from . import choosing, framing, places, reading, viewing
from .moves import Track
from .repertoire import Turn
from .viewing import Look

WHOLE, MOVES = "all of it", "how it moves"  # what the reason for a view begins with that shows the whole model, or one of its movements
NEWS = 0.15  # how much of what a view shows has to be new for it to be worth its time, and half as much on the way round all of it
ALWAYS = {"asked", "eye", "face", "hand", "ground", "free"}  # what one goes near to whatever else has shown it, since it's about more than its surface
AROUND = "the front", "the front left", "the left", "the back left", "the back", "the back right", "the right", "the front right"


class Room(NamedTuple):
    """What there is round the model that the camera has to keep to, and what somebody asked of it."""

    shape: tuple  # of the picture
    floor: "float | None" = None  # how high up the ground is
    glass: bool = True  # whether one can look up through that
    arc: float = 360.0  # how many degrees a camera may go round it
    lens: "float | None" = None  # what somebody asked for, all the way through
    around: "float | None" = None
    up: "float | None" = None


class Beat(NamedTuple):
    """One stretch of a film."""

    name: str
    why: str
    first: int  # its pictures, counted from 1
    last: int
    best: int  # the one that shows best what it's there for


@dataclass
class Stretch:
    """A stretch of a film while it's being put together."""

    name: str
    why: str
    seconds: float
    look: Callable  # gives the Look for a share of the way through it
    best: float = 0.5
    does: "tuple | None" = None  # what the model does meanwhile, as (a movement, from which share of it, up to which). Nothing is standing as it was
    open: float = 0.0  # how much of what isn't in focus melts away
    on: "np.ndarray | None" = None  # the points it's on, to go with them where they move
    dark: float = 0.0  # how much light the camera has to bring, where no other gets there. 1 is as much as there is elsewhere


class Guide:
    """Knows a model well enough to lead a camera through it."""

    def __init__(self, model, moves, room, told):
        """model: as read() found it for films, moves: those of its movements that play."""
        entire = lambda one: one if not one.scenery else replace(one, tips=reading.outermost(one.points), scenery=False)  # what somebody stands on counts here too
        self.told, self.room, self.left, self.moves = told.checked(), room, [], moves
        self.whole, rough = entire(model), model.some(model.few)
        self.lowest = None if room.floor is None else room.floor + 0.012 * self.whole.size
        self.rough, self.mine = replace(rough, tips=self.whole.tips, scenery=False), np.ones(len(rough.points), bool)
        self.part, self.each = self.whole, model.each or [model]
        self.own = model if model.scenery and self.told.only is None else None  # whoever stands in scenery of his own, without that
        if self.told.only is not None:
            self.part = self.whole.some(self.belong(self.whole, self.told.only), alone=True)
            self.each, self.mine = [self.part], np.isin(np.arange(len(rough.points)), self.belong(self.rough, self.told.only))
        # A sheet has two sides to be seen, and whoever sees a wall from outside hasn't seen the room.
        sheet = rough.closer.thick == 0
        self.sides = np.stack([np.where(sheet, 0.5, 1.0), np.where(sheet, 0.5, 0.0)]) * rough.area * self.mine
        self.enough = NEWS / 2  # how much news it takes for a view of all of it
        self.alike, self.same = False, []  # whether it looks the same from every side, and the views that were left out for that
        self.stands, self.lanterns, self.brings = [], None, {}  # where to stand inside it, where that's worth it, what lights that, and what comes to light in each movement
        self.cubes, self.wide_cubes, self.known = places.Cubes(self.rough), places.Cubes(self.rough, 2 * places.SIDE), viewing.Known(self.sides)
        if self.told.only is None and not self.told.every:
            self.alike = viewing.round_all_over(self.rough, self.wide_cubes)

    # --- what somebody asked for ---------------------------------------------------------------------------------------------------------

    def belong(self, model, wanted):
        """Which points belong to a part, told by the name of an object, a bone or a material, or as a spot and how far round it."""
        if isinstance(wanted, str):
            points = _named(model, wanted, True)
            points = points if len(points) else _named(model, wanted, False)
            if not len(points):
                names = [name for names in (model.closer.things, model.closer.bones, model.closer.stuffs) for name in names if name]
                raise ValueError(f"nothing on it is called {wanted!r}. There are: {', '.join(dict.fromkeys(names))[:900]}. Kinds of places: {', '.join(places.KINDS)}")
            return points
        off = np.linalg.norm(model.points - np.asarray(wanted[:3], float), axis=1)
        near = np.flatnonzero(off < (wanted[3] if len(wanted) > 3 else places.NEAR * model.size))
        return near if len(near) else np.array([highest(-off)])

    def asked(self, found):
        """The places somebody asked for: a kind of them or one by its name, a part of the model by its name, or a spot."""
        search, size = self.rough_search, self.whole.size
        for wanted in self.told.visit:
            if not isinstance(wanted, str):
                place = search.place("asked", "at " + ", ".join(f"{v:.3g}" for v in wanted[:3]), self.belong(self.rough, wanted), wanted[3] if len(wanted) > 3 else None)
                yield place._replace(at=np.asarray(wanted[:3], float))
                continue
            told = wanted.lower()
            place = next((place for place in found if told in (place.kind, place.name.lower())), None)
            if place is None and not len(_named(self.rough, wanted, True)):
                place = next((place for place in found if told in place.name.lower()), None)
            if place is None:
                points = self.belong(self.rough, wanted)
                reach = float(np.linalg.norm(np.ptp(self.rough.points[points], axis=0))) / 2
                place = search.place("asked", wanted, points, np.clip(1.15 * reach, 0.01 * size, 0.5 * size))
            yield place._replace(kind="asked")

    def places(self, most, sights=False):
        """The places to go to while nothing moves, and what the model stands on. sights: whether what was made to be looked at counts as well."""
        found, self.feet = [], []
        for one in self.each:
            search = places.Search(one)
            search.known(self.rough.points, self.outside.any(0))
            found += search.find() + (search.sights() if sights else [])
            self.feet += search.feet  # what it stands on, to be watched while it moves
        asked = list(self.asked(found))
        skips = lambda place: any(one.lower() == place.kind or one.lower() in place.name.lower() for one in self.told.skip)
        self.left += [(place, "somebody asked to skip it") for place in found if skips(place)]
        chosen, left = places.choose([*asked, *(place for place in found if not skips(place))], len(asked) + most)
        self.left += left
        return chosen

    # --- what has been seen --------------------------------------------------------------------------------------------------------------

    @property
    def shown(self):
        return self.known.shown

    def shows(self, look, move=None, when=0):
        """What a look shows, as viewing.Known takes it."""
        spots = {} if move is None else dict(points=move.spots[when], normals=move.facing[when])
        return viewing.shown(self.rough, self.wide_cubes, look, self.room.shape, **spots)

    def sees(self, look, move=None, when=0):
        """Which points a look shows well enough to judge them, from in front and from behind."""
        return self.shows(look, move, when).square > 0

    def plain(self, look):
        """Whether there's hardly more in a picture than something flat of one colour."""
        seen = self.shows(look)
        return (seen.fine * self.sides).sum() < NEWS * ((seen.large > 0) * self.sides).sum()

    def telling(self, stretches, least=NEWS):
        """Which of some views show something new, by their numbers. The one that tells most is chosen first, and each after it has to add to it."""
        seen, kept, least = [self.shows(stretch.look(stretch.best)) for stretch in stretches], [], 0.0 if self.told.every else least
        while len(kept) < len(seen):
            news = [-2.0 if i in kept else self.known.news(one) for i, one in enumerate(seen)]
            best = highest(news)
            if news[best] < least:
                break
            kept.append(best)
            self.known.learn(seen[best])
        return sorted(kept)

    def nearer(self, chosen):
        """The way up to each of some places, unless from there it looks no different from what has been seen of it from farther away."""
        made = []
        for place in chosen:
            if (stretch := self.close(place)) is None:
                continue
            seen = self.shows(stretch.look(stretch.best))
            if place.kind in ALWAYS or self.told.every or self.known.news(seen) >= NEWS:
                self.known.learn(seen)
                made.append(stretch)
            else:
                self.left.append((place, "it looks the same from farther away"))
        return made

    def close(self, place, seconds=None, move=None, swing=5.0, push=0.06, open=0.0, lens=50.0):
        """Up to one place, swinging a little so that what stands out from the rest can be told, or nothing where it can't be seen."""
        room, model, when, spots = self.room, self.rough, 0, {}
        if move is None and place.kind != "hidden" and self.outside[:, self.near_by(place)].any():
            spots = dict(counts=0.1 + 0.9 * self.outside)  # a room is looked at from the inside
        if move is not None:
            when = int(round(place.during[1] * (len(move.spots) - 1)))
            spots = dict(points=move.spots[when], normals=move.facing[when])
        look, share = viewing.approach(model, place._replace(reach=place.reach / self.told.close), room.shape, room.floor, room.glass, room.lens or lens, **spots)
        if share < 0.12 and place.kind != "asked":
            self.left.append((place, "nothing can see it past the rest of it"))
            return None
        across = lambda share: look._replace(around=look.around + swing * (2 * share - 1), far=look.far * (1 + push * (0.5 - share)))
        does = None if move is None else (move.name, place.during[1], place.during[1])
        on = np.flatnonzero(self.near_by(place))
        dark = move is None and viewing.closed_in(self.cubes, look.eye.at, model.size) > 0.65  # a thin wall has holes between the points on it
        if dark and place.kind != "asked" and self.later()[:, on].any(0).sum() > 0.3 * max(len(on), 1):
            self.left.append((place, "one of its movements brings it to light"))
            return None
        return Stretch(place.name, place.why, seconds or self.told.each, across, 0.5, does, open, on if move is None else None, dark * (1.0 if self.lanterns is None else 0.5))

    def near_by(self, place):
        """The points that belong to a place."""
        return np.linalg.norm(self.rough.points - place.at, axis=1) < place.reach

    def revealed(self, move):
        """When a movement has changed the model most, and which points can be seen from outside then."""
        if move.name not in self.brings:
            when = highest(np.linalg.norm(move.spots - self.rough.points, axis=2) @ self.rough.area)
            posed = replace(self.rough, tips=reading.outermost(move.spots[when]))
            far, seen = viewing.circle(posed, self.room.shape, 15, 50.0), np.zeros(self.sides.shape, bool)
            for around in range(0, 360, 45):
                for up in (12, 55) if around % 90 else (12,):
                    seen |= self.sees(Look(posed.middle, around, up, 50.0, far), move, when)
            self.brings[move.name] = when, posed, seen
        return self.brings[move.name]

    def later(self):
        """What can be seen from outside in one of its movements at least."""
        return np.any([np.zeros(self.sides.shape, bool), *(self.revealed(move)[2] for move in self.moves if "moves" in self.told.order)], 0)

    # --- to judge it by ------------------------------------------------------------------------------------------------------------------

    def inspection(self):
        """The film to judge a model by, as its stretches."""
        told, parts = self.told, {"circles": [], "places": [], "moves": []}
        most = 12 if told.most is None else told.most
        ways = self.round_it(*told.circles)
        if "circles" in told.order:
            for way, seconds, least in zip(ways, (*told.circles, told.circles[1]), (self.enough, NEWS, NEWS)):
                kept = self.telling(way, least) if seconds else []
                parts["circles"] += [way[i] for i in kept]
                self.left += [(stretch, "it shows nothing that the others don't") for i, stretch in enumerate(way) if i not in kept and seconds]
            for stretch in self.same:
                self.left.append((stretch, "it looks the same from every side"))
                self.known.learn(self.shows(stretch.look(stretch.best)))  # so its back is known by its front
        chosen = self.places(most)
        if "places" in told.order:
            parts["places"] = self.nearer(chosen) + (self.hidden() if most else [])
        if "moves" in told.order:
            parts["moves"] = [stretch for move in self.moves for stretch in self.movement(move)]
        return [stretch for part in told.order for stretch in parts[part]]

    def round_it(self, far, near):
        """Every way round it: from afar, from near by and round the inside of it, where it has one. They're looked along in any case, to know what one sees
        of it from there."""
        ways = [self.far(far or 6.0), self.near(near or 10.0)]
        self.outside = self.all_seen([*ways[0], *ways[1]])
        if stands := viewing.inside(self.part, places.Cubes(self.part)):
            within = self.within(stands, (near or 10.0) / 12)
            seen = self.all_seen(within)
            inner = seen & ~self.outside
            new = self.model_share(inner)
            if new > 0.06 and self.model_share(inner & self.later()) < 0.25 * new:  # what opens is looked into when it's open
                lit = seen.any(0)
                self.stands, self.lanterns = stands, viewing.lanterns(self.cubes, stands, self.rough.points[lit], self.rough.normals[lit], self.whole.size)
                if self.part.tall > 1.9 and stands[0].clear > 0.6 and new > 0.4 * self.model_share(self.outside):  # it's a room, so its inside is what counts
                    self.outside, self.enough, ways[1] = np.zeros_like(seen), 2 * NEWS, []  # and a few views of it from outside will do
                self.outside |= seen
                ways.append(within)
        return ways

    def far(self, seconds):
        """Once round all of it, always from as far away, and then from right above and right below."""
        model, room, why = self.part, self.room, f"{WHOLE}, always from as far away"
        lens, up = room.lens or 60.0, viewing.natural(model) if room.up is None else room.up
        away, card = viewing.circle(model, room.shape, up, lens), viewing.thin_as_a_card(model)
        whole = lambda around: Look(model.middle, around, up, lens, away).above(self.lowest)
        if card is None:
            begin = room.around or 0.0
            ways = [("from " + name, begin + 45 * i) for i, name in enumerate(AROUND)]
        else:  # from its edge there'd be next to nothing in the picture
            ways = [(f"{side}, {how}", card + turn + at) for turn, side in ((0, "one side"), (180, "the other side"))
                    for at, how in ((-56, "from its right"), (-19, "nearly straight on"), (19, "nearly straight on"), (56, "from its left"))]
        swing, long = 22.5 if card is None else 18.5, seconds / (len(ways) + 2)
        made = self.once([Stretch(name, why, long, lambda share, around=around: whole(around + swing * (2 * share - 1))) for name, around in ways])
        for name, steep in (("from above", 82), ("from below", -82)):
            if steep < 0 and not room.glass:
                continue
            eye, along = (framing.fit(model.tips, around, steep, lens, room.shape) for around in (0, 90))
            turned = 90 if eye.far > 1.3 * along.far else 0  # something long lies along the picture
            eye = along if turned else eye
            seen = Look(eye.at - eye.turn[:, 2] * eye.far, turned, steep, lens, eye.far)
            made.append(Stretch(name, WHOLE, long, lambda share, seen=seen: seen._replace(around=seen.around + 8 * (2 * share - 1), far=1.03 * seen.far)))
        return made

    def near(self, seconds):
        """Round it from near by, at two heights where it's tall."""
        model, room, made = self.part, self.room, []
        ways = viewing.loops(model, room.shape, room.lens or 42.0, room.around or 0.0)
        for way in ways:
            begun = len(made)
            for i in range(way.many):
                look = lambda share, way=way, i=i: way.look((i + share - 0.5) / way.many).above(self.lowest)
                around, up = look(0.5).around % 360, look(0.5).up
                aside = [word for word in places.whereabouts(model, look(0.5).aim)[1:] if way.many > 8 and word and word.split()[-1] not in AROUND[int(round(around / 45)) % 8]]
                name = ", ".join(["nearer", *filter(None, (way.name, "from " + AROUND[int(round(around / 45)) % 8])), *aside])
                name += ", looking down on it" if up > 25 else ", looking up at it" if up < -1 else ""
                made.append(Stretch(name, "its surface, and how its parts sit together", seconds / len(ways) / way.many, look))
            made[begun:] = self.once(made[begun:])
        return made

    def once(self, stretches):
        """Views from all round it, or only the first of them where all are the same."""
        if not self.alike:
            return stretches
        self.same += stretches[1:]
        return stretches[:1]

    def all_seen(self, stretches):
        return np.any([self.sees(stretch.look(stretch.best)) for stretch in stretches], 0)

    def model_share(self, sides):
        """How much of its surface that is."""
        return float(self.sides[sides].sum())

    def within(self, stands, seconds):
        """All round from the middle of its inside, at the height of somebody's eyes, and then across it from wherever else one can stand."""
        lens, middle, made = self.room.lens or 20.0, stands[0], []
        for way in range(0, 360, 60):
            look = lambda share, way=way: middle.look(way + 180 + 60 * (share - 0.5), 3, lens)
            made.append(Stretch(f"inside, toward {AROUND[int(round(way / 45)) % 8]}", "its inside, from the middle of it", seconds, look, dark=0.3))
        for stand in stands[1:]:
            look = lambda share, stand=stand: stand.look(stand.around + 16 * (share - 0.5), 14, lens)
            made.append(Stretch(f"inside, from {AROUND[int(round(stand.around / 45)) % 8]}", "its inside, across it from where one sees most of it", seconds, look, dark=0.3))
        return made

    def hidden(self, least=0.012, many=3):
        """What none of the views so far has shown, as what lies between its parts or under one of them."""
        model, cubes, made = self.rough, self.cubes, []
        unseen = lambda: cubes.smooth(cubes.sum((self.sides * ~self.shown).sum(0)) / cubes.area)
        missing = unseen()
        for _ in range(3 * many):
            some = missing > 0.6
            if len(made) >= many or not some.any():
                break
            label = cubes.groups(some)
            area = np.bincount(label[some], cubes.area[some])
            if area.max() < least:
                break
            group, much = label == highest(area), float(area.max())
            spots = cubes.at[group]
            middle = spots[highest(-np.linalg.norm(spots - spots.mean(0), axis=1))]
            reach = np.clip(np.linalg.norm(np.ptp(spots, axis=0)) / 2, places.NEAR * model.size, 0.32 * model.size)
            points = np.flatnonzero(group[cubes.of] & (np.linalg.norm(model.points - middle, axis=1) < reach) & ~self.shown.all(0))
            stretch = None
            if len(points) > 3:
                place = self.rough_search.place("hidden", "", points, reach, f"{100 * much:.0f}% of its surface that no other view shows")
                facing = ", from below" if place.toward[2] < -0.5 else ", from above" if place.toward[2] > 0.6 else ""
                place = place._replace(name=f"hidden so far, {places.where(model, place.at)}{facing}")
                stretch = self.close(place)
            if stretch is not None:
                seen = self.shows(stretch.look(0.5))
                if self.model_share((seen.square > 0) & ~self.shown) > 0.12 * much:
                    self.known.learn(seen)
                    made.append(stretch)
                    missing = np.where(missing > 0, unseen(), 0)
                    continue
                self.left.append((place, "it's inside, and can't be seen from anywhere"))
            missing[group] = 0
        return made

    @property
    def rough_search(self):
        if not hasattr(self, "_rough_search"):
            self._rough_search = places.Search(self.rough)
        return self._rough_search

    # --- in a movement -------------------------------------------------------------------------------------------------------------------

    def movement(self, move):
        """One movement played through once, seen from where most of it shows, and then the moments that tell most, held still and from close by."""
        look, moments = self.stage(move), self.moments(move)
        edges = [0.0, *((a + b) / 2 for a, b in zip(moments, moments[1:])), 1.0]
        made = []
        for when, begin, end in zip(moments, edges, edges[1:]):
            name, why = f"{places.titled(move)}, {when * move.seconds:.1f} s", f"{MOVES}, {100 * when:.0f}% through"
            made.append(Stretch(name, why, (end - begin) * move.seconds, lambda share: look, (when - begin) / (end - begin), (move.name, begin, end)))
        found = [*self.rough_search.moving(move, self.feet), *self.opens(move)]
        if self.told.only is not None:
            here = lambda place: np.linalg.norm(move.spots[int(round(place.during[1] * (len(move.spots) - 1)))][self.mine] - place.at, axis=1).min() < place.reach
            found = [place for place in found if here(place)]
        skips = lambda place: any(one.lower() == place.kind or one.lower() in place.name.lower() for one in self.told.skip)
        chosen, left = places.choose([place for place in found if not skips(place)], 3 if len(self.moves) < 3 else 2)
        self.left += [(place, "somebody asked to skip it") for place in found if skips(place)] + left
        near = [stretch for stretch in (self.close(place, move=move) for place in sorted(chosen, key=lambda place: place.during[1])) if stretch]
        return made + near

    def stage(self, move):
        """The view of a movement: from where it goes across the picture and not along the way one looks, and with room for all of it."""
        model, room, points = self.rough, self.room, np.flatnonzero(self.mine)
        few = points[:: max(1, len(points) // 4000)]
        off = (move.spots[:, few] - move.spots[:, few].mean(0)).astype(np.float32)
        marks = []
        for around in range(0, 360, 15):
            way = framing.toward(around, 8).astype(np.float32)
            across, shows = np.linalg.norm(off - (off @ way)[..., None] * way, axis=2).mean(0), np.maximum(model.normals[few] @ way, 0)
            likes = float(np.interp(min(around, 360 - around), [0, 60, 120, 180], [1, 1, 0.75, 0.6]))
            marks.append(float((across * shows) @ model.area[few]) * likes)
        around, lens = 15.0 * highest(marks) if room.around is None else room.around, room.lens or 55.0
        reach = np.concatenate([reading.outermost(spots[points], 120) for spots in move.spots])
        eye, up = framing.stand(reach, around, 8.0 if room.up is None else room.up, lens, room.shape, (0.07, 0.07, 0.07, 0.09), room.floor)
        return Look(eye.at - eye.turn[:, 2] * eye.far, around, up, lens, eye.far)

    def moments(self, move):
        """The moments of a movement that differ most from each other, as shares of it: how it begins, and then whatever is least like all those before."""
        few = np.flatnonzero(self.mine)[:: max(1, int(self.mine.sum()) // 1500)]
        poses = (move.spots[:, few] * np.sqrt(self.rough.area[few] / self.rough.area[few].sum())[:, None]).reshape(len(move.spots), -1)
        apart = np.linalg.norm(poses[:, None] - poses[None], axis=2)
        chosen, most = [0], int(np.clip(round(move.seconds), 4, 8))
        while len(chosen) < most:
            new = apart[chosen].min(0)
            if new.max() <= max(0.22 * apart.max(), 0.008 * self.rough.size) and len(chosen) > 1:
                break
            chosen.append(highest(new) if new.max() > 0 else (len(poses) - 1) // 2)
        return [when / (len(poses) - 1) for when in sorted(set(chosen))]

    def opens(self, move):
        """What can only be seen in one movement, as the inside of something that opens then."""
        model, cubes, (when, posed, shown) = self.rough, self.cubes, self.revealed(move)
        new = cubes.smooth(cubes.sum((self.sides * (shown & ~self.shown)).sum(0)) / cubes.area) > 0.4
        if not new.any():
            return []
        label = cubes.groups(new)
        area = np.bincount(label[new], cubes.area[new])
        if area.max() < 0.015:
            return []
        points = np.flatnonzero((label == highest(area))[cubes.of] & (shown & ~self.shown).any(0))
        if len(points) < 8:
            return []
        spots = move.spots[when][points]
        reach = np.clip(np.linalg.norm(np.ptp(spots, axis=0)) / 2, 0.8 * places.NEAR * model.size, 0.3 * model.size)
        name, why = f"{places.titled(move)}: what comes to light, {places.where(posed, spots.mean(0))}", f"{100 * area.max():.0f}% of its surface that only shows then"
        during = move.name, when / (len(move.spots) - 1)
        found = [self.rough_search.place("opens", name, points, reach, why, area.max(), move.spots[when], move.facing[when], during)]
        # And what lies there: a piece by itself of which nothing could be seen before.
        piece = model.closer.piece
        many, fresh, seen = (np.bincount(piece[some], minlength=piece.max() + 1) for some in (slice(None), (shown & ~self.shown).any(0), self.shown.any(0)))
        for i in sorted(np.flatnonzero((many > 7) & (fresh > 0.12 * many) & (seen < 0.1 * many)), key=lambda i: -many[i]):
            points = np.flatnonzero(piece == i)
            reach = float(np.linalg.norm(np.ptp(move.spots[when][points], axis=0))) / 2
            if reach < 0.17 * model.size:
                name = f"{places.titled(move)}: what lies there, {self.rough_search.called(points) or places.where(posed, move.spots[when][points].mean(0))}"
                found.append(self.rough_search.place("opens", name, points, 1.3 * reach, "it can't be seen before", 0.0, move.spots[when], move.facing[when], during))
                break
        return found

    # --- to enjoy it ---------------------------------------------------------------------------------------------------------------------

    def cinematic(self):
        """The film to enjoy a model by: slow ways round it through changing lenses, and suddenly right up to something. Told no angle, it begins from the one
        that shows the model best. It goes with the model where that moves."""
        told, room, model = self.told, self.room, self.part
        ways = self.round_it(0, 0)
        shut = self.enough > NEWS and len(self.telling(ways[0], self.enough)) < 6  # a room with nothing to see on its outside
        near, pictured, most = [], [], 6 if told.most is None else told.most + len(told.visit)
        for place in places.enjoyed(self.places(16, sights=True)):
            if len(near) == most:
                break
            if self.own and place.kind != "asked" and (np.abs(place.at - self.own.middle) > 0.55 * (self.own.high - self.own.low)).any():
                continue  # it's about him, and not about what he stands in
            stretch = self.close(place._replace(reach=0.8 * place.reach), told.each * (1.35 if len(near) % 3 == 0 else 1.1), swing=2.5, push=0.22, open=0.5, lens=85.0)
            if stretch is None or shut and not stretch.dark:  # from outside there's nothing to see of such a room
                continue
            look = stretch.look(0.5)
            shown = self.sees(look).any(0)
            known = max((float((shown & one).sum()) / max(min(shown.sum(), one.sum()), 1) for one in pictured), default=0.0)
            # What faces down lies in the shade, and nobody wants to see the same twice or something flat of one colour.
            if place.kind == "asked" or look.up > -12 and known < 0.4 and (place.kind in ("eye", "face") or not self.plain(look)):
                near.append(stretch)
                pictured.append(shown)
        base, card = choosing.best([self.own or model])[0] if room.around is None else room.around, viewing.thin_as_a_card(model)
        if card is not None:  # seen from its edge there'd be nothing of it, so the camera keeps to its two sides
            base = card + 180 * (abs((base - card + 180) % 360 - 180) > 90)
        still = lambda spots: reading.outermost(spots[self.mine] - (spots - self.rough.points)[self.mine].mean(0))  # as if it hadn't left its place
        tips = np.concatenate([model.tips, *(still(spots) for move in self.moves for spots in move.spots[::3])])
        posed, turn = replace(model, tips=tips), min(room.arc / 360, 1.0)
        body, higher = np.flatnonzero(self.mine), 26 if viewing.lies(model) else 0  # one looks down on a coin
        tall = model.tall > 0.8 * float(np.ptp(model.tips[:, :2], axis=0).max())

        def sweep(name, why, seconds, lens, turns, ups, fills, heights=(0.5, 0.5), open=0.0, lean=0.0, asides=(0.0, 0.0), past=False, all_=False):
            """Slowly from one angle to another. fills: how much of the picture it fills. heights, asides: how far up it and how far along it one looks.
            past: whether it goes past a face on its way, which it otherwise keeps in the picture as a whole or out of it. all_: whether the scenery that
            somebody stands in is shown as well, and not only he."""
            lens, of = room.lens or lens, posed if all_ or self.own is None else self.own
            long = viewing.circle(of, room.shape, 8, lens, room=0.0)

            def look(share, rise=0.0):
                t = 0.12 * share + 0.88 * share * share * (3 - 2 * share)  # it's already going when it comes on, and still going when it's gone
                between = lambda pair: pair[0] + (pair[1] - pair[0]) * t
                around, up = base + turn * between(turns), min(between(ups) + higher + rise, 72)
                aim = of.middle + framing.axes(around, 0)[:, 0] * between(asides) * of.size + [0, 0, (between(heights) - 0.5) * of.tall]
                way = framing.toward(around, up)
                clear = ((of.tips - aim) @ way).max() + 0.16 * of.size  # it never comes nearer than this to what sticks out toward it
                return Look(aim, around, up, lens, max(long / between(fills), clear), lean).above(self.lowest)

            if of is self.own:  # as high up as it takes to see him past what stands round him
                him = (np.abs(self.rough.points - of.middle) <= (of.high - of.low) / 2).all(1)
                rises = (0.0, 8.0, 18.0, 30.0)
                shows = [min(self.sees(look(share, rise))[:, him].any(0).mean() for share in (0, 0.5, 1)) for rise in rises]
                look = partial(look, rise=next(rise for rise, much in zip(rises, shows) if much >= 0.7 * max(shows)))
            if model.face is None or past:
                return Stretch(name, why, seconds, look, 0.5, None, open, body)
            hold = np.mean([max(map(abs, self.face_in(look(share))[0])) < 1 for share in np.linspace(0, 1, 9)]) > 0.5
            return Stretch(name, why, seconds, lambda share: self.with_face(look(share), hold), 0.5, None, open, body)

        # Where only part of something tall fits into the picture, its head does.
        headed = lambda fills, otherwise: tuple(1.04 - 0.5 / fill for fill in fills) if tall else otherwise
        wides = [
            sweep("low and wide", "how it stands there", 5.0, 24.0, (-38, 16), (2, 5), (0.84, 0.97), (0.5, 0.5), lean=-3.0),
            sweep("along its side through a long lens", "its line from the side", 4.6, 105.0, (62, 84) if card is None else (36, 56), (5, 8), (1.7, 1.5), headed((1.7, 1.5), (0.6, 0.55)), 0.2),
            sweep("up along it", "how tall it is", 4.8, 32.0, (-18, 6), (-6, 26), (2.1, 1.7), (0.1, 0.88), past=True)
            if tall
            else sweep("along it, close by", "how long it is", 4.8, 32.0, (-30, 24), (6, 16), (2.0, 2.0), (0.5, 0.5), asides=(-0.26, 0.26), past=True, all_=True),
            sweep("from high up, coming down", "how it's laid out", 5.2, 28.0, (128, 58) if card is None else (52, -18), (58, 12), (0.95, 1.1), all_=True),
            sweep("from behind", "its outline and its back", 4.2, 50.0, (204, 160), (4, 8), (1.4, 1.5), headed((1.4, 1.5), (0.6, 0.6)), 0.15, lean=2.5),
            sweep("up to it", "and what it's like on the whole", 5.4, 70.0, (12, -4), (7, 5), (0.8, 0.96), (0.5, 0.5), 0.1),
        ]
        if self.stands:  # and a room is entered
            first, *others = self.stands
            looking = lambda stand, begin, turn, lens: lambda share: stand.look(stand.around + begin + turn * (share - 0.5), 6, room.lens or lens)
            middle = [Stretch("inside, looking round from the middle", "what else is there", 5.0, looking(first, begin, -90, 18.0), dark=0.3) for begin in (0, 120, 240)]
            across = [Stretch("inside, looking round", "what it's like to stand there", 6.0, looking(stand, 0, turn, lens), dark=0.3) for stand, turn, lens in zip(others, (60, -50, 40), (18.0, 24.0, 20.0))]
            wides[1], wides[4] = (across or middle)[0], middle[0]
            wides = [*across[1:], *middle[:2], *(across[:1] or middle[2:])] if shut else wides  # it ends where one sees most
        made, take = [], iter(near)
        for i, one in enumerate(wides):
            made.append(one)
            if i < len(wides) - 1:
                made += [stretch for stretch in (next(take, None) for _ in range(1 + (i in (1, 3)))) if stretch]  # twice it goes right up to two things in a row
        return made


    def face_in(self, look):
        """Where its face is in a picture, across and up, as shares of the way from the middle to the edge, and how far it reaches in those."""
        eye, face = look.eye, self.part.face
        x, y, z = (face.at - eye.at) @ eye.turn
        half = np.array(framing.half(look.lens, self.room.shape)) * max(-z, 1e-3 * look.far)
        return np.array([x, y]) / half, face.reach / half, half

    def with_face(self, look, hold):
        """A look moved so far that its face is in the picture as a whole, or else out of it, and never cut in two by the edge."""
        at, reach, half = self.face_in(look)
        way = np.where(at < 0, -1.0, 1.0)
        if hold:
            by = way * np.maximum(np.abs(at) + reach - 0.96, 0) * (reach < 0.9)
        else:
            by = way * np.where(np.arange(2) == highest(np.abs(at)), -np.maximum(1.05 + reach - np.abs(at), 0), 0)
        return look._replace(aim=look.aim + look.eye.turn[:, :2] @ (by * half))


def _named(model, name, exact):
    """The points of whatever is called so: an object, or else a bone, or else a material."""
    closer, name = model.closer, name.lower()
    for of, names in ((closer.thing, closer.things), (closer.bone, closer.bones), (closer.stuff, closer.stuffs)):
        points = np.flatnonzero(np.isin(of, [i for i, one in enumerate(names) if (one.lower() == name if exact else name in one.lower())]))
        if len(points):
            return points
    return np.zeros(0, int)


# --- the stretches as one film -----------------------------------------------------------------------------------------------------------


@dataclass
class Cut:
    """The stretches one after another, picture by picture."""

    track: Track
    beats: "list[Beat]"
    turns: "list[Turn]" = field(default_factory=list)
    ons: list = field(default_factory=list)  # for every stretch its first picture, the one after its last, and the points it's on


def put_together(stretches, rate, base, lamps, lights, wanted=None, rest=None, lanterns=None):
    """All stretches as a film. base: from how many degrees round the lamps were hung. wanted: how many seconds all of it should take.
    rest: how the model stands where nothing moves, as (a movement, how far through it), or nothing where it has none to stand in.
    lanterns: what lights its inside."""
    if not stretches:
        raise ValueError("everything has been left out, so there is nothing to film")
    plays = [stretch.does is not None and stretch.does[1] < stretch.does[2] for stretch in stretches]
    moving, still = (sum(stretch.seconds for stretch, play in zip(stretches, plays) if play == which) for which in (True, False))
    slow = float(np.clip((wanted - moving) / max(still, 1e-9), 0.4, 4)) if wanted else 1.0  # its movements keep their pace, as long as that will do
    whole = wanted / (moving + slow * still) if wanted else 1.0
    edges = np.round(np.cumsum([0, *(stretch.seconds * (1 if play else slow) * whole * rate for stretch, play in zip(stretches, plays))])).astype(int)
    for i in range(1, len(edges)):
        edges[i] = max(edges[i], edges[i - 1] + 2)  # none is shorter than two pictures
    n = int(edges[-1])
    track = Track.blank(n, lamps, lights, n / rate, tuple(int(i) for i in edges[1:-1]))
    track.lanterns = lanterns
    cut, turned = Cut(track, []), base
    for stretch, first, end in zip(stretches, edges[:-1].tolist(), edges[1:].tolist()):
        for i in range(first, end):
            look = stretch.look((i - first + 0.5) / (end - first))
            eye = look.eye
            track.at[i], track.turn[i], track.lens[i], track.focus[i], track.open[i] = eye.at, eye.turn, eye.lens, eye.far, stretch.open
            turned += (look.around - turned + 180) % 360 - 180  # the short way round from where the lamps were
            track.lamps[i], track.torch[i] = turned - base, eye.far * stretch.dark
        cut.beats.append(Beat(stretch.name, stretch.why, first + 1, end, first + 1 + min(int(stretch.best * (end - first)), end - first - 1)))
        cut.ons.append((first, end, stretch.on))
    if rest is not None:
        cut.turns = _turns(stretches, np.diff(edges) / rate, rest)
    return cut


def _turns(stretches, seconds, rest):
    """What the model does in every stretch, as repertoire.Turn, with what goes on from one to the next in one piece."""
    turns = []
    for stretch, long in zip(stretches, seconds):
        name, begin, end = stretch.does or (rest[0], rest[1], rest[1])
        last = turns[-1] if turns else None
        if last and last.name == name and abs(last.end - begin) < 1e-9 and (last.begin < last.end) == (begin < end):
            if begin < end:
                turns[-1] = last._replace(once=(last.seconds + long) / (end - last.begin), end=end)
            else:
                turns[-1] = last._replace(stays=last.stays + long)
        elif begin < end:
            turns.append(Turn(name, long / (end - begin), begin=begin, end=end, cuts=True))
        else:
            turns.append(Turn(name, 1.0, stays=long, begin=begin, end=end, cuts=True))
    return turns
