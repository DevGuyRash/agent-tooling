"""The picture a model is made from, or any other one, such as a photograph of the game: whether it can be measured and what it shows. Many facts of a model's surface can
be asked of a picture too, so the two can be held side by side."""
import math

from .fact import Known, Nothing, fact, np
from .say import length, listing


class Picture:
    """A picture file, and what several facts ask of it."""

    kind, role, until = "picture", "", math.inf

    def __init__(self, path, imperial=False, **given):
        from pathlib import Path

        self.path, self.imperial, self.given, self.kept, self.took = Path(path), imperial, given, {}, {}

    def graded(self, name, value):
        return None, ""

    def keep(self, name, find):
        """What find() gives, worked out for whoever asks first."""
        if name not in self.kept:
            self.kept[name] = find()
        return self.kept[name]

    @property
    def cut_out(self):
        """How solid each of its dots is, or None where all of them are."""
        import picture

        def find():
            solid = picture.load(self.path)[..., 3]
            return solid if (solid < 0.5).any() else None

        return self.keep("cut_out", find)

    @property
    def art(self):
        """Its colours, (rows, columns, 3). What's see-through lies on a colour that nothing in it has."""
        import picture

        def find():
            dots = picture.load(self.path)
            colour, solid = dots[..., :3], dots[..., 3:]
            shown = colour[solid[..., 0] > 0.5][:: max(1, colour.size // 300_000)]
            grounds = np.array([(1, 1, 1), (0, 0, 0), (0, 1, 0), (1, 0, 1), (0, 0, 1), (1, 1, 0), (0, 1, 1), (0.5, 0.5, 0.5)])
            ground = grounds[0] if self.cut_out is None or not len(shown) else grounds[np.array([np.percentile(np.linalg.norm(shown - one, axis=1), 1) for one in grounds]).argmax()]
            return colour * solid + ground * (1 - solid)

        return self.keep("art", find)

    @property
    def shown(self):
        """Which of its dots show anything, as rows. All of them do, but for what's cut out on nothing."""
        return np.ones(self.art.shape[:2], bool) if self.cut_out is None else self.cut_out > 0.5

    @property
    def dots(self):
        """The colour of every dot that shows anything."""
        return self.art[self.shown]

    @property
    def ink(self):
        """What isn't plain ground, as rows of dots."""
        import picture

        return self.keep("ink", lambda: ~picture.paper(self.art) if self.cut_out is None else self.cut_out > 0.5)

    @property
    def figures(self):
        """What stands apart on plain ground, each as (its box, its colours, what it covers there), and which three are the front, the side and the back, or None."""
        import picture

        return self.keep("figures", lambda: picture.sides(self.art))

    @property
    def figure(self):
        """The front of a sheet of sides, or else the largest figure, as (its box, its colours, what it covers there)."""
        found, three = self.figures
        if not found:
            raise Nothing("it's full to its edges, with no plain ground to tell a figure by")
        return found[three[0]] if three else max(found, key=lambda one: one[2].sum())

    @property
    def front(self):
        """How wide and how tall what it shows is, and what of that it covers."""
        covered = self.figure[2]
        return covered.shape[1], covered.shape[0], float(covered.mean())

    @property
    def colours_of_it(self):
        """Its colours as amounts of light, without the plain ground they stand on."""
        import picture

        def find():
            dots = self.art[self.ink] if self.ink.any() else self.dots
            return picture.to_linear(dots[np.linspace(0, len(dots) - 1, min(len(dots), 200_000)).astype(int)].astype(float))

        return self.keep("colours", find)


@fact("reference", "Size of the picture", "how many dots it has across and down", "", "read", of=("picture",), first=True)
def picture_size(m):
    tall, wide = m.art.shape[:2]
    return Known([wide, tall], f"{wide:,} x {tall:,} px")


@fact("reference", "Plain ground", "share of it that is one even ground, by which a tool can tell what stands in front of it. 0 is a picture full to its edges", "share", "measured", of=("picture",), first=True)
def plain_ground(m):
    return float(1 - m.ink.mean())


@fact("reference", "Figures", "things that stand apart from each other on its plain ground", "count", "counted", of=("picture",))
def figures(m):
    found, _ = m.figures
    if not found:
        raise Nothing("it's full to its edges, with no plain ground to tell them apart by")
    return len(found)


@fact("reference", "Shows its sides", "whether it's a sheet with the front, one side and the back equally tall, which can be laid over a model", "", "measured", of=("picture",), first=True)
def shows_its_sides(m):
    three = m.figures[1]
    return Known(bool(three), "yes" if three else "no")


@fact("reference", "Height of the figure", "how many dots tall what it shows is. The finest thing to be read off it is a dot or two", "dots", "measured", of=("picture",), first=True,
      beware="Of the front on a sheet of sides, and of the largest figure on any other")
def figure_height(m):
    tall = m.front[1]
    return Known(tall, note=f"one dot is {length(1.75 / tall)} on somebody of 1.75 m")


@fact("reference", "Cut off", "edges of the picture that what it shows runs into, so part of it can't be seen", "count", "measured", of=("picture",), better="less", first=True,
      beware="A ground, a shadow or a base that runs out of the picture counts too")
def cut_off(m):
    if m.ink.all() or not m.ink.any():
        raise Nothing("it's full to its edges, with no plain ground to tell a figure by")
    rims = dict(top=m.ink[0], bottom=m.ink[-1], left=m.ink[:, 0], right=m.ink[:, -1])
    names = [name for name, rim in rims.items() if rim.mean() > 0.004]  # a few stray dots are noise
    return Known(len(names), note="at the " + listing(names, 4) if names else "")


@fact("reference", "Its halves match", "how much of the figure's outline its left half shares with its right. Near 100% is a front or a back that can be built mirrored", "share", "measured", of=("picture",))
def halves_match(m):
    covered = m.figure[2]
    return float((covered & covered[:, ::-1]).sum() / (covered | covered[:, ::-1]).sum())


@fact("reference", "Flat colour", "share of what it shows that is one even colour from dot to dot. Much of it means flat drawing, little means paint or a photograph", "share", "measured", of=("picture",))
def flat_colour(m):
    art, ink = m.art, m.ink if m.ink.any() else np.ones(m.art.shape[:2], bool)
    even = np.zeros(ink.shape, bool)
    step = np.maximum(np.abs(np.diff(art, axis=0))[:, :-1].max(2), np.abs(np.diff(art, axis=1))[:-1].max(2))
    even[:-1, :-1] = step < 2.5 / 255
    return float(even[ink].mean())
