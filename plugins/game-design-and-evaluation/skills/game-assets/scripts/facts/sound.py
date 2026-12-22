"""What it sounds like: the sound files that lie beside it, or the ones a .blend plays."""
from pathlib import Path
import re
import wave

from .fact import Known, Nothing, fact, np
from .say import listing

KINDS = {".wav", ".ogg", ".mp3", ".flac", ".opus", ".m4a", ".aif", ".aiff"}
MODELS = {".blend", ".glb", ".gltf", ".fbx", ".obj"}


def _words(name):
    """A name as words with a space around each, so that one name can be looked for in another: FoxBite_02 is fox bite 02, and Go isn't in cargo."""
    return " ".join(["", *re.findall(r"[^\W\d_]+|\d+", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name).lower()), ""])


def _files(m):
    """The sound files that belong to it: beside it or in a folder for sounds there, named after it, or after one of its movements and no other model there."""
    mine, clips = _words(m.path.stem), []
    try:
        clips = [_words(clip) for clip in m.clips.entries]
    except Exception:  # Blender can't open it, and then its own name has to do
        pass
    others = {_words(file.stem) for file in m.path.parent.iterdir() if file.suffix.lower() in MODELS} - {mine}
    near = [m.path.parent, *(m.path.parent / name for name in ("sounds", "sound", "audio", "sfx"))]
    named = lambda name: mine in name or any(clip in name for clip in clips) and not any(other in name for other in others)
    return sorted(file for place in near if place.is_dir() for file in place.iterdir() if file.suffix.lower() in KINDS and named(_words(file.stem)))


def _heard(m):
    """The WAV files among them as (file, how loud each moment is, moments a second), from 0 to 1."""

    def find():
        found = []
        for file in _files(m):
            if file.suffix.lower() != ".wav":
                continue
            try:
                with wave.open(str(file), "rb") as told:
                    width, sides, pace, data = told.getsampwidth(), told.getnchannels(), told.getframerate(), told.readframes(min(told.getnframes(), 60 * told.getframerate()))
            except (wave.Error, EOFError, OSError):
                continue
            if width == 1:
                level = (np.frombuffer(data, np.uint8).astype(float) - 128) / 128
            elif width == 3:
                level = (np.frombuffer(data, np.uint8).reshape(-1, 3).astype(np.int32) @ (1 << 8, 1 << 16, 1 << 24)).astype(np.int32) / 2**31
            else:
                level = np.frombuffer(data, f"<i{width}").astype(float) / 2 ** (8 * width - 1)
            if len(level) >= sides:
                found.append((file, np.abs(level[: len(level) // sides * sides].reshape(-1, sides)).max(1), pace))
        return found

    if not (heard := m.keep("heard", find)):
        raise Nothing("no WAV file of its own lies beside it, and others can't be listened to here" if _files(m) else "no sound lies beside it")
    return heard


@fact("sound", "Sounds", "sound files that belong to it, by their names", "count", "counted", tells=True, beware="Those beside it or in a folder called sounds that carry its name or the name of one of its movements")
def sounds(m):
    names = [file.name for file in _files(m)]
    if not names and m.path.suffix.lower() == ".blend":
        import bpy

        m.subject
        names = [Path(sound.filepath).name or sound.name for sound in bpy.data.sounds]
    return Known(len(names), "" if names else "none", listing(names, 5), skipped="" if names else "no sound lies beside it")


@fact("sound", "Movements without a sound", "clips no sound file is named after", "count", "counted", better="less", beware="An idle may be silent on purpose")
def movements_without_a_sound(m):
    if not m.clips.entries:
        raise Nothing("it has no movements")
    if not (files := _files(m)):
        raise Nothing("no sound lies beside it")
    silent = [name for name in m.clips.entries if not any(_words(name) in _words(file.stem) for file in files)]
    return Known(len(silent), note=listing(silent, 5))


@fact("sound", "Loudest moment", "how far below the loudest a file can hold its loudest moment is. 0 is as loud as it goes, and each 6 less is half as strong", "", "measured",
      beware="Of its WAV files. At 0 it was most likely cut off, which crackles")
def loudest_moment(m):
    each = {file.name: float(20 * np.log10(max(level.max(), 1e-6))) for file, level, _ in _heard(m)}
    top = max(each, key=each.get)
    return Known(round(each[top], 2), f"{each[top]:.1f} dB", f"in {top}", each)


@fact("sound", "Silence before it", "how long one waits for the sound after it starts to play. Over a twentieth of a second a hit feels late", "seconds", "measured", better="less", beware="Of its WAV files. Until it's a hundredth as strong as it ever gets")
def silence_before_it(m):
    each = {file.name: float(np.argmax(level > 0.01 * level.max()) / pace) if level.max() > 0 else len(level) / pace for file, level, pace in _heard(m)}
    top = max(each, key=each.get)
    return Known(each[top], note=f"in {top}" if each[top] > 0.001 else "", each=each)
