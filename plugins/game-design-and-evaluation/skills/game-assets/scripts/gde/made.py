"""What lines.py finds out: which triangles came from which place in a program, gathered to as many as somebody can tell apart. Runs inside Blender."""
import ast
from functools import cached_property, lru_cache
import math
import os
from pathlib import Path
import sys
import tokenize

import numpy as np

import belongings
from gde import door, origins
from gde.nearest import Surface
import lines
from looks.survey.gauge import told
import measure
from measure import Problem
import revisions
import scene
import ties

MOST = 8  # lines with a colour of their own
LISTED = 24  # lines that are printed


def without(ob, heard):
    """Which place made the faces of an object that say nothing of it. A modifier can put others in the place of its own. A text or a curve has none that could carry anything, and there whatever made the
    object made those as well. Where it isn't clear, that's what is said."""
    ob = ob.original
    makers = [one for one in ob.modifiers if one.type in origins.MAKERS] or (list(ob.modifiers) if ob.type == "MESH" else [])
    if len(makers) == 1:
        return heard.modifiers.get((ob.session_uid, makers[0].persistent_uid), origins.UNKNOWN)
    return origins.UNKNOWN if makers or ob.type == "MESH" else heard.objects.get(ob.session_uid, origins.UNKNOWN)


class Model:
    """What a program built, in metres, and for each triangle the way through the program to what made it."""

    def __init__(self, path, near=None):
        door.LISTENS = True
        scene.load(path)
        if stage := door.set_aside(path):
            print(belongings.left_out(revisions.name(path), sorted(ob.name for ob in stage)))
        heard = origins.heard
        parts = measure.collect(carried=heard.name)
        kept = measure.within(parts, near) if near else {i: np.arange(len(part.corners)) for i, part in enumerate(parts)}
        offsets = np.cumsum([0] + [len(part.points) for part in parts])
        self.path, self.ways, self.near = path, heard.places, near
        self.points = np.concatenate([part.points for part in parts])
        self.faces = np.concatenate([parts[i].corners[some] + offsets[i] for i, some in kept.items()])
        # An object that another line copied shares the faces, or has the numbers of those it was copied from.
        made = [np.where(part.carried > 0, part.carried, without(part.owner, heard)) for part in parts]
        for i, part in enumerate(parts):
            if copy := heard.copies.get(part.owner.original.session_uid):
                made[i] = heard.copy(made[i], copy)
        self.everywhere = {step for i in np.unique(np.concatenate(made)) for step in self.ways[i]}
        self.made = np.concatenate([made[i][some] for i, some in kept.items()])
        used, corners = np.unique(self.faces, return_inverse=True)  # what's far off and left out mustn't count for how large this is
        self.points, self.faces = self.points[used], corners.reshape(-1, 3)
        self.part = np.repeat(list(kept), [len(some) for some in kept.values()])
        self.parts = [part.name for part in parts]
        a, b, c = self.points[self.faces].transpose(1, 0, 2)
        self.areas = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
        # Of each way through the program how many triangles it made and how large they are, and of each place which ways go through it.
        self.count, self.surface, self.passes = np.bincount(self.made, minlength=len(self.ways)), np.bincount(self.made, self.areas, len(self.ways)), {}
        for i in np.flatnonzero(self.count):
            for step in self.ways[i]:
                self.passes.setdefault(step, set()).add(int(i))

    def through(self, file, number):
        """The place that a line is, and which triangles it had a hand in."""
        there = {step for i in np.unique(self.made) for step in self.ways[i]}
        known = {step[0] for step in self.everywhere} | {str(self.path)}
        files = {str(self.path)} if not file else {one for one in known if Path(one).parts[-len(Path(file).parts):] == Path(file).parts}
        if not files:
            raise Problem(f"no code in a file called {file} made anything. Files that did: {', '.join(sorted(map(self.called, known)))}")
        if len(files) > 1:
            raise Problem(f"more than one file is called {file}. Say which: {', '.join(sorted(map(self.called, files)))}")
        file = files.pop()

        def told(some):
            lines = {step[1] for step in some if step[0] == file}
            return lines, number if number in lines else min((many, start) for start, end, many in calls(file) if start in lines and start <= number <= end)[1]

        try:
            lines, number = told(there)
        except ValueError:
            others = ", ".join(map(str, sorted({step[1] for step in there if step[0] == file}))) or "none"
            try:
                told(self.everywhere)
                raise Problem(f"line {number} of {self.called(file)} made nothing of {self.near}, but it did of the rest. Lines that did here: {others}")
            except ValueError:
                raise Problem(f"line {number} of {self.called(file)} made nothing that's still there. Lines that did: {others}") from None
        steps = [next((step for step in way if step[:2] == (file, number)), None) for way in self.ways]
        which = np.array([step is not None for step in steps])[self.made]
        return steps[self.made[which.argmax()]], which

    def called(self, file):
        """A file as it's called from the program's own folder."""
        return os.path.relpath(file, self.path.parent)

    def where(self, step):
        """A place in the program in words."""
        file, number, inside = step
        return ("" if file == str(self.path) else f"{self.called(file)} ") + f"line {number}" + ("" if inside.startswith("<") else f", in {inside}")


