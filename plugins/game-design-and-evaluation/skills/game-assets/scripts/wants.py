"""What a model can lack without looking broken, and what to do about it. Every command that opens one says it, because what nobody names gets skipped."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
GAME = f"python3 {HERE / 'game.py'}"
MOVES = f"python3 {HERE / 'move.py'}"

STILL = (
    f"MOVEMENT. Nothing moves. Run {MOVES} on the model to list joints, then give it moves.json or --walk SPEED. "
    "If it only ever stands there, say --meant still"
)
PLAIN = (
    "PAINT. {share:.0%} of its surface is one flat colour after another, most of all {names}. "
    f"{GAME} {{file}} --paint DESIGN.png grows the fur, stone or brushwork of your picture over all of it. "
    "If their picture is just as flat, say --meant plain"
)
PIECES = (
    "GAME FILE. It's drawn in {now} pieces and {least} would do, which is what slows down a crowd or a phone. "
    f"{GAME} {{file}} joins what moves together onto one sheet. If they come apart in the game, say --meant pieces"
)
PLACE = (
    "PLACE. Their picture is full to its edges and {share:.0%} of this view is empty. They asked for the place around it "
    "as much as for what stands in the middle. If they only want that, say --meant alone"
)
MEANT = ("still", "plain", "pieces", "alone")


def source(path):
    """What to run the game command on: the scene the file came from where it lies beside it, or else the file."""
    scene = Path(path).with_suffix(".blend")
    return scene.name if scene.exists() else Path(path).name


def left(todo):
    """The verdict, first thing anyone reads. todo: what's missing, one sentence each."""
    if not todo:
        return []
    count = "1 thing" if len(todo) == 1 else f"{len(todo)} things"
    return [f"NOT FINISHED. {count} left:"] + [f"  {i}. {text}" for i, text in enumerate(todo, 1)]
