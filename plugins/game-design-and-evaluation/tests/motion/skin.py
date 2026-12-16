"""One continuous surface without existing groups, bones or animation."""

from gde import lathe

lathe(
    [(0, 0), (0.12, 0.01), (0.16, 0.07)] + [(0.16 - 0.003 * i, 0.12 + 0.04 * i) for i in range(20)] + [(0.08, 0.99), (0, 1)],
    name="Fin",
    seg=16,
    smooth=False,
)
