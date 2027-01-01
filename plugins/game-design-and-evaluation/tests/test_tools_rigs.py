"""Sets small models up for a picture and for a film, and checks what the camera, the lamps and the model then do."""

from functools import cache
import json
from pathlib import Path
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent / "rigs"
KIT = HERE.parents[1] / "skills" / "game-assets" / "scripts"


@cache
def ask(*checks):
    """What the checks found, each by its name. They run once however many ask."""
    done = subprocess.run([sys.executable, KIT / "run.py", HERE / "checks.py", *checks], text=True, capture_output=True, timeout=900)
    found = {line.split()[1]: json.loads(line.split(maxsplit=2)[2]) for line in done.stdout.splitlines() if line.startswith("CHECK ")}
    if done.returncode or len(found) < len(checks):
        raise AssertionError(done.stdout + done.stderr)
    return found[checks[0]] if len(checks) == 1 else [found[check] for check in checks]


class Names(unittest.TestCase):
    def test_every_name_leads_somewhere_and_needs_only_python(self):
        """A command lists them in its help, long before Blender starts."""
        look = """
import sys
sys.modules["numpy"] = sys.modules["bpy"] = None
import rigs
for name, made in rigs.SETUPS.items():
    lights = [made.light] if isinstance(made.light, str) else made.light
    assert made.camera in rigs.CAMERAS and made.move in rigs.MOVES and all(light in rigs.LIGHTS or not light for light in lights), name
    assert made.words and isinstance(made.stages, tuple), name
try:
    from facts import STAGES  # the one list of them
except ImportError:
    pass
else:
    assert not {stage for made in rigs.SETUPS.values() for stage in made.stages} - set(STAGES)
print(len(rigs.SETUPS))
"""
        done = subprocess.run([sys.executable, "-B", "-c", look], text=True, capture_output=True, cwd=KIT)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertGreater(int(done.stdout), 15)


class Programme(unittest.TestCase):
    """Which of a model's own movements play in a film. Told as (name, seconds, whether it ends as it began)."""

    CREATURE = [("Death", 1.75, False), ("Hurt", 0.75, True), ("Idle", 4, True), ("Bite", 1, True), ("Walk", 1.5, True)]

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(KIT))
        import rigs

        cls.rigs = rigs

    @classmethod
    def tearDownClass(cls):
        sys.path.remove(str(KIT))

    def test_only_what_goes_on_is_repeated_and_the_film_opens_and_ends_calmly(self):
        turns = self.rigs.programme(self.CREATURE, 30)
        self.assertEqual([turn.name for turn in turns], ["Idle", "Walk", "Hurt", "Bite", "Death", "Idle"])
        self.assertEqual([turn.times for turn in turns if turn.name in ("Bite", "Hurt", "Death")], [1, 1, 1])
        self.assertAlmostEqual(self.rigs.seconds(turns), 30, delta=1.5 / 2 + 0.01)  # one walk more or less wouldn't come nearer

    def test_a_short_film_leaves_out_what_does_not_fit(self):
        many = [("Idle", 3, True), *((f"Attack {i}", 1, True) for i in range(20))]
        for wanted in (6, 10, 25):
            with self.subTest(wanted=wanted):
                self.assertAlmostEqual(self.rigs.seconds(self.rigs.programme(many, wanted)), wanted, delta=1.51)

    def test_what_opens_closes_again_with_time_to_look(self):
        turns = self.rigs.programme([("Close", 0.6, False), ("Open", 0.8, False)], 12)
        self.assertEqual([turn.name for turn in turns[:2]], ["Open", "Close"])
        self.assertAlmostEqual(self.rigs.seconds(turns), 12)
        self.assertGreater(min(turn.stays for turn in turns), 0.7)
        there, back = self.rigs.programme([("Open", 0.8, False)], 5)
        self.assertEqual((there.back, back.back), (False, True))

    def test_one_asked_for_by_name_fills_the_film(self):
        self.assertEqual([(turn.name, turn.times) for turn in self.rigs.programme(self.CREATURE, 9, "Walk")], [("Walk", 6)])
        self.assertEqual({turn.name for turn in self.rigs.programme(self.CREATURE, 9, "Bite")}, {"Bite"})
        self.assertEqual(self.rigs.programme([], 9), [])


