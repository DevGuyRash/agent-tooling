"""Sets models up inside Blender and tells what came of it as JSON, one check a line. The test next door says what should have come of it."""

from contextlib import contextmanager
import dataclasses
import json
import os
from pathlib import Path
import pickle
import sys
import tempfile

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import models
from models import covered, picture

import rigs
from rigs import colours, directing, framing, playing, repertoire, taking, viewing  # noqa: F401, rigs.colours is asked for by that name
import studio
import ties

SHAPE = 480, 300


def corners(objects):
    return [ob.matrix_world @ Vector(corner) for ob in objects for corner in ob.bound_box]


def margins(objects):
    """How much of the picture is free at the left, right, foot and top, as Blender itself sees it."""
    scene = bpy.context.scene
    bpy.context.view_layer.update()
    seen = np.array([world_to_camera_view(scene, scene.camera, point) for point in corners(objects)])
    return [float(v) for v in (seen[:, 0].min(), 1 - seen[:, 0].max(), seen[:, 1].min(), 1 - seen[:, 1].max())] + [float(seen[:, 2].min())]


def way():
    """The direction the camera looks from, in degrees round from the front and up."""
    x, y, z = bpy.context.scene.camera.matrix_world.to_3x3().col[2]
    return float(np.degrees(np.arctan2(x, -y))), float(np.degrees(np.arcsin(z)))


def shining():
    """A light that fades out and covers nothing, seen on black, and a bright see-through thing that doesn't shine, with and without a black light beside it. All in a file with a picture that's named like Blender's own."""
    found = {}
    for engine in "cpu", "eevee":
        if engine != "cpu" and studio.auto_engine(Path(bpy.app.tempdir)) != engine:
            continue  # nothing here can draw the way games do
        taken = {}
        for light, glass in (True, False), (None, True), (False, True):
            models.fresh()
            scene = bpy.context.scene
            bpy.data.images.new("Render Result", 20, 20)
            for name, shines, at, there in ("Light", True, 0, light is not False), ("Glass", False, 2, glass):
                if not there:
                    continue
                bpy.ops.mesh.primitive_plane_add(size=2, location=(at, 0, 0))
                coat = bpy.data.materials.new(name)
                coat.use_nodes = True
                bpy.context.object.data.materials.append(coat)
                nodes, links = coat.node_tree.nodes, coat.node_tree.links
                fade = nodes.new("ShaderNodeTexGradient")
                links.new(nodes.new("ShaderNodeTexCoord").outputs["Generated"], fade.inputs[0])
                if shines:
                    glow, clear, both = (nodes.new("ShaderNode" + kind) for kind in ("Emission", "BsdfTransparent", "AddShader"))
                    glow.inputs["Color"].default_value = (*[1.0 if light else 0.0] * 3, 1)
                    clear.inputs[0].default_value = (0.95, 0.95, 0.95, 1)
                    links.new(fade.outputs[0], glow.inputs["Strength"])
                    links.new(glow.outputs[0], both.inputs[0])
                    links.new(clear.outputs[0], both.inputs[1])
                    links.new(both.outputs[0], next(node for node in nodes if node.type == "OUTPUT_MATERIAL").inputs["Surface"])
                else:
                    links.new(fade.outputs[0], next(node for node in nodes if node.type == "BSDF_PRINCIPLED").inputs["Alpha"])
            eye = bpy.data.objects.new("Eye", bpy.data.cameras.new("Eye"))
            eye.data.type, eye.data.ortho_scale, eye.location = "ORTHO", 4, (1, 0, 5)
            sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
            sun.data.energy = 20 if glass else 0
            scene.collection.objects.link(sun)
            scene.collection.objects.link(eye)
            if engine != "cpu":
                studio.graphics(scene, 64)
            scene.camera, scene.render.film_transparent = eye, True
            scene.render.resolution_x, scene.render.resolution_y, scene.render.dither_intensity = 200, 100, 0
            scene.cycles.samples, scene.cycles.use_denoising = 64, False
            scene.view_settings.view_transform = "Standard"
            scene.render.image_settings.file_format, scene.render.image_settings.color_mode = "PNG", "RGBA"
            with tempfile.TemporaryDirectory() as folder:
                scene.render.filepath = str(Path(folder, "seen.png"))
                rigs.take()
                taken[light, glass] = studio.picture.load(scene.render.filepath)
        row = taken[True, False][50, 2:98]
        row = row[:, 0] * row[:, 3]
        found[engine] = {"bright": float(row[-1]), "leap": float(np.abs(np.diff(row)).max()), "changed": float(np.abs(taken[None, True][:, 104:] - taken[False, True][:, 104:]).max())}
    return found


def held():
    """A thing far from the middle and of an odd shape, in pictures of three shapes."""
    found = {}
    for shape in ((480, 300), (300, 480), (400, 400)):
        models.fresh()
        things = [models.box("Mast", (0.2, 0.2, 5), (3, 2, 0)), models.box("Hull", (6, 1, 1), (3, 2, 0))]
        with rigs.set_up(things, "hero", shape, gain=1):
            found["%dx%d" % shape] = margins(things)
    return found


def fitted():
    """Things of awkward shapes from awkward angles: how much of the picture stays free where that's least, and how far off the camera is, in lengths of the thing."""
    found = {}
    for name, size in {"train": (3, 40, 5), "jet": (4, 38, 4), "sword": (0.15, 1.1, 0.04), "dagger": (0.1, 0.04, 0.35), "mast": (0.3, 0.3, 30)}.items():
        models.fresh()
        thing = rigs.read([models.box(name.title(), size)])
        for camera in ("best", "front", "low", "above", "player"):
            for around in (0, 90, -35):
                plan = rigs.plan(thing, "catalogue", SHAPE, camera=camera, around=around)
                at, far = framing.seen(plan.eyes[0], thing.tips, SHAPE)
                found[f"{name} {camera} {around}"] = [float(min(at.min(), (1 - at).min())), float(np.linalg.norm(plan.eyes[0].at - thing.middle) / max(size)), float(far.min())]
    return found


def scaled():
    """How tall one long box is in every view of its sides, for each metre it's tall, and how tall another is that's given the same distance."""
    models.fresh()
    train, cart = rigs.read([models.box("Train", (3, 20, 4))]), rigs.read([models.box("Cart", (2, 5, 1))])
    tall = lambda plan, thing: [float(np.ptp(framing.seen(eye, thing.tips, SHAPE)[0][:, 1]) / thing.tall) for eye in plan.eyes[:6]]  # not from above and below
    sides = rigs.plan(train, "sides", SHAPE, up=0)
    return tall(sides, train), tall(rigs.plan(cart, "sides", SHAPE, up=0, far=sides.far), cart)


def sized():
    """The same white block as large as a die and as large as a hangar, in the same light."""
    found = []
    for size in (0.02, 1.0, 60.0):
        models.fresh().cycles.samples = 32
        block = models.box("Block", (size,) * 3, material=models.paint("white", (0.9, 0.9, 0.9)))
        with rigs.set_up([block], "hero", (120, 120), gain=1, ground="#202020", around=0, up=0, lens=50):
            found.append(float(picture()[50:70, 50:70].mean()))
    return found


def metered():
    """Three blocks from nearly black to nearly white, each with light measured for it, and how bright they come out."""
    found = []
    for shade in (0.02, 0.2, 0.85):
        models.fresh().cycles.samples = 16
        block = models.box("Block", (1, 1, 1), material=models.paint("shade", (shade,) * 3))
        with rigs.set_up([block], "hero", (160, 160)) as made:
            seen = picture()[55:105, 55:105].mean(2)
            found.append([float(seen.mean()), float((seen > 1).mean()), made.gains[0]])
    return found


