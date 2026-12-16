"""One continuous surface without existing groups, bones or animation."""

import math

import bpy

SEG = 16
rings = [(0.12, 0.01), (0.16, 0.07)] + [(0.16 - 0.003 * i, 0.12 + 0.04 * i) for i in range(20)] + [(0.08, 0.99)]
points = [(0, 0, 0), (0, 0, 1)] + [(r * math.cos(2 * math.pi * k / SEG), r * math.sin(2 * math.pi * k / SEG), z) for r, z in rings for k in range(SEG)]
faces = []
for k in range(SEG):
    here, beside = 2 + k, 2 + (k + 1) % SEG
    last = SEG * (len(rings) - 1)
    faces += [(0, beside, here), (1, last + here, last + beside)]
    faces += [(SEG * i + here, SEG * i + beside, SEG * (i + 1) + beside, SEG * (i + 1) + here) for i in range(len(rings) - 1)]
mesh = bpy.data.meshes.new("Fin")
mesh.from_pydata(points, [], faces)
bpy.context.scene.collection.objects.link(bpy.data.objects.new("Fin", mesh))