class Pictures(unittest.TestCase):
    def test_each_sample_keeps_the_colour_of_its_face(self):
        self.assertLess(ask("painted_sides"), 1e-9)

    def test_a_fading_light_has_no_rim_and_changes_nothing_else(self):
        for engine, found in ask("shining").items():
            with self.subTest(engine=engine):
                self.assertGreater(found["bright"], 0.9)
                self.assertLess(found["leap"], 0.1)
                self.assertLess(found["changed"], 0.02)

    def test_everything_is_in_the_picture_and_fills_it(self):
        for shape, (left, right, foot, top, nearest) in ask("held").items():
            with self.subTest(shape=shape):
                self.assertGreater(min(left, right, foot, top), 0.05)
                self.assertLess(min(left, right, foot, top), 0.16)  # as near as it can get
                self.assertAlmostEqual(left, right, delta=0.03)
                self.assertGreater(nearest, 0)

    def test_nothing_is_lost_however_long_or_thin_it_is(self):
        for name, (free, away, nearest) in ask("fitted").items():
            with self.subTest(view=name):
                self.assertGreater(free, 0.04)
                self.assertLess(away, 60 if "player" in name else 12)  # a player keeps his distance from a dagger
                self.assertGreater(nearest, 0)

    def test_every_side_has_one_scale_and_so_has_another_model_given_the_distance(self):
        sides, other = ask("scaled")
        for tall in (*sides, *other):
            self.assertAlmostEqual(tall, sum(sides) / len(sides), delta=0.1 * tall)

    def test_a_light_does_the_same_for_a_die_and_for_a_hangar(self):
        small, middle, large = ask("sized")
        self.assertGreater(middle, 0.2)
        self.assertAlmostEqual(small, middle, delta=0.04 * middle)
        self.assertAlmostEqual(large, middle, delta=0.04 * middle)

    def test_a_black_thing_can_be_seen_and_a_white_one_is_not_burnt_out(self):
        (black, _, much), (grey, _, _), (white, burnt, little) = ask("metered")
        self.assertGreater(black, 0.03)
        self.assertTrue(black < grey < white < 0.9, (black, grey, white))  # still in the order their colours have
        self.assertLess(burnt, 0.02)
        self.assertGreater(much, little)

    def test_an_outline_is_black_on_white_and_as_large_as_the_thing(self):
        black, white, ball = ask("outlined")
        self.assertAlmostEqual(black, ball, delta=0.02)
        self.assertAlmostEqual(black + white, 1, delta=0.03)

    def test_told_nothing_it_chooses_what_suits(self):
        found = ask("suited")
        for facing in (0, 90, -120):  # whichever way he stands, it looks him in the face from a little to one side
            around, up, _, face = found[f"figure {facing}"]
            self.assertTrue(face)
            self.assertLess(abs(around), 60, facing)
            self.assertTrue(-5 < up < 30, up)
        self.assertEqual(found["lamp"][0], ["glow"])
        self.assertIn("shines", " ".join(found["lamp"][1]))
        self.assertEqual(found["blade"][0], ["forge"])
        self.assertLess(found["blade"][1], 50)
        move, up = found["train"]
        self.assertEqual(move, "walk")
        self.assertLess(up, 15)  # not from the air
        x, y, z, size, bare = found["beast"]
        self.assertAlmostEqual(size, (1 + 4 + 2.25) ** 0.5, delta=0.1)
        self.assertAlmostEqual(max(abs(x), abs(y), abs(z - 0.75)), 0, delta=0.1)
        self.assertTrue(bare)  # it stands on ground of its own


    def test_what_is_cut_out_of_a_surface_stays_cut_out(self):
        black, (left, right, foot, top), _ = ask("holes")
        self.assertAlmostEqual(black, (1 - left - right) * (1 - foot - top) / 2, delta=0.04)

    def test_a_picture_can_be_cut_out_with_the_shade(self):
        found, light = ask("cut")
        self.assertIn("cpu", found)
        for engine, (corner, model, shade) in found.items():
            with self.subTest(engine=engine):
                self.assertLess(corner, 0.02)
                self.assertGreater(model, 0.99)
                self.assertGreater(shade, 0.3)
        for far in ("0.0", "9.0"):  # the picture holds exactly the frame it was given, seen from the model's left and a little above
            for told, wanted in zip(light[f"frame {far}"] + light[f"upright {far}"], ((0, 0), (1, 1)) * 2):
                self.assertAlmostEqual(told[0], wanted[0], places=4)
                self.assertAlmostEqual(told[1], wanted[1], places=4)
            for told, wanted in zip(light[f"way {far}"], (0.9848, 0, 0.1736)):
                self.assertAlmostEqual(told, wanted, places=3)
        (alone, middle, dark, _), (unseen, _, lit, _), (shade, _, _, _) = light["none"], light["unseen"], light["shade"]
        self.assertAlmostEqual(middle, 1, places=3)
        self.assertAlmostEqual(alone, unseen, places=3)  # a floor that can't be seen, and yet gives light back
        self.assertGreater(lit, 1.1 * dark)
        self.assertGreater(shade, alone + 0.02)
        self.assertEqual((light["alone"][0], light["alone"][3], light["bare"][0], light["bare"][3]), (1, False, 1, True))
        self.assertEqual(light["left"], ["Block"])
        names, each, again, both = light["lamps"]
        self.assertEqual((len(names), names[-1]), (5, "sky"))
        self.assertGreater(min(each), 0.01)  # every lamp does something
        self.assertAlmostEqual(sum(each), 1, delta=0.03)  # and together they are the whole
        self.assertAlmostEqual(again, 1, delta=0.02)
        self.assertAlmostEqual(both, each[-1] + each[0], delta=0.02)  # the sky and the first lamp

    def test_a_cartoon_keeps_its_colours_inside_its_outline(self):
        found = ask("drawn")
        for how in ("set-up", "in clay", "cut out"):
            with self.subTest(how=how):
                self.assertGreater(found[how][0], 0.15 if how != "set-up" else 0.4)  # and it isn't in the shade of a shell that games let light through
        self.assertLess(found["set-up"][1], 0.02)  # though the outline is there
        self.assertIn(found["colours"], ("Khronos PBR Neutral", "Standard"))
        self.assertEqual(found["left"], [])
        self.assertEqual(found["twice"][0], found["twice"][1])

    def test_a_picture_that_a_full_graphics_card_spoils_is_taken_again_or_refused(self):
        found, both = ask("full"), ["the card", "the processor"]
        self.assertEqual(found["fine"], ["", both[1:]])
        for name in ("full", "silent", "unheard"):  # it's not always said, nor always in words that anybody knows
            with self.subTest(name=name):
                said, tries = found[name]
                self.assertEqual(tries, both)
                self.assertIn("the processor drew it", said)
        for name, words in ("full", "System is out of GPU memory"), ("unheard", "Gone for a walk (Unknown error)"):
            self.assertIn(f"the graphics card gave up on it ({words}), so", found[name][0])
        self.assertEqual(found["unheard looks"], [9, 3])  # the processor takes many times as long for each
        self.assertEqual(found["both"], ["refused: the picture did not come out: Nobody is at home. Before that the graphics card gave up on it: Gone for a walk (Unknown error)", both])
        self.assertEqual(found["processor"], ["refused: " + "Error: Nobody is at home\n" * 2, both[1:]])
        self.assertEqual(found["unsaved"], ["refused: " + "Error: Render error (No space left on device) cannot save: 'taken.png'\n" * 2, both[:1]])  # nobody draws it twice for nothing
        self.assertEqual(found["nowhere"], ["refused: Render error (No space left on device) cannot save: 'taken.png'. Before that the graphics card gave up on it: Gone for a walk (Unknown error)", both])
        said, tries = found["hopeless"]
        self.assertEqual(tries, both)
        self.assertIn("refused: the picture did not come out: System is out of GPU memory. Make room", said)
        self.assertEqual(found["dark"], ["", both[1:]])  # what is black by nature is left alone
        black = "it is black all over"
        self.assertEqual([found[name + " picture"] for name in ("fine", "full", "hopeless", "dark")], ["", "", black, black])
        self.assertEqual(found["others"], ["there is no picture", "there is no picture", "it can't be read"])
        self.assertEqual((found["put back"], found["real"]), ("GPU", True))
        self.assertTrue(found["still named"])  # in the preferences of whoever has this Blender

    def test_nothing_is_left_of_a_try_that_failed(self):
        found = ask("kept")
        for name, second, says in (("full", ["CPU", False, 4, False], "the processor drew it"), ("grain", ["GPU", False, 4, False], "the processor took the grain out of it")):
            with self.subTest(name=name):
                heard, said, again, keeps = found[name]
                self.assertEqual(heard, [["GPU", True, 4, True], second, [*second[:2], 7, True]])
                self.assertIn(says, said)
                self.assertEqual(again, "")
                self.assertTrue(keeps)

    def test_a_picture_that_something_is_missing_in_is_taken_again_or_refused(self):
        found = ask("lost")
        if found is None:
            self.skipTest("nothing here can draw the way games do")
        said, tries, least = found["never"]
        self.assertEqual((said, tries), ("", 1))
        self.assertGreater(least, 0.01)
        said, tries, least = found["once"]
        self.assertEqual(tries, 2)
        self.assertIn("part of the model was missing", said)
        self.assertGreater(least, 0.01)  # all four are in it now
        said, tries, _ = found["always"]
        self.assertEqual(tries, 4)
        self.assertIn("refused: the picture did not come out: each time something else is missing", said)
        self.assertEqual(found["as before"], [100, True, "PNG"])
        self.assertEqual(found["not asked"], 1)
        said, tries, least = found["blind"]  # where the second look comes to nothing, another take tells
        self.assertEqual((said, tries), ("", 2))
        self.assertGreater(least, 0.01)

    def test_only_what_surely_cannot_stand_is_laid_down(self):
        found = ask("standing")
        for name in ("post", "lamp", "somebody"):
            with self.subTest(name=name):
                leans, floor, why, _ = found[name]
                self.assertLess(abs(leans), 0.1)
                self.assertTrue(floor)
                self.assertNotIn("hangs", why)
        leans, floor, why, _ = found["blade"]
        self.assertGreater(abs(leans), 10)
        self.assertFalse(floor)
        self.assertIn("can't stand by itself", why)
        self.assertLess(abs(found["blade in a place"]), 0.1)  # or the place would lean with it
        self.assertGreater(found["land"][3], 12)  # nobody looks at a piece of ground from below
        self.assertFalse(found["a clock's face"])

    def test_a_ground_asked_for_gives_its_own_light_back_and_a_stand_hides_nothing(self):
        warm, stand, seen = ask("grounds")
        (red, _, blue), (red_too, _, blue_too) = warm["lagoon"], warm["wine"]
        self.assertGreater(blue / red, 1.3 * blue_too / red_too)
        self.assertLess(stand, 1.0)
        self.assertGreater(seen, 0.05)


