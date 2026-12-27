"""Its skeleton and its clips: what moves, how far and how fast, whether it holds together on the way, and where the moment lies that the player has to feel."""
from .fact import Known, Nothing, Unsure, fact, np
from .say import listing, quantity

LOOKS = "At eight moments spread evenly over each movement, and at up to eight more where it is quickest"


class Followed:
    """One clip at every frame of it, or at some 200 moments of a long one, by following many points of the model, the outermost of every part among them, and many places spread
    evenly over it. Holds only what came of that."""

    def __init__(self, m, name):
        from measure import bounds, collect, fps, moments, same_topology
        from .model import outermost

        clips, rest, spots = m.clips, m.subject.parts, m.spots(3000)
        start, end = clips.span(name)
        self.seconds = (end - start) / fps()
        self.times = (moments(clips, name, 181, 30) - start) / fps()
        if len(self.times) < 2:  # a single pose, which stands still
            self.times = np.array([0.0, 1 / fps()])
        before = np.cumsum([0] + [len(part.points) for part in rest])
        used = [np.unique(part.corners) for part in rest]
        step = max(1, sum(map(len, used)) // 5000)
        pick = np.concatenate([np.union1d(some[::step], some[np.r_[part.points[some].argmin(0), part.points[some].argmax(0)]]) + first for part, some, first in zip(rest, used, before)])
        self.of, here = m.of[spots.triangle], m.subject_corners[spots.triangle]
        places, spread, ends = [], [], []
        clips.play(name)
        for t in self.times:
            clips.seek(min(start + t * fps(), end))
            now = collect()
            if not same_topology(rest, now):
                clips.reset()
                raise Unsure(f"{name} gains or loses faces as it goes, so nothing can be followed through it")
            points = np.concatenate([part.points for part in now])
            places.append(points[pick])
            spread.append(np.einsum("ij,ijk->ik", spots.share, points[here]))
            ends.append(bounds(now))
        places, spread = np.array(places), np.array(spread)
        self.low, self.high = (np.array(end) for end in zip(*ends))  # the box around it at each of those times
        self.rim = outermost(places.reshape(-1, 3))  # and what sticks out the farthest at any of them
        self.stirred = np.linalg.norm(spread - spots.points, axis=2).max(0)  # how far each place on the surface gets from rest
        self.begins, self.moved = spread[0], spread[-1] - spread[0]  # where each is at first, and how far from there it is at the end
        owner = np.searchsorted(before, pick, side="right") - 1
        self.across = np.stack([np.linalg.norm(np.ptp(places[:, owner == i], axis=1), axis=1) for i in range(len(rest))], 1)  # how large each part is at each time

        def most(values, when):
            """The greatest of these, what it's on and when."""
            from measure import bone_at

            at, point = np.unravel_index(values.argmax(), values.shape)
            i = owner[point]
            return float(values[at, point]), f"{bone_at(rest[i].owner, int(pick[point] - before[i]))} in {name}, {when[at]:.2f} s in"

        steps = np.linalg.norm(np.diff(places, axis=0), axis=2)
        pace = steps / np.diff(self.times)[:, None]
        # A leap is a step far faster than the ones before and after it, which nothing with any weight ever makes.
        beside = np.maximum(np.pad(pace, ((1, 0), (0, 0)))[:-1], np.pad(pace, ((0, 1), (0, 0)))[1:])
        leaps = (pace > 4 * beside) & (steps > 0.02 * m.size)
        self.leaps = [most(np.where(leaps[at], steps[at], 0)[None], self.times[at + 1 : at + 2]) for at in np.flatnonzero(leaps.any(1))] if len(steps) > 2 else []
        still, run = steps.max(1) < 1e-4 * m.size, 0.0
        self.still = 0.0  # the longest it holds still
        for quiet, long in zip(still, np.diff(self.times)):
            run = run + float(long) if quiet else 0.0
            self.still = max(self.still, run)
        self.farthest = most(np.linalg.norm(places - m.subject_points[pick], axis=2), self.times)
        self.fastest = most(pace, (self.times[1:] + self.times[:-1]) / 2)

    def above(self, height):
        """For how many seconds all of it is higher than that."""
        lift = self.low[:, 2] - height
        a, b, long = lift[:-1], lift[1:], np.diff(self.times)
        part = np.where((a > 0) & (b > 0), 1.0, np.where((a > 0) | (b > 0), np.maximum(a, b) / np.maximum(np.abs(a - b), 1e-12), 0.0))
        return float((part * long).sum())


def _clips(m):
    if not m.clips.entries:
        raise Nothing("it has no movements")
    return list(m.clips.entries)


def _worst(each, notes=None):
    """The clip with the most of something, and all of them beside it. notes: what to say of each instead of its name."""
    name = max(each, key=each.get)
    return Known(each[name], note=(notes[name] if notes else f"in {name}") if each[name] else "", each=each)


@fact("animation", "Movements", "clips a game can play", "count", "counted", first=True, tells=True)
def clips(m):
    each = m.lasts
    return Known(len(each), skipped="" if each else "it has no movements", note=listing([f"{name} {seconds:.2f} s" for name, seconds in each.items()], 8), each=each)


@fact("animation", "Clips that loop", "movements that end where they began, so a game can play them round and round", "count", "measured", first=True,
      beware="To within a hundredth of its size. A strike or a death isn't meant to", slow=True)
def clips_that_loop(m):
    _clips(m)
    each = {name: motion.gap for name, motion in m.motions.items() if motion.gap is not None}
    if not each:
        raise Unsure("its shape gains or loses faces as it moves")
    open_ = sorted((name for name, gap in each.items() if gap > 0.01 * m.size), key=each.get, reverse=True)
    return Known(len(each) - len(open_), note="not " + listing([f"{name}, which ends {m.length(each[name])} away" for name in open_], 4) if open_ else "", each=each)


@fact("animation", "Farthest from rest", "how far any point of it gets from where it is at rest", "metres", "sampled", slow=True)
def farthest_from_rest(m):
    return _worst({name: clip.farthest[0] for name, clip in m.followed.items()}, {name: clip.farthest[1] for name, clip in m.followed.items()})


@fact("animation", "Fastest moment", "how fast its fastest point goes. In a strike that's when it lands", "metres a second", "sampled", first=True, slow=True)
def fastest_moment(m):
    return _worst({name: clip.fastest[0] for name, clip in m.followed.items()}, {name: clip.fastest[1] for name, clip in m.followed.items()})


@fact("animation", "Travels", "how far most of it ends up from where it started, over the ground", "metres", "sampled",
      beware="Walks and runs usually stay in place, and the game carries them. See walking_speed", slow=True)
def travels(m):
    return _worst({name: float(np.linalg.norm(np.median(clip.moved[:, :2], axis=0))) for name, clip in m.followed.items()})


@fact("animation", "Never moves", "share of its surface that stays still in every clip", "share", "sampled", beware="Moving less than a thousandth of its size counts as still", slow=True)
def never_moves(m):
    still = np.max([clip.stirred for clip in m.followed.values()], 0) < 0.001 * m.size
    of = next(iter(m.followed.values())).of
    here, whole = np.bincount(of, still, len(m.parts)), np.bincount(of, minlength=len(m.parts))
    return Known(float(still.mean()), note=listing([m.parts[i].name for i in np.argsort(-whole) if here[i] == whole[i] > 0], 4))


@fact("animation", "Goes into the ground", "how far below its feet at rest it reaches", "metres", "measured", better="less", first=True, slow=True)
def goes_into_the_ground(m):
    deep = {name: m.low[2] - clip.low[:, 2] for name, clip in m.followed.items()}
    return _worst({name: max(float(some.max()), 0.0) for name, some in deep.items()}, {name: f"{m.followed[name].times[some.argmax()]:.2f} s into {name}" for name, some in deep.items()})


@fact("animation", "Off the ground for", "how long no part of it touches the ground it stands on at rest", "seconds", "sampled", beware="By more than a hundredth of its size. Something that flies stands on nothing", slow=True)
def off_the_ground_for(m):
    return _worst({name: clip.above(m.low[2] + 0.01 * m.size) for name, clip in m.followed.items()})


@fact("animation", "Feet slide", "how far a foot slides while it's down, if the game carries the model at the speed its feet ask for", "metres", "measured", better="less", first=True, slow=True)
def feet_slide(m):
    each, worst = {}, {}
    for name, (_, rows, _) in m.footing.items():
        each[name], worst[name] = rows[0][0], rows[0]
    name = max(each, key=each.get)
    _, label, start, end, _ = worst[name]
    return Known(each[name], note=f"{label} in {name}, down from {start:.2f} to {end:.2f} s" if each[name] > 0.001 * m.size else "", each=each)


@fact("animation", "Walking speed", "how fast the game has to carry it so that its feet hold", "metres a second", "measured", beware="For the clip that asks for the most. A hop or a fall asks for none", slow=True)
def walking_speed(m):
    each = {name: float(np.linalg.norm(speed)) for name, (speed, _, _) in m.footing.items()}
    name = max(each, key=each.get)
    if each[name] < 0.02 * m.size:
        return Known(0.0, "stays in place", each=each)
    x, y = m.footing[name][0]
    way = ("forward" if y < 0 else "backward") if abs(y) > abs(x) else "sideways"
    return Known(each[name], note=f"{way} in {name}", each=each)


@fact("skinning", "Pulled out of shape", "share of its surface with an edge more than two and a half times as long as at rest, at the worst moment", "share", "measured", better="less", first=True, slow=True, beware=LOOKS)
def pulled_out_of_shape(m):
    _clips(m)
    each = {name: float(motion.strain) for name, motion in m.motions.items() if not motion.changed}
    if not each:
        raise Unsure("its shape gains or loses faces as it moves")
    return _worst(each)


@fact("animation", "Runs into itself", "how large the place is where one part goes into another as it moves, if the two weren't joined there from the start", "metres", "measured", better="less", beware="Parts next to each other along the skeleton don't count. " + LOOKS, slow=True)
def runs_into_itself(m):
    return _joints(m, 0)


@fact("animation", "Comes apart", "how far pieces that touch at rest come away from the rest while it moves", "metres", "measured", better="less", first=True, beware="A lid or a thrown spear is meant to. " + LOOKS, slow=True)
def comes_apart(m):
    return _joints(m, 1)


def _joints(m, which):
    _clips(m)
    found = {name: motion.joints.worst()[which] for name, motion in m.motions.items() if not motion.changed}
    if not found:
        raise Unsure("its shape gains or loses faces as it moves")
    each = {name: float(one[0]) if one else 0.0 for name, one in found.items()}
    name = max(each, key=each.get)
    return Known(each[name], note=f"{found[name][1].text} in {name}, {found[name][1].time:.2f} s in" if found[name] else "", each=each)


@fact("skinning", "Keeps its volume", "the least it keeps of the volume it has at rest. Skin that folds flat at a joint loses some", "share", "measured", better="more", beware="Of its closed shells together. One elbow is little of a whole body. " + LOOKS, slow=True)
def keeps_its_volume(m):
    _clips(m)
    s, mine = m.surface, ~m.surface.is_open[m.surface.shell]
    if not mine.any():
        raise Nothing("it has no closed shells")
    whole = _volume(s.points[s.corners[mine]])
    each = {name: min(_volume(points[s.vertices][s.corners[mine]]) / whole for points in m.poses(name)) for name in m.each_clip()}
    name = min(each, key=each.get)
    return Known(each[name], note=f"in {name}" if each[name] < 0.99 else "", each=each)


def _volume(corners):
    middle = corners.mean((0, 1))
    a, b, c = (corners - middle).transpose(1, 0, 2)
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6)


