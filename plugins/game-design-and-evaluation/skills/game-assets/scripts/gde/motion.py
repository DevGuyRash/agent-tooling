"""Bake an editable description of movement to ordinary actions. World metres, Z up."""

from fnmatch import fnmatchcase
import json
import math
import os

import bpy
from mathutils import Euler, Matrix, Vector
import numpy as np

from . import door, look, parts, rig


def require(ok, why):
    if not ok:
        raise ValueError(why)


def fields(data, options):
    require(isinstance(data, dict), "expected a JSON object")
    extra = data.keys() - set(options.split())
    require(not extra, f"unknown {', '.join(extra)}. Choose from {options}")


def point(value):
    v = Vector(value)
    require(len(v) == 3 and all(math.isfinite(x) for x in v), "expected [x,y,z] in scene coordinates")
    return v


def show(v):
    return "[" + ", ".join(f"{x:.5g}" for x in v) + "]"


def select(patterns, objects):
    result = set()
    for pattern in [patterns] if isinstance(patterns, str) else patterns:
        hits = {o for o in objects if o.name == pattern} or {o for o in objects if fnmatchcase(o.name, pattern)}
        require(hits, f"no mesh matches {pattern!r}. Run move.py with the model alone for names")
        result.update(hits)
    return result


def bind(data, meshes, centre, size):
    joints = {"Body": {"at": centre}, **data.get("joints", {})}
    skin = select(data.get("skin", []), meshes)
    claimed, bones = set(skin), {}
    for name, spec in joints.items():
        fields(spec, "at end parts parent")
        p = point(spec["at"])
        parent = spec.get("parent", "Body" if name != "Body" else None)
        require(parent is None or parent in joints, f"{name} has unknown parent {parent}")
        bones[name] = p, point(spec.get("end", p + Vector((0, size * 0.04, 0)))), parent
        picked = select(spec.get("parts", []), meshes)
        require(not picked & claimed, f"assign a part once only. Check {name}")
        claimed.update(picked)
        for o in picked:
            o["bone"] = name
    for name in bones:
        seen = set()
        while name:
            require(name not in seen, f"parent cycle at {name}")
            seen.add(name)
            name = bones[name][2]
    rigid = [o for o in meshes if o not in skin]
    for o in rigid:
        if o not in claimed and o.get("bone") not in bones:
            o["bone"] = "Body"
        require(not any(g.name in bones for g in o.vertex_groups), f"{o.name} already has weights. Use its original rig")
    arm = rig.skeleton("Movement", extra=bones, obs=meshes, bind_now=False)
    if rigid:
        rig.bind(arm, rigid)
    if skin:
        rig.bind(arm, list(skin), auto=True)
        for o in skin:
            require(
                all(any(g.weight > 0.001 and o.vertex_groups[g.group].name in bones for g in v.groups) for v in o.data.vertices),
                f"automatic weights left part of {o.name} loose. Adjust bone ends or bind by hand",
            )
    print(f"Bound {len(rigid)} rigid parts and {len(skin)} skins to {len(arm.data.bones)} joints")
    return arm


def soles(arm, meshes, size):
    """Use the skin touching the ground, not bones' names or the tips of shafts."""
    clouds = {}
    for o in meshes:
        if o.find_armature() != arm:
            continue
        points = parts.points(o)
        names = {g.index: g.name for g in o.vertex_groups if g.name in arm.data.bones}
        if o.parent_type == "BONE":
            clouds.setdefault(o.parent_bone, []).append(points)
        elif names:
            by = {}
            for v in o.data.vertices:
                g = max((g for g in v.groups if g.group in names), key=lambda g: g.weight, default=None)
                if g and g.weight > 0:
                    by.setdefault(names[g.group], []).append(v.index)
            for name, ix in by.items():
                clouds.setdefault(name, []).append(points[ix])
    out = {}
    for name, groups in clouds.items():
        a = np.concatenate(groups)
        z = a[:, 2].min()
        x, y, _ = a[a[:, 2] <= z + size * 0.002].mean(0)
        out[name] = Vector((x, y, z))
    return out


