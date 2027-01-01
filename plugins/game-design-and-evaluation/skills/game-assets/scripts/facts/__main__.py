#!/usr/bin/env python3
"""Say what can be known about a model, or about any number of models side by side.
A .py model runs in Blender and builds the scene. Only name scripts you trust.

  facts                                      the name of every fact there is, by stage
  facts uv                                   what those of one stage mean. all takes every stage
  facts Fox.glb                              the ones to look at first
  facts Fox.glb --pick uv roughness shape    those of a stage or of a whole phase, or by name or pattern. all takes every one, and -shape leaves some out
  facts old.glb new.glb --pick all           side by side, as many as you like
  facts *.glb --pick all --differ 12         the twelve that tell them apart the most
  facts game/Fox.glb --against Fox.blend     how close a copy is to its original
  facts Fox.glb --design design.png          how close it is to the picture it's made from
  facts Fox.glb --timed waits.txt            how smoothly a game ran with it, from a list of how long each picture took
  facts Fox.glb --pick all --json            for a program
  facts Fox.blend --log uv by=Ada effort=high   note that work on a stage begins now, in a record beside the model, for the time it all took
  facts *.glb --pick all -slow               without the ones that take long, which the list marks with a ~
  facts Fox.glb --with budget.py             with a number of your own, which show.py --new number says how to write

Each comes with what it means. A ! marks a fault whatever the model is for, a – what it has nothing of, and a ? what couldn't be told, with the reason.
Opens .blend .glb .fbx .obj and so on, and pictures. Needs Blender on PATH, or BLENDER set to its executable.
"""
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
sys.path[0] = str(Path(__file__).resolve().parents[1])  # beside this file lie modules that share their name with others of these commands

from belongings import left_out  # noqa: E402
import facts  # noqa: E402
from facts import ask, limits  # noqa: E402
import look  # noqa: E402
import own  # noqa: E402
import record  # noqa: E402
import revisions  # noqa: E402
from typed import Reader  # noqa: E402


def parse(argv):
    p = Reader(prog="facts", description=__doc__, allow_abbrev=False)
    p.add_argument("files", nargs="*", type=revisions.model, metavar="FILE")
    p.add_argument("--pick", nargs="+", default=[], metavar="NAME", help=f"facts by name, stage, phase or pattern, or all. The stages are {', '.join(facts.STAGES)}")
    p.add_argument("--for", dest="roles", nargs="+", default=[], choices=limits.ROLES, help="what it's for, one for all or one for each, or else judged by its size and its bones")
    p.add_argument("--on", dest="target", choices=limits.TARGETS, default="pc", help="the machine it has to run on, a PC or console unless you say")
    p.add_argument("--against", type=revisions.model, metavar="MODEL", help="a model to hold each of them against, such as its original or an earlier version")
    p.add_argument("--design", metavar="PICTURE", help="the picture they are made from")
    p.add_argument("--measured", metavar="JSON", help="what sight.py measured in that picture")
    p.add_argument("--timed", metavar="LIST", help="how long each picture took while the game ran, in thousandths of a second, one to a line")
    p.add_argument("--log", nargs="+", metavar="WORD", help="write a line into the record of its making instead: a stage or a phase, on which work begins now, or what was done with minutes= or seconds= for how long "
                   "it took. Also what=, by=, effort=, tokens=, cost= in dollars, file= that came out, failed=yes and note=. The model needn't be there yet")
    p.add_argument("--with", dest="own", action="extend", nargs="+", default=[], metavar="FILE.py", help="numbers of your own to go with these. Such a file is a program, so only name one whose maker you trust")
    p.add_argument("--ground", action="store_true", help="count the floor or backdrop that a model was photographed on as part of it")
    p.add_argument("--differ", type=int, metavar="N", help="only the N facts that tell these models apart the most")
    p.add_argument("--within", type=float, default=300, metavar="SECONDS", help="how long each file may take before no other fact is begun, 300 unless you say. Ten minutes later it's given up")
    p.add_argument("--units", choices=("metric", "imperial"), default="metric")
    p.add_argument("--json", action="store_true", help="everything about each, for a program")
    # Whatever is to be left out begins with a dash, which argparse would take for an option.
    args = p.parse_args([f" {word}" if re.match(r"-[a-z_*]{2}", word) else word for word in argv])
    args.pick = [word.strip() for word in args.pick]
    names = [word for word in args.files if not Path(word).suffix]  # without a file, words are what to list
    if names and len(names) == len(args.files):
        args.pick, args.files = args.pick + names, []
    if args.log and not args.files:
        p.error("--log takes the model it's about")
    for file in filter(None, [*([] if args.log else args.files), args.against, args.design, args.measured, args.timed]):
        if not Path(file).is_file():
            p.error(f"no file at {file}")
    for file in filter(None, [*args.files, args.against]):
        if Path(file).suffix.lower() not in (*look.FORMATS.split(), *look.PICTURES):
            p.error(f"{file}: give a 3D file ({look.FORMATS}) or a picture")
    if args.differ is not None and len(args.files) < 2:
        p.error("--differ takes two models or more")
    return args


MARKS = "* is one of the first to look at. ~ takes long, a few seconds for every clip or million triangles. ? is worth knowing, and nothing here can tell it yet."


def sign(fact):
    return ("?" if not fact.find else "*" if fact.first else "") + ("~" if fact.slow else "")


def named():
    """Every name there is, by stage."""
    lines = []
    for phase, (about, stages) in facts.PHASES.items():
        lines.append(f"{phase.upper()}, {about}")
        for stage, what in stages.items():
            lines.append(f"  {stage} ({what}): " + (", ".join(sign(fact) + fact.name for fact in facts.FACTS.values() if fact.stage == stage) or "nothing yet"))
    return lines + ["", MARKS, "Ask for a stage to read what its facts mean, such as facts uv, or for all of them with facts all."]


