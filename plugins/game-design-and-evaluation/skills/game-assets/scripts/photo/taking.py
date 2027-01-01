"""Takes the pictures. Runs inside Blender: a model, what draws it, and one shot after the other. The camera, the light and the floor come from the rigs."""
from operator import attrgetter
from pathlib import Path

import bpy
import numpy as np

from gde import look
import rigs
import studio

from . import chance, say
from .drawing import drawn
from .skins import Wardrobe

# How often each dot is looked at, on a graphics card and on a processor, and how many dots a picture gets for each one asked for.
QUALITY = {"draft": (12, 4, 0.5), "good": (56, 14, 1.0), "best": (256, 48, 1.0)}
SMOOTHED = 20_000_000  # dots of a picture up to which a graphics card takes the grain out of it as well. For that it holds all of them at once, several times over, and few have the memory for more. The picture would
# be drawn a second time once it gave up, which takes far longer than having the processor do that part


ASKED = "auto"  # what somebody asked for to draw with. Each job brings it, and brings "gpu" in its place once it's known that this Blender can't draw the way a game does


def renderer(wanted="auto"):
    """What draws the pictures: "gpu" and "cpu" follow every ray, "quick" draws the way a game does and needs a graphics card. Whoever draws or measures asks here first, and where the processor was
    asked for, that's what everybody gets."""
    if ASKED == "cpu":
        return "cpu"
    if wanted in ("auto", "gpu"):
        if look.device() != "CPU":
            return "gpu"
        if wanted == "auto" and ASKED != "gpu" and like_a_game():
            return "quick"
        say("note", text="Cycles found no usable graphics card, so the processor draws. --quality draft is quicker")
    return "quick" if wanted == "quick" else "cpu"


def like_a_game():
    """Whether this Blender can draw the way a game does. Some end over that question, so it's said before it's asked."""
    say("asks")
    return studio.auto_engine(Path(bpy.app.tempdir)) == "eevee"


class Room:
    """A model, and nothing around it yet but what draws it. quality: one of QUALITY. engine: what renderer() said."""

    def __init__(self, model, quality="good", engine="auto"):
        self.model, self.quality, self.scene = model, quality, bpy.context.scene
        self.objects = [ob for ob in self.scene.objects if ob.type in studio.measure.SOLID and not ob.hide_render]
        self._clear()
        self.engine = renderer(engine)
        self._render()
        self.drawn_by = self.engine
        rigs.ready(self.objects)
        self.notes = []  # what whoever asked should know about how the pictures were made

    # --- what the pictures need ----------------------------------------------------------------------------------------------------------

    def _clear(self):
        """Puts away what a file brought along for pictures of its own."""
        scene, fresh = self.scene, bpy.data.scenes.new("as every one begins")
        for block in "display_settings", "view_settings", "render", "render.image_settings", "cycles", "eevee":
            as_new(attrgetter(block)(scene), attrgetter(block)(fresh), "fps", "fps_base")  # what its movements are counted in
        as_new(bpy.context.view_layer, fresh.view_layers[0], "name")
        bpy.data.scenes.remove(fresh)
        self.lamps = [ob for ob in scene.objects if ob.type == "LIGHT" and not ob.hide_render]  # the ones it brings
        for ob in scene.objects:
            if ob.type in ("LIGHT", "LIGHT_PROBE"):
                ob.hide_render = True
        scene.timeline_markers.clear()
        for layer in scene.view_layers:
            layer.use, layer.material_override = layer == bpy.context.view_layer, None

    def _render(self):
        scene, render = self.scene, self.scene.render
        render.use_compositing = render.use_sequencer = False
        render.resolution_percentage, render.film_transparent = 100, True
        picture = render.image_settings
        if hasattr(picture, "media_type"):
            picture.media_type = "IMAGE"
        picture.file_format, picture.color_mode, picture.compression = "PNG", "RGBA", 30
        if self.engine == "quick":
            studio.graphics(scene, 48)
            scene.eevee.use_raytracing = True
            return
        render.engine, scene.cycles.device = "CYCLES", "GPU" if self.engine == "gpu" else "CPU"
        scene.cycles.use_denoising, scene.cycles.sample_clamp_indirect = True, 8
        scene.cycles.denoising_use_gpu = self.engine == "gpu"
        scene.cycles.max_bounces = 8
        scene.cycles.adaptive_threshold, scene.cycles.seed = 0.02, chance.SEED
        render.use_persistent_data = True

    def draw(self, path, wide, tall, samples, look_="Khronos PBR Neutral", depth="8", exact=False):
        """exact: whether that many samples are what the picture shows. Otherwise the processor takes as large a share of them as it does by itself, once a graphics card has given up."""
        scene, render = self.scene, self.scene.render
        render.resolution_x, render.resolution_y, render.filepath = wide, tall, str(path)
        render.image_settings.color_depth = depth
        for name in (look_, "Standard") if look_ else ():  # the first came with Blender 4.2. A background brings one that suits it
            try:
                scene.view_settings.view_transform, _, more = name.partition(" - ")
                scene.view_settings.look = name if more else "None"
                break
            except TypeError:
                pass
        cycles, (many, few, _) = scene.cycles, QUALITY[self.quality]
        instead = samples if exact else max(4, round(samples * few / many))  # by the processor
        if self.engine == "quick":
            scene.eevee.taa_render_samples = max(16, samples)
        else:
            cycles.samples = instead if self.engine == "gpu" and cycles.device == "CPU" else samples
        had = cycles.device, cycles.denoising_use_gpu
        cycles.denoising_use_gpu = had[1] and wide * tall <= SMOOTHED
        note = rigs.take(few=instead)
        self.drawn_by = "quick" if render.engine != "CYCLES" else cycles.device.lower()
        if not note:
            cycles.denoising_use_gpu = had[1]
        elif "black all over" in note:  # some of what's shown is black by itself, and the next picture can have the graphics card again
            cycles.device, cycles.denoising_use_gpu = had
        elif note not in self.notes:
            self.notes.append(note)

    def counted(self, dots):
        """How large a picture really gets, and how often each of its dots is looked at."""
        many, few, share = QUALITY[self.quality]
        share = max(share, 16 / min(dots))  # one that small is taken larger, and not squeezed
        wide, tall = (round(side * share) for side in dots)
        return wide, tall, few if self.engine == "cpu" else many