class Films(unittest.TestCase):
    def test_every_movement_closes_whatever_its_length(self):
        found = ask("looped")
        for move, (frames, span, seam, step, far) in found.items():
            with self.subTest(move=move):
                self.assertEqual(frames, round(7.3 * 24))
                self.assertEqual(span, frames)
                if move not in ("inspect", "cinematic"):  # those are cut, and beginning again is one more cut
                    self.assertLessEqual(seam, step * 1.02 + 1e-6)  # from the last picture to the first it's no farther than between two others
                if move != "still":
                    self.assertGreater(far, 0.05)

    def test_what_the_model_does_closes_too_and_stays_in_the_picture(self):
        found = ask("played")
        for name, (_, seam, step, far, free, first) in found.items():
            with self.subTest(clips=name):
                self.assertAlmostEqual(first, 0.5, places=3)  # it opens on the thing standing there
                self.assertLess(seam, 1e-4)
                self.assertGreater(far, 0.4)  # it does move
                self.assertLess(step, 0.35 * far)  # and never jumps
                self.assertGreater(free, 0.03)
        self.assertAlmostEqual(found["goes on"][0], round(6 / (20 / 24)) * 20 / 24, delta=0.05)

    def test_what_moves_at_once_is_one_movement(self):
        has, told, after, actions = ask("together")
        self.assertEqual(has, [["Timeline", 30 / 24, True]])
        once = [[0.5, 0.5], [1.0, 0.5], [1.5, 0.5], [1.0, 1.0], [0.5, 1.5]]
        for seen, wanted in zip(told, (*once, *once, [0.5, 0.5])):
            self.assertAlmostEqual(seen[0], wanted[0], delta=0.03)
            self.assertAlmostEqual(seen[1], wanted[1], delta=0.03)
        self.assertEqual((after, len(set(actions))), ([0.5, 0.5], 2))

    def test_what_is_moved_by_something_else_keeps_the_time_of_the_film(self):
        names, heights, near = ask("led")
        self.assertEqual(len(names), 1)
        for told, wanted in zip(heights, (1, 2, 3)):
            for height in told:
                self.assertAlmostEqual(height, wanted, delta=0.05)
        self.assertTrue(near and min(near) > 0.2, near)  # and it's where the film looks for it

    def test_on_the_way_to_a_face_it_stays_whole_and_sharp(self):
        found = ask("walked")
        near, cut, blurred = found["face"]
        self.assertGreater(near, 10)
        self.assertEqual(cut, 0)
        self.assertLess(blurred, 0.3)
        self.assertLess(found["follows"], 0.3)  # and wherever it goes, the camera goes too
        low, high, away = found["player"]  # who stands before a lamp on the floor with his eyes where a person has them
        self.assertAlmostEqual(low, 1.62, delta=0.02)
        self.assertAlmostEqual(high, 1.62, delta=0.02)
        self.assertGreater(away, 1.55)
        self.assertGreater(min(found["on foot"]), 0)
        most, mostly = found["and back"]
        self.assertLess(most, 3 * mostly)

    def test_what_sticks_out_is_found_in_strips_as_it_is_all_at_once(self):
        self.assertEqual(ask("outermost"), [True, True, True, True])

    def test_a_plan_tells_every_view_before_anything_is_there(self):
        found = ask("planned")
        self.assertTrue(found["same"])
        self.assertLess(found["off"], 1e-4)
        self.assertLessEqual(found["round"], 50.1)  # it keeps to what the place has room for
        self.assertEqual((found["frames"], found["rate"], found["lens"]), (150, 30, 30))
        self.assertAlmostEqual(found["seconds"], 5)
        self.assertAlmostEqual(found["higher"], 0.4, delta=0.03)  # as far up as the head goes
        for low, still, film, told in found["slides"]:  # the left, the right, the foot and the top that stay free
            with self.subTest(low=low, still=still):
                self.assertGreater(min(still + film), 0.02)  # however far it would like to slide, nothing is cut off
                self.assertGreater(still[3] - still[2], 0.05)  # and the model does stand low
                self.assertGreater(still[0], still[1])  # and to the right
                for one, other in zip(still, told):
                    self.assertAlmostEqual(one, other, delta=0.012)
        wide = (1 + 10**2) ** 0.5  # and what turns on the spot needs the whole circle it goes through
        for told, wanted in zip(found["sweeps"], (-wide, -wide, 0, wide, wide, 3)):
            self.assertAlmostEqual(told, wanted, delta=0.02 * wide)

    def test_the_last_thing_asked_for_counts(self):
        frames, rate, off, actions = ask("again")
        self.assertAlmostEqual(rate, 29.97, places=3)
        self.assertAlmostEqual(frames / rate, 2 * 20 / 24, delta=0.05)  # two steps, as fast as they were made, are nearest to two seconds
        self.assertLess(off, 1e-6)  # the picture isn't still in the film
        self.assertEqual(actions, 1)  # the model's own


