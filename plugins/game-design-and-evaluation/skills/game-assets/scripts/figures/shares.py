"""What something is made up of, as one long bar: how long each stage of its making took, and what fills its file. Several models are drawn on one scale, so that the bars can be compared."""
import joined
from paper import type as letters
from photo import coats

from .dressed import figure
from .kit import Box, Gap, Stack, heading
from .numbers import across as width
from .numbers import cut

READ = ("photo.stages:shares",)


def bars(name, title, says, of, stage, lacks, named=lambda part: part):
    """A part that shows the shares of a number. of: what shares() calls it. named: what one of its shares is called here."""

    @figure(name, title, says, stages=(stage,), reads=READ, needs=lambda ask, models: "" if any(of in model.told["shares"] for model in models) else lacks)
    def shown(ask, models):
        held = [(model.name, model.told["shares"][of]) for model in models if of in model.told["shares"]]
        parts = list(dict.fromkeys(part for _, told in held for part, *_ in told["each"]))
        tints = dict(zip(parts, coats.apart(len(parts))))
        rows = [(model if len(models) > 1 else "", told["said"], [(named(part), tints[part], value, said) for part, value, said in told["each"]]) for model, told in held]
        return Stack(heading(title), Gap(14), Bars(rows))


class Bars(Box):
    """rows: (what's written before it, what all of it comes to, [(a share's name, its colour, how much it is, that in words)])."""

    def __init__(self, rows, thick=38):
        self.rows, self.thick = rows, thick

    def laid(self, page, wide):
        """Every bar as its shares, each with where it begins and how wide it is, and with those that are too narrow for their words in lines below, as many in one as there's room for."""
        style = page.style("note")
        long = lambda text: letters.width(text, style.face, style.size)
        most = max(sum(part[2] for part in parts) for _, _, parts in self.rows)
        for model, said, parts in self.rows:
            at, shown, lines, x = 0.0, [], [], 0.0
            for name, tint, much, words in parts:
                across = wide * much / most
                fits = max(long(name), long(words)) + 14 <= across
                shown.append((at, across, tint, name if fits else "", words))
                at += across
                if not fits:
                    needs = 24 + long(name) + 8 + long(words)
                    if not lines or x + needs > wide:
                        lines, x = [*lines, []], 0.0
                    lines[-1].append((x, tint, name, words))
                    x += needs + 30
            yield model, said, shown, lines

    def heights(self, page, wide):
        for model, said, shown, lines in self.laid(page, wide):
            under = 66 * any(name for *_, name, _ in shown)
            yield model, said, shown, lines, under, 40 + self.thick + 6 + under + 32 * len(lines)

    def tall(self, page, wide):
        return sum(tall + 26 for *_, tall in self.heights(page, wide)) - 26

    def put(self, page, x, y, wide):
        for model, said, shown, lines, under, tall in self.heights(page, wide):
            page.words(cut(page, model, "label", wide - width(page, said, "note") - 20) if model else said, x, y + 26, "label")
            if model:
                page.words(said, x + wide, y + 26, "note", align="right")
            for at, across, tint, name, words in shown:
                page.panel(x + at, y + 40, max(across - 3, 1), self.thick, tint, corner=min(5, across / 3))
                if name:
                    page.words(name, x + at, y + 40 + self.thick + 30, "note", "ink")
                    page.words(words, x + at, y + 40 + self.thick + 58, "note")
            for i, line in enumerate(lines):
                down = y + 40 + self.thick + 6 + under + 32 * i
                for at, tint, name, words in line:
                    page.disc(x + at + 7, down + 16, 14, tint)
                    page.words(words, x + at + 24 + page.words(name, x + at + 24, down + 23, "note", "ink") + 8, down + 23, "note")
            y += tall + 26


bars("hours", "How long it took", "the time that went into it, stage by stage, on one scale for all models", "time_in_each_stage", "making", "nobody kept a record of how long it took",
     joined.named)
bars("filling", "What fills its file", "how much of the file is pictures, shape, skeleton and movement", "what_fills_it", "export", "only a .glb or .gltf file says what fills it")