def suited():
    """What it chooses, told nothing."""
    found = {}
    for facing in (0, 90, -120):
        models.fresh()
        with rigs.set_up(models.figure(facing), shape=SHAPE, gain=1) as made:
            around, up = way()
            found[f"figure {facing}"] = [(around - facing + 180) % 360 - 180, up, made.plan.move, made.plan.model.face is not None]
    models.fresh()
    lamp = [models.box("Foot", (0.3, 0.3, 0.1)), models.box("Flame", (0.2, 0.2, 0.3), (0, 0, 0.1), models.paint("flame", (1, 0.6, 0.2), glow=4))]
    with rigs.set_up(lamp, shape=SHAPE, gain=1) as made:
        found["lamp"] = [made.plan.light, made.why]
    models.fresh()
    with rigs.set_up([models.box("Blade", (0.05, 0.006, 0.9), material=models.paint("steel", (0.8, 0.8, 0.8), 1.0))], shape=SHAPE, gain=1) as made:
        found["blade"] = [made.plan.light, abs(way()[0])]
    models.fresh()
    with rigs.set_up([models.box("Train", (40, 5, 6))], shape=SHAPE, gain=1) as made:
        found["train"] = [made.plan.move, way()[1]]
    # Somebody small in scenery that his bones don't move, all in one mesh, as game files have it.
    models.fresh()
    ground, body = models.box("Ground", (30, 30, 0.2), (8, 8, -0.2)), models.box("Beast", (1, 2, 1.5))
    for ob, bone in ((ground, "neutral_bone"), (body, "Spine")):
        ob.vertex_groups.new(name=bone).add(range(8), 1, "REPLACE")
    bpy.ops.object.select_all(action="DESELECT")
    for ob in (body, ground):
        ob.select_set(True)
    bpy.context.view_layer.objects.active = ground
    bpy.ops.object.join()
    bones = bpy.data.objects.new("Bones", bpy.data.armatures.new("Bones"))
    bpy.context.scene.collection.objects.link(bones)
    ground.modifiers.new("Bones", "ARMATURE").object = bones
    with rigs.set_up([ground], shape=SHAPE, gain=1) as made:
        found["beast"] = [float(v) for v in (*made.plan.model.middle, made.plan.model.size)] + [made.rig.room.floor is None]
    return found


def looped():
    """For every movement, in a film of an awkward length: how far things move from the last picture to the first, and at most between any two others."""
    models.fresh()
    things = models.figure()
    found = {}
    for move in rigs.MOVES:
        with rigs.set_up(things, "weathers" if move == "change" else "details" if move == "tour" else "campfire", (160, 100), move=move, gain=1) as made:
            frames = made.film(seconds=7.3)
            scene = bpy.context.scene
            lamps = [ob for ob in scene.objects if ob.type == "LIGHT"]
            told = []
            for frame in range(scene.frame_start, scene.frame_end + 1):
                scene.frame_set(frame)
                eye = scene.camera
                told.append([*(eye.matrix_world.translation / 2), *[v for row in eye.matrix_world.to_3x3() for v in row], eye.data.lens / 100, *[v for lamp in lamps for v in (*lamp.matrix_world.to_3x3().col[2], lamp.data.energy / (lamp.get("watts") or 1))]])
            told = np.array(told)
            steps = np.abs(np.diff(told, axis=0)).max(1)
            found[move] = [frames, scene.frame_end - scene.frame_start + 1, float(np.abs(told[0] - told[-1]).max()), float(steps.max()), float(np.ptp(told, axis=0).max())]
    return found


def played():
    """A model's own movements in a film: whether they end as they began, how long it gets, and whether they stay in the picture."""
    found = {}
    for name, clips in (("goes on", (("Walk", 20, 1.5, True),)), ("ends elsewhere", (("Open", 30, 0.6, False),)), ("both", (("Walk", 20, 1.5, True), ("Fall", 24, -0.5, False), ("Idle", 40, 0.05, True)))):
        scene = models.fresh()
        thing = models.box("Thing", (1, 1, 1))
        for clip in clips:
            models.nod(thing, *clip)
        with rigs.set_up([thing], "hero", SHAPE, gain=1, move="drift") as made:
            frames, heights, free = made.film(seconds=6), [], []
            for frame in range(scene.frame_start, scene.frame_end + 2):
                scene.frame_set(frame)
                heights.append(thing.matrix_world.translation.z)
                free.append(min(margins([thing])[:4]))
            steps = np.abs(np.diff(heights))
            found[name] = [frames / 24, float(abs(heights[-1] - heights[0])), float(steps.max()), float(max(heights) - min(heights)), min(free[:-1]), heights[0]]
    return found


def together():
    """A scene in which two things move at once, each with an action of its own and no name for the whole. How many movements that is, and how high each stands through it."""
    scene = models.fresh()
    things = [models.box("Left", (1, 1, 1), (-1, 0, 0)), models.box("Right", (1, 1, 1), (1, 0, 0))]
    for thing, (first, last) in zip(things, ((1, 21), (11, 31))):
        for frame, height in ((first, 0.5), ((first + last) / 2, 1.5), (last, 0.5)):
            thing.location.z = height
            thing.keyframe_insert("location", frame=frame)
    scene.frame_start, scene.frame_end = 1, 31
    has = rigs.movements(things)
    playing, told = rigs.play(things, rigs.programme(has, 2.5), 101, 60), []  # twice through, twice as fast as that would take
    for frame in (101, 106, 111, 116, 121, 131, 136, 141, 146, 151, 161):
        scene.frame_set(frame)
        told.append([round(thing.location.z, 3) for thing in things])
    playing.stop()
    scene.frame_set(1)
    return [list(one) for one in has], told, [round(thing.location.z, 3) for thing in things], [thing.animation_data.action.name for thing in things]


def walked():
    """Films that come near to something: whether a face stays whole and sharp on the way to it, from where a player walks round a small thing, and whether all of a tower's height is in the
    picture of somebody who goes round it, and how far he looks round from one picture to the next where he turns back."""
    scene, found = models.fresh(), {}
    things = models.figure()
    with rigs.set_up(things, "portrait", SHAPE, camera="best", move="push", gain=1) as made:
        made.film(seconds=6)
        cut, blurred, near = 0, 0.0, 0
        for frame in range(1, scene.frame_end + 1):
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            head = np.array([world_to_camera_view(scene, scene.camera, point) for point in corners(things[1:2])])
            if np.ptp(head[:, 1]) > 1 / 3:
                near += 1
                cut += bool(head[:, :2].min() < 0 or head[:, :2].max() > 1)
                blurred = max(blurred, abs(head[:, 2].min() - scene.camera.data.dof.focus_distance) / head[:, 2].min())
        found["face"] = [near, cut, float(blurred)]
    scene = models.fresh()
    things = models.figure()
    for thing in things[1:]:
        models.nod(thing, "Rise", 96, 1.2)  # his head with its eyes goes up by more than its own height, and down again
    with rigs.set_up(things, "portrait", SHAPE, move="still", gain=1) as made:
        made.film(seconds=4)
        off = []
        for frame in range(1, scene.frame_end + 1, 6):
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            off.append(max(abs(v - 0.5) for v in world_to_camera_view(scene, scene.camera, things[1].matrix_world.translation)[:2]))
        found["follows"] = max(off)
    models.fresh()
    lamp = [models.box("Lamp", (0.2, 0.2, 0.32))]
    with rigs.set_up(lamp, "player", SHAPE, gain=1) as made:
        made.film(seconds=4)
        eyes = []
        for frame in range(1, 90, 8):
            bpy.context.scene.frame_set(frame)
            eyes.append(bpy.context.scene.camera.matrix_world.translation.copy())
        found["player"] = [min(eye.z for eye in eyes), max(eye.z for eye in eyes), min((eye.xy).length for eye in eyes)]
    models.fresh()
    tower = [models.box("Tower", (9, 14, 20))]
    with rigs.set_up(tower, shape=(480, 270), move="walk", gain=1) as made:
        made.film(seconds=4)
        found["on foot"] = []
        for frame in range(1, 90, 8):
            bpy.context.scene.frame_set(frame)
            bpy.context.view_layer.update()
            found["on foot"].append(min(margins(tower)[2:]))
    ways = rigs.plan(tower, shape=(480, 270), move="walk", place=dict(arc=140)).film(seconds=4, fps=24).track.turn[:, :, 2]  # there and back
    steps = np.degrees(np.arccos(np.clip((ways * np.roll(ways, -1, 0)).sum(1), -1, 1)))
    found["and back"] = [float(steps.max()), float(np.median(steps))]
    return found


def placed():
    """In a place that somebody built, with its own floor, sun and sky."""
    scene = models.fresh()
    bpy.ops.mesh.primitive_plane_add(size=80)
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    scene.collection.objects.link(sun)
    scene.world = bpy.data.worlds.new("Sky")
    thing = models.box("Thing", (1, 0.4, 2))
    with rigs.set_up([thing], "catalogue", SHAPE, gain=1) as made:
        lamps = [ob for ob in scene.objects if ob.type == "LIGHT" and ob is not sun]
        alone = [ob.light_linking.receiver_collection is not None and [o.name for o in ob.light_linking.receiver_collection.objects] == ["Thing"] for ob in lamps]
        made.film(seconds=2)
        before = np.array(scene.camera.matrix_world)
        scene.frame_set(1 + 12)
        turned = abs(np.degrees(thing.matrix_world.to_euler().z))
        return dict(world=scene.world.name, sun=sun.hide_render, alone=alone, turned=float(turned), camera=float(np.abs(np.array(scene.camera.matrix_world) - before).max()), floors=sum(ob.type == "MESH" for ob in scene.objects))


