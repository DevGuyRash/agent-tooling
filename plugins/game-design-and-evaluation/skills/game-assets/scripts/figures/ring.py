"""All of its sides at once: the same thing many times over in a ring on one floor, each a little further round."""
import math

from . import figure
from .kit import HERO, Box, Gap, Stack, bounds, heading, lost, stand

MANY, FEWEST = 9, 5  # odd numbers, so that the ones at the back stand between those in front
CLEAR_OF = 0.75  # how far apart the front ones stand at least, as a share of how wide one is, or else fewer stand there
AWAY = 0.62  # how large the one at the very back is beside the one in front
LOWEST, BROAD, HIGHEST = 9, 18, 35  # degrees up from which the ring is seen: as high as the model itself is best seen from, within these, and at least BROAD for a thing that's broader than tall, so that the back shows over the front
FAINT, CLEAR = 0.8, 100  # how much of the one at the very back is left, as if there were air between, and up to how many degrees round nothing is lost


@figure("ring", "All the way round", "the same model up to nine times in a ring on one floor, each turned a little further, so that it's seen from all round at once", reads=("photo.stages:body",), needs=lambda ask, models: lost(ask, models, "ring"), numbers=(), settings=dict(
    many=(MANY, "how many of it stand in the ring at most, best an odd number. Fewer do when they'd hide each other"),
    tall=(760, "how tall the one in front may get, in units of a page that is 1600 wide"),
))
def ring(ask, models):
    up = max(LOWEST, min(HIGHEST, (ask.view or HERO)[1]))
    return Stack(heading("All the way round"), Gap(10), *[Ring(model, up, ask.of("ring")) for model in models], gap=40)


class Ring(Box):
    def __init__(self, model, up, told):
        self.model, self.up, self.most = model, up, told.tall
        left, foot, right, top = bounds(model.outline, 0, up)
        if right - left > top - foot:
            self.up = max(up, BROAD)
        for many in range(max(1, told.many), 0, -2):
            self.stands(many)
            unit, out, _ = self.fit(1600)
            if many - 2 < FEWEST or math.sin(math.radians(360 / many)) * out > CLEAR_OF * self.broad * unit:
                break

    def stands(self, many):
        """Puts that many of it in the ring."""
        self.places = []  # from the back to the front: how many degrees round each stands, and how large it is there
        for i in range(many):
            angle = (i * 360 / many + 180) % 360 - 180
            self.places.append((angle, 1 - (1 - AWAY) * (1 - math.cos(math.radians(angle))) / 2))
        self.places.sort(key=lambda place: place[1])
        self.boxes = {angle: bounds(self.model.outline, -angle, self.up) for angle, _ in self.places}
        self.broad = max(box[2] - box[0] for box in self.boxes.values())

    def fit(self, wide):
        """How long a metre is for the one in front, how far the ring reaches to either side, and how far down."""
        tall = max(box[3] - min(box[1], 0) for box in self.boxes.values())
        most = self.most if wide > 1000 else self.most * 0.62
        unit = min(most / tall, 0.34 * wide / self.broad)
        out = max((wide - self.broad * unit * 0.85) / 2, 0)
        out = min(out, 1.9 * self.broad * unit)
        return unit, out, math.sin(math.radians(self.up)) * out

    def put(self, page, x, y, wide):
        unit, out, down = self.fit(wide)
        middle, floor = x + wide / 2, y + self.over(wide)
        for i, (angle, large) in enumerate(self.places):
            a = math.radians(angle)
            fade = 1 - (1 - FAINT) * max(0, abs(angle) - CLEAR) / (180 - CLEAR)
            stand(page, self.model, middle + math.sin(a) * out * (0.72 + 0.28 * large), floor + (math.cos(a) - 1) * down, unit * large, -angle, self.up, fade=round(fade, 3), z=1 + i / 100)

    def over(self, wide):
        """How far the front floor lies under the top."""
        unit, _, down = self.fit(wide)
        return max(self.boxes[angle][3] * unit * large + (1 - math.cos(math.radians(angle))) * down for angle, large in self.places)

    def tall(self, page, wide):
        unit, _, _ = self.fit(wide)
        return self.over(wide) + max(-min(self.boxes[angle][1], 0) * unit * large for angle, large in self.places) + 30