@lru_cache(None)
def code(file):
    """The lines of a file of code."""
    try:
        with tokenize.open(file) as text:  # which goes by what the file itself says of its letters, as Python does
            return [line.rstrip("\n").expandtabs(4) for line in text]
    except (OSError, SyntaxError, UnicodeDecodeError):
        return []


@lru_cache(None)
def calls(file):
    """Each call in a file of code, as the line where it begins, the one where it ends and how many it takes."""
    try:
        with open(file, "rb") as text:
            tree = ast.parse(text.read())
    except (OSError, SyntaxError, ValueError):
        return []
    return [(one.lineno, one.end_lineno, one.end_lineno - one.lineno) for one in ast.walk(tree) if isinstance(one, ast.Call)]


def until(step):
    """The line where the call ends that begins at a place."""
    return max((end for start, end, _ in calls(step[0]) if start == step[1]), default=step[1])


def said(step, most=120):
    """What stands at a place in the program, in one line."""
    text = " ".join(line.strip() for line in code(step[0])[step[1] - 1:until(step)]).replace("( ", "(").replace(", )", ")")
    return text if len(text) <= most else text[:most - 1] + "\u2026"


class Group:
    """Triangles that share the beginning of their way through the program."""

    def __init__(self, model, ways, at=None):
        self.model, self.ways = model, ways
        first = [model.ways[i] for i in ways]
        self.common = os.path.commonprefix(first)  # the steps that all of them share
        self.area, self.many = model.surface[ways].sum(), int(model.count[ways].sum())
        # The line that tells it from the others. By itself that's the one that called for it, which says more than what a helper does for everybody.
        self.call = self.common[max(0, len(self.common) - 2) if at is None else min(at, len(self.common) - 1)] if self.common else None
        self.work = self.common[-1] if self.common else None  # and the one where it was made, as far as that's a single one

    @cached_property
    def which(self):
        return np.isin(self.model.made, self.ways)

    @cached_property
    def parts(self):
        """The same by the first step where they part, or nothing if there's none. What a helper does isn't told apart where somebody else calls it too, or the same line would be there twice."""
        if len(self.ways) < 2:
            return []
        depth, next_ = len(self.common), {}
        for i in self.ways:
            next_.setdefault(self.model.ways[i][depth:depth + 1], []).append(i)
        if any(self.model.passes[step] - set(self.ways) for steps in next_ for step in steps):
            return []
        return [Group(self.model, some, depth) for some in next_.values()]

    @property
    def share(self):
        return 100 * self.area / max(self.model.surface.sum(), 1e-300)

    def size(self):
        some = self.model.points[self.model.faces[self.which]].reshape(-1, 3)
        return some.min(0), some.max(0)


