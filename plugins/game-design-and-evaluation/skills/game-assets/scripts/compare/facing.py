"""Has things that were built facing another way than what they're held against turned, so that all of them show the same side. Plain Python."""
import compare
from figures.numbers import reaches, seen_from

TURNS = 0, 90, 180, 270


def face(ask, models, works, prints):
    """For several things in the same versions: turns the later versions of each to face as its first one does, where that's plain to see."""
    view = seen_from(ask)
    for some in compare.sets(models).values():
        first, *others = some.values()
        if not others:
            continue
        views = []
        for model in (first, *others):
            each = []
            for turn in TURNS[: 1 if model is first else None]:
                model.turn = turn
                each.append([view[0] + turn, view[1], squared(reaches(model, view))])
            views.append(each)
        turns = works.call("compare._differ:turned", [model.file for model in (first, *others)], dict(views=views, engine=works.engine))
        for model, turn in zip((first, *others), turns):
            model.turn = turn


def squared(box):
    """A square around it that stands on the same floor, so that a long picture and a tall one can be laid over each other."""
    left, foot, right, top = box
    side, middle = max(right - left, top - foot), (left + right) / 2
    return [round(value, 6) for value in (middle - side / 2, foot, middle + side / 2, foot + side)]
