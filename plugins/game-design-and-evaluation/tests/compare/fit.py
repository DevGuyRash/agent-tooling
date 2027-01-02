"""A ball through a plate's top and a sheet resting on the rim of a square recess."""
import bpy

bpy.ops.mesh.primitive_uv_sphere_add(radius=.01, location=(0, 0, .008))
bpy.context.object.name = "Ball"
bpy.ops.mesh.primitive_cube_add(size=.01, location=(0, 0, -.005))
plate = bpy.context.object
plate.name = "Plate"
plate.scale = (4, 4, 1)

bpy.ops.mesh.primitive_plane_add(size=.04, location=(.1, 0, 0))
bpy.context.object.name = "Sheet"
rings = [(20, 0), (10, 0), (10, -4), (20, -10)]
points = [(.1 + r*x/1000, r*y/1000, z/1000) for r, z in rings for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
faces = [(8, 9, 10, 11), (15, 14, 13, 12)]
for a, b in ((0, 4), (4, 8), (12, 0)):
    for i in range(4):
        j = (i + 1) % 4
        faces.append((a+i, a+j, b+j, b+i))
mesh = bpy.data.meshes.new("Tray")
mesh.from_pydata(points, [], faces)
bpy.context.collection.objects.link(bpy.data.objects.new("Tray", mesh))
