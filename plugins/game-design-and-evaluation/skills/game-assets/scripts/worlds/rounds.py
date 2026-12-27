"""One round at a claw machine, as numbers for every frame: where the claw is, how its prongs stand, where the thing is that it's after, and how the toys give way to it.

The claw comes from over the chute, takes the thing from wherever it lies among the toys and carries it back. Just before the chute it slips away, lands on the rim and teeters there. Then it
falls to one side or the other: back among the toys, or into the chute, after which the machine drops another one from above. All of that goes by weight, as fall.py works it out. Many falls
are tried, and one is taken that ends the way it should. Where it comes to rest is where the claw finds it when the round begins again. Nothing here opens Blender. Lengths are in metres, and
z is up.
"""
import math
from typing import NamedTuple

import numpy as np

import ties
from . import fall, grip, heap

SECONDS = 16.0  # how long a round is told to take
LEAVES, OVER, PRESSED, DOWN, SHUT, TUGS, RISES, UP, CARRIES, SLIPS = 0.6, 2.05, 2.45, 3.70, 4.10, 4.20, 4.50, 5.65, 5.90, 7.95  # when what begins or ends
NOTCHES = (6.50, 0.012, 0.045), (7.15, 0.016, 0.075)  # on the way it slips a little, twice: when, how far down, and how far askew
WIDE, REST = math.radians(44), math.radians(14)  # how far the prongs stand open before they grip, and while they do nothing
SWAYS = (0, 0.0), (0.38, -0.07), (0.85, 0.10), (1.60, -0.31), (2.10, -0.35), (2.80, 0.03)  # how far it leans on the rim, in radians and more than 0 toward the toys, so many seconds after the
# claw has lost it: a little to and fro, and once slowly over the hole, where everybody holds their breath
LOSES, WINS = (((3.10, 0.26),), 2.93), (((3.02, 0.15), (3.26, 0.14), (3.62, -0.12), (3.86, -0.42)), 3.70)  # how that goes on for either ending, and when it falls
SHOWN = 1.15  # how long it lies on the floor of the chute until that opens, so that one sees what has been won
TRIES = 12  # falls side by side
EDGE = 0.0165  # half of how thick the rim of the chute is
HATCH = 0.30, -0.12  # where in the ceiling the next one comes from


class Room(NamedTuple):
    """The inside of the machine."""

    wide: float  # half of how wide its glass box is
    deep: float  # and half of how deep
    tall: float
    chute: tuple  # the inner corner of the chute, and how high its rim is
    high: float  # where the trolley is that the claw hangs from

    def edges(self):
        """The rim of the chute and its two walls inside, as a row of balls."""
        right, back, rim = self.chute
        y, x = np.arange(-self.deep + 0.01, back + 0.01, 0.022), np.arange(-self.wide + 0.02, right, 0.022)
        beside, behind = np.column_stack([np.full(len(y), right), y]), np.column_stack([x, np.full(len(x), back)])
        ring = np.concatenate([beside, behind, beside * [0, 1] + [-self.wide + 0.014, 0], behind * [1, 0] + [0, -self.deep + 0.012]])
        walls = np.concatenate([beside, behind])[::2]
        return np.concatenate([np.column_stack([ring, np.full(len(ring), rim)]), *(np.column_stack([walls, np.full(len(walls), z)]) for z in np.arange(rim - 0.04, 0.02, -0.044))])


def eased(now, *keys):
    """A number for each moment, through (when, how much), that starts and stops gently at each."""
    when, value = np.array(keys, float).T
    i = np.clip(np.searchsorted(when, now, "right") - 1, 0, len(when) - 2)
    share = np.clip((now - when[i]) / np.maximum(when[i + 1] - when[i], 1e-9), 0, 1)
    return value[i] + (value[i + 1] - value[i]) * share * share * (3 - 2 * share)


def flowing(keys):
    """The same for one moment at a time, but it stops only where it turns back."""
    when, value = np.array(keys, float).T
    rise = np.diff(value) / np.diff(when)
    slope, on = np.zeros(len(when)), rise[1:] * rise[:-1] > 0
    slope[1:-1][on] = 2 * rise[1:][on] * rise[:-1][on] / (rise[1:][on] + rise[:-1][on])

    def at(now):
        now = min(max(now, when[0]), when[-1])
        i = min(int(np.searchsorted(when, now, "right")) - 1, len(rise) - 1)
        long = when[i + 1] - when[i]
        u = (now - when[i]) / long
        return float((2 * u**3 - 3 * u**2 + 1) * value[i] + (u**3 - 2 * u**2 + u) * long * slope[i] + (3 * u**2 - 2 * u**3) * value[i + 1] + (u**3 - u**2) * long * slope[i + 1])

    return at


