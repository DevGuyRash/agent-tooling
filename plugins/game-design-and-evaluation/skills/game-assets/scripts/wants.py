"""What a model can lack without looking broken, and what to do about it. Every command that opens one says it, because what nobody names gets skipped."""
import os
from pathlib import Path
import shlex

HERE = Path(__file__).resolve().parent
LOOK = f"python3 {HERE / 'look.py'}"
GAME = f"python3 {HERE / 'game.py'}"
SIGHT = f"python3 {HERE / 'sight.py'}"
MOVES = f"python3 {HERE / 'move.py'}"

STILL = (
    f"MOVEMENT. Nothing moves. Run {MOVES} on the model to list joints, then give it moves.json or --walk SPEED. "
    'If it only ever stands there, say --meant still="why, in their words"'
)
PHOTO = "Photograph it with --to-paint."
TAKEN = "Its photograph is ready, in even light and from every side: {photo}."
PLAIN = (
    "PAINT. {share:.0%} of its surface is plain, {names}. "
    f"{PHOTO} Have your image tool paint over that picture, as the best artist in games would, and keep every outline where it is. Save it beside it as painted.png. {GAME} {{file}} --paint painted.png "
    'puts that paint back on the model. If their picture is just as flat, say --meant plain="why, in their words"'
)
PIECES = (
    "GAME FILE. It's drawn in {now} pieces and {least} would do, which is what slows down a crowd or a phone. "
    f'{GAME} {{file}} joins what moves together onto one sheet. If they come apart in the game, say --meant pieces="why, in their words"'
)
HEAVY = (
    "GAME FILE. This is still the heavy original. {triangles:,} triangles are too many for {role} in most games, where {heavy:,} is already heavy. "
    f"{GAME} {{file}} makes the light copy they can use, and yours stays as it is"
)
RELIEF = (
    "RELIEF. {names} {wear} an ordinary picture where a game expects a normal map, so light falls on them the wrong way, black in one game and washed out in the next. "
    f"A Bump node turns into that on export. {GAME} {{file}} prints the real relief, or take the bump out and export again"
)
PLACE = (
    "PLACE. Their picture is full to its edges and {share:.0%} of this view is empty. They asked for the place around it "
    'as much as for what stands in the middle. If they only want that, say --meant alone="why, in their words"'
)
UNLIKE = (
    "LOOKS. The game file doesn't look like the original: {share:.0f}% off on average, where 1% is usual, and {worst:.0f}% in the worst spot, where 15% is. {file} shows both, with that spot boxed. "
    "Find what got lost there, give it a material a game can draw, one colour or one picture, and run this again"
)
GONE = (
    "MOVEMENT. {names} plays in the original and isn't in the game file. Give each movement an action of its own, "
    "on the thing that moves or on its skeleton, and run this again"
)
CHANGING = (
    "MOVEMENT. {names} gains or loses faces as it moves, and no game file can carry that. Move it with bones, with shape keys or by its size instead, and run this again"
)
TIMING = (
    "MOVEMENT. {names}. A game file holds whole frames. Set a frame rate in the scene at which every movement ends on one, and run this again"
)
HEAVIER = "HEAVIER. The game copy has {what}. A copy is only there to be lighter, so hand over the original"
BEHIND = (
    "MOVEMENT. {names} doesn't end up where the original has it, by as much as {far} cm, {at} s into {clip}. "
    f"{LOOK} FILE --clip {{name}} --time {{at}} shows that moment. Look at both files there"
)
LOST = (
    "PICTURES. {names} can't be found, so a game shows that surface pink, black or white. "
    "Put the file back where the model looks for it, and pack it into what you hand over"
)
STRANGERS = (
    "PICTURES. {names} isn't opened, though the model names it, since only pictures and data inside its own folder are. What wears it shows pink. "
    "If it belongs to the model, put it there and have the model name it there"
)
TURNED = (
    "What's wrong from every side is wrong in the model. Where only one side looks wrong, see if it's the angle and then if it's the depth, "
    "because a flat nose looks right from the front"
)
BESIDE = (
    "top row: the design, {art}, with the model {seen} right of it, and turned 20 degrees either way at the two ends. "
    f"{TURNED}. Put the biggest thing right before you go on"
)
EYES = (
    "NOW YOUR EYES, because no number sees this. The picture's top rows hold what it should look like and then the model, in bare grey to show its shape. "
    "Is every form there too, down to a face's lids, lips, nostrils and ears? Paint only fakes them, and falls apart from the side and in any other light. Build what's missing before anything else"
)
OUTLINE = "the outline in red is from {sheet}: {same} the same. Furthest off, and worth a look at why:"
OTHER = "{sheet} shows three sides of something, but only {front:.0%} of the front and {side:.0%} of the side match this model, so it's taken for a drawing of something else. If it is this one, the model is far off: --sides {file} shows where"
INSIDE = (
    "Outlines that agree say nothing about the forms inside them, and one side says nothing about how deep it is. Compare the first two pictures of every row for those, "
    "form by form, and come closer with --near. Grey clay beside grey clay shows most, so have a coloured picture redrawn that way if you can, and go by the first one wherever the two differ"
)
CLOSER = "a part or bone called head or face comes up close by itself, and --near PART shows any other that way"
SIDES = (
    "its other sides, if you have an image tool and this isn't a place: one picture can't show how deep it is or what its back looks like. Have the tool draw its other sides from {art}, save that in {folder} and build from it. look.py lays the model over it. Say to it:\n"
    '  "A model sheet of this same design in two rows, on a plain background in one flat colour that nothing on it has. Upper row, in full colour: the whole thing three times, from the front, from its left side and from the back, equally tall, from far away so nothing is foreshortened. If it has limbs it stands straight and relaxed, its arms a little away from its body. Every part, marking and proportion exactly as in the reference. Lower row, large, as a sculpture in plain grey clay: its head from the front and from its left side, or on a thing without a head the part people look at first, with nothing hanging in front of it. Eyeballs, lids, nostrils, lips, ears, strands, folds and stitches are really sculpted there. Flat even light, no shadows, no lines and no words."\n'
    "  Where they disagree, {art} is right. If {art} shows all that already, build from it"
)
MEANT = dict(still="movement", plain="paint", pieces="fewer pieces", alone="the place around it")


