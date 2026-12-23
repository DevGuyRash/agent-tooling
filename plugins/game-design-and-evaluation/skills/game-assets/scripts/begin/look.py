"""NAME: sea green on warm paper.

A look for the pages of show.py that works as it stands. It dresses the page and not the model. Change one thing after another, and look each time:

    python3 show.py fox.glb --with FILE --look NAME --quality draft      a page in it
    python3 show.py --check FILE                                         whether it can be read and holds pages of any kind
    python3 show.py --new look                                           what may stand in here
"""

LOOK = dict(
    says="sea green on warm paper, with the light of a window on it",
    ground="#ecdfc6",  # what the page is made of
    type="#14655f",  # what its name and its headings are painted in. All other colours follow from these two
    letters="serif",
    lit=[(0.25, 0.1, 0.8, 0.6, "#fff6e0", 0.8), (0.9, 0.7, 0.7, 0.6, "#e6c9a8", 0.5)],  # lights on the ground: across, down, how wide, how tall, their colour, how strong
)
