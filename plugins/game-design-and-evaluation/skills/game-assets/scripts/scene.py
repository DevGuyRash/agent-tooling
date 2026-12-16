"""Blender worker for look.py. Open a private request and publish observations after completion."""

from functools import cached_property
import json
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure
from measure import Problem


def auto_engine(work):
    """Don't even start a graphics context on Linux hosts without device access."""
    if sys.platform.startswith("linux") and not any(
        os.access(node, os.R_OK | os.W_OK)
        for pattern in ("dri/renderD*", "nvidia[0-9]*")
        for node in Path("/dev").glob(pattern)
    ):
        return "cpu"
    # EEVEE needs this context anyway. A device node alone can still give software graphics.
    marker = work / "gpu"
    marker.touch()
    try:
        import gpu

        gpu.init()
        if gpu.platform.device_type_get() in {"NVIDIA", "AMD", "INTEL", "APPLE", "QUALCOMM"}:
            return "eevee"
    except (ImportError, AttributeError, RuntimeError):
        pass
    marker.unlink()
    return "cpu"


def render_visibility():
    """Match the active view layer to render switches on this temporary scene."""

    def unhide(layer):
        if layer.hide_viewport:
            layer.hide_viewport = False
        for child in layer.children:
            unhide(child)

    unhide(bpy.context.view_layer.layer_collection)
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
            if mod.type in ("SUBSURF", "MULTIRES") and mod.levels != mod.render_levels:
                mod.levels = mod.render_levels
    bpy.context.view_layer.update()


class Keep:
    """What Blender's importer leaves out: how far a lamp reaches, and the shape of a camera's picture."""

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


def load(path):
    extension = path.suffix.lower()
    name = str(path)
    try:
        if extension == ".blend":
            result = bpy.ops.wm.open_mainfile(filepath=name, load_ui=False, use_scripts=False)
        else:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            if extension in (".gltf", ".glb"):
                # Ask the importer to retain default transforms and morph weights. Otherwise
                # unkeyed channels inherit poses from the first clip that happens to play.
                addon = bpy.context.preferences.addons.get("io_scene_gltf2")
                if addon and hasattr(addon.preferences, "animation_ui") and not addon.preferences.animation_ui:
                    addon.preferences.animation_ui = True
                # The importer looks for hooks in the modules of active add-ons, and its own is always one.
                sys.modules["io_scene_gltf2"].glTF2ImportUserExtension = Keep
                # COMPAT reads lamp strengths as engines do. The default undoes the exporter's 683 times.
                result = bpy.ops.import_scene.gltf(
                    filepath=name, disable_bone_shape=True, export_import_convert_lighting_mode="COMPAT"
                )
            elif extension.startswith(".usd"):
                result = bpy.ops.wm.usd_import(filepath=name, import_textures_mode="IMPORT_PACK")
            elif extension == ".fbx" and "fbx_import" not in dir(bpy.ops.wm):
                result = bpy.ops.import_scene.fbx(filepath=name)
            else:
                result = getattr(bpy.ops.wm, extension[1:] + "_import")(filepath=name)
    except (RuntimeError, TypeError, AttributeError) as exc:
        raise Problem(f"Blender can't open {path.name}: {str(exc).strip()[:350]}") from exc
    if "FINISHED" not in result:
        raise Problem(f"Blender cancelled import of {path.name}. Check file and format support")


def at_own_pace(owners):
    """A strip can play its action slower or faster. Give it one that runs at that pace by itself, under the same name, so that the pace isn't lost where only the action goes."""
    made = {}
    for owner in owners:
        for strip in [s for t in owner.animation_data.nla_tracks for s in t.strips if s.action and abs(s.scale - 1) > 1e-6]:
            was, slot, pace = strip.action, strip.action_slot, strip.scale
            if (was, pace) not in made:
                now = made[was, pace] = was.copy()
                name, was.name = was.name, was.name + " as keyed"
                now.name = name
                for curve in [c for layer in now.layers for part in layer.strips for bag in part.channelbags for c in bag.fcurves]:
                    for key in curve.keyframe_points:
                        for point in (key.co, key.handle_left, key.handle_right):
                            point.x *= pace
            now = made[was, pace]
            first = strip.frame_start
            strip.action, strip.scale = now, 1
            strip.action_slot = next((s for s in now.slots if slot and s.identifier == slot.identifier), strip.action_slot)
            strip.action_frame_start, strip.action_frame_end = now.frame_range
            strip.frame_start_ui = first
    for was in {was for was, _ in made}:
        if was.users == was.use_fake_user:      # or it goes out as one more movement
            bpy.data.actions.remove(was)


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
        at_own_pace(owners)
        # A character or a lid with separate, stashed actions has real named clips before export, at most one of them playing.
        # Preserve authored NLA compositions as one timeline.
        moves = [obj.animation_data for obj in owners]
        tracks = [t for m in moves for t in m.nla_tracks]
        stashed = all(len(t.strips) == 1 and t.strips[0].repeat == 1 and not t.strips[0].use_reverse for t in tracks) and any(t.mute for t in tracks) and len({t.name for t in tracks if not t.mute}) < 2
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
                    if strip.action:
                        self.entries.setdefault(track.name, []).append((obj, strip.action, strip.action_slot))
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
        ranges = [a.frame_range for _, a, _ in self.entries[name]]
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
            for owner, action, slot in self.entries[name]:
                owner.animation_data.action = action
                if slot is not None:
                    owner.animation_data.action_slot = slot

    def seek(self, frame):
        self.scene.frame_set(math.floor(frame), subframe=float(frame % 1))


class Subject:
    def __init__(self, path, rest=False, timeline=False):
        self.path = path
        load(path)
        if path.suffix.lower() == ".blend":
            render_visibility()
        self.clips = Clips(path.suffix.lower() in (".glb", ".gltf"), timeline)
        self.clips.reset()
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


def run(args, work):
    paths = [Path(p) for p in args.files]
    rows, lines = [], []
    if not args.facts:
        import studio

        if len(paths) > 1:
            radius = max(studio.frame(Subject(path), args.near)[1] for path in paths)
    for i, path in enumerate(paths, 1):
        subject = Subject(path, args.to_paint, (args.clip or "").lower() == "timeline")
        report, motions = subject.inspect(args)
        lines.extend(report)
        if not args.facts:
            if args.engine == "auto":
                args.engine = auto_engine(work)
            view = studio.Studio(work, subject.size, args)
            if args.view:
                tile, notes = studio.single_view(view, subject, args)
                rows.append([tile])
                lines.extend(notes)
            elif len(paths) > 1:
                rows.append(studio.compare(view, subject, args.near, radius, f"{i}. {path.name}"))
            else:
                rows, notes = studio.draw(view, subject, motions, args)
                lines.extend(notes)
    if rows:
        width = rows[0][0].shape[1] if args.view else args.width
        studio.sheet(rows, work / "sheet.png", width, borders=not args.view)
        label = "to paint over" if args.to_paint else "locked camera" if args.camera else "fitted view" if args.view else "sheet"
        if args.view in ("camera", "there") and not args.to_paint:
            label = "the file's own camera" if args.view == "camera" else "from where you stand"
            label += " in its own light, as strong as a game shows it" if view.lit else ""
        lines.append(f"view: {args.style}, {view.scene.render.engine}, {label}, {width} px wide")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    scratch = Path(sys.argv[-1])
    request = SimpleNamespace(**json.loads((scratch / "request.json").read_text(encoding="utf-8")))
    try:
        text = run(request, scratch)
    except Problem as problem:
        text = f"error: {problem}\n"
    (scratch / "report.txt").write_text(text, encoding="utf-8")
