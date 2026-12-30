"""Hands and eyes in an open Blender: photograph the 3D view, and work on what's in the picture with the real sculpt brushes.

It runs inside the open Blender, through whatever lets you run Python there, and stays loaded between two calls:

  import sys; sys.path.insert(0, "THE FOLDER THIS FILE IS IN")
  import hands
  clay = hands.on("Root")                                      what you'll sculpt, dense enough to hold the form. Its card is card.md
                                                               beside the open file, or else you name it: hands.on("Root", card="/work/cards/root.md")
  clay.look("/work/01.png", (0, 0), (90, 0), (35, 25), (0, 90))     from the front, its left, in between and above
  clay.stroke("Grab", [(420, 310), (455, 300)], .02)           from place to place in that picture, with a brush 2 cm wide
  clay.strokes([("Clay Strips", [(610, 220), (640, 250), (655, 290)], .008, .4),         several at once, each as brush, places,
                ("Smooth", [(300, 210)], .01), ("Draw", [(1410, 95)], .006, .3, {"invert": True})])      width, strength and settings
  clay.look("/work/02.png")                                    the same views again, with what the strokes did

A picture holds all the views you name, each as (degrees round from the front toward +X, degrees up). Places are pixels
of the last picture from its top left corner, all of a stroke in one of its views. After strokes take a new one, because
the old one shows what isn't there any more.

Every view has the clay twice: in a soft light, and red where it stands out from what's around it and blue where it lies
back, which also shows ridges and dents that a light hides, or that are too broad and shallow for any. A stroke can go into
either. Left of them lies what it should look like, wherever there's a reference from about that
side: the same place, equally large. The answer says which one that is and how far it was taken from another direction, or
that there's none from there. The clay is drawn without perspective, so in a picture taken from very near the ends differ.
look.py --over sees the clay through that very lens. What a look leaves open stands on top of its picture, with the call that would show it. It's there for you to weigh.

What sight.py measured is found by itself if it lies with the open file. Whatever else you have, you say:

  clay.like("/work/measured.json")                             another file from sight.py
  clay.like("ear.jpg", (90, 0), at=(.07, 0, .11), tall=.08)    a picture from its left, with that place in the middle and
                                                               8 cm of it from top to bottom. Leave out at and tall where
                                                               it shows the whole thing on a plain background
  clay.like("ear", over=False)                                 a drawing that's right for forms and not for places, so the clay never lies over it
  clay.look("/work/03.png", "front", "ear")                    from just where these were taken
  clay.look(FILE, "front", over=.7)                            the clay on top of its reference in one more picture, see-through and with
                                                               its own lines in blue. One or two views have it anyway, .4 strong
  clay.look(FILE, "front", inside=True)                        what lies hidden inside it, such as bones, in colours through see-through clay. inside="Skull" for one
  clay.look(FILE, alone=True)                                  only the clay, once, to see quickly whether a stroke went right

  clay.look(FILE, *views, at=(x, y, z), tall=.05)              that place, five centimetres of it from top to bottom
  clay.stroke(BRUSH, places, wide, strength=None, invert=False, press=1, **settings)
                    strength: the brush's own unless you say. press: how hard along the way, such as (0, 1, 0) for a stroke
                    that fades in and out. settings: any of the brush's own, for this stroke only, such as
                    auto_smooth_factor=.3. Says where it landed, how far it moved the clay and what else it caught.
                    Of several at once, one that misses is only said, and the rest are done
  clay.undo(2)      takes the last two strokes back
  clay.fine(.0004)  clay under the brush gets edges of 0.4 mm from now on, wherever it's too coarse. fine(None) ends that
  clay.light(70)    instead of the soft light, a lamp that stands still there while the views turn. light() ends that
  clay.mirror = "X" what's done on one side is done on the other. "" ends that
  clay.done()       leaves sculpt mode and puts the view back the way it was
  hands.brushes()   the names of all brushes

Lengths and places in the scene are metres, unless its units were changed. Grab first for the large forms, with a wide
brush. A stroke that says it moved nothing, moved nothing. Where a form gets too large for its clay, use fine() or remesh.
"""

import contextlib
import difflib
import io
import itertools
import json
import math
import os
from pathlib import Path
import sys
import tempfile

import bpy
import gpu
from bpy_extras import view3d_utils
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

MIRRORS = "use_mirror_x", "use_mirror_y", "use_mirror_z"
SHARED = "size", "strength", "use_unified_size", "use_unified_strength"
FILE = "brushes/essentials_brushes-mesh_sculpt.blend"
WIDE, HIGH = 2000, 2600  # the most pixels a picture has across, and about as many as it has from top to bottom
MOST, LINE = 12, 22  # how many views fit on one picture, and the pixels above each that say what it is
NEAR = 30  # degrees: a reference from farther round than that shows another side
SAME = 6  # degrees: and from farther round than that nothing in the two can lie on top of each other
SHOWN = "show_region_ui", "show_region_toolbar", "show_region_header", "show_region_tool_header", "show_region_asset_shelf", "show_gizmo"
BEHIND = 0.01, 0.03, 0.07  # what the view shows around the clay, a dark blue that no grey comes near
THROUGH = 0.4  # how strongly it lies over a reference
SHADED = "background_type", "background_color", "type", "light", "studio_light", "color_type", "single_color", "show_cavity", "show_shadows", "show_xray", "use_world_space_lighting", "studiolight_rotate_z"

ROUND = 50  # degrees: a side counts as looked at from within that far round


INSIDE = {"blue": (0.05, 0.25, 0.9, 1), "red": (0.85, 0.06, 0.03, 1), "green": (0.05, 0.6, 0.1, 1), "yellow": (0.9, 0.65, 0.02, 1), "purple": (0.5, 0.05, 0.7, 1), "turquoise": (0.02, 0.6, 0.6, 1)}

HELD = {}  # whatever is being sculpted, so that it can be taken up again in the next call


@bpy.app.handlers.persistent
def _another_file(*_):
    HELD.clear()


bpy.app.handlers.load_post.append(_another_file)


def brushes():
    """What the sculpt brushes that come with this Blender are called."""
    with bpy.data.libraries.load(os.path.join(bpy.utils.system_resource("DATAFILES"), "assets", *FILE.split("/"))) as (there, _):
        return sorted(name for name in there.brushes)