@fact("animation", "Outline changes", "how much of its outline is another one at the farthest pose, seen from its front left. A movement that changes little there can't be read from across a room", "share", "measured", slow=True, beware=LOOKS)
def outline_changes(m):
    from .eye import Eye

    each = {}
    for name in m.each_clip():
        low, high = np.minimum(m.followed[name].low.min(0), m.low), np.maximum(m.followed[name].high.max(0), m.high)
        solid = lambda points: Eye(points[m.subject_corners], 40, 15, (low + high) / 2, np.linalg.norm(high - low) / 2 * 1.02, 192).covered()
        rest = solid(m.subject_points)
        each[name] = max(float(1 - (rest & now).sum() / max((rest | now).sum(), 1)) for now in map(solid, m.poses(name)))
    name = max(each, key=each.get)
    return Known(each[name], note=f"in {name}", each=each)


@fact("animation", "Room to move in", "how much space all its movements take together, for a doorway, a cage or a camera", "metres wide, deep and tall", "sampled", slow=True)
def room_to_move_in(m):
    low, high = np.min([clip.low.min(0) for clip in m.followed.values()], 0), np.max([clip.high.max(0) for clip in m.followed.values()], 0)
    return (np.maximum(high, m.high) - np.minimum(low, m.low)).tolist()