def articulate(arm, meshes, tips, size):
    """Rigid islands at ground level can turn as ankles without changing the old clips."""
    from .basics import islands

    owners = contacts(tips, size)
    todo = {}
    for o in meshes:
        if o.find_armature() != arm or o.parent_type == "BONE":
            continue
        xyz = parts.points(o)
        if len(xyz) == 0 or not o.data.edges:
            continue
        groups = {g.index: g.name for g in o.vertex_groups if g.name in owners}
        if not groups:
            continue
        lab = islands(len(xyz), np.array([e.vertices[:] for e in o.data.edges]))
        for piece in np.unique(lab[xyz[:, 2] <= min(v.z for v in tips.values()) + size * 0.01]):
            ix = np.flatnonzero(lab == piece)
            weights = [max(o.data.vertices[i].groups, key=lambda g: g.weight, default=None) for i in ix]
            first = weights[0]
            if (
                not first
                or first.group not in groups
                or not all(g and g.group == first.group and g.weight > 0.99999 for g in weights)
            ):
                continue
            name = groups[first.group]
            b = arm.data.bones[name]
            # Don't detach a continuous leg, or add another shaft to a foot that already has a joint.
            if xyz[ix, 2].max() >= (arm.matrix_world @ b.head_local).z:
                continue
            todo.setdefault(name, []).append((o, ix.tolist()))
    require(todo, "no separate, rigidly weighted sole pieces. Leave out soles or bind the ankles yourself")
    parts.only(arm)
    bpy.ops.object.mode_set(mode="EDIT")
    names = {}
    for name in todo:
        parent = arm.data.edit_bones[name]
        b = arm.data.edit_bones.new("Sole " + name)
        b.parent = parent
        b.head, b.tail = parent.tail, parent.tail + Vector((0.0, 0.25 * parent.length, 0.0))
        names[name] = b.name
    bpy.ops.object.mode_set(mode="OBJECT")
    for name, groups in todo.items():
        for o, ix in groups:
            if o.data.users > 1:
                o.data = o.data.copy()
            o.vertex_groups[name].remove(ix)
            (o.vertex_groups.get(names[name]) or o.vertex_groups.new(name=names[name])).add(ix, 1.0, "REPLACE")
    print("Added ankle joints for rigid sole pieces:", ", ".join(names.values()))
    return soles(arm, meshes, size)


