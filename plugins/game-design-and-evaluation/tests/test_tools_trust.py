"""What these commands never do: take along what a model only names, run what a kept folder brings, show one version for another, and delete or replace what somebody else made. Every one of these is
tried the way a person would run into it."""

import base64
import gzip
import html
import json
import ntpath
import os
from pathlib import Path
import pickle
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
import zlib

HERE = Path(__file__).resolve().parent
KIT = HERE.parent / "skills" / "game-assets" / "scripts"
sys.path.insert(0, str(KIT))
QUICK = "--quality", "draft", "--wide", "600"
SECRET = "a word that nobody may ever read"


class Rules(unittest.TestCase):
    """The same rules by themselves, for what is hard to come by otherwise. None of this needs Blender."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name).resolve()

    def test_what_is_open_elsewhere_stays_and_it_is_said_why(self):
        """Only Windows holds on to a file like that, and it says the same where somebody just may not write there. Elsewhere it's never that."""
        import signing

        page = self.work / "fox.png"
        signing.note("show.py 0123456789abcdef 1", page)
        for system, says in ("win32", r"fox\.png stays as it was \(Access is denied\)\. Most likely it's open in another program.* -o$"), ("linux", r"^\[Errno 13\] Access is denied"):
            with mock.patch.object(signing.os, "replace", side_effect=PermissionError(13, "Access is denied")), mock.patch.object(signing.sys, "platform", system):
                with self.assertRaisesRegex((RuntimeError, OSError), says):
                    signing.note("show.py 0123456789abcdef 2", page)
            self.assertEqual([path.name for path in self.work.iterdir()], ["fox.png"])
            self.assertTrue(page.read_text().endswith(" 1"))

    def test_only_what_lies_in_a_models_own_folder_is_its_own(self):
        import belongings

        home = self.work / "models" / "fox"
        for file in home / "skin.png", home / "textures" / "a b.png", home / ".keys" / "id", home / ".env", self.work / "models" / "foxes.png", self.work / "secret.png":
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(b"dots")
        model = home / "Fox.gltf"
        for name in "skin.png", "./skin.png", "textures/a b.png", "textures/../skin.png", "gone.png", str(home / "skin.png"):
            self.assertEqual(belongings.own(model, name), Path(os.path.normpath(home / name)), name)
        others = ["../foxes.png", "../../secret.png", "textures/../../foxes.png", str(self.work / "secret.png"), "/dev/zero", ".env", ".keys/id", "textures", ".", "", "a\0b", "x" * 5000]
        if hasattr(os, "symlink") and os.name != "nt":
            (home / "link.png").symlink_to(self.work / "secret.png")
            (home / "shelf").symlink_to(self.work)
            (home / "alias.png").symlink_to(home / "skin.png")
            (self.work / "fox").symlink_to(home)
            os.mkfifo(home / "pipe.png")
            others += ["link.png", "shelf/secret.png", "pipe.png"]
            self.assertEqual(belongings.own(model, "alias.png"), home / "alias.png")
            self.assertEqual(belongings.own(self.work / "fox" / "Fox.gltf", "skin.png"), self.work / "fox" / "skin.png")  # whichever way somebody took there
            self.assertIsNotNone(belongings.own(self.work / "fox" / "Fox.gltf", str(home / "skin.png")))
        for name in others:
            self.assertIsNone(belongings.own(model, name), name[:40])
        for name, head in {"a.png": b"\x89PNG\r\n\x1a\n", "b.jpg": b"\xff\xd8\xff\xe0", "c.webp": b"RIFF\0\0\0\0WEBPVP8 ", "d": b"\x89PNG\r\n\x1a\n", "e.tga": b"\0\0\2", "f.bin": b"numbers"}.items():
            (home / name).write_bytes(head)
            self.assertEqual([belongings.named(model, name, what) for what in ("images", "buffers")], [None, home / name] if name == "f.bin" else [home / name, None], name)
        for name, head in {"diary.txt": b"dear diary", "voice.png": b"RIFF\0\0\0\0WAVEfmt ", "key": b"-----BEGIN"}.items():  # what's in the same folder and is neither
            (home / name).write_bytes(head)
            self.assertEqual([belongings.named(model, name, what) for what in ("images", "buffers")], [None, None], name)
        self.assertEqual([belongings.named(model, name, what) for name, what in (("gone.png", "images"), ("gone.bin", "buffers"))], [home / "gone.png", home / "gone.bin"])
        for name in "secret.png", "data:/../../secret.png", "%2e%2e/secret.png":
            self.assertTrue(belongings.lies_beside(name), name)
        self.assertEqual(belongings.lies_beside("data:image/png;base64,AAAA"), "")

    def test_no_file_on_another_drive_or_another_computer_is_its_own(self):
        import belongings

        with mock.patch.multiple(os, path=ntpath, sep="\\", getcwd=lambda: "C:\\work"):
            for name in "D:\\skin.png", "\\\\server\\share\\skin.png", "..\\skin.png", "C:skin.png\\..\\..\\..\\x.png", "/skin.png":
                self.assertIsNone(belongings.own("C:\\fox\\Fox.gltf", name), name)
            self.assertEqual(belongings.near("D:\\pages\\Fox.png"), "D:\\pages\\Fox.png")
            self.assertEqual(belongings.near("C:\\work\\pages\\Fox.png"), "pages\\Fox.png")

    def test_a_page_carries_nothing_that_its_model_does_not_wear(self):
        """A single triangle, whose file is written out by hand."""
        from photo import carrying

        home = self.work / "fox"
        home.mkdir()
        dots = {name: carrying.GONE[:-1] + bytes([i]) for i, name in enumerate(("worn", "spare", "secret"))}
        for name in "worn", "spare":
            (home / f"{name}.png").write_bytes(dots[name])
        (self.work / "secret.png").write_bytes(dots["secret"])
        (home / "letter.png").write_bytes(SECRET.encode())
        points = struct.pack("<9f", 0, 0, 0, 1, 0, 0, 0, 1, 0)
        (home / "Fox.bin").write_bytes(points + b"a word that isn't used")
        texture = lambda i: dict(pbrMetallicRoughness=dict(baseColorTexture=dict(index=i)))
        told = dict(asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=[0])], nodes=[dict(mesh=0), dict(mesh=1)],
                    meshes=[dict(primitives=[dict(attributes=dict(POSITION=0), material=i) for i in (0, 2, 3)]), dict(primitives=[dict(attributes=dict(POSITION=1), material=1)])],  # the second is in no scene
                    materials=[texture(i) for i in range(4)], textures=[dict(source=i) for i in range(4)], images=[dict(uri=uri) for uri in ("worn.png", "spare.png", "../secret.png", "letter.png")],
                    accessors=[dict(bufferView=0, componentType=5126, count=3, type="VEC3"), dict(bufferView=1, componentType=5121, count=7, type="VEC3")],
                    bufferViews=[dict(buffer=0, byteLength=36), dict(buffer=0, byteOffset=36, byteLength=22)], buffers=[dict(byteLength=58, uri="Fox.bin")])
        (home / "Fox.gltf").write_text(json.dumps(told), encoding="utf-8")
        inside, blobs = carrying.read(home / "Fox.gltf")
        data = carrying.written(inside, blobs)
        self.assertIn(points, data)
        self.assertIn(dots["worn"], data)
        for other in dots["spare"], dots["secret"], SECRET.encode(), b"a word that isn't used":
            self.assertNotIn(other, data)
        self.assertEqual(len(inside["images"]), 3)  # its own, and a dot in the place of each that it can't have
        self.assertEqual([inside["images"][texture["source"]]["mimeType"] for texture in inside["textures"]], ["image/png"] * 3)
        told["buffers"][0]["uri"] = "../Fox.bin"
        shutil.copy(home / "Fox.bin", self.work)
        (home / "Fox.gltf").write_text(json.dumps(told), encoding="utf-8")
        with self.assertRaisesRegex(Exception, "isn't opened for it"):
            carrying.read(home / "Fox.gltf")

    def test_only_what_these_commands_made_goes_when_a_kept_folder_is_tidied(self):
        from photo.shelf import Shelf

        basis, mark = "a" * 16, "b" * 32
        ours = f"readings/{basis}-{mark}.json", f"readings/{basis}-{mark}.npz", f"pictures/{basis}-{mark}-8x8.png", f"turned/{basis}-{mark}.glb", f"films/{basis}-{mark}/00001.png"
        older = [name.replace(basis, "c" * 16) for name in ours]
        theirs = "model.blend", "sub/notes.txt", "readings/notes.json", "pictures/me.png", f"{'c' * 16}-{mark}.json", f"films/{'c' * 16}-{mark}/notes.txt", "films/holiday/00001.png", f"pictures/mine/{'c' * 16}-{mark}-8x8.png"
        for name in (*ours, *older, *theirs):
            (self.work / "kept" / name).parent.mkdir(parents=True, exist_ok=True)
            (self.work / "kept" / name).write_bytes(b"dots")
        shelf = Shelf(self.work / "kept", basis, self.work)
        there = lambda: {path.relative_to(self.work / "kept").as_posix() for path in (self.work / "kept").rglob("*") if path.is_file()}
        shelf.tidy()
        self.assertEqual(there(), {*ours, *theirs})
        shelf.tidy(most=3)
        self.assertEqual(there(), set(theirs))
        self.assertFalse((self.work / "kept" / "films" / f"{basis}-{mark}").exists())

    def test_a_picture_of_somebodys_is_no_place_for_marks(self):
        (self.work / "design.png").write_bytes(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR\0\0\1\0\0\0\1\0")
        points = "view front = design.png\n" + "".join(f"point p{i} {i} 0 {i * i}\nfront p{i} {i * 9} {i * 7}\n" for i in range(6))
        (self.work / "points.txt").write_text(points, encoding="utf-8")
        mine = self.work / "measured.png"
        mine.write_bytes(b"a drawing of somebody's own, that has nothing to do with it, and is longer than a mark" * 2)
        done = subprocess.run([sys.executable, KIT / "sight.py", "points.txt", "-o", "measured.json"], cwd=self.work, text=True, capture_output=True, timeout=60, env=dict(os.environ, BLENDER="none"))
        self.assertIn("measured.png is there already, and these commands didn't make it", done.stderr)
        self.assertEqual(len(mine.read_bytes()), 172)

    def test_what_changes_while_it_is_read_is_read_again(self):
        import belongings

        skins = []
        for name in "one", "other":
            model, skin = self.work / name / "Fox.gltf", self.work / name / "skin.png"
            model.parent.mkdir()
            model.write_text('{"asset": {"version": "2.0"}, "images": [{"uri": "skin.png"}]}', encoding="utf-8")
            skin.write_bytes(b"\x89PNG, as it was")
            os.utime(skin, (time.time() + 36000,) * 2)  # it comes out of an archive that was packed further east, where it's tomorrow already
            began = time.time()
            self.assertTrue(belongings.unchanged(model, belongings.marks(model, belongings.of_a_game_file(model), began)))
            time.sleep(0.1)
            skin.write_bytes(b"\x89PNG, painted anew as the " + name.encode())  # while the model was being opened
            skins.append(belongings.marks(model, belongings.of_a_game_file(model), began))
            self.assertFalse(belongings.unchanged(model, skins[-1]))
            self.assertTrue(belongings.unchanged(model, belongings.marks(model, belongings.of_a_game_file(model), time.time())))
        self.assertNotEqual(*skins)  # and still nobody takes one for the other

    def test_whatever_a_model_could_be_made_of_is_asked_for_again(self):
        """What wasn't there, or wasn't to be opened, can be put right without a change in the model itself, as somebody does who follows what they're told."""
        import belongings

        model, away, png = self.work / "own" / "Fox.gltf", self.work / "elsewhere" / "skin.png", b"\x89PNG and so on"
        for path in model, away:
            path.parent.mkdir()
        away.write_bytes(png)
        model.write_text(json.dumps(dict(asset=dict(version="2.0"), images=[dict(uri="skin.png"), dict(uri="../elsewhere/skin.png")])), encoding="utf-8")
        skin, marks = model.with_name("skin.png"), lambda: belongings.marks(model, belongings.of_a_game_file(model))
        ways = {"it's a text that stands for it until somebody fetches it": lambda: skin.write_text("version https://git-lfs.github.com/spec/v1", encoding="utf-8"), "there's nothing": lambda: None}
        if hasattr(os, "symlink") and os.name != "nt":
            ways["it leads somewhere else"] = lambda: skin.symlink_to(away)
        for name, spoil in ways.items():
            with self.subTest(name):
                skin.unlink(missing_ok=True)
                spoil()
                was = json.loads(json.dumps(marks()))
                self.assertTrue(belongings.unchanged(model, was))
                self.assertFalse(any(was[file] for file in was if file))
                skin.unlink(missing_ok=True)
                skin.write_bytes(png)
                self.assertFalse(belongings.unchanged(model, was))
        for copies in ("Fox_lod1.glb",), ("Fox_lod1.glb", "Fox_lod3.glb"), ("Fox_collision.glb", "Fox_lod1.glb", "Fox_lod3.glb"), ("Fox_lod3.glb",):  # which can come and go in any order
            was = marks()
            for path in model.parent.glob("*.glb"):
                path.unlink()
            for copy in copies:
                model.with_name(copy).write_bytes(b"a lighter one")
            self.assertFalse(belongings.unchanged(model, was), copies)
            self.assertTrue(belongings.unchanged(model, marks()))

    def test_every_command_knows_what_the_others_made(self):
        """A page about a model is no design that it was made from, although it can lie beside it and be older."""
        import look
        import signing

        chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        model, page, sheet, design = (self.work / name for name in ("Fox.glb", "Fox.png", "sheet.png", "drawing.png"))
        for picture in page, sheet, design:
            notes = signing.notes(signing.mark([model], page)) if picture == page else []
            said = [chunk(b"tEXt", f"{name}\0{text}".encode()) for name, text in notes]
            picture.write_bytes(b"".join([b"\x89PNG\r\n\x1a\n", chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)), *said, chunk(b"IDAT", zlib.compress(b"\0\1\2\3")), chunk(b"IEND", b"")]))
        signing.sign(sheet)
        model.write_bytes(b"a model that was saved last")
        os.utime(design, (1, 1)), os.utime(page, (2, 2)), os.utime(sheet, (3, 3))
        self.assertEqual(look.drawings(model), [design])
        self.assertEqual([signing.theirs(picture) for picture in (page, sheet, design)], [False, False, True])
        self.assertTrue(signing.taken(sheet, signing.mark([model], sheet)))  # which only goes where somebody asks for that name
        sheet.write_bytes(sheet.read_bytes().replace(b"IDAT", b"IDAt"))
        self.assertTrue(signing.theirs(sheet))  # once somebody has painted on it

    def test_a_page_is_known_by_its_models_and_where_they_lie(self):
        import signing

        one, other = (signing.mark([self.work / folder / "Fox.glb"], self.work / "Fox.png") for folder in ("a", "b"))
        self.assertNotEqual(one, other)
        self.assertEqual(one, signing.mark([self.work / "moved" / "a" / "Fox.glb"], self.work / "moved" / "Fox.png"))
        page = self.work / "Fox.png"
        page.write_text(one, encoding="utf-8")
        self.assertEqual((signing.theirs(page), signing.taken(page, one), signing.taken(page, other)), (False, False, True))
        self.assertEqual((signing.free(page, one).name, signing.free(page, other).name), ("Fox.png", "Fox-2.png"))
        page.write_text("something else", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "these commands didn't make it, so it stays"):
            signing.note("a page", page)
        self.assertEqual(page.read_text(encoding="utf-8"), "something else")


