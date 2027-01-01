"""Blender worker for look.py. Open a private request and publish observations after completion."""

from functools import cached_property
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace

import bpy
from mathutils import Matrix, Quaternion, Vector
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from asking import listed
import belongings
import measure
import revisions
import wants
from measure import Problem
from photo import stills


def plainly(error):
    """What went wrong in a call to Blender, in its own words. Where its importers fail it prints the whole way there, of which the last line says what it was."""
    said = str(error).strip()
    if "Traceback (most recent call last)" in said:
        said = [line for line in said.splitlines() if line.strip() and not line[0].isspace() and not line.startswith("Location:")][-1]
    return said[:350]


def render_visibility():
    """Match the active view layer to render switches on this temporary scene."""
    from gde import door  # which opens files with this one

    def unhide(layer):
        if layer.hide_viewport:
            layer.hide_viewport = False
        for child in layer.children:
            unhide(child)

    unhide(bpy.context.view_layer.layer_collection)
    for obj in bpy.data.objects:
        if obj.get("stage") is True and not door.KEEPS:  # the studio it was photographed in, which game.py and the backgrounds leave in the scenes that they save. A plant can be at its second stage
            obj.hide_render = True
    for block in (*bpy.data.collections, *bpy.data.objects):
        if block.hide_viewport != block.hide_render:
            block.hide_viewport = block.hide_render
    bpy.context.view_layer.update()
    for obj in bpy.context.view_layer.objects:
        if obj.hide_get():
            obj.hide_set(False)
    for obj in bpy.data.objects:
        for mod in obj.modifiers:
            if mod.show_viewport != mod.show_render:
                mod.show_viewport = mod.show_render
            stills.render_level(mod)
    bpy.context.view_layer.update()


class Keep:
    """What Blender's importer leaves out: what the file itself calls its parts and materials, how far a lamp reaches, the shape of a camera's picture, and to ask whether a file that the model names is
    its own."""

    def gather_import_gltf_before_hook(self, gltf):
        belongings.ask(gltf)

    def gather_import_node_after_hook(self, node, _, made, gltf):
        # What a skin moves becomes a part of its own, beside an empty one that has its name already.
        measure.keep_name(made, node.name if node.mesh_node_idx is None else gltf.data.nodes[node.mesh_node_idx].name or node.name)
        if node.mesh_node_idx is not None:
            made[measure.NODE] = node.mesh_node_idx

    def gather_import_material_after_hook(self, material, _, made, gltf):
        measure.keep_name(made, material.name, gltf.data.materials.index(material))  # one that's worn with painted corners and without them becomes two

    def gather_import_light_before_hook(self, node, light, gltf):
        # KHR_lights_punctual defaults to 1. Otherwise Blender keeps its new lamp's wattage.
        light.setdefault("intensity", 1.0)

    def gather_import_light_after_hook(self, node, _, lamp, gltf):
        index = gltf.data.nodes[node.light_node_idx].extensions["KHR_lights_punctual"]["light"]
        reach = gltf.data.extensions["KHR_lights_punctual"]["lights"][index].get("range")
        if reach:
            lamp.use_custom_distance, lamp.cutoff_distance = True, reach

    def gather_import_camera_after_hook(self, node, _, camera, gltf):
        saved = gltf.data.cameras[gltf.data.nodes[node.camera_node_idx].camera]
        ratio = saved.perspective.aspect_ratio if saved.perspective else saved.orthographic.xmag / saved.orthographic.ymag
        if ratio:
            camera["look shape"] = (1000.0 * ratio, 1000.0)


# Use the same light units in the viewer, the game export and its reimport.
GLTF_LIGHTING = "COMPAT"


def import_gltf(path, **options):
    # The importer looks for hooks in the modules of active add-ons, including its own.
    sys.modules["io_scene_gltf2"].glTF2ImportUserExtension = Keep
    before = {*bpy.data.objects, *bpy.data.materials}
    result = bpy.ops.import_scene.gltf(filepath=path, export_import_convert_lighting_mode=GLTF_LIGHTING, **options)
    measure.tell_apart([ob for ob in bpy.data.objects if ob not in before and ob.type in measure.SOLID])
    measure.tell_apart([material for material in bpy.data.materials if material not in before])
    return result


