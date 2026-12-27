"""How a skeleton with a number on it, and every face that follows it, stand in a .blend."""

import json
import sys

import bpy

bpy.ops.wm.open_mainfile(filepath=sys.argv[-1])
rig = bpy.data.objects["Rig"]
smiles = {round(keys.key_blocks["Smile"].value, 3) for keys in bpy.data.shape_keys}
print("FOUND", json.dumps({"glad": round(rig["glad"], 3), "Neck": round(rig.pose.bones["Neck"].rotation_euler.z, 3), "Smile": sorted(smiles)}))
