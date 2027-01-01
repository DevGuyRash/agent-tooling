"""Which line of a program made what, through the command that somebody types."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
KIT = HERE.parent / "skills" / "game-assets" / "scripts"
TOO_OLD = "can only be told in a Blender whose Python is 3.12 or newer"
CART = """import bpy, bmesh
import wheels

def box(name, wide, at):
    bpy.ops.mesh.primitive_cube_add(size=wide, location=at)
    bpy.context.object.name = name
    return bpy.context.object

def plank(shape, z):
    corners = [shape.verts.new((x, y, z)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    shape.faces.new(corners)

body = box("Body", 2, (-4, 0, 1))
seat = box("Seat", 1, (4, 0, 1))
soft = seat.modifiers.new("Mirror", "MIRROR")
soft.use_axis = False, False, True
soft.mirror_object = body
shape = bmesh.new()
for k in range(5):
    plank(shape, k / 4)
mesh = bpy.data.meshes.new("Bed")
shape.to_mesh(mesh)
bed = bpy.data.objects.new("Bed", mesh)
bpy.context.collection.objects.link(bed)
wheels.four()
bpy.ops.object.select_all(action="DESELECT")
for one in body, bed:
    one.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.join()
body.scale.x = 1.5
"""
WHEELS = """import bpy

def four():
    for k in range(4):
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.5, depth=0.2, location=(k - 1.5, 3, 0))
"""

# What it does by itself has to come out the same, whoever listens.
HOLDS = """import sys, time
import bmesh, bpy

class Kept:
    __slots__ = ("shape", "gone")

kept = Kept()
bpy.ops.curve.primitive_bezier_curve_add()
kept.gone = bpy.context.object
bpy.data.objects.remove(kept.gone)
kept.shape = bm = bmesh.new()

def square(x, y=0):
    return bm.faces.new([bm.verts.new((x + a, y + b, 0)) for a, b in ((0, 0), (.8, 0), (.8, .8), (0, .8))])

first = [square(x) for x in range(5)]
bm.faces.remove(first[1])
bm.faces.remove(first[3])
more = [square(x) for x in range(5, 12)]
first[0].verts[0].co.z = .5
print("HELD", all(one.is_valid for one in (*more, first[0], first[2], first[4])))
mesh = bpy.data.meshes.new("Tiles")
bm.to_mesh(mesh)
bpy.context.collection.objects.link(bpy.data.objects.new("Tiles", mesh))
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[0] + ".blend")
bpy.ops.mesh.primitive_cube_add(location=(0, 5, 0))
bpy.ops.object.mode_set(mode="EDIT")
cube = bmesh.from_edit_mesh(bpy.context.object.data)
bmesh.ops.create_grid(cube, x_segments=1, y_segments=1, size=3)
bmesh.update_edit_mesh(bpy.context.object.data)
bpy.ops.object.mode_set(mode="OBJECT")
since = time.time()
bm = bmesh.new()
for k in range(40000):
    added = square(k % 200, 20 + k // 200)
    bm.faces.get(added.verts)
field = bpy.data.meshes.new("Field")
bm.to_mesh(field)
bpy.context.collection.objects.link(bpy.data.objects.new("Field", field))
print("TOOK", time.time() - since)
sys.exit(0)
"""
NODES = """import bpy

def swapped(name, x):
    bpy.ops.mesh.primitive_cube_add(location=(x, 0, 0))
    ob = bpy.context.object
    ob.name = name
    return ob

tree = bpy.data.node_groups.new("Ball", "GeometryNodeTree")
tree.interface.new_socket("Out", in_out="OUTPUT", socket_type="NodeSocketGeometry")
ball, out = tree.nodes.new("GeometryNodeMeshIcoSphere"), tree.nodes.new("NodeGroupOutput")
tree.links.new(ball.outputs[0], out.inputs[0])
one, two = swapped("One", 0), swapped("Two", 5)
one.modifiers.new("Ball", "NODES").node_group = tree
two.modifiers.new("Ball", "NODES").node_group = tree
two.modifiers.new("Again", "NODES").node_group = tree
bpy.ops.mesh.primitive_cube_add(size=.2, location=(0, 0, 0))
bpy.context.object.name = "Pip"
bpy.ops.mesh.primitive_cube_add(location=(3e6, 0, 0))
bpy.context.object.name = "Far"
"""

# Ways to write a program that all end in a shape, each with how many triangles its line should get.
STYLES = """import bpy, bmesh, functools, runpy, sys
sys.path.insert(0, sys.argv[0].replace("styles.py", "../shelf"))
import shop

def corners(bm, x, wide=1):
    return [bm.verts.new(at) for at in ((x, 0, 9), (x + wide, 0, 9), (x + wide, 1, 9), (x, 1, 9))]

def finish(bm, name):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bpy.context.collection.objects.link(bpy.data.objects.new(name, mesh))

def build(kind, **more):
    return kind(**more)

shop.Chair(0)  #: 12
shop.table(3)  #: 124
exec("for k in range(2): bpy.ops.mesh.primitive_cube_add(location=(k, 9, 0))")  #: 24
build(bpy.ops.mesh.primitive_uv_sphere_add, segments=8, ring_count=4)  #: 48
build(bpy.ops.mesh.primitive_cube_add, location=(20, 0, 0))  #: 12
functools.partial(bpy.ops.mesh.primitive_cube_add, location=(40, 0, 0))()  #: 12
runpy.run_path(shop.__file__.replace("shop.py", "loose.py"))  #: 12
bpy.ops.mesh.primitive_cube_add(  #: 12
    size=3,
    location=(30, 0, 0),
)
leg = bpy.context.object
two = leg.copy()  #: 12
two.location.y = 7
bpy.context.collection.objects.link(two)
bpy.ops.object.duplicate()  #: 24
held = bmesh.new()
first = held.faces.new(corners(held, 0))  #: 2
held.faces.ensure_lookup_table()
held.faces.new(corners(held, 5), held.faces[0])  #: 2
held.faces.new(corners(held, 10))  #: 2
other = held.copy()
other.faces.new(corners(other, 20))  #: 2
finish(held, "Held")
bmesh.ops.delete(other, geom=[one for one in other.faces if one.calc_center_median().x < 20], context="FACES")
finish(other, "Other")
block = bmesh.new()
bmesh.ops.create_cube(block, size=1)  #: 12
bmesh.ops.inset_individual(block, faces=[one for one in block.faces if one.normal.x > .5], thickness=.1)  #: 8
finish(block, "Block")
"""
SHOP = """import bpy

class Chair:
    def __init__(self, x):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, -5, 0))