BUILDS = None  # private scratch shared by the workers of one command, when a model can be opened more than once
TURNED = {}  # files that are opened with another side on top than they come with, as {the file: (the line they're turned round, by how many degrees)}


def load(path, empty=True, *, reopen=False):
    """Build a trusted script or open a model with its own files. empty: without what was open before."""
    if path.suffix.lower() == ".py":
        from gde import door

        door.built(path, BUILDS, reopen)
    else:
        _import(path, empty)
    name = str(path)
    if name in TURNED:
        around, angle = TURNED[name]
        whole = bpy.data.objects.new("turned", None)
        bpy.context.scene.collection.objects.link(whole)
        for obj in bpy.context.scene.objects:
            if obj.parent is None and obj is not whole:
                obj.parent = whole
        whole.rotation_mode, whole.rotation_quaternion = "QUATERNION", Quaternion(around, math.radians(angle))
        bpy.context.view_layer.update()


def _import(path, empty):
    extension, name = path.suffix.lower(), str(path)
    try:
        if extension != ".blend" and empty:
            bpy.ops.wm.read_factory_settings(use_empty=True)
        with belongings.only_its_own(name):
            if extension == ".blend":
                result = bpy.ops.wm.open_mainfile(filepath=name, load_ui=False, use_scripts=False)
            elif extension in (".gltf", ".glb"):
                # Ask the importer to retain default transforms and morph weights. Otherwise
                # unkeyed channels inherit poses from the first clip that happens to play.
                addon = bpy.context.preferences.addons.get("io_scene_gltf2")
                if addon and hasattr(addon.preferences, "animation_ui") and not addon.preferences.animation_ui:
                    addon.preferences.animation_ui = True
                # A character stands as its file has it, which can be another pose than the one its skin was bound in.
                result = import_gltf(name, disable_bone_shape=True, guess_original_bind_pose=False)
            elif extension.startswith(".usd"):
                result = bpy.ops.wm.usd_import(filepath=name, import_textures_mode="IMPORT_PACK")
            elif extension == ".fbx" and "fbx_import" not in dir(bpy.ops.wm):
                result = bpy.ops.import_scene.fbx(filepath=name)
            else:
                result = getattr(bpy.ops.wm, extension[1:] + "_import")(filepath=name)
    except belongings.Stranger as exc:
        raise Problem(str(exc)) from exc
    except (RuntimeError, TypeError, AttributeError) as exc:
        raise Problem(f"Blender can't open {path.name}: {plainly(exc)}") from exc
    if "FINISHED" not in result:
        raise Problem(f"Blender cancelled import of {path.name}. Check file and format support")


def beside(path):
    """Another game file beside what's open, for whoever does something with it: its surfaces as plain meshes, as they stand in it by themselves and as a game shows them, that hang on one empty at the middle of
    their floor. Nothing of it is seen. Gives back that empty and the two corners of it all, in metres."""
    from rigs.coats import as_in_a_game

    scene = bpy.context.scene
    kinds = "objects", "armatures", "actions", "cameras", "lights", "collections", "shape_keys"
    before, held = {kind: set(getattr(bpy.data, kind)) for kind in kinds}, {name: getattr(scene, name) for name in ("camera", "world", "frame_start", "frame_end", "frame_current")}
    rate = scene.render.fps, scene.render.fps_base
    load(Path(path), empty=False)
    graph, plain = bpy.context.evaluated_depsgraph_get(), []
    for ob in [ob for ob in scene.objects if ob not in before["objects"] and ob.type in measure.SOLID and not ob.hide_render]:
        mesh = bpy.data.meshes.new_from_object(ob.evaluated_get(graph), preserve_all_data_layers=True, depsgraph=graph)
        plain.append((bpy.data.objects.new(ob.name, mesh), ob.matrix_world.copy()))
    corners = np.array([place @ Vector(corner) for ob, place in plain for corner in ob.bound_box]) if plain else np.zeros((1, 3))
    low, high = corners.min(0), corners.max(0)
    foot, whole = Vector(((low[0] + high[0]) / 2, (low[1] + high[1]) / 2, low[2])), bpy.data.objects.new(Path(path).stem, None)
    made = {whole, *(ob for ob, _ in plain)}
    bpy.data.batch_remove([block for kind in kinds for block in getattr(bpy.data, kind) if block not in before[kind] and block not in made and kind != "shape_keys"])
    for name, value in held.items():
        setattr(scene, name, value) if name != "frame_current" else scene.frame_set(value)
    scene.render.fps, scene.render.fps_base = rate
    scene.collection.objects.link(whole)
    for ob, place in plain:
        scene.collection.objects.link(ob)
        ob.parent, ob.matrix_world = whole, Matrix.Translation(-foot) @ place
    bpy.context.view_layer.update()
    as_in_a_game([ob for ob, _ in plain])
    for ob in made:
        ob.hide_render = ob.hide_viewport = True
    bpy.context.view_layer.update()
    return whole, low - np.array(foot), high - np.array(foot)