def planned():
    """What a plan tells before anything stands in the scene, beside what the camera then does."""
    scene = models.fresh()
    things = models.figure()
    models.nod(things[1], "Walk", 20, 0.4)
    before = models.state()
    plan = rigs.plan(things, "hero", SHAPE, place=dict(arc=100, lens=30, up=6, fill=0.5))
    film, eye = plan.film(seconds=5, fps=30), plan.eyes[0]
    same, off = models.state() == before, []
    round_ = [float(np.degrees(np.arctan2(eye.at[0], -eye.at[1])) - plan.around) for eye in film.eyes]
    with plan.set_up(gain=1) as made:
        off.append(float(np.abs(np.array(scene.camera.matrix_world.translation) - eye.at).max()))
        made.film(film)
        for frame in (1, 40, film.frames):
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            off.append(float(np.abs(np.array(scene.camera.matrix_world.translation) - film.eyes[frame - 1].at).max()))
        rate = scene.render.fps / scene.render.fps_base
    # A place that slides its picture up, so that the model stands low in it, a little and more than there's room for.
    slides = []
    for shape in (SHAPE, SHAPE[::-1]):
        for low in (0.05, 0.4):
            place = dict(arc=100, lens=30, up=6, fill=0.6, low=low, left=-0.03)
            with rigs.set_up(things, "hero", shape, gain=1, place=place) as made:
                still = margins(things)[:4]
                told = framing.seen(made.plan.eyes[0], made.plan.model.tips, shape)[0]
                made.film(seconds=1)
                scene.frame_set(1)
                slides.append([low, still, margins(things)[:4], [float(v) for v in (told[:, 0].min(), 1 - told[:, 0].max(), 1 - told[:, 1].max(), told[:, 1].min())]])
    train = [models.box("Train", (2, 20, 3))]
    turned = rigs.plan(train, "catalogue", SHAPE, place=dict(arc=100)).film(seconds=2)
    return dict(slides=slides, sweeps=[float(v) for v in (*turned.box[0], *turned.box[1])], same=same, off=max(off), round=max(map(abs, round_)), seconds=film.seconds, frames=film.frames, rate=rate, higher=float(film.box[1][2] - plan.box[1][2]), lens=eye.lens)


def cut():
    """Pictures with nothing behind the model: how much is covered at a corner of the picture, on the model and in its shade, for a set-up and for the light alone."""
    found = {}
    for engine in ("cpu", "eevee"):
        if engine != "cpu" and studio.auto_engine(Path(bpy.app.tempdir)) != engine:
            continue  # nothing here can draw the way games do
        scene = models.fresh()
        if engine != "cpu":
            studio.graphics(scene, 32)
        scene.cycles.samples = 64
        block = models.box("Block", (1, 1, 1))
        with rigs.set_up([block], "sunset", (240, 160), ground="clear", gain=1, around=0, up=25):
            seen = covered()[:, :, 3]
        found[engine] = [float(seen[:12, :12].mean()), float(seen[70:80, 115:125].mean()), float(np.quantile(seen[120:], 0.97))]
    scene = models.fresh()
    scene.cycles.samples = 64
    block = models.box("Block", (1, 1, 2), (5, 7, 0))
    told = {}
    with rigs.cut_out((4.5, 6.5, 0), (5.5, 7.5, 2), [block], shape=(120, 200)) as light:  # an upright picture
        for far in (0.0, 9.0):
            light.aim(90, 10, (-0.7, -0.5, 1.1, 2.5), far)
            bpy.context.view_layer.update()
            right, up, _ = scene.camera.matrix_world.to_3x3().col
            told[f"upright {far}"] = [list(world_to_camera_view(scene, scene.camera, Vector((5, 7, 0)) + right * x + up * y))[:2] for x, y in ((-0.7, -0.5), (1.1, 2.5))]
    with rigs.cut_out((4.5, 6.5, 0), (5.5, 7.5, 2), [block], shape=(200, 200)) as light:
        for far in (0.0, 9.0):
            light.aim(90, 10, (-1.5, -0.5, 1.5, 2.5), far)
            bpy.context.view_layer.update()
            back = scene.camera.matrix_world.to_3x3().col[2]
            up, right = scene.camera.matrix_world.to_3x3().col[1], scene.camera.matrix_world.to_3x3().col[0]
            told[f"frame {far}"] = [list(world_to_camera_view(scene, scene.camera, Vector((5, 7, 0)) + right * x + up * y))[:2] for x, y in ((-1.5, -0.5), (1.5, 2.5))]
            told[f"way {far}"] = list(back)
        for how in ("none", "unseen", "shade", "alone", "bare"):
            light.lie(how)
            seen = covered()
            told[how] = [float(seen[..., 3].mean()), float(seen[100, 100, 3]), float(seen[150:, :, :3].mean()), block.hide_render]
        light.lie("none")
        light.aim(90, 40, (-1.5, -0.5, 1.5, 2.5))  # from where the top of it can be seen too, which the lamps behind it light
        whole, each = covered()[..., :3].mean(), []
        for name in light.lamps:
            light.only(name)
            each.append(float(covered()[..., :3].mean() / whole))
        light.only("sky", 0)
        both = float(covered()[..., :3].mean() / whole)
        light.only()
        told["lamps"] = [light.lamps, each, float(covered()[..., :3].mean() / whole), both]
    told["left"] = [ob.name for ob in scene.objects]
    return found, told


