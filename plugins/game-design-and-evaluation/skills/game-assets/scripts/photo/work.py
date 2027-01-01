"""Starts Blender for what's to be read, taken and painted, a few at once, and keeps what comes back so that nothing is done twice. Plain Python."""
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import nullcontext
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import threading
import time

import belongings
from facts.raw import File
import look
import own
from packing import used

from . import SAID, Art, Scene, Shade, carrying
from .shelf import Shelf

HERE = Path(__file__).resolve().parent
QUALITIES = "draft", "good", "best"
LOST = "the picture did not come out"  # what the rigs say where a graphics card gave up on one, and the processor after it


def digest(*parts):
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:32]


def written(*names):
    """A mark for the code that something was made with, so that a picture is taken anew once the way it's taken has changed."""
    root, found = HERE.parent, hashlib.sha256()
    for name in names:
        path = root / name
        for file in sorted(path.rglob("*.py")) if path.is_dir() else [path]:
            if file.is_file():
                found.update(file.read_bytes())
    return found.hexdigest()[:16]


@lru_cache(maxsize=None)
def code_of(by):
    """The same for a function that's named as "looks.atlas:island": its own file, and every other one here that this one comes to use."""
    place = HERE.parent.joinpath(*by.partition(":")[0].split("."))
    file = place / "__init__.py" if place.is_dir() else place.with_suffix(".py")
    if not file.is_file():  # somebody's own, which can come to use whatever a look or a part here does
        return written("looks", "figures", "paper", "photo") + own.mark()
    return written(*sorted(used([file])))


def roomy(least=12 << 30):
    """Whether this computer has the memory for two Blenders beside whatever else is open. Where nobody can tell, it hasn't."""
    try:
        return os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") > least
    except (AttributeError, ValueError, OSError):
        return False


class Trouble(Exception):
    """What somebody can do something about. The text says what."""


class Hand:
    """One Blender, which does one job after the other. Starting it anew for each would take longer than many of the jobs."""

    MANY = 16  # jobs, and
    LARGE = 3 << 30  # bytes of memory at most, after either of which a fresh one takes its place, since Blender keeps some of what it had open

    def __init__(self, blender, scratch, trace):
        self.home, self.trace, self.tail, self.done, self.worn, self.busy = tempfile.mkdtemp(prefix="blender-", dir=scratch), trace, [], 0, False, False
        env = dict(os.environ, PWD=os.getcwd(), GDE_FROM=os.getcwd(), PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1", BLENDER_USER_RESOURCES=str(Path(self.home, "blender")), TMPDIR=self.home, TMP=self.home, TEMP=self.home)
        for name, usual in ("XDG_CACHE_HOME", ".cache"), ("XDG_CONFIG_HOME", ".config"):  # Blender leaves a folder or two in there, which nobody should find who had none of it before
            if name not in env and not Path.home().joinpath(usual).exists():
                env[name] = str(Path(self.home, usual))
        command = [blender, "-b", "--factory-startup", "-noaudio", "--disable-autoexec", "-t", str(min(8, os.cpu_count() or 1)), "--python-exit-code", "1",
                   "-P", str(HERE / "worker.py"), "--", str(scratch)]
        self.running = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=env, cwd=self.home, **look.ALONE)

    def do(self, job, heard, tell):
        """Has it do a job. heard: gets each thing it says on the way. Gives back whether it's still there."""
        self.tail = []
        try:
            self.running.stdin.write(json.dumps(dict(job, trace=self.trace)) + "\n")
            self.running.stdin.flush()
        except OSError:  # it's gone, and what it said last tells why
            pass
        for line in self.running.stdout:
            if line.startswith(SAID):
                told = json.loads(line[len(SAID):])
                if told["kind"] == "end":
                    self.done += 1
                    self.worn = self.done >= self.MANY or told["memory"] > self.LARGE
                    return True
                heard(told)
            elif line.strip():
                self.tail = [*self.tail[-11:], line.rstrip()]
                if self.trace:
                    tell(line.rstrip())
        if os.name != "nt" and self.running.wait() == -signal.SIGKILL:
            self.tail = ["something stopped it from outside. That's mostly the computer itself, once it has no memory left"]
        return False

    def leave(self):
        """Lets it go home, or stops it where it's still at work: first by asking."""
        try:
            self.running.stdin.write("{}\n")
            self.running.stdin.close()
        except OSError:
            pass
        for how in ("SIGTERM", "SIGKILL") if self.busy else ("", "SIGTERM", "SIGKILL"):
            try:
                if how:
                    os.killpg(self.running.pid, getattr(signal, how)) if os.name != "nt" else self.running.kill()
                self.running.wait(5)
                break
            except subprocess.TimeoutExpired:
                continue
            except ProcessLookupError:
                break
        self.running.stdout.close()
        shutil.rmtree(self.home, ignore_errors=True)