class Set(Room):
    """A model on the page's floor, in the light every page has. It stays where it is in its file, and nothing round it is to be seen."""

    def __init__(self, model, quality="good", engine="auto"):
        super().__init__(model, quality, engine)
        self.wardrobe, self.cut, self.light = Wardrobe(model, self.objects), None, ""
        self.relight()
        self.empty = {}  # floors with nothing on them, which every shade is held against

    def relight(self, name="house"):
        """Stands the lamps of another light round it, by its name in rigs.LIGHTS."""
        if self.light == name:
            return
        if self.cut:
            self.cut.remove()
        self.cut, self.light = rigs.cut_out(*(corner * self.model.scale for corner in (self.model.subject.low, self.model.subject.high)), light=name), name
        self.wardrobe.show(self.wardrobe.shown)  # which the light before may have hidden

    def take(self, shot, dots, path, shade=None):
        """One picture, and one of the shade it throws where that's asked for. dots: how wide and how tall."""
        self.model.pose(shot.clip, shot.at)
        self.shoot(shot, dots, path, shade)

    def shoot(self, shot, dots, path, shade=None):
        """The same in whatever pose it has now."""
        wide, tall, samples = self.counted(dots)
        coat = self.wardrobe.wear(shot, max(0.8, wide / 1500))
        samples *= 4 if coat.clear else 1 if coat.lit else 0.25
        self.scene.cycles.transparent_max_bounces = 250 if coat.clear else 24
        with drawn(self, shot.made) as (few, screen, sharp):
            self.cut.objects = self.wardrobe.shown
            self.cut.aim(shot.around, shot.up, [value * self.model.scale for value in shot.frame], shot.far * self.model.scale)
            if sharp is not None:
                blur(self.scene.camera.data.dof, (shot.far - sharp) * self.model.scale, (shot.frame[2] - shot.frame[0]) * self.model.scale)
            if path:
                self.cut.lie({"shade": "unseen", "mirror": "shade" if self.engine == "quick" else "mirror", "": "none"}[shot.floor] if coat.lit else "none")
                if self.engine != "quick":
                    self.scene.cycles.use_denoising = coat.lit and not few
                self.draw(path, wide, tall, few or max(8, round(samples)), screen or coat.screen or ("Khronos PBR Neutral" if coat.lit else "Standard"), exact=bool(few))
            if shade:
                self.shade(shot, (wide, tall), shade, self.counted(dots)[2])

    def shade(self, shot, dots, path, samples):
        """What the model takes from the light on its floor and what it adds, as a dark and a bright cloud to lay over any ground. It's soft, so it needs few dots."""
        less = max(1.0, max(dots) / 420)
        wide, tall = (max(16, round(side / less)) for side in dots)
        if self.engine != "quick":
            self.scene.cycles.use_denoising = True
        rough, same = Path(path).with_suffix(".rough.png"), (shot.up, shot.frame, shot.far, shot.made, wide, tall)
        try:
            for how in ("alone", "bare")[: 2 - (same in self.empty)]:
                self.cut.lie(how)
                self.draw(rough, wide, tall, samples, "Standard", "16")
                if how == "alone":
                    stood = self.read(rough)
                else:
                    self.empty[same] = self.read(rough)
        finally:
            rough.unlink(missing_ok=True)
        before, stood = np.maximum(self.empty[same], 0.02), np.maximum(stood, 0.02)
        lit = np.clip(self.empty[same].mean(2) / 0.25, 0, 1)  # where hardly any light falls, as far away from a single lamp, hardly any can be taken away
        dark = lit * np.clip((1 - (stood / before).mean(2) - 0.015) / 0.985, 0, 1)
        glow = blurred(np.clip(stood - before, 0, 1), 2)
        much = glow.max(2)
        tint = (glow * much[..., None]).sum((0, 1))
        tint = tint / max(tint.max(), 1e-6)  # one colour for all of it. What a lamp throws on a floor changes in strength and hardly in hue
        bright = 0.6 * (1 - np.exp(-np.clip(much - 0.015, 0, 1) * 5)) * (self.light == "house")  # in the sun it's mostly what its sides throw back, and would look like a lamp of its own
        cover = 1 - (1 - dark) * (1 - bright)  # the shadow first, and the glow over it
        cloud = np.dstack([tint * (bright / np.maximum(cover, 1e-4))[..., None], cover]).astype(np.float32)
        image = bpy.data.images.new("shade", wide, tall, alpha=True)
        image.colorspace_settings.name = "sRGB"
        image.alpha_mode = "STRAIGHT"
        image.pixels.foreach_set(cloud[::-1].ravel())
        image.filepath_raw, image.file_format = str(path), "PNG"
        image.save()
        bpy.data.images.remove(image)

    @staticmethod
    def read(path):
        image = bpy.data.images.load(str(path))
        image.colorspace_settings.name = "sRGB"
        wide, tall = image.size
        dots = np.empty(wide * tall * 4, np.float32)
        image.pixels.foreach_get(dots)
        bpy.data.images.remove(image)
        return dots.reshape(tall, wide, 4)[::-1, :, :3].copy()


def as_new(ours, fresh, *kept):
    """Sets all there is to set about one thing the way a new one has it, but for what's kept."""
    for told in ours.bl_rna.properties:
        name = told.identifier
        if told.is_readonly or told.type in ("POINTER", "COLLECTION") or name in kept:
            continue
        try:
            if tuple_of(getattr(ours, name)) != tuple_of(value := getattr(fresh, name)):
                setattr(ours, name, value)
        except (TypeError, AttributeError, ValueError):  # it depends on something else that was set otherwise, or can't be set at all right now
            pass


def tuple_of(value):
    return value if isinstance(value, (str, int, float, bool, set)) else tuple(value)


def blur(lens, far, wide):
    """Opens a lens as wide as somebody would who wants only one thing sharp. far: how far off that is. wide: how much of the world the picture holds there, on which it depends how
    strong the same blur looks."""
    lens.use_dof, lens.focus_distance, lens.aperture_fstop = True, far, max(0.36 / wide, 0.01)


def blurred(dots, times):
    """Each dot as the mean of those around it, a few times over."""
    for _ in range(times):
        for axis in (0, 1):
            dots = (np.roll(dots, 1, axis) + dots + np.roll(dots, -1, axis)) / 3
    return dots