def holes():
    """How much of the picture a fence covers in the outline set-up, where half of its surface is cut away."""
    scene = models.fresh()
    scene.cycles.samples = 16
    bpy.ops.mesh.primitive_plane_add(size=2, location=(0, 0, 1), rotation=(np.pi / 2, 0, 0))
    fence = bpy.context.object
    fence.data.materials.append(models.paint("wire"))
    tree = fence.material_slots[0].material.node_tree
    where, checks = tree.nodes.new("ShaderNodeTexCoord"), tree.nodes.new("ShaderNodeTexChecker")
    checks.inputs["Color1"].default_value, checks.inputs["Color2"].default_value, checks.inputs["Scale"].default_value = (0, 0, 0, 1), (1, 1, 1, 1), 8
    tree.links.new(where.outputs["Generated"], checks.inputs["Vector"])
    tree.links.new(checks.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Alpha"])
    with rigs.set_up([fence], "outline", (200, 200), around=0, up=0) as made:
        return float((picture().mean(2) < 0.4).mean()), margins([fence])[:4], made.plan.up


def one_of_many():
    """One thing out of a scene full of them, and a scene whose floor says it's part of a stage."""
    models.fresh()
    lamp, house = models.box("Lamp", (0.3, 0.3, 0.5), (4, 0, 0)), models.box("House", (8, 8, 6), (0, 12, 0))
    with rigs.set_up([lamp], "catalogue", (120, 80), gain=1) as made:
        alone = [made.plan.stage, house.hide_render, float(picture()[4:20, 4:20].mean())]
        try:
            made.look("bakc")
            alone.append("nothing went wrong")
        except ValueError as error:
            alone.append(str(error))
    house["stage"] = True
    return alone, house.hide_render, rigs.read().objects == [lamp], rigs.plan([lamp]).stage


def again():
    """A film, another at an odd rate, and then a picture, one after the other with the same set-up."""
    scene = models.fresh()
    things = models.figure()
    models.nod(things[1], "Walk", 20, 0.2)
    with rigs.set_up(things, "sides", SHAPE, gain=1) as made:
        made.look("back")
        still = np.array(scene.camera.matrix_world)
        made.film(seconds=1)
        frames = made.film(seconds=2, fps=29.97, clip="walk")
        rate = scene.render.fps / scene.render.fps_base
        made.look("back")
        scene.frame_set(9)
        found = [frames, rate, float(np.abs(np.array(scene.camera.matrix_world) - still).max()), len(bpy.data.actions)]
        made.remove()  # and once more at the end of the block, which must not matter
    return found


def struck(objects, many=(24, 15)):
    """What the open camera looks at, found with rays: for each object the share of the picture it fills, and how far away the nearest thing is, in lengths of the way to
    what's sharp."""
    scene = bpy.context.scene
    bpy.context.view_layer.update()
    graph, eye, names = bpy.context.evaluated_depsgraph_get(), scene.camera, {ob.name for ob in objects}
    high, _, low, _ = eye.data.view_frame(scene=scene)  # its corners, a metre away
    found, near = dict.fromkeys(sorted(names), 0.0), []
    for i in range(many[0]):
        for j in range(many[1]):
            x, y = low.x + (high.x - low.x) * (i + 0.5) / many[0], low.y + (high.y - low.y) * (j + 0.5) / many[1]
            way = eye.matrix_world.to_3x3() @ Vector((x, y, high.z)).normalized()
            start = eye.matrix_world.translation
            for _ in range(40):  # through what's only there for the stage
                hit, there, _, _, ob, _ = scene.ray_cast(graph, start, way)
                if not hit or ob.name in names:
                    break
                start = there + way * 1e-4 * eye.data.dof.focus_distance
            if hit:
                found[ob.name] += 1 / many[0] / many[1]
                near.append((there - eye.matrix_world.translation).length / eye.data.dof.focus_distance)
    return found, float(np.quantile(near, 0.05)) if near else 0.0


def oddities():
    """Things that have nothing in common but that somebody may want to look at."""
    rng = np.random.default_rng(1)

    def leaves():
        middle = rng.normal(size=(600, 3))
        middle = middle / np.linalg.norm(middle, axis=1)[:, None] * rng.uniform(0.6, 1, (600, 1)) + [0, 0, 1.4]
        a = rng.normal(size=(600, 3)) * 0.05
        b = np.cross(a, rng.normal(size=(600, 3)))
        b *= 0.09 / np.linalg.norm(b, axis=1)[:, None]
        return [models.sheet("Leaves", np.stack([middle - a - b, middle + a - b, middle + a + b, middle - a + b], 1).reshape(-1, 3), [tuple(range(4 * i, 4 * i + 4)) for i in range(600)])]

    def cloth():
        x, y = np.meshgrid(np.linspace(-1, 1, 20), np.linspace(-1, 1, 20))
        height = 1 + 0.12 * np.sin(7 * x) * np.cos(4 * y) - 0.35 * (x * x + y * y)
        return [models.sheet("Cloth", np.stack([x, y, height], 2).reshape(-1, 3), [(20 * i + j, 20 * i + j + 1, 20 * i + 21 + j, 20 * i + 20 + j) for i in range(19) for j in range(19)])]

    def room():
        walls = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
        shell = models.sheet("Walls", [(x, y, z) for z in (0, 2.7) for x, y in ((-2.5, -2), (2.5, -2), (2.5, 2), (-2.5, 2))], walls)
        return [shell, models.box("Table", (1.4, 0.8, 0.7), (0, 0.4, 0)), models.box("Lamp", (0.2, 0.2, 0.3), (0.3, 0.4, 0.7), models.paint("shade", (1, 0.8, 0.5), glow=4))]

    def fence():
        bars = [models.box(f"Bar {i}", (0.02, 0.02, 1.5), (0.1 * i, 0, 0)) for i in range(-10, 11)]
        return [*bars, models.box("Rail", (2.1, 0.03, 0.04), (0, 0.03, 1.2))]

    def furred():
        hair = bpy.data.hair_curves.new("Fur")
        hair.add_curves([4] * 40)
        roots = np.column_stack([rng.uniform(-0.45, 0.45, (40, 2)), np.ones(40)])
        strands = roots[:, None] + np.array([0, 0, 0.1]) * np.arange(4)[None, :, None]
        hair.position_data.foreach_set("vector", strands.astype(np.float32).ravel())
        fur = bpy.data.objects.new("Fur", hair)
        bpy.context.scene.collection.objects.link(fur)
        return [models.box("Skin", (1, 1, 1)), fur]

    def coin():
        bpy.ops.mesh.primitive_cylinder_add(radius=0.012, depth=0.002, location=(0, 0, 0.001))
        return [bpy.context.object]

    return dict(
        triangle=lambda: [models.sheet("Triangle", [(-0.5, 0, 0), (0.5, 0, 0), (0, 0, 0.9)], [(0, 1, 2)])],
        flat=lambda: [models.sheet("Tile", [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [(0, 1, 2, 3)])],
        coin=coin,
        leaves=leaves,
        cloth=cloth,
        room=room,
        fence=fence,
        parts=lambda: [models.box(f"Part {i}", rng.uniform(0.03, 0.22, 3), (*rng.uniform(-1.4, 1.4, 2), 0)) for i in range(60)],
        train=lambda: [models.box("Train", (3, 40, 4)), models.box("Chimney", (0.8, 0.8, 1.5), (0, -16, 4))],
        furred=furred,
        figure=models.figure,
    )


def anything():
    """The film to judge by, of things that have nothing in common: how it's cut, how much every stretch shows and how near the nearest thing comes."""
    found = {}
    for name, made in oddities().items():
        scene = models.fresh()
        things = made()
        plan = rigs.plan(things, "inspection", SHAPE)
        film, again = plan.film(), rigs.plan(things, "inspection", SHAPE).film()
        with plan.set_up() as made:
            made.film(film)
            seen = []
            for beat in film.beats:
                scene.frame_set(beat.best)
                shares, near = struck(things)
                seen.append([beat.name, sum(shares.values()), near])
        film_middle = (plan.model.points.min(0) + plan.model.points.max(0)) / 2
        eyes = lambda told: [film.eyes[beat.best - 1] for beat in film.beats if told(beat)]
        found[name] = dict(
            seen=seen, frames=film.frames, cuts=[[beat.first, beat.last, beat.best] for beat in film.beats], why=all(beat.why for beat in film.beats), left=all(len(one) == 3 and all(one) for one in film.left),
            round_=[[float(np.linalg.norm(eye.at - film_middle)), float(np.degrees(np.arcsin(eye.turn[2, 2])))] for eye in eyes(lambda beat: beat.why == "all of it, always from as far away")],
            inside=[float(eye.at[2]) for eye in eyes(lambda beat: beat.name.startswith("inside"))], outside=sum(beat.why.startswith("all of it") for beat in film.beats),
            high=float(plan.model.high[2]), same=[list(beat) for beat in film.beats] == [list(beat) for beat in again.beats] and bool(np.array_equal(film.track.at, again.track.at)),
        )
        if name == "triangle":
            found[name]["every"] = len(rigs.plan(things, "inspection", SHAPE, every=True).film().beats)
            with rigs.set_up(things, "gait", SHAPE, gain=1):  # which looks at it from its side, and that's its edge
                found[name]["gait"] = sum(struck(things)[0].values())
    return found


def equally_good():
    """What's chosen out of several that are equally good, but for the last digit of each, which is another one every time: [the highest, all of them from the highest down, the best of some letters]."""
    dice, found = np.random.default_rng(5), []
    for _ in range(50):
        marks = np.array([0.1 + 0.2, 0.25, 0.3, 0.3, 0.1, 0.3]) * (1 + 4e-16 * dice.uniform(-1, 1, 6))  # of which the first is a hair larger already
        found.append([ties.highest(marks), ties.highest_first(marks).tolist(), ties.best("abcdef", dict(zip("abcdef", marks)).get)])
    others = [ties.highest([0.3, 0.3001]), ties.highest([0.3, 0.3001], 0.01), ties.highest([-3.0, -1.0, -1.0]), ties.highest([0.0, 0.0]), ties.highest([-np.inf, 2.0]), ties.highest_first([-np.inf, 2.0]).tolist()]
    return dict(found=found, others=others)


def handed_on():
    """Whether films are the same once they've been written down and read back, by the name of each: one that finds its own way with a lamp along and one round something that moves."""
    found = {}
    for name, setup in ("room", "inspection"), ("moving", "hero"):
        models.fresh()
        things = oddities()["room" if name == "room" else "figure"]()
        if name == "moving":
            models.nod(things[0], "Nod", 20, 0.1)
        film = rigs.plan(things, setup, SHAPE).film()
        again = directing.Film.of(json.loads(json.dumps(film.plain())))
        same = [np.array_equal(one, other) if isinstance(one, np.ndarray) else one == other for one, other in ((getattr(film.track, one.name), getattr(again.track, one.name)) for one in dataclasses.fields(film.track))]
        with rigs.plan(things, setup, SHAPE).set_up() as up:
            found[name] = all(same) and bool(film.beats or film.turns) and np.array_equal(film.box, again.box) and (again.turns, again.fps, again.beats, again.left) == (film.turns, film.fps, film.beats, film.left) and up.film(again) == film.frames
    return found


def nudged():
    """For things full of parts that are equally good: how many of some films round them are cut otherwise, and how far off the camera is in the others, once the last digit of everything that was read is
    another. That's what other processors and other numbers of threads do to a sum."""
    rng, found = np.random.default_rng(7), {}

    def nudge(one):
        if isinstance(one, np.ndarray):
            return (one * (1 + 4e-16 * rng.uniform(-1, 1, one.shape))).astype(one.dtype) if one.dtype.kind == "f" else one
        if dataclasses.is_dataclass(one):
            return dataclasses.replace(one, **{field.name: nudge(getattr(one, field.name)) for field in dataclasses.fields(one) if field.name != "objects"})
        if isinstance(one, (list, tuple)):
            some = [nudge(each) for each in one]
            return type(one)(*some) if hasattr(one, "_fields") else type(one)(some)
        return one

    for name, many in (("fence", 5), ("parts", 2)):
        models.fresh()
        model = rigs.read(oddities()[name](), films=True)
        first, others = rigs.plan(model, "inspection", SHAPE).film(), [rigs.plan(nudge(model), "inspection", SHAPE).film() for _ in range(many)]
        alike = [film for film in others if [list(beat) for beat in film.beats] == [list(beat) for beat in first.beats]]
        found[name] = [many - len(alike), max([float(np.abs(film.track.at - first.track.at).max()) for film in alike], default=0.0)]
    return found


def sight():
    """What a look is said to show of a model beside what rays from the camera find there: how much of what it shows is really in sight, and how much of what's in sight it
    shows. And how much it shows of something right behind a thin wall."""
    found = []
    for name, made in dict(figure=models.figure, room=oddities()["room"], leaves=oddities()["leaves"]).items():
        scene = models.fresh()
        model = rigs.read(made())
        graph = bpy.context.evaluated_depsgraph_get()
        for around in (0, 50, 200):
            eye = viewing.Look(model.middle, around, 10, 50, 3 * model.size).eye
            clear, square, _ = viewing.seen(model, eye, SHAPE)
            some = np.random.default_rng(2).permutation(len(model.points))[:3000]
            some = some[np.abs(square[some]) > 0.2]
            true = []
            for point in model.points[some]:
                way = Vector(point - eye.at)
                hit, there, *_ = scene.ray_cast(graph, Vector(eye.at), way.normalized())
                true.append(hit and (there - Vector(eye.at)).length > way.length - 2e-3 * model.size)
            true, clear = np.array(true), clear[some]
            found.append([f"{name} from {around} degrees round", float((true & clear).sum() / clear.sum()), float((true & clear).sum() / true.sum())])
    models.fresh()
    model = rigs.read([models.box("Wall", (3, 0.02, 2)), models.box("Behind", (1, 0.3, 1), (0, 0.2, 0.5))])
    clear = viewing.seen(model, viewing.Look(model.middle, 0, 5, 50, 3 * model.size).eye, SHAPE)[0]
    return [float(clear[model.closer.thing == model.closer.things.index("Behind")].mean()), *found]


def led():
    """Three blocks that don't move by themselves: one copies where something else is, and the others are shaped by nodes that read where a second and a third thing are, which one
    knows by itself and the other is handed. All go up two metres within two seconds. How high they are in a film that lets them take four, at its beginning, half way and at its
    end, and how much of the picture they fill wherever a film to judge them by goes near while they move."""
    scene = models.fresh()
    held, *shaped = (models.box(name, (1, 1, 1), (3 * i, 0, 0)) for i, name in enumerate(("Held", "Shaped", "Handed")))
    guides = [bpy.data.objects.new(name, None) for name in ("Guide", "Other guide", "Third guide")]
    for guide in guides:
        scene.collection.objects.link(guide)
        guide.location = (0, 0, 0.5) if guide.name == "Guide" else (0, 0, 0)
        for frame, up in ((1, 0), (49, 2)):
            guide.location.z += up
            guide.keyframe_insert("location", frame=frame)
        for curve in playing.curves(guide.animation_data.action):
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"
    held.constraints.new("COPY_LOCATION").target = guides[0]
    for block, guide in zip(shaped, guides[1:]):
        tree = bpy.data.node_groups.new("Lift", "GeometryNodeTree")
        for way in ("INPUT", "OUTPUT"):
            tree.interface.new_socket("Geometry", in_out=way, socket_type="NodeSocketGeometry")
        wanted = tree.interface.new_socket("Guide", in_out="INPUT", socket_type="NodeSocketObject")
        given, made, info, lift = (tree.nodes.new(kind) for kind in ("NodeGroupInput", "NodeGroupOutput", "GeometryNodeObjectInfo", "GeometryNodeSetPosition"))
        tree.links.new(given.outputs[0], lift.inputs["Geometry"])
        tree.links.new(info.outputs["Location"], lift.inputs["Offset"])
        tree.links.new(lift.outputs[0], made.inputs[0])
        modifier = block.modifiers.new("Lift", "NODES")
        modifier.node_group = tree
        if block.name == "Shaped":
            info.inputs["Object"].default_value = guide
            continue
        tree.links.new(given.outputs["Guide"], info.inputs["Object"])
        if hasattr(modifier, "properties"):
            getattr(modifier.properties.inputs, wanted.identifier).value = guide
        else:
            modifier[wanted.identifier] = guide
    scene.frame_start, scene.frame_end = 1, 49
    scene.frame_set(1)
    things, heights = [held, *shaped], []
    top = lambda ob: float(max((ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world @ Vector(corner)).z for corner in ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).bound_box))
    has = rigs.movements(things)
    with playing.Playing(things, [repertoire.Turn(has[0].name, 4.0)], 1, 96):
        for frame in (1, 49, 97):
            scene.frame_set(frame)
            heights.append([top(ob) for ob in things])
    with rigs.set_up(things, "inspection", SHAPE, order="moves") as up:
        film = up.plan.film()
        up.film(film)
        near = []
        for beat in film.beats:
            if ": " in beat.name:
                scene.frame_set(beat.best)
                near.append(sum(struck(things)[0].values()))
    return [[one.name for one in has], heights, near]


def stepping():
    """Two shoes right beside each other under somebody. The left one steps forward while the other stays where it is, and then that one sinks into the ground."""
    models.fresh()
    things = [models.box("Body", (0.4, 0.3, 1.2), (0, 0, 0.1))]
    for side, x, keys in (("L", 0.055, {0: (0, 0, 0), 12: (0, -0.25, 0.3), 24: (0, -0.5, 0), 48: (0, -0.5, 0)}), ("R", -0.055, {0: (0, 0, 0), 24: (0, 0, 0), 36: (0, 0, -0.1), 48: (0, 0, 0)})):
        things.append(models.box(f"Shoe.{side}", (0.1, 0.25, 0.1), (x, 0, 0)))
        models.act(things[-1], "Step", keys)
    return [[beat.name, beat.why] for beat in rigs.plan(things, "inspection", SHAPE).film().beats if beat.name.startswith("Step: ")]


def treasure():
    """A chest with a pearl in it, whose lid goes up in a movement, on a foot that has a gem on its underside. In which stretch of the film each fills most of the picture,
    how much of it, and whether the lid is open then. And what comes of telling it where to go."""
    scene = models.fresh()
    wood, red, blue = models.paint("wood", (0.4, 0.2, 0.1)), models.paint("red", (0.8, 0.05, 0.05)), models.paint("blue", (0.05, 0.1, 0.8))
    walls = [models.box("Wall", size, at, wood) for size, at in (((1, 0.05, 0.5), (0, -0.375, 0.3)), ((1, 0.05, 0.5), (0, 0.375, 0.3)), ((0.05, 0.8, 0.5), (-0.475, 0, 0.3)), ((0.05, 0.8, 0.5), (0.475, 0, 0.3)))]
    bottom, foot = models.box("Bottom", (1, 0.8, 0.05), (0, 0, 0.25), wood), models.box("Foot", (0.3, 0.3, 0.25), material=wood)
    lid, pearl, gem = models.box("Lid", (1, 0.8, 0.05), (0, 0, 0.8), wood), models.box("Pearl", (0.12, 0.12, 0.12), (0.2, 0.1, 0.3), red), models.box("Gem", (0.12, 0.12, 0.02), (0.36, -0.25, 0.23), blue)
    models.nod(lid, "Open", 24, 2.5, back=False)
    things = [*walls, bottom, foot, lid, pearl, gem]
    shown = lambda film: [(beat, *(round(struck(things)[0][name], 3) for name in ("Pearl", "Gem")), float(lid.matrix_world.translation.z)) for beat in film.beats if not scene.frame_set(beat.best)]
    found = {}
    with rigs.set_up(things, "inspection", SHAPE) as made:
        film = made.plan.film()
        made.film(film)
        told = shown(film)
        for i, name in ((1, "Pearl"), (2, "Gem")):
            best = max(told, key=lambda one: one[i])
            found[name] = [best[0].name, best[0].why, best[i], best[3]]
        found["opens"] = [[beat.name, height] for beat, *_, height in told if beat.name.startswith("Open, ")]
        cut = next(beat.first for beat in film.beats if beat.name.startswith("Open, "))  # where it stood still up to then
        heights = []
        for frame in (cut - 1, cut - 0.75, cut + 0.25, cut):
            scene.frame_set(int(np.floor(frame)), subframe=frame % 1)
            heights.append([float(lid.matrix_world.translation.z), *map(float, scene.camera.matrix_world.translation)])
        found["cut"] = heights
    for name, asked in dict(only=dict(visit="Pearl", most=0, order="places"), spot=dict(visit=(0.36, -0.25, 0.23, 0.1), most=0, order="places"), skip=dict(skip=("detail", "Open"), clips=()), part=dict(only="Lid", clips=())).items():
        plan = rigs.plan(things, "inspection", SHAPE, **asked)
        film = plan.film()
        beats = [beat.name for beat in film.beats]
        eye = film.eyes[film.beats[0].best - 1]
        found[name] = [beats, [float(v) for v in eye.at - eye.turn[:, 2] * eye.far], float(film.seconds)]
    try:
        rigs.plan(things, "inspection", SHAPE, visit="Ruby").film()
    except ValueError as error:
        found["no such part"] = str(error)
    long = rigs.plan(things, "inspection", SHAPE).film(seconds=20, fps=12)
    found["asked for"] = [long.seconds, long.frames]
    return found


def closed():
    """The inside of a room without a window, drawn by following rays: how bright its best pictures are, and whether the lamp for that is out in a still."""
    scene = models.fresh()
    scene.cycles.samples = 16
    things = oddities()["room"]()
    things.pop()  # its own lamp
    with rigs.set_up(things, "inspection", (96, 60), circles=(0, 5), most=0) as made:
        film = made.plan.film()
        made.film(film)
        bright = []
        for beat in film.beats:
            if "inside" in beat.name:
                scene.frame_set(beat.best)
                bright.append(float(np.median(picture())))
        torch = next(ob for ob in scene.objects if ob.type == "LIGHT" and ob.parent == scene.camera)
        lit = torch.data.energy
        made.look(0)
        return bright, lit, torch.data.energy


def adorned():
    """Somebody in a plain coat with a brooch of many coloured stones, filmed to be enjoyed. For every slow stretch of it how much of his head the picture's edge cuts off at most,
    and for every close-up how much of the picture the brooch fills."""
    scene = models.fresh()
    things, rng = models.figure(), np.random.default_rng(4)
    stones = [models.paint(f"stone {i}", colour) for i, colour in enumerate(((0.9, 0.1, 0.1), (0.1, 0.2, 0.9), (0.9, 0.7, 0.1), (0.1, 0.7, 0.3)))]
    brooch = [models.box(f"Stone {i}", (0.03, 0.02, 0.03), (rng.uniform(-0.1, 0.1), -0.16, rng.uniform(1.1, 1.3)), stones[i % 4]) for i in range(40)]
    things += brooch
    cuts, shares = {}, []
    with rigs.set_up(things, "cinematic", SHAPE, gain=1) as made:
        film = made.plan.film()
        made.film(film)
        head = [things[1].matrix_world @ Vector(corner) for corner in things[1].bound_box]
        for beat in film.beats:
            if beat.last - beat.first < 2.5 * film.fps:
                scene.frame_set(beat.best)
                shown = struck(things)[0]
                shares.append(sum(shown[stone.name] for stone in brooch))
            elif not beat.name.startswith("up along"):  # which goes past it on its way up
                worst = 0.0
                for frame in np.linspace(beat.first, beat.last, 7).round().astype(int):
                    scene.frame_set(int(frame))
                    seen = np.array([world_to_camera_view(scene, scene.camera, point) for point in head])
                    low, high = seen[:, :2].min(0), seen[:, :2].max(0)
                    inside = np.clip(np.minimum(high, 1) - np.maximum(low, 0), 0, None) / (high - low)
                    much = float(inside.prod())  # how much of its box is in the picture
                    worst = max(worst, min(much, 1 - much))
                cuts[beat.name] = worst
    return cuts, shares


def cinema():
    """The film to enjoy, of somebody who walks: whether it's in several places and close by at times, never empty, and as long as his movements take."""
    scene = models.fresh()
    things = models.figure()
    for thing in things:
        models.nod(thing, "Walk", 24, 0.3)
    with rigs.set_up(things, "cinematic", SHAPE) as made:
        film = made.plan.film()
        made.film(film)
        told = []
        for beat in film.beats:
            scene.frame_set(beat.best)
            told.append([beat.name, sum(struck(things)[0].values()), scene.camera.data.lens])
        # Another one for a place with little room, planned while this one plays.
        other = rigs.plan(things, "cinematic", SHAPE, place=dict(arc=90)).film()
        scene.frame_set(film.beats[0].best)
        return dict(told=told, seconds=film.seconds, turns=[turn.name for turn in film.turns], turned=float(np.abs(other.track.model).max()), plays=float(things[1].location.z) != 1.65)


def out_of_a_file(model):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder, "kept.npz")
        rigs.keep(model, path)
        return rigs.kept(path)