def rest(job, done):
    """What's left of a job that stopped on the way. done: what Blender has said is done, files by their paths and pictures of a film by their numbers. What lies there without that may be older, or
    half of something."""
    if job["kind"] == "take":
        lacks = lambda one: any(one.get(name) and one[name] not in done for name in ("path", "shade"))
        job = dict(job, models=[dict(some, shots=left) for some in job["models"] if (left := [one for one in some["shots"] if lacks(one)])])
    elif job["kind"] == "film":
        job = dict(job, frames=[i for i in job["frames"] if i not in done])
    elif job["kind"] in ("read", "rig"):
        job = dict(job, models=[one for one in job["models"] if one["out"] not in done])
    return job


class Works:
    """folder: where readings and pictures go. scratch: a folder of its own for what's only needed in between, which whoever made it takes away again. quality, engine: as
    photo.taking has them. at_once: how many Blenders at a time. tell: gets each line that's worth reading. seed: what everything that's left to chance goes by. Use it in a with, which
    sends its Blenders home at the end."""

    def __init__(self, folder, scratch, quality="good", engine="auto", at_once=None, tell=print, fresh=False, trace=False, seed=0):
        self.scratch, self.quality, self.engine, self.tell, self.fresh, self.trace, self.seed = scratch, quality, engine, tell, fresh, trace, seed
        self.at_once = at_once or (2 if (os.cpu_count() or 1) >= 8 and roomy() else 1)
        self.shelf = Shelf(folder, written("photo", "rigs", "facts", "looks/colour.py", "joined.py", "scene.py", "ties.py", "belongings.py", "measure.py", "studio.py", "gde/look.py", "gde/door.py"), scratch)
        self.blender = look.find_blender()
        self.up = {}  # the models that are shown with another side on top than they come with, as {the file: that side}
        self.ground, self.without = False, {}  # whether what a model was photographed on is shown as well, and what was left out as that, as {the file: names}
        self.marks, self.lock, self.again, self.hands = {}, threading.Lock(), threading.Lock(), []
        self.known = {}  # what tells each model that was read from any other, as {its file: that}. See identity()
        self.made = {}  # what each of them is made of, by its name from there, and when it was last seen to be so, as {its file: (names, on time.time())}
        self.restless = set()  # models that somebody saved again while their pictures were taken, and was told so
        self.noted = set()  # what was said already about how pictures were made
        self.slow = set()  # films that Cycles draws, since the way a game draws gave up on them
        self.taken = set()  # the pictures that were taken since this began, which --fresh needn't take again
        self.over = False  # somebody stopped it, so no Blender begins any more
        self.can = None  # whether this computer can draw the way a game does, once a Blender has been asked. One that ended over it can't

    def __enter__(self):
        return self

    def __exit__(self, *_):
        with self.lock:
            self.over = True
        for hand in self.hands:
            hand.leave()
        self.hands = []

    # --- Blender -------------------------------------------------------------------------------------------------------------------------

    def hand(self):
        """A Blender that has nothing to do."""
        with self.lock:
            if self.over:
                raise InterruptedError("it was stopped")
            free = next((hand for hand in self.hands if not hand.busy), None)
            if free is None:
                free = Hand(self.blender, self.scratch, self.trace)
                self.hands.append(free)
            free.busy = True
        return free

    def together(self, jobs, heard):
        """Has jobs done, a few at once. heard: gets each thing that's said about one, and the job. Whatever goes wrong with one is said once all have had their turn. A job that says "once" is a
        question, and a Blender that ends over it has answered."""
        faults = []

        def one(job, tries=1, done=(), before=(), asked=self.engine):
            """before: what went wrong with it where a graphics card had given up. asked: what somebody asked for to draw with, or "cpu" once the cards have had their tries."""
            said, done, hand, last = [], set(done), self.hand(), ""
            free = self.engine == "auto" and job.get("engine", "auto") in ("auto", "gpu")

            def listen(told):
                nonlocal last
                last = told["kind"]
                if last == "failed":
                    said.append(told)
                elif "done" in told:
                    done.add(told["done"])
                with self.lock:
                    if free and asked == "cpu" and last == "took":
                        self.note(["Blender could not finish with graphics, so the processor took over"])
                    if last == "note":
                        self.note([told["text"]])
                    else:
                        heard(told, job)

            there = hand.do(dict(job, seed=self.seed, up=self.up, ground=self.ground, asked="gpu" if asked == "auto" and self.can is False else asked), listen, self.tell)
            if self.over:  # that Blender didn't go down, it was sent home
                return
            if not there and last == "asks":
                self.can = False
            lost = tries < 3 and free and any(LOST in told["why"] for told in said)
            with self.lock:
                gone = (not there or hand.worn or lost) and hand in self.hands
                if gone:
                    self.hands.remove(hand)
                hand.busy = False
            if gone:
                hand.leave()
            if lost:  # the graphics card gave up on a picture, and this Blender couldn't go over to the processor either, which a fresh one can
                one(rest(job, done), 3, done, said, "cpu")
            elif there or said:
                first = {told["file"]: told["why"] for told in before}
                for told in said:
                    began = first.get(told["file"], told["why"])
                    faults.append(told if began == told["why"] else dict(told, why=f"{told['why']}\nBefore that: {began}"))
            elif tries == 3 or job.get("once"):
                faults.append(dict(kind="failed", file=job.get("model", ""), why="Blender stopped before it was done:\n" + "\n".join(hand.tail)))
            else:
                # Other programs that fill the graphics card, such as a game, can take a Blender down with everything it was doing. A fresh one goes on from there, with no other beside it
                # that has had to begin again, and at last without that card, whatever the Blender said when it went.
                with self.again if tries == 1 else nullcontext():
                    one(rest(job, done), tries + 1, done, before, "cpu" if free and tries == 2 else asked)

        for _ in self.each(one, jobs):
            pass
        return faults

    def each(self, does, some):
        """does() for each of these, a few at once, and what came of it, in their order. Whoever stops this stops every Blender at work."""
        pool = ThreadPoolExecutor(self.at_once)
        try:
            for one in [pool.submit(does, one) for one in some]:
                while not one.done():
                    wait([one], 0.5)  # under Windows nobody can interrupt a wait, so a Ctrl-C is only heard between two of them
                yield one.result()
        except BaseException as error:
            pool.shutdown(wait=False, cancel_futures=True)
            if not isinstance(error, (Exception, GeneratorExit)):
                self.__exit__()
            raise
        finally:
            pool.shutdown()

    def call(self, by, files=(), kept=None):
        """Has one of these files' functions run inside Blender, for what only that can do, and gives back what it gives back. by: "compare._differ:places", which is a module and the
        function in it. It's called as places(files, **kept), and gives back plain values. They're kept until one of those files changes, or what it's told, or its code."""
        place = self.shelf.place("readings", digest(by, code_of(by), [self.identity(file) for file in files], kept or {}), ".json")
        gave = None if self.fresh else self._kept(place)
        if gave is None:
            gave = []
            faults = self.together([dict(kind="call", by=by, files=list(files), kept=kept or {})], lambda said, job: gave.append(said["what"]) if said["kind"] == "gave" else None)
            if faults:
                raise Trouble(faults[0]["why"])
            if all(map(self.steady, files)):
                self._keep(place, gave)
        return gave[0]

    def _kept(self, place):
        """What was kept there, or nothing where there is none that anybody can read."""
        try:
            return json.loads(place.read_text(encoding="utf-8")) if self.shelf.has(place) else None
        except ValueError:
            return None

    def _keep(self, place, told):
        rough = self.shelf.rough(place)
        rough.write_text(json.dumps(told), encoding="utf-8")
        self.shelf.accept(rough)

    # --- reading -------------------------------------------------------------------------------------------------------------------------

    def fingerprint(self, file):
        """What tells the content of a file from any other, and how it's opened where that's not as usual."""
        if file not in self.marks:
            self.marks[file] = look.fingerprint(file) + self.changed(file)
        return self.marks[file]

    def changed(self, file):
        """How a model is opened where somebody asked for that: with which side on top, and with the ground it stands on."""
        return self.up.get(file, "") + " ground" * self.ground

    def whole(self, file):
        """Whether a model is shown with all that its file holds and as it lies there, so that the file itself can go wherever the model is wanted."""
        return file not in self.up and not self.without.get(file)

    def identity(self, file):
        """What tells one version of a model from any other, with all that it's made of. Everything that's kept of a model goes by this. What a page is about has been read by then: see read(). What isn't
        read is a picture, or a lighter copy that lies beside a game file."""
        if file not in self.known:
            now = time.time()
            made_of = belongings.marks(file, belongings.of_a_game_file(file) if Path(file).suffix.lower() in belongings.GLTF else {})
            self.known[file], self.made[file] = self._marked(file, made_of), (list(made_of), now)
        return self.known[file]

    def _marked(self, file, made_of):
        # A program can depend on anything, even the time. Only share its pictures within this run and path.
        if Path(file).suffix.lower() == ".py":
            return digest(self.scratch, file, made_of, self.changed(file))
        return digest({name: mark for name, mark in made_of.items() if mark}, self.changed(file))  # by what's there, so that copies of a model under other names share their pictures

    def steady(self, file):
        """Whether nobody has touched a model since its content was looked at, nor anything it's made of. What was made of it meanwhile may show it either way, so that's good for this once and isn't kept."""
        if file and belongings.touched(file, *self.made[file]):
            if file not in self.restless:
                self.restless.add(file)
                self.tell(f"{os.path.basename(file)} was saved again while its pictures were taken, so they may show it as it was or as it is. None of them is kept, and the same command takes them anew")
            return False
        return True

    def aside(self, place):
        """Takes something out of what's kept, and gives back where it is for as long as this runs."""
        return Path(shutil.move(place, Path(tempfile.mkdtemp(dir=self.scratch), place.name)))

    def outside(self, files):
        """What these models name outside their own folders, as {file: {strangers, borrowed}}, or nothing for one that can't be opened. A reading says that as well, but one that was kept may come from
        somebody else, who can have changed it. So it's worked out anew each time."""
        out = {file: dict(strangers=[name for name, place in File(file).outside() if not place], borrowed=[]) for file in files if Path(file).suffix.lower() in belongings.GLTF}
        if left := [file for file in files if file not in out]:
            many = min(self.at_once, len(left))
            self.together([dict(kind="outside", models=left[at::many]) for at in range(many)], lambda said, job: out.update({said["file"]: {name: said[name] for name in ("strangers", "borrowed")}}) if said["kind"] == "outside" else None)
        return out

    def read(self, wanted, names, imperial=False, reads=()):
        """What a page is planned from. wanted: models as (file, the picture it was made from or "", whether to find out which side of it says most). names: the numbers to work out.
        reads: functions that read something more, as figures/ has them. Gives back one reading for each, in their order, or why there is none, as text."""
        out, places, left = [], [], {}
        code = written("facts") + own.mark(), written("looks"), [code_of(one) for one in reads]
        for file, picture, side in wanted:
            # Two versions can have the same main file and differ in what lies beside it, so a reading goes by where the model lies as well.
            told = digest(self.fingerprint(file), belongings.way(file, self.shelf.folder), picture and self.fingerprint(picture), side, code, sorted(names), sorted(reads), imperial)
            places.append(self.shelf.place("readings", told, ".json"))
            out.append(self._reading(file, places[-1]))
        fresh = self.outside(list(dict.fromkeys(file for (file, *_), told in zip(wanted, out) if told)))
        for i, (file, picture, side) in enumerate(wanted):
            out[i] = {**out[i], **fresh[file]} if out[i] and file in fresh else None
            if out[i] is None:
                left[places[i]] = dict(file=file, picture=picture, side=side, out=str(self.shelf.rough(places[i])))
        if left:
            came, count = {}, Count(len(left), self.tell)

            def heard(told, job):
                if told["kind"] in ("read", "failed"):
                    count.one()
                if told["kind"] == "read":
                    came[told["done"]] = self._came(told["file"], told["done"])

            here = len(wanted) - out.count(None)
            self.tell(f"reading {len(left)} model{'s' * (len(left) != 1)}" + (f", {here} known already" if here else ""))
            some = sorted(left.values(), key=lambda one: -os.path.getsize(one["file"]))
            many, jobs = min(self.at_once, len(some)), []
            for lot in (some[at::many] for at in range(many)):
                for at in range(0, len(lot), 12):  # so that no Blender runs for more than a few minutes
                    jobs.append(dict(kind="read", names=list(names), reads=list(reads), imperial=imperial, models=lot[at : at + 12]))
            faults = {one["file"]: one["why"] for one in self.together(jobs, heard)}
            for i, place in enumerate(places):
                if out[i] is None:
                    out[i] = came.get(left[place]["out"]) or faults.get(wanted[i][0]) or faults.get("") or "Blender stopped before its turn came"
        for told, (file, *_) in zip(out, wanted):
            if isinstance(told, dict):
                told["file"], self.known[file], self.made[file] = file, self._marked(file, told["made_of"]), (list(told["made_of"]), told["seen"])
        return out

    def _came(self, file, rough):
        """Takes over a reading that Blender has just finished, and marks it with all that the model is made of."""
        told = json.loads(Path(rough).read_text(encoding="utf-8"))
        began = told.pop("began")
        told["made_of"] = belongings.marks(file, told.pop("beside"), began)
        told["file"] = belongings.way(file, self.shelf.folder)  # a kept folder can be handed on, and nobody has to know where all this lay
        Path(rough).write_text(json.dumps(told), encoding="utf-8")
        self.shelf.accept(rough)
        return dict(told, seen=began)

    def _reading(self, file, place):
        """One that was kept, if the model is still made of the same."""
        now, told = time.time(), None if self.fresh else self._kept(place)
        if not isinstance(told, dict) or not isinstance(told.get("made_of"), dict) or not belongings.unchanged(file, told["made_of"]):
            return None
        os.utime(place)
        return dict(told, seen=now)

    # --- pictures ------------------------------------------------------------------------------------------------------------------------

    def place(self, source, dots):
        """What has to be taken for a picture, and where that's kept, by everything that goes into it."""
        shot = source.of if isinstance(source, Shade) else source
        code = written("worlds") + own.mark() if isinstance(source, Scene) and source.world else code_of(source.by) if isinstance(source, Art) else ""
        told = [self.identity(value) if shot.model and value == shot.model else value for value in shot]  # by what's in the file, so that a kept page can move along with it
        if isinstance(source, Scene):
            told[-2:] = [(name, self.identity(file)) for name, file in source.others], [self.identity(file) for file in source.among]
        name = digest(told, type(source).__name__, self.quality, self.engine, self.seed, code)
        return shot, self.shelf.place("pictures", name, f"-{dots[0]}x{dots[1]}.png")

    def take(self, wanted):
        """wanted: pictures as (what it shows, how many dots wide and tall), and what it shows is a Shot, the Shade of one, a Scene or an Art. Gives back {one of those: its file}."""
        places, jobs, there, making = {}, {}, self.shelf.pictures(), {}
        for source, dots in sorted(wanted, key=str):
            shot, path = self.place(source, dots)
            large = min((one for one in there.get(path.stem.rpartition("-")[0], []) if one[0][0] >= dots[0] and one[0][1] >= dots[1]), default=None)  # a larger one does as well, and saves the wait
            if large and not (self.fresh and large[1] not in self.taken):
                places[source, dots] = large[1]
                os.utime(large[1])
                continue
            places[source, dots] = path
            if path in making:  # of a copy of this model, from the same place
                continue
            making[path] = [file for file in (shot.model, *getattr(source, "among", ()), *(file for _, file in getattr(source, "others", ()))) if file]
            asked = dict(by=shot.by, told=shot.told) if isinstance(shot, Art) else shot._asdict()
            one = jobs.setdefault(shot.model, {}).setdefault((shot, tuple(dots)), dict(kind=type(shot).__name__, shot=asked, dots=list(dots)))
            one["shade" if isinstance(source, Shade) else "path"] = str(self.shelf.rough(path))
        many = sum(("path" in one) + ("shade" in one) for shots in jobs.values() for one in shots.values())
        if not many:
            return places
        here = len(set(places.values())) - many
        self.tell(f"taking {many} picture{'s' * (many != 1)}" + (f", {here} here already" if here > 0 else ""))
        among = sorted({file for shots in jobs.values() for one in shots.values() if one["kind"] == "Scene" for file in one["shot"]["among"]})
        rigged = dict(zip(among, self.rigged(among)))
        plain = {file: self.plain(file) for file in sorted({file for shots in jobs.values() for one in shots.values() if one["kind"] == "Scene" for _, file in one["shot"]["others"]})}
        work = [dict(kind="take", quality=self.quality, engine=self.engine, models=some, rigged=rigged, plain=plain) for some in self.portions(jobs)]
        count = Count(many, self.tell)

        def heard(told, job):
            self.note(told.get("notes", ()))
            if told["kind"] == "took":
                self.taken.add(self.shelf.accept(told["done"]))
                count.one()

        faults = self.together(work, heard)
        if faults:
            raise Trouble("\n".join(f"{os.path.basename(one['file']) or 'Blender'}: {one['why']}" for one in faults))
        away = {path: self.aside(path) for path, files in making.items() if not all(map(self.steady, files))}
        return {one: away.get(path, path) for one, path in places.items()}

    @staticmethod
    def portions(jobs, most=9.0):
        """Shots in lots that each keep one Blender busy for a minute or two, with many small models in one and a large one in several. most: millions of dots in one.
        A lot is [{model, shots}]. The shots of a model go by what it's dressed in, which takes longer to change than the camera, and what changes the whole scene comes last."""
        lots, room = [[]], most
        for model, shots in jobs.items():
            for one in sorted(shots.values(), key=lambda one: (one["kind"] != "Shot", *(str(one["shot"].get(name, "")) for name in ("skin", "made", "clip")))):
                opening = not lots[-1] or lots[-1][-1]["model"] != model
                much = one["dots"][0] * one["dots"][1] / 1e6 + 0.25 + 0.8 * opening + {"Shot": 0, "Art": 2, "Scene": 4}[one["kind"]]  # opening a model takes its time as well
                if much > room and lots[-1]:
                    lots.append([])
                    room = most
                if not lots[-1] or lots[-1][-1]["model"] != model:
                    lots[-1].append(dict(model=model, shots=[]))
                lots[-1][-1]["shots"].append(one)
                room -= much
        return lots

    # --- films ---------------------------------------------------------------------------------------------------------------------------

    def film(self, told, out):
        """Takes every picture of a film that isn't here yet and puts them together. A film that was kept goes on where it stopped. told: see laying.film()."""
        folder = self.frames(told)
        faults = self.together([dict(kind="cut", folder=str(folder), many=told["frames"], fps=told["fps"], dots=told["dots"], out=str(out))], lambda said, job: None)
        if faults:
            raise Trouble(faults[0]["why"])

    def frames(self, told, which=None):
        """Takes the pictures of a film that aren't here yet, or only those of them that are named, by their numbers from 0 on. Gives back the folder they're in, each under its number."""
        same = dict(told, model=self.identity(told["model"]), among=[self.identity(one) for one in told.get("among", ())], others=[(name, self.identity(file)) for name, file in told.get("others", ())])
        folder = self.shelf.place("films", digest(same, self.quality, self.engine, self.seed, written("worlds") + own.mark() if told.get("world") else ""))
        rough = self.shelf.rough(folder / "00000.png").parent
        some = range(told["frames"]) if which is None else sorted(set(which))
        left = [i for i in some if self.fresh and folder / f"{i:05d}.png" not in self.taken or not self.shelf.has(folder / f"{i:05d}.png")]
        if left:
            here = len(some) - len(left)
            self.tell(f"taking {len(left)} pictures out of a film" if which is not None else f"filming {len(left)} pictures for {told['seconds']:.3g} s" + (f", {here} here already" if here else ""))
        each = 400  # pictures, after which a fresh Blender goes on, since this one's memory fills up

        plain = dict(told, others=[(name, self.plain(file)) for name, file in told.get("others", ())]) if left else told

        def drawn(frames, engine):
            return self.together([dict(kind="film", model=told["model"], film=plain, frames=frames[at : at + each], folder=str(rough), quality=self.quality, engine=engine) for at in range(0, len(frames), each)], heard)

        count = Count(len(left), self.tell)

        def heard(said, job):
            self.note(said.get("notes", ()))
            if said["kind"] == "took":
                self.taken.add(self.shelf.accept(rough / f"{said['done']:05d}.png"))
                count.one()

        # A film moves, which hides what a slower way of drawing would make better, and it needs hundreds of pictures. So it's drawn the way a game does where that's possible. A background
        # is not: it lives from its light and its shadows, of which a game's way shows few. That takes about twice as long.
        engine = "gpu" if folder in self.slow else self.engine
        if left and engine == "auto" and self.quality != "best" and not told.get("world") and self.quick():
            engine = "quick"
        faults = drawn(left, engine)
        if faults and engine == "quick" != self.engine:  # nobody asked for that, and its pictures look different, so all of them are taken anew
            self.tell("the graphics here gave up on it, so Cycles draws all of it")
            self.slow.add(folder)
            count = Count(len(some), self.tell)
            faults = drawn(list(some), "gpu")
        if faults:
            raise Trouble("\n".join(dict.fromkeys(f"{os.path.basename(one['file']) or 'Blender'}: {one['why']}" for one in faults)))
        calm = self.steady(told["model"]) and not (told.get("among") and self.restless)  # the others it's held against have been looked at by then: see rigged()
        return folder if calm else self.aside(folder)

    def rigged(self, files):
        """What the rigs see of these models, as files that one Blender leaves for the next, so that one set-up can be chosen for all of them while only one is open."""
        places = [self.shelf.place("readings", digest(self.identity(file)), ".npz") for file in files]
        if left := {place: file for file, place in zip(files, places) if self.fresh and place not in self.taken or not self.shelf.has(place)}:
            faults = self.together([dict(kind="rig", models=[dict(file=file, out=str(self.shelf.rough(place))) for place, file in left.items()])],
                                   lambda said, job: self.taken.add(self.shelf.accept(said["done"])) if said["kind"] == "rigged" else None)
            if faults:
                raise Trouble("\n".join(f"{os.path.basename(one['file'])}: {one['why']}" for one in faults))
        return [str(place if self.steady(file) else self.aside(place)) for place, file in zip(places, files)]

    def note(self, notes):
        """Tells what whoever asked should know about how pictures came out, once each."""
        for note in notes:
            if note not in self.noted:
                self.noted.add(note)
                self.tell(f"  {note}")

    def quick(self):
        """Whether this computer can draw the way a game does. It's asked once."""
        if self.can is None:
            told = {}
            self.together([dict(kind="quick", once=True)], lambda said, job: told.update(said))
            self.can = bool(told.get("quick"))
        return self.can

    # --- the page ------------------------------------------------------------------------------------------------------------------------

    def paint(self, pages):
        """Paints pages, each as one picture or several. pages: [(its marks, how wide, how tall, how many dots a unit gets, its sheets)], and those are [((from, to), the file, what's written in it)] down the
        page. Gives back how large each picture came out, as {its file: (wide, tall)}."""
        jobs, sizes = [], {}
        for i, (marks, wide, tall, scale, sheets) in enumerate(pages):
            listed = self.scratch / f"marks-{i}.json"
            listed.write_text(json.dumps([vars(mark) for mark in marks], default=str), encoding="utf-8")
            jobs.append(dict(kind="paint", marks=str(listed), wide=wide, tall=tall, scale=scale, sheets=[(cut, str(out), notes) for cut, out, notes in sheets]))
        faults = self.together(jobs, lambda told, job: sizes.update({Path(told["file"]): told["size"]}) if told["kind"] == "painted" else None)
        if faults:
            raise Trouble(faults[0]["why"])
        return sizes

    def press(self, wants):
        """Pictures the way a browser takes them, small and ready to lay on a page. wants: {a name: {source, dots, soft, corner, fade, fill}}. Gives back {the name: (data, kind)}."""
        folder = self.scratch / "pressed"
        folder.mkdir(exist_ok=True)
        lots = [list(wants.items())[at::self.at_once] for at in range(self.at_once)]
        faults = self.together([dict(kind="press", wants=[dict(want, out=str(folder / f"{name}.webp")) for name, want in lot]) for lot in lots if lot], lambda told, job: None)
        if faults:
            raise Trouble(faults[0]["why"])
        return {name: ((folder / f"{name}.webp").read_bytes(), "image/webp") for name in wants}

    def plain(self, file):
        """A model as a game file that another scene can take in beside its own: itself where it's one and not too heavy, or else a copy of it."""
        held = carrying.read(file) if Path(file).suffix.lower() in (".glb", ".gltf") and self.whole(file) else None
        if held and carrying.triangles(held[0]) <= carrying.MOST:
            return str(file)
        made, _, why = self.turnable(file)
        if why:
            raise Trouble(f"{os.path.basename(file)}: {why}")
        return str(made)

    def turnable(self, file):
        """A model as a game file that a browser can turn, whatever it came as. Gives back the file, how many triangles it has left where some had to go, and why there is none, where there is
        none."""
        out = self.shelf.place("turned", digest(self.identity(file), code_of("photo.handing:hand")), ".glb")
        told = None if self.fresh or not self.shelf.has(out) else self._kept(out.with_suffix(".json"))
        if told is None:
            self.tell(f"making a game file of {Path(file).name}")
            told, rough = {}, self.shelf.rough(out)
            faults = self.together([dict(kind="hand", model=str(file), out=str(rough), engine=self.engine)], lambda said, job: told.update(left=said["left"]) if said["kind"] == "handed" else None)
            if faults:
                return None, 0, faults[0]["why"]
            self.shelf.accept(rough)
            if not self.steady(file):
                return self.aside(out), told["left"], ""
            self._keep(out.with_suffix(".json"), told)
        for path in out, out.with_suffix(".json"):
            os.utime(path)
        return out, told["left"], ""


class Count:
    """Says now and then how far along something is. It goes by the time since the first one was done, since starting Blender says nothing about the others."""

    def __init__(self, many, tell, every=20):
        self.many, self.tell, self.every, self.done, self.first, self.last = many, tell, every, 0, 0.0, 0.0

    def one(self):
        self.done, now = self.done + 1, time.time()
        self.first, self.last = self.first or now, self.last or now
        if now - self.last > self.every and 5 < self.done < self.many:
            self.last = now
            self.tell(f"  {self.done} of {self.many}, about {clock((now - self.first) / (self.done - 1) * (self.many - self.done))} to go")


def clock(seconds):
    seconds = max(1, round(seconds))
    return f"{seconds} s" if seconds < 90 else f"{round(seconds / 60)} min"