def about(axis, angle):
    """3 x 3 turns round x (0), y (1) or z (2), one for each angle."""
    angle = np.asarray(angle, float)
    c, s, a, b = np.cos(angle), np.sin(angle), (axis + 1) % 3, (axis + 2) % 3
    made = np.zeros((*angle.shape, 3, 3))
    made[..., axis, axis], made[..., a, a], made[..., b, b], made[..., a, b], made[..., b, a] = 1, c, c, -s, s
    return made


def swings(pushed, long, calms=2.3, kicks=()):
    """How far something hangs aside, in radians, while what it hangs from is pushed about. pushed: where that is, at every small step of a round. long: how long the cable is then.
    kicks: (when, how hard)."""
    many, step = len(pushed), SECONDS / len(pushed)
    push = (np.roll(pushed, -6) - 2 * pushed + np.roll(pushed, 6)) / (6 * step) ** 2 / long
    for when, hard in kicks:
        push[int(when / step)] -= hard / step
    stiff, out, angle, speed = 1.3 * fall.PULL / long, np.zeros(many), 0.0, 0.0
    for _ in range(2):  # the second time round it begins as it ended
        for i in range(many):
            speed += (-stiff[i] * math.sin(angle) - calms * speed - push[i]) * step
            angle += speed * step
            out[i] = angle
    return out


