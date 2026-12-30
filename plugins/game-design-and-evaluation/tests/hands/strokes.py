"""Sculpts a ball in an open Blender through hands.py and writes down what came of it, for test_tools_hands.py to judge. Runs once the window stands, and closes Blender again."""

import contextlib
import io
import json
from pathlib import Path
import sys
import traceback

import bpy
import numpy as np

KIT, OUT = map(Path, sys.argv[sys.argv.index("--") + 1 :])
sys.path.insert(0, str(KIT))
sys.dont_write_bytecode = True
bpy.context.preferences.use_preferences_save = False
bpy.context.preferences.view.show_splash = False
bpy.context.preferences.filepaths.temporary_directory = str(OUT)  # or closing it would write over somebody's quit.blend
R, TALL = 0.05, 0.12  # metres: how large the ball is and how much a picture shows from top to bottom
told = {}


def ball():
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=R)
    root = bpy.context.view_layer.objects.active
    root.name = "Root"
    root.data.remesh_voxel_size = 0.0011
    bpy.ops.object.voxel_remesh()


def points(name="Root"):
    mesh = bpy.data.objects[name].data
    out = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", out)
    return out.reshape(-1, 3)


def changed(before):
    """Where the points that moved were, and how far each went."""
    far = np.linalg.norm(points() - before, axis=1)
    return before[far > 1e-5], far[far > 1e-5]


def drawn(name, wide, high, *spots, grey=None):
    """A white picture with red squares around these pixels, or with a grey disc, as (across, down, radius)."""
    y, x = np.mgrid[:high, :wide]
    rows = np.ones((high, wide, 4), np.float32)
    if grey:
        rows[np.hypot(x + 0.5 - grey[0], y + 0.5 - grey[1]) < grey[2]] = 0.5, 0.5, 0.5, 1
    for across, down in spots:
        rows[(abs(x + 0.5 - across) <= 6) & (abs(y + 0.5 - down) <= 6)] = 1, 0, 0, 1
    image = bpy.data.images.new(name, wide, high)
    image.pixels.foreach_set(rows[::-1].ravel())
    image.filepath_raw, image.file_format = str(OUT / name), "PNG"
    image.save()


def spot(name, box, colour):
    """The middle of what has this colour in a stretch of a picture, and how far it goes from top to bottom, as shares of that stretch's height, from its middle. And how unevenly bright that is."""
    image = bpy.data.images.load(str(OUT / name))
    wide, high = image.size
    left, top, across, down = box
    r, g, b = np.array(image.pixels[:]).reshape(high, wide, 4)[::-1, :, :3][top : top + down, left : left + across].transpose(2, 0, 1)
    ys, xs = np.nonzero({"red": (r > 0.7) & (g < 0.4), "grey": abs(r - 0.5) < 0.03, "clay": r > 0.3, "reddish": r - b > 0.15, "blue": b - r > 0.23}[colour])
    if not len(xs):
        return None
    return [float((xs.mean() + 0.5 - across / 2) / down), float((down / 2 - ys.mean() - 0.5) / down), float((ys.max() + 1 - ys.min()) / down), float(g[ys, xs].std())]


def framed(name, box):
    """How many pixels of a stretch of a picture belong to the light blue frame round a place that changed, which is paler where the picture was made smaller. Nothing else there is as blue."""
    image = bpy.data.images.load(str(OUT / name))
    across, down = image.size
    left, top, wide, high = box
    rows = np.array(image.pixels[:]).reshape(down, across, 4)[::-1][top : top + high, left : left + wide]
    return int((rows[..., 2] - rows[..., 0] > 0.3).sum())


