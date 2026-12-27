"""Which of several wins where they're equally good. Plain numbers.

A sum comes out otherwise in its last digit, by the processor and by how many threads share it, and a fence, a wheel or whatever is alike on both sides is full of parts that are equally good. If that digit
settled which of them wins, the same command would give another picture on another computer, and two Blenders that draw for one film or one page wouldn't agree. So what's chosen by how much it counts for is
chosen here, without that digit, and the first of several equals wins.
"""
import numpy as np


def even(values, most=None):
    """Values to compare with each other in the way numpy does, rounded so far that equals are equal. most: about how large they can get, if that's known."""
    values = np.asarray(values, float)
    most = np.abs(values).max(initial=0, where=np.isfinite(values)) if most is None else most
    return (values + most).astype(np.float32)


def highest(values, alike=1e-7):
    """Which of these is highest, by its number, and of several that are equally high the first. alike: how much lower still counts as equal, as a share of the largest of them. What was measured in
    pictures differs by more than a last digit from one time to the next."""
    values = np.asarray(values, float).ravel()
    most = np.abs(values).max(initial=0, where=np.isfinite(values))
    return int(np.flatnonzero(values >= values.max() - alike * most)[0])


def highest_first(values):
    """The numbers of all of them from the highest down. Those that are equally high stay in the order they come in."""
    return np.argsort(-even(values), kind="stable")


def best(some, key, alike=1e-7):
    """The one of some things for which key() is highest."""
    some = list(some)
    return some[highest([key(one) for one in some], alike)]