def filed():
    """What of a model comes out of a file otherwise than it went in, and what's taken of files that somebody has changed."""
    models.fresh()
    things = models.figure()
    models.nod(things[1], "Walk", 24, 0.3)
    was = rigs.read(things, "figure", films=True)
    now, other = out_of_a_file(was), []

    def compare(one, two, name):
        if isinstance(one, np.ndarray):
            same = one.dtype == two.dtype and np.array_equal(one, two)
        elif isinstance(one, (list, tuple)):
            same = type(one) is type(two) and len(one) == len(two) and all(compare(a, b, name) for a, b in zip(one, two))
        elif dataclasses.is_dataclass(one):
            same = all([compare(getattr(one, told.name), getattr(two, told.name), f"{name}.{told.name}") for told in dataclasses.fields(one) if told.name != "objects"])
        else:
            same = one == two
        if not same:
            other.append(name)
        return same

    compare(was, now, "model")
    ran, taken = [], []
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder, "kept.npz")
        rigs.keep(was, path)
        with np.load(path) as file:
            whole = {name: file[name] for name in file.files}
        told = json.loads(bytes(whole["told"]))
        words = lambda **more: dict(told=np.frombuffer(json.dumps({**told, **more}).encode(), np.uint8))

        class Runs:
            def __reduce__(self):
                return ran.append, ("it ran",)

        wrong = {
            "something to run": dict(points=np.array([Runs()], object)), "a number that's none": dict(points=np.full_like(whole["points"], np.nan)), "fewer of one": dict(area=whole["area"][1:]),
            "words for numbers": dict(area=np.array(["much"] * len(whole["area"]))), "a stuff that isn't there": dict(stuff=whole["stuff"] + 99), "a point that isn't there": dict(few=whole["few"] + len(whole["points"])),
            "a movement of other points": {"0 spots": whole["0 spots"][:, 1:]}, "a name that's none": words(name=[1]), "a place that's none": words(face=dict(name="eye", at=[0, 0], reach=1, toward=[0, 0, 1])),
        }
        for name, changed in wrong.items():
            np.savez(path, **{**whole, **changed})
            try:
                rigs.kept(path)
                taken.append(name)
            except ValueError as error:
                if "--fresh" not in str(error):
                    taken.append(f"{name}: {error}")
        path.write_bytes(pickle.dumps(Runs()))
        try:
            rigs.kept(path)
            taken.append("a pickle")
        except ValueError:
            pass
    return dict(other=other, ran=ran, taken=taken, moves=len(was.moves), tried=len(wrong))