@fact("rigging", "Bones", "joints that bend it", "count", "counted", better="less", first=True, tells=True)
def bones(m):
    skipped = "it has no skeleton, and nothing else moves its parts" if not m.bones and not m.clips.entries else ""
    return Known(m.bones, "" if m.bones else "none", quantity(len(m.clips.rigs), "skeleton") if len(m.clips.rigs) > 1 else "", skipped=skipped)


def _rigs(m):
    if not m.bones:
        raise Nothing("it has no skeleton")
    return m.clips.rigs


@fact("rigging", "Longest chain of bones", "how many bones hang on each other in a row", "count", "counted")
def longest_chain(m):
    longest = max((bone for rig in _rigs(m) for bone in rig.data.bones), key=lambda bone: len(bone.parent_recursive))
    return Known(len(longest.parent_recursive) + 1, note=f"down to {longest.name}")


@fact("rigging", "Bones that move nothing", "bones no point hangs on and no part, and none of the bones after them either", "count", "counted", beware="Some are there to attach something to, such as a hand's grip")
def bones_that_move_nothing(m):
    idle = []
    for rig in _rigs(m):
        held = {ob.parent_bone for ob in rig.children if ob.parent_type == "BONE"}
        for ob in {part.owner for part in m.parts}:
            if ob.type == "MESH" and any(mod.type == "ARMATURE" and mod.object == rig for mod in ob.modifiers):
                names = {group.index: group.name for group in ob.vertex_groups}
                held |= {names.get(link.group) for vertex in ob.data.vertices for link in vertex.groups if link.weight > 0.001}
        idle += [bone.name for bone in rig.data.bones if not held & {bone.name, *(child.name for child in bone.children_recursive)}]
    return Known(len(idle), note=listing(idle, 5))