class Guided(unittest.TestCase):
    """The films that find their own way. What they show is looked up with rays from the camera."""

    def test_anything_at_all_can_be_looked_at(self):
        found = ask("anything")
        for name, film in found.items():
            with self.subTest(thing=name):
                cuts = film["cuts"]
                self.assertEqual((cuts[0][0], cuts[-1][1]), (1, film["frames"]))
                self.assertTrue(all(after[0] == before[1] + 1 for before, after in zip(cuts, cuts[1:])))
                self.assertTrue(all(first <= best <= last for first, last, best in cuts))
                self.assertTrue(film["same"] and film["why"] and film["left"])  # the same every time, and it always says why
                far, high = zip(*film["round_"])  # once round it from afar, always from as far away and as high up
                self.assertLess(max(far) - min(far), 0.02 * max(far))
                self.assertLess(max(high) - min(high), 0.5)
                self.assertTrue(5 < min(high) < 40, high)
                empty = [beat for beat, much, _ in film["seen"] if much < 0.01 and "below" not in beat and "above" not in beat]
                self.assertEqual(empty, [])
                self.assertEqual([(beat, near) for beat, _, near in film["seen"] if near < 0.12 and "inside" not in beat], [])  # nothing hangs before the lens
                if name in ("fence", "parts", "figure"):
                    self.assertGreater(len(cuts), 14)
        self.assertAlmostEqual(found["furred"]["high"], 1.3, places=3)  # its hair belongs into the picture

    def test_of_several_that_are_equally_good_the_first_wins_whatever_the_last_digit_is(self):
        told = ask("equally_good")
        self.assertEqual({str(one) for one in told["found"]}, {str([0, [0, 2, 3, 5, 1, 4], "a"])})
        self.assertEqual(told["others"], [1, 0, 1, 0, 1, [1, 0]])

    def test_a_film_is_the_same_once_it_has_been_handed_on(self):
        """A long one is drawn by several Blenders, and only the first of them plans it."""
        self.assertEqual(ask("handed_on"), dict(room=True, moving=True))

    def test_a_tie_is_settled_the_same_way_whatever_the_last_digit_is(self):
        """The same command makes the same film on another processor, and with another number of threads."""
        for name, (otherwise, off) in ask("nudged").items():
            with self.subTest(thing=name):
                self.assertEqual(otherwise, 0)
                self.assertLess(off, 1e-9)

    def test_what_shows_nothing_new_is_left_out(self):
        found = ask("anything")
        for plain in ("triangle", "flat"):
            with self.subTest(thing=plain):
                self.assertTrue(2 <= len(found[plain]["cuts"]) <= 6, found[plain]["seen"])
        self.assertGreater(found["triangle"]["every"], 14)  # unless somebody wants all of it
        self.assertLessEqual(found["coin"]["outside"], 3)  # it looks the same from every side, and besides that there's above and below
        self.assertFalse([name for name, *_ in found["coin"]["seen"] if name.startswith("hidden")])  # so nothing at its back is new
        self.assertGreater(found["figure"]["outside"], 5)
        self.assertGreater(found["triangle"]["gait"], 0.05)
        room = found["room"]
        self.assertTrue(2 <= room["outside"] <= 5, room["seen"])  # a few views of its blank walls, and the rest from where one stands in it
        self.assertGreater(len(room["inside"]), 5)
        self.assertTrue(all(1.4 < eyes < 1.8 for eyes in room["inside"]), room["inside"])

    def test_what_it_takes_for_seen_can_be_seen(self):
        behind, *looks = ask("sight")
        self.assertLess(behind, 0.05)  # what's right behind a wall isn't, but for a gap between two points now and then
        for name, right, much in looks:
            with self.subTest(look=name):
                self.assertGreater(right, 0.85)
                self.assertGreater(much, 0.3 if "leaves" in name else 0.7)  # from there a whole leaf fits into one of its dots

    def test_each_foot_is_watched_by_itself(self):
        told = dict(ask("stepping"))
        self.assertIn("30 cm above the ground", told["Step: left shoe, lifted"])
        self.assertIn("10 cm under the ground", told["Step: right shoe, planted"])  # and the step of the other isn't taken for sliding

    def test_it_finds_what_is_hidden_and_waits_for_what_opens(self):
        found = ask("treasure")
        name, _, much, lid = found["Pearl"]
        self.assertGreater(much, 0.03, name)
        self.assertIn("what lies there, Pearl", name)
        self.assertGreater(lid, 1.2)  # it's to be seen when the lid has gone up, and nobody creeps into the closed chest for it
        self.assertGreater(found["Gem"][2], 0.05, found["Gem"])  # and what lies underneath as well
        heights = [height for _, height in found["opens"]]
        self.assertEqual(heights, sorted(heights))
        self.assertGreater(heights[-1] - heights[0], 1.5)
        (last, _, first_too, first) = found["cut"]
        self.assertAlmostEqual(last[0], 0.8 + 0.025, delta=0.01)  # it stood still until then
        self.assertLess(max(abs(a - b) for a, b in zip(found["cut"][0][1:], found["cut"][1][1:])), 0.05)  # a quarter of a picture on it's still where it was
        self.assertLess(max(abs(a - b) for a, b in zip(first_too[1:], first[1:])), 0.05)

    def test_whoever_goes_into_a_closed_room_brings_a_light(self):
        bright, lit, still = ask("closed")
        self.assertGreater(len(bright), 3)
        self.assertGreater(min(bright), 0.04)
        self.assertGreater(lit, 0)
        self.assertEqual(still, 0)

    def test_nearly_everything_can_be_told(self):
        found = ask("treasure")
        self.assertEqual(found["only"][0], ["Pearl"])
        for told, wanted in zip(found["only"][1], (0.2, 0.1, 0.36)):
            self.assertAlmostEqual(told, wanted, delta=0.07)
        self.assertAlmostEqual(found["only"][2], 1.1, delta=0.05)
        self.assertEqual(len(found["spot"][0]), 1)
        for told, wanted in zip(found["spot"][1], (0.36, -0.25, 0.23)):
            self.assertAlmostEqual(told, wanted, places=4)
        self.assertFalse([name for name in found["skip"][0] if "detail" in name or "Open" in name])
        self.assertGreater(len(found["skip"][0]), 12)
        self.assertAlmostEqual(found["part"][1][2], 0.8, delta=0.06)  # nothing but the lid, which is up there
        self.assertIn("nothing on it is called 'Ruby'. There are: ", found["no such part"])
        self.assertEqual(found["asked for"], [20, 240])

    def test_the_other_one_is_made_to_be_enjoyed(self):
        found = ask("cinema")
        self.assertGreater(min(much for _, much, _ in found["told"]), 0.03)
        self.assertGreater(max(much for _, much, _ in found["told"]), 0.35)  # suddenly right up to something
        self.assertGreater(len({round(lens) for *_, lens in found["told"]}), 4)
        self.assertEqual(set(found["turns"]), {"Walk"})
        self.assertAlmostEqual(found["seconds"] % 1, 0, delta=0.03)  # a whole number of steps, each a second long
        self.assertGreater(found["turned"], 30)  # where the camera has no room to go round, the model turns
        self.assertTrue(found["plays"])  # and planning that didn't stop this film

    def test_it_goes_to_what_was_made_to_be_looked_at_and_cuts_no_head_in_two(self):
        cuts, shares = ask("adorned")
        self.assertGreater(len(cuts), 3)
        for stretch, worst in cuts.items():
            with self.subTest(stretch=stretch):
                self.assertLess(worst, 0.05)
        self.assertGreater(max(shares), 0.1, shares)  # the brooch is the only thing on him that's worth it, besides his face

    def test_what_was_measured_comes_out_of_a_file_as_it_went_in_and_nothing_else_does(self):
        found = ask("filed")
        self.assertEqual((found["other"], found["ran"], found["taken"]), ([], [], []))
        self.assertEqual(found["moves"], 1)
        self.assertGreater(found["tried"], 8)

    def test_versions_are_shown_alike(self):
        found, bright = ask("alike")
        for setup, told in found.items():
            with self.subTest(setup=setup):
                self.assertLess(told["off"], 1e-3)
                self.assertGreater(told["far"], 0.5)
                self.assertTrue(told["same"])
                self.assertEqual(told["frames"][0], told["frames"][1])
        (light, gain, hidden), (dark, gain_too, hidden_too) = bright
        self.assertEqual((gain, hidden, hidden_too), (gain_too, True, True))
        self.assertLess(dark, 0.6 * light)  # a darker one has to come out darker


