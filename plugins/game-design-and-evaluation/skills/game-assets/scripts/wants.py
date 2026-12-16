"""What a model can lack without looking broken, and what to do about it. Every command that opens one says it, because what nobody names gets skipped."""
import os
from pathlib import Path
import shlex

HERE = Path(__file__).resolve().parent
LOOK = f"python3 {HERE / 'look.py'}"
GAME = f"python3 {HERE / 'game.py'}"
MOVES = f"python3 {HERE / 'move.py'}"

STILL = (
    f"MOVEMENT. Nothing moves. Run {MOVES} on the model to list joints, then give it moves.json or --walk SPEED. "
    'If it only ever stands there, say --meant still="why, in their words"'
)
PLAIN = (
    "PAINT. {share:.0%} of its surface is plain, {names}. "
    f"{LOOK} {{file}} --to-paint -o plain.png photographs it for your image tool to paint over, and {GAME} {{file}} --paint painted.png "
    'puts that paint back on it. If their picture is just as flat, say --meant plain="why, in their words"'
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
BEHIND = (
    "MOVEMENT. {names} doesn't end up where the original has it, by as much as {far} cm, {at} s into {clip}. "
    f"{LOOK} FILE --clip {{name}} --time {{at}} shows that moment. Look at both files there"
)
LOST = (
    "PICTURES. {names} can't be found, so a game shows that surface pink, black or white. "
    "Put the file back where the model looks for it, and pack it into what you hand over"
)
MEANT = dict(still="movement", plain="paint", pieces="fewer pieces", alone="the place around it")


def typed(path):
    """A file the way somebody would type it, from the folder they're in."""
    path = os.path.abspath(path)
    home = os.environ.get("GDE_FROM", os.getcwd()) + os.sep
    return shlex.quote(path[len(home) :] if path.startswith(home) else path)


def scene(path):
    """The Blender scene a file came from, where it lies beside it, or else the file."""
    scene = Path(path).with_suffix(".blend")
    return scene if scene.exists() else path


def left(todo):
    """The verdict, first thing anyone reads. todo: what's missing, one sentence each."""
    if not todo:
        return []
    count = "1 thing" if len(todo) == 1 else f"{len(todo)} things"
    return [f"NOT FINISHED. {count} left:"] + [f"  {i}. {text}" for i, text in enumerate(todo, 1)]


def on_purpose(meant):
    """What its maker left out and why, so that whoever asked hears of it too. meant: the reason for each."""
    return [f"left out on purpose, so tell them: {MEANT[what]}, because {why}" for what, why in meant.items()]