@fact("skinning", "Bones to a point", "the most bones that pull on one point", "count", "counted", better="less", beware="A game file is only sure to carry four, and drops the weakest of the rest")
def bones_to_a_point(m):
    # https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#skinned-mesh-attributes asks engines for no more than one set of four
    names, most, over, points = {bone.name for rig in _rigs(m) for bone in rig.data.bones}, 0, 0, 0
    for ob in {part.owner for part in m.parts if part.owner.type == "MESH" and part.owner.vertex_groups}:
        bones_ = {group.index for group in ob.vertex_groups if group.name in names}
        counts = np.array([sum(link.group in bones_ and link.weight > 0 for link in vertex.groups) for vertex in ob.data.vertices])
        most, over, points = max(most, int(counts.max(initial=0))), over + int((counts > 4).sum()), points + len(counts)
    if not points:
        raise Nothing("its parts are carried whole, and nothing bends")
    return Known(most, note=f"more than four on {quantity(over, 'point')}" if over else "")


@fact("skinning", "Points no bone holds", "points of its skin that stay behind when the skeleton moves", "count", "counted", better="less", wrong=bool, first=True)
def points_no_bone_holds(m):
    from measure import loose_skin

    if m.gltf and not m.raw.all("skins"):
        raise Nothing("it has no skeleton")
    loose = m.raw.unheld() if m.gltf else _rigs(m) and dict(loose_skin(m.subject.parts))  # an importer hangs them on some bone before anybody can count them
    return Known(sum(loose.values()), note=listing([f"{n:,} on {name}" for name, n in loose.items()], 3))


@fact("faces", "Expressions", "shapes its surface can take on by itself, such as a blink or a smile", "count", "counted", tells=True)
def expressions(m):
    names = list(_shapes(m))
    return Known(len(names), "" if names else "none", listing(names, 8), skipped="it has no expressions" if not names and m.role in ("main", "character", "crowd") else "")


