"""Independent playback of delivered data. With this fixture each selected cube is rigid."""

from pathlib import Path
import json
import sys

import bpy
from mathutils import Vector

source, name, output = sys.argv[-3:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=source, disable_bone_shape=True)
scene = bpy.context.scene
arm = next(o for o in scene.objects if o.type == "ARMATURE")
ad = arm.animation_data
ad.use_nla = False
ad.action = bpy.data.actions[name]
groups = {}
for o in scene.objects:
    if o.type != "MESH":
        continue
    for v in o.data.vertices:
        group = o.vertex_groups[max(v.groups, key=lambda g: g.weight).group].name
        groups.setdefault((o, group), []).append(v.index)
result = []
for frame in range(25):
    scene.frame_set(frame)
    coords = {}
    for (o, group), ids in groups.items():
        mesh = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
        points = [mesh.matrix_world @ mesh.data.vertices[i].co for i in ids]
        coords.setdefault(group, []).extend(points)
    result.append({k: list(sum(v, Vector()) / len(v)) for k, v in coords.items()})
Path(output).write_text(json.dumps(result))