def on(name, mirror="", card=None):
    """Takes an object into sculpt mode, in the largest 3D view that's open, or goes on with it where it was left. card: the file with its card, where that isn't card.md beside the open file."""
    thing = bpy.data.objects.get(name)
    if thing is None or thing.type != "MESH":
        raise ValueError(f"there's no mesh called {name}, only {', '.join(ob.name for ob in bpy.data.objects if ob.type == 'MESH')[:300] or 'nothing'}")
    if bpy.app.background:
        raise RuntimeError("brushes need a Blender with a window. On a machine without a screen it can stand on a virtual one")
    if min(abs(v) for v in thing.scale) < 0.99 * max(abs(v) for v in thing.scale):
        raise ValueError(f"{name} is scaled by {_short(thing.scale)}, and a brush would work as unevenly. Apply its scale first, with bpy.ops.object.transform_apply(location=False, rotation=False)")
    held = HELD.get(name)
    if held is None or not held.mine():
        for other in [one for one in HELD.values() if one is not held]:
            other.done()  # only one can be sculpted at a time, and it gets its own view back
        held = HELD[name] = Clay(thing, mirror, held)
    held.mirror, held.named = mirror or held.mirror, card or held.named
    return held


class Clay:
    def __init__(self, thing, mirror, held=None):
        self.name, self.mirror, self.views, self.tiles, self.brush, self.steps, self.looks = thing.name, mirror, [(0, 0)], [], None, 0, 0
        self.file, self.own, self.named = (held.file, held.own, held.named) if held else (None, {}, None)  # what sight.py wrote, the references that were named one by one, and its card
        self.apart = held.apart if held else set()  # the references it never lies over
        self.unseen, self.said, self.hidden = None, None, []  # the sides nobody has looked at since the last stroke, and the card and the hidden meshes as they were last told
        self.area = held.area if held else None
        area, _, space = self.window()[1:]
        self.area = area.as_pointer()  # the same one from now on, however many are opened
        look, over = space.shading, space.overlay
        self.before = [(on, name, _plain(getattr(on, name))) for on, names in ((space, SHOWN), (look, SHADED), (over, ("show_overlays",)), (bpy.context.tool_settings.sculpt, ("show_brush",)))
                       for name in names if hasattr(on, name)]
        self.chosen = [ob.name for ob in bpy.context.view_layer.objects if ob.select_get()], getattr(bpy.context.view_layer.objects.active, "name", None)
        self.kept = [(name, getattr(thing.data, name)) for name in MIRRORS], [(name, getattr(self.shared(), name)) for name in SHARED]
        self.stood = (space.region_3d.view_matrix.copy(), space.region_3d.view_perspective, space.region_3d.view_distance)
        if held:  # it left sculpt mode without done(), so what it was like before is still to be put back
            self.before, self.stood, self.kept, self.chosen = held.before, held.stood, held.kept, held.chosen
        with self.here():
            if bpy.context.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")
            for ob in bpy.context.selected_objects:
                ob.select_set(False)
            thing.hide_set(False)
            thing.select_set(True)
            bpy.context.view_layer.objects.active = thing
            bpy.ops.object.mode_set(mode="SCULPT")
            bpy.ops.ed.undo_push(message="begin")  # or else taking back the first stroke would leave sculpt mode too
        self.clear()
        over.show_overlays = look.show_cavity = look.show_shadows = look.show_xray = False
        bpy.context.tool_settings.sculpt.show_brush = False  # its circle would lie on the picture
        look.type, look.color_type, look.single_color = "SOLID", "SINGLE", (0.62, 0.6, 0.58)
        look.background_type, look.background_color = "VIEWPORT", BEHIND
        self.light()
        self.points = self.read()

    @property
    def thing(self):
        """Looked up every time, because taking something back replaces it."""
        return bpy.data.objects[self.name]

    def window(self):
        found = [(area.width * area.height, window, area) for window in bpy.context.window_manager.windows for area in window.screen.areas if area.type == "VIEW_3D"]
        if not found:
            raise RuntimeError("no 3D view is open in this Blender")
        _, window, area = max(found, key=lambda one: (one[2].as_pointer() == self.area, one[0]))
        return window, area, next(region for region in area.regions if region.type == "WINDOW"), area.spaces.active

    def mine(self):
        """Whether this still is what's being sculpted, and the brushes would work on it and on nothing else."""
        thing = bpy.data.objects.get(self.name)
        return HELD.get(self.name) is self and thing is not None and thing.mode == "SCULPT" and self.window()[0].view_layer.objects.active == thing

    def ready(self):
        if not self.mine():
            raise RuntimeError(f"{self.name} isn't what's being sculpted any more, so nothing was done. Take it up again with hands.on(\"{self.name}\")")

    def shared(self):
        """The size and strength that all brushes go by."""
        return getattr(bpy.context.tool_settings.sculpt, "unified_paint_settings", None) or bpy.context.tool_settings.unified_paint_settings

    def here(self):
        window, area, region, space = self.window()
        return bpy.context.temp_override(window=window, screen=window.screen, area=area, region=region, space_data=space)

    def clear(self):
        """Shuts whatever lies over the 3D view. In the very call that opened a file Blender would crash of that, so there it waits for the next one."""
        space = self.window()[3]
        for name in SHOWN:
            if bpy.context.window and getattr(space, name, False):
                setattr(space, name, False)

    def redraw(self):
        with self.here(), contextlib.redirect_stdout(io.StringIO()):  # it says how long that took
            bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)

    # What the clay is like

    def finer(self):
        return self.thing.use_dynamic_topology_sculpting

    def read(self):
        """Every point where it is now, or None where Blender keeps the sculpted shape elsewhere."""
        thing = self.thing
        if thing.data.shape_keys or any(m.type == "MULTIRES" for m in thing.modifiers):
            return None
        if self.finer():  # the new clay isn't in the mesh before that
            with self.here():
                bpy.ops.ed.flush_edits()
        mesh = thing.data
        points = np.empty(len(mesh.vertices) * 3, np.float32)
        mesh.vertices.foreach_get("co", points)
        place = np.array(thing.matrix_world)
        return points.reshape(-1, 3) @ place[:3, :3].T + place[:3, 3]

    def faces(self):
        """The points of every face, and where each face begins among them."""
        mesh = self.thing.data
        corners, begin = np.empty(len(mesh.loops), np.int32), np.empty(len(mesh.polygons), np.int32)
        mesh.loops.foreach_get("vertex_index", corners)
        mesh.polygons.foreach_get("loop_start", begin)
        return corners, begin

    # Looking

    def like(self, picture, side=None, at=None, tall=None, over=None):
        """What it should look like: the file sight.py wrote, or one picture, with the side it shows as (degrees round, degrees up) and, unless that's all of the thing on a plain background, the place in its middle and how much it shows from top to bottom. over=False: it's right for forms and not for places, so from now on the clay never lies over it. A reference that's known already goes by its name for that."""
        import look
        import picture as pictures

        if over is not None:
            known = side is None and picture in self.references()[0]
            (self.apart.discard if over else self.apart.add)(picture if known else Path(picture).stem)
            if known:
                return
        path = Path(picture).absolute()
        if path.suffix.lower() == ".json":
            if not look.pictures(path):
                raise ValueError(f"{path} isn't what sight.py wrote")
            self.file = str(path)
            return
        if side is None or (at is None) != (tall is None):
            raise ValueError("say which side it shows, as (90, 0) for its left, and at= with tall= unless it shows the whole thing")
        art = pictures.artwork(path)
        crop, low, high = [0, 0, art.shape[1], art.shape[0]], 0, art.shape[0]
        middle = np.array(crop[2:]) / 2
        if tall is None:
            empty = pictures.paper(art)
            if not 0.03 < empty.mean() < 0.98:
                raise ValueError("it has no plain background to tell the thing by, so say at= and tall=, the place in its middle and how much it shows from top to bottom")
            ys, xs = np.nonzero(~empty)
            low, high = ys.min(), ys.max() + 1
            middle = np.array([xs.min() + xs.max() + 1, low + high]) / 2
        self.own[path.stem] = dict(art=str(path), crop=crop, side=side, at=at, tall=tall, high=float(high - low), pixel=middle)

    def references(self):
        """The camera of each reference there is, by its name, and what to say of those that are gone."""
        import look
        import measure
        import views

        file = self.file or bpy.data.filepath and look.measured(Path(bpy.data.filepath))
        found = dict(views.load(file)) if file else {}
        gone = [f"{found.pop(name).art}, from {Path(file).name}, isn't there any more" for name in [name for name, eye in found.items() if not os.path.isfile(eye.art)]]
        for eye in found.values():  # it's in metres, and a scene can count in something else
            eye.shift = eye.shift / measure.unit()
        for name, own in self.own.items():
            at, tall = own["at"], own["tall"]
            if tall is None:  # the whole thing, so it's as tall as all that stands there now
                at, (_, tall, _) = self.reach(_facing(own["side"]), whole=True)
            found[name] = views.straight(own["art"], own["crop"], own["side"], at, own["high"] / tall, own["pixel"])
        return found, gone

    def others(self):
        return [ob for ob in self.window()[0].view_layer.objects if ob.type == "MESH" and ob.name != self.name and ob.visible_get()]

    def reach(self, axes, whole=False):
        """The middle of the thing as seen this way, and how far it goes from side to side, from top to bottom and in depth. whole: with all other meshes that show."""
        corners = lambda ob: np.array([ob.matrix_world @ Vector(corner) for corner in ob.bound_box])  # noqa: E731
        points = np.concatenate([self.points if self.points is not None else corners(self.thing), *(corners(ob) for ob in (self.others() if whole else ()))])
        flat = points @ axes.T
        low, high = flat.min(0), flat.max(0)
        return (low + high) / 2 @ axes, np.maximum(high - low, 1e-6)

    def turn(self, axes, at=None, tall=None):
        """Turns the 3D view, without perspective, so that right, up and toward the eye are these. Returns the place in its middle, how much it shows from top to bottom, and how much of its width is needed."""
        _, _, region, space = self.window()
        wide = tall
        if at is None or tall is None:
            middle, (across, high, _) = self.reach(axes)
            wide = tall or max(across, 1e-6) * 1.12 + 2 * abs(axes[0] @ (np.array(middle if at is None else at) - middle))
            tall = tall or max(high, across * region.height / region.width) * 1.12
            at = middle if at is None else at
        right, above, toward = (Vector(axis) for axis in axes)
        eye = space.region_3d
        eye.view_perspective, eye.view_rotation, eye.view_location = "ORTHO", _turned(right, above, toward), Vector(at)
        eye.view_distance = tall
        eye.update()
        shows = region.height / ((self.pixel(Vector(at) + above * tall / 4) - self.pixel(at)).length * 4 / tall)
        eye.view_distance *= tall / shows
        eye.update()
        self.redraw()
        return np.array(at, float), tall, min(wide, tall * region.width / region.height)

    def pixel(self, place):
        """Where a place in the scene lies in the 3D view, from its bottom left corner."""
        _, _, region, space = self.window()
        return view3d_utils.location_3d_to_region_2d(region, space.region_3d, Vector(place))

    def look(self, path, *views, at=None, tall=None, alone=False, over=None, inside=None):
        """A picture of all these views, or of the same as last time, each beside the reference from there and once more in red and blue, unless the clay is to be alone. over: how strongly the clay
        lies over its reference in one more picture, from 0 to 1. One or two views have that anyway. inside: True, or the names of hidden meshes, to see them through the clay."""
        import picture
        from views import SIDES

        self.ready()
        if len(views) > MOST:
            raise ValueError(f"{len(views)} views are too many for one picture. Take {MOST} at most")
        if views or at or tall:
            self.views, self.framed = list(views) or self.views, (at, tall)
        at, tall = getattr(self, "framed", (None, None))
        self.clear()
        self.points, (seen, gone) = self.read(), self.references()
        path = _free(path, [eye.art for eye in seen.values()])
        hidden, larger = self.within()
        within = hidden if inside is True else [inside] if isinstance(inside, str) else list(inside or [])
        if inside and not within:
            raise ValueError(f"no hidden mesh lies inside {self.name}")
        if wrong := [name for name in within if getattr(bpy.data.objects.get(name), "type", None) != "MESH" or name == self.name]:
            raise ValueError(f"no other mesh is called {', '.join(wrong)}")
        tiles, shots, ways = [], [], []
        for view in self.views:
            if isinstance(view, str) and view not in seen:
                raise ValueError(f"no reference is called {view}, only {', '.join(seen) or 'those that like() is told of, and there are none'}")
            axes = _upright(seen[view].aim(self.reach(np.eye(3))[0] if at is None else np.array(at, float))) if isinstance(view, str) else _facing(view)
            ways.append(axes[2])
            own = self.own.get(view, {}) if isinstance(view, str) and at is None and tall is None else {}
            middle, high, wide = self.turn(axes, own.get("at", at), own.get("tall", tall))
            shot, like, said, off, deep = [self.shot()], None, None, 0, None if alone else self.deep()
            if not alone:
                like, off, said = _nearest({view: seen[view]} if isinstance(view, str) else seen, axes, middle, high, wide) if seen else (None, 0, "no reference yet. like() takes one")
                if like and self.own.get(like[0], {"tall": 0})["tall"] is None and self.others():
                    said += ", as large as all meshes that show are together"
            if within:
                shot.append(self.through(within, shot[0]))
            tiles.append(dict(deep=deep, off=off, view=view, axes=axes, eye=self.eye(), said=said, like=like, middle=middle, tall=high, share=wide * shot[0].shape[0] / high / shot[0].shape[1], boxes=[]))
            shots.append(shot)
        share = min(1, max(tile["share"] for tile in tiles))  # nothing stands to the sides of that, so it's left out
        tall, whole = shots[0][0].shape[:2]
        cut = max(1, round(whole * share))
        lead = any(tile["like"] for tile in tiles)  # room for a reference in front of the clay
        over = over if over is not None else THROUGH if len(tiles) <= 2 else 0
        over = over * any(tile["like"] and tile["like"][0] not in self.apart and tile["off"] <= SAME for tile in tiles)
        group = lead + (not alone) + len(shots[0]) + (over > 0)
        # Either several views in one row, or one view on several rows, whichever makes them largest.
        layouts = [(group * many, math.ceil(len(tiles) / many), many) for many in range(1, len(tiles) + 1)] + [(many, len(tiles) * math.ceil(group / many), 0) for many in range(2, group)]
        across, down, abreast = max(layouts, key=lambda one: min(WIDE / one[0] / cut, HIGH / one[1] / tall))
        wide = min(cut, WIDE // across)
        wide = max(1, round(wide * min(1, HIGH / (down * tall * wide / cut))))
        high = max(1, round(tall * wide / cut))
        self.unseen = [side for side in (SIDES if self.unseen is None else self.unseen) if all(SIDES[side] @ way < math.cos(math.radians(ROUND)) for way in ways)]
        said = {} if alone else self.says(seen, tiles, hidden if not within else [])
        broad = across * (wide + 4) - 4
        line = max(LINE, broad // 60)
        top = picture.banner("\n".join(said.values()), broad) if said else np.zeros((0, broad, 4), np.float32)
        sheet = np.zeros((len(top) + down * (high + line + 4) - 4, broad, 4), np.float32)
        sheet[..., 3] = 1
        sheet[: len(top)] = top
        for i, (tile, shot) in enumerate(zip(tiles, shots)):
            tile["share"] = cut / whole
            rows = [_small(one[:, (whole - cut) // 2 :][:, :cut], wide, high) for one in shot]
            names = [tile["view"] if isinstance(tile["view"], str) else "{:g}, {:g}".format(*tile["view"])]
            names += ["red stands out, blue lies back"] * (not alone) + ["what's inside"] * bool(within)
            if not alone:
                rows.insert(1, _relief(tile["deep"], (whole - cut) // 2, cut, tile["tall"], wide, high))
            if lead:
                rows.insert(0, _shown(tile["like"][1], tile["axes"], tile["middle"], tile["tall"], wide, high) if tile["like"] else None)
                names.insert(0, f"reference: {tile['like'][0]}{', %.0f degrees from there' % tile['off'] if tile['off'] >= 1 else ''}" if tile["like"] else "no reference from here")
            if over:
                rows.append(_through(rows[0], rows[1], over, _lines(tile["deep"], (whole - cut) // 2, cut, tile["tall"], wide, high)) if (fits := tile["like"] and tile["like"][0] not in self.apart and tile["off"] <= SAME) else None)
                names.append("the clay over the reference, its lines in blue" if fits else "not over each other, taken from elsewhere" if tile["like"] and tile["off"] > SAME else "")
            for k, (one, name) in enumerate(zip(rows, names)):
                row, column = (i // abreast, i % abreast * group + k) if abreast else (i * math.ceil(group / across) + k // across, k % across)
                down, along = len(top) + row * (high + line + 4), column * (wide + 4)
                sheet[down:, along:][:line, :wide] = picture.caption(name, wide, line)
                if one is not None:
                    sheet[down + line :, along:][:high, :wide] = one
                if one is not None and k >= lead:
                    tile["boxes"].append((along, down + line, wide, high))
        _write(sheet, path)
        for tile in tiles:
            del tile["deep"]
        self.tiles = tiles
        told = {"picture": path, "size": [sheet.shape[1], sheet.shape[0]], "views": [tile["view"] if isinstance(tile["view"], str) else list(tile["view"]) for tile in tiles], "points": len(self.points) if self.points is not None else None}
        if not bpy.context.window and any(getattr(self.window()[3], name, False) for name in SHOWN):
            told["note"] = "Blender's own panels lie over the clay, because this call also opened the file. In the next one they're gone"
        if alone:
            return told
        if within:
            told["inside"] = {name: colour for name, colour in zip(within, itertools.cycle(INSIDE))}
            if inside is True and larger:
                told["not shown"] = f"{', '.join(larger[:6])}, hidden as well and much larger than {self.name}. inside=[\"NAME\"] shows them"
        for words in said.values():
            print(words)  # most live connections hand on what's printed, also when whoever called picks only some of the answer
        return dict(told, beside=[tile["said"] for tile in tiles] + gone, **self.card(), **said)

    def says(self, seen, tiles, hidden):
        """What follows from this look, with the call for it, and nothing where nothing does. What would always read the same comes with the first look and then with every eighth."""
        self.looks += 1
        first, said = self.looks % 8 == 1, {}
        said["next"] = self.next(seen, tiles, first)
        if hidden and (first or hidden != self.hidden):
            view = json.dumps(self.views[0]).replace("[", "(").replace("]", ")")
            said["hidden inside it"] = f"{', '.join(hidden[:6])}{' and more' * (len(hidden) > 6)} lies hidden inside the clay. To see where: clay.look(FILE, {view}, inside=True)"
        self.hidden = hidden
        return {name: words for name, words in said.items() if words}

    def next(self, seen, tiles, first):
        """What this look leaves open, with the call that would show it. It's there to be weighed."""
        from views import SIDES

        if not seen:
            return 'there\'s nothing here to compare it with but your memory. clay.like("PICTURE", (0, 0)) adds what it should look like, with the side that shows'
        if self.unseen and self.steps:
            views = ", ".join(str((round(math.degrees(math.atan2(x, 0.0 - y))), round(math.degrees(math.asin(z))))) for x, y, z in (SIDES[side] for side in self.unseen[:4]))
            return f"nobody has looked from these sides since the last stroke: clay.look(FILE, {views})"
        if not any(tile["like"] for tile in tiles):
            if others := [json.dumps(name) for name in seen if name not in self.views][:2]:
                return f"no reference was taken from about here. These are where some were: clay.look(FILE, {', '.join(others)})"
            return 'no reference shows this place. clay.like("PICTURE", (0, 0), at=(x, y, z), tall=.05) adds one, with the side it shows, what lies in its middle and how much it shows from top to bottom'
        if first:
            return "worth comparing here: forms in grey and in red and blue, and outlines and places where the clay lies on top. The largest difference is usually worth the next stroke"
        return None

    def card(self):
        """What the card beside the open file says of the piece, in full at first, with every eighth look and when somebody has written on it, and otherwise only which question is open."""
        import card

        lines = card.told(bpy.data.filepath, self.named) if self.named or bpy.data.filepath else []
        if not lines:
            return {}
        lines, self.said = (lines[:1] if lines == self.said and self.looks % 8 != 1 else lines), lines
        return {"card": lines}

    def eye(self):
        eye = self.window()[3].region_3d
        return eye.view_rotation.copy(), eye.view_location.copy(), eye.view_distance

    def shot(self):
        """The 3D view as rows of colour from the top down, just what a brush would work in."""
        window, _, region, _ = self.window()
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "window.png")
            with self.here():
                bpy.ops.screen.screenshot(filepath=path)
            whole = bpy.data.images.load(path)
            across, high = whole.size
            pixels = np.empty(across * high * 4, np.float32)
            whole.pixels.foreach_get(pixels)
            bpy.data.images.remove(whole)
        dense = across / window.width  # a screen can have more dots than Blender counts
        left, low, right, top = (round(v * dense) for v in (region.x, region.y, region.x + region.width, region.y + region.height))
        return pixels.reshape(high, across, 4)[low:top, left:right][::-1]

    def deep(self):
        """How far away everything in the view is, as rows from the top down, and infinitely far where there's nothing."""
        window, _, region, space = self.window()
        eye = space.region_3d
        seen, lens = eye.view_matrix.copy(), eye.window_matrix.copy()
        away = [-(seen @ ob.matrix_world @ Vector(corner)).z for ob in (self.thing, *self.others()) for corner in ob.bound_box]
        if self.points is not None:  # its box can still be the one from before the last strokes
            away += [float(v) for v in _ends(-(self.points @ np.array(seen)[2, :3]) - seen[2][3])]
        spare = 0.01 * (max(away) - min(away)) + 1e-6
        near, far = min(away) - spare, max(away) + spare
        lens[2][2], lens[2][3] = -2 / (far - near), -(far + near) / (far - near)  # as closely round them as can be, for the finest steps
        wide, high = region.width, region.height
        with self.here():
            screen = gpu.types.GPUOffScreen(wide, high, format="RGBA32F")
            try:
                screen.draw_view3d(window.scene, window.view_layer, space, region, seen, lens, do_color_management=False)
                with screen.bind():
                    rows = gpu.state.active_framebuffer_get().read_depth(0, 0, wide, high)
            finally:
                screen.free()
        rows.dimensions = wide * high
        rows = np.array(rows, np.float64).reshape(high, wide)[::-1]
        return np.where(rows < 1, near + rows * (far - near), np.inf)

    def within(self):
        """The hidden meshes whose middle lies in the box round the clay, and apart from them those that are much larger than it."""
        low, high = _ends(self.points) if self.points is not None else _ends(np.array([self.thing.matrix_world @ Vector(corner) for corner in self.thing.bound_box]))
        found, larger, tools = [], [], {bone.custom_shape for ob in bpy.data.objects if ob.type == "ARMATURE" for bone in ob.pose.bones}  # what bones are drawn as isn't part of the thing
        for ob in self.window()[0].scene.objects:
            if ob.type == "MESH" and ob.name != self.name and ob not in tools and not ob.visible_get() and len(ob.data.polygons):
                a, b = _ends(np.array([ob.matrix_world @ Vector(corner) for corner in ob.bound_box]))
                if ((a + b) / 2 > low).all() and ((a + b) / 2 < high).all():
                    (found if np.linalg.norm(b - a) <= np.linalg.norm(high - low) * 1.5 else larger).append(ob.name)
        return found, larger

    def through(self, names, clay):
        """The same view with these alone, in colours of their own, and the clay over them, see-through."""
        look = self.window()[3].shading
        those = [bpy.data.objects[name] for name in names]
        layer, top = self.window()[0].view_layer, self.window()[0].scene.collection
        kept = [(ob, tuple(ob.color), ob.name in layer.objects and ob.hide_get(), ob.hide_viewport) for ob in (self.thing, *self.others(), *those)]
        lent = []
        try:
            for ob, *_ in kept:
                ob.color = 0, 0, 0, 0  # hiding what's being sculpted would end that
            for ob, colour in zip(those, itertools.cycle(INSIDE.values())):
                ob.color, ob.hide_viewport = colour, False
                if ob.name in layer.objects:
                    ob.hide_set(False)
                if not ob.visible_get():  # the collection it's in is hidden, so it's shown in the topmost one meanwhile
                    top.objects.link(ob)
                    lent.append(ob)
                    layer.update()
                    ob.hide_set(False)
            look.color_type = "OBJECT"
            self.redraw()
            bare = self.shot()
            return np.where(_solid(bare)[..., None], 0.7 * bare + 0.3 * clay, clay)
        finally:
            for ob in lent:
                top.objects.unlink(ob)
            layer.update()
            for ob, colour, hidden, off in kept:
                ob.color = colour
                if ob.name in layer.objects:
                    ob.hide_set(hidden)
                ob.hide_viewport = off
            look.color_type = "SINGLE"
            self.redraw()

    def light(self, round_=None):
        """A lamp so many degrees round from the thing's front that stands still while the view turns. Without a number the light comes along with the view."""
        look = self.window()[3].shading
        look.light = "STUDIO"
        with contextlib.suppress(TypeError):  # this one comes straight from the front, where it isn't turned
            look.studio_light = "basic.sl" if round_ is not None else "Default"
        look.use_world_space_lighting = round_ is not None
        if round_ is not None:
            look.studiolight_rotate_z = (math.pi - math.radians(round_)) % (2 * math.pi) - math.pi  # Blender turns it the other way round

    # Working

    def strokes(self, those):
        """One after the other, each as (brush, places, width) with a strength and a dict of settings after it if need be. A line for each."""
        said = []
        for i, (brush, places, wide, *more) in enumerate(those):
            strength, settings = next((v for v in more if not isinstance(v, dict)), None), next((v for v in more if isinstance(v, dict)), {})
            try:
                did = self.stroke(brush, places, wide, strength, **settings)
                said.append(f"{i} {brush}: moved {did['moved']}{f' at {tuple(landed)}' if (landed := did['landed']) else ''}{', ' * ('note' in did)}{did.get('note', '')}")
            except (ValueError, RuntimeError, AttributeError, TypeError) as error:
                said.append(f"{i} {brush}: {error}")
        return said

    def stroke(self, brush, places, wide, strength=None, invert=False, press=1, **settings):
        """One stroke through places in the last picture."""
        self.ready()
        tile, places = self.found(places)
        _, _, region, space = self.window()
        eye = space.region_3d
        if self.eye() != tile["eye"]:
            eye.view_perspective = "ORTHO"
            eye.view_rotation, eye.view_location, eye.view_distance = tile["eye"]
            eye.update()
            self.redraw()
        axes = np.array(eye.view_rotation.to_matrix()).T  # right, up and toward the eye
        dots = (self.pixel(eye.view_location + Vector(axes[1]) * wide) - self.pixel(eye.view_location)).length  # how many the brush is across
        ends = [np.array(view3d_utils.region_2d_to_origin_3d(region, eye, place)) for place in places]
        landed, inward = self.under(ends[0], axes, wide)
        if landed is None:
            raise ValueError(f"there's nothing of {self.name} under the first place, so nothing was done")
        places = [(x + inward[0] / wide * dots, y + inward[1] / wide * dots) for x, y in places]
        self.clear_of(landed, axes)
        if self.brush != brush or (tool := bpy.context.tool_settings.sculpt.brush) is None or tool.name.split(".")[0] != brush.split(".")[0]:
            self.take(brush)
        tool = bpy.context.tool_settings.sculpt.brush
        shared = self.shared()
        size = max(1, round(dots if bpy.app.version >= (5, 0) else dots / 2))  # it used to be from the middle to the edge
        kept = {name: _plain(getattr(tool, name)) for name in ("size", "strength", "use_locked_size", *settings)}
        for one in shared, tool:
            one.size, one.strength = size, self.strength if strength is None else strength
        shared.use_unified_size = shared.use_unified_strength = True
        tool.use_locked_size = "VIEW"
        for axis in "xyz":
            setattr(self.thing.data, f"use_mirror_{axis}", axis.upper() in self.mirror.upper())
        before, sides = self.points, self.faces() if self.finer() else None
        try:
            for name, value in settings.items():
                setattr(tool, name, value)
            path = _along(places, max(dots * tool.spacing / 100, 1), np.array(press) * _eased(tool))
            stroke = [dict(name="", is_start=i == 0, location=(0, 0, 0), mouse=(x, y), mouse_event=(x, y), pressure=hard, size=size, x_tilt=0, y_tilt=0, time=i * 0.02) for i, (x, y, hard) in enumerate(path)]
            with self.here():
                bpy.ops.sculpt.brush_stroke("EXEC_DEFAULT", stroke=stroke, mode="INVERT" if invert else "NORMAL", override_location=True)
                bpy.ops.ed.undo_push(message=brush)
            self.steps += 1
            self.unseen = None
        finally:
            for name, value in kept.items():
                setattr(tool, name, value)
        self.points = self.read()
        self.redraw()
        return dict(brush=brush, landed=_short(landed) if landed is not ends[0] else None, **self.moved(before, sides, ends, axes, wide, landed))

    def found(self, places):
        """The view of the last picture in whose clay these places lie, and where they are in the 3D view, from its bottom left."""
        if not self.tiles:
            raise ValueError("take a picture with look() first, since places are pixels in it")
        for tile, (left, top, wide, high) in ((tile, box) for tile in self.tiles for box in tile["boxes"]):
            if all(left <= x < left + wide and top <= y < top + high for x, y in places):
                region = self.window()[2]
                grown = region.width * tile["share"] / wide
                return tile, [(region.width / 2 + ((x - left) + 0.5 - wide / 2) * grown, region.height / 2 - ((y - top) + 0.5 - high / 2) * grown) for x, y in places]
        raise ValueError("a stroke has to begin and end in one view of the clay, and these places don't. A reference lies left of its clay")

    def under(self, start, axes, wide):
        """The foremost point near a line of sight, and how far right and up a stroke has to begin to be sure to hit the clay, where that's the very edge of it."""
        if self.points is None:
            place = self.struck(start, axes)
            return start if place is None else place, (0, 0)
        flat = (self.points - start) @ axes.T
        off = np.hypot(flat[:, 0], flat[:, 1])
        near = np.flatnonzero(off <= wide * 0.15)
        if not len(near) and (place := self.struck(start, axes)) is not None:  # in the middle of a large face
            return place, (0, 0)
        if not len(near) and (nearest := float(off.min(initial=math.inf))) < wide / 2:
            near = np.flatnonzero(off <= nearest * 1.01)
        if not len(near):
            return None, (0, 0)
        round_ = np.sort(np.arctan2(flat[near, 1], flat[near, 0]))
        edge = np.diff(np.append(round_, round_[0] + 2 * math.pi)).max() > 2.8  # nearly half of what's around it is empty
        return self.points[near[flat[near, 2].argmax()]], flat[near, :2].mean(0) if edge else (0, 0)

    def struck(self, start, axes):
        """Where a line of sight meets the surface, or None."""
        thing = self.thing.evaluated_get(bpy.context.evaluated_depsgraph_get())
        far = 2 * max(self.thing.dimensions) + (Vector(start) - self.thing.matrix_world.translation).length
        into = thing.matrix_world.inverted()
        hit, place, _, _ = thing.ray_cast(into @ (Vector(start) + Vector(axes[2]) * far), (into.to_3x3() @ -Vector(axes[2])).normalized())
        return np.array(thing.matrix_world @ place) if hit else None

    def clear_of(self, landed, axes):
        """Stops where something else lies in front, since the picture shows that and the brush would go through it."""
        with self.here():
            graph, shown = bpy.context.evaluated_depsgraph_get(), list(bpy.context.visible_objects)
        for ob in shown:
            if ob.name == self.name or ob.type != "MESH":
                continue
            into = ob.matrix_world.inverted()
            start = into @ Vector(landed)
            hit, _, _, _ = ob.evaluated_get(graph).ray_cast(start, (into.to_3x3() @ Vector(axes[2])).normalized())
            if hit:
                raise ValueError(f"{ob.name} lies in front of {self.name} there, so nothing was done. Hide it or look from another side")

    def take(self, brush):
        try:
            with self.here():
                bpy.ops.brush.asset_activate(asset_library_type="ESSENTIALS", relative_asset_identifier=f"{FILE}/Brush/{brush}")
        except RuntimeError:
            near = difflib.get_close_matches(brush, brushes(), 4, 0.4)
            raise ValueError(f"no brush is called {brush}{', but ' * bool(near)}{', '.join(near)}. hands.brushes() has all of them") from None
        self.brush, self.strength = brush, bpy.context.tool_settings.sculpt.brush.strength

    def moved(self, before, sides, ends, axes, wide, landed):
        """How far the clay lies from where it was, and whether that reaches anything behind."""
        after = self.points
        if before is None or after is None:
            return dict(moved=None, note="how far can't be told with Multires or shape keys, so look")
        if sides is None and len(before) == len(after):
            far, at = np.linalg.norm(after - before, axis=1), before
        else:  # the points are others now, so it's the way from the new surface to the old one, everywhere below the stroke
            flat, old = after @ axes.T, before @ axes.T
            reach = np.array(ends) @ axes.T
            low, high = reach[:, :2].min(0) - wide, reach[:, :2].max(0) + wide
            inside = ((flat[:, :2] > low) & (flat[:, :2] < high)).all(1)
            corners, begin = sides
            first = old[corners[begin], :2]
            some = np.flatnonzero(((first > low - wide / 2) & (first < high + wide / 2)).all(1))
            end = np.concatenate([begin[1:], np.array([len(corners)], begin.dtype)])
            polygons = [corners[begin[i] : end[i]] for i in some]
            if not polygons:
                return dict(moved=0.0)
            used, where = np.unique(np.concatenate(polygons), return_inverse=True)
            cuts = np.cumsum([0] + [len(p) for p in polygons])
            tree = BVHTree.FromPolygons(before[used].tolist(), [where[a:b].tolist() for a, b in zip(cuts, cuts[1:])])
            at = after[inside]
            far = np.array([tree.find_nearest(place)[3] or 0 for place in at.tolist()])
        if not len(far) or (most := float(far.max())) < wide * 1e-4:
            return dict(moved=0.0)
        spots = at[far > most * 0.05]
        deep = float((landed @ axes[2]) - (spots @ axes[2]).min())
        across = float(np.linalg.norm(at[far.argmax()] - landed))
        said = dict(moved=float(f"{most:.3g}"))
        if self.mirror == "" and deep > max(wide, across) * 1.2:
            said["note"] = f"it also moved something that lies {deep:.2g} behind that, so look at the far side"
        return said

    def undo(self, times=1):
        self.ready()
        most = min(self.steps, bpy.context.preferences.edit.undo_steps - 1)  # Blender forgets what's older than that
        if not 1 <= times <= most:
            raise ValueError(f"{most} can be taken back, counting strokes and every time fine() went on or off")
        now = self.read()
        if now is not None and (self.points is None or now.shape != self.points.shape or np.abs(now - self.points).max(initial=0) > 1e-7 * max(1, np.abs(now).max(initial=0))):
            raise RuntimeError(f"something else has changed {self.name} since the last stroke, and that would be taken back first. So nothing was done")
        self.steps -= times
        for _ in range(times):
            with self.here():
                bpy.ops.ed.undo()
        if self.thing.mode != "SCULPT":
            with self.here():
                bpy.ops.object.mode_set(mode="SCULPT")
        self.brush, self.points = None, self.read()
        self.redraw()

    def fine(self, edge):
        """Dynamic topology: from now on clay under a brush is cut to edges of this length. None ends it."""
        self.ready()
        if self.finer() != (edge is not None):
            with self.here():
                bpy.ops.sculpt.dynamic_topology_toggle()
            self.steps += 1
        if edge is not None:
            sculpt = bpy.context.tool_settings.sculpt
            sculpt.detail_type_method, sculpt.detail_refine_method = "CONSTANT", "SUBDIVIDE"
            sculpt.constant_detail_resolution = 1 / edge
        self.points = self.read()

    def done(self):
        for on, name, value in self.before:  # before it leaves sculpt mode, because some of it is only there in it
            if bpy.context.window or _plain(getattr(on, name)) != value:
                with contextlib.suppress(AttributeError):  # somebody else may have left sculpt mode already
                    setattr(on, name, value)
        HELD.pop(self.name, None)
        for name, value in self.kept[1]:
            setattr(self.shared(), name, value)
        if self.name in bpy.data.objects:
            for name, value in self.kept[0]:
                setattr(self.thing.data, name, value)
            if self.thing.mode == "SCULPT":
                with bpy.context.temp_override(window=self.window()[0], active_object=self.thing, object=self.thing):
                    bpy.ops.object.mode_set(mode="OBJECT")
        layer = self.window()[0].view_layer
        for ob in layer.objects:
            ob.select_set(ob.name in self.chosen[0])
        layer.objects.active = layer.objects.get(self.chosen[1] or "")
        eye = self.window()[3].region_3d
        matrix, eye.view_perspective, eye.view_distance = self.stood  # the distance first, because it moves the eye
        eye.view_matrix = matrix


def _plain(value):
    return value if isinstance(value, (str, int, float, bool)) or value is None else tuple(value)


def _solid(shot):
    """Where a view shows a thing and not what's behind it."""
    behind = [1.055 * value ** (1 / 2.4) - 0.055 for value in BEHIND]  # the way a screen shows it
    return np.abs(shot[..., :3] - behind).max(2) > 0.03


def _through(art, clay, strength, lines):
    """The clay over its reference, in a colour of its own, and its own lines in another, because inside the outline nobody could tell else whose they are."""
    from over import FOLD, through

    solid = _solid(clay)
    laid = through(art[..., :3], clay[..., :3], solid, strength)
    laid[lines & solid] = FOLD
    return np.dstack([laid, np.ones(solid.shape, np.float32)])


def _lines(deep, left, cut, tall, wide, high):
    """Where the clay folds or stands in front of itself, in a picture of this size."""
    import picture

    deep = deep[:, left:][:, :cut]
    solid = np.isfinite(deep)
    lines = picture.creases(np.where(solid, deep, 0), solid, tall / len(deep)).astype(np.float32)
    return _small(np.ascontiguousarray(np.repeat(lines[..., None], 4, 2)), wide, high)[..., 0] > 0.4


def _relief(deep, left, cut, tall, wide, high):
    """What stands out of a view in red and what lies back in blue, from how far away everything in it is."""
    import picture

    deep = deep[:, left:][:, :cut]
    solid = np.isfinite(deep)
    return _small(np.dstack([picture.relief(np.where(solid, deep, 0), solid, tall / len(deep)), np.ones(solid.shape, np.float32)]).astype(np.float32), wide, high)


def _ends(places):
    return places.min(0), places.max(0)


def _short(place):
    return [float(f"{v:.4g}") for v in place]


def _facing(view):
    """Right, up and toward the eye for (degrees round, degrees up)."""
    round_, up = (math.radians(v) for v in view)
    right, toward = np.array([math.cos(round_), math.sin(round_), 0]), np.array([math.sin(round_) * math.cos(up), -math.cos(round_) * math.cos(up), math.sin(up)])
    return np.stack([right, np.cross(toward, right), toward])


def _upright(axes):
    """The same direction, but level, however the camera was held. From nearly right above or below nothing is level, so there it stays."""
    toward = axes[2]
    if abs(toward[2]) > 0.98:
        return axes
    right = np.array([-toward[1], toward[0], 0]) / math.hypot(toward[0], toward[1])
    return np.stack([right, np.cross(toward, right), toward])


def _nearest(seen, axes, middle, tall, wide):
    """The reference that was taken from nearest to there and shows that place, as its name and camera, how many degrees from there, and what to say of it."""
    there = []
    for name, eye in seen.items():
        ahead = float((eye.rotation @ middle + eye.shift)[2])
        if ahead <= 0:
            continue
        dots, spot = eye.focal / ahead, eye.project(middle)[0]
        if not ((spot >= 0) & (spot <= [eye.width, eye.height])).all():
            continue
        half = np.array([wide, tall]) / 2 * dots
        inside = np.clip(np.minimum(spot + half, [eye.width, eye.height]) - np.maximum(spot - half, 0), 0, None).prod() / (4 * half.prod())
        off = math.degrees(math.acos(np.clip(eye.aim(middle)[2] @ axes[2], -1, 1)))
        there.append((off, inside, dots, name))
    if not there:
        return None, 0, "no reference shows this place"
    off, _, _, name = min(there)
    near = [one for one in there if one[0] <= NEAR]
    if not near:
        return None, 0, f"no reference from there. The nearest is {name}, {off:.0f} degrees away, and it's one of the views you can ask for"
    most = max(one[1] for one in near)
    off, _, _, name = min((one for one in near if one[1] > 0.7 * most), key=lambda one: (one[0] // 5, -one[2]))  # as near to there as can be, and of those the one that shows it largest
    close = tall / 2 / float((seen[name].rotation @ middle + seen[name].shift)[2])  # how much larger or smaller its ends come out than its middle, if it's as deep as it's tall
    said = f"{name}{f', taken {off:.0f} degrees from there' if off >= 1 else ', from just there'}"
    return (name, seen[name]), off, said + (", but from so near that only the middle can agree. Come closer, or have look.py --over look through its lens" if close > 0.15 else "")


def _shown(eye, axes, middle, tall, wide, high):
    """What a reference shows of the place that the clay beside it does, equally large and as upright, however its camera was held."""
    from over import Frame

    spot, dots = eye.project(middle)[0], eye.focal / float((eye.rotation @ middle + eye.shift)[2])
    half = np.array([wide / high, 1]) * tall / 2 * dots
    right, up = axes[0] @ eye.aim(middle)[0], axes[0] @ eye.aim(middle)[1]
    rows = np.ones((high, wide, 4), np.float32)
    art, inside = Frame(eye, spot - half, spot + half, wide).art(math.atan2(up, right))
    rows[: len(art), :, :3] = np.where(inside[..., None], art, 0.05)[:high]  # dark where the picture ends
    return rows


def _free(path, read):
    """Where a picture may go: a PNG, not through a link, and not over a reference."""
    path = os.path.abspath(path)
    if not path.lower().endswith(".png"):
        raise ValueError(f"{path} has to be a .png")
    if os.path.islink(path) or os.path.isfile(path) and any(os.path.samefile(path, other) for other in read):
        raise ValueError(f"{path} is {'a link' if os.path.islink(path) else 'a reference'}, and it stays as it is. Give the picture another name")
    return path


def _small(rows, wide, high):
    """Rows of colour with no more dots than these."""
    if rows.shape[:2] == (high, wide):
        return rows
    image = bpy.data.images.new("small", rows.shape[1], rows.shape[0])
    image.pixels.foreach_set(np.ascontiguousarray(rows).ravel())
    image.scale(wide, high)
    rows = np.empty(wide * high * 4, np.float32)
    image.pixels.foreach_get(rows)
    bpy.data.images.remove(image)
    return rows.reshape(high, wide, 4)


def _turned(right, above, toward):
    from mathutils import Matrix

    return Matrix((right, above, toward)).transposed().to_quaternion()


def _eased(tool):
    """How much lighter Blender makes each dab of a hand's stroke because the next ones lie over it. For a stroke from code it leaves that out, which makes it several times too strong."""
    if not tool.use_space_attenuation or not tool.use_pressure_strength:
        return 1
    share = min(1, tool.spacing / 50)
    kind = getattr(tool, "sculpt_brush_type", None) or getattr(tool, "sculpt_tool", "")
    return (1 + share) / 2 if kind in ("FILL", "SCRAPE", "FLATTEN", "PLANE", "NUDGE") else share


def _along(places, step, press):
    """Places on the way through these, evenly apart, each with how hard the brush is pressed there."""
    places = np.array(places, float)
    way = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(places, axis=0), axis=1))])
    at = np.linspace(0, way[-1], max(2, math.ceil(way[-1] / step) + 1)) if way[-1] else np.zeros(1)
    hard = np.interp(at / max(way[-1], 1e-9), np.linspace(0, 1, np.size(press)), np.atleast_1d(press).astype(float))
    return np.stack([np.interp(at, way, places[:, 0]), np.interp(at, way, places[:, 1]), hard], 1).tolist()


def _write(rows, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    image = bpy.data.images.new("look", rows.shape[1], rows.shape[0], alpha=False)
    image.pixels.foreach_set(rows[::-1].ravel())
    image.filepath_raw, image.file_format = path, "PNG"
    image.save()
    bpy.data.images.remove(image)


if __name__ == "__main__":
    sys.exit(__doc__)