def table(x):
    bpy.ops.mesh.primitive_cylinder_add(location=(x, -5, 0))
"""
# The same helper from two places, which together are two things and not twice the lines of the helper.
LEGS = """import bpy
def leg(x):
    bpy.ops.mesh.primitive_cube_add(size=.5, location=(x, 0, 0))
    bpy.ops.mesh.primitive_cube_add(size=.4, location=(x, 0, 1))
leg(0)
leg(3)
"""


class Lines(unittest.TestCase):
    def setUp(self):
        room = tempfile.TemporaryDirectory()
        self.addCleanup(room.cleanup)
        self.home = Path(room.name)
        (self.home / "cart.py").write_text(CART, encoding="utf-8")
        (self.home / "wheels.py").write_text(WHEELS, encoding="utf-8")

    def call(self, *args, ok=True):
        done = subprocess.run([sys.executable, KIT / "lines.py", *args], cwd=self.home, capture_output=True, text=True, timeout=600)
        if TOO_OLD in done.stdout + done.stderr:
            self.assertNotEqual(done.returncode, 0)
            self.skipTest(TOO_OLD)
        self.assertEqual(done.returncode == 0, ok, done.stdout + done.stderr)
        self.assertNotIn("Traceback", done.stderr)
        return done.stdout if ok else done.stdout + done.stderr

    def made(self, *args, program="cart.py"):
        """{the line: how many triangles} that were printed."""
        said = self.call(program, "--stats", *args)
        return {line: int(many.replace(",", "")) for line, many in re.findall(r"^\d+\. line (\d+).*\n(?:   made at .*\n)?   ([\d,]+) triangles", said, re.M)}

    def test_every_face_is_told_by_the_line_that_made_it(self):
        """Whatever came after: a join, a mirror, a loop, a shape put together corner by corner, and a helper in a file of its own."""
        everything = {"13": 12, "14": 24, "20": 10, "25": 4 * 28}
        self.assertEqual(self.made(), everything)
        said = self.call("cart.py", "--stats")
        for line in 'made at line 5, in box: bpy.ops.mesh.primitive_cube_add(size=wide, location=at)', "made at line 11, in plank: shape.faces.new(corners)", "made at wheels.py line 5, in four: bpy.ops":
            self.assertIn(line, said)
        self.assertEqual(self.made("--near", "Seat"), {"14": 24})
        self.assertEqual(self.made("--line", "5"), {"5": 36})
        self.assertEqual(self.made("--line", "25"), {"25": 112})
        self.assertIn("1. wheels.py line 5, in four", self.call("cart.py", "--stats", "--line", "wheels.py:5"))

    def test_a_place_leads_to_its_line(self):
        """One in the model, and one on the picture, which shows the colour of that line there."""
        said = self.call("cart.py", "--at=4,-.5,1")
        self.assertRegex(said, r"on Seat\n  line 14: seat = box.*\n  line 5, in box: ")
        self.assertRegex(self.call("cart.py", "--at", "1.5,3,.1"), r"  line 25: wheels\.four\(\)\n  wheels\.py line 5, in four: ")
        printed = self.call("cart.py", "--bare", "-o", "cart.png")
        named = re.findall(r"^\d+\. line (\d+)", printed, re.M)
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / "lines" / "seen.py", str(self.home / "cart.png"), str(len(named))], capture_output=True, text=True, timeout=600)
        spots = json.loads(next(line for line in done.stdout.splitlines() if line.startswith("SEEN "))[5:])
        self.assertGreater(sum(spot is not None for spot in spots), 2, done.stdout)
        for line, spot in zip(named, spots):
            if spot and line in ("13", "14"):  # which are single things, so the middle of their dots lies on them
                self.assertIn(f"  line {line}: ", self.call("cart.py", "--bare", "--at", "{:g},{:g}".format(*spot)))
        self.assertIn("nothing of the model is at 2,2", self.call("cart.py", "--at", "2,2", ok=False))

    def test_the_page_takes_the_place_of_its_own_and_of_nothing_else(self):
        self.call("cart.py")
        page = self.home / "cart.lines.png"
        self.assertTrue(page.is_file())
        self.call("cart.py", "--line", "13")
        page.write_bytes(b"somebody's own")
        self.assertIn("cart.lines.png", self.call("cart.py", ok=False))
        self.assertEqual(page.read_bytes(), b"somebody's own")

    def test_what_cant_be_told_is_said(self):
        self.assertIn("line 2 of cart.py made nothing that's still there. Lines that did: 5, 11, 13, 14, 20, 25", self.call("cart.py", "--line", "2", ok=False))
        self.assertIn("Files that did: cart.py, wheels.py", self.call("cart.py", "--line", "spokes.py:2", ok=False))
        (self.home / "spare").mkdir()
        (self.home / "spare" / "wheels.py").write_text(WHEELS, encoding="utf-8")
        (self.home / "both.py").write_text("import wheels\nfrom spare import wheels as other\nwheels.four()\nother.four()\n", encoding="utf-8")
        self.assertIn("Say which: spare/wheels.py, wheels.py", self.call("both.py", "--line", "wheels.py:5", ok=False).replace("\\", "/"))
        self.assertIn("112 triangles, 50 % of the surface", self.call("both.py", "--stats", "--line", "spare/wheels.py:5"))
        (self.home / "cart.glb").write_bytes(b"glTF")
        self.assertIn("A saved model doesn't know what made it", self.call("cart.glb", ok=False))

    def test_a_program_does_what_it_does_by_itself(self):
        """Faces that it holds on to stay, others are told apart although some were taken away in between, and what it saves has nothing of ours in it. It may end by itself and lie in another folder."""
        folder = self.home / "deep" / "er"
        folder.mkdir(parents=True)
        (self.home / "deep" / "holds.py").write_text(HOLDS, encoding="utf-8")
        done = subprocess.run([sys.executable, KIT / "lines.py", "../holds.py", "--stats"], cwd=folder, capture_output=True, text=True, timeout=600)
        if TOO_OLD in done.stdout + done.stderr:
            self.skipTest(TOO_OLD)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("HELD True", done.stdout)
        self.assertLess(float(re.search(r"TOOK (\S+)", done.stdout)[1]), 8, "it takes longer the more faces there are")
        told = {int(line): int(many.replace(",", "")) for line, many in re.findall(r"^\d+\. line (\d+).*\n(?:   made at .*\n)?   ([\d,]+) triangles", done.stdout, re.M)}
        at = {text: number for number, text in enumerate(HOLDS.splitlines(), 1)}
        found = {next(text for text, number in at.items() if number == line): many for line, many in told.items()}
        self.assertEqual(found, {
            "first = [square(x) for x in range(5)]": 6,
            "more = [square(x) for x in range(5, 12)]": 14,
            "bpy.ops.mesh.primitive_cube_add(location=(0, 5, 0))": 12,
            "bmesh.ops.create_grid(cube, x_segments=1, y_segments=1, size=3)": 2,
            "    added = square(k % 200, 20 + k // 200)": 80000,
        })
        look = subprocess.run([sys.executable, KIT / "run.py", HERE / "lines" / "kept.py", str(self.home / "deep" / "holds.py.blend")], capture_output=True, text=True, timeout=600)
        self.assertIn("KEPT []", look.stdout, look.stdout + look.stderr)

    def test_however_its_written(self):
        """What a library does counts for the line that asks it to, as does code in a text, and so do copies and the faces that come beside others."""
        for file, text in ("work/styles.py", STYLES), ("shelf/shop.py", SHOP), ("shelf/loose.py", "import bpy\nbpy.ops.mesh.primitive_cube_add(location=(50, 0, 0))\n"), ("work/legs.py", LEGS):
            (self.home / file).parent.mkdir(exist_ok=True)
            (self.home / file).write_text(text, encoding="utf-8")
        due = {str(at): int(many[1]) for at, line in enumerate(STYLES.splitlines(), 1) if (many := re.search("#: (\\d+)$", line))}
        self.assertEqual(self.made(program="work/styles.py"), due)
        at = next(at for at, line in enumerate(STYLES.splitlines(), 1) if "size=3" in line)
        self.assertEqual(self.made("--line", str(at), program="work/styles.py"), {str(at - 1): 48}, "a line in the middle of a call is that call, and it made what was copied too")
        self.assertEqual(self.made(program="work/legs.py"), {"5": 24, "6": 24})
        said = self.call("work/legs.py", "--stats", "surface", "triangles")
        self.assertIn("   24 triangles, 50 % of the surface\n", said)
        self.assertIn("made nothing of Cube, but it did of the rest. Lines that did here: 3, 5", self.call("work/legs.py", "--near", "Cube", "--line", "6", ok=False))

    def test_what_takes_the_place_of_faces(self):
        """A modifier that puts others there made those, if it's the only one. What's hidden is shown all the same, and what's far off and left out doesn't make the rest small."""
        (self.home / "swap.py").write_text(NODES, encoding="utf-8")
        self.assertIn('line 14: one.modifiers.new("Ball", "NODES")', self.call("swap.py", "--stats", "--near", "One"))
        self.assertIn("no line can be told", self.call("swap.py", "--stats", "--near", "Two"))
        self.assertIn("  line 17: ", self.call("swap.py", "--near", "Pip", "--at", "900,800", "-o", "pip.png"))
        (self.home / "hide.py").write_text("import bpy\nbpy.ops.mesh.primitive_cube_add()\nbpy.ops.mesh.primitive_cube_add(size=.5)\n", encoding="utf-8")
        self.assertIn("what 2 made can't be seen from either side. --line shows where it is", self.call("hide.py", "--bare"))


if __name__ == "__main__":
    unittest.main()