def alike():
    """Two versions of one thing, the second darker, taller and standing elsewhere, each filmed by itself: how far apart the pictures are taken from its foot, whether light, ground and
    length are the same, and how bright each comes out."""
    scene = models.fresh()
    scene.cycles.samples = 16
    old = [models.box("Old", (1, 0.6, 1.2), material=models.paint("old", (0.5, 0.45, 0.4))), models.box("Lid", (1.1, 0.7, 0.1), (0, 0, 1.2))]
    new = [models.box("New", (1, 0.6, 1.4), (6, 2, 0), models.paint("new", (0.12, 0.11, 0.1)))]
    models.nod(old[1], "Open", 20, 0.3)
    models.nod(new[0], "Open", 26, 0.2)
    known = [out_of_a_file(rigs.read(one, name, films=True)) for one, name in ((old, "old"), (new, "new"))]
    found = {}
    for setup in ("", "inspection"):
        plans = [rigs.plan(one, setup, (160, 100), among=known) for one in (old, new)]
        one, other = (plan.film(seconds=8) for plan in plans)
        feet = np.array([0, 0, 0]), np.array([6, 2, 0])
        off = np.abs((one.track.at - feet[0]) - (other.track.at - feet[1])).max()
        found[setup or "auto"] = dict(off=float(off), same=plans[0].lights == plans[1].lights and one.beats == other.beats, frames=[one.frames, other.frames], far=float(np.abs(np.ptp(one.track.at, axis=0)).max()))
    bright = []
    for one, others in ((old, new), (new, old)):
        with rigs.set_up(one, "", (160, 100), among=known) as made:
            seen = picture()[45:60, 72:88].mean()
            bright.append([float(seen), made.gains[0], others[0].hide_render])
    return found, bright