class Clips:
    """Play imported glTF tracks in isolation. Preserve an authored Blender timeline as a whole."""

    def __init__(self, gltf, timeline=False):
        self.scene = scene = bpy.context.scene
        self.frame = scene.frame_current + scene.frame_subframe
        self.rigs = [obj for obj in scene.objects if obj.type == "ARMATURE"]
        self.gltf = gltf
        self.entries = {}
        self.defaults = []
        owners = [obj for obj in (*scene.objects, *bpy.data.shape_keys) if obj.animation_data]
        # A character or a lid with separate, stashed actions has real named clips before export, at most one of them playing.
        # Preserve authored NLA compositions as one timeline.
        moves = [obj.animation_data for obj in owners]
        tracks = [t for m in moves for t in m.nla_tracks]
        stashed = all(len(t.strips) == 1 for t in tracks) and any(t.mute for t in tracks) and len({t.name for t in tracks if not t.mute}) < 2
        self.named = gltf or (not timeline and bool(moves)
                              and (len(owners) == 1 and owners[0] in self.rigs and bool(moves[0].action) and not tracks
                                   or stashed and (len(owners) == 1 and owners[0] in self.rigs or all(m.nla_tracks and not m.action for m in moves))))
        if not self.named:
            if any(o.animation_data.action or o.animation_data.nla_tracks for o in owners):
                self.entries["Timeline"] = []
                self.frame = scene.frame_start
            return
        self.owners = owners
        for obj in owners:
            moves = obj.animation_data
            for track in moves.nla_tracks:
                for strip in track.strips:
                    if strip.action:  # an authored strip may play its action slower, later, backwards or only in part, which Blender does by itself
                        self.entries.setdefault(track.name, []).append((obj, strip.action, strip.action_slot) if gltf else (obj, track, None))
            if moves.action and (not moves.nla_tracks or not gltf):
                self.entries.setdefault(moves.action.name, []).append((obj, moves.action, moves.action_slot))
        for obj in scene.objects:
            if obj.animation_data:
                matrix = getattr(obj, "gltf2_animation_rest", None)
                if matrix is None or matrix[3][3] == 0:
                    matrix = obj.matrix_basis
                self.defaults.append((obj, "matrix_basis", matrix.copy()))
            keys = getattr(obj.data, "shape_keys", None)
            if keys and keys.animation_data:
                weights = list(getattr(obj, "gltf2_animation_weight_rest", []))
                for i, key in enumerate(list(keys.key_blocks)[1:]):
                    self.defaults.append((key, "value", weights[i].val if i < len(weights) else 0))

    def span(self, name):
        if not self.named:
            return self.scene.frame_start, self.scene.frame_end
        ranges = [(x.strips[0].frame_start, x.strips[-1].frame_end) if isinstance(x, bpy.types.NlaTrack) else x.frame_range for _, x, _ in self.entries[name]]
        return min(t[0] for t in ranges), max(t[1] for t in ranges)

    def reset(self):
        if not self.named:
            self.seek(self.frame)
            return
        for owner in self.owners:
            owner.animation_data.use_nla = False
            owner.animation_data.action = None
        for rig in self.rigs:
            rig.data.pose_position = "REST"
            for bone in rig.pose.bones:
                bone.matrix_basis.identity()
        for obj, prop, value in self.defaults:
            setattr(obj, prop, value)
        bpy.context.view_layer.update()

    def play(self, name):
        if self.named:
            self.reset()
            for rig in self.rigs:
                rig.data.pose_position = "POSE"
            for owner, source, slot in self.entries[name]:
                if isinstance(source, bpy.types.NlaTrack):
                    owner.animation_data.use_nla = source.is_solo = True
                    owner.animation_data.action = None  # has Blender look again at what moves, for it had left out an owner whose tracks were all muted
                    continue
                owner.animation_data.action = source
                if slot is not None:
                    owner.animation_data.action_slot = slot

    def seek(self, frame):
        self.scene.frame_set(math.floor(frame), subframe=float(frame % 1))


