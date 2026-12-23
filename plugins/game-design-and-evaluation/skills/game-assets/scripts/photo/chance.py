"""What's left to chance in a picture, such as the fine noise of light, goes by one number, so that the same call gives the same page. Runs inside Blender."""
import random

import numpy as np

SEED = 0


def start(seed):
    """Everything that's drawn from here on goes by this number."""
    global SEED
    SEED = seed
    random.seed(seed)
    np.random.seed(seed)


def dice(own=0):
    """Dice of one's own that always fall the same way for one seed. own: a number for whatever they're for, so that no two things get the same ones."""
    return np.random.default_rng([SEED, own])
