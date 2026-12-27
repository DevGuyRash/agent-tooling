"""How much of a picture a model fills, and how large it gets in its place. Every look that draws a model asks here, so that none has to know what a rug looks like from the side. Plain
Python."""
from typing import NamedTuple

from photo import bounds

THIN = 0.03  # what has less width or height from somewhere counts as so much of the other, since nothing can be fitted by a side that's nothing


def lies(size):
    """Whether something lies flat, as a rug or a chess board does. It's best seen from above then, and how long it is says more than how tall."""
    return size[2] < 0.3 * min(size[:2])


class Fills(NamedTuple):
    """A box in metres, on the plane through the middle of a model's floor that faces whoever looks."""

    left: float
    foot: float
    right: float
    top: float

    @property
    def wide(self):
        return self.right - self.left

    @property
    def tall(self):
        return self.top - self.foot

    @property
    def shape(self):
        """How wide it is for each metre it's tall."""
        return self.wide / self.tall

    @property
    def middle(self):
        return (self.left + self.right) / 2

    @property
    def heart(self):
        """How high its middle lies."""
        return (self.foot + self.top) / 2

    def fit(self, wide, tall):
        """How many units long a metre can be for it to fit a place of that size."""
        return min(wide / self.wide, tall / self.tall)


def fills(points, around, up, far=0.0):
    """The box that a model fills, seen from there. points: the outermost ones, in metres from the middle of its floor. It has some width and some height whatever the model is: a rug from
    the side stands a little higher than it lies, and a blade from its edge is a little wider."""
    return solid(*bounds(points, around, up, far))


def solid(left, foot, right, top):
    """A box with some width and some height, whatever it had."""
    least = THIN * max(right - left, top - foot) or 1e-6
    aside = max(0.0, least - (right - left)) / 2
    return Fills(left - aside, foot, right + aside, max(top, foot + least))