def dark(name, box):
    """How much of the lower left corner of a stretch of a picture is dark."""
    image = bpy.data.images.load(str(OUT / name))
    across, down = image.size
    left, top, wide, high = box
    return float((np.array(image.pixels[:]).reshape(down, across, 4)[::-1][top + 3 * high // 4 : top + high, left : left + wide // 4, :3].max(-1) < 0.5).mean())


def beside(clay):
    """Looks with references: two that were measured, from 1 m in front and from as far away halfway round to its left, one named with what it shows, and one of the whole ball on white."""
    X, Y, Z = 0.02, -0.043, 0.015  # a place on the ball that every picture has its red square on
    none = clay.look(str(OUT / "none.png"), (0, 0))
    told["none yet"] = [*none["beside"], none["next"]]
    views = {}
    for name, turned in ("front", 0), ("quarter", 45):
        s, c = np.sin(np.radians(turned)), np.cos(np.radians(turned))
        right, down, ahead = (c, s, 0), (0, 0, -1), (-s, c, 0)
        deep = 1 - (X * s - Y * c)
        drawn(f"{name}.png", 400, 300, (200 + 2000 * (X * c + Y * s) / deep, 150 - 2000 * Z / deep))
        views[name] = dict(art=str(OUT / f"{name}.png"), crop=[0, 0, 400, 300], rotation=[right, down, ahead], shift=[0, 0, 1], focal_px=2000)
    (OUT / "measured.json").write_text(json.dumps(dict(views=views, points={})), encoding="utf-8")
    clay.like(str(OUT / "measured.json"))
    drawn("side.png", 300, 200, (150 + Y * 2000, 100 - Z * 2000))  # 10 cm from top to bottom
    clay.like(str(OUT / "side.png"), (90, 0), at=(0, 0, 0), tall=0.1)
    drawn("above.png", 200, 300, grey=(90, 160, 70))
    clay.like(str(OUT / "above.png"), (0, 90))
    drawn("full.png", 50, 50)
    told["no ground"] = refused(clay.like, str(OUT / "full.png"), (0, 0))
    told["no side"] = refused(clay.like, str(OUT / "side.png"))
    told["not measured"] = refused(clay.like, str(OUT / "none.json"))

    seen = clay.look(str(OUT / "pairs.png"), (0, 0), (90, 0), (180, 0), (10, 0), at=(0, 0, 0), tall=0.11, relief=True)
    told["pairs"] = seen
    told["marks"] = []
    for tile in clay.tiles:
        if tile["like"]:
            told["marks"].append(spot("pairs.png", tile["reference"], "red"))
    left, top, wide, high = clay.tiles[1]["boxes"][0]
    told["in a pair"] = clay.stroke("Draw", [(left + wide / 2 - 0.5, top + high / 2 - 0.5)], 0.01)["landed"]
    clay.undo()
    left, top, wide, high = clay.tiles[1]["boxes"][1]
    told["in red and blue"] = clay.stroke("Draw", [(left + wide / 2 - 0.5, top + high / 2 - 0.5)], 0.01)["landed"]
    clay.undo()
    left, top, wide, high = clay.tiles[1]["boxes"][0]
    told["on a reference"] = refused(clay.stroke, "Draw", [(clay.tiles[1]["reference"][0] + wide / 2, top + high / 2)], 0.01)
    with contextlib.redirect_stdout(io.StringIO()) as printed:
        seen = clay.look(str(OUT / "one.png"), (0, 0), at=(0, 0, 0), tall=0.11)
    left, top, wide, high = clay.tiles[0]["boxes"][0]
    told["printed"], told["above"] = printed.getvalue(), spot("one.png", (0, 0, seen["size"][0], top - 25), "clay")
    told["next"] = [seen["next"], clay.look(str(OUT / "one.png"), (180, 0))["next"]]
    clay.look(str(OUT / "one.png"), (0, 0), at=(0, 0, 0), tall=0.11, relief=True, over=0.4)
    left, top, wide, high = clay.tiles[0]["boxes"][2]
    told["on top"] = [len(clay.tiles[0]["boxes"]), clay.stroke("Draw", [(left + wide / 2 - 0.5, top + high / 2 - 0.5)], 0.01)["landed"]]
    clay.undo()
    image = bpy.data.images.load(str(OUT / "one.png"))
    across, down = image.size
    tile = np.array(image.pixels[:]).reshape(down, across, 4)[::-1][top : top + high, left : left + wide]
    told["orange"] = [float((tile[..., 0] - tile[..., 2])[place]) for place in ((high // 2, wide // 2), (4, wide // 2))]
    told["not on top"] = []
    for turned in 4, 20:
        clay.look(str(OUT / "apart.png"), (turned, 0), relief=True, over=0.4)
        told["not on top"].append(len(clay.tiles[0]["boxes"]))
    clay.like("front", over=False)
    clay.look(str(OUT / "apart.png"), (0, 0), relief=True, over=0.4)
    told["not on top"].append(len(clay.tiles[0]["boxes"]))
    clay.like("front", over=True)
    clay.look(str(OUT / "one.png"), (0, 0), at=(0, 0, 0), tall=0.11, relief=True, over=0.4)
    left, top, wide, high = clay.tiles[0]["boxes"][1]
    told["raised"] = [spot("one.png", (left, top, wide, high), "reddish"), clay.stroke("Draw", [(left + wide / 2 - 0.5, top + high / 2 - 0.5)], 0.01)["landed"]]
    clay.undo()
    alone = clay.look(str(OUT / "alone.png"), alone=True)
    told["alone"] = ["beside" in alone, bool(clay.tiles[0]["like"])]

    told["whole"] = clay.look(str(OUT / "whole.png"), (0, 90))["beside"]
    told["whole marks"] = spot("whole.png", clay.tiles[0]["reference"], "grey")
    told["whole high"] = clay.tiles[0]["tall"]
    bpy.context.scene.unit_settings.scale_length = 0.01
    clay.look(str(OUT / "units.png"), (0, 0), at=(2, 0, 1.5), tall=1)  # it's 100 times too large for its pictures now, so this is the place with the red square in one of a centimetre
    told["other units"] = spot("units.png", clay.tiles[0]["reference"], "red")
    bpy.context.scene.unit_settings.scale_length = 1
    told["named"] = clay.look(str(OUT / "named.png"), "quarter")["beside"]
    left, top, wide, high = clay.tiles[0]["boxes"][0]
    told["from there"] = clay.stroke("Draw", [(left + wide / 2 - 0.5, top + high / 2 - 0.5)], 0.01)["landed"]
    clay.undo()
    told["no such"] = refused(clay.look, str(OUT / "named.png"), "back")
    kept = (OUT / "front.png").read_bytes()
    told["over a reference"] = refused(clay.look, str(OUT / "front.png"), "front")
    told["over a file"] = refused(clay.look, str(OUT / "measured.json"), "front")
    told["reference kept"] = (OUT / "front.png").read_bytes() == kept
    # One held upside down, and one from the same side that shows it larger.
    turned = np.radians(180)
    s, c, front = np.sin(turned), np.cos(turned), views["front"]
    drawn("turned.png", 400, 300, (200 - 2000 * X / (1 + Y), 150 + 2000 * Z / (1 + Y)))
    drawn("larger.png", 400, 300)
    rolled = [(c, 0, -s), (-s, 0, -c), (0, 1, 0)]
    more = dict(turned=dict(front, art=str(OUT / "turned.png"), rotation=rolled), larger=dict(front, art=str(OUT / "larger.png"), focal_px=4000))
    (OUT / "more").mkdir()
    (OUT / "more" / "measured.json").write_text(json.dumps(dict(views=more, points={})), encoding="utf-8")
    clay.like(str(OUT / "more" / "measured.json"))
    told["held askew"] = clay.look(str(OUT / "askew.png"), "turned", at=(0, 0, 0), tall=0.11)["beside"]
    told["askew mark"] = spot("askew.png", clay.tiles[0]["reference"], "red")


def on(name):
    """Takes a mesh up as hands.on() does, and goes on once all brushes are there. Blender reads them anew after every file it opens, and only while no code runs."""
    import hands

    clay = hands.on(name)
    for _ in range(200):
        if not refused(clay.take, "Grab"):  # which no new file has in hand
            return clay
        yield
    raise RuntimeError("Blender never read its brushes")


def turned_out(before, after):
    """How far two stretches of a picture, each as (name, box), differ on average."""
    rows = []
    for name, (left, top, wide, high) in (before, after):
        image = bpy.data.images.load(str(OUT / name))
        across, down = image.size
        rows.append(np.array(image.pixels[:]).reshape(down, across, 4)[::-1][top : top + high, left : left + wide, :3])
    return float(np.abs(rows[0] - rows[1]).mean())


def changes():
    """Changes the ball by a stroke, by code, together with other meshes and back again, and looks at what became of it each time."""
    import hands

    file = str(OUT / "changes.blend")
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    ball()
    for name, x in ("Lid", 0.1), ("Pin", 0.2):
        bpy.ops.mesh.primitive_cube_add(size=0.02, location=(x, 0, 0))
        bpy.context.view_layer.objects.active.name = name
    bpy.ops.wm.save_as_mainfile(filepath=file)
    bpy.ops.wm.open_mainfile(filepath=file)
    yield
    clay, first = (yield from on("Root")), points()
    clay.look((0, 0), at=(0, 0, 0), tall=TALL)
    told["at first"] = len(clay.tiles[0]["boxes"])
    clay.against(file)
    told["the same"] = clay.look()["changed"]
    clay.against(None)
    clay.look((0, 0), at=(0, 0, 0), tall=TALL)
    left, top, wide, high = clay.tiles[0]["boxes"][0]
    clay.stroke("Draw", [(left + wide / 2 + 0.02 * high / TALL - 0.5, top + high / 2 - 0.5)], 0.01)  # 2 cm to its left
    where, far = changed(first)
    told["stroke"] = [clay.look(), far.max().item(), np.average(where, axis=0, weights=far).tolist(), clay.tiles[0]["middle"].tolist(), clay.tiles[0]["tall"], len(clay.tiles[0]["boxes"])]
    told["framed"] = [framed(told["stroke"][0]["picture"], clay.tiles[0]["reference"])]
    again = clay.look((0, 0), at=(0, 0, 0), tall=TALL)
    tile = clay.tiles[0]
    told["still there"] = ["changed" in again, turned_out((again["picture"], tile["before"]), (again["picture"], tile["boxes"][0])), tile["before"][1] == tile["boxes"][0][1], again["picture"] != told["stroke"][0]["picture"]]
    told["framed"] += [framed(again["picture"], tile["before"]), framed(again["picture"], tile["boxes"][0])]
    clay.undo()
    told["taken back"] = clay.look()["changed"]
    told["not all shown"] = [clay.look((0, 0)).get("not all shown"), clay.look((0, 0)).get("not all shown")]

    bpy.ops.object.mode_set(mode="OBJECT")
    after = points()
    after[after[:, 1] > 0.045, 1] += 0.004  # at its back, where no look so far has been
    bpy.data.objects["Root"].data.vertices.foreach_set("co", after.ravel())
    bpy.data.objects["Root"].data.update()
    told["by code"] = [clay.look()["changed"], clay.tiles[0]["axes"][2].tolist(), bpy.context.view_layer.objects.active.mode]
    hook = bpy.data.objects.new("Hook", None)
    bpy.context.scene.collection.objects.link(hook)
    bpy.data.objects["Root"].parent = hook
    clay.look()
    hook.location.x = 1  # which Blender only works out once somebody asks for it
    told["moved by code"] = [clay.look((0, 0)).get("changed")]
    hook.location.x = 0
    told["moved by code"].append(spot(clay.look((0, 0), alone=True)["picture"], clay.tiles[0]["boxes"][0], "clay"))
    bpy.data.objects.remove(hook)
    clay.look()
    bpy.data.objects["Lid"].location.x += 0.01
    bpy.data.objects["Pin"].hide_set(True)
    bpy.ops.mesh.primitive_cube_add(size=0.02, location=(0, 0, 0.1))
    bpy.context.view_layer.objects.active.name = "Cap"
    told["others"] = [clay.look()["changed"], bpy.data.objects["Cap"].select_get(), sorted(ob.name for ob in bpy.data.objects), bpy.data.objects["Lid"].visible_get(), bpy.data.objects["Pin"].visible_get()]
    bpy.data.objects["Lid"].location.x += 0.002
    told["only another"] = clay.look()["changed"]

    bpy.data.objects["Cap"].location.z += 0.003
    told["taken up after"] = hands.on("Cap").look()["changed"]
    clay = hands.on("Root")
    clay.against("start")
    told["the start"] = clay.look()["changed"]
    clay.against(file)
    told["a file"] = [clay.look()["changed"], sorted(ob.name for ob in bpy.data.objects), [library.name for library in bpy.data.libraries if "changes" in library.name]]
    told["no such version"] = [refused(clay.against, "nowhere.blend"), refused(clay.against, file, "Rood")]

    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=R)
    many = bpy.context.view_layer.objects.active
    many.name = "Many"
    many.modifiers.new("Many", "MULTIRES")
    for _ in range(2):
        bpy.ops.object.multires_subdivide(modifier="Many", mode="CATMULL_CLARK")
    many.modifiers["Many"].levels = 1
    for name in "one", "another":  # so that there can be a face set for each
        many.data.materials.append(bpy.data.materials.new(name))
    many.data.polygons[0].material_index = 1
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("Lamp", None))
    clay = hands.on("Many")
    clay.look()  # that everything else is gone
    clay.look((0, 0), at=(0, 0, 0), tall=TALL)
    for x in 0.3, 0.7:
        left, top, wide, high = clay.tiles[0]["boxes"][0]
        clay.stroke("Grab", [(left + wide * x, top + high / 2), (left + wide * x, top + high * 0.4)], 0.02, 1.0)
        told[f"multires {x}"] = [clay.look()["changed"], clay.mine(), bpy.data.objects["Many"].modifiers["Many"].levels]
        clay.look((0, 0), at=(0, 0, 0), tall=TALL)
    clay.undo(2)
    told["multires back"] = clay.look()["changed"]
    clay.look((0, 0), at=(0, 0, 0), tall=TALL)
    place, first = middle(clay), clay.mark()
    draw, paint, nothing = ("Draw", [place], 0.01), ("Face Set Paint", [place], 0.02), ("Draw", [place], 0.01, 0.0)

    def like(mark):
        return bool(hands._alike(clay.mark(), mark))

    def sets():
        there = clay.thing.data.attributes.get(".sculpt_face_set")
        return len({one.value for one in there.data}) if there else 1

    def back():
        with clay.here():
            bpy.ops.ed.undo()

    def lamp():
        bpy.data.objects["Lamp"].location.x += 1
        bpy.ops.ed.undo_push(message="a lamp")

    clay.stroke(*draw)
    clay.stroke(*paint)
    told["face sets with Multires"] = [sets()]
    for _ in range(2):
        clay.undo()
        told["face sets with Multires"] += [sets(), like(first)]
    clay.stroke(*draw)
    clay.strokes([draw, nothing])
    told["nothing to see"] = [refused(clay.undo)]
    while clay.steps:
        clay.undo()
    told["nothing to see"].append(like(first))
    told["after several at once"] = []
    for theirs in lamp, lambda: bpy.ops.sculpt.face_sets_init("EXEC_DEFAULT", True, mode="MATERIALS"):  # which somebody else does
        before = clay.steps
        clay.strokes([draw] * 3)
        after = clay.mark()
        with clay.here():
            theirs()
        now = bpy.data.objects["Lamp"].location.x, sets()
        rows = [refused(clay.undo, 2), now[1], (bpy.data.objects["Lamp"].location.x, sets()) == now]
        back()
        rows.append(like(after))
        clay.undo(2)
        rows += [clay.steps - before, like(after), like(first)]
        clay.undo()
        told["after several at once"].append([*rows, like(first)])
    clay.stroke(*draw)
    one = surface(clay)
    back()
    clay.strokes([draw] * 3)
    back()
    told["back into several"] = [refused(clay.undo), clay.steps, float(np.abs(surface(clay) - one).max())]

    with clay.here():
        bpy.ops.sculpt.face_sets_init("EXEC_DEFAULT", True, mode="MATERIALS")
    said = clay.strokes([draw, nothing, nothing])
    back()
    back()
    before = surface(clay)
    told["sets before several"] = [said, sets(), refused(clay.undo, 2), sets(), np.array_equal(surface(clay), before)]

    told["would end it with Multires"] = {brush: [refused(clay.stroke, brush, [place], 0.01), brush in hands.brushes()] for brush in ("Mask", "Paint Soft", "Smear", "Blur")}
    clay.done()

    bpy.data.objects["Many"].location.x = 500
    clay = hands.on("Many")
    clay.look((0, 0), at=(500, 0, 0), tall=TALL)
    before = surface(clay)
    clay.stroke("Draw", [middle(clay)], 0.01, 0.2)
    told["far away"] = [float(np.abs(surface(clay) - before).max()), refused(clay.undo), float(np.abs(surface(clay) - before).max())]
    clay.done()
    bpy.data.objects["Many"].location.x = 0

    told["without its levels"] = []
    for name, value in ("show_viewport", False), ("sculpt_levels", 0), ("use_sculpt_base_mesh", True):  # each of which leaves the brushes the mesh's own points
        change = bpy.data.objects["Many"].modifiers["Many"]
        usual = getattr(change, name)
        setattr(change, name, value)
        clay = hands.on("Many")
        clay.look((0, 0), at=(0, 0, 0), tall=TALL)
        first = points("Many")
        moved = clay.stroke("Draw", [middle(clay)], 0.02)["moved"]
        clay.stroke("Mask", [middle(clay)], 0.02)
        rows = [moved, max(one.value for one in clay.thing.data.attributes[".sculpt_mask"].data), clay.look()["changed"]]
        clay.undo(2)
        told["without its levels"].append([*rows, float(np.abs(points("Many") - first).max())])
        clay.done()
        setattr(bpy.data.objects["Many"].modifiers["Many"], name, usual)

    best = OUT / "best"
    best.mkdir()
    bpy.ops.wm.open_mainfile(filepath=file)
    yield
    bpy.data.objects["Lid"].location.x += 0.005
    bpy.ops.wm.save_as_mainfile(filepath=str(best / "ball-2.blend"))
    (best / "card.md").write_text("ball, question 4\n\nbest so far   changes.blend, its pictures in ball/\n", encoding="utf-8")
    clay = hands.on("Root")
    seen = clay.look((0, 0), at=(0.05, 0, 0), tall=TALL * 2)
    tile = clay.tiles[0]
    told["best so far"] = turned_out((seen["picture"], tile["before"]), (seen["picture"], tile["boxes"][0]))


def middle(clay):
    left, top, wide, high = clay.tiles[-1]["boxes"][0]  # what changed comes before what was asked for
    return left + wide / 2, top + high / 2


def others_work():
    """What belongs to somebody else in the same Blender, and what a scene can be like besides."""
    import bmesh
    import hands

    here, file = bpy.context, str(OUT / "changes.blend")
    bpy.ops.wm.open_mainfile(filepath=file)
    yield
    lid, sculpt = bpy.data.objects["Lid"], here.tool_settings.sculpt
    lid.hide_set(True)
    here.view_layer.objects.active = bpy.data.objects["Pin"]
    bpy.ops.object.mode_set(mode="EDIT")
    clay = yield from on("Root")
    clay.done()
    told["modes"] = [here.mode, here.view_layer.objects.active.name]
    with clay.here():
        bpy.ops.object.mode_set(mode="SCULPT")
        bpy.ops.brush.asset_activate(asset_library_type="ESSENTIALS", relative_asset_identifier=hands.FILE + "/Brush/Smooth")
    before = sculpt.constant_detail_resolution
    clay = hands.on("Lid")
    clay.look((0, 0))
    clay.fine(0.002)
    clay.stroke("Draw", [middle(clay)], 0.01)
    clay.done()
    told["put back"] = [lid.hide_get(), sculpt.constant_detail_resolution == before, sculpt.brush.name, here.mode]
    bpy.ops.object.mode_set(mode="OBJECT")

    clay = hands.on("Root")
    clay.look((0, 0), at=(0, 0, 0), tall=TALL)
    clay.stroke("Draw", [middle(clay)], 0.01)
    with clay.here():
        bpy.ops.ed.undo_push(message="somebody else's")
    was = points()
    told["a step of somebody else's"] = [refused(clay.undo), float(np.abs(points() - was).max()), clay.steps]
    clay.done()

    clay = hands.on("Root")
    clay.look((0, 0), at=(0, 0, 0), tall=TALL)
    clay.stroke("Draw", [middle(clay)], 0.01)
    marks = list(clay.marks)
    clay.stroke("Draw", [middle(clay)], 0.01)
    clay.marks = marks  # as if somebody else had made the second one
    clay.look()
    was = points()
    told["a stroke of somebody else's"] = [refused(clay.undo), float(np.abs(points() - was).max())]

    told["wrong name"] = [refused(clay.look, (0, 0), "nobody"), refused(clay.look)]
    drawn("theirs.png", 40, 40)
    told["their picture"] = [refused(clay.look, str(OUT / "theirs.png"), (0, 0)), refused(clay.look, over=-1)]
    clay.look()
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.shade_smooth()
    told["only shaded"] = [clay.look()["changed"], "before" in clay.tiles[0], clay.tiles[0]["tall"]]
    clay.thing.data.polygons[0].flip()
    told["turned round"] = clay.look()["changed"]
    clay.thing.data.polygons[0].use_smooth = False
    bpy.data.objects["Pin"].location.z += 0.01
    told["shaded and moved"] = clay.look()["changed"]
    mesh = bmesh.new()
    mesh.from_mesh(clay.thing.data)
    bmesh.ops.delete(mesh, geom=[point for point in mesh.verts if point.co.z > 0.03], context="VERTS")
    mesh.to_mesh(clay.thing.data)
    mesh.free()
    told["cut off"] = clay.look()["changed"]
    line = bpy.data.curves.new("Wire", "CURVE")
    line.dimensions, line.bevel_depth = "3D", 0.004
    line.splines.new("POLY").points.add(1)
    line.splines[0].points[0].co, line.splines[0].points[1].co = (-0.05, -0.08, 0, 1), (0.05, -0.08, 0, 1)
    here.scene.collection.objects.link(bpy.data.objects.new("Wire", line))
    told["a wire"] = [clay.look()["changed"]]
    clay = hands.on("Root")
    clay.look((0, 0), at=(0, 0, 0), tall=TALL)
    told["a wire"].append(refused(clay.stroke, "Draw", [middle(clay)], 0.01))
    bpy.data.objects["Wire"].location.z += 0.02
    told["a wire"].append(clay.look()["changed"])
    clay.done()
    bpy.data.objects["Pin"].scale.z = 2
    lid = bpy.data.objects["Lid"]
    lid.hide_set(False)
    lid.parent = bpy.data.objects["Pin"]
    told["pulled by its parent"] = refused(hands.on, "Lid")

    bpy.ops.wm.open_mainfile(filepath=file)
    yield
    here.scene.unit_settings.scale_length = 0.01  # the same things, counted in centimetres
    for ob in bpy.data.objects:
        ob.scale, ob.location = ob.scale * 100, ob.location * 100
    clay = hands.on("Root")
    clay.against(file)
    seen = clay.look()
    told["in centimetres"] = seen["changed"]
    kept = Path(seen["picture"])
    was = kept.read_bytes()
    hands.forget()
    clay = hands.on("Root")
    told["kept"] = [clay.look()["picture"] != str(kept), kept.read_bytes() == was]
    # The same file, once more with its things in a second scene that counts in something else.
    twice = str(OUT / "twice.blend")
    bpy.ops.wm.open_mainfile(filepath=file)
    yield
    other = bpy.data.scenes.new("Other")
    other.unit_settings.scale_length = 0.001
    other.collection.objects.link(bpy.data.objects["Root"])
    bpy.ops.wm.save_as_mainfile(filepath=twice)
    bpy.ops.wm.open_mainfile(filepath=file)
    yield
    clay = hands.on("Root")
    clay.against(twice)
    told["in two scenes"] = [clay.look()["changed"]]
    here.scene.unit_settings.scale_length = 0.01
    told["in two scenes"].append(refused(clay.against, twice))
    clay.done()
    here.scene.unit_settings.scale_length = 0.01
    for ob in bpy.data.objects:
        ob.scale, ob.location = ob.scale * 100, ob.location * 100
    for ob in bpy.data.objects:
        ob.scale, ob.location = ob.scale * 1000, ob.location * 1000
    clay = hands.on("Root")
    clay.look((0, 0), at=(0, 0, 0), tall=TALL * 1e5)
    told["very large"] = float(np.isfinite(deep := clay.deep()).mean() * deep.shape[1] / deep.shape[0])

    bpy.ops.wm.read_homefile(use_empty=True)
    yield
    ball()
    with bpy.data.libraries.load(file, link=True) as (there, own):
        own.objects = ["Pin"]
    here.scene.collection.objects.link(own.objects[0])
    clay = hands.on("Root")
    clay.against(file)
    clay.look()
    told["linked"] = [[ob.name for ob in bpy.data.objects if ob.library], sum("changes" in library.name for library in bpy.data.libraries)]
    hands.forget()
    told["forgotten"] = [here.mode, dict(hands.HELD), dict(hands.SEEN)]


def uneven(clay, box):
    """How much red and blue differ about the middle of a view that shows what stands out."""
    left, top, wide, high = clay.tiles[-1]["boxes"][box]
    image = bpy.data.images.load(clay.shown)
    across, down = image.size
    rows = np.array(image.pixels[:]).reshape(down, across, 4)[::-1][top + high // 3 : top + 2 * high // 3, left + wide // 3 : left + 2 * wide // 3]
    return float((rows[..., 0] - rows[..., 2]).std())


def near_and_far():
    """Two references at once, one of them taken from so near that what lies in front looks far too large in it."""
    import hands

    bpy.ops.wm.read_homefile(use_empty=True)
    yield
    ball()
    (OUT / "near").mkdir()
    drawn("near/near.png", 400, 300)
    drawn("near/far.png", 400, 300)
    seen = dict(crop=[0, 0, 400, 300], rotation=[(-1, 0, 0), (0, 0, -1), (0, -1, 0)])
    near, far = (dict(seen, art=str(OUT / "near" / f"{name}.png"), shift=[0, 0, away], focal_px=2000 * away) for name, away in (("near", 0.15), ("far", 2)))
    (OUT / "near" / "measured.json").write_text(json.dumps(dict(views=dict(near=near, far=far), points={})), encoding="utf-8")
    clay = hands.on("Root")
    clay.like(str(OUT / "near" / "measured.json"))
    seen = clay.look("near", "far", relief=False)
    told["near and far"] = [[len(tile["boxes"]) for tile in clay.tiles], seen.get("not laid over")]
    clay.look("far")
    clay.stroke("Draw", [middle(clay)], 0.01)
    seen = clay.look(over=0.4)
    told["over a white one"] = [framed(seen["picture"], clay.tiles[0]["reference"]), dark(seen["picture"], clay.tiles[0]["boxes"][-1])]


def surface(clay):
    """The sculpted points in the object's own coordinates, even far from the origin."""
    with clay.settled():
        mesh = clay.thing.evaluated_get(clay.graph()).data
        out = np.empty(len(mesh.vertices) * 3, np.float32)
        mesh.vertices.foreach_get("co", out)
        return out.reshape(-1, 3)


def branches(clay, kind):
    """Where a stroke is missing in Blender's row, it mustn't be counted on to keep somebody else's step out of reach."""
    def lamp():
        return bpy.data.objects["Lamp"].location.x

    def move():
        with clay.here():
            bpy.data.objects["Lamp"].location.x += 1
            bpy.ops.ed.undo_push(message="a lamp")
        return lamp()

    def kept(times):
        before = surface(clay)
        return [refused(clay.undo, times), lamp(), np.array_equal(surface(clay), before)]

    place = middle(clay)
    draw = "Draw", [place], 0.01
    if kind != "a key":
        clay.stroke(*draw)
        clay.stroke(*draw, 0.0)
        with clay.here():
            bpy.ops.ed.undo()
        told[f"empty then lamp {kind}"] = [move(), *kept(2)]
    if kind != "plain":
        left, top, _, _ = clay.tiles[-1]["boxes"][0]
        miss = "Draw", [(left + 2, top + 2)], 0.01
        clay.stroke(*draw)
        said = refused(clay.stroke, *miss)
        told[f"miss then lamp {kind}"] = [move(), *kept(2), said]
        if kind == "Multires":
            there, before = move(), surface(clay)
            said = clay.strokes([draw, miss, draw])
            told["lamp then miss"] = [there, *kept(3), said[1], said[0], said[2]]
            told["only the hits"] = [refused(clay.undo, 2), lamp() == there, float(np.abs(surface(clay) - before).max())]


def kinds():
    """Whatever the clay is like, a stroke is in every picture of it right after it was made, also in the one that shows what stands out, and undo takes back just that."""
    import hands

    told["follows"] = {}
    for kind in "plain", "finer", "a key", "bent", "Multires":
        bpy.ops.wm.read_homefile(use_empty=True)
        yield
        if kind == "Multires":  # which wants few faces to begin with, and with many Blender takes long to leave sculpt mode
            bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=R)
            bpy.context.view_layer.objects.active.name = "Root"
        else:
            ball()
        root = bpy.data.objects["Root"]
        if kind == "a key":
            root.shape_key_add(name="Basis")
            root.shape_key_add(name="Smile").value = 1
            root.active_shape_key_index = 1
        elif kind == "bent":
            root.modifiers.new("Bent", "SIMPLE_DEFORM").angle = 0.01
        elif kind == "Multires":
            root.modifiers.new("Many", "MULTIRES")
            for _ in range(2):
                bpy.ops.object.multires_subdivide(modifier="Many", mode="CATMULL_CLARK")
        if kind in ("plain", "a key", "Multires"):
            bpy.context.scene.collection.objects.link(bpy.data.objects.new("Lamp", None))
        clay, rows = hands.on("Root"), []
        if kind == "finer":
            clay.fine(0.0008)

        def look():
            clay.shown = clay.look((0, 0), at=(0, 0, 0), tall=TALL, relief=True)["picture"]
            rows.append(uneven(clay, 1))

        look()
        clay.strokes([("Draw", [middle(clay)], 0.012, 1.0), ("Draw", [middle(clay)], 0.006, 1.0)])
        look()
        clay.undo()  # one after the other, although they were made at once
        clay.undo()
        look()
        told["follows"][kind] = [*rows, clay.steps]
        if kind in ("plain", "a key", "Multires"):
            branches(clay, kind)


def rows():
    """What Blender keeps of all that was done in it is one row for everybody, so undo has to know its own steps in that."""
    import hands

    def moved(x):
        """Somebody moves the lamp, and Blender notes that."""
        bpy.data.objects["Lamp"].location.x = x
        with clay.here():
            bpy.ops.ed.undo_push(message="a lamp")

    def lamp():
        return bpy.data.objects["Lamp"].location.x

    bpy.ops.wm.read_homefile(use_empty=True)
    yield
    ball()
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("Lamp", bpy.data.lights.new("Lamp", "POINT")))
    for name in "one", "another":
        bpy.data.objects["Root"].data.materials.append(bpy.data.materials.new(name))
    clay = yield from on("Root")
    clay.look((0, 0), at=(0, 0, 0), tall=TALL)
    place, first = middle(clay), points()
    clay.stroke("Mask", [place], 0.02)
    mask = lambda: max((one.value for one in clay.thing.data.attributes[".sculpt_mask"].data), default=0) if ".sculpt_mask" in clay.thing.data.attributes else 0  # noqa: E731
    told["a mask"] = [mask()]
    clay.undo()
    told["a mask"] += [mask(), clay.steps]

    told["would end it"] = [refused(clay.stroke, brush, [place], 0.01) for brush in ("Erase Multires Displacement", "Smear Multires Displacement")]
    clay.stroke("Draw", [place], 0.01)
    second = points()
    clay.stroke("Draw", [place], 0.01, 0.0)  # which changes nothing
    clay.stroke("Draw", [place], 0.01)
    clay.undo(2)
    told["nothing between"] = [float(np.abs(points() - second).max()), clay.steps]
    clay.stroke("Draw", [place], 0.01, 0.0)
    moved(1.0)
    told["nothing and a lamp"] = [lamp(), clay.steps, refused(clay.undo), lamp(), float(np.abs(points() - second).max())]
    with clay.here():
        bpy.ops.ed.undo()  # as it said, though that leaves the lamp where it is when strokes came before it
    clay.undo(2)
    told["nothing and a lamp"] += [float(np.abs(points() - first).max()), clay.steps]
    told["gone back by hand"] = []
    for strong in 0.0, 0.5:  # over a stroke that changed nothing, and over one that did
        clay.stroke("Draw", [place], 0.01)
        clay.stroke("Draw", [place], 0.01, strong)
        with clay.here():
            bpy.ops.ed.undo()
        clay.undo()
        told["gone back by hand"].append([float(np.abs(points() - first).max()), clay.steps])

    clay.stroke("Draw", [place], 0.01)
    before = points()
    clay.thing.data.polygons[0].material_index = 1  # no step of its own, but going back to the beginning would take it away
    clay.thing.data.update()
    told["a material"] = [refused(clay.undo), clay.thing.data.polygons[0].material_index, np.array_equal(points(), before)]

    clay.stroke("Draw", [place], 0.01)
    point = clay.thing.data.vertices[7]
    point.co = point.co.zyx  # as many points, and all sums over them are what they were
    swapped = points()
    told["two swapped"] = [refused(clay.undo), float(np.abs(points() - swapped).max())]

    told["a new stroke"] = []
    for by_hand in True, False:
        clay.stroke("Draw", [place], 0.01)
        if by_hand:
            clay.stroke("Draw", [place], 0.01, 1.0)
            with clay.here():
                bpy.ops.ed.undo()
        else:
            clay.thing.data.vertices[7].co.x += 0.003
            clay.thing.data.update()
        before = points()
        moved = clay.stroke("Draw", [place], 0.01, 0.6)["moved"]
        far = float(np.linalg.norm(points() - before, axis=1).max())
        told["a new stroke"].append([moved, far, refused(clay.undo), np.array_equal(points(), before)])
    clay.done()

    bpy.ops.mesh.primitive_grid_add(x_subdivisions=60, y_subdivisions=60, size=0.1, location=(0, -0.1, 0), rotation=(np.pi / 2, 0, 0))
    sheet = bpy.context.view_layer.objects.active
    sheet.name = "Sheet"
    clay = hands.on("Sheet")
    clay.look((0, 0), at=(0, -0.1, 0), tall=TALL)
    clay.stroke("Draw", [middle(clay)], 0.02)
    there = np.empty(len(sheet.data.vertices) * 3, np.float32)
    sheet.data.vertices.foreach_get("co", there)
    sheet.data.vertices.foreach_set("co", there.reshape(-1, 3)[::-1].ravel())  # it looks the same, with every point where another one was and every face where there was one
    told["in another order"] = refused(clay.undo)
    clay.done()
    bpy.data.objects.remove(sheet)

    clay = hands.on("Root")
    told["deleted"] = clay.look((0, 0), at=(0, 0, 0), tall=TALL)["changed"]
    many, place = [len(points())], middle(clay)
    clay.fine(0.0006)
    clay.stroke("Draw", [place], 0.01)
    told["would end it"].append(refused(clay.stroke, "Paint Soft", [place], 0.01))
    many.append(len(clay.points))
    clay.fine(None)
    many.append(len(points()))
    clay.stroke("Draw", [place], 0.01)
    told["finer and back"] = [many]
    for _ in range(4):
        clay.undo()
        told["finer and back"].append([len(clay.points), clay.finer(), clay.steps])


def sheet(*squares):
    """A mesh of these squares, each as the places of its corners."""
    mesh = bpy.data.meshes.new("Sheet")
    mesh.from_pydata([corner for square in squares for corner in square], [], [tuple(range(4 * i, 4 * i + 4)) for i in range(len(squares))])
    return mesh


def blocks():
    """Things with so few points that the next one is as far away as the whole is large."""
    import hands

    bpy.ops.wm.read_homefile(use_empty=True)
    yield
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.2, depth=0.1, location=(0, -0.55, 0), rotation=(np.pi / 2, 0, 0))
    lid = bpy.context.object
    bpy.ops.mesh.primitive_cube_add(size=1)
    box = bpy.context.object
    square = lambda x: [(x, -1, 0), (x + 0.2, -1, 0), (x + 0.2, -1, 0.2), (x, -1, 0.2)]  # noqa: E731
    apart = bpy.data.objects.new("Apart", sheet(square(-2), square(2)))
    bpy.context.scene.collection.objects.link(apart)
    clay = hands.on(box.name)
    clay.look((0, 0))
    told["few points"] = []
    for change in (lambda: setattr(box.location, "z", 0.2), lambda: setattr(box.data.vertices[0].co, "x", -0.8), lambda: lid.hide_set(True), lambda: lid.hide_set(False),
                   lambda: apart.hide_set(True), lambda: apart.hide_set(False), lambda: setattr(box.data.polygons[2], "use_smooth", True), lambda: setattr(apart, "data", sheet(square(-2), square(2), square(2)))):
        change()
        box.data.update()
        clay.look()
        told["few points"].append([clay.tiles[0]["tall"], clay.tiles[0]["middle"].tolist()])


def windows():
    """Two windows with a scene each: what's sculpted is in the one that isn't in front."""
    import hands

    bpy.ops.wm.read_homefile(use_empty=True)
    yield
    first, own = bpy.context.window_manager.windows[0], bpy.context.scene
    with bpy.context.temp_override(window=first):
        bpy.ops.wm.window_new_main()
    yield
    second, other = bpy.context.window_manager.windows[1], bpy.data.scenes.new("Other")
    second.scene = other
    for area in first.screen.areas:
        if area.type == "VIEW_3D":
            area.type = "TEXT_EDITOR"
    ball()
    root = bpy.data.objects["Root"]
    own.collection.objects.unlink(root)
    lid, layer = bpy.data.objects.new("Lid", root.data.copy()), other.view_layers[0]
    for ob in root, lid:
        other.collection.objects.link(ob)
    lid.location.x = 0.2
    yield
    root.hide_set(True, view_layer=layer)
    lid.select_set(True, view_layer=layer)
    layer.objects.active = lid
    unused, theirs = other.tool_settings.sculpt is None, own.tool_settings.sculpt.constant_detail_resolution
    clay = hands.on("Root")
    first = other.tool_settings.sculpt.constant_detail_resolution
    clay.look((0, 0), at=(0, 0, 0), tall=TALL)
    clay.fine(0.0008)
    during = [scene.tool_settings.sculpt.constant_detail_resolution for scene in (own, other)]
    did = clay.stroke("Draw", [middle(clay)], 0.01)
    clay.kept = *clay.kept[:3], ("ESSENTIALS", "", hands.FILE + "/Brush/Nobody's")
    with contextlib.redirect_stdout(io.StringIO()) as printed:
        clay.done()
    after = [scene.tool_settings.sculpt.constant_detail_resolution for scene in (own, other)]
    told["another window"] = [bpy.context.scene == own and unused, did["moved"], during[0] == theirs, abs(during[1] * 0.0008 - 1) < 1e-4, after == [theirs, first], printed.getvalue()]
    told["picked in another window"] = [root.hide_get(view_layer=layer), root.select_get(view_layer=layer), lid.select_get(view_layer=layer), layer.objects.active.name]


def refused(what, *args, **how):
    try:
        what(*args, **how)
    except (ValueError, RuntimeError) as error:
        return str(error)
    return None


def work():
    import hands

    screen = bpy.context.window_manager.windows[0].screen
    area = max((a for a in screen.areas if a.type == "VIEW_3D"), key=lambda a: a.width * a.height)
    space = area.spaces.active
    shown = lambda: [space.show_region_header, space.show_region_ui, space.overlay.show_overlays, space.shading.type, space.shading.light]  # noqa: E731
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    ball()
    told["shown"] = shown()
    told["no mesh"] = refused(hands.on, "Rood")
    clay = hands.on("Root")
    told["same again"] = hands.on("Root") is clay
    told["before a look"] = refused(clay.stroke, "Draw", [(10, 10)], 0.01)

    def front(name, *views, **more):
        seen = clay.look(str(OUT / name), *(views or [(0, 0)]), at=(0, 0, 0), tall=TALL, **more)
        left, top, wide, high = clay.tiles[-max(1, len(views))]["boxes"][0]  # what changed comes before what was asked for
        # Where on a picture a place lies that the camera sees straight on, x to its right and z up.
        return seen, lambda x, z: (left + wide / 2 + x * high / TALL - 0.5, top + high / 2 - z * high / TALL - 0.5)

    seen, pixel = front("ball.png", (0, 0), (90, 0), (0, 90))
    told["look"] = seen
    before = points()
    did = clay.stroke("Draw", [pixel(0.02, 0.015)], 0.01)
    where, far = changed(before)
    told["dab"] = dict(did, middle=np.average(where, axis=0, weights=far).tolist(), reach=float(np.linalg.norm(where - where[far.argmax()], axis=1).max()), far=float(far.max()))
    clay.undo()
    told["undone"] = float(np.abs(points() - before).max())
    told["too many"] = refused(clay.undo, 1)

    told["spacing"] = {}
    for apart in 5, 10, 40:
        clay.stroke("Draw", [pixel(-0.015, 0), pixel(0.015, 0)], 0.008, 0.5, spacing=apart)
        told["spacing"][apart] = float(changed(before)[1].max())
        clay.undo()

    told["several"] = clay.strokes([("Draw", [pixel(0, 0.02)], 0.01), ("Draw", [pixel(0.056, 0.056)], 0.006), ("Smooth", [pixel(0, 0.02)], 0.01, 1.0), ("Draw", [pixel(0, -0.02)], 0.01, 0.6, {"invert": True})])
    where, _ = changed(before)
    told["several reach"] = [bool((where[:, 2] > 0.01).any()), bool((where[:, 2] < -0.01).any())]
    low = points()[(np.abs(before[:, 0]) < 0.003) & (np.abs(before[:, 2] + 0.02) < 0.003) & (before[:, 1] < 0)]
    told["inverted"] = float(np.linalg.norm(low, axis=1).min())
    clay.undo(3)

    told["edge"] = clay.stroke("Grab", [pixel(0.0502, 0), pixel(0.044, 0)], 0.02, 1.0)["moved"]
    clay.undo()
    told["past the edge"] = {}
    for brush in ("Grab", "Snake Hook"):
        told["past the edge"][brush] = clay.stroke(brush, [pixel(0.04, 0), pixel(0.058, 0)], 0.02, 1.0)["moved"]
        clay.undo()
    mask = clay.thing.data.attributes.new(".sculpt_mask", "FLOAT", "POINT")
    mask.data.foreach_set("value", np.ones(len(mask.data), np.float32))
    told["masked"] = clay.stroke("Grab", [pixel(0, 0), pixel(0.02, 0)], 0.02, 1.0)
    clay.undo()
    told["mask kept"] = max(one.value for one in clay.thing.data.attributes[".sculpt_mask"].data)
    clay.thing.data.attributes.remove(clay.thing.data.attributes[".sculpt_mask"])
    told["weak"] = clay.stroke("Grab", [pixel(0, 0), pixel(0.02, 0)], 0.02, 0.2)
    clay.undo()
    clay.mirror = "X"
    clay.stroke("Draw", [pixel(0.02, 0)], 0.01)
    where, _ = changed(before)
    told["mirrored"] = [int((where[:, 0] > 0).sum()), int((where[:, 0] < 0).sum())]
    clay.mirror = ""
    clay.undo()

    clay.fine(0.0004)
    told["fine"] = [clay.stroke("Draw", [pixel(0, 0), pixel(0.005, 0)], 0.01)["moved"], len(clay.points), len(before)]
    clay.undo()
    clay.fine(None)
    told["fine undone"] = len(points())

    def pushed():
        points_ = points()
        points_[0] += 0.001
        bpy.data.objects["Root"].data.vertices.foreach_set("co", points_.ravel())

    clay.stroke("Draw", [pixel(0, 0)], 0.01)
    pushed()
    told["somebody else's"] = refused(clay.undo)
    told["undo nothing"] = refused(clay.undo, -1)

    told["two views"] = refused(clay.stroke, "Draw", [pixel(0, 0), tuple(edge + 50 for edge in clay.tiles[1]["boxes"][0][:2])], 0.01)
    told["no brush"] = refused(clay.stroke, "Clay Stripes", [pixel(0, 0)], 0.01)
    with clay.here():
        bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.mesh.primitive_cube_add(size=0.02, location=(0, -0.08, 0))
        bpy.context.view_layer.objects.active.name = "Lid"
    old, root = clay, points()
    told["scaled"] = None
    bpy.data.objects["Lid"].scale = 1, 1, 2
    told["scaled"] = refused(hands.on, "Lid")
    bpy.data.objects["Lid"].scale = 1, 1, 1
    bpy.data.objects["Lid"].data.use_mirror_x = True
    hands.on("Lid").look(str(OUT / "other.png"), (0, 0), at=(0, -0.09, 0), tall=0.05)
    left, top, wide, high = hands.on("Lid").tiles[0]["boxes"][0]
    told["not the one"] = [refused(old.stroke, "Draw", [pixel(0, 0)], 0.01), refused(old.undo), refused(old.look, str(OUT / "old.png")), refused(old.fine, 0.001)]
    told["large faces"] = hands.on("Lid").stroke("Draw", [(left + wide / 2, top + high / 2)], 0.018)["landed"]
    clay = hands.on("Root")
    told["left alone"] = [float(np.abs(points() - root).max()), bpy.data.objects["Lid"].data.use_mirror_x, bpy.data.objects["Lid"].mode]
    seen, pixel = front("lid.png")
    told["in front"] = refused(clay.stroke, "Draw", [pixel(0, 0)], 0.01)
    told["beside it"] = clay.stroke("Draw", [pixel(0.03, 0)], 0.01)["moved"]
    bpy.data.objects.remove(bpy.data.objects["Lid"])

    for name, turned in ("right", 80), ("left", -80):
        clay.light(turned)
        front(f"{name}.png", alone=True)
        image = bpy.data.images.load(str(OUT / f"{name}.png"))
        wide, high = image.size
        dots = np.array(image.pixels[:]).reshape(high, wide, 4)[high // 2, :, 1]
        told[f"light {name}"] = [float(dots[int(wide / 2 + s * 0.03 * high / TALL)]) for s in (-1, 1)]
    clay.light()
    beside(clay)
    bone, root = bpy.data.objects.new("Bone", bpy.data.meshes.new("bone")), bpy.data.objects["Root"]
    bone.data.from_pydata([(x, y, z) for x in (-0.01, 0.01) for y in (-0.01, 0.01) for z in (-0.01, 0.01)], [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    under = bpy.data.collections.new("Under")
    bpy.context.scene.collection.children.link(under)
    under.objects.link(bone)
    bpy.context.view_layer.layer_collection.children["Under"].exclude = True
    before = tuple(root.color)
    told["inside"] = [clay.look(str(OUT / "in.png"), (0, 0)).get("hidden inside it"), clay.look(str(OUT / "in.png"), (0, 0), inside=True)["inside"]]
    told["inside"] += [spot("in.png", clay.tiles[0]["boxes"][i], "blue") for i in (1, 0)]
    told["inside"] += [[one.name for one in bone.users_collection], tuple(root.color) == before, root.mode, refused(clay.look, str(OUT / "in.png"), inside="Bonne")]
    bone.scale = 9, 9, 9
    bpy.context.view_layer.layer_collection.children["Under"].exclude = False
    bpy.context.view_layer.update()
    bone.hide_set(True)
    small = bpy.data.objects.new("Pin", bone.data)
    under.objects.link(small)
    small.hide_set(True)
    told["much larger"] = clay.look(str(OUT / "in.png"), (0, 0), inside=True)
    bpy.data.objects.remove(bone)
    bpy.data.objects.remove(small)
    clay.done()
    told["after"], told["mode"] = shown(), bpy.context.view_layer.objects.active.mode

    file = str(OUT / "ball.blend")
    bpy.ops.wm.save_as_mainfile(filepath=file)
    bpy.ops.wm.open_mainfile(filepath=file)
    clay = hands.on("Root")
    (OUT / "card.md").write_text("root of a tree   question 4, parts\n\nto do now   its ends\n", encoding="utf-8")
    told["card"] = [clay.look(str(OUT / "card.png"), (0, 0)).get("card") for _ in range(2)]
    (OUT / "card.md").write_text("root of a tree   question 5, joining\n", encoding="utf-8")
    seen, pixel = front("again.png")
    told["next card"] = seen["card"]
    (OUT / "ear.md").write_text("ear, question 3\n", encoding="utf-8")
    told["named card"] = hands.on("Root", card=str(OUT / "ear.md")).look(str(OUT / "card.png"), (0, 0))["card"]
    told["found again"] = seen["beside"]
    told["opened again"] = clay.stroke("Draw", [pixel(0, 0)], 0.01)["moved"]
    masked = lambda: sum(one.value for one in clay.thing.data.attributes[".sculpt_mask"].data) if ".sculpt_mask" in clay.thing.data.attributes else 0  # noqa: E731
    before = masked()
    told["too early"] = [refused(clay.stroke, "Mask", [pixel(0, 0)], 0.01), clay.steps, masked() != before]
    told["unseen"] = [clay.look(str(OUT / "seen.png"), *views)["next"] for views in ([(0, 0), (90, 0)], [(180, 0), (-90, 10)], [(0, 90), (0, -90)])]


def closer():
    """Where a look goes, which brush a stroke takes and what's refused, wherever any of that went wrong without a word."""
    import hands

    bpy.ops.wm.read_homefile(use_empty=True)
    yield
    ball()
    clay = yield from on("Root")
    clay.look((0, 0), at=(0, 0, 0), tall=TALL)
    place = middle(clay)
    clay.stroke("Draw", [place], 0.01)
    bpy.data.brushes.new("Draw.001", mode="SCULPT").asset_mark()
    for _ in range(200):  # Blender only sees that one once no code runs
        yield
        with clay.here():
            bpy.ops.brush.asset_activate(asset_library_type="LOCAL", relative_asset_identifier="Brush/Draw.001")
        if clay.asset()[0] == "LOCAL":
            break
    told["a brush of the same name"] = [clay.asset()[0], clay.stroke("Draw", [place], 0.01)["moved"], clay.asset()[0]]
    clay.fine(0.0008)
    kind = "sculpt_brush_type" if bpy.app.version >= (5, 0) else "sculpt_tool"
    shared, clay.mirror = lambda: [*(getattr(clay.shared(), name) for name in hands.SHARED), clay.thing.data.use_mirror_x], "X"
    before = shared()
    told["not with fine()"] = [refused(clay.stroke, "Draw", [place], 0.01, **{kind: "PAINT"}), refused(clay.stroke, "Face Set Paint", [place], 0.02)]
    told["settings of a refused one"] = [before, shared()]
    clay.mirror = ""
    told["not with fine()"].append(clay.stroke("Draw", [place], 0.01)["moved"])
    clay.fine(None)
    clay.look()
    clay.done()

    for name, x in ("Left", -0.3), ("Right", 0.3):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.01, location=(x, 0, 0))
        bpy.context.view_layer.objects.active.name = name
    clay = hands.on("Root")
    told["two at once"] = []
    for _ in range(2):
        said = clay.look().get("not in this picture", "")
        first = clay.tiles[0]["middle"]
        again = eval(said.partition("To see Right: ")[2] or "clay.look()", {"clay": clay})  # as it says
        told["two at once"].append([said, float(first[0]), float(clay.tiles[0]["middle"][0]), again.get("not in this picture")])
        for name in "Left", "Right":
            bpy.data.objects[name].location.z += 0.01
    pair = bpy.data.objects.new("Pair", bpy.data.objects["Left"].data)  # one on either side of it
    pair.location, copies = (-0.5, 0, 0.02), pair.modifiers.new("Copies", "ARRAY")
    copies.use_relative_offset, copies.use_constant_offset, copies.constant_offset_displace = False, True, (0.4, 0, 0)
    bpy.context.scene.collection.objects.link(pair)
    clay.look()
    bpy.data.objects["Left"].location.z += 0.01
    pair.location.z += 0.009
    told["on both sides"] = clay.look().get("not in this picture")
    bpy.data.objects.remove(pair)
    clay.done()

    left = bpy.context.view_layer.objects.active = bpy.data.objects["Left"]
    bpy.ops.object.mode_set(mode="EDIT")
    clay = hands.on("Root")
    clay.look()
    for name in "Left", "Right":
        bpy.data.objects[name].hide_set(True)
    seen = clay.look()
    told["hidden meanwhile"] = [seen["changed"], seen.get("not in this picture")]
    nothing, told["scaled to nothing"] = bpy.data.objects.new("Nothing", left.data), []
    bpy.context.scene.collection.objects.link(nothing)
    for scale, x in (0, 0), (0, 1), (1, 1), (0, 1):
        nothing.scale, nothing.location.x = [scale] * 3, x
        told["scaled to nothing"].append(clay.look().get("changed"))
    with contextlib.redirect_stdout(io.StringIO()) as printed:
        hands.forget()
    told["hidden meanwhile"].append(printed.getvalue())

    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=R)
    thing = bpy.context.view_layer.objects.active
    many, copies = thing.modifiers.new("Many", "MULTIRES"), thing.modifiers.new("Copies", "ARRAY")
    bpy.ops.object.multires_subdivide(modifier="Many", mode="CATMULL_CLARK")
    copies.count, copies.use_relative_offset, copies.use_constant_offset, copies.constant_offset_displace = 3, False, True, (0.15, 0, 0)
    told["with copies beside it"] = []
    for shown in True, False:
        many.show_viewport = shown
        clay = hands.on(thing.name)
        clay.look((0, 0))
        tile = clay.tiles[-1]
        told["with copies beside it"].append([refused(clay.fine, 0.001), float(tile["middle"][0]), tile["tall"] * tile["boxes"][0][2] / tile["boxes"][0][3]])
        clay.done()

    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1))
    board = bpy.context.view_layer.objects.active
    board.name, board.scale = "Board", (1, 0.02, 0.1)
    bpy.ops.object.transform_apply(location=False, rotation=False)
    shelf = bpy.data.objects.new("Shelf", board.data)
    shelf.location = 0, 0, 9
    bpy.context.scene.collection.objects.link(shelf)
    window = bpy.context.window_manager.windows[0]
    for _ in range(2):
        for area in [area for area in window.screen.areas if area.type == "VIEW_3D"]:
            with bpy.context.temp_override(window=window, area=area):
                bpy.ops.screen.area_split(direction="VERTICAL", factor=0.5)
        yield
    clay = hands.on("Board")
    clay.look()
    board.location.y += 0.1
    shelf.location.y += 0.09
    said, region = clay.look().get("not in this picture", ""), clay.window()[2]
    shows = lambda: [tile["tall"] * tile["boxes"][0][2] / tile["boxes"][0][3] for tile in clay.tiles]  # noqa: E731
    told["higher than wide"] = [region.height / region.width, shows()]
    eval(said.partition("To see Shelf: ")[2] or "clay.look()", {"clay": clay})
    told["higher than wide"] += [said, shows()]
    clay.done = lambda: 1 / 0
    with contextlib.redirect_stdout(io.StringIO()) as printed:
        hands.forget()
    told["not put down"] = [printed.getvalue(), dict(hands.HELD)]


def everything():
    work()
    yield
    yield from changes()
    yield
    yield from others_work()
    yield
    yield from near_and_far()
    yield
    yield from kinds()
    yield
    yield from rows()
    yield
    yield from blocks()
    yield
    yield from windows()
    yield
    yield from closer()


STEPS = everything()


def once():
    """One step at a time, because right after a file was opened Blender has no window to work in."""
    try:
        next(STEPS)
        return 0.5
    except StopIteration:
        pass
    except Exception:
        told["error"] = traceback.format_exc()
    (OUT / "told.json").write_text(json.dumps(told, default=str), encoding="utf-8")  # str: or else something in it that can't be written would leave Blender standing there
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(once, first_interval=1.0, persistent=True)