class Subject:
    def __init__(self, path, rest=False, timeline=False, part_view=False, reopen=False, guess=True):
        """guess: whether what it was photographed on is looked for and left out, where the file doesn't say so itself."""
        from gde import door  # which opens files with this one

        self.path = path
        load(path, reopen=reopen)
        if path.suffix.lower() in belongings.SCENES:
            render_visibility()
        self.clips = Clips(path.suffix.lower() in (".glb", ".gltf"), timeline)
        self.clips.reset()
        self.aside = door.set_aside(path, guess)  # the objects that were left out as what it was photographed on
        if part_view:
            from photo.parts import strands

            self.strands, self.notes = strands()
        if rest:  # Paint goes on before the bones move anything.
            for rig in self.clips.rigs:
                rig.data.pose_position = "REST"
            bpy.context.view_layer.update()
        self.read()

    @cached_property
    def surface(self):
        return measure.Surface(self.parts, self.size)

    def read(self):
        self.parts = measure.collect()
        self.low, self.high = measure.bounds(self.parts)
        self.size = float(np.linalg.norm(self.high - self.low))
        if not self.size or not np.isfinite(self.size):
            raise Problem("the selected surface has no finite extent")

    def inspect(self, args):
        clips = self.clips
        names = list(clips.entries)
        if args.clip is not None:
            name = measure.match(args.clip, names, "clip")
            names = [name]
            if args.time is not None:
                start, end = clips.span(name)
                duration = (end - start) / measure.fps()
                if args.time > duration + 1e-5:
                    raise Problem(f"{name} has no moment at {args.time:g} s. Use 0 to {duration:.6g} s")
                clips.play(name)
                clips.seek(min(end, start + args.time * measure.fps()))
                self.read()
                names = []
        if args.view:
            # A paint guide is one frame. The normal sheet owns the full motion and mesh checks.
            if args.clip:
                args.clip = name
                return [f"pose: {name} at {args.time:g} s"], []
            return [], []
        motions = [measure.Motion(self, name) for name in names]
        if motions:
            clips.reset()
        lines = measure.describe(self, motions, args)
        if args.foot:
            name = None if args.foot is True else args.foot
            lines.extend(measure.footwork(self, motions[0], name, args.travel))
            clips.reset()
        return lines, motions


def shot(model):
    """Which side its design shows: the direction the camera in the model's .blend looks from, in degrees around and up, and what to call that. A little to one side if there's none."""
    blend = model if model.suffix.lower() in belongings.SCENES else model.with_suffix(".blend")
    if blend.is_file():
        load(blend)
        if eye := bpy.context.scene.camera:
            x, y, z = eye.matrix_world.to_3x3().normalized().col[2]
            return [math.degrees(math.atan2(x, -y)), math.degrees(math.atan2(z, math.hypot(x, y)))], f"as the camera in {blend.name} sees it"
    return [-25, 10], "a little from one side"