class Round:
    """spots: the thing's surface as it hangs from the claw, with the middle of its box at 0, 0, 0. held: how the claw holds it there, as a grip.Grip. toys: where the balls that fill each of
    them are, as (toys, balls, 3), how large those are and, if there's a floor under them, how far down each can be pressed. best: where the thing hangs in the best moment, as far as there's
    room. wins: whether it falls into the chute. dice: how else one round differs from another.

    What it says for every frame: `at` and `turn` of the thing, and its `size` as a share of what it was. `hub` and `way` of the claw, `angles` of its prongs and `trolley`. `moved`: how far
    each toy has been pushed, and how far tilted about x and y."""

    def __init__(self, spots, held, toys, room, best, wins, frames, dice):
        spots, held, toys = np.round(spots, 6), held._replace(size=round(held.size, 6), at=np.round(held.at, 6), yaw=round(held.yaw, 6)), [np.round(what, 6) for what in toys]  # see fall.py
        every = math.ceil(20 * SECONDS / frames)  # a film with few pictures is worked out with more, of which it takes every so many
        self.spots, self.held, self.room, self.best, self.wins, self.frames, self.dice = spots, held, room, np.asarray(best, float), wins, frames * every, dice
        self.rate = self.frames / SECONDS
        self.now = np.arange(self.frames) / self.rate
        self.home = np.array([(room.chute[0] - room.wide) / 2, -0.24])
        self.some = spots[:: max(1, len(spots) // 9000)]
        self.body, self.soft = fall.Body(spots), fall.Soft(*toys)
        self.falls = fall.Fall(self.body, self.soft, room.edges(), EDGE, (-room.wide + 0.012, -room.deep + 0.012, 0.01), (room.wide - 0.012, room.deep - 0.012, 99), self.rate)
        self.steps, self.where = self.falls.steps, lambda when: round(when * self.rate)
        self.gripped = held.at - [0, 0, 0.55 * held.size]  # the spot inside it that the claw closes round
        self.spots_ = np.concatenate([self.gripped[None], heap.stuffed(self.some)[0]])  # and others that it can take hold of where something is in the way
        self.lost, self.won, self.drops = self.where(SLIPS), None, None  # the frame when the claw loses it, the second when it's in the chute, and those when the next one drops and has landed
        self.at, self.turn, self.size, self.moved = np.zeros((self.frames, 3)), np.zeros((self.frames, 3, 3)), np.ones(self.frames), np.zeros((self.frames, len(self.soft.at), 5))
        self.slips_and_falls()
        self.lies_until(self.where(DOWN))
        hub, *_ = self.taken(self.at[0], self.turn[0])
        self.path = self.claw(hub[:2], hub[2])
        self.lifted()
        self.at -= np.einsum("nij,j->ni", self.turn, self.body.middle) * self.size[:, None]  # from where its weight is to the middle of its box
        self.hub, self.way = (what[:: self.steps] for what in self.path[:2])
        self.trolley = self.path[2][:: self.steps]
        self.prongs()
        carried = np.flatnonzero((self.now > CARRIES) & (self.now < SLIPS))
        carried = carried[carried % every == 0] if (carried % every == 0).any() else carried
        self.moment = float(self.now[carried[ties.highest(-np.abs(self.at[carried, 0] - self.best[0]), 1e-3)]])  # when it hangs where it's seen best
        for name in ("now", "at", "turn", "size", "moved", "hub", "way", "angles", "trolley"):
            setattr(self, name, getattr(self, name)[::every])

    # -- the claw -----------------------------------------------------------------------------------------------------------------------------

    def taken(self, at, turn):
        """How the claw takes hold of it as it lies there: where its hub is then, how far each prong stays open, how badly it holds, from 0 up, and which spot of the thing it closes round. at:
        where the middle of its weight is. It would rather come down beside something thin that's in its way, as a raised sword, or hold it elsewhere, than stop above it and close on air."""
        seen, size, tries = (self.some[::2] - self.body.middle) @ turn.T + at, self.held.size, []
        for which, spot in enumerate((self.spots_ - self.body.middle) @ turn.T + at):
            aside = 0.35 * float(np.linalg.norm(self.spots_[which] - self.gripped)) / size + 0.10 * (which > 0)
            for far in (0.0, 0.16, 0.32, 0.48):
                for a in np.arange(8 if far else 1) / 8 * grip.AROUND:
                    there = spot[:2] + far * size * np.array([math.cos(a), math.sin(a)])
                    off = np.linalg.norm(seen[:, :2] - there, axis=1)
                    high = max(float(seen[off < grip.HUB * size, 2].max(initial=spot[2])) + 0.03 * size, float(spot[2]) + 0.35 * size)
                    loose = 1.5 * ((high - float(spot[2])) / size - 0.35) + 0.7 * far + aside
                    if tries and loose > tries[0][0]:
                        continue  # it can't become the best any more
                    loose += 1.5 * max(0.22 - float(((off < 0.5 * size) & (high - seen[:, 2] < 0.95 * size)).mean()), 0)  # how much of it is between the prongs
                    parts = [grip.before(seen, there, way, grip.BROAD / 2 * size) for way in grip.ways(self.held.yaw)]
                    loose += 0.3 * (not all(grip.clear(near, high - tall, size, WIDE) for near, tall in parts))
                    if not tries or loose < tries[0][0] - 1e-6:
                        tries = [(loose, np.array([*there, high]), self.spots_[which])]
        loose, hub, spot = tries[0]
        return hub, grip.closed(seen, size, hub, self.held.yaw, 1.5), loose, spot

    def claw(self, over, down):
        """Where its hub is and how it's turned at every small step of the round, and where the trolley is. over, down: where it goes to take hold, and how deep."""
        many = self.frames * self.steps
        t, at, high = np.arange(many) / many * SECONDS, self.held.at, self.room.high
        rim = np.array([self.room.chute[0] + 0.02, self.home[1]]) + at[:2]
        back = 0.34 if self.wins else self.home[1]  # out of the way of the one that drops from above
        x = eased(t, (LEAVES, self.home[0]), (OVER, over[0]), (CARRIES, over[0]), (SLIPS - 0.12, rim[0]), (SLIPS + 0.25, rim[0]), (SLIPS + 1.2, self.home[0]), (SECONDS, self.home[0]))
        y = eased(t, (LEAVES + 0.1, back), (OVER - 0.1, over[1]), (CARRIES, over[1]), (SLIPS - 0.4, rim[1]), (SLIPS + 0.5, rim[1]), (SLIPS + 1.6, back), (SECONDS, back))
        slips, top = sum(down for _, down, _ in NOTCHES), high - max(0.12, 0.32 * self.held.size)
        up = min(max(self.best[2], self.room.chute[2] + 0.07 - float(self.some[:, 2].min())) + at[2] + slips, top)  # high enough to come over the rim
        z = eased(t, (PRESSED + 0.15, top), (DOWN, down), (TUGS, down), (TUGS + 0.16, down + 0.030), (TUGS + 0.26, down + 0.022), (RISES, down + 0.022), (UP, up), (SLIPS + 0.05, up), (SLIPS + 0.9, top), (SECONDS, top))
        after = np.maximum(t - UP, 0)
        long = high - z - 0.016 * np.exp(-7 * after) * np.sin(34 * after)  # it clunks when it's up
        aside = swings(x, np.maximum(long, 0.30), kicks=[(UP, 0.35), *((when, 0.55) for when, *_ in NOTCHES), (SLIPS, -1.1)])
        toward = swings(y, np.maximum(long, 0.30))
        way = about(0, toward) @ about(1, -aside)
        return np.column_stack([x, y, np.full(many, high)]) - way[:, :, 2] * long[:, None], way, np.stack([x, y], 1)

    def holds(self, path, frame, from_=None):
        """The claw as a hand that has hold of the thing from that frame on. from_: which spot of it the claw holds at first, where that is as seen from the hub, and how far the thing has to
        turn until it hangs. By then the claw has slid to where it holds it best."""
        hub, way, _ = path
        first, body = frame * self.steps, self.body

        def hand(falls):
            n = min(first + round(falls.time / falls.dt), len(hub) - 1)
            now = n / len(hub) * SECONDS
            slid = sum(down * min(max((now - when) / 0.07, 0), 1) for when, down, _ in NOTCHES)
            askew = sum(lean * min(max((now - when) / 0.07, 0), 1) * (1 + 0.8 * math.exp(-7 * max(now - when, 0)) * math.sin(26 * max(now - when, 0))) for when, _, lean in NOTCHES)
            wanted = way[n] @ about(1, askew)
            wrong = fall.between(falls.turn, wanted[None])
            there, spot = np.array([0, 0, -0.55 * self.held.size]), self.gripped
            if from_:
                left = min(float(np.linalg.norm(wrong)) / max(from_[2], 0.2), 1, max((UP + 0.1 - now) / (UP - RISES), 0))
                left = left * left * (3 - 2 * left)
                there, spot = there + (from_[1] - there) * left, spot + (from_[0] - spot) * left
            tight, rights = (float(eased(np.array([now]), (a, 0), (b, 1))[0]) if from_ else 1.0 for a, b in ((SHUT - 0.05, TUGS + 0.2), (RISES + 0.1, UP)))
            arm = falls.turn[0] @ (spot + [0, 0, slid] - body.middle)
            goes = (hub[min(n + 1, len(hub) - 1)] - hub[n - 1]) / (2 * falls.dt)
            pull = tight * (900 * (hub[n] + way[n] @ there - falls.at[0] - arm) + 38 * (goes - falls.speed[0] - np.cross(falls.spin[0], arm)))
            pull *= min(1.0, 60.0 / max(float(np.linalg.norm(pull)), 1e-9))
            heavy = falls.turn[0] @ body.heavy @ falls.turn[0].T
            lever = np.linalg.solve(heavy, np.cross(arm, pull - [0, 0, fall.PULL * rights]))
            return pull[None], lever[None] + rights * 75 * wrong - (3 + 11 * rights) * tight * falls.spin

        return hand

    def prongs(self):
        """How far each is turned outward: as far as it's told to, but never through the thing."""
        t = self.now
        told = eased(t, (0, REST), (PRESSED - 0.05, REST), (PRESSED + 0.45, WIDE), (DOWN - 0.02, WIDE), (SHUT, 0), (SLIPS - 0.02, 0), (SLIPS + 0.13, WIDE * 0.85), (SLIPS + 0.7, WIDE * 0.85), (SLIPS + 1.5, REST), (SECONDS, REST))
        if self.won:  # it claps
            for k in range(4):
                u = np.clip((t - self.won - 0.35 - 0.36 * k) / 0.32, 0, 1)
                told = told + math.radians(26) * np.sin(math.pi * u) ** 2
        self.angles = np.repeat(told[:, None], 3, 1)
        for i in np.flatnonzero((t > DOWN - 0.9) & (t < SLIPS + 2.0)):
            seen = (self.some @ self.turn[i].T + self.at[i] - self.hub[i]) @ self.way[i]
            self.angles[i] = np.maximum(self.angles[i], grip.closed(seen, self.held.size, np.zeros(3), self.held.yaw, 1.4))

    # -- the thing ----------------------------------------------------------------------------------------------------------------------------

    def kept(self, first, run, which=0):
        """Puts down what came of a run of self.falls, from that frame on."""
        at, turn, moved, _, size = run
        some = slice(first, first + len(at))
        self.at[some], self.turn[some], self.moved[some], self.size[some] = at[:, which], turn[:, which], moved[:, which], size[:, which]

    def slips_and_falls(self):
        """The claw loses it, it lands on the rim and teeters, and then it falls to one side. Of many falls one is taken that ends the way it should."""
        path, first = self.claw(self.held.at[:2] + [0.22, -0.25], 0.8), self.where(CARRIES)
        n = first * self.steps
        turn = path[1][n]
        self.falls.begin(path[0][n] - path[1][n][:, 2] * 0.55 * self.held.size - turn @ (self.gripped - self.body.middle), turn)
        self.falls.runs(self.lost - first, self.holds(path, first))
        self.leaves = self.falls.at[0].copy(), self.falls.turn[0].copy()
        self.falls.time = 0.0
        hand, goes = self.balances()
        before = self.where(goes - 0.36)
        self.kept(self.lost, self.falls.runs(before, hand))
        begins = self.falls.held()
        (self.falls_into_the_chute if self.wins else self.falls_back)(self.lost + before, begins, hand)

    def falls_back(self, first, begins, hand):
        """It comes to rest among the others. If none of the tries does that well, they're all pushed harder."""
        left, pushed, found = self.frames - first, self.where(1.2), []  # pushed: how long the hand has a part in it
        for more in (0, 1, 2):
            self.helps = np.linspace(more, more + 1, TRIES)
            run = [np.concatenate(what) for what in zip(self.falls.resumed(begins, TRIES).runs(pushed, hand), self.falls.runs(left - pushed, rests=True))]
            best = self.chosen(run, self.helps)
            found.append((float(self.scores[best]), run, best))
            if found[-1][0] > 1.7:
                break
        _, run, best = ties.best(found, key=lambda one: one[0])
        self.kept(first, run, best)

    def falls_into_the_chute(self, first, begins, hand):
        """It comes down on the floor of the chute and lies there for a moment. Then that opens, and the next one drops."""
        right, back, _ = self.room.chute
        lasts, edges, walls = self.where(0.36 + 1.30), self.falls.sizes == EDGE, self.falls.high
        for more in (0, 1, 2):
            self.helps = np.linspace(more, more + 1, TRIES)
            self.falls.sizes[edges] = EDGE if more < 2 else 0  # the last time not even the rim is in its way
            run = self.falls.resumed(begins, TRIES).runs(lasts, hand)
            self.falls.high = walls
            at, turn, _, lively, size = run
            ends = (self.body.ends @ np.swapaxes(turn, 2, 3)) * size[..., None, None] + at[..., None, :]
            inside = (ends[..., 0].max(-1) < right + 0.012) & (ends[..., 1].max(-1) < back + 0.012) & (ends[..., 2].min(-1) < 0.05)  # all of it, or it would go through the wall when the floor opens
            if inside[-1].any():
                break
        self.falls.sizes[edges] = EDGE
        if not inside[-1].any():  # nobody wins who isn't in
            self.wins = False
            return self.falls_back(first, begins, self.balances()[0])
        landed = inside.argmax(0)
        self.scores = np.where(inside[-1], -0.9 * landed / self.rate + 0.5 * turn[-1, :, 1, 1] - 0.4 * self.helps - np.minimum(lively[-1], 1), -9.0)
        best = ties.highest(self.scores, 1e-6)
        self.kept(first, run, best)
        lands = first + int(landed[best])
        self.won, opens = lands / self.rate, lands + self.where(SHOWN)
        if opens > first + lasts:
            self.kept(first + lasts, self.falls.resumed(self.falls.held(best)).runs(opens - first - lasts, rests=True))
        # The floor opens, and it drops out of sight.
        lasts = math.ceil(0.5 * self.rate)
        some = slice(opens, opens + lasts)
        self.at[some] = self.at[opens - 1] - np.array([0, 0, fall.PULL / 2]) * ((np.arange(lasts) + 1) / self.rate)[:, None] ** 2
        self.turn[some], self.moved[some], self.size[some] = self.turn[opens - 1], self.moved[opens - 1], self.size[opens - 1]
        self.another(opens + lasts)

    def another(self, first):
        """The next one drops from above, from that frame on. It comes out of the sign over the box, squeezed small, and swells as it leaves the hatch."""
        dice, tall = self.dice, self.room.tall
        turn = about(2, dice.uniform(-0.6, 0.6, TRIES)) @ about(0, dice.uniform(-0.6, 0.6, TRIES)) @ about(1, dice.uniform(-0.8, 0.8, TRIES))
        at = np.array([*HATCH, tall + 0.20]) + dice.normal(size=(TRIES, 3)) * [0.05, 0.03, 0]
        run = self.falls.begin(at, turn, 0, dice.uniform(-1, 1, (TRIES, 3)) * [1.6, 1.6, 0.8], moved=self.moved[first - 1]).runs(self.frames - first, rests=True)
        self.kept(first, run, self.chosen(run, np.zeros(TRIES)))
        small = 0.26 / float(np.ptp(self.some, axis=0).max())
        self.size[first:] = small + (1 - small) * np.maximum.accumulate(np.clip((tall - 0.04 - self.at[first:, 2]) / 0.34, 0, 1) ** 0.8)
        self.drops = first / self.rate, (first + int(np.argmax(self.at[first:, 2] < tall - 0.75))) / self.rate

    def leans(self, lean, t):
        """How it's turned on the rim so many seconds after the claw has lost it. Beside leaning it turns a little to and fro."""
        return about(1, lean(t)) @ about(2, 0.14 * math.sin(1.7 * t) * min(t, 1)) @ about(0, 0.04 * math.sin(2.3 * t))

    def balances(self):
        """The hand that keeps it on the rim for a while and lets it go, and how many seconds after the claw has lost it. Each of the tries is pushed a little differently, and helped more than
        the one before it, as self.helps says. The one that needs least is the best."""
        room, body, wins, dice = self.room, self.body, self.wins, self.dice
        right, back, rim = room.chute
        more, goes = WINS if wins else LOSES
        lean = flowing((*SWAYS, *more))
        middle = float(self.some[:, 0].mean())
        under = self.some[np.abs(self.some[:, 0] - middle) < 0.022, 2]
        foot = np.array([middle, 0, float((under if len(under) else self.some[:, 2]).min())]) - body.middle
        nudges = dice.normal(size=(TRIES, 5)) * [2.2, 2.0, 3.6, 0.9, 0.7]
        # Its longest side goes through the hole first. Where the rest is too wide for that, it's squeezed a little on its way down.
        sides = np.ptp(self.some, axis=0)
        long = int(np.argmax(sides * [1, 1, 1.05]))
        longest, across = np.eye(3)[long], np.sort(np.delete(sides, long))
        hole = np.sort([right + room.wide, back + room.deep]) - 0.06
        fits = float(np.min(hole / across, initial=1))
        turned = min(fits, float(hole[0] / np.linalg.norm(across)))  # the same whichever way round it is
        stands = long == 2 and float(self.some[:, 2].max()) - foot[2] - body.middle[2] > 0.9 * (right + room.wide)  # too long to tip in head first, so its feet slip
        ends, down = goes + (0.34 if wins and stands else 0.06), []
        rim_ = np.array([right, self.home[1], 0])
        askew = fall.between(self.leans(lean, 0.0)[None], self.falls.turn[:1])  # how it hung in the claw, and how far beside the rim, which it only gives up little by little
        aside = self.falls.at[0] - rim_ + self.falls.turn[0] @ foot

        def path(t):
            """How it should be turned at that moment, and where the middle of its weight should be, but for its height."""
            left = 1 - min(t / 0.60, 1) ** 2 * (3 - 2 * min(t / 0.60, 1))
            turn = fall.turned(left * askew) @ self.leans(lean, t)
            return turn, rim_ + left * aside - turn[0] @ foot

        def hand(falls):
            t, many = falls.time, falls.many
            much = min(max((ends - t) / 0.12, 0), 1)
            slid = min(max((t - goes) / 0.30, 0), 1) if wins and stands else 0.0
            slid = slid * slid * (3 - 2 * slid)
            arm = np.einsum("kij,j->ki", falls.turn, foot)
            wanted, there = path(t)
            soon, then = path(t + 0.01)
            slips = there[0] - (wanted[0] @ body.middle)[0] - (right - room.wide) / 2  # how far the middle of its box is from that of the hole
            push = much * (110 * (there - [slips * slid, 0, 0] - falls.at) + 20 * ((then - there) / 0.01 - falls.speed)) * [1, 1, 0] + [0, 0, 8.5 * math.sin(math.pi * slid)]
            sunk, fast = rim + EDGE - 0.002 - falls.at[:, 2] - arm[:, 2], (falls.speed + fall.crossed(falls.spin, arm))[:, 2]
            push[:, 2] += much * (slid == 0) * (sunk > 0) * (700 * sunk - 26 * fast)  # what's thin would slip past the rim
            weighs = np.linalg.solve(falls.turn @ body.heavy @ np.swapaxes(falls.turn, 1, 2), fall.crossed(arm, np.array([0, 0, fall.PULL]))[..., None])[..., 0]  # what would make it topple
            gains = much * (64 * fall.between(falls.turn, wanted) + 14 * (fall.between(wanted, soon) / 0.01 - falls.spin) - 0.4 * min(t / 0.2, 1) * weighs)
            if many == 1:
                return push, gains
            if goes - 0.34 < t < goes + 0.06:
                window = math.sin(math.pi * (t - goes + 0.34) / 0.40) ** 2
                push, gains = push + window * nudges[:, 3:] @ np.eye(2, 3), gains + window * nudges[:, :3]
            if t < goes - 0.2:
                down.clear()  # another round of tries has begun
            late = min(max((t - goes + 0.1) / 0.3, 0), 1) * self.helps[:, None]
            if wins and t > goes - 0.1:
                way = np.einsum("kij,j->ki", falls.turn, longest)
                if not down:
                    stays = stands or self.helps[0] >= 2  # feet first, or whichever way it stands if nothing else has helped
                    down.append(np.where(way[:, 2] < 0, -1.0, 1.0) if stays else np.where(way[:, 0] < 0, -1.0, 1.0))  # the end that's over the hole goes down
                aims = fall.crossed(way, down[0][:, None] * [0, 0, 1.0])
                if stands and slid < 1:  # a leg that's hooked over the rim has to come over it
                    over = np.clip(rim + 0.05 - falls.at[:, 2] - (body.ends @ np.swapaxes(falls.turn, 1, 2))[..., 2].min(1), 0, None)
                    push[:, 2] += np.clip(self.helps - 0.5, 0, 1) * (220 * over - 16 * falls.speed[:, 2] * (over > 0))
                down_ = (falls.at[:, 2] + (body.ends @ np.swapaxes(falls.turn, 1, 2))[..., 2].min(1))[:, None]
                late = late * np.clip((down_ - 0.03) / 0.10, 0, 1)  # once it's down it lies as it likes
                push = push + late * (60 * ([(right - room.wide) / 2, (back - room.deep) / 2, 0] - falls.at + (falls.turn @ body.middle) * falls.scale[:, None]) - 7 * falls.speed) * [1, 1, 0]
                gains = gains + late * ((45 if stands else 70) * aims - 5 * falls.spin) * (min(max((t - goes - 0.12) / 0.25, 0), 1) if stands else 1)
                deep = np.maximum(np.clip((rim + 0.42 - falls.at[:, 2]) / 0.34, 0, 1) * min((t - goes + 0.1) / 0.40, 1), min(max((t - goes - 0.20) / 0.35, 0), 1))  # or it still sits there like a lid
                falls.scale = 1 - (1 - fits + (fits - turned) * np.clip(self.helps - 1, 0, 1)) * deep * deep * (3 - 2 * deep)
                push = push - [0, 0, 7.0] * late * min(max((t - goes - 0.25) / 0.2, 0), 1)
                if self.helps[0] >= 2:  # nothing else has helped, so it's lifted over the rim, and the walls of the chute come after it
                    share = min(max((t - goes) / 0.50, 0), 1)
                    share = share * share * (3 - 2 * share)
                    falls.high = room.wide + (right - room.wide) * share - 0.012, room.deep + (back - room.deep) * share - 0.012, 99
                    over = np.clip(rim + 0.04 - falls.at[:, 2] - ((body.ends @ np.swapaxes(falls.turn, 1, 2))[..., 2] * falls.scale[:, None]).min(1), 0, None) * (share < 1)
                    push[:, 2] += 300 * over - 22 * falls.speed[:, 2] * (over > 0)
            elif not wins and goes < t < goes + 0.7:
                push = push + np.minimum(self.helps, 2)[:, None] * [9.0, 0, 5.0] * math.sin(math.pi * (t - goes) / 0.7) ** 2  # so that it comes away from the rim
                if self.helps[0] >= 1:  # whatever of it still hangs down into the chute has to come over the rim
                    corners = body.ends @ np.swapaxes(falls.turn, 1, 2) + falls.at[:, None]
                    over = np.clip(rim + 0.03 - np.where(corners[..., 0] < right, corners[..., 2], 9).min(1), 0, None)
                    push[:, 2] += np.minimum(self.helps - 1, 1) * (150 * over - 16 * falls.speed[:, 2] * (over > 0))
            return push, gains

        return hand, goes

    def chosen(self, run, helps):
        """Which of the tries comes to rest best: all of it among the toys and none of it over the chute, with its face to us, where the claw gets at it, and soon."""
        at, turn, _, lively, _ = run
        right, back, _ = self.room.chute
        scores = []
        for k in range(at.shape[1]):
            if not np.isfinite(at[:, k]).all() or at[:, k, 2].min() < 0 or at[-1, k, 2] > 1.3:  # it left the machine
                scores.append(-9.0)
                continue
            flies = max(float(at[:, k, 2].max() - at[0, k, 2]) - 0.12, 0)  # nobody jumps up by themselves
            stirs = np.flatnonzero(lively[:, k] > 0.03)
            late = max(((stirs[-1] if len(stirs) else 0) + 1 - len(lively)) / self.rate + 0.4, 0)
            seen = (self.some[::5] - self.body.middle) @ turn[-1, k].T + at[-1, k]
            over = float(((seen[:, 0] < right + 0.01) & (seen[:, 1] < back)).mean())
            _, opened, loose, _ = self.taken(at[-1, k], turn[-1, k])
            x = float(at[-1, k, 0])
            scores.append(2.0 * (at[-1, k, 2] > 0.05) - 2.0 * min(over * 6, 1) + 1.1 * turn[-1, k, 1, 1] + 0.25 * turn[-1, k, 2, 2] + 0.9 * min(x, 0.42) - 0.6 * max(x - 0.55, 0)
                          - 0.6 * max(float(opened.max()) - 0.7, 0) - 2.2 * max(loose - 0.15, 0) - 3 * flies - 2 * late - 0.35 * helps[k])
        self.scores = np.array(scores)
        return ties.highest(self.scores, 1e-6)

    def lies_until(self, frame):
        """From the beginning of the round it lies where it lay at the end."""
        self.at[:frame], self.turn[:frame], self.moved[:frame], self.size[:frame] = self.at[-1], self.turn[-1], self.moved[-1], self.size[-1]

    def lifted(self):
        """The claw takes it from where it lies and carries it over to the rim, where it has to be as it was when it began to fall."""
        first, last = self.where(DOWN), self.lost
        at, turn = self.at[0].copy(), self.turn[0].copy()
        hub, _, _, spot = self.taken(at, turn)
        begins = spot, turn @ (spot - self.body.middle) + at - hub, float(np.linalg.norm(fall.between(turn[None], np.eye(3)[None])))
        self.falls.begin(at, turn, moved=self.moved[0]).calm[:] = 1
        self.kept(first, self.falls.runs(last - first, self.holds(self.path, first, begins)))
        some = np.arange(first, last)
        share = eased(some / self.rate, (CARRIES, 0), (SLIPS, 1))[:, None]
        self.at[some] += share * (self.leaves[0] - self.falls.at[0])
        self.turn[some] = fall.turned(share * fall.between(self.falls.turn[:1], self.leaves[1][None])) @ self.turn[some]
        self.moved[some] *= 1 - eased(some / self.rate, (UP, 0), (SLIPS, 1))[:, None, None]
