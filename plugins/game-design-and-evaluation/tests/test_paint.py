"""Paint a moving screen in front of a mirrored pair, through the public commands."""

import json
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

if __package__:
    from . import test_look
else:
    import test_look


SCRIPTS = Path(__file__).resolve().parents[1] / "skills/game-model/scripts"


def png(rows, width):
    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))

    header = struct.pack(">IIBBBBB", width, len(rows), 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(b"".join(b"\0" + row for row in rows)))
        + chunk(b"IEND", b"")
    )


def fixture(fold=False, sliver=False, lid=None, gap=False, alone=False, ear=None):
    body = bytearray()
    views, accessors = [], []

    def view(data):
        views.append(dict(buffer=0, byteOffset=len(body), byteLength=len(data)))
        body.extend(data)
        body.extend(bytes(-len(body) % 4))
        return len(views) - 1

    def array(values, kind="VEC3", dtype="f", **extra):
        data = struct.pack(f"<{len(values)}{dtype}", *values)
        components = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[kind]
        accessors.append(
            dict(
                bufferView=view(data),
                componentType=5126 if dtype == "f" else 5121,
                type=kind,
                count=len(values) // components,
                **extra,
            )
        )
        return len(accessors) - 1

    def quad(x, y, material, cx=0):
        position = array(
            [cx - x, -y, 0, cx + x, -y, 0, cx + x, y, 0, cx - x, y, 0], min=[cx - x, -y, 0], max=[cx + x, y, 0]
        )
        attributes = dict(POSITION=position, TEXCOORD_0=array([0, 1, 1, 1, 1, 0, 0, 0], "VEC2"))
        faces = array([0, 1, 2, 0, 2, 3], "SCALAR", "B")
        return dict(primitives=[dict(attributes=attributes, indices=faces, material=material)])

    # Both panels use one mesh, texture and material. A narrow blue screen covers part of the left panel.
    panels, screen = quad(0.5, 0.6, 0), quad(0.018, 0.5, 1, -0.5)
    # The uncovered part must sample the blue end of the clamped texture, even beyond U=1.
    panels["primitives"][0]["attributes"]["TEXCOORD_0"] = array([1, 1, 1.5, 1, 1.5, 0, 1, 0], "VEC2")
    if lid:
        # A narrow rim of the panel shows around it.
        screen = quad(0.49, 0.59, 1, -0.5)
    if lid == "over a pattern":
        panels = quad(0.5, 0.6, 0)
    if gap:
        # The plain background shows between the panels.
        panels = quad(0.35, 0.6, 0)
    sheet = screen["primitives"][0]
    if sliver:
        # A whole shared island between the centres of adjacent pixels on a 512 grid.
        panels["primitives"][0]["attributes"]["TEXCOORD_0"] = array(
            [0.5, 1, 0.50093, 1, 0.50093, 0, 0.5, 0], "VEC2"
        )
        # The narrow foreground face is invisible from the front.
        sheet["indices"] = array([0, 2, 1, 0, 3, 2], "SCALAR", "B")
    if fold:
        # Two perpendicular sides share the corner vertices. Painting needs a new seam there.
        # The front and the near half of the side are orange. The far half is blue.
        front, middle, back = [-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], [1, -1, -1, 1, 1, -1], [1, -1, -2, 1, 1, -2]
        sheet["attributes"] = dict(
            POSITION=array(front + middle * 2 + back, min=[-1, -1, -2], max=[1, 1, 0]),
            COLOR_0=array([0.8, 0.22, 0.02] * 6 + [0.01, 0.05, 0.7] * 4),
        )
        sheet["indices"] = array([0, 1, 2, 0, 2, 3, 1, 4, 5, 1, 5, 2, 6, 8, 9, 6, 9, 7], "SCALAR", "B")
        sheet["targets"] = [dict(POSITION=array([0, 0, 0] * 8 + [0, 0, 1] * 2, min=[0, 0, 0], max=[0, 0, 1]))]
    if ear:
        # One more triangle on top, with little or no room of its own in the texture.
        height, depth = ear
        sheet["attributes"] = dict(
            POSITION=array(
                [-0.518, -0.5, 0, -0.482, -0.5, 0, -0.482, 0.5, 0, -0.518, 0.5, 0, -0.5, 0.5 + height, 0],
                min=[-0.518, -0.5, 0],
                max=[-0.482, 0.5 + height, 0],
            ),
            TEXCOORD_0=array([0, 0.9, 0.9, 0.9, 0.9, 0, 0, 0, 0.45, depth], "VEC2"),
        )
        sheet["indices"] = array([0, 1, 2, 0, 2, 3, 3, 2, 4], "SCALAR", "B")
    count = 10 if fold else 5 if ear else 4
    sheet["attributes"].update(
        JOINTS_0=array([0] * (4 * count), "VEC4", "B"), WEIGHTS_0=array([1, 0, 0, 0] * count, "VEC4")
    )
    times = array([0, 1], "SCALAR", min=[0], max=[1])
    move = array([0, 0, 0, 0, 2, 0])
    image = view(png([bytes((220, 15, 0)) * 4 + bytes((80, 140, 190)) * 4], 8))
    model = dict(
        asset=dict(version="2.0"),
        scenes=[dict(nodes=[0, 1, 2, 3])],
        scene=0,
        nodes=[
            dict(mesh=0, translation=[-0.5, 0, 0]),
            dict(mesh=0, translation=[0.5, 0, 0], scale=[-1, 1, 1]),
            dict(mesh=1, skin=0),
            dict(name="Lift"),
        ],
        skins=[dict(joints=[3])],
        animations=[
            dict(
                name="Reveal",
                channels=[dict(sampler=0, target=dict(node=3, path="translation"))],
                samplers=[dict(input=times, output=move)],
            )
        ],
        materials=[
            dict(
                name="Panel",
                pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicRoughnessTexture=dict(index=0)),
            ),
            dict(name="Stripe"),
        ],
        images=[dict(bufferView=image, mimeType="image/png")],
        textures=[dict(source=0, sampler=0)],
        samplers=[dict(wrapS=33071, wrapT=33071)],
        meshes=[panels, screen],
        bufferViews=views,
        accessors=accessors,
        buffers=[dict(byteLength=len(body))],
    )
    for i in (0, 1):
        model["nodes"][i]["translation"][2] = -0.001
    if alone:
        del model["materials"][0]["pbrMetallicRoughness"]["metallicRoughnessTexture"]
    if fold:
        model["nodes"][:2] = [dict(name="A"), dict(name="B")]
    raw = json.dumps(model).encode()
    raw += b" " * (-len(raw) % 4)
    return (
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(raw) + len(body), len(raw), b"JSON")
        + raw
        + struct.pack("<I4s", len(body), b"BIN\0")
        + body
    )


