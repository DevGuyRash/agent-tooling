"""Runs the tests of one file or several, or a part of them, as GitHub does: part.py show 2/3. Such a part takes every third test, so what takes long is spread out, and none is left out wherever a
new one is added."""

import sys
import unittest


def each(suite):
    for one in suite:
        yield from each(one) if isinstance(one, unittest.TestSuite) else [one]


def part(names, k=1, n=1):
    return list(each(unittest.defaultTestLoader.loadTestsFromNames([f"test_tools_{name}" for name in names])))[k - 1 :: n]


if __name__ == "__main__":
    names = sys.argv[1:]
    which = map(int, names.pop().split("/")) if "/" in names[-1] else ()
    tests = part(names, *which)
    if not tests:
        sys.exit("there are no such tests")
    sys.exit(not unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(tests)).wasSuccessful())