def _shapes(m):
    """Every shape its surface can take on by itself, by name, and how far that moves it at most, in metres."""
    from measure import unit

    found = {}
    for ob in {part.owner for part in m.parts if getattr(part.owner.data, "shape_keys", None)}:
        keys = ob.data.shape_keys
        rest, size = np.empty(len(keys.reference_key.data) * 3, np.float32), np.cbrt(abs(ob.matrix_world.determinant())) * unit()
        keys.reference_key.data.foreach_get("co", rest)
        for key in keys.key_blocks:
            if key != keys.reference_key:
                there = np.empty_like(rest)
                key.data.foreach_get("co", there)
                far = float(np.linalg.norm((there - rest).reshape(-1, 3), axis=1).max()) * size
                found[key.name] = max(found.get(key.name, 0.0), far)
    return found


def _some_shapes(m):
    if not (found := _shapes(m)):
        raise Nothing("it has no expressions")
    return found


@fact("faces", "Expressions that do nothing", "shapes that are there by name and move nothing", "count", "measured", better="less", wrong=bool)
def expressions_that_do_nothing(m):
    names = [name for name, far in _some_shapes(m).items() if far < 1e-5 * m.size]
    return Known(len(names), note=listing(names, 5))


@fact("faces", "Strongest expression", "how far the one that moves the most moves its surface", "metres", "measured")
def strongest_expression(m):
    each = _some_shapes(m)
    top = max(each, key=each.get)
    return Known(each[top], note=top if each[top] else "", each=each)


# The 52 a phone's face tracking gives, https://developer.apple.com/documentation/arkit/arfaceanchor/blendshapelocation, and the 15 mouth shapes headsets use for speech,
# https://developers.meta.com/horizon/documentation/unity/audio-ovrlipsync-viseme-reference
SIDED = "browDown browOuterUp cheekSquint eyeBlink eyeLookDown eyeLookIn eyeLookOut eyeLookUp eyeSquint eyeWide mouthDimple mouthFrown mouthLowerDown mouthPress mouthSmile mouthStretch mouthUpperUp noseSneer"
TRACKED = {f"{name}{side}".lower() for name in SIDED.split() for side in ("Left", "Right")} | {name.lower() for name in (
    "browInnerUp cheekPuff jawForward jawLeft jawOpen jawRight mouthClose mouthFunnel mouthLeft mouthPucker mouthRight mouthRollLower mouthRollUpper mouthShrugLower mouthShrugUpper tongueOut").split()}
SPOKEN = {f"viseme_{name}".lower() for name in "sil PP FF TH DD kk CH SS nn RR aa E I O U".split()}


@fact("faces", "Expressions trackers know", "how many of the 52 shapes that a phone's face tracking gives it has under the same names, so that somebody's own face can move it", "count", "counted", better="more")
def expressions_trackers_know(m):
    names = {name.lower()[:-2] + dict(_l="left", _r="right")[name.lower()[-2:]] if name.lower().endswith(("_l", "_r")) else name.lower() for name in _some_shapes(m)}
    return Known(len(names & TRACKED), note=f"and {len(names & SPOKEN)} of the 15 mouth shapes for speech")


# ---- the skeleton, looked at more closely
# How well-known programs say left and right: LeftArm and arm.left, then Bip01 L Thigh, J_Bip_L_Foot and arm.L, then thighL. Never within a word such as bright.
SIDES = r"(?<![A-Za-z])(?:left|right)(?![a-z])|(?:Left|Right)(?![a-z])|LEFT|RIGHT", r"(?<![A-Za-z])[LRlr](?![A-Za-z])", r"(?<=[a-z0-9])[LR](?![a-z])"


def _other_side(name):
    """What the bone on the other side is called, or the same name where it says neither left nor right."""
    import re

    swap = dict(left="right", right="left", l="r", r="l")

    def turned(found):
        word, other = found.group(), swap[found.group().lower()]
        return other.upper() if word.isupper() else other.capitalize() if word[0].isupper() else other

    return next((other for side in SIDES if (other := re.sub(side, turned, name, count=1)) != name), name)