def listed(names):
    """What these facts mean, by stage."""
    lines, stage = [], ""
    for fact in map(facts.FACTS.get, names):
        if fact.stage != stage:
            stage = fact.stage
            lines += ["", f"{stage.upper()}, {facts.STAGES[stage]}"]
        takes = f" Takes {facts.NEEDS[fact.takes]}." if fact.takes else ""
        lines.append(f"  {sign(fact):2} {fact.name}: {fact.means}.{takes}" + (f" {fact.beware}." if fact.beware else "") + (f" Not yet: {fact.yet}." if not fact.find else ""))
    return lines[1:] + ["", MARKS]


def mark(fact, known):
    return "!" if known.wrong else {"none": "–", "unknown": "?"}.get(known.state, " ")


def one(found, names, brief):
    """Everything about one model, a line for each fact. brief: put all that it has nothing of into one."""
    lines, stage, none = [f"{ask.shorter(found.file)}, judged as {limits.ROLES[found.role]}" if found.role else ask.shorter(found.file)], "", []
    for name in names:
        fact, known = facts.FACTS[name], found.known[name]
        if brief and known.state == "none":
            none.append(name)
            continue
        if fact.stage != stage:
            stage = fact.stage
            lines.append(stage.upper())
        said = known.note if known.state != "known" else known.said + (f" ({known.word})" if known.word else "") + (f", {known.note}" if known.note else "")
        lines.append(f"{mark(fact, known)} {name}: {said} · {fact.means}")
    return lines + ([f"– nothing to say of {', '.join(none)}. Ask for one by its name to read why"] if none else [])


def many(found, rows, brief):
    """Any number of models, a line for each fact with all of them in it. brief: put all that none of them has anything of into one."""
    lines = [f"{i} is {ask.shorter(model.file)}" + (f", judged as {limits.ROLES[model.role]}" if model.role else "") for i, model in enumerate(found, 1)]
    stage, none = "", []
    for row in rows:
        fact = facts.FACTS[row.name]
        if brief and all(known.state == "none" for known in row.known):
            none.append(row.name)
            continue
        if fact.stage != stage:
            stage = fact.stage
            lines.append(stage.upper())
        said = " | ".join(f"{mark(fact, known).strip()}{known.said}{f' ({known.word})' if known.word else ''}" for known in row.known)
        ends = f" · least {row.least + 1}, most {row.most + 1}" if row.least is not None and len(row.known) > 2 else ""
        lines.append(f"  {row.name}: {said}{ends} · {fact.means}")
    return lines + ([f"– nothing to say of any: {', '.join(none)}"] if none else [])


def log(files, words):
    """Add a line to the record of each of these models."""
    stage, more = words[0].strip().lower().replace(" ", "_").replace("-", "_"), {}
    stage = facts.ALSO.get(stage, stage)
    if stage not in facts.STAGES and stage not in facts.PHASES:  # whoever says no more than the phase is taken at their word
        raise ValueError(f"no stage is called {words[0]!r}. There are " + ". ".join(f"{phase}: {', '.join(stages)}" for phase, (_, stages) in facts.PHASES.items()))
    for word in words[1:]:
        key, equal, value = word.partition("=")
        if not equal:
            raise ValueError(f"{word!r} says nothing. Write it as key=value, such as by=Ada or what=\"folds of the coat\"")
        if key in ("minutes", "seconds", "tokens", "cost"):
            more["seconds" if key == "minutes" else key] = float(value) * (60 if key == "minutes" else 1) if key != "tokens" else int(float(value))
        else:
            more[key] = value.lower() not in ("no", "false", "0") if key == "failed" else value
    if then := next(filter(revisions.moment, files), None):
        raise ValueError(f"{revisions.name(then)} is over and done with, so there's nothing to note about it. Name the program as it is now")
    for file in files:
        if not record.note(file, stage, **more):
            raise OSError(f"can't write {ask.shorter(str(record.place_of(file) or record.beside(file)))}")
        print(f"noted in {ask.shorter(str(record.place_of(file)))}")
    return 0


def main(argv):
    args = parse(argv)
    try:
        if args.log:
            return log(args.files, args.log)
        args.own, others = own.told_from(args.own)
        args.files += others
        with own.brought(args.own):
            return told_of(args)
    except (ValueError, OSError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


def told_of(args):
    """Prints what was asked for, once what's their own is there."""
    if not args.files:
        print("\n".join(listed(facts.choose(args.pick)) if args.pick else named()))
        return 0
    found = facts.measure(args.files, args.pick, args.roles, args.target, args.units == "imperial", args.against, args.design, args.measured, args.timed, args.within, args.ground)
    if args.json:
        print(ask.as_json(found))
    else:
        told = [model for model in found if model.known]
        if len(told) == 1:
            print("\n".join(one(told[0], list(told[0].known), not args.pick)))
        elif told:
            print("\n".join(many(told, facts.differ(told, args.differ) if args.differ else facts.side_by_side(told), not args.pick)))
        long = sorted(((took, name) for model in found for name, took in model.slow.items()), reverse=True)
        if (total := sum(model.seconds for model in found)) > 10 and long:
            print(f"took {total:.0f} s, the longest " + ", ".join(f"{name} {took:.0f} s" for took, name in long[:4]))
    for file, names in {file: names for model in found for file, names in model.aside.items()}.items() if not args.json else ():
        print(left_out(ask.shorter(file), names))
    for model in found:
        if model.error:
            print(f"error: {ask.shorter(model.file)}: {model.error}", file=sys.stderr)
    return int(any(model.error for model in found))


if __name__ == "__main__":
    look.unwind()
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit("error: interrupted")
