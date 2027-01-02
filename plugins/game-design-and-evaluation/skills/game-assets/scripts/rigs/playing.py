"""Plays the movements a model brings along, so that they close together with a film.

They take exactly as many pictures as the film has, a little faster or slower where that has to be. Where one follows another it takes over within a
moment, as in a game, and at the end everything is back in the pose it began in. repertoire.py says which of them play.
"""
from __future__ import annotations

from itertools import count
import re
from typing import NamedTuple

import bpy
import numpy as np

from .repertoire import WHOLE, Movement, seconds

NAME = "rig plays"  # what its tracks are called, with a number for each time
NUMBER = count(1)
MOMENT = 0.3  # seconds it takes one movement to take over from another


class Part(NamedTuple):
    """What one thing does in a movement: a stretch of an action, laid somewhere in it."""

    owner: object
    action: object
    slot: object
    first: float  # frames of the action
    last: float
    at: float = 0.0  # frames of the movement, from its beginning
    scale: float = 1.0
    repeat: float = 1.0
    back: bool = False


def _reached(objects):
    """These and whatever decides where they are and what shape they have."""
    found, look = {}, list(objects)
    while look:
        ob = look.pop()
        if ob is None or ob.as_pointer() in found:
            continue
        found[ob.as_pointer()] = ob
        if isinstance(ob, bpy.types.Object):
            look += [ob.parent, getattr(ob.data, "shape_keys", None), *_looked_at(ob)]
    return list(found.values())


def _owners(objects):
    """Everything that can carry movement for these."""
    return [ob for ob in _reached(objects) if ob.animation_data]


def _looked_at(ob):
    """The objects that a thing's modifiers, constraints and drivers go by: the bones that bend it, what it copies its place from, what its nodes read."""
    bones, drivers = ob.pose.bones if ob.pose else (), ob.animation_data.drivers if ob.animation_data else ()
    rules = [*ob.modifiers, *ob.constraints, *(rule for bone in bones for rule in bone.constraints)]
    seen = [getattr(rule, told.identifier, None) for rule in rules for told in rule.bl_rna.properties if told.type == "POINTER"]
    seen += [target.target for rule in rules if hasattr(rule, "targets") for target in rule.targets]
    seen += [target.id for curve in drivers for variable in curve.driver.variables for target in variable.targets]
    grown = [mod for mod in ob.modifiers if mod.type == "NODES" and mod.node_group]
    trees, known = [mod.node_group for mod in grown], set()
    seen += [one for mod in grown for one in _handed(mod)]
    while trees:
        tree = trees.pop()
        if tree.name not in known:
            known.add(tree.name)
            trees += [node.node_tree for node in tree.nodes if getattr(node, "node_tree", None)]
            seen += [socket.default_value for node in tree.nodes for socket in node.inputs if socket.type in ("OBJECT", "COLLECTION")]
    for one in seen:
        if isinstance(one, bpy.types.Object):
            yield one
        elif isinstance(one, bpy.types.Collection):
            yield from one.all_objects


def _handed(mod):
    """The objects and collections that a modifier hands to its nodes. Newer Blenders keep them in another place than older ones."""
    kept = getattr(getattr(mod, "properties", None), "inputs", None)
    for socket in mod.node_group.interface.items_tree:
        if socket.item_type == "SOCKET" and socket.in_out == "INPUT" and socket.socket_type in ("NodeSocketObject", "NodeSocketCollection"):
            yield mod.get(socket.identifier) if kept is None else getattr(getattr(kept, socket.identifier, None), "value", None)


def _parts(objects):
    """Every movement by its name, as how many frames it has and what each thing does in it.

    A file for a game has a track for each, with the same name on everything that takes part. In a scene where several tracks play together, or where
    each thing just has its own action, all of that is one movement."""
    owners = _owners(objects)
    tracks = [(owner, track) for owner in owners for track in owner.animation_data.nla_tracks if any(strip.action for strip in track.strips) and not track.name.startswith(NAME)]
    loose = [owner for owner in owners if owner.animation_data.action and not any(owner == other for other, _ in tracks)]
    alone = {track.name for _, track in tracks if not track.mute}
    if tracks and all(len(track.strips) == 1 for _, track in tracks) and len(alone) < 2:
        found = {}
        for owner, track in tracks:
            strip = track.strips[0]
            found.setdefault(track.name, []).append(Part(owner, strip.action, strip.action_slot, strip.action_frame_start, strip.action_frame_end))
        for owner in loose:
            found.setdefault(owner.animation_data.action.name, []).append(_whole_action(owner))
    else:
        names = {owner.animation_data.action.name for owner in loose}
        if tracks or len(names) > 1:
            return _timeline([(owner, track) for owner, track in tracks if not track.mute], loose)
        found = {name: [_whole_action(owner) for owner in loose] for name in names}
    everything = [part for parts in found.values() for part in parts]
    if len(found) > 1 and all(re.search(r"Action(\.\d+)?$", name) for name in found) and len({part.owner for part in everything}) == len(everything):
        found = {WHOLE: everything}  # Blender names an action after the thing that moves, and those belong together
    told = {}
    for name, parts in found.items():
        begin = min(part.first for part in parts)
        told[name] = max(part.last for part in parts) - begin, [part._replace(at=part.first - begin) for part in parts]
    return told


