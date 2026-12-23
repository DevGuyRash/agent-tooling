"""What two sides weigh, face to face: each number in the middle with what became of it, and a bar to either side that's as long as the number is large."""
from paper import Box, Words

from figures.numbers import across, bright, change, fitting, told_apart, total, turned

SAID = {"triangles": "triangles", "memory": "texture memory", "draws": "draw calls", "file": "on disk"}  # what's worth saying of a version, and how it's said
CHANGED = {"size": "tall", "bones": "bones", "clips": "movements", "materials": "materials"}  # and what is where it changed


def came_to(before, after):
    """What became of a number, in words. A model that had no pictures takes no memory for them."""
    a, b = (dict(number, amount=0) if number["amount"] is None and number["said"] in ("none", "–") else number for number in (before, after))
    if a["amount"] == 0 and b["amount"]:
        return "none before"  # which says more than that it's new
    if a["amount"] and b["amount"] == 0:
        return "none any more"
    return change(before, after)


class Tape(Box):
    """things: {a thing: {a version: the model}}. versions: the two sides, or more of them, which stand in columns then. Of several things it shows what each side comes to."""

    HIGH, MIDDLE = 62, (0.17, 0.34)  # units for each number, and how much of the width its name takes in the middle, on a wide page and on a narrow one

    def __init__(self, things, versions):
        whole = [some for some in things.values() if all(version in some for version in versions)]  # a sum that lacks something would lie
        self.versions, single = versions, len(things) == 1
        apart, alike = told_apart([some[version] for some in whole for version in versions]) if whole else ([], [])
        order, differ = [*SAID, *CHANGED], {id(row) for row in apart}
        self.rows = []  # each number as what a side comes to, for every side, and whether it's a sum
        for row in sorted((row for row in apart + alike if row[0]["name"] in SAID or single and row[0]["name"] in CHANGED and id(row) in differ), key=lambda row: order.index(row[0]["name"])):
            sides = [row[i :: len(versions)] for i in range(len(versions))]
            if row[0]["name"] in CHANGED and came_to(row[0], row[-1]) == "the same":
                continue
            self.rows.append([side[0] if single else dict(side[0], said=total(side) or "none", amount=sum(one["amount"] or 0 for one in side), load=None, word="") for side in sides])
        self.sums = not single
        self.note = Words(f"Added up over the {len(whole)} of {len(things)} that come in every version.", "note", align="middle") if whole and len(whole) < len(things) else None

    def tall(self, page, wide):
        return len(self.rows) * (self.HIGH if len(self.versions) == 2 else 40) + (self.note.tall(page, wide) + 16 if self.note else 0)

    def put(self, page, x, y, wide):
        (self.faced if len(self.versions) == 2 else self.listed)(page, x, y, wide)
        if self.note:
            self.note.put(page, x, y + self.tall(page, wide) - self.note.tall(page, wide), wide)

    def faced(self, page, x, y, wide):
        """Two sides, with the numbers between them. The words have the room they need, and the bars get what's left."""
        half = wide * self.MIDDLE[wide < 1000] / 2
        middle, reach = x + wide / 2, wide / 2 - half - 24
        every = [side["said"] for sides in self.rows for side in sides]
        size = fitting(page, every, "label", reach * 0.62) if every else 0
        room = reach - max((across(page, said, "label") for said in every), default=0) * size / page.style("label").size - 12
        for sides in self.rows:
            left, right = sides
            most, known = max(side["amount"] or 0 for side in sides) or 1, left["name"] in SAID
            for side, way in (left, -1), (right, 1):
                long, begins = max(3, room * (side["amount"] or 0) / most), middle + way * (half + 12)
                page.panel(min(begins, begins + way * long), y + 16, long, 14, bright(page, "grade0") if known and (side["amount"] or 0) < most else "soft", corner=3)
                page.words(side["said"], begins + way * (long + 12), y + 32, "label", size=size, align="left" if way > 0 else "right")
            page.words({**SAID, **CHANGED}[left["name"]], middle, y + 19, "note", "ink", align="middle")
            said = came_to(left, right)
            page.words(said, middle, y + 46, "label", self.colour(left, right), size=fitting(page, [said], "label", half * 2 - 8), align="middle")
            y += self.HIGH

    def colour(self, before, after):
        """Green for lighter. What a sum came to has no weight of its own, so there it's plain where it grew."""
        if self.sums:
            return "grade0" if (after["amount"] or 0) < (before["amount"] or 0) else "ink"
        return turned(before, after)

    def listed(self, page, x, y, wide):
        """More than two sides, each with its numbers under it."""
        wide /= len(self.versions)
        for sides in self.rows:
            texts = [f"{side['said']} { {**SAID, **CHANGED}[side['name']]}" for side in sides]
            for i, text in enumerate(texts):
                page.words(text, x + (i + 0.5) * wide, y + 30, "note", "ink", size=fitting(page, texts, "note", wide - 16), align="middle")
            y += 40
