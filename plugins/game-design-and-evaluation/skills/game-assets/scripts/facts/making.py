"""How a model came about: the time each stage took, the tries, the cost and who made what. None of that can be read out of a model, so it's written down as it happens. record.py says how, and this says
what can be told from it. Plain Python.

Time counts for the stage that somebody began or noted last, up to the next line, and what commands did in the middle of it counts for it too. Where nothing is written for more than half an hour nobody can
tell whether that was work or a night's sleep, so it's named as such and not counted. Where nobody ever says what they begin, the time that leads up to a command counts for that command's stage."""
from datetime import datetime, timezone
import re

import belongings
import look
from record import END, beside, lines_in, near, stem, way

from .fact import Known, Nothing, fact
from .say import listing, span
from .stages import PHASES

GAP = 30 * 60  # seconds


# ---- reading it
def read(model):
    """Every line about a model, oldest first, with those about what it was made from."""
    lines = []
    for place in dict.fromkeys(place for path in way(model) for place in (near(path), *_measurings(path)) if place):
        for line in lines_in(place):
            try:
                lines.append(dict(line, at=datetime.fromisoformat(line["at"].replace("Z", "+00:00")).timestamp(), seconds=float(line["seconds"]) if "seconds" in line else None))
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
    lines.sort(key=lambda line: line["at"])
    who = {}
    for line in lines:  # whoever doesn't say who they are is taken to be whoever came before, who thinks as hard as before
        if "by" not in line:
            line.update({key: value for key, value in who.items() if key not in line})
        who = {key: line[key] for key in ("by", "effort") if key in line}
    return lines


def _measurings(path):
    """What sight.py noted beside a model, which it did before that had a name. It's about this one where no other model lies there."""
    if not path.parent.is_dir() or look.others(path):
        return []
    models = {stem(file) for file in path.parent.iterdir() if file.suffix.lower() in belongings.FILES}
    return [place for place in sorted(path.parent.glob("*" + END)) if place.name[:-len(END)] not in models and {line.get("stage") for line in lines_in(place)} == {"measuring"}]


def stretches(lines):
    """Every stretch of time as (the stage, who worked on it, how many seconds, whether that's known). The rule is at the top of this file."""
    begun = worker = now = None
    for line in lines:
        start, end, own, who = line["at"], line["at"] + (line["seconds"] or 0), line.get("stage", ""), _who(line)
        if now is not None and start > now and (begun or line["seconds"] is not None):
            yield begun or own, worker or who, start - now, start - now <= GAP
        if line["seconds"] is None or not by_a_command(line):  # a command in the middle of something doesn't end it
            begun = own
        now, worker = start if now is None else max(now, start), who
        if end > now:
            yield begun or own, who, end - now, True
            now = end


def by_a_command(line):
    """Whether a command did what a line tells, such as game.py. Whatever people note took their own time."""
    return bool(re.match(r"[\w-]+\.py\b", str(line.get("what", ""))))


def _who(line):
    return line["by"] + (f" at {line['effort']}" if line.get("effort") else "") if line.get("by") else ""


def time_by_stage(lines, known=True):
    """How many seconds went into each stage, or into a phase where nobody said more than that: {stage: seconds}, in the order they come. known: False for those of which nobody can tell whether they were work."""
    each = {}
    for stage, _, seconds, sure in stretches(lines):
        if sure == known:
            each[stage] = each.get(stage, 0) + seconds
    order = [name for phase, (_, stages) in PHASES.items() for name in (phase, *stages)]
    return {stage: each[stage] for stage in [*order, *sorted(set(each) - set(order))] if each.get(stage)}


# ---- and what it tells
def _lines(m):
    lines = m.keep("making", lambda: read(m.path))
    if not lines:
        raise Nothing(f"nobody kept a record of its making. It would be in {beside(m.path).name}, which the commands add to as they go", skipped=True)
    return lines


@fact("making", "Time in each stage", "how long the work on it took, by stage, as far as its record can tell", "seconds", "read", first=True, tells=True,
      beware="Where nothing was written down for more than half an hour nobody knows whether that was work. Such time isn't in the sum and stands beside it")
