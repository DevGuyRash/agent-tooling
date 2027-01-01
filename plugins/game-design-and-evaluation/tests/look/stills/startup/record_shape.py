"""Record what the public command actually handed to Blender, including its small checks."""
import os

import bpy


@bpy.app.handlers.persistent
def picture(scene, *_):
    ob = scene.objects.get("Rounded")
    if ob:
        with open(os.environ["GDE_RENDERS"], "a", encoding="utf-8") as out:
            print(scene.render.engine, len(ob.data.vertices), *(mod.type for mod in ob.modifiers if mod.show_render), file=out)


def register():
    bpy.app.handlers.render_pre.append(picture)