class Run(unittest.TestCase):
    """What the others here share: a folder of models, and the commands run in it."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.work = Path(cls.tmp.name).resolve()
        subprocess.run([sys.executable, KIT / "run.py", HERE / "trust" / "models.py", cls.work], check=True, capture_output=True, timeout=600)

    def run_(self, *args, ok=True, script="show.py", cwd=None):
        done = subprocess.run([sys.executable, KIT / script, *map(str, args)], text=True, capture_output=True, cwd=cwd or self.work, timeout=1500)
        said = done.stdout + done.stderr
        self.assertNotIn("Traceback", said)
        if ok is not None:
            self.assertEqual(done.returncode == 0, ok, said)
        return said

    def words(self, page):
        """Every line of words on a page for a browser, as laid out for a wide window."""
        wide = Path(self.work, page).read_text(encoding="utf-8").split('<svg class="page p1"')[0]
        return [html.unescape(line).replace("\u2019", "'") for line in re.findall(r"<text[^>]*>([^<]*)</text>", wide)]

    def carried(self, page):
        """The models in a page, as (what each says of itself, all its bytes)."""
        out = []
        for held in re.findall(r'data-model="[^"]*">([^<]*)<', Path(self.work, page).read_text(encoding="utf-8")):
            data = gzip.decompress(base64.b64decode(held))
            out.append((json.loads(data[20 : 20 + int.from_bytes(data[12:16], "little")]), data))
        return out

    def seen(self, page):
        """The strong colours in a picture."""
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / "show" / "seen.py", self.work / page], text=True, capture_output=True, timeout=600)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return {line.split()[1] for line in done.stdout.splitlines() if line.startswith("SEEN") and float(line.split()[2]) > 0.01}

    def readings(self, kept):
        """What a page that was kept went by for each of its models, as {its file: that}, if it was made with a picture to match."""
        read = [json.loads(path.read_text(encoding="utf-8")) for path in Path(self.work, kept, "readings").glob("*.json")]
        return {Path(one["file"]).name: one for one in read if isinstance(one, dict) and one.get("pictured")}

    def hues(self, colours):
        """The strong colours among those of a model, by name, where they make up a tenth of what's seen of it."""
        found = set()
        for text, share in colours:
            each = [int(text[i : i + 2], 16) for i in (1, 3, 5)]
            strong = tuple(value > max(each) / 2 for value in each)
            found |= {{(True, False, False): "red", (False, True, False): "green", (False, False, True): "blue", (True, True, False): "yellow"}.get(strong, "none")} if share > 0.1 else set()
        return found

    def folder(self, name, *files):
        """A folder of its own with copies of some of the models and what lies beside them."""
        home = self.work / name
        home.mkdir()
        for file in files:
            (shutil.copytree if (self.work / file).is_dir() else shutil.copy)(self.work / file, home / Path(file).name)
        return home