def run(args, work):
    from gde import door

    paths = [Path(p) for p in args.files]
    lines = []
    seams = getattr(args, "seams", False)
    part_view = seams or bool(getattr(args, "part", None))
    door.KEEPS = args.ground
    guess = not part_view and args.view not in ("camera", "there")  # whoever names a part may mean any, and those two show what's there
    if not args.facts:
        from looks.survey import plates
        import picture
        import studio

        if args.unpainted:
            import bare

            drawn = bare.Drawn(args.drawn, bool(args.sides))
        if args.found:
            try:
                picture.artwork(args.found)
            except Problem:  # it only lies here, nobody named it
                args.beside = args.found = None
        if args.beside and not args.view:
            args.around, args.seen = (args.around, "as you turned it") if args.around else shot(paths[0])
        fitted = args.view not in (None, "camera", "there") and not (args.camera or args.beside or args.to_paint) and args.style != "night"
        args.behind = None  # chosen once something has been seen of the model
        args.clear = not args.view or part_view or fitted or bool(args.camera and args.camera["ground"])
        if not args.view and not part_view and len(paths) > 1:
            album = plates.Album(args.width, listed([revisions.name(path) for path in paths]), bare=args.bare)
            compared = studio.Compared(album, (Subject(path, guess=guess) for path in paths), args.near)
    for i, path in enumerate(paths, 1):
        subject = Subject(path, args.to_paint, (args.clip or "").lower() == "timeline", part_view=part_view, guess=guess)
        report, motions = subject.inspect(args)
        lines.extend(report)
        if subject.aside:
            lines.append(belongings.left_out(revisions.name(path), sorted(ob.name for ob in subject.aside)))
        rounded = np.spacing(np.float32(max(abs(subject.low).max(), abs(subject.high).max()) / measure.unit())) * measure.unit()
        if rounded > subject.size / 300:
            lines.append(f"{revisions.name(path)} lies so far from the middle of the world that Blender rounds its places to {measure.length(rounded)}. That makes it ragged and a little off in a picture. Build it near the middle")
        if not args.facts:
            if not seams and args.engine == "auto":
                args.engine = "eevee" if studio.auto_engine(work) == "eevee" else "cycles"
            if not seams and args.engine == "cycles":
                from gde import look

                # Each model load can reset both the scene and Cycles preferences.
                marker = work / "gpu"
                marker.write_bytes(b"cycles")  # even asking a driver for its devices can end Blender
                if look.device() == "CPU":
                    marker.unlink()
            if part_view:
                import closeup

                return closeup.study(subject, args, work, lines)
            # An outline report counts rendered pixels. Even a subpixel shift can change the numbers.
            if (not args.view and not (args.unpainted and drawn.sides)) or (args.to_paint and args.view != "camera"):
                stills.prepare()
            view = studio.Studio(work, subject.size, args, lines)
            if args.view:
                tile, notes = studio.single_view(view, subject, args)
                studio.save(tile, work / "sheet.png")
                lines.extend(notes)
                continue
            size = f"{', '.join(measure.length(one) + what for one, what in zip(subject.high - subject.low, (' wide', ' deep', ' tall')))}, {sum(len(part.corners) for part in subject.parts):,} triangles"
            if args.time is not None:
                size += f", {args.clip} at {args.time:g} s"
            if len(paths) > 1:
                compared.take(view, subject, i - 1, f"{i}. {revisions.name(path)}", size)
                if i == len(paths):
                    compared.put(studio.NIGHT_SKY if view.night else None)
                continue
            if not view.night:
                args.behind = studio.stands_out(view, subject, args.near)
                view.stand_before(args.behind)
            album = plates.Album(args.width, revisions.name(path), size, args.behind or studio.NIGHT_SKY, args.bare)
            if args.beside and not args.unpainted:
                album.row(studio.study(view, subject, args, album.side(4)))
                lines.append(wants.BESIDE.format(art=Path(args.beside).name, seen=args.seen))
            bands, notes, line = studio.draw(view, album, subject, motions, args)
            if args.unpainted:  # paint comes off last, and is looked under first
                subject.clips.reset()
                pairs, told, plain = bare.look(view, album, subject, args, drawn)
                if line and plain:
                    sides = line.take(plain)
                    bands.insert(1, lambda: line.put(sides, "without its paint"))
                bands[:0] = pairs
                notes = told + notes
            for put in bands:
                put()
            lines.extend(notes)
    if not args.facts:
        if not args.view:
            album.save(work / "sheet.png")
        label = "to paint over" if args.to_paint else "locked camera" if args.camera else "fitted view" if args.view else "sheet"
        if args.view in ("camera", "there") and not args.to_paint:
            label = "the file's own camera" if args.view == "camera" else "from where you stand"
            label += " in its own light, as strong as a game shows it" if view.lit else ""
        lines.append(f"view: {args.style}, {view.scene.render.engine}, {label}, {tile.shape[1] if args.view else args.width} px wide")
        if args.unpainted:  # right above the picture's name, where everybody reads
            lines.append(wants.EYES)
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    scratch = BUILDS = Path(sys.argv[-1])
    request = SimpleNamespace(**json.loads((scratch / "request.json").read_text(encoding="utf-8")))
    try:
        text = run(request, scratch)
    except Problem as problem:
        text = f"error: {problem}\n"
    (scratch / "report.txt").write_text(text, encoding="utf-8")