def groups(model, most=MOST):
    """The lines that made it, the largest first. What one line called is told apart as long as there's room for it, or if there'd be hardly anything to tell apart otherwise."""
    found = [Group(model, [int(i) for i in np.flatnonzero(model.count)])]
    found = found[0].parts or found
    while True:
        found = [found[i] for i in ties.highest_first([one.area for one in found])]
        if most == math.inf:
            more = [part for one in found for part in one.parts or [one]]
            if len(more) > len(found):
                found = more
                continue
        one = next((one for one in found if one.parts and len(found) - 1 + len(one.parts) <= most), None) or next((one for one in found if one.parts and len(found) <= most / 2), None)
        if not one:
            return sorted(found, key=lambda one: one.call is None)
        found.remove(one)
        found += one.parts


def plain(value):
    """A number that can be typed again."""
    return f"{value:.4g}" if abs(value) >= 5e-7 else "0"


def numbers(place):
    return ", ".join(map(plain, place))


def describe(model, one, number, known, wanted):
    """What there is to say about one group, in three lines at most. known: the lines that were printed already, and aren't again. wanted: which of lines.STATS."""
    low, high = one.size()
    says = [f"{number}. {model.where(one.call)}: {said(one.call)}" if one.call else f"{number}. no line can be told"]
    if one.work != one.call:
        says.append(f"   made at {model.where(one.work)}" + ("" if one.work in known else f": {said(one.work)}"))
        known.add(one.work)
    stats = dict(triangles=f"{one.many:,} triangle{'s' * (one.many != 1)}", surface=f"{told(one.share)} % of the surface", size=f"{' x '.join(map(plain, high - low))} m", place=f"from ({numbers(low)}) to ({numbers(high)})")
    says.append("   " + ", ".join(stats[name] for name in lines.STATS if name in wanted).replace(" m, from", " m from"))
    return "\n".join(says)


def answer(model, triangle, at):
    """What made one triangle, with every call on the way there from the outside in."""
    way = model.ways[model.made[triangle]]
    print(f"({numbers(at)}) m, on {model.parts[model.part[triangle]]}")
    for step in way:
        print(f"  {model.where(step)}: {said(step)}")
    if not way:
        print("  no line can be told")


def main():
    path, *argv = sys.argv[sys.argv.index("--") + 1:]
    args = lines.parse(argv)
    door.KEEPS = args.ground
    try:
        model = Model(args.program, args.near)
        if args.at and len(args.at) == 3:
            to, far, triangle = (one[0] for one in Surface(model.points, model.faces).find(np.array([args.at])))
            answer(model, triangle, to)
            if far > 1e-4 * np.ptp(model.points[model.faces].reshape(-1, 3), axis=0).max():
                print(f"  the nearest surface to ({numbers(args.at)}), {plain(far)} m away from it")
            return
        from gde import marked

        if args.line:
            step, which = model.through(*args.line)
            found = [Group(model, [int(i) for i in np.unique(model.made[which])])]
            found[0].call = found[0].work = step
        else:
            found = groups(model, MOST if args.draws or args.at else math.inf)
        if args.at:
            hit = marked.Sheet(model, found, args).hit(args.at)
            if hit is None:
                raise Problem(f"nothing of the model is at {args.at[0]:g},{args.at[1]:g}. Give a dot on it in the picture that the same command draws without --at")
            return answer(model, *hit)
        known = set()
        for k, one in enumerate(found[:LISTED]):
            print(describe(model, one, k + 1, known, args.stats or lines.STATS))
        if more := found[LISTED:]:
            print(f"and {len(more)} more lines with {told(sum(one.share for one in more))} % of the surface. --near and --line show them")
        if args.draws:
            for note in marked.Sheet(model, found, args).draw(path):
                print(note)
    except (Problem, OSError, ValueError) as error:
        sys.exit(f"error: {error}")