class TakenAlong(Run):
    """What a model names doesn't have to be its own."""

    def secrets(self):
        return SECRET.encode(), SECRET[::-1].encode(), (self.work / "secret.png").read_bytes()

    def test_a_page_takes_along_only_what_lies_with_its_model_and_what_that_wears(self):
        for name, says in dict(Letter="../secret.png", Whole=str(self.work / "secret.png"), Coded="../secret.png", Linked="link.png", Dressed="secret.png", Slashed="textures/../../secret.png").items():
            with self.subTest(name):
                told = self.run_(f"guest/{name}.gltf", "-o", f"{name}.html", f"{name}.png", "--parts", "cover", "--look", "white", *QUICK)
                (inside, data), = self.carried(f"{name}.html")
                for secret in self.secrets():
                    self.assertFalse(secret in data, "somebody's own file lies in the page")
                self.assertEqual(len(inside["images"]), 2)  # its own, and one that stands for what it didn't get
                self.assertIn((self.work / "guest" / "textures" / "own.png").read_bytes(), data)
                colours = self.seen(f"{name}.png")
                self.assertIn("green", colours)
                self.assertNotIn("yellow", colours)  # and what wears the other shows pink, as with any picture that isn't there
                self.assertRegex(told, rf"{name}: 3 of the files it names aren't opened, since only .*{re.escape(says)}.*diary\.txt")
                self.assertRegex(" ".join(self.words(f"{name}.html")), rf"{Path(says).name}\S* .*aren't shown, since only pictures from the model's own folder are\.")

    def test_a_model_from_windows_keeps_its_pictures(self):
        """There a folder is told from what's in it by a backslash, and programs write that into their files."""
        told = self.run_("guest/Windows.gltf", "-o", "windows.html", "windows.png", "--parts", "cover", "--look", "white", *QUICK)
        self.assertNotRegex(told, "isn't opened|aren't opened|can't be found")
        (_, data), = self.carried("windows.html")
        self.assertIn((self.work / "guest" / "textures" / "own.png").read_bytes(), data)
        self.assertEqual({"green", "yellow", "magenta"} & self.seen("windows.png"), {"green"})

    def test_a_model_that_cannot_do_without_a_file_from_elsewhere_is_not_opened(self):
        told = self.run_("guest/Far.gltf", "-o", "far.html", "--parts", "cover", *QUICK, ok=False)
        self.assertRegex(told, r"Far\.gltf needs \.\./far\.bin, and only .* is opened for one, inside its own folder")
        self.assertFalse((self.work / "far.html").exists())

    def test_no_kind_of_file_brings_a_picture_from_elsewhere(self):
        for file in "Cup.obj", "Mug.obj", "Jar.fbx", "Urn.usda", "Tiles.usda":
            if not (self.work / "guest" / file).is_file():
                continue
            with self.subTest(file):
                name = Path(file).stem
                told = self.run_(f"guest/{file}", "-o", f"{name}.html", "--parts", "cover", "--look", "white", *QUICK)
                (_, data), = self.carried(f"{name}.html")
                self.assertFalse(self.secrets()[2] in data, "somebody's own picture lies in the page")
                self.assertIn((self.work / "guest" / "textures" / "own.png").read_bytes(), data)
                self.assertRegex(told, rf"{name}: 1 of the files it names isn't opened.*{'secret' if name != 'Tiles' else 'scan'}\.")

    def test_the_other_commands_open_nothing_from_elsewhere_either(self):
        for file in "Letter.gltf", "Cup.obj":
            with self.subTest(file):
                name = Path(file).stem
                told = self.run_(f"guest/{file}", "-o", f"{name}-look.png", "--as", "flat", script="look.py", ok=None)
                self.assertRegex(told, r"secret\.png.*isn't opened, though the model names it")
                told = self.run_(f"guest/{file}", "-o", f"{name}-game", script="game.py", ok=None)
                self.assertRegex(told, r"secret\.png.*isn't opened, though the model names it")
                sheet, = (self.work / f"{name}-game" / "textures").glob("*_color.*")
                colours = self.seen(sheet.relative_to(self.work))
                self.assertIn("green", colours)
                self.assertNotIn("yellow", colours)

    def test_a_blender_file_wears_what_it_likes_and_that_is_said(self):
        told = self.run_("guest/Vase.blend", "-o", "vase.png", "vase.html", "--parts", "cover", "--look", "white", *QUICK)
        self.assertRegex(told, r"Vase wears .*from outside its own folder.*secret\.png")
        self.assertLessEqual({"green", "yellow"}, self.seen("vase.png"))
        self.assertIn("secret.png comes from outside the model's folder and can be seen here.", " ".join(self.words("vase.html")))  # for whoever passes the page on
        self.assertNotIn("sketch", told)  # which it names as well, and which can't be seen
        for name in "Globe", "Rock":  # by another node, and as the shape of it
            with self.subTest(name):
                told = self.run_(f"guest/{name}.blend", "-o", f"{name}.html", "--parts", "cover", *QUICK)
                self.assertRegex(told, rf"{name} wears .*from outside its own folder.*secret\.png")
                self.assertIn("secret.png comes from outside the model's folder and can be seen here.", " ".join(self.words(f"{name}.html")))

    def test_nodes_in_a_blender_file_read_no_text(self):
        """Not even one that lies beside it. Whoever fetches a model may have it lie among anything."""
        for name, text in ("Reads", "secret"), ("Diary", "diary"):
            with self.subTest(name):
                told = self.run_(f"guest/{name}.blend", "-o", f"{name}.html", "--parts", "numbers", "--numbers", "triangles", *QUICK)
                self.assertRegex(told, r"triangles 12\b")  # and not a cube more for each letter
                self.assertRegex(told, rf"{name}: 1 of the files it names isn't opened.*{text}\.txt")