def time_in_each_stage(m):
    each, lost = (time_by_stage(_lines(m), known) for known in (True, False))
    order, gaps = (sorted(some, key=some.get, reverse=True) for some in (each, lost))
    told = [listing([f"{stage} {span(each[stage])}" for stage in order], 6)] * bool(each)
    told += [f"Nobody wrote anything down for {listing([f'{span(lost[stage])} after {stage} began' for stage in gaps], 4)}"] * bool(lost)
    whole = sum(each.values())
    return Known(whole, span(whole) + (f", and {span(sum(lost.values()))} nobody can tell" if lost else ""), ". ".join(told), each)


@fact("making", "From start to end", "how much time passed between the first line of its record and the last, nights and breaks included", "seconds", "read")
def from_start_to_end(m):
    lines = _lines(m)
    whole = max(line["at"] + (line["seconds"] or 0) for line in lines) - lines[0]["at"]
    day = lambda at: datetime.fromtimestamp(at, timezone.utc).date().isoformat()
    return Known(whole, span(whole), f"begun on {day(lines[0]['at'])}")


@fact("making", "Time commands took", "how long the computer worked on it by itself, while whoever makes it waited", "seconds", "read", better="less", beware="Whatever carries the name of a command, such as game.py")
def time_commands_took(m):
    each = {}
    for line in filter(by_a_command, _lines(m)):
        if line["seconds"]:
            each[line["what"]] = each.get(line["what"], 0) + line["seconds"]
    order = sorted(each, key=each.get, reverse=True)
    return Known(sum(each.values()), span(sum(each.values())), listing([f"{what} {span(each[what])}" for what in order], 4), each)


@fact("making", "Tries", "how many different versions of its files came out on the way", "count", "read", beware="Two are the same if they're the same to the last byte")
def tries(m):
    each = {}
    for line in _lines(m):
        if line.get("sum"):
            each.setdefault(line.get("file", ""), set()).add(line["sum"])
    return Known(sum(map(len, each.values())), note=listing([f"{name} {len(sums)}" for name, sums in sorted(each.items(), key=lambda one: -len(one[1]))], 4), each={name: len(sums) for name, sums in each.items()})


@fact("making", "Tries that failed", "steps nothing came of", "count", "read", better="less")
def tries_that_failed(m):
    failed = [line for line in _lines(m) if line.get("failed")]
    return Known(len(failed), note=listing([line.get("what", line.get("stage", "")) for line in reversed(failed)], 4))


@fact("making", "Cost", "what was paid for it, in dollars", "", "read", better="less", first=True, beware="Only what somebody wrote down")
def cost(m):
    return _used(m, "cost", lambda much: f"${much:,.2f}")


@fact("making", "Tokens", "how much text the models that worked on it read and wrote", "count", "read", better="less", beware="Only what somebody wrote down")
def tokens(m):
    return _used(m, "tokens", lambda much: f"{much:,.0f}")


def _used(m, what, say):
    each = {}
    for line in _lines(m):
        if isinstance(line.get(what), (int, float)):
            each[line.get("stage", "")] = each.get(line.get("stage", ""), 0) + line[what]
    if not each:
        raise Nothing(f"its record doesn't say any {what}")
    order = sorted(each, key=each.get, reverse=True)
    return Known(sum(each.values()), say(sum(each.values())), listing([f"{stage} {say(each[stage])}" for stage in order], 4), each)


@fact("making", "Made by", "who worked on it, whoever spent the most time first, and on which stages", "", "read", first=True)
def made_by(m):
    lines, each = _lines(m), {}
    for line in lines:
        if _who(line):
            each.setdefault(_who(line), {}).setdefault(line.get("stage", ""), 0.0)
    for stage, who, seconds, known in stretches(lines):
        if who and known:
            each[who][stage] = each[who].get(stage, 0.0) + seconds
    if not each:
        raise Nothing("its record doesn't say who")
    order = sorted(each, key=lambda who: -sum(each[who].values()))
    told = lambda who: f"{who} {span(sum(each[who].values()))} on {listing(sorted(each[who], key=each[who].get, reverse=True), 4)}"
    return Known(order, listing(order, 4), listing([told(who) for who in order], 3), each)
