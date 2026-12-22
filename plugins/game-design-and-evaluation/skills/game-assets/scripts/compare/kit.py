"""What several of the ways of comparing are drawn with, besides what's in figures/kit.py."""
from figures.kit import Gap, Stack, Words, heading
from paper import Box


class Opens(Box):
    """What a page begins with, for a part that writes the page's name itself. Such a part goes from edge to edge, or the page would put a name over it, so it keeps the margins."""

    def __init__(self, box):
        self.box = box

    @staticmethod
    def margin(wide):
        return round(wide * 0.06)

    def tall(self, page, wide):
        return self.box.tall(page, wide - 2 * self.margin(wide))

    def put(self, page, x, y, wide):
        self.box.put(page, x + self.margin(wide), y, wide - 2 * self.margin(wide))


def headed(title, says):
    """A heading with a sentence that has to be read, under it and not beside it, where it would be left out for want of room."""
    return Stack(heading(title), Gap(6), Words(says, "note", most=4))


class OnPhone(Box):
    """What only a phone's page shows, such as a sentence that stands beside the heading on a wide one."""

    def __init__(self, box):
        self.box = box

    def tall(self, page, wide):
        return self.box.tall(page, wide) if wide < 1000 else 0

    def put(self, page, x, y, wide):
        if wide < 1000:
            self.box.put(page, x, y, wide)
