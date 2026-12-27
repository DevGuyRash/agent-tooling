"""Keeps what read() found in a file, for a set-up that suits several models of which only one is open at a time. It's numbers and words and nothing that anybody could run, since such a file can come
from somebody else, and when it's read back everything in it has to be what it says it is."""
import json
import math
from pathlib import Path
import zipfile

import numpy as np

from .reading import Closer, Model, Move, Spot

# What there is one of for each point of a model: of what kind it is, f for numbers, i for whole ones and b for yes or no, and how many make one.
POINTS = dict(points="f3", normals="f3", colours="f3", area="f1", metal="f1", rough="f1", clear="f1", glow="f1", single="b1", worth="f1")
CLOSER = dict(apart="f1", piece="i1", thick="f1", stuff="i1", thing="i1", bone="i1")
NAMES = dict(stuff="stuffs", thing="things", bone="bones")  # the lists of names that these count in


def keep(model, path):
    """model: what read() gave of one model for films, which is all there is to know."""
    closer, moves = model.closer, model.moves
    spot = lambda one: one and dict(name=one.name, at=list(map(float, one.at)), reach=float(one.reach), toward=list(map(float, one.toward)))
    told = dict(name=model.name, scenery=bool(model.scenery), face=spot(model.face), spots=[spot(one) for one in model.spots], drawn=float(model.drawn), boned=bool(model.boned), names={name: list(getattr(closer, name)) for name in NAMES.values()},
                moves=[dict(name=move.name, seconds=float(move.seconds), closes=bool(move.closes), tips=[len(tips) for tips in move.tips]) for move in moves])
    lists = {name: getattr(model, name) for name in (*POINTS, "tips", "few")} | {name: getattr(closer, name) for name in (*CLOSER, "rims", "seams")}
    for i, move in enumerate(moves):
        lists |= {f"{i} spots": move.spots, f"{i} facing": move.facing, f"{i} stretched": move.stretched, f"{i} tips": np.concatenate(move.tips)}
    with open(path, "wb") as file:
        np.savez(file, told=np.frombuffer(json.dumps(told).encode(), np.uint8), **lists)


def kept(path):
    """The Model in such a file, or a ValueError where it isn't one that keep() could have written."""
    try:
        with np.load(path, allow_pickle=False) as file:
            return _checked({name: file[name] for name in file.files})
    except (ValueError, KeyError, TypeError, AttributeError, EOFError, zipfile.BadZipFile) as error:
        raise ValueError(f"{Path(path).name} doesn't hold what these commands measure of a model. With --fresh it's measured anew") from error


def _checked(lists):
    told = json.loads(bytes(_list(lists, "told", "u1")))
    many = len(lists["points"])
    names = {name: [_kind(one, str) for one in told["names"][name]] for name in NAMES.values()}
    of = {name: _list(lists, name, kind, many) for name, kind in {**POINTS, **CLOSER}.items()}
    for name, among in NAMES.items():
        _within(of[name], -1, len(names[among]))
    few = _within(_list(lists, "few", "i1"), 0, many)
    moves = []
    for i, one in enumerate(told["moves"]):
        ends = np.cumsum([_kind(count, int) for count in one["tips"]])
        spots, facing, stretched, tips = (_list(lists, f"{i} {name}", kind) for name, kind in dict(spots="f*3", facing="f*3", stretched="f*", tips="f3").items())
        if not len(ends) or min(one["tips"]) < 1 or ends[-1] != len(tips) or not spots.shape == facing.shape == (*stretched.shape, 3) == (len(ends), len(few), 3):
            raise ValueError("a movement that doesn't fit its points")
        moves.append(Move(_kind(one["name"], str), _number(one["seconds"]), _kind(one["closes"], bool), spots, facing, stretched, np.split(tips, ends[:-1])))
    closer = Closer(**{name: of.pop(name) for name in CLOSER}, rims=_list(lists, "rims", "f3"), seams=_list(lists, "seams", "f3"), **names)
    return Model(name=_kind(told["name"], str), tips=_list(lists, "tips", "f3"), scenery=_kind(told["scenery"], bool), face=told["face"] and _spot(told["face"]), spots=[_spot(one) for one in told["spots"]],
                 drawn=_number(told["drawn"]), boned=_kind(told["boned"], bool), closer=closer, few=few, moves=moves, **of)


def _list(lists, name, kind, many=None):
    """One of the lists of numbers. kind: as above, with a * for any count of them between. many: how many entries it has to have."""
    found, (sort, *wide) = lists[name], kind
    shape = found.shape
    fits = len(shape) == 1 + wide.count("*") + (wide[-1] == "3") and (wide[-1] != "3" or shape[-1] == 3) and many in (None, len(found))
    if found.dtype.kind != sort or not fits or sort == "f" and (np.isnan(found).any() or np.isinf(found).any() and name != "thick"):  # what can't be looked through is endlessly thick
        raise ValueError(f"no such {name}")
    return found


def _within(found, least, end):
    if len(found) and (found.min() < least or found.max() >= end):
        raise ValueError("a number that stands for nothing")
    return found


def _kind(value, sort):
    if type(value) is not sort:
        raise ValueError(f"{value!r} isn't a {sort.__name__}")
    return value


def _number(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"{value!r} is no number")
    return float(value)


def _spot(one):
    at, toward = (np.array([_number(value) for value in one[name]]) for name in ("at", "toward"))
    if at.shape != (3,) or toward.shape != (3,):
        raise ValueError("a place that isn't one")
    return Spot(_kind(one["name"], str), at, _number(one["reach"]), toward)