def _whole_action(owner):
    data = owner.animation_data
    return Part(owner, data.action, data.action_slot, *data.action.frame_range)


def _timeline(tracks, loose):
    """All that plays in a scene, as one movement over the frames it's set to."""
    laid = [Part(owner, strip.action, strip.action_slot, strip.action_frame_start, strip.action_frame_end, strip.frame_start, strip.scale, strip.repeat, strip.use_reverse)
            for owner, track in tracks for strip in track.strips if strip.action and not strip.mute]
    laid += [part._replace(at=part.first) for part in map(_whole_action, loose)]
    if not laid:
        return {}
    begin, end = min(part.at for part in laid), max(part.at + (part.last - part.first) * part.scale * part.repeat for part in laid)
    scene = bpy.context.scene
    if scene.frame_start < end and scene.frame_end > begin:  # its maker said which of them count
        begin, end = max(begin, scene.frame_start), min(end, scene.frame_end)
    return {WHOLE: (end - begin, [_cut(part, begin, end) for part in laid if part.at < end])}


def _cut(part, begin, end):
    """What of a part lies between two frames, counted from the first of them. What was over by then is still as it ended."""
    if part.repeat == 1 and not part.back:
        early, late = max(begin - part.at, 0) / part.scale, max(part.at + (part.last - part.first) * part.scale - end, 0) / part.scale
        if part.first + early < part.last - late:
            return part._replace(first=part.first + early, last=part.last - late, at=max(part.at - begin, 0))
        little = (part.last - part.first) / 1000
        return part._replace(first=part.last - little, at=0)
    return part._replace(at=part.at - begin)


def _closes(parts):
    """Whether a movement ends about where it began, so that it can go on and on."""
    for part in parts:
        frames, paths = np.linspace(part.first, part.last, 13), {}
        for curve in curves(part.action, part.slot):
            paths.setdefault(curve.data_path, []).append([curve.evaluate(frame) for frame in frames])
        for path, values in paths.items():
            values = np.array(values)
            if path.endswith("rotation_quaternion") and len(values) == 4:  # the same turn can be told by four numbers or by all of them with the other sign
                values = values / np.maximum(np.linalg.norm(values, axis=0), 1e-9)
                off = 2 * np.arccos(np.clip(np.abs(values[:, 0] @ values), 0, 1))
            elif "rotation" in path:  # and a fan that has gone all the way round is back where it was
                off = np.abs((values - values[:, :1] + np.pi) % (2 * np.pi) - np.pi).max(0)
            else:
                off = np.abs(values - values[:, :1]).max(0)
            little = 0.02 * max(getattr(part.owner, "dimensions", (1.0,))) if "location" in path else 0.05
            if off[-1] > max(0.2 * off.max(), little):
                return False
    return True


def curves(action, slot=None):
    """The curves of an action, all of them or those that one of its takers follows."""
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                if slot is None or bag.slot_handle == slot.handle:
                    yield from bag.fcurves


def movements(objects, rate=None):
    """The movements these objects bring along, as repertoire.Movement. rate: how many of the scene's frames were a second when they came."""
    render = bpy.context.scene.render
    rate = rate or render.fps / render.fps_base
    return [Movement(name, frames / rate, _closes(parts)) for name, (frames, parts) in _parts(objects).items() if frames > 0]


