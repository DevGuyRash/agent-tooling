"""What's known of the places on a model that has more triangles than anybody measures the paint of. Here that's more than ten."""

import json
from pathlib import Path
import sys

import facts.model
from photo import stages
from photo.reading import Opened

facts.model.CLOSELY = 10
opened = Opened(Path(sys.argv[-1]))
print("LARGE " + json.dumps(dict(named=stages.named(opened), painted=stages.painted(opened))))