ASKED = {"PAINT": 7, "MOVEMENT": 8, "GAME FILE": 9}  # the question on the map that asks for each of these


def typed(path):
    """A file the way somebody would type it, from the folder they're in."""
    path = os.path.abspath(path)
    home = os.environ.get("GDE_FROM", os.getcwd()) + os.sep
    return shlex.quote(path[len(home) :] if path.startswith(home) else path)


def scene(path):
    """The Blender scene a file came from, where it lies beside it, or else the file."""
    scene = Path(path).with_suffix(".blend")
    return scene if scene.exists() else path


def left(todo, question=None):
    """The verdict, first thing anyone reads. todo: what's missing, one sentence each. question: the one that's open on the card, and then what later ones ask is only named."""
    later = [text for text in todo if question and ASKED.get(text.split(".")[0], 0) > question]
    todo = [text for text in todo if text not in later]
    if later:
        names = ", ".join(dict.fromkeys(text.split(".")[0].lower() for text in later))
        return left(todo) + [f"for a later question than {question}, which is the open one: {names}"]
    if not todo:
        return []
    count = "1 thing" if len(todo) == 1 else f"{len(todo)} things"
    return [f"NOT FINISHED. {count} left:"] + [f"  {i}. {text}" for i, text in enumerate(todo, 1)]


def following(file, args, measured, worst, design):
    """The one thing to do next, as an order with the call that works here, for whoever builds from pictures. worst: the part on which an outline lies farthest from its picture. design: the picture it's
    made from, where nobody has said from where that was taken."""
    if measured and args.near:
        return ["WORTH DOING NEXT: find what differs most there, and whether that comes from its form, its place, the camera or the picture itself. If it's the model's, put it right and run this same look again. The forms inside its outline count as much as the outline"]
    if measured:
        how = f"--over {typed(args.over)}" if args.over else ""
        part = shlex.quote(worst) if worst else "PART"
        why = "that's where an outline is farthest off" if worst else "with the part where you see the largest difference"
        return [f"WORTH DOING NEXT: open the picture and hold the model against its pictures, form by form. Then come close, {why}: {' '.join(f'{LOOK} {typed(file)} {how} --near {part}'.split())}"]
    if design and (args.question or 1) <= max(ASKED.values()) - 3:
        folder = Path(design).absolute().parent
        return [
            f"WORTH DOING NEXT: find out from where {Path(design).name} was taken, because only then can the model be laid over it. Mark 8 places or more that you can tell in it in {typed(folder / 'points.txt')}, "
            f"as {SIGHT} --help shows, and run {SIGHT} {typed(folder / 'points.txt')} -o {typed(Path(file).absolute().parent / 'measured.json')}. From then on this look does the rest by itself"
        ]
    return []


def on_purpose(meant):
    """What its maker left out and why, so that whoever asked hears of it too. meant: the reason for each."""
    return [f"left out on purpose, so tell them: {MEANT[what]}, because {why}" for what, why in meant.items()]
