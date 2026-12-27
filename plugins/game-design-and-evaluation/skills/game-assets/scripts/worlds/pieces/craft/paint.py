"""What pieces are painted with."""
import math


def surface(t, colour, rough=0.5, metal=0.0, height=None, **more):
    """Any solid thing, as t.surface(), but its relief grows with the piece. That is counted in the metres of the piece at size 1, so that a whale three times as large has the same skin."""
    return t.surface(colour, rough, metal, None if height is None else height * larger(t), **more)


def larger(t):
    """How many times its own size the piece is here, with all the groups it hangs in."""

    def measured():
        one = t.node("ShaderNodeVectorTransform", {"Vector": (1.0, 0.0, 0.0)}, vector_type="VECTOR", convert_from="OBJECT", convert_to="WORLD")["Vector"]
        return t.length(one) / t.place.unit

    return t.once("larger", measured)


def scratches(t, flat, wide, long, thick, some=0.4, turn=0.0):
    """Long scratches, up to 1 where one is. flat: a place on the skin unrolled, in metres. wide, long: how far apart they are at most, and how long. some: how many of them there are.
    turn: which way they all lean, in radians. Most of them have faded."""
    x, y = flat.x * math.cos(turn) - flat.y * math.sin(turn), flat.x * math.sin(turn) + flat.y * math.cos(turn)
    column = t.floor(x / wide)
    down = y / long + t.dice(t.vec(column, 3.7, turn * 9)) * 7
    luck, more = (t.dice(t.vec(column, t.floor(down), turn * 9 + shift), three=True) for shift in (0.5, 40.5))
    along = (t.fract(down) - 0.5) * long
    off = t.abs((t.fract(x / wide) - 0.5) * wide - (luck.x - 0.5) * wide * 0.5 - along * (luck.y - 0.5) * 0.3)
    reach = long * (0.10 + 0.28 * luck.z)
    return t.step(off, thick * 1.5, 0) * t.step(t.abs(along), reach, reach * 0.5) * (more.x < some) * t.step(more.y, 0.2, 1.0, 0.15, 1.0)
