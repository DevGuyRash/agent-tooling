"""Plays a game file beside its original and says what stays behind."""

import json
import sys

from gde import proof

original, made, *names = sys.argv[-4:]
print("FOUND", json.dumps(vars(proof.played(original, made, set(names)))))
