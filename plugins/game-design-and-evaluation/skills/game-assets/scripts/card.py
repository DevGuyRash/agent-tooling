"""The card that lies beside a piece, as the commands read it, so that every look answers for the question that's open on it. What a card is stands in the guide. Nobody has to fill one in like a form: only
the number of its question counts here, and the few lines that begin with the words below. Nothing here judges anything. It says again what the card says, where somebody is looking."""

from pathlib import Path
import re

import typed

NAME = "card.md"
QUESTION = re.compile(r"\bquestion[\s*_:#]*([1-9])\b|\bQ([1-9])\b", re.IGNORECASE)
SAYS = "to do now", "seen by itself", "sent back for", "done"
LONGEST = 300  # letters of one line of it


def beside(model, named=None):
    """The card of the piece a file belongs to: the one that was named, or the one in the same folder or in the one around that, or None, also where "none" was named, for eyes that aren't to know it."""
    if named == "none":
        return None
    if named:
        if not Path(named).is_file():
            raise ValueError(f"there's no card at {named}")
        return Path(named)
    folder = Path(model).absolute().parent
    return next((path for path in (folder / NAME, folder.parent / NAME) if QUESTION.search(text(path))), None)


def text(path):
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def question(model, named=None):
    """The number of the question that's open for this file, or None where no card says one."""
    found = QUESTION.search(text(card)) if (card := beside(model, named)) else None
    return int(found[1] or found[2]) if found else None


def told(model, named=None):
    """What its card says of the piece, a line each, the first of them its title. Empty where there's none."""
    if not (card := beside(model, named)):
        return []
    lines = [re.sub(r"\s+", " ", line.strip().strip("#*_|- ")) for line in text(card).splitlines()]
    lines = [line for line in lines if line]
    title = next((line for line in lines if QUESTION.search(line)), lines[0] if lines else "")
    said = [f"{card.name}: {short(title)}"]
    for words in SAYS:
        if line := next((line for line in lines if re.match(re.escape(words) + r"\b", line.replace("*", ""), re.IGNORECASE)), None):
            said.append(f"- {short(line.replace('*', ''))}")
    if len(said) == 1:
        said.append(f"- open it, because no line on it begins with {', '.join(SAYS[:-1])} or {SAYS[-1]}, which would be shown here: {card}")
    if ".blend" in best_line(card) and not best(model, named):
        said.append(f"- there's no such file as the one it calls the best so far: {short(best_line(card).strip())}")
    behind = Path(model).stat().st_mtime - card.stat().st_mtime if Path(model).is_file() else 0
    if behind > 600:
        said.append(f"- it was last written {span(behind)} before this file was saved. Does it still say where the piece stands?")
    return said


def best(model, named=None):
    """The file that its card calls the best so far, or None where it names none that's there."""
    if not (card := beside(model, named)):
        return None
    return next(iter(typed.files(best_line(card), ["blend"], (card.parent, Path(model).absolute().parent, card.parent.parent))), None)


def best_line(card):
    return next((line for line in text(card).splitlines() if re.match(r"[\s*#|_-]*best so far\b", line, re.IGNORECASE)), "")


def short(line):
    return line if len(line) <= LONGEST else line[:LONGEST].rsplit(" ", 1)[0] + " …"


def span(seconds):
    minutes = round(seconds / 60)
    return f"{minutes} minutes" if minutes < 120 else f"{round(minutes / 60)} hours" if minutes < 2880 else f"{round(minutes / 1440)} days"