@fact("rigging", "Bones in pairs", "share of its bones with a left or a right in their name whose other half is there and in its place. Only then can a pose be mirrored", "share", "measured", better="more")
def bones_in_pairs(m):
    alone, sided = [], 0
    for rig in _rigs(m):
        for bone in rig.data.bones:
            other = _other_side(bone.name)
            if other == bone.name:
                continue
            sided += 1
            twin, here = rig.data.bones.get(other), bone.head_local
            if twin is None or (np.abs(np.subtract((-here.x, here.y, here.z), twin.head_local)) > 0.01 * max(rig.data.bones, key=lambda one: one.tail_local.length).tail_local.length).any():
                alone.append(bone.name)
    if not sided:
        raise Nothing("none of its bones says left or right in its name, as far as this can read it")
    return Known(1 - len(alone) / sided, note=f"alone: {listing(alone, 5)}" if alone else "")


@fact("rigging", "Where its first bone is", "how far the bone that carries all the others is from the spot the model stands on. A game moves it by that one", "metres", "read", beware="Many skeletons begin at the hips, and an engine that wants the character at the ground then needs one more", goes_by=("place",))
def where_its_first_bone_is(m):
    from measure import unit

    rig, root = max(((rig, bone) for rig in _rigs(m) for bone in rig.data.bones if bone.parent is None), key=lambda one: len(one[1].children_recursive))
    here = np.array(rig.matrix_world @ root.head_local) * unit()
    return Known(float(np.linalg.norm(here)), note=f"{root.name}, {m.length(float(here[2]))} above the ground")


@fact("rigging", "Places to attach something", "empty nodes that nothing hangs on, such as a grip for a sword or the spot a spark comes from", "count", "counted")
def places_to_attach_something(m):
    names = [ob.name for ob in m.scene.objects if ob.type == "EMPTY" and ob.instance_type == "NONE" and not any(child.type != "EMPTY" for child in ob.children_recursive)]
    return Known(len(names), "" if names else "none", listing(names, 5))


@fact("rigging", "Controls", "rules by which one part moves another, such as a hand that takes the arm along", "count", "counted")
def controls(m):
    if m.gltf:
        raise Nothing("a glTF file holds only the motion that came out of them")
    kinds = {}
    for ob in m.scene.objects:
        rules = [one.type for one in ob.constraints] + [one.type for bone in (ob.pose.bones if ob.pose else ()) for one in bone.constraints]
        rules += ["DRIVER"] * len(ob.animation_data.drivers if ob.animation_data else ())
        for kind in rules:
            kinds[kind] = kinds.get(kind, 0) + 1
    return Known(sum(kinds.values()), "" if kinds else "none", listing([f"{kind.lower().replace('_', ' ')} {n}" for kind, n in sorted(kinds.items(), key=lambda one: -one[1])], 5))


# ---- the skin
@fact("skinning", "Held by one bone", "share of its skin's points that a single bone holds. All of it makes a puppet of stiff pieces, and none lets even a skull bend", "share", "counted")
def held_by_one_bone(m):
    _, _, weight = m.pulls
    held = weight[:, 0] > 0
    return float((weight[held, 0] > 0.99).mean())


@fact("skinning", "Most stretched edge", "how much longer any edge of it gets in any movement", "metres", "sampled", better="less", first=True, slow=True, beware=LOOKS)
def most_stretched_edge(m):
    s = m.surface
    ends = s.edges[1]
    long, each, where = np.linalg.norm(np.subtract(*s.points[ends].transpose(1, 0, 2)), axis=1), {}, {}
    for name in m.each_clip():
        for points in m.poses(name):
            more = np.linalg.norm(np.subtract(*points[s.vertices][ends].transpose(1, 0, 2)), axis=1) - long
            if more.max() > each.get(name, -1):
                top = int(more.argmax())
                each[name], where[name] = max(float(more.max()), 0.0), top
    name = max(each, key=each.get)
    top = where[name]
    of = m.parts[np.searchsorted(np.cumsum([len(part.points) for part in m.parts]), s.vertices[ends[top, 0]], side="right")].name
    return Known(each[name], note=f"{long[top] and (long[top] + each[name]) / long[top]:.1f} times as long, on {of} in {name}" if each[name] > 1e-5 * m.size else "", each=each)