def contacts(tips, size):
    floor = min((p.z for p in tips.values()), default=0)
    feet = [k for k, p in tips.items() if p.z < floor + 0.01 * size]
    if not feet:
        return {}
    mid = sum((tips[k] for k in feet), Vector()) / len(feet)
    feet.sort(key=lambda n: math.atan2((tips[n] - mid).x, -(tips[n] - mid).y))
    n = len(feet)
    # Sweep around four supports, alternate two banks for even counts, interleave odd rings.
    step = 0.25 if n == 4 else (n // 2) / n
    return {name: round((i * step) % 1, 6) for i, name in enumerate(feet)}


def smooth(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def curve(keys, t):
    require(keys and all(len(k) == 4 and 0 <= k[0] <= 1 for k in keys), "use [fraction,x,y,z] keys")
    require(all(a[0] < b[0] for a, b in zip(keys, keys[1:])), "put keys in increasing time order")

    def tangent(i):
        # Pass through intermediate poses. A hold or reversal kills velocity on that axis.
        if not 0 < i < len(keys) - 1:
            return Vector()
        a, b, c = keys[i - 1 : i + 2]
        left = (point(b[1:]) - point(a[1:])) / (b[0] - a[0])
        right = (point(c[1:]) - point(b[1:])) / (c[0] - b[0])
        return Vector([2 * x * y / (x + y) if x * y > 0 else 0 for x, y in zip(left, right)])

    for i, (a, b) in enumerate(zip(keys, keys[1:])):
        if t <= b[0]:
            dt = b[0] - a[0]
            u = max(0.0, (t - a[0]) / dt)
            chord = point(a[1:]).lerp(point(b[1:]), smooth(u))
            return chord + dt * u * (1 - u) * ((1 - u) * tangent(i) - u * tangent(i + 1))
    return point(keys[-1][1:])


def around(p, angles, move):
    q = Euler(tuple(map(math.radians, angles))).to_matrix().to_4x4()
    q.translation = p + move - q @ p
    return q


def hinge(a, joint, b, goal, pole):
    """Intersection circle of two spheres. Keep the knee on its own side."""
    v = goal - a
    d = v.length
    axis = v.normalized() if d else (b - a).normalized()
    x, y = (joint - a).length, (b - joint).length
    reach = min(x + y, max(d, abs(x - y), 1e-9))
    along = (x * x - y * y + reach * reach) / (2 * reach)
    rest = (b - a).normalized()
    bend = joint - a
    bend -= rest * bend.dot(rest)
    if pole is not None:
        bend = pole - a
    elif bend.length < 1e-5 * (x + y):
        bend = Vector((0, 1, 0))
    bend -= axis * bend.dot(axis)
    if bend.length < 1e-6 * (x + y):
        bend = axis.orthogonal()
    knee = a + axis * along + bend.normalized() * math.sqrt(max(0.0, x * x - along * along))
    return [a, knee, a + axis * reach]


def solve(points, goal, pole):
    """Joint positions on a fixed-length chain. A longer chain uses backward and forward projections."""
    root = points[0]
    spans = [(b - a).length for a, b in zip(points, points[1:])]
    require(min(spans) > 1e-7, "two joint pivots coincide. Shorten the chain or move the pivot")
    if len(spans) == 2:
        return hinge(*points, goal, pole)
    direction = (goal - root).normalized()
    if len(spans) == 1 or (goal - root).length >= sum(spans):
        if not direction.length:
            direction = (points[1] - root).normalized()
        return [root + direction * sum(spans[:i]) for i in range(len(points))]
    out = list(points)
    if pole is not None or abs((points[-1] - root).length - sum(spans)) < 1e-6 * sum(spans):
        bend = (pole - root).normalized() if pole is not None else direction.orthogonal().normalized()
        for i in range(1, len(spans)):
            out[i] = out[i] + bend * (0.2 * sum(spans) * math.sin(math.pi * i / len(spans)))
    for _ in range(40):
        out[-1] = goal
        for i in reversed(range(len(spans))):
            out[i] = out[i + 1] + (out[i] - out[i + 1]).normalized() * spans[i]
        out[0] = root
        for i, length in enumerate(spans):
            out[i + 1] = out[i] + (out[i + 1] - out[i]).normalized() * length
        if (out[-1] - goal).length < 1e-6 * sum(spans):
            break
    return out


def rotate_links(chain, end, goal, delta, pivots, pole=None):
    # delta maps an arbitrary rest point on that bone to its current scene position.
    src = [delta[b] @ pivots[b] for b in chain] + [end]
    dst = solve(src, goal, pole)
    for i, name in enumerate(chain):
        rot = (src[i + 1] - src[i]).rotation_difference(dst[i + 1] - dst[i]).to_matrix().to_4x4()
        rot.translation = dst[i] - rot @ src[i]
        delta[name] = rot @ delta[name]
    return (dst[-1] - goal).length


def path_to(bones, name, count):
    chain = [bones[name]]
    while len(chain) < count and chain[-1].parent:
        chain.append(chain[-1].parent)
    require(len(chain) == count, f"{name} has no chain of {count} links")
    return [b.name for b in reversed(chain)]


def gait(spec, tips, size):
    speed = spec.get("speed", 0.0)
    v = Vector((0.0, -speed, 0.0)) if isinstance(speed, (float, int)) else point([*speed, 0.0])
    feet = spec.get("feet")
    if feet is None:
        feet = contacts(tips, size) if v.length else {}
        floor = min((tips[k].z for k in feet), default=0)
        high = [f"{k} ({p.z - floor:.2g} m up)" for k, p in tips.items() if k not in feet and p.z < floor + 0.15 * size]
        if feet and high:
            print("takes no steps, because it isn't on the ground: " + ", ".join(high) + ". If it's a foot, name them all with --feet")
    if isinstance(feet, list):
        require(len(feet) == len(set(feet)), "list each foot once")
        feet = {name: i / len(feet) for i, name in enumerate(feet)}
    require(all(math.isfinite(n) for n in v), "speed must be finite")
    require(isinstance(feet, dict) and (feet or not v.length), "name weighted feet or build the joints first")
    for name, ph in feet.items():
        require(name in tips, f"{name} has no weighted sole. Name the bone holding the foot mesh")
        require(0 <= ph < 1, f"{name} needs a touchdown fraction in [0,1)")
    return v, feet


def step(t, phase, distance, duty, lift, foot):
    """Match position and velocity on both sides of touchdown and lift-off."""
    if not distance.length:
        return Matrix()
    u = (t - phase) % 1.0
    s = max(0.0, (u - duty) / (1.0 - duty))
    rise = (4 * s * (1 - s)) ** 2
    back = duty / 2 - u + s**3 * (10 - 15 * s + 6 * s * s)
    angle = distance.normalized().cross(Vector((0, 0, 1))) * (16 * rise * (1 - 2 * s))
    return around(foot, angle, distance * back + Vector((0, 0, lift * rise)))


def keyframe(pb, basis, frame, previous, tolerance, factor):
    """Keep existing actions' rotation conventions and the short path across 180 degrees."""
    loc, q, scale = basis.decompose()
    if pb.bone.use_connect:
        require(loc.length < tolerance, f"{pb.name} is connected. Give it a bending chain or disconnect the translating joint")
        loc.zero()
    if factor is not None:
        require(min(factor) > 0, "scale multipliers must be positive")
        scale = Vector([s * k for s, k in zip(scale, factor)])
    last = previous.get(pb.name)
    if pb.rotation_mode == "QUATERNION":
        if last and last.dot(q) < 0:
            q.negate()
        prop = "rotation_quaternion"
        rotation = q
    elif pb.rotation_mode == "AXIS_ANGLE":
        axis, angle = q.to_axis_angle()
        prop = "rotation_axis_angle"
        rotation = (angle, *axis)
    else:
        prop = "rotation_euler"
        rotation = q.to_euler(pb.rotation_mode, last) if last else q.to_euler(pb.rotation_mode)
    previous[pb.name] = rotation
    pb.location, pb.scale = loc, scale
    setattr(pb, prop, rotation)
    for k in ("location", prop, "scale"):
        pb.keyframe_insert(k, frame=frame)


def sample_base(arm, base, frames, parent, world, bind):
    ad = arm.animation_data
    for p in arm.pose.bones:
        p.matrix_basis.identity()
    poses = []
    if base:
        ad.action = base
        require(ad.action_slot is not None, f"{base.name} is not an action for {arm.name}")
        for f in range(frames + 1):
            bpy.context.scene.frame_set(int(base.frame_range[0]) + f)
            src = {p.name: world @ p.matrix @ bind[p.name].inverted() for p in arm.pose.bones}
            poses.append({b: (src[parent[b]].inverted() @ m if parent[b] else m) for b, m in src.items()})
        ad.action = None
    return poses


def ordered_pins(pins, chains, parent):
    """Solve moving hosts before followers. Reject cycles instead of using one stale transform."""
    waiting, ordered = dict(pins), {}
    while waiting:
        before = len(waiting)
        for name, pin in list(waiting.items()):
            host = pin.get("on")
            while host and not any(host in chains[k] for k in waiting):
                host = parent[host]
            if host is None:
                ordered[name] = waiting.pop(name)
        require(len(waiting) < before, f"circular contact involving {', '.join(waiting)}")
    return ordered


def animate(arm, name, spec, tips, size):
    fields(spec, "seconds base turn move scale wave pins speed feet lift duty body bob sway roll")
    for key in ("turn", "move", "scale", "wave", "pins"):
        require(isinstance(spec.get(key, {}), dict), f"{key} needs a map of joint names to values")
    bones = arm.data.bones
    parent = {b.name: b.parent.name if b.parent else None for b in bones}
    world = arm.matrix_world.copy()
    require(
        min(world.to_scale()) > 0 and max(world.to_scale()) < 1.0001 * min(world.to_scale()),
        "apply nonuniform armature scale before posing",
    )
    pivot = {b.name: world @ b.head_local for b in bones}
    body = spec.get("body", next(iter(bones)).name)
    v, feet = gait(spec, tips, size)
    pins = spec.get("pins", {})
    named = {body}.union(feet, pins, *(spec.get(k, {}) for k in ("turn", "move", "scale", "wave")))
    require(named <= set(parent), "unknown joints: " + ", ".join(sorted(named - set(parent))))
    require(
        any(spec.get(k) for k in ("turn", "move", "scale", "wave", "pins", "speed", "bob", "sway", "roll")), f"{name} has no motion"
    )
    require(0 < spec.get("duty", 0.625) < 1, "duty must be between 0 and 1")
    require(spec.get("lift", 0) >= 0, "lift must be non-negative")
    scene = bpy.context.scene
    fps = scene.render.fps / scene.render.fps_base
    base = bpy.data.actions.get(spec.get("base", ""))
    require(not spec.get("base") or base, f"no source action {spec.get('base')}")
    existing = bpy.data.actions.get(name)
    require(not existing or existing == base, f"{name} already exists. Choose another name or explicitly set base to {name}")
    preserve = set()
    if base:
        # A new torso pose must not pull an old step off its path. An explicit
        # feet list or speed deliberately replaces that trajectory.
        if "speed" not in spec and "feet" not in spec:
            edits = set().union(*(spec.get(k, {}) for k in ("turn", "wave", "move", "pins")))
            if any(k in spec for k in ("bob", "sway", "roll")):
                edits.add(body)
            for foot in contacts(tips, size):
                if foot not in edits and foot != body and any(b.name in edits for b in bones[foot].parent_recursive):
                    preserve.add(foot)
                    feet[foot] = 0.0
        require("seconds" not in spec, f"{name} takes its time from {base.name}. Remove seconds")
        start, end = base.frame_range
        require(start == int(start) and end == int(end), "source clip has fractional endpoints. Resample on whole frames first")
        frames = int(end - start)
    else:
        frames = round(fps * spec.get("seconds", 1.0))
    require(frames >= 2, "give the clip at least two frames")
    period = frames / fps
    duty = spec.get("duty", 0.625)
    distance = v * period
    step_size = min(distance.length, size * 0.35)
    lift = spec.get("lift", step_size * 0.16)
    bob, sway = spec.get("bob", step_size * 0.04), spec.get("sway", step_size * 0.055)
    roll = spec.get("roll", 3 if v.length else 0)
    side = Vector((-v.y, v.x, 0)).normalized() if v.length else Vector((1, 0, 0))
    angles = spec.get("turn", {})
    shifts = spec.get("move", {})
    waves = spec.get("wave", {})

    # Claim each independent limb only as far as the first shared joint.
    routes = {}
    for foot in feet:
        b, path = bones[foot], []
        while b.parent and b.parent.name != body and len(b.parent.children) == 1 and b.parent.parent:
            b = b.parent
            path.insert(0, b.name)
        require(foot != body, f"{body} is also the body. Give the supporting parts their own joints")
        routes[foot] = path
    claimed = set(feet)
    for path in routes.values():
        claimed.update(path)
    chains = {}
    for joint, pin in pins.items():
        fields(pin, "at on links hold pole")
        require(pin.get("on") in (None, *parent), f"unknown host for {joint}")
        n = pin.get("links", 0)
        require(isinstance(n, int) and n >= 0, "links needs a count of turning joints")
        chain = path_to(bones, joint, n) if n else [joint]
        require(not claimed.intersection(chain), f"two contacts control the same chain at {joint}")
        claimed.update(chain)
        chains[joint] = chain
        a, b, c, d = pin.get("hold", (0, 0, 1, 1))
        require(0 <= a <= b <= c <= d <= 1, f"{joint} needs increasing hold fractions")
    pins = ordered_pins(pins, chains, parent)
    factors = spec.get("scale", {})
    for joint in factors:
        require(
            not bones[joint].children and joint not in claimed and not any(p.get("on") == joint for p in pins.values()),
            f"scale only a free end part. {joint} carries a joint or contact",
        )
    order = sorted(parent, key=lambda k: len(bones[k].parent_recursive))
    idle = {None: Matrix()}
    bind = {b.name: world @ b.matrix_local for b in bones}
    ad = arm.animation_data
    if base:
        check_channels(base)
    floor = min((tips[b].z for b in feet), default=0.0)
    poses = sample_base(arm, base, frames, parent, world, bind)
    if existing:
        for track in list(ad.nla_tracks):
            if any(s.action == base for s in track.strips):
                ad.nla_tracks.remove(track)
        existing.name = name + " source"
        # A dangling action would be exported again by Blender's single-rig heuristic.
        existing.use_fake_user = False
    action = bpy.data.actions.new(name)
    ad.action = action
    previous = {}
    peak = 0.0
    for f in range(frames + 1):
        t = f / frames
        local, delta = {}, idle.copy()

        def refresh():
            for b in order:
                if b not in solved:
                    delta[b] = delta[parent[b]] @ local[b]

        for b in order:
            pose = poses[f][b] if base else Matrix()
            rotation = curve(angles[b], t) if b in angles else Vector()
            offset = curve(shifts[b], t) if b in shifts else Vector()
            if b in waves:
                w = waves[b]
                require(3 <= len(w) <= 5, "wave needs [x,y,z,lag,cycles] with lag and cycles optional")
                rotation += point(w[:3]) * math.sin(math.tau * ((w[4] if len(w) > 4 else 1) * t - (w[3] if len(w) > 3 else 0)))
            if b == body:
                lean = math.sin(math.tau * t)
                offset += side * (sway * lean)
                offset.z -= bob * (0.5 + 0.5 * math.cos(2 * math.tau * t))
                rotation += Vector((-side.y, side.x, 0)) * (roll * lean)
            local[b] = around(pose @ pivot[b], rotation, offset) @ pose
        solved = set()
        refresh()
        aims = {}
        for b, ph in feet.items():
            if b in preserve:
                current = poses[f][b].copy()
                for ancestor in bones[b].parent_recursive:
                    current = poses[f][ancestor.name] @ current
            else:
                current = step(t, ph, distance, duty, lift, tips[b])
                if v.length:
                    current.translation.z += floor - tips[b].z
            aims[b] = current
        # Lower the body just enough to keep straight, articulated legs in reach.
        lower = 0.0
        for b, path in routes.items():
            if len(path) >= 2 and b not in preserve:
                pts = [delta[k] @ pivot[k] for k in path + [b]]
                length = sum((y - x).length for x, y in zip(pts, pts[1:]))
                d = pts[0] - aims[b] @ pivot[b]
                lower = max(lower, d.z - math.sqrt(max(0.0, length * length * 0.999 - d.x * d.x - d.y * d.y)))
        if lower:
            delta[body].translation.z -= lower
            solved.add(body)
            refresh()
        for b, path in routes.items():
            goal = aims[b] @ pivot[b]
            if len(path) >= 2:
                err = rotate_links(path, delta[b] @ pivot[b], goal, delta, pivot)
                require(err < size * 0.0001, f"{b} misses by {err:.4g} m. Shorten the stride or adjust the joints")
            elif path:
                # A single upper link has no knee to fold. Slide its socket within the shoulder.
                upper = path[0]
                pos, end = delta[upper] @ pivot[upper], delta[b] @ pivot[b]
                rot = (end - pos).rotation_difference(goal - pos).to_matrix().to_4x4()
                rot.translation = goal - rot @ end
                delta[upper] = rot @ delta[upper]
                peak = max(peak, (rot @ pos - pos).length)
            else:
                peak = max(peak, (goal - delta[b] @ pivot[b]).length)
            solved.update(path)
            solved.add(b)
            delta[b] = aims[b]
        refresh()
        for b, pin in pins.items():
            a, enter, leave, end = pin.get("hold", (0, 0, 1, 1))
            if not a <= t <= end:
                continue
            weight = (1.0 if t >= enter else smooth((t - a) / (enter - a))) * (
                1.0 if t <= leave else smooth((end - t) / (end - leave))
            )
            host = delta[pin.get("on")]
            if pin.get("links"):
                end = point(pin["at"])
                old = delta[b] @ end
                target = old.lerp(host @ end, weight)
                err = rotate_links(chains[b], old, target, delta, pivot, point(pin["pole"]) if "pole" in pin else None)
                require(err < size * 0.0001, f"{name} at {f/fps:.3f}s: {b} cannot reach by {err:.5g} m. Move its pivot or target")
            else:
                delta[b] = delta[b].lerp(host, weight)
            solved.update(chains[b])
            refresh()
        for b in order:
            pb = arm.pose.bones[b]
            rel = delta[parent[b]].inverted() @ delta[b]
            basis = bind[b].inverted() @ rel @ bind[b]
            keyframe(pb, basis, f + 1, previous, 1e-4 * size / world.to_scale().x, curve(factors[b], t) if b in factors else None)
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for c in bag.fcurves:
                    for k in c.keyframe_points:
                        k.interpolation = "LINEAR"
    if existing and existing.users == 0:
        bpy.data.actions.remove(existing)
    print(
        f"{name}: {period:.4g} s, {frames} intervals"
        + (f", carry XY {v.x:.5g},{v.y:.5g} m/s, feet " + json.dumps(feet) if v.length else "")
    )
    if preserve:
        print("  Kept source paths for", ", ".join(sorted(preserve)), "(feet: [] to let them move with the body)")
    if v.length and abs(floor) > size * 0.001:
        print(f"  Support plane at Z {floor:.5g} m. Offset the origin when placing it in the game")
    if peak > 0.0001 * size:
        print(
            f"  sockets translate up to {peak:.4g} m. Check the join. For a separate rigid shoe try soles, otherwise shorten the stride"
        )
    return action


def check_channels(action):
    if action:
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    if any(not c.data_path.startswith("pose.bones[") for c in bag.fcurves):
                        raise ValueError(
                            f"{action.name} animates the armature object. Keep it intact or bake travel onto a root bone first"
                        )


def _stash(ad):
    action = ad.action
    if action and not any(s.action == action for t in ad.nla_tracks for s in t.strips):
        track = ad.nla_tracks.new()
        track.name, track.mute = action.name, True
        track.strips.new(action.name, int(action.frame_range[0]), action)
    ad.action = None


def build(plan):
    scene = bpy.context.scene
    meshes = [o for o in look.shown() if o.type == "MESH" and o.data.vertices]
    require(meshes, "no visible meshes. Convert the moving parts to mesh first")
    rigs = [o for o in scene.objects if o.type == "ARMATURE"]
    arm = rigs[0] if rigs else None
    boxes = {o: [o.matrix_world @ Vector(p) for p in o.bound_box] for o in meshes}
    xyz = np.array([p for box in boxes.values() for p in box])
    size = float(np.ptp(xyz, axis=0).max())
    require(size > 0, "model has zero extent")
    if plan is None:
        print("Rest joints and their parents, metres. Front -Y, up Z. Clips:", ", ".join(a.name for a in bpy.data.actions) or "none")
        for a in rigs:
            for b in a.data.bones:
                print(" ", b.name, show(a.matrix_world @ b.head_local), "on", b.parent.name if b.parent else "-")
            print("Likely feet with touchdown times:", json.dumps(contacts(soles(a, meshes, size), size)))
        if not rigs:
            print("Name pivots in joints. Mesh bounds, low and high:")
            for o, box in boxes.items():
                print(" ", o.name, show(np.min(box, axis=0)), show(np.max(box, axis=0)))
        print("Run move.py --help for examples")
        return
    fields(plan, "joints skin soles clips")
    require(isinstance(plan.get("joints", {}), dict), "joints needs a map of pivot names to parts")
    require(plan.get("clips") and isinstance(plan["clips"], dict), "supply clips by name")
    require(len(rigs) <= 1, "give each rig a file of its own")
    require(not (arm and ("joints" in plan or "skin" in plan)), "use the existing joints or start with an unrigged model")
    for o in scene.objects:
        if o != arm and o.animation_data and (o.animation_data.action or o.animation_data.nla_tracks or o.animation_data.drivers):
            require(o.type in ("LIGHT", "CAMERA"), f"{o.name} has object animation. Keep its original timeline and edit it directly")
    if arm is None:
        require(plan.get("joints"), "no rig. List the pivots and their parts in joints. See move.py --help")
        arm = bind(plan, meshes, (xyz.min(0) + xyz.max(0)) / 2, size)
    require(arm.data.bones, "the rig has no bones")
    require(not any(o.constraints for o in meshes), "bake the mesh constraints before binding")
    require(
        not arm.constraints and all(not p.constraints for p in arm.pose.bones), "bake control constraints to a plain deform rig first"
    )
    require(not arm.animation_data or not arm.animation_data.drivers, "bake drivers on the rig first")
    arm.data.pose_position = "POSE"
    ad = arm.animation_data_create()
    require(all(t.mute and len(t.strips) == 1 for t in ad.nla_tracks), "bake the layered timeline to separate actions first")
    check_channels(ad.action)
    for track in ad.nla_tracks:
        check_channels(track.strips[0].action)
    tips = soles(arm, meshes, size)
    if plan.get("soles"):
        tips = articulate(arm, meshes, tips, size)
    _stash(ad)
    for name, spec in plan["clips"].items():
        require(name.strip() and len(name.encode()) <= 63, "give clips short, nonempty names")
        if ad.action:
            _stash(ad)
        action = animate(arm, name, spec, tips, size)
    scene.frame_start, scene.frame_end = 1, int(action.frame_range[1])
    scene.frame_set(1)
    return arm


def invalid_number(value):
    raise ValueError(f"expected a finite number, got {value}")


def run(src, plan, out):
    try:
        door.open_any(src)
        if isinstance(plan, str):
            with open(plan, encoding="utf-8") as f:
                plan = json.load(f, parse_constant=invalid_number)
            require(isinstance(plan, dict), "use a JSON object containing clips")
        arm = build(plan)
        if not arm:
            return
        os.makedirs(os.path.dirname(out), exist_ok=True)
        if out.lower().endswith(".glb"):
            from .game import _export

            print("Clips:", ", ".join(_export(out, look.shown() + [arm], colors="MATERIAL")))
        else:
            bpy.context.preferences.filepaths.save_version = 0
            bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
        print("Moved copy:", out)
    except (ValueError, TypeError, KeyError, IndexError, OverflowError, RuntimeError, OSError) as err:
        raise SystemExit(f"move: {err}. See move.py --help") from None
