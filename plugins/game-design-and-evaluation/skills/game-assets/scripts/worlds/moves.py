"""What moves: one thing that is led along a way, and many small ones such as rain, sparks, fish and birds. They're where they began when the loop ends."""
from mathutils import Matrix
import numpy as np

from .floor import copied


def led(place, thing, seconds, spots, ahead, up=(0.0, 0.0, 1.0), start=0.0):
    """Leads a thing along a row of spots once in every loop, with its front (y minus) toward `ahead` and its top toward `up`, one of each for every spot or one for all. seconds: how long
    after it starts it's at each spot. start: when that is, as a share of the loop. After the last spot it goes back to the first, deep under everything and between two pictures."""
    spots = np.asarray(spots, float)
    back = -np.broadcast_to(np.asarray(ahead, float), spots.shape)
    back = back / np.linalg.norm(back, axis=1, keepdims=True)
    right = np.cross(back, np.broadcast_to(np.asarray(up, float), spots.shape))
    right /= np.linalg.norm(right, axis=1, keepdims=True)
    turns = []
    for columns in zip(right, back, np.cross(right, back)):
        turns.append(Matrix(np.column_stack(columns)).to_euler(*(("XYZ", turns[-1]) if turns else ())))
    rows, blink = np.column_stack([spots, np.array(turns)]), 0.05 / place.fps
    seconds, rows = [*seconds, seconds[-1] + blink, seconds[-1] + 2 * blink], np.concatenate([rows, [rows[-1] - [0, 0, 1e5, 0, 0, 0], rows[0]]])
    for part in range(3):
        place.act(thing, "location", list(zip(seconds, rows[:, part])), start, part=part, how="LINEAR")
        when = place.act(thing, "rotation_euler", list(zip(seconds, rows[:, 3 + part])), start, part=part, how="LINEAR")
    return when


def swarm(place, group, path, count, size=1.0, which=None, heads="Y", way=None, grows=None, tells=None, name="swarm", airy=False, **notes):
    """Copies that move. path(t, when): where a copy is at that share of the loop, which has to end where it began. t.note(name) reads what `notes` says of each copy.
    heads: the side of the thing that goes first, or None to leave it as it is. way(t, when): where it's going, worked out from the path unless you say, or a turn of its own if heads is None.
    grows(t, when): how large it is just then, as a share of its size. tells: more about each copy just then, by name, for its material to read with t.note(name, copy=True)."""
    size = np.asarray(size, np.float32)
    size = np.broadcast_to(size[:, None] if size.ndim == 1 and len(size) == count else size, (count, 3))
    which = place.dice.integers(0, len(group.objects), count) if which is None else np.asarray(which)

    def write(t, points):
        now = t.loop
        there = path(t, now)
        points = t.node("GeometryNodeSetPosition", {"Geometry": points, "Position": there})[0]
        grown = grows(t, now) if grows else None
        for told, worked_out in (tells or {}).items():
            points = t.node("GeometryNodeStoreNamedAttribute", {"Geometry": points, "Name": told, "Value": worked_out(t, now)}, data_type="FLOAT")[0]
        if heads is None:
            return points, way(t, now) if way else t.vec(0, 0, 0), grown
        going = way(t, now) if way else path(t, now + 1e-3) - there
        if heads == "Z":
            return points, t.node("FunctionNodeAlignRotationToVector", {"Vector": going}, axis="Z")["Rotation"], grown
        level = t.node("FunctionNodeAlignRotationToVector", {"Vector": t.vec(going.x, going.y, 0)}, axis=heads, pivot_axis="Z")["Rotation"]
        return points, t.node("FunctionNodeAlignRotationToVector", {"Rotation": level, "Vector": going}, axis=heads, pivot_axis="X")["Rotation"], grown

    return copied(place, group, name, np.zeros((count, 3)), dict(size=size, which=which, **notes), write, airy)


def drift(place, group, count, box, goes, middle=None, sway=0.0, every=4.0, vary=0.25, size=1.0, streaks=False, spins=0.0, turn=None, name="drift"):
    """Things blown through a box, which come in again at the other side: rain, snow, dust, sparks. box: its three sizes. goes: metres a second each way.
    vary: how much their speeds differ. sway: how many metres they swing to and fro, in `every` seconds. streaks: they lie along their way. spins: turns a second. turn: three angles
    that all of them keep."""
    box, goes, count = np.asarray(box, np.float32), np.asarray(goes, np.float32), max(1, round(count * place.detail))
    middle = np.array([0, 0, box[2] / 2]) if middle is None else np.asarray(middle)
    speeds = goes * (1 + vary * (place.dice.random((count, 1)) * 2 - 1))
    crossings = np.round(speeds * place.loop / box)  # whole times through the box in one loop, so that all are back where they began
    main = int(np.abs(goes).argmax())
    crossings[:, main] = np.where(crossings[:, main] == 0, np.sign(goes[main]), crossings[:, main])
    start, swing = place.dice.random((count, 3)), place.dice.random((count, 3))
    times = place.times(every)
    turning = np.round(spins * place.loop * (place.dice.random((count, 3)) * 2 - 1))

    def path(t, when):
        at = (t.fract(t.note("start", three=True) + t.note("crossings", three=True) * when) - 0.5) * tuple(box) + tuple(middle)
        if not sway:
            return at
        turn = (t.note("swing", three=True) + when * times) * (2 * np.pi)
        return at + t.vec(t.sin(turn.x), t.sin(turn.y), t.sin(turn.z) * 0.3) * sway

    def way(t, when):
        if turn is not None:
            return t.vec(*turn)
        if streaks:
            return t.note("crossings", three=True) * tuple(box / place.loop)
        return (t.note("swing", three=True) + t.note("turning", three=True) * when) * (2 * np.pi)

    return swarm(place, group, path, count, size, heads="Z" if streaks else None, way=way, name=name, airy=True, start=start, crossings=crossings, swing=swing, turning=turning)


def thrown(place, group, at, goes, born, lasts, pull=9.8, swells=1.0, slows=0.0, way=None, name="thrown", **more):
    """Things flung up once in every loop, which fall and are gone. at, goes: where each starts, and how many metres a second it goes which way. born: the second of the loop at which it
    starts, and lasts: for how many seconds it's there. pull: how fast it falls. slows: how much of its speed the air takes from it in a second. swells: how many times as large it is in the end.
    Its material reads with t.note("life", copy=True) how much of its time is over, from 0 to 1."""
    count = len(at)
    born, lasts = (np.broadcast_to(np.asarray(values, np.float32), count) for values in (born, lasts))
    age = lambda t, now: t.fract(now - t.note("born")) * place.loop
    life = lambda t, now: t.min(age(t, now) / t.note("lasts"), 1.0)

    def path(t, now):
        seconds = age(t, now)
        far = (1 - 2.718 ** (seconds * -slows)) / slows if slows else seconds
        return t.note("from", three=True) + t.note("goes", three=True) * far - t.vec(0, 0, seconds * seconds * (pull / 2))

    def grows(t, now):
        share = life(t, now)
        return t.mix(share, 1.0, swells) * (share < 1)

    return swarm(place, group, path, count, heads=None, way=way, grows=grows, tells=dict(life=life), name=name, born=born / place.loop % 1, lasts=lasts, goes=np.asarray(goes, np.float32), **{"from": np.asarray(at, np.float32)}, **more)