class Versions(Run):
    """A model is its own file and all that it's made of."""

    def test_two_versions_that_differ_only_in_what_lies_beside_them_are_told_apart(self):
        self.run_("Before=before/Fox.gltf", "After=after/Fox.gltf", "-o", "foxes.html", "foxes.png", "--parts", "cover", "numbers", "--numbers", "size", "--view", "front", "--look", "white", *QUICK)
        words = self.words("foxes.html")
        self.assertIn("1.00 m", " ".join(words))
        self.assertIn("3.00 m", " ".join(words))
        self.assertLessEqual({"red", "blue"}, self.seen("foxes.png"))
        first, second = self.carried("foxes.html")
        self.assertNotEqual(first[1], second[1])
        self.run_("Before=before/Hen.obj", "After=after/Hen.obj", "-o", "hens.png", "--parts", "cover", "--view", "front", "--look", "white", *QUICK)
        self.assertLessEqual({"red", "blue"}, self.seen("hens.png"))

    def test_a_set_up_is_chosen_for_both_of_two_such_versions(self):
        """One camera for both has to stand as far off as the larger one takes, whichever comes first."""
        shot = "--parts", "photo", "--light", "catalogue", "--view", "front", "--shape", "1:1", "--quality", "draft", "--wide", "300"
        self.run_("Before=before/Fox.gltf", "After=after/Fox.gltf", "-o", "one.png", *shot)
        self.run_("After=after/Fox.gltf", "Before=before/Fox.gltf", "-o", "other.png", *shot)
        self.assertLessEqual({"red", "blue"}, self.seen("one.png"))
        self.assertLessEqual({"red", "blue"}, self.seen("other.png"))

    def test_a_change_in_anything_a_model_is_made_of_is_noticed(self):
        for file, beside, tells in ("Fox.gltf", "parts/Fox.bin", "3.00 m"), ("Fox.gltf", "skin.png", ""), ("Hen.obj", "Hen.mtl", ""):
            with self.subTest(beside):
                home = self.folder(f"changed-{Path(beside).stem}-{Path(beside).suffix[1:]}", "before")
                asked = f"before/{file}", "-o", "page.html", "page.png", "--parts", "cover", "numbers", "--numbers", "size", "--view", "front", "--look", "white", "--keep", *QUICK
                self.run_(*asked, cwd=home)
                self.assertNotIn("reading", self.run_("page.show", "-o", "same.html", cwd=home))
                was = (home / "before" / beside).stat()
                shutil.copy(self.work / "after" / beside, home / "before" / beside)
                os.utime(home / "before" / beside, ns=(was.st_atime_ns, was.st_mtime_ns))  # as when both come out of one archive
                self.assertIn("reading 1 model", self.run_("page.show", "-o", "page.html", "page.png", cwd=home))
                if tells:
                    self.assertIn(tells, " ".join(self.words(home / "page.html")))
                else:
                    self.assertIn("blue", self.seen(home / "page.png"))

    def test_what_is_put_right_is_noticed(self):
        """A picture that isn't there or isn't opened can come later, under the name that the model has for it."""
        real = self.work / "secret.png"
        ways = {"after/Fox.gltf": ("skin.png", "blue", dict(text=lambda path: path.write_text("version https://git-lfs.github.com/spec/v1", encoding="utf-8"), gone=lambda path: None)),
                "guest/Cup.obj": ("textures/own.png", "green", {})}
        if hasattr(os, "symlink") and os.name != "nt":
            for *_, some in ways.values():
                some["link"] = lambda path: path.symlink_to(real)
        for file, (picture, hue, some) in ways.items():
            for name, spoil in some.items():
                with self.subTest(file, spoilt=name):
                    home = self.folder(f"right-{Path(file).stem}-{name}", Path(file).parts[0])
                    path = home / Path(file).parent / picture
                    data = path.read_bytes()
                    path.unlink()
                    spoil(path)
                    self.run_(file, "-o", "page.png", "--parts", "cover", "--view", "front", "--look", "white", "--keep", *QUICK, cwd=home)
                    self.assertNotIn(hue, self.seen(home / "page.png"))
                    path.unlink(missing_ok=True)
                    path.write_bytes(data)
                    self.assertIn("reading 1 model", self.run_("page.show", "-o", "page.png", cwd=home))
                    self.assertIn(hue, self.seen(home / "page.png"))

    def test_files_from_tomorrow_are_told_apart_and_read_once(self):
        """An archive only says what time it was where somebody packed it, so what comes from further east can seem to be from tomorrow."""
        home = self.folder("tomorrow", "before")
        shutil.copytree(home / "before", home / "after")
        shutil.copy(self.work / "after" / "skin.png", home / "after" / "skin.png")
        for path in home.rglob("*"):
            os.utime(path, (time.time() + 36000,) * 2)
        self.run_("Before=before/Fox.gltf", "After=after/Fox.gltf", "-o", "page.png", "--parts", "cover", "--view", "front", "--look", "white", "--keep", *QUICK, cwd=home)
        self.assertLessEqual({"red", "blue"}, self.seen(home / "page.png"))
        self.assertNotIn("reading", self.run_("page.show", "-o", "again.png", cwd=home))

    def test_an_inspection_shows_what_was_asked_for_and_in_that_order(self):
        home = self.folder("turned-round", "before", "after")
        short = "--inspect", "-o", "look", "--quality", "draft", "--seconds", "2", "--fps", "4"
        self.run_("Before=before/Fox.gltf", "After=after/Fox.gltf", *short, cwd=home)
        sheet = home / "look" / "sheet.png"
        first = sheet.read_bytes()
        self.run_("After=after/Fox.gltf", "Before=before/Fox.gltf", *short, cwd=home)
        self.assertFalse(sheet.read_bytes() == first, "Before still stands where After belongs")
        self.assertLessEqual({"red", "blue"}, self.seen(sheet))
        self.run_("before/Fox.gltf", *short, cwd=home)
        self.assertEqual({"red", "blue"} & self.seen(sheet), {"red"})

    def test_what_is_seen_through_something_counts(self):
        """Leaves are cards that are mostly cut away, and a case of glass hides hardly anything of what's in it."""
        self.run_("Die0.glb", "-o", "through.png", "--parts", "photo", "--view", "front", "--look", "white", "--quality", "draft", "--wide", "300")
        told = self.run_("Die1.glb", "Veil.gltf", "Twig.gltf", "Case.gltf", "-o", "through.html", "--match", "through.png", "--parts", "cover", "--keep", *QUICK)
        self.assertNotIn("left out", told)
        read = self.readings("through.show")
        self.assertEqual([read[name]["pictured"][0]["around"] % 360 for name in ("Die1.glb", "Veil.gltf")], [270, 270])
        hues = {name: self.hues(one["colours"]) for name, one in read.items()}
        self.assertGreater(len(hues["Die1.glb"]), 1)
        self.assertEqual(hues["Veil.gltf"], hues["Die1.glb"])
        self.assertEqual(hues["Twig.gltf"], {"red", "green"})
        self.assertEqual(self.hues(read["Case.gltf"]["colours"][:1]), {"red"})  # and only then the glass itself, a little of which shows all round

    def test_a_kept_comparison_sees_new_paint_on_one_of_two(self):
        """Painting it again and looking again is how people work."""
        home = self.folder("painted", "before")
        shutil.copytree(home / "before", home / "after")
        asked = "Before=before/Fox.gltf", "After=after/Fox.gltf", "-o", "page.html", "page.png", "--parts", "cover", "changed", "numbers", "--numbers", "colours", "--view", "front", "--look", "white", "--keep", *QUICK
        self.run_(*asked, cwd=home)
        self.assertIn("After looks the same", " ".join(self.words(home / "page.html")))
        self.assertNotIn("blue", self.seen(home / "page.png"))
        shutil.copy(self.work / "after" / "skin.png", home / "after" / "skin.png")
        told = self.run_(*asked, cwd=home)
        words = " ".join(self.words(home / "page.html"))
        self.assertNotIn("looks the same", words)
        self.assertTrue(80 < int(re.search(r"After looks different on (\d+)% of what you see", words)[1]) <= 100, words)
        self.assertLessEqual({"red", "blue"}, self.seen(home / "page.png"))
        self.assertEqual(len(set(re.findall(r"colours (#\w{6})", told))), 2)

    def test_a_reading_that_failed_is_not_passed_off_as_the_last_one(self):
        home = self.folder("failed", "before")
        self.run_("before/Fox.gltf", "-o", "page.html", "--parts", "numbers", "--keep", *QUICK, cwd=home)
        whole = (home / "before" / "parts" / "Fox.bin").read_bytes()
        (home / "before" / "parts" / "Fox.bin").write_bytes(whole[:40])
        page = (home / "page.html").read_bytes()
        for _ in range(2):  # and a second look doesn't take it for settled
            self.assertRegex(self.run_("page.show", "-o", "page.html", cwd=home, ok=False), r"Fox\.gltf: Blender can't open Fox\.gltf: .*buffer")
        self.assertEqual((home / "page.html").read_bytes(), page)
        (home / "before" / "parts" / "Fox.bin").write_bytes(whole)
        self.run_("page.show", "-o", "page.html", cwd=home)
        self.assertIn("1.00 m", " ".join(self.words(home / "page.html")))

    def test_what_was_taken_of_a_model_while_somebody_saved_it_is_not_kept(self):
        """Its pictures show whatever lay there at the moment, also where all of it is as it was before once they're done."""
        home = self.folder("saved", "before")
        skin, blue = home / "before" / "skin.png", (self.work / "after" / "skin.png").read_bytes()
        red = skin.read_bytes()
        asked = [sys.executable, KIT / "show.py", "before/Fox.gltf", "-o", "page.png", "--parts", "cover", "around", "--view", "front", "--look", "white", "--keep", *QUICK]
        with subprocess.Popen(asked, cwd=home, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as job:
            told = ""
            for line in job.stdout:
                told += line
                if line.startswith("taking"):
                    skin.write_bytes(blue)
        self.assertEqual(job.returncode, 0, told)
        self.assertRegex(told, r"Fox\.gltf was saved again while its pictures were taken")
        skin.write_bytes(red)
        self.run_("page.show", "-o", "page.png", cwd=home)
        self.assertEqual({"red", "blue"} & self.seen(home / "page.png"), {"red"})

    def test_a_kept_page_moves_along_with_its_model(self):
        home = self.folder("here", "before")
        self.run_("before/Fox.gltf", "-o", "page.html", "--parts", "cover", "--keep", *QUICK, cwd=home)
        home = home.rename(self.work / "there")
        told = self.run_("page.show", "-o", "again.html", "--title", "Moved", cwd=home)
        self.assertNotIn("reading", told)
        self.assertNotIn("taking", told)

    def test_several_models_find_the_side_that_a_picture_shows_at_the_same_time(self):
        """Each Blender has a place of its own for the pictures it goes by. That two of them take each other's shows only now and then, so what they once shared is out of the way here."""
        self.run_("Die0.glb", "-o", "drawn.png", "--parts", "photo", "--view", "front", "--look", "white", "--quality", "draft", "--wide", "300")
        self.run_("Die0.glb", "-o", "dice.html", "--parts", "cover", "--keep", *QUICK)
        kept = self.work / "dice.show" / "readings"
        (kept / "glance.png").mkdir()
        told = self.run_(*(f"Die{i}.glb" for i in range(4)), "-o", "dice.html", "--match", "drawn.png", "--parts", "cover", "--keep", "--jobs", "4", *QUICK)
        self.assertNotIn("left out", told)
        found = {name: one["pictured"][0]["around"] % 360 for name, one in self.readings("dice.show").items()}
        self.assertEqual(found, {"Die0.glb": 0, "Die1.glb": 270, "Die2.glb": 180, "Die3.glb": 90})

    def test_a_page_hangs_on_no_noise(self):
        """What it says, how it's laid out and what colours it wears comes from what the models are made of. The pictures are drawn by another engine here, and their noise falls another way."""
        pages = []
        for name, *how in ("one", "--engine", "cpu", "--seed", "1"), ("two", "--seed", "2"):
            told = self.run_("Quilt.glb", "-o", f"{name}.html", "--parts", "cover", "around", "layers", "size", "numbers", *how, *QUICK)
            page = (self.work / f"{name}.html").read_text(encoding="utf-8")
            self.assertGreater(page.count("data:image/webp;base64,"), 10)
            pages.append((re.sub(r"data:image/webp;base64,[A-Za-z0-9+/=]+", "a picture", page), re.search("settled by itself: .*", told).group(0)))
        self.assertTrue(pages[0] == pages[1], "the pages differ in more than their pictures")


class Boom:
    """Whoever unpickles this makes a file."""

    def __init__(self, path):
        self.path = path

    def __reduce__(self):
        return open, (self.path, "w")


class KeptFolders(Run):
    """A folder that pictures are kept in may come from somebody else, and may hold what's somebody else's."""

    def test_a_kept_folder_runs_nothing(self):
        asked = "Before=before/Fox.gltf", "After=after/Fox.gltf", "-o", "two.png", "--parts", "photo", "--light", "catalogue", "--shape", "1:1", "--quality", "draft", "--wide", "300"
        self.run_(*asked, "--keep")
        ran = self.work / "it ran"
        for path in (self.work / "two.show" / "readings").iterdir():
            if path.suffix != ".json":
                path.write_bytes(pickle.dumps(Boom(str(ran))))
        for path in (self.work / "two.show" / "pictures").iterdir():
            path.unlink()
        self.run_("two.show", "-o", "two.png", ok=None)
        self.assertFalse(ran.exists(), "something out of the kept folder was run")
        self.run_("two.show", "-o", "two.png", "--fresh")
        self.assertLessEqual({"red", "blue"}, self.seen("two.png"))

    def test_nothing_that_is_somebody_elses_is_deleted_or_replaced(self):
        home = self.folder("mine", "before")
        asked = "before/Fox.gltf", "-o", "page.png", "--parts", "cover", "--keep", *QUICK
        kept = home / "page.show"
        self.run_(*asked, cwd=home)
        mine = {"model.blend": b"years of work", "sub/notes.txt": b"my notes", "readings/notes.json": b"{}", "pictures/me.png": b"a picture of mine", "films/holiday/00001.png": b"the beach", "readings/glance.png": b"a look"}
        for name, data in mine.items():
            (kept / name).parent.mkdir(parents=True, exist_ok=True)
            (kept / name).write_bytes(data)
        old = kept / "pictures" / f"{'0' * 16}-{'1' * 32}-20x20.png"  # what other code than this has made
        old.write_bytes(b"old")
        self.run_("page.show", "--match", self.work / "guest" / "textures" / "own.png", "--title", "Fox", "-o", "page.png", cwd=home)
        self.assertEqual({name: (kept / name).read_bytes() for name in mine if (kept / name).is_file()}, mine)
        self.assertFalse(old.exists())

    def test_a_folder_that_somebody_else_made_is_not_taken(self):
        home = self.folder("taken", "before")
        (home / "page.show").mkdir()
        (home / "page.show" / "model.blend").write_bytes(b"years of work")
        told = self.run_("before/Fox.gltf", "-o", "page.png", "--parts", "cover", "--keep", *QUICK, cwd=home, ok=False)
        self.assertRegex(told, r"page\.show is there already, and these commands didn't make it")
        self.assertEqual([path.name for path in (home / "page.show").iterdir()], ["model.blend"])
        self.assertFalse((home / "page.png").exists())

    @unittest.skipUnless(hasattr(os, "symlink") and os.name != "nt", "takes links")
    def test_a_link_in_a_kept_folder_leads_nowhere(self):
        home = self.folder("linked", "before")
        self.run_("before/Fox.gltf", "-o", "page.png", "--parts", "cover", "--look", "white", "--keep", *QUICK, cwd=home)
        for path in (home / "page.show" / "pictures").iterdir():
            path.unlink()
            path.symlink_to(self.work / "secret.png")
        secret = (self.work / "secret.png").read_bytes()
        self.run_("page.show", "-o", "page.png", cwd=home)
        self.assertNotIn("yellow", self.seen(home / "page.png"))
        self.assertEqual((self.work / "secret.png").read_bytes(), secret)


    @unittest.skipUnless(hasattr(os, "symlink") and os.name != "nt", "takes links")
    def test_a_link_among_the_films_of_a_kept_folder_leads_nowhere(self):
        home = self.folder("linked-film", "before")
        film = "before/Fox.gltf", "-o", "page.mp4", "--seconds", "0.5", "--fps", "8", "--quality", "draft", "--wide", "320", "--keep"
        self.run_(*film, cwd=home)
        ours, = (home / "page.show" / "films").iterdir()
        theirs = ours.rename(home / "a film of theirs")
        ours.symlink_to(theirs)
        first = theirs / "00000.png"
        first.write_bytes(b"the beach")
        self.assertRegex(self.run_(*film, "--fresh", cwd=home, ok=False), r"films\S* is a link")
        self.assertEqual(first.read_bytes(), b"the beach")

    def test_what_a_kept_reading_says_of_files_from_elsewhere_is_not_believed(self):
        """It lies in a folder that somebody else can have handed on, and changed."""
        home = self.folder("believed")
        (home / "guest").mkdir()
        shutil.copy(self.work / "guest" / "Vase.blend", home / "guest"), shutil.copy(self.work / "secret.png", home)
        shutil.copytree(self.work / "guest" / "textures", home / "guest" / "textures")
        self.run_("guest/Vase.blend", "-o", "vase.html", "--parts", "cover", "--keep", *QUICK, cwd=home)
        for path in (home / "vase.show" / "readings").glob("*.json"):
            told = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(told, dict) and "borrowed" in told:
                self.assertEqual(len(told["borrowed"]), 1)
                path.write_text(json.dumps(dict(told, borrowed=[], strangers=[])), encoding="utf-8")
        self.assertRegex(self.run_("vase.show", "-o", "vase.html", cwd=home), r"Vase wears .*from outside its own folder.*secret\.png")
        self.assertIn("secret.png comes from outside the model's folder and can be seen here.", " ".join(self.words(home / "vase.html")))

    def test_a_kept_folder_says_at_once_what_it_shows_from_elsewhere(self):
        """Its own models lie beside it. What else it names could be anything on this computer, and whoever got it from somebody can't know that."""
        home = self.folder("handed", "before")
        self.run_("before/Fox.gltf", "-o", "page.png", "--parts", "cover", "--keep", *QUICK, cwd=home)
        self.assertNotIn("outside", self.run_("page.show", "-o", "page.png", cwd=home))
        recipe = home / "page.show" / "page.json"
        told = json.loads(recipe.read_text(encoding="utf-8"))
        told["models"].append(dict(file="../../secret.png", match="../../guest/textures/own.png"))
        recipe.write_text(json.dumps(told), encoding="utf-8")
        said = self.run_("page.show", "-o", "page.png", cwd=home)
        self.assertRegex(said.splitlines()[0], r"page\.show .*outside.*secret\.png.*own\.png")
        self.assertNotIn("Fox.gltf", said.splitlines()[0])


class Places(Run):
    """What's made goes where there's nothing yet, or something these commands made before of the same models."""

    def test_two_projects_with_files_of_the_same_name_keep_a_page_each(self):
        home = self.folder("both", "before", "after")
        page = "--parts", "cover", "--look", "white", "--view", "front", *QUICK
        self.assertIn("Fox.png: 600 x", self.run_("before/Fox.gltf", *page, cwd=home))
        self.assertIn("Fox-2.png: 600 x", self.run_("after/Fox.gltf", *page, cwd=home))
        self.assertIn("red", self.seen(home / "Fox.png"))
        self.assertIn("blue", self.seen(home / "Fox-2.png"))
        self.assertIn("Fox.png: 600 x", self.run_("before/Fox.gltf", *page, cwd=home))  # its own older page it does replace
        self.assertEqual(sorted(path.name for path in home.glob("*.png")), ["Fox-2.png", "Fox.png"])
        long = "--parts", "cover", "around", "layers", "numbers", "--tall", "900", "--look", "white", *QUICK
        before = (home / "Fox-2.png").read_bytes()
        self.assertRegex(self.run_("before/Fox.gltf", "-o", "Fox.png", *long, cwd=home, ok=False), r"Fox-2\.png is there already")
        self.assertEqual((home / "Fox-2.png").read_bytes(), before)

    def test_a_page_about_a_model_is_not_taken_for_its_design(self):
        home = self.folder("drawn", "before")
        self.run_("before/Fox.gltf", "-o", "before/Fox.png", "--parts", "cover", *QUICK, cwd=home)
        for name in "Fox.gltf", "parts/Fox.bin", "skin.png":  # the model was saved again after that
            os.utime(home / "before" / name)
        (home / "before" / "skin.png").rename(home / "before" / "parts" / "skin.png")
        told = self.run_("before/Fox.gltf", "-o", "looked.png", script="look.py", cwd=home, ok=None)
        self.assertNotIn("the design, Fox.png", told)
        self.assertNotIn("Fox.png", told)

    @unittest.skipUnless(hasattr(os, "symlink") and os.name != "nt", "takes links")
    def test_nothing_is_written_through_a_link_that_came_with_a_model(self):
        """Whoever hands over a model can put links beside it that have the names of what these commands write."""
        for script, link, *how in ("look.py", "Fox.making.jsonl", "-o", "looked.png", "--as", "flat"), ("game.py", "Fox.making.jsonl"), ("game.py", "game/Fox.glb"), ("move.py", "Fox-motion.blend", "--walk", "1"):
            with self.subTest(script, link=link):
                home = self.folder(f"led-away-{Path(script).stem}-{Path(link).suffix[1:]}", "before")
                diary = home / "diary.txt"
                diary.write_bytes(b"dear diary\n")
                (home / "before" / link).parent.mkdir(exist_ok=True)
                (home / "before" / link).symlink_to(diary)
                told = self.run_("before/Fox.gltf", *how, script=script, cwd=home, ok=None)
                self.assertEqual(diary.read_bytes(), b"dear diary\n")
                if not link.endswith(".jsonl"):  # which is asked for, and not only written down on the way
                    self.assertRegex(told, rf"{Path(link).name} is a link")

    def test_what_somebody_put_into_the_folder_of_an_inspection_stays(self):
        short = "--quality", "draft", "--seconds", "2", "--fps", "4"
        for name in "sheet.png", "inspected.json":
            with self.subTest(name):
                home = self.folder(f"looked-{Path(name).suffix[1:]}", "before")
                (home / "own").mkdir()
                (home / "own" / name).write_bytes(b"somebody's own")
                told = self.run_("before/Fox.gltf", "--inspect", "-o", "own", *short, cwd=home, ok=False)
                self.assertRegex(told, rf"{re.escape(name)} is there already, and these commands didn't make it")
                self.assertNotIn("taking", told)
                self.assertEqual([(path.name, path.read_bytes()) for path in (home / "own").iterdir()], [(name, b"somebody's own")])

    def test_two_versions_of_the_same_name_get_a_film_each_and_a_name_may_have_dots(self):
        home = self.folder("filmed", "before", "after")
        for folder in "before", "after":
            (home / folder / "Fox.gltf").rename(home / folder / "Fox.v2.gltf")
        short = "--film", "--quality", "draft", "--seconds", "2", "--fps", "4"
        self.run_("before/Fox.v2.gltf", "after/Fox.v2.gltf", "--inspect", *short, cwd=home)
        where, = home.glob("*/*-inspected")
        told = json.loads((where / "inspected.json").read_text(encoding="utf-8"))
        self.assertEqual(len(set(told["film"])), 2)
        first, second = ((where / name).read_bytes() for name in told["film"])
        self.assertNotEqual(first, second)
        self.assertNotIn("reading", self.run_("before/Fox.v2.gltf", "after/Fox.v2.gltf", "--inspect", *short, cwd=home))
        self.run_("before/Fox.v2.gltf", "--inspect", "--quality", "draft", "--seconds", "2", "--fps", "4", cwd=home)
        self.assertTrue((home / "before" / "Fox.v2-inspected" / "sheet.png").is_file())
        self.assertRegex(self.run_("before/Fox.v2.gltf", "--inspect", "-o", "looked.png", cwd=home, ok=False), "give -o a folder")

    def test_a_pack_takes_the_place_of_nothing_but_an_older_one(self):
        home = self.folder("packs")
        (home / "tool.py").write_text("print('mine')\n", encoding="utf-8")
        self.assertRegex(self.run_("--pack", "tool.py", cwd=home, ok=False), r"tool\.py is there already, and these commands didn't make it")
        self.assertEqual((home / "tool.py").read_text(encoding="utf-8"), "print('mine')\n")
        self.assertIn("ends in .py", self.run_("--pack", "notes.txt", cwd=home, ok=False))
        for _ in range(2):
            self.run_("--pack", "one.py", cwd=home)
        self.assertEqual(sorted(path.name for path in home.iterdir()), ["one.py", "tool.py"])
        self.assertIn("triangles", subprocess.run([sys.executable, home / "one.py", "--list", "numbers"], text=True, capture_output=True, timeout=120).stdout)


if __name__ == "__main__":
    unittest.main()