def drawn():
    """A cartoon in its outline, as amounts of light in the middle of it and at its edge: through a set-up, on a cut-out and by ready() alone. And whether anything is left of that."""
    scene, found = models.fresh(), {}
    things = models.cartoon()
    before = models.state()
    middle = lambda: [float(picture()[70:90, 110:130].mean()), float(picture()[:, :, :3].min())]
    with rigs.set_up(things, "catalogue", (240, 160), around=0, up=0):
        found["set-up"] = middle()
        found["colours"] = scene.view_settings.view_transform
    with rigs.set_up(things, "solid", (240, 160), around=0, up=0):
        found["in clay"] = middle()
    with rigs.cut_out((-0.5, -0.5, 0), (0.5, 0.5, 1), things, shape=(240, 160)) as cut:
        cut.aim(0, 0, (-0.9, -0.1, 0.9, 1.1), 6)
        found["cut out"] = middle()
    found["left"] = [key for key, value in models.state().items() if before[key] != value and key != "scene"]  # which taking a picture changes
    counts = []
    for _ in range(2):
        rigs.ready(things)
        counts.append(len(bpy.data.materials["ink"].node_tree.nodes))
    found["twice"] = counts
    return found


def standing():
    """What stands on narrow feet, and a blade that can't: how far from upright the camera is held, whether there's a floor, and what's said about it. Then ground that's looked at."""

    def post():
        return [models.box("Post", (0.09, 0.09, 1.35)), models.box("Board", (0.55, 0.03, 0.28), (0, -0.06, 0.95))]

    def lamp():
        found = []
        for radius, depth, z in ((0.125, 0.02, 0.01), (0.012, 1.46, 0.75), (0.15, 0.24, 1.45)):
            bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=(0, 0, z))
            found.append(bpy.context.object)
        return found

    def somebody():
        return [*(models.box("Leg", (0.1, 0.24, 0.85), (x, 0, 0)) for x in (-0.07, 0.07)), models.box("Body", (0.42, 0.24, 0.62), (0, 0, 0.85)), models.box("Top", (0.17, 0.2, 0.25), (0, 0, 1.5))]

    def blade():
        return [models.sheet("Blade", [(0, 0, 0), (0.03, 0.004, 0.2), (0.02, 0, 0.9), (-0.03, 0.004, 0.2), (0, -0.004, 0.5)], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (0, 3, 1), (1, 3, 2)], models.paint("steel", (0.8, 0.8, 0.8), 1.0))]

    def land():
        x, y = np.meshgrid(np.linspace(-15, 15, 30), np.linspace(-15, 15, 30))
        return [models.sheet("Land", np.stack([x, y, 3 * np.sin(x / 4) * np.cos(y / 5) + 5], 2).reshape(-1, 3), [(30 * i + j, 30 * i + j + 1, 30 * i + 31 + j, 30 * i + 30 + j) for i in range(29) for j in range(29)])]

    found = {}
    for name, made in dict(post=post, lamp=lamp, somebody=somebody, blade=blade, land=land).items():
        models.fresh()
        things = made()
        with rigs.set_up(things, "", SHAPE, gain=1) as up:
            right = bpy.context.scene.camera.matrix_world.to_3x3().col[0]
            found[name] = [float(np.degrees(np.arcsin(right.z))), up.rig.room.floor is not None, " ".join(up.why), up.plan.up]
    models.fresh()
    with rigs.set_up(blade(), "hero", SHAPE, gain=1, place=dict(arc=100)):
        found["blade in a place"] = float(np.degrees(np.arcsin(bpy.context.scene.camera.matrix_world.to_3x3().col[0].z)))
    models.fresh()
    tower = [models.box("Low", (0.6, 0.5, 0.9)), models.box("Neck", (0.2, 0.2, 0.1), (0, 0, 0.9)), models.box("Clock", (0.5, 0.45, 0.5), (0, 0, 1.0)), models.box("Dial", (0.3, 0.02, 0.3), (0, -0.23, 1.1), models.paint("dial", (0.9, 0.9, 0.9)))]
    found["a clock's face"] = rigs.read(tower).face is not None
    return found


def grounds():
    """The colour of the lamps behind a ball on grounds that were asked for, how large a stand gets under something large and how much of that is seen on it."""
    models.fresh()
    ball = [models.box("Ball", (1, 1, 1), material=models.paint("pale", (0.8, 0.8, 0.8)))]
    warm = {name: [list(map(float, rigs.colours.tint(lamp.warm))) for lamp in rigs.plan(ball, "hero", SHAPE, ground=name).lights[0].lamps if abs(lamp.side) > 110][0] for name in ("lagoon", "wine")}
    models.fresh()
    train = [models.box("Train", (3, 40, 4))]
    with rigs.set_up(train, "museum", SHAPE, gain=1) as made:
        return warm, -float(made.plan.floor), sum(struck(train)[0].values())


def name_a_card():
    """Has Blender's preferences name a graphics card, whether there is one or not, and says which kind: the first that this Blender was built for."""
    cards = bpy.context.preferences.addons["cycles"].preferences
    for kind in "CUDA", "METAL", "HIP", "ONEAPI":
        try:
            cards.compute_device_type = kind
            return kind
        except TypeError:
            continue


def full():
    """What comes of pictures that a graphics card fails at, as Blender says it: in a line of its own, with nothing in the picture and no error, or with an error in words of its own. And what comes of
    a fault that has nothing to do with the card, which the processor finds too."""
    scene, found = models.fresh(), {}
    path = str(Path(bpy.app.tempdir, "taken.png"))
    scene.render.filepath, scene.render.image_settings.file_format, scene.render.resolution_x, scene.render.resolution_y = path, "PNG", 32, 32
    says, tries, looks, cards = "00:02.282  cycles           | ERROR System is out of GPU memory", [], [], bpy.context.preferences.addons["cycles"].preferences

    def work(line=says, always=False, shade=1.0, errors=None):
        by = "the card" if cards.compute_device_type != "NONE" else "the processor"  # which draws once no card is set up
        tries.append(by)
        looks.append(scene.cycles.samples)
        lost = by == "the card" or always
        if errors and by in errors:
            raise RuntimeError(f"Error: {errors[by]}\nError: {errors[by]}\n")  # it says each twice
        if lost and line:
            os.write(1, (line + "\n").encode())
        image = bpy.data.images.new("taken", 32, 32)
        image.pixels.foreach_set(np.tile(np.array([0.0 if lost else shade] * 3 + [1.0], np.float32), 32 * 32))
        image.filepath_raw, image.file_format = path, "PNG"
        image.save()
        bpy.data.images.remove(image)

    walk, other, unsaved = "Gone for a walk (Unknown error)", "Nobody is at home", "Render error (No space left on device) cannot save: 'taken.png'"
    for name, how in dict(fine=dict(device="CPU"), full=dict(), silent=dict(line=""), hopeless=dict(always=True), dark=dict(device="CPU", shade=0.0), unheard=dict(errors={"the card": walk}),
                          both=dict(errors={"the card": walk, "the processor": other}), processor=dict(device="CPU", errors={"the processor": other}), unsaved=dict(errors={"the card": unsaved}), nowhere=dict(errors={"the card": walk, "the processor": unsaved})).items():
        how = dict(how)
        scene.cycles.device = how.pop("device", "GPU")
        kind = name_a_card()
        scene.cycles.samples = 9
        tries.clear(), looks.clear()
        try:
            said = rigs.take(lambda: work(**how), few=3)
        except RuntimeError as error:
            said = "refused: " + str(error)
        found[name], found[name + " looks"] = [said, list(tries)], list(looks)
        found[name + " picture"] = rigs.broken(path)
        found["still named"] = found.get("still named", True) and cards.compute_device_type == kind
    Path(bpy.app.tempdir, "empty.png").write_bytes(b"")
    Path(bpy.app.tempdir, "torn.png").write_bytes(Path(path).read_bytes()[:20])
    found["others"] = [rigs.broken(Path(bpy.app.tempdir, name)) for name in ("nowhere.png", "empty.png", "torn.png")]
    models.box("Block", (1, 1, 1))
    scene.cycles.device = "GPU"
    with rigs.set_up(None, "catalogue", (64, 40), gain=1):
        scene.cycles.device = "CPU"  # as take() leaves it
        os.remove(path)
        rigs.take()
        found["real"] = Path(path).is_file()
    found["put back"] = scene.cycles.device
    return found


