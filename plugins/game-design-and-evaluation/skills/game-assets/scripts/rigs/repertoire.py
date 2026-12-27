"""Which of a model's own movements play in a film, in what order and how often. Plain Python, so that it can be settled before a scene is open.

Only what goes on and on in a game is repeated, as standing and walking are. Whoever is hurt is hurt once, and whoever falls falls last. A film opens
and ends on the calmest of the movements that go on, so its first picture is the model as one meets it, and the last leads back into it.
"""
from __future__ import annotations

import re
from typing import NamedTuple

WHOLE = "Timeline"  # what the movement of a scene is called that was made as one and has no name
STAYS = 0.7  # seconds to look at how a movement ended that doesn't end where it began
RESTS = 2.0  # and about how long to stay after each where nothing goes on in between
LEAST = 2.4  # how long one that goes on is watched

# What the names of movements tell. Each is read word by word, so 'Take01_WalkCycle' is a walk.
CALM = {"idle", "idles", "idling", "breathe", "breathing", "breath", "stand", "standing", "wait", "waiting", "hover", "hovering", "float", "floating", "rest", "resting", "sleep", "sleeping", "sit", "sitting"}
ONWARD = {
    "walk", "walking", "run", "running", "jog", "trot", "trotting", "gallop", "sprint", "scurry", "crawl", "crawling", "sneak", "strafe", "fly", "flying", "flight", "glide", "swim", "swimming", "ride", "riding", "drive",
    "driving", "roll", "rolling", "loop", "looping", "cycle", "spin", "spinning", "rotation", "rotate", "sway", "dance", "dancing", "burn", "burning", "flicker", "flow", "flap", "play", "work", "working", "sing", "singing",
}
ONCE = {
    "attack", "hit", "hurt", "bite", "cast", "shoot", "slash", "strike", "stab", "punch", "kick", "throw", "block", "dodge", "react", "startle", "flinch", "damage", "jump", "hop", "land", "blink", "wink", "bow", "wave",
    "greet", "nod", "answer", "roar", "taunt", "cheer", "reload", "pick", "pickup", "use", "spawn", "open", "turn", "emote", "interact",
}
BACK = {"close", "closes", "closing", "shut", "off", "retract", "lower", "sheathe", "end", "stop", "out", "down"}  # what undoes another, so it comes after that
LAST = {"fall", "falls", "die", "dies", "dying", "dead", "death", "defeat"}  # nothing should come after these


class Movement(NamedTuple):
    """One of a model's own movements, as rigs.movements() tells them."""

    name: str
    seconds: float
    closes: bool  # whether it ends about where it began, so that it can go on and on


class Turn(NamedTuple):
    """One movement in a film."""

    name: str
    once: float  # seconds
    times: int = 1
    stays: float = 0.0  # seconds its last pose is held
    back: bool = False  # whether it runs backwards
    begin: float = 0.0  # from which share of it on, and up to which. Where both are the same it stands still at that moment for as long as it stays
    end: float = 1.0
    cuts: bool = False  # whether it's there at once, where otherwise it comes in over a moment

    @property
    def seconds(self):
        return self.once * (self.end - self.begin) * self.times + self.stays


def times(seconds, once):
    """How many whole times something that takes this long goes round in about so many seconds."""
    return max(1, round(seconds / once))


def seconds(turns):
    return sum(turn.seconds for turn in turns)


def rank(movement):
    """Where a movement belongs in a film: 0 calm, 1 goes on, 2 nobody knows, 3 happens once, 4 undoes another, 5 last."""
    words = {word.lower() for word in re.findall(r"[A-Z]?[a-z]+|[A-Z]+", movement.name)}
    if words & LAST:
        return 5
    if words & BACK:
        return 4
    if movement.closes and words & CALM:
        return 0
    if movement.closes and words & ONWARD:
        return 1
    return 2 if movement.closes and not words & ONCE else 3


def programme(movements, wanted, only=None):
    """What to play in a film of about so many seconds, as Turns. seconds() of them is how long that takes, which is as near to what was wanted as whole
    movements come. Where they don't all fit, the calm ones and those that go on come first.
    only: the name of the one to play, as often as there's time for."""
    movements = [movement if isinstance(movement, Movement) else Movement(*movement) for movement in movements]
    if only is not None:
        one = next(movement for movement in movements if movement.name == only)
        if rank(one) < 3:
            return [Turn(one.name, one.seconds, times(wanted, one.seconds))]
        turn = Turn(one.name, one.seconds)
        return _resting([turn] if one.closes else [turn, turn._replace(back=True)], wanted)
    if len(movements) < 2:
        return programme(movements, wanted, movements[0].name) if movements else []
    ranked = sorted(movements, key=rank)
    steady = [one for one in ranked if rank(one) < 2] or [one for one in ranked if rank(one) == 2][:1]
    if not steady:
        fit, left = [], wanted
        for one in ranked:
            if one.seconds + STAYS <= left * 1.1 or not fit:
                fit.append(Turn(one.name, one.seconds))
                left -= one.seconds + STAYS
        return _resting(fit, wanted)
    main, others = steady[0], [one for one in ranked if one is not steady[0]]
    left, middle = wanted - 2 * main.seconds, []
    for one in others:
        turn = Turn(one.name, one.seconds, times(LEAST, one.seconds)) if one in steady else Turn(one.name, one.seconds, stays=0.0 if one.closes else STAYS)
        if turn.seconds <= left * 1.1 or not middle and turn.seconds <= left * 1.5:
            middle.append(turn)
            left -= turn.seconds
    if not middle:
        return programme([main], wanted, main.name)
    turns = [Turn(main.name, main.seconds), *middle, Turn(main.name, main.seconds)]
    going = [i for i, turn in enumerate(turns) if turn.name in {one.name for one in steady}]
    while nearer := [i for i in going if abs(left - turns[i].once) < abs(left)]:  # what's left goes to those that go on, to the one that had the least first
        i = min(nearer, key=lambda i: turns[i].seconds)
        left -= turns[i].once
        turns[i] = turns[i]._replace(times=turns[i].times + 1)
    return turns


def _resting(turns, wanted):
    """Movements that each happen once, round and round, with as long a rest after each as makes it come out even."""
    moving = sum(turn.once for turn in turns)
    rounds = times(wanted, moving + RESTS * len(turns))
    rest = max((wanted / rounds - moving) / len(turns), STAYS)
    return [turn._replace(stays=rest) for turn in turns] * rounds