class Scenes(unittest.TestCase):
    def test_a_place_keeps_its_light_and_the_model_turns_in_it(self):
        found = ask("placed")
        self.assertEqual((found["world"], found["sun"], found["floors"]), ("Sky", False, 2))
        self.assertTrue(found["alone"] and all(found["alone"]), found)  # no lamp of the set-up falls on the place
        self.assertGreater(found["turned"], 30)
        self.assertLess(found["camera"], 1e-5)

    def test_the_scene_is_left_as_it_was_also_when_something_goes_wrong(self):
        found = ask("left")
        for name, differs in found.items():
            if not name.endswith(" says"):
                with self.subTest(after=name):
                    self.assertEqual(differs, [])
        self.assertIn("There are: house, studio, ", found["no such light says"])
        self.assertIn("There are: still, ", found["no such movement says"])
        self.assertIn("There are: around, up, ", found["no such change says"])
        self.assertIn("Hop, Fall", found["no such clip says"])


    def test_one_thing_of_many_is_shown_alone_unless_the_rest_is_a_stage(self):
        (stage, hidden, bright, wrong), shown, only, place = ask("one_of_many")
        self.assertEqual((stage, hidden, shown), ("room", True, False))
        self.assertGreater(bright, 0.3)
        self.assertIn("There are: best side", wrong)
        self.assertTrue(only)  # what says it's part of a stage is no model
        self.assertEqual(place, "place")


if __name__ == "__main__":
    unittest.main()