def kept():
    """What Cycles is told at each try where Blender keeps its data from one picture to the next, and what take() says. The card is said to be full whenever Cycles is told
    to use it. Then what it's told for the picture after that, once a script has changed how often each dot is looked at."""
    import cycles

    found, real, heard = {}, cycles.engine.render, []
    for name, line, asks in (("full", "System is out of GPU memory", lambda told: told.device == "GPU"), ("grain", "OIDN error: out of memory", lambda told: told.denoising_use_gpu)):
        scene = models.fresh()
        models.box("Block", (1, 1, 1))
        scene.render.filepath, scene.render.image_settings.file_format, scene.render.use_persistent_data = str(Path(bpy.app.tempdir, "kept.png")), "PNG", True

        def listen(engine, depsgraph):
            told = depsgraph.scene_eval
            heard.append([told.cycles.device, told.cycles.denoising_use_gpu, told.cycles.samples, told.render.use_persistent_data])
            if asks(told.cycles):
                os.write(1, f"Error: {line}\n".encode())
            return real(engine, depsgraph)

        with rigs.set_up(None, "catalogue", (32, 20), gain=1):
            heard.clear()
            cycles.engine.render = listen
            try:
                scene.cycles.denoising_use_gpu = False  # which a new scene can have on, and then the card would be full for this one as well
                rigs.take()
                scene.cycles.device, scene.cycles.denoising_use_gpu = "GPU", True
                said = rigs.take()
                scene.cycles.samples = 7
                again = rigs.take()
            finally:
                cycles.engine.render = real
        found[name] = [heard[1:], said, again, scene.render.use_persistent_data]
    return found


def lost():
    """What comes of pictures that Eevee leaves something out of without a word: nothing, one of four blocks in the first take only, and another one in every take. And where the second look at
    a whole one fails."""
    if studio.auto_engine(Path(bpy.app.tempdir)) != "eevee":
        return None  # nothing here can draw the way games do
    scene, found = models.fresh(), {}
    colours = (0.9, 0.1, 0.1), (0.1, 0.2, 0.9), (0.9, 0.7, 0.1), (0.1, 0.7, 0.3)
    things = [models.box(f"Block {i}", (0.8, 0.8, 1), (1.1 * i, 0, 0), models.paint(f"paint {i}", colour)) for i, colour in enumerate(colours)]
    studio.graphics(scene, 16)
    path, small = Path(bpy.app.tempdir, "whole.png"), taking.small

    @contextmanager
    def blind(*asked, **more):
        with small(*asked, **more) as look:
            eye, scene.camera = scene.camera, None
            try:
                yield look
            finally:
                scene.camera = eye

    with rigs.set_up(things, "catalogue", (240, 150), gain=1):
        scene.render.filepath, scene.render.image_settings.file_format = str(path), "PNG"
        for name, spoilt in dict(never=0, once=1, always=9, blind=0).items():
            tries, taking.small = [], blind if name == "blind" else small

            def work():
                gone = things[len(tries)] if len(tries) < spoilt else None
                tries.append(gone and gone.name)
                if gone:
                    gone.hide_render = True
                bpy.ops.render.render(write_still=True)
                if gone:
                    gone.hide_render = False

            try:
                said = rigs.take(work)
            except RuntimeError as error:
                said = "refused: " + str(error)
            image = bpy.data.images.load(str(path), check_existing=False)
            dots = np.array(image.pixels[:], np.float32).reshape(-1, 4)[:, :3]
            bpy.data.images.remove(image)
            shares = [float((np.abs(dots / np.maximum(dots.max(1, keepdims=True), 1e-3) - np.array(colour) ** (1 / 2.2) / max(colour) ** (1 / 2.2)).max(1) < 0.25).mean()) for colour in colours]
            found[name] = [said, len(tries), min(shares)]
        taking.small = small
        found["as before"] = [scene.render.resolution_percentage, scene.render.filepath == str(path), scene.render.image_settings.file_format]
        tries = []
        rigs.take(lambda: (tries.append(1), setattr(things[0], "hide_render", True), bpy.ops.render.render(write_still=True), setattr(things[0], "hide_render", False)), sure=False)
        found["not asked"] = len(tries)
    return found


def left():
    """What's different in the scene after set-ups were taken out again, and after some that failed."""
    scene = models.fresh()
    things = models.figure()
    for clip in (("Hop", 20, 0.2, True), ("Fall", 20, -0.2, False)):
        models.nod(things[1], *clip)
    lamp = bpy.data.objects.new("Lamp", bpy.data.lights.new("Lamp", "POINT"))
    scene.collection.objects.link(lamp)
    things[0].material_slots[0].link = "OBJECT"
    things[0].material_slots[0].material = models.paint("worn over it")
    models.paint("rig metal"), bpy.data.collections.new("rig controls"), bpy.data.images.new("rig decals", 8, 8), bpy.data.meshes.new("rig floor")  # as people call things
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = "VIDEO"  # and the scene is ready to write a film
    scene.render.image_settings.file_format = "FFMPEG"
    scene.frame_set(7)
    before, found = models.state(), {}

    def differs(name):
        now = models.state()
        found[name] = [key for key in {*before, *now} if before.get(key) != now.get(key)]

    for name in rigs.SETUPS:
        with rigs.set_up(things, name, (96, 60)) as made:
            made.look(made.views[-1])
            made.film(seconds=1)
        differs(name)
    for name, wrong in (("no such light", dict(light="lava")), ("no such movement", dict(move="moonwalk")), ("no such change", dict(arround=30)), ("no such number", dict(around="left"))):
        try:
            rigs.set_up(things, "hero", (96, 60), **wrong)
            found[name] = ["nothing went wrong"]
        except (ValueError, TypeError) as error:
            differs(name)
            found[name + " says"] = str(error)
    try:
        with rigs.set_up(things, "hero", (96, 60), gain=1) as made:
            made.film(clip="Moonwalk")
            found["no such clip"] = ["nothing went wrong"]
    except ValueError as error:
        differs("no such clip")
        found["no such clip says"] = str(error)
    return found


def painted_sides():
    """Opposite faces share a material, with an unused slot before the three colours."""
    models.fresh()
    block = models.box("Die", (1, 1, 1))
    for name, colour in zip("RGB", np.eye(3)):
        block.data.materials.append(models.paint(name, colour))
    for face in block.data.polygons:
        face.material_index = 1 + int(np.argmax(np.abs(face.normal)))
    bpy.context.view_layer.update()
    model = rigs.read([block])
    return float(np.abs(model.colours - np.abs(model.normals)).max())


def outermost():
    """Whether the points that stick out farthest are found in strips of any size as they are among all of them at once, also where several lie at the same place."""
    from rigs import reading

    dice = np.random.default_rng(5)
    points = np.round(dice.normal(size=(20000, 3)) * (1, 0.6, 2), 3)
    points = np.concatenate([points, points[dice.integers(0, len(points), 9000)]])
    plain = (points @ reading.around(260).T).argmax(0)
    found = [reading.farthest(points, 260), *(reading.farthest(points, 260, strip) for strip in (8192, 1000, 10**6))]
    return [bool(np.array_equal(plain, one)) for one in found]


def outlined():
    """How much of a picture is black in the outline set-up, how much is white, and how much of it a ball should fill, by where the camera stands."""
    scene = models.fresh()
    scene.cycles.samples = 16
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=64, ring_count=32, location=(0, 0, 1))
    with rigs.set_up([bpy.context.object], "outline", (300, 300)):
        seen = picture().mean(2)
        eye = scene.camera
        far = (eye.matrix_world.translation - Vector((0, 0, 1))).length
        across = np.tan(np.arcsin(1 / far)) / np.tan(eye.data.angle / 2)
        return float((seen < 0.05).mean()), float((seen > 0.8).mean()), float(np.pi / 4 * across**2)


for check in sys.argv[sys.argv.index("--") + 1 :]:
    print("CHECK", check, json.dumps(globals()[check]()), flush=True)
