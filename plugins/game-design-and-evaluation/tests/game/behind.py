"""Plays a game file beside its original and says what stays behind."""

import json
import sys

from gde import proof

print("FOUND", json.dumps(proof.played(*sys.argv[-2:])))