def unpack(data):
    end = 20 + int.from_bytes(data[12:16], "little")
    return json.loads(data[20:end]), data[end + 8 :]


def values(doc, binary, index):
    access = doc["accessors"][index]
    view = doc["bufferViews"][access["bufferView"]]
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[access["type"]]
    dtype = {5121: "B", 5123: "H", 5125: "I", 5126: "f"}[access["componentType"]]
    offset, step = view["byteOffset"], view.get("byteStride", struct.calcsize("<" + str(width) + dtype))
    return [struct.unpack_from("<" + str(width) + dtype, binary, offset + i * step) for i in range(access["count"])]


def movement(data):
    """What every clip does, wherever the file keeps its numbers."""
    doc, binary = unpack(data)
    return [
        (clip["name"], channel["target"], values(doc, binary, keys["input"]), values(doc, binary, keys["output"]))
        for clip in doc["animations"]
        for channel in clip["channels"]
        for keys in [clip["samplers"][channel["sampler"]]]
    ]


class Paint(unittest.TestCase):
    pixels = test_look.Look.pixels
    cli = test_look.Look.cli

    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="paint cases ")
        self.addCleanup(directory.cleanup)
        self.files = Path(directory.name)
        self.original = self.files / "two panels.glb"
        self.original.write_bytes(fixture())
        self.guide = self.files / "front.png"
        self.art = self.files / "art.png"
        self.out = self.files / "painted.glb"

    def draw(self, model, out, *view):
        view = view or ("--view", "front", "--as", "flat", "--width", "800")
        self.cli(model, *view, "--engine", "cpu", "-o", out)
        return out

    def repaint(self, guide, art, colour, drawn_from=lambda x, y: (x, y), step=2):
        """Stand in for an image tool. New colours on the same plain background, where outlines may drift."""
        at = self.pixels(guide, 800, 800)
        plain = bytes((112, 115, 119))

        def pixel(x, y):
            x, y = drawn_from(x, y)
            empty = max(abs(a - b / 255) for a, b in zip(at(x, y), plain)) < 0.02
            return plain if empty else bytes(colour(x, y))

        line = range(0, 800, step)
        art.write_bytes(png([b"".join(pixel(x, y) for x in line) for y in line], len(line)))

    def paint(self, *extra, fails=False):
        command = ("--view", self.guide, self.art, *extra, "-o", self.out)
        return self.cli(self.original, *command, script=SCRIPTS / "paint.py", fails=fails)

    def result(self, *pose, view=None):
        path = self.files / "result.png"
        return self.pixels(self.draw(self.out, path, "--view", view or self.guide, *pose), 800, 800)

    def assertColour(self, colour, expected, delta=0.05, msg=None):
        for channel, value in zip(colour, expected):
            self.assertAlmostEqual(channel, value / 255, delta=delta, msg=(msg, list(colour), expected))

    def test_paint_lands_on_what_the_view_saw(self):
        self.draw(self.original, self.guide)
        # The painting is half size with an extra 4% zoom, displaced right 5 and up 4.
        bg, red, green, blue = (bytes(c) for c in ((112, 115, 119), (242, 23, 20), (24, 210, 45), (25, 20, 246)))
        row = bg * 31 + red * 84 + blue * 6 + red * 84 + green * 174 + bg * 21
        end = row.replace(blue, red)
        # A grey mark close to the background's colour is still a mark.
        grey = bytes((119, 119, 119))
        middle = row[: 145 * 3] + grey * 30 + row[175 * 3 :]
        rows = [bg * 400] * 92 + [end] * 17 + [row] * 57 + [middle] * 60 + [row] * 57 + [end] * 17 + [bg * 400] * 100
        self.art.write_bytes(png(rows, 400))
        self.paint("--size", "512")
        self.assertEqual(self.original.read_bytes(), fixture())
        before, after = unpack(fixture())[0], unpack(self.out.read_bytes())[0]
        self.assertEqual(movement(fixture()), movement(self.out.read_bytes()))
        self.assertEqual(before["skins"], after["skins"])
        surface = after["materials"][0]["pbrMetallicRoughness"]
        self.assertEqual((surface["metallicRoughnessTexture"], surface["baseColorTexture"]["texCoord"]), (dict(index=0), 1))
        # No painting saw the strip behind the blue. Everything around it turned red, so it does too.
        for pose, behind in (((), blue), (("--clip", "Reveal", "--time", "1"), red)):
            at = self.result(*pose)
            for x, expected in (
                (219, red),
                (310, grey),
                (393, red),
                (407, green),
                (630, green),
                (232, behind),
            ):
                self.assertColour(at(x, 400), expected, 0.06, (pose, x))

    def test_uneven_drift_leaves_no_background_on_the_model(self):
        self.original.write_bytes(fixture(gap=True))
        self.draw(self.original, self.guide)
        at = self.pixels(self.guide, 800, 800)
        solid = [x for x in range(800) if abs(at(x, 400)[0] - 112 / 255) > 0.02]
        left, right = next((a, b) for a, b in zip(solid, solid[1:]) if b - a > 20)

        # The outside stays put and the gap in the middle slides 18 pixels to the right.
        def drifted(x, y):
            middle = (left + right) / 2
            reach = middle - solid[0]
            return round(x - 18 * max(0, 1 - abs(x - middle) / reach)), y

        def colour(x, y):
            return (200, 60, 40) if x < (left + right) / 2 else (50, 170, 70)

        self.repaint(self.guide, self.art, colour, drifted)
        self.paint("--only", "Panel", "--size", "512")
        at = self.result()
        for x, expected in ((left - 4, (200, 60, 40)), (right + 4, (50, 170, 70))):
            self.assertColour(at(x, 250), expected, 0.06, x)

    def test_paintings_of_different_brightness_meet_without_a_step(self):
        self.draw(self.original, self.guide)
        self.repaint(self.guide, self.art, lambda x, y: (120, 160, 90))
        close, near = self.files / "close.png", self.files / "close-art.png"
        self.draw(
            self.original, close, "--view", "front", "--near", "0.5,0,0,0.3", "--as", "flat", "--width", "800"
        )
        self.repaint(close, near, lambda x, y: (170, 210, 140))
        self.paint("--view", close, near, "--size", "1024")
        at = self.result()
        line = [at(x, 400)[1] * 255 for x in range(410, 700, 6)]
        self.assertGreater(max(line) - min(line), 20)
        self.assertLess(max(abs(a - b) for a, b in zip(line, line[1:])), 8, line)

    def test_seam_retains_joint_and_morph_data_and_prefers_head_on_views(self):
        self.original.write_bytes(fixture(fold=True))
        command = []
        for side, rgb in (("front-left", (20, 20, 220)), ("front", (250, 0, 0)), ("left", (0, 240, 0))):
            guide, art = self.files / (side + ".png"), self.files / (side + "-art.png")
            self.draw(self.original, guide, "--view", side, "--as", "flat", "--width", "800")
            self.repaint(guide, art, lambda x, y, rgb=rgb: rgb)
            command.extend(["--view", guide, art])
        self.cli(self.original, *command, "--size", "512", "-o", self.out, script=SCRIPTS / "paint.py")
        before, original = unpack(self.original.read_bytes())
        after, new = unpack(self.out.read_bytes())
        self.assertEqual(before["skins"], after["skins"])

        def corners(doc, binary):
            p = doc["meshes"][1]["primitives"][0]
            attrs = p["attributes"]
            arrays = [
                values(doc, binary, i)
                for i in (attrs["POSITION"], attrs["JOINTS_0"], attrs["WEIGHTS_0"], p["targets"][0]["POSITION"])
            ]
            return [tuple(a[i] for a in arrays) for i, in values(doc, binary, p["indices"])]

        self.assertEqual(corners(before, original), corners(after, new))
        at = self.result(view=self.files / "front-left.png")
        for x, expected in ((235, 0), (575, 1)):
            colour = at(x, 420)
            self.assertGreater(colour[expected], 0.88, colour)
            self.assertLess(colour[2], 0.07, colour)

    def test_thin_shared_uv_and_invisible_blocker(self):
        self.original.write_bytes(fixture(sliver=True))
        self.draw(self.original, self.guide)
        self.repaint(self.guide, self.art, lambda x, y: (225, 30, 30) if x < 400 else (25, 220, 30))
        self.paint("--only", "Panel", "--size", "1024")
        at = self.result()
        for x, channel in ((210, 0), (232, 0), (600, 1)):
            self.assertGreater(at(x, 400)[channel], 0.80, (x, at(x, 400)))
        before, after = unpack(self.original.read_bytes())[0], unpack(self.out.read_bytes())[0]
        self.assertEqual(before["materials"][1], after["materials"][1])

    def test_a_mark_on_one_twin_stays_off_the_hidden_one(self):
        self.original.write_bytes(fixture(lid="over a pattern", alone=True))
        old = self.pixels(self.draw(self.original, self.guide), 800, 800)

        # The lid over the left panel turns green. Its twin on the right gets darker, with a white spot.
        def colour(x, y):
            if x < 400:
                return 5, 232, 50
            spot = abs(x - 485) < 20 and abs(y - 400) < 20
            return (255, 255, 255) if spot else (round(127 * c) for c in old(x, y))

        self.repaint(self.guide, self.art, colour)
        self.paint("--size", "512")
        for pose, left in (((), (5, 232, 50)), (("--clip", "Reveal", "--time", "1"), (80, 140, 190))):
            at = self.result(*pose)
            for x, expected in ((315, left), (485, (255, 255, 255)), (525, (40, 70, 95)), (650, (110, 8, 0))):
                self.assertColour(at(x, 400), expected, 0.05, (pose, x))
        self.assertColour(at(150, 400), (220, 15, 0), 0.05)

    def test_a_hidden_plain_twin_follows_the_painted_one(self):
        self.original.write_bytes(fixture(lid="over one colour"))
        self.draw(self.original, self.guide)
        # The painting covers the rim as well, but paint that close to another part may be a slip.
        self.repaint(self.guide, self.art, lambda x, y: (5, 232, 50) if x < 400 else (200, 60, 40))
        self.paint("--size", "512")
        at = self.result("--clip", "Reveal", "--time", "1")
        for x in (150, 315, 575):
            self.assertColour(at(x, 400), (200, 60, 40), 0.05, x)

    def test_outlines_that_slip_inside_the_model_leave_no_trace(self):
        old = self.pixels(self.draw(self.original, self.guide), 800, 800)
        stripe = [x for x in range(800) if min(old(x, 400)) > 0.95]
        left, right = stripe[0], stripe[-1]
        # The model's outline is right, but the stripe in front of the panel sits a pixel off.
        self.repaint(
            self.guide, self.art, lambda x, y: (30, 40, 230) if left < x <= right + 1 else (220, 60, 40), step=1
        )
        self.paint("--size", "2048")
        at = self.result()
        for x in range(left + 1, right):
            self.assertColour(at(x, 400), (30, 40, 230), 0.08, x)
        at = self.result("--clip", "Reveal", "--time", "1")
        for x in (*range(left - 8, left), *range(right + 1, right + 9)):
            self.assertColour(at(x, 400), (220, 60, 40), 0.08, x)

    def test_bare_sides_take_the_tone_of_the_paint_but_keep_other_colours(self):
        self.original.write_bytes(fixture(fold=True))
        side = self.files / "side.png"
        old = self.pixels(self.draw(self.original, side, "--view", "left", "--as", "flat", "--width", "800"), 800, 800)
        self.draw(self.original, self.guide)
        self.repaint(self.guide, self.art, lambda x, y: (60, 30, 20))
        self.assertIn("barest: left.", self.paint("--size", "512"))
        at = self.result(view=side)
        solid = [x for x in range(800) if abs(old(x, 400)[2] - 119 / 255) > 0.03]
        near, far = sorted((solid[0] + 4, solid[-1] - 4), key=lambda x: old(x, 400)[2])
        self.assertColour(at(near, 400), (60, 30, 20), 0.12)
        self.assertColour(at(far, 400), [255 * c for c in old(far, 400)], 0.08)

    def test_a_layout_with_small_flaws_is_kept(self):
        # How far the odd triangle stands out, and how deep it reaches into its neighbour's texture.
        for ear, kept in (((0.002, 0), True), ((0.002, 0.004), True), ((0.1, 0), False), ((0.002, 0.1), False)):
            with self.subTest(ear=ear):
                self.out.unlink(missing_ok=True)
                self.original.write_bytes(fixture(ear=ear))
                self.draw(self.original, self.guide)
                self.repaint(self.guide, self.art, lambda x, y: (230, 75, 51))
                report = self.paint("--only", "Stripe", "--size", "512")
                self.assertIn("TEXCOORD_0, the texture space it had" if kept else "TEXCOORD_0, a new", report)

    def test_what_the_paint_replaced_leaves_the_file(self):
        self.original.write_bytes(fixture(alone=True))
        self.draw(self.original, self.guide)
        self.repaint(self.guide, self.art, lambda x, y: (90, 60, 200))
        self.paint("--size", "512")
        self.assertEqual(movement(self.original.read_bytes()), movement(self.out.read_bytes()))
        doc, binary = unpack(self.out.read_bytes())
        self.assertEqual([image["name"] for image in doc["images"]], ["Paint"])
        # With nothing else on the first layout, the paint takes its place. Some engines read only that one.
        self.assertEqual(doc["materials"][0]["pbrMetallicRoughness"]["baseColorTexture"]["texCoord"], 0)
        shapes = [p for mesh in doc["meshes"] for p in mesh["primitives"]]
        used = {i for p in shapes for i in (p["indices"], *p["attributes"].values())}
        used |= {keys[end] for clip in doc["animations"] for keys in clip["samplers"] for end in ("input", "output")}
        self.assertEqual(used, set(range(len(doc["accessors"]))))
        self.assertEqual(
            {item["bufferView"] for item in doc["accessors"] + doc["images"]}, set(range(len(doc["bufferViews"])))
        )
        self.assertLess(len(binary) - sum(view["byteLength"] for view in doc["bufferViews"]), 4 * len(used))

    def test_native_layout_and_bad_model(self):
        self.draw(self.original, self.guide)
        self.repaint(self.guide, self.art, lambda x, y: (230, 75, 51))
        good = self.original.read_bytes()
        self.original.write_bytes(b"x")
        self.assertIn("GLB", self.paint(fails=True))
        self.assertFalse(self.out.exists())
        self.original.write_bytes(good)
        colours = self.files / "colours.png"
        self.assertIn("TEXCOORD_0", self.paint("--only", "Stripe", "--size", "512", "--map", colours))
        (before, old), (after, new) = unpack(good), unpack(self.out.read_bytes())
        self.assertIn(colours.read_bytes(), new)
        for part in ("POSITION", "TEXCOORD_0", "WEIGHTS_0"):
            kept = [
                values(doc, data, doc["meshes"][1]["primitives"][0]["attributes"][part])
                for doc, data in ((before, old), (after, new))
            ]
            self.assertEqual(*kept)
        self.assertEqual(after["materials"][1]["pbrMetallicRoughness"]["baseColorTexture"]["texCoord"], 0)
        self.assertEqual(before["materials"][0], after["materials"][0])

    def test_errors_are_short_and_keep_inputs(self):
        self.art.write_bytes(png([bytes(3)], 1))
        self.guide.write_bytes(self.art.read_bytes())
        self.assertIn("original PNG", self.paint(fails=True))
        self.assertFalse(self.out.exists())
        # A picture of something else is refused by name.
        self.draw(self.original, self.guide)
        self.repaint(self.guide, self.art, lambda x, y: (200, 90, 40), lambda x, y: (max(0, x - 300), y))
        self.assertIn("art.png: the model isn't where its guide has it", self.paint(fails=True))
        self.assertFalse(self.out.exists())
        self.assertIn(".png", self.paint("--map", self.files / "colours.jpg", fails=True))
        self.assertIn("already exists", self.paint("--map", self.art, fails=True))
        self.out.write_bytes(b"keep")
        self.assertIn("already exists", self.paint(fails=True))
        self.assertEqual(self.out.read_bytes(), b"keep")
