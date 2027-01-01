"""Count Blender render jobs and the pictures each writes, including the small checks."""
import os

import bpy


@bpy.app.handlers.persistent
def begin(scene, *_):
    with open(os.environ["GDE_RENDERS"], "a", encoding="utf-8") as out:
        print(scene.render.engine, file=out)


@bpy.app.handlers.persistent
def picture(scene, *_):
    with open(os.environ["GDE_RENDERS"], "a", encoding="utf-8") as out:
        print("picture", file=out)


def register():
    bpy.app.handlers.render_init.append(begin)
    bpy.app.handlers.render_write.append(picture)