@fact("skinning", "Rows at its joints", "how many rows of points share the bend at the joint that has the fewest. With none it folds like paper, with one it kinks, and three or more bend round", "count", "measured", first=True,
      beware="Only joints where skin runs from one bone to the next. A joint between two stiff pieces needs none")
def rows_at_its_joints(m):
    names, which, weight = m.pulls
    s = m.surface
    which, weight, ends = which[s.vertices], weight[s.vertices], s.edges[1]
    pull = lambda i: np.where(which == i, weight, 0).sum(1)
    number, each = {name: i for i, name in enumerate(names)}, {}
    for rig in _rigs(m):
        for bone in rig.data.bones:
            if bone.parent is None or bone.name not in number or bone.parent.name not in number:
                continue
            upper, lower = pull(number[bone.parent.name]), pull(number[bone.name])
            mine = upper + lower > 0.5
            near = ends[mine[ends].all(1)]
            reached, goal = mine & (upper > 0.95), mine & (lower > 0.95)
            if not reached.any() or not goal.any():
                continue
            for step in range(1, 40):  # from row to row, until the lower bone's own skin is reached
                a, b = reached[near[:, 0]], reached[near[:, 1]]
                fresh = np.r_[near[a & ~b, 1], near[b & ~a, 0]]
                if not len(fresh):
                    break
                reached[fresh] = True
                if goal[fresh].any():
                    each[bone.name] = step - 1
                    break
    if not each:
        raise Nothing("no skin runs from one of its bones to the next")
    least = min(each, key=each.get)
    return Known(each[least], note=f"at {least}. " + listing([f"{name} {n}" for name, n in sorted(each.items(), key=lambda one: one[1])[1:]], 5) if len(each) > 1 else f"at {least}", each=each)


# ---- its movements, moment by moment
@fact("animation", "Leaps", "moments at which something jumps from one place to another between two pictures", "count", "sampled", better="less", slow=True, beware="A blink, a cut or an animation that is stepped on purpose does that too")
def leaps(m):
    each = {name: len(clip.leaps) for name, clip in m.followed.items()}
    worst = sorted((one for clip in m.followed.values() for one in clip.leaps), reverse=True)
    return Known(sum(each.values()), note=listing([f"{what} by {m.length(far)}" for far, what in worst], 3), each=each)


@fact("animation", "Holds still for", "the longest that nothing on it moves in the middle of a movement. A strike is held for a moment so that it can be felt, and an idle that stops looks dead", "seconds", "sampled", slow=True)
def holds_still_for(m):
    return _worst({name: clip.still for name, clip in m.followed.items()})


@fact("animation", "Starts from another pose", "how far the first moment of a movement is from that of the first one on the list. A game has to bridge that gap when it goes from one to the other", "metres", "sampled", better="less", slow=True)
def starts_from_another_pose(m):
    clips_ = m.followed
    if len(clips_) < 2:
        raise Nothing("it has only one movement")
    first = next(iter(clips_))
    each = {name: float(np.percentile(np.linalg.norm(clip.begins - clips_[first].begins, axis=1), 95)) for name, clip in clips_.items() if name != first}
    name = max(each, key=each.get)
    return Known(each[name], note=f"{name} against {first}" if each[name] > 1e-3 * m.size else "", each=each)


@fact("animation", "Keys a second", "how often its movements are written down for each thing that moves. 24 or 30 is every picture, as a bake leaves it, and a few are what a hand set", "", "read",
      beware="By the file itself, without what only stands still in it. Fewer keys make it smaller and easier to change")
def keys_a_second(m):
    f, keys, long = m.raw, 0, 0.0
    for clip in f.all("animations"):
        for sampler in clip["samplers"]:
            times, values = f.told["accessors"][sampler["input"]], f.numbers(sampler["output"])
            values = values.reshape(times["count"], -1) if len(values) % times["count"] == 0 else values
            length = (times.get("max") or [0])[0] - (times.get("min") or [0])[0]
            if length > 0 and np.ptp(values, axis=0).max(initial=0) > 1e-6:
                keys, long = keys + times["count"] - 1, long + length
    if not long:
        raise Nothing("nothing changes in any of its movements" if f.all("animations") else "it has no movements")
    return Known(round(keys / long, 2), f"{keys / long:.3g}")