class Playing:
    """Movements one after another, in so many pictures from a frame of the scene on. stop() puts everything back."""

    def __init__(self, objects, turns, start, frames):
        moves, self.kept, self.name = _parts(objects), [], f"{NAME} {next(NUMBER)}:"
        parts = [part for _, some in moves.values() for part in some]
        self.poses = [(part.owner, path, _get(part.owner, path)) for part in parts for path in {curve.data_path for curve in curves(part.action, part.slot)}]
        for owner in _owners(objects):
            data = owner.animation_data
            self.kept.append((owner, data.action, data.action_slot, data.use_nla, [(track, track.mute, track.is_solo) for track in data.nla_tracks]))
        self.held = [(ob.data, ob.data.pose_position) for ob in _reached(objects) if getattr(ob, "pose", None)]  # also bones that only follow something else
        rate = frames / seconds(turns)  # pictures for every second of theirs
        try:
            for bones, _ in self.held:
                bones.pose_position = "POSE"  # held at rest, as a model that was opened to be measured is, no movement would show
            for owner, *_, tracks in self.kept:
                for track, *_ in tracks:
                    track.is_solo, track.mute = False, True
                owner.animation_data.action, owner.animation_data.use_nla = None, True
            at = start
            for i, turn in enumerate(turns):
                if turn.name in moves:  # not every version of a model has every movement. One that hasn't stands still meanwhile
                    if i and turn.cuts:  # it's there half a picture earlier, so that no picture shows any of what was before
                        self._lay(*moves[turn.name], turn._replace(end=turn.begin, stays=0.0), at - 0.5, rate, 0, False)
                    self._lay(*moves[turn.name], turn, at, rate, min(MOMENT, turn.once / 2) * rate if i and not turn.cuts else 0, not i)
                at += turn.seconds * rate
            first, last = turns[0], turns[-1]
            if not first.cuts and (last.name, last.back) != (first.name, first.back):  # back into the pose it all began in, just before the end
                hold = min(MOMENT, last.stays or last.once / 2) * rate
                for part in moves[first.name][1]:  # the last thousandth of the way there, so that it lies still
                    little = (part.last - part.first) / 1000
                    self._strip(part, part.first, part.first + little, at - hold, hold / little, 1, not part.back, hold, "HOLD_FORWARD")
        except BaseException:
            self.stop()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.stop()

    def _lay(self, long, parts, turn, at, rate, blend, first):
        """One movement above the others, which it covers from there on, coming in over so many pictures."""
        slow = turn.once * rate / long  # pictures for each frame of its own
        if turn.begin > 0 or turn.end < 1:
            low, little = turn.begin * long, long / 1000
            low = min(low, long - little)
            high = max(turn.end * long, low + little)  # to stand still it plays the thousandth part and holds it
            parts, long = [_cut(part, low, high) for part in parts if part.at < high], high - low
        for part in parts:
            lasts = (part.last - part.first) * part.scale * part.repeat
            whole = part.at == 0 and lasts > 0.999 * long  # what fills all of it goes round by itself
            for again in range(1 if whole else turn.times):
                begins = at + ((long - part.at - lasts if turn.back else part.at) + again * long) * slow
                repeat, comes = part.repeat * (turn.times if whole else 1), 0 if again else blend
                self._strip(part, part.first, part.last, begins, slow * part.scale, repeat, turn.back != part.back, comes, "HOLD" if first and not again else "HOLD_FORWARD")

    def _strip(self, part, first, last, at, scale, repeat, back, blend, holds):
        """A stretch of an action on a track of its own, on top of what's there."""
        track = part.owner.animation_data.nla_tracks.new()
        track.name = self.name
        strip = track.strips.new(part.action.name, 0, part.action)
        if part.slot:
            strip.action_slot = part.slot
        strip.use_sync_length = strip.use_auto_blend = False
        strip.action_frame_start, strip.action_frame_end = first, last
        strip.scale, strip.repeat, strip.use_reverse = scale, repeat, back
        strip.frame_start_ui = at
        strip.blend_in, strip.extrapolation = blend, holds

    def stop(self):
        for owner, action, slot, use, tracks in self.kept:
            data = owner.animation_data
            for track in [track for track in data.nla_tracks if track.name.startswith(self.name)]:
                data.nla_tracks.remove(track)
            for track, mute, solo in tracks:
                track.mute, track.is_solo = mute, solo
            data.use_nla, data.action = use, action
            if action and slot:
                data.action_slot = slot
        for bones, position in self.held:
            bones.pose_position = position
        for owner, path, value in self.poses:  # what nothing moves any more would stay where its last movement left it
            if value is not None:
                holder, _, name = path.rpartition(".")
                setattr(owner.path_resolve(holder) if holder else owner, name, value)
        self.kept, self.held, self.poses = [], [], []


def _get(owner, path):
    """The value a movement changes, or nothing where Blender has no plain name for it."""
    try:
        value = owner.path_resolve(path)
    except ValueError:
        return None
    return None if path.endswith("]") else tuple(value) if hasattr(value, "__len__") else value
